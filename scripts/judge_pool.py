"""v2 — julga o pool (pooling TREC) com um LLM: nota 0/1/2 para cada chunk candidato.

No v1 os 579 pares foram julgados por Claude na própria sessão e revisados pelo autor. No v2 são
~5 mil pares (273 perguntas): inviável à mão. Aqui um LLM da OpenAI (JUDGE_MODEL) julga com a
MESMA rubrica, uma chamada por pergunta (todos os candidatos juntos, numerados 1..n).

Validação do juiz: as perguntas Q01–Q30 do v1 já têm nota revisada pelo autor. Com --agreement
o script julga só essas e compara com o gabarito do v1 (casando os chunks por content_hash, porque
os chunk_ids mudaram na reinstalação) -> concordância exata, kappa ponderado e matriz de confusão.

Perguntas sem resposta (answerable=false) NÃO vão ao LLM: por construção, tudo é nota 0.

Retomável: uma linha por pergunta em results/judge_v2.jsonl; pula o que já existe.
Teto de gasto: --budget-usd (para ANTES de passar do teto, com folga de uma chamada).

Uso:
  python scripts/judge_pool.py --agreement --budget-usd 2      # piloto: Q01–Q30 vs v1
  python scripts/judge_pool.py --budget-usd 12                 # todo o resto
  python scripts/judge_pool.py --estimate                      # só estima tokens/custo, sem API
"""
from __future__ import annotations

import argparse
import asyncio
import json
import time
from collections import Counter
from pathlib import Path

import yaml
from openai import AsyncOpenAI

from src.config import env
from src.llm_usage import UsageMeter, prices

POOL = Path("data/evaluation/pool_v2.json")
QUESTIONS = Path("data/evaluation/questions_v2.yaml")
V1_JUDG = Path("data/evaluation/judgments_v1.yaml")
V1_POOL = Path("data/evaluation/pool_v1.json")   # local (não público): o que o autor viu no v1
# JUDGE_OUT separa os pilotos de modelos diferentes (ex.: results/judge_v2.pilot_luna.jsonl)
OUT = Path(env("JUDGE_OUT", "results/judge_v2.jsonl"))
USAGE_OUT = Path("results/judge_v2.usage.jsonl")  # uma linha por execução (todas as rodadas)

INSTRUCTIONS = """\
Você é um avaliador de relevância para um benchmark de recuperação de informação (estilo TREC).
Recebe uma PERGUNTA (em português), uma RESPOSTA DE REFERÊNCIA (guia, pode estar incompleta) e
trechos (chunks) de documentação técnica em inglês, numerados. Dê a cada trecho uma nota:

  2 = contém a resposta ou uma parte central dela
  1 = parcial / apoio: ajuda a responder, mas sozinho não responde
  0 = irrelevante

Regras:
- Julgue cada trecho SOZINHO, contra a pergunta. Não compare trechos entre si; vários podem ter 2.
- Se a pergunta restringe o sistema/biblioteca (ex.: "no pgvector", "no LangGraph"), um trecho
  sobre OUTRO sistema que explica a mesma ideia é 0.
- Mesmo tema não basta: o trecho precisa ajudar a responder ESTA pergunta.
- Se a pergunta tem duas partes, um trecho que responde só uma delas é 2 se essa parte for central,
  ou 1 se for secundária.
- A resposta de referência é um guia; um trecho pode ser relevante mesmo trazendo um detalhe que a
  referência não menciona.
- reason: no máximo 15 palavras, em português.
Devolva uma nota para CADA número, sem pular nenhum."""

SCHEMA = {
    "type": "object",
    "properties": {"grades": {"type": "array", "items": {
        "type": "object",
        "properties": {"n": {"type": "integer"}, "grade": {"type": "integer", "enum": [0, 1, 2]},
                       "reason": {"type": "string"}},
        "required": ["n", "grade", "reason"], "additionalProperties": False}}},
    "required": ["grades"], "additionalProperties": False,
}


def user_message(q: dict, cands: list[dict]) -> str:
    parts = [f"PERGUNTA: {q['question']}", f"RESPOSTA DE REFERÊNCIA: {q.get('reference_answer') or '-'}", ""]
    for i, c in enumerate(cands, start=1):
        parts.append(f"[{i}] (fonte: {c['source_id']})\n{c['content'].strip()}\n")
    return "\n".join(parts)


def cost(meter: UsageMeter) -> float:
    return meter.report()["total_cost_usd"] or 0.0


async def judge_one(client, model, q, cands, sem, effort, max_out) -> dict:
    kwargs = {"reasoning": {"effort": effort}} if effort else {}
    async with sem:
        for attempt in range(3):
            t = time.perf_counter()
            resp = await client.responses.create(
                model=model, instructions=INSTRUCTIONS, input=user_message(q, cands),
                text={"format": {"type": "json_schema", "name": "grades", "schema": SCHEMA, "strict": True}},
                max_output_tokens=max_out, **kwargs)
            try:
                got = {g["n"]: g for g in json.loads(resp.output_text)["grades"]}
            except (ValueError, KeyError, TypeError):
                got = {}
            if set(got) >= set(range(1, len(cands) + 1)):
                break
            print(f"  {q['id']}: resposta incompleta ({len(got)}/{len(cands)}, status {resp.status}); "
                  f"tentativa {attempt + 2}")
        else:
            return {"qid": q["id"], "error": f"incompleta após 3 tentativas ({len(got)}/{len(cands)})"}
    return {"qid": q["id"], "model": resp.model, "ms": round((time.perf_counter() - t) * 1000),
            "grades": [{"chunk_id": c["chunk_id"], "content_hash": c["content_hash"],
                        "grade": got[i]["grade"], "reason": got[i]["reason"]}
                       for i, c in enumerate(cands, start=1)]}


def agreement_report(done: dict[str, dict]):
    """Compara o juiz com o gabarito v1 (revisado pelo autor) em Q01–Q30, casando por content_hash."""
    if not V1_POOL.exists():
        print(f"Sem {V1_POOL} (só existe na máquina local): rode o --agreement lá, com o judge_v2.jsonl.")
        return
    v1 = yaml.safe_load(V1_JUDG.read_text(encoding="utf-8"))["judgments"]
    v1_pool = json.loads(V1_POOL.read_text(encoding="utf-8"))
    pairs, only_v2 = [], 0
    for qid, j in v1.items():
        if qid not in done or not j.get("answerable", True):
            continue
        # o autor viu TODO o pool v1: o que não está em `relevant` foi julgado 0
        rel = {r["content_hash"]: r["grade"] for r in j["relevant"]}
        human = {c["content_hash"]: rel.get(c["content_hash"], 0) for c in v1_pool[qid]["candidates"]}
        for g in done[qid]["grades"]:
            if g["content_hash"] in human:
                pairs.append((human[g["content_hash"]], g["grade"]))
            else:
                only_v2 += 1  # chunk que não estava no pool v1: sem nota humana para comparar
    n = len(pairs)
    if not n:
        print("Sem pares para comparar.")
        return
    exact = sum(a == b for a, b in pairs) / n
    binary = sum((a > 0) == (b > 0) for a, b in pairs) / n
    # kappa de Cohen com pesos quadráticos (notas ordinais 0/1/2)
    w = lambda a, b: 1 - ((a - b) ** 2) / 4
    po = sum(w(a, b) for a, b in pairs) / n
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    pe = sum(ca[i] * cb[j] * w(i, j) for i in range(3) for j in range(3)) / n ** 2
    kappa = (po - pe) / (1 - pe) if pe < 1 else float("nan")
    conf = Counter(pairs)
    print(f"\nConcordância juiz LLM × gabarito v1 (autor) — {n} pares ({only_v2} só no pool v2, fora da conta)")
    print(f"  exata (0/1/2): {exact:.1%} | relevante sim/não: {binary:.1%} | kappa ponderado: {kappa:.3f}")
    print("  matriz (linha = autor, coluna = LLM):")
    for a in range(3):
        print(f"    {a}: " + "  ".join(f"{conf[(a, b)]:>5}" for b in range(3)))
    Path("results/judge_v2_agreement.json").write_text(json.dumps({
        "pairs": n, "pairs_only_in_v2_pool": only_v2, "exact": exact, "binary": binary, "weighted_kappa": kappa,
        "confusion_human_rows_llm_cols": [[conf[(a, b)] for b in range(3)] for a in range(3)]},
        indent=1), encoding="utf-8")


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--agreement", action="store_true", help="julga só Q01–Q30 e compara com o v1")
    ap.add_argument("--budget-usd", type=float, default=None)
    ap.add_argument("--estimate", action="store_true")
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()

    pool = json.loads(POOL.read_text(encoding="utf-8"))
    pool.pop("_meta")
    questions = {q["id"]: q for q in yaml.safe_load(QUESTIONS.read_text(encoding="utf-8"))["questions"]}
    done = {}
    if OUT.exists():
        for line in OUT.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if "error" not in r:
                done[r["qid"]] = r
    todo = [qid for qid, p in pool.items() if p["answerable"] and qid not in done
            and (not args.agreement or questions[qid].get("origin") == "v1")]
    if args.limit:
        todo = todo[:args.limit]

    model = env("JUDGE_MODEL", "gpt-6.2-sol")
    chars = sum(len(user_message(questions[q], pool[q]["candidates"])) + len(INSTRUCTIONS) for q in todo)
    n_pairs = sum(len(pool[q]["candidates"]) for q in todo)
    p = prices(model)
    # ~4 caracteres por token (texto misto PT/EN/código); saída ~35 tokens por par + raciocínio
    est_in, est_out = chars / 4, n_pairs * 35 + len(todo) * int(env("JUDGE_EST_REASONING", "1500"))
    est = (est_in * p[0] + est_out * p[2]) if p else None
    print(f"A julgar: {len(todo)} perguntas, {n_pairs} pares | modelo {model}")
    print(f"Estimativa: ~{est_in / 1e6:.2f}M tokens de entrada, ~{est_out / 1e6:.2f}M de saída"
          + (f" ≈ US$ {est:.2f} (R$ {est * 6:.2f})" if est is not None else " (sem preço no .env)"))
    if args.estimate or not todo:
        if args.agreement and not todo:
            agreement_report(done)
        return
    if args.budget_usd is None:
        raise SystemExit("Defina --budget-usd (teto de gasto).")
    if p is None:
        raise SystemExit(f"Sem preço para {model} no .env: o teto de gasto não funcionaria.")

    meter = UsageMeter()
    client = AsyncOpenAI(http_client=meter.async_client(), max_retries=5)
    step = int(env("JUDGE_CONCURRENCY", "4"))
    sem = asyncio.Semaphore(step)
    effort = env("JUDGE_REASONING_EFFORT") or None
    max_out = int(env("JUDGE_MAX_OUTPUT_TOKENS", "16000"))
    OUT.parent.mkdir(exist_ok=True)
    stopped = False
    with OUT.open("a", encoding="utf-8") as f:
        # em blocos do tamanho da concorrência: o teto é checado entre um bloco e outro
        for i in range(0, len(todo), step):
            spent = cost(meter)
            per_q = spent / max(i, 1)
            if spent + per_q * step > args.budget_usd:
                print(f"PARADO: gasto US$ {spent:.2f}; o próximo bloco passaria do teto de US$ {args.budget_usd:.2f}.")
                stopped = True
                break
            batch = todo[i:i + step]
            results = await asyncio.gather(*(judge_one(client, model, questions[q], pool[q]["candidates"],
                                                       sem, effort, max_out) for q in batch))
            for r in results:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
                if "error" not in r:
                    done[r["qid"]] = r
            f.flush()
            dist = Counter(g["grade"] for r in results if "error" not in r for g in r["grades"])
            print(f"  {i + len(batch)}/{len(todo)} | notas {dict(sorted(dist.items()))} | "
                  f"gasto US$ {cost(meter):.3f}")
    rep = meter.report()
    with USAGE_OUT.open("a", encoding="utf-8") as u:
        u.write(json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "out": str(OUT), "agreement": args.agreement, **rep}) + "\n")
    total = rep["total_cost_usd"] or 0
    print(f"\nGasto desta execução: US$ {total:.3f} (R$ {total * 6:.2f}) | tokens: "
          + ", ".join(f"{m}: in {v['input_tokens']} out {v['output_tokens']}" for m, v in rep["models"].items()))
    if args.agreement and not stopped:
        agreement_report(done)


if __name__ == "__main__":
    asyncio.run(main())
