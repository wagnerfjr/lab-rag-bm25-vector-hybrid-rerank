"""Etapa 12 — avalia as respostas com Ragas 0.4 (API collections) usando um juiz diferente do gerador.

Métricas por resposta (perguntas COM resposta no corpus):
  faithfulness       as afirmações da resposta são sustentadas pelos trechos?   (alucinação)
  answer_relevancy   a resposta responde à pergunta?                            (usa embeddings)
  context_precision  os trechos úteis (segundo a resposta de referência) vêm no topo?
  context_recall     os trechos cobrem as afirmações da resposta de referência?
Perguntas SEM resposta: nada de LLM — o que importa é se o gerador se absteve (NÃO ENCONTRADO).

Retomável: uma linha por (pergunta, estratégia) em results/ragas_v1.jsonl; pula o que já existe.
Custo: ~10 chamadas ao juiz por resposta (context_precision faz 1 por trecho). Rode um piloto antes.

Uso:
  python scripts/eval_ragas.py --limit 1 --strategies bm25     # teste: 1 resposta
  python scripts/eval_ragas.py                                 # tudo o que existe em answers_v1.jsonl
  python scripts/eval_ragas.py --summary-only                  # só a tabela
  python scripts/eval_ragas.py --retry-errors                  # refaz SÓ as métricas que deram erro
  (não rode duas instâncias ao mesmo tempo: as duas escrevem no mesmo arquivo)
"""
import argparse
import asyncio
import json
import math
import os
import statistics
import time
from pathlib import Path

import yaml
from openai import AsyncOpenAI

from src.config import env
from src.llm_usage import UsageMeter

METRICS = ["faithfulness", "answer_relevancy", "context_precision", "context_recall"]
SHORT = {"faithfulness": "faith", "answer_relevancy": "ans_rel",
         "context_precision": "ctx_prec", "context_recall": "ctx_rec"}
STRATEGIES = ["bm25", "vector", "hybrid", "hybrid_rerank", "hybrid_rerank_lite"]


def build_scorers(meter: UsageMeter, metrics: list[str] = METRICS):
    # import tardio: --summary-only não precisa do ragas carregado
    from ragas.embeddings.base import embedding_factory
    from ragas.llms import llm_factory
    from ragas.metrics.collections import AnswerRelevancy, ContextPrecision, ContextRecall, Faithfulness

    client = AsyncOpenAI(http_client=meter.async_client(), max_retries=5)
    # o padrão do Ragas é max_tokens=1024, que inclui o raciocínio do modelo: em respostas longas o
    # faithfulness estourava (IncompleteOutputException em Q07). Só é cobrado o que for de fato gerado.
    llm = llm_factory(env("JUDGE_MODEL", "gpt-6.2-sol"), client=client,
                      max_tokens=int(env("RAGAS_MAX_TOKENS", "4096")))
    emb = embedding_factory("openai", model=env("RAGAS_EMBEDDING_MODEL", "text-embedding-3-small"), client=client)
    all_ = {"faithfulness": lambda: Faithfulness(llm=llm),
            "answer_relevancy": lambda: AnswerRelevancy(llm=llm, embeddings=emb),
            "context_precision": lambda: ContextPrecision(llm=llm),
            "context_recall": lambda: ContextRecall(llm=llm)}
    return {m: all_[m]() for m in metrics}


async def score_row(row: dict, ref: str, scorers: dict, sem: asyncio.Semaphore) -> dict:
    args = {
        "faithfulness": dict(user_input=row["question"], response=row["answer"], retrieved_contexts=row["contexts"]),
        "answer_relevancy": dict(user_input=row["question"], response=row["answer"]),
        "context_precision": dict(user_input=row["question"], reference=ref, retrieved_contexts=row["contexts"]),
        "context_recall": dict(user_input=row["question"], reference=ref, retrieved_contexts=row["contexts"]),
    }
    out, errors = {}, {}
    if not row["contexts"]:
        # recuperação vazia (BM25 sem nenhum termo em comum, ex.: Q15): não há o que julgar.
        # ctx_*: nada recuperado = 0 por definição. faithfulness: indefinida (sem contexto), fica None.
        scorers = dict(scorers)
        for m in ("context_precision", "context_recall"):
            if scorers.pop(m, None) is not None:
                out[m] = 0.0
        if scorers.pop("faithfulness", None) is not None:
            out["faithfulness"] = None
    async with sem:
        t = time.perf_counter()
        chosen = [m for m in METRICS if m in scorers]
        results = await asyncio.gather(*(scorers[m].ascore(**args[m]) for m in chosen), return_exceptions=True)
        for m, r in zip(chosen, results):
            if isinstance(r, Exception):
                out[m], errors[m] = None, f"{type(r).__name__}: {r}"[:300]
            else:
                out[m] = float(r.value) if r.value is not None else None
        out["judge_ms"] = (time.perf_counter() - t) * 1000
    if errors:
        out["errors"] = errors
    return out


def fmt(v):
    return f"{v:.3f}" if isinstance(v, float) and not math.isnan(v) else "  -  "


def avg(vals):
    vals = [v for v in vals if isinstance(v, (int, float)) and not math.isnan(v)]
    return statistics.mean(vals) if vals else float("nan")


def summary(rows: list[dict], answers: dict):
    print(f"\n{'estratégia':<20}{'faithful':>10}{'ans_rel':>10}{'ctx_prec':>10}{'ctx_rec':>10}"
          f"{'abst.ok':>10}{'abst.falsa':>11}{'gen p50ms':>11}{'tok in':>9}{'tok out':>9}")
    for s in STRATEGIES:
        rs = [r for r in rows if r["strategy"] == s]
        if not rs:
            continue
        ans = [r for r in rs if r["answerable"]]
        una = [r for r in rs if not r["answerable"]]
        # faithfulness/relevância só fazem sentido onde houve resposta (não abstenção)
        given = [r for r in ans if not r["abstained"]]
        gen = [answers[(r["qid"], s)] for r in rs if (r["qid"], s) in answers]
        print(f"{s:<20}{fmt(avg(r.get('faithfulness') for r in given)):>10}"
              f"{fmt(avg(r.get('answer_relevancy') for r in given)):>10}"
              f"{fmt(avg(r.get('context_precision') for r in ans)):>10}{fmt(avg(r.get('context_recall') for r in ans)):>10}"
              f"{(f'{sum(r['abstained'] for r in una)}/{len(una)}' if una else '-'):>10}"
              f"{(f'{sum(r['abstained'] for r in ans)}/{len(ans)}' if ans else '-'):>11}"
              f"{(statistics.median(g['timings_ms']['generate'] for g in gen) if gen else 0):>11.0f}"
              f"{(avg(g['usage']['input_tokens'] for g in gen) if gen else 0):>9.0f}"
              f"{(avg(g['usage']['output_tokens'] for g in gen) if gen else 0):>9.0f}")
    print("faithful/ans_rel: média nas respostas não abstidas · ctx_*: perguntas com resposta · "
          "abst.ok: absteve nas SEM resposta (quanto mais, melhor) · abst.falsa: absteve onde HAVIA resposta")
    errs = sum(1 for r in rows if r.get("errors"))
    if errs:
        print(f"ATENÇÃO: {errs} linhas com erro em alguma métrica (campo 'errors'): rode com --retry-errors.")


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--answers", default="results/answers_v1.jsonl")
    ap.add_argument("--out", default="results/ragas_v1.jsonl")
    ap.add_argument("--strategies", default=",".join(STRATEGIES))
    ap.add_argument("--limit", type=int, default=0, help="no máximo N respostas novas")
    ap.add_argument("--summary-only", action="store_true")
    ap.add_argument("--metrics", default=",".join(METRICS),
                    help="subconjunto; ex.: faithfulness,answer_relevancy (context_* custam ~60%% do juiz)")
    ap.add_argument("--retry-errors", action="store_true",
                    help="refaz só as métricas com erro nas linhas já gravadas (reescreve o arquivo)")
    ap.add_argument("--budget", type=float, default=float(env("RAGAS_BUDGET_USD", "0") or 0),
                    help="para quando o custo do juiz passar disso (US$); exige LLM_PRICE_* no .env")
    args = ap.parse_args()

    refs = {q["id"]: q.get("reference_answer") or "" for q in
            yaml.safe_load(Path("data/evaluation/questions_v1.yaml").read_text(encoding="utf-8"))["questions"]}
    answers = {}
    for line in Path(args.answers).read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        answers[(r["qid"], r["strategy"])] = r

    out = Path(args.out)
    rows = [json.loads(l) for l in out.read_text(encoding="utf-8").splitlines()] if out.exists() else []
    done = {(r["qid"], r["strategy"]) for r in rows}

    if not args.summary_only:
        wanted = set(args.strategies.split(","))
        retry = {(r["qid"], r["strategy"]): r for r in rows if r.get("errors")} if args.retry_errors else {}
        if args.retry_errors:
            todo = [answers[k] for k in sorted(retry)]
            args.metrics = ",".join(sorted({m for r in retry.values() for m in r["errors"]}, key=METRICS.index))
        else:
            todo = [a for k, a in sorted(answers.items()) if k not in done and a["strategy"] in wanted]
        if args.limit:
            todo = todo[:args.limit]
        meter = UsageMeter()
        metrics = [m for m in args.metrics.split(",") if m]
        bad = set(metrics) - set(METRICS)
        if bad:
            raise SystemExit(f"métricas desconhecidas: {bad}")
        scorers = build_scorers(meter, metrics) if any(a["answerable"] for a in todo) else {}
        if args.budget:
            from src.llm_usage import price_per_token
            judge = env("JUDGE_MODEL", "gpt-6.2-sol")
            if None in price_per_token(judge):
                raise SystemExit(f"--budget exige preço do juiz no .env (LLM_PRICE_* de {judge})")
        print(f"métricas: {', '.join(metrics)} | orçamento: "
              + (f"US$ {args.budget:.2f}" if args.budget else "sem limite"))
        sem = asyncio.Semaphore(int(env("RAGAS_CONCURRENCY", "4")))
        print(f"juiz={env('JUDGE_MODEL', 'gpt-6.2-sol')} | a avaliar: {len(todo)} (já prontas: {len(done)})")

        async def one(a):
            if retry:  # mantém as métricas que deram certo; refaz só as que falharam
                prev = retry[(a["qid"], a["strategy"])]
                redo = {m: scorers[m] for m in prev["errors"]}
                keep = {k: v for k, v in prev.items() if k != "errors"}
                return keep | await score_row(a, refs[a["qid"]], redo, sem)
            base = {k: a[k] for k in ("qid", "strategy", "category", "answerable", "abstained")}
            if a["answerable"]:
                base |= await score_row(a, refs[a["qid"]], scorers, sem)
            return base

        updated = {}
        with (open(os.devnull, "w") if retry else out.open("a", encoding="utf-8")) as f:
            tasks = [asyncio.ensure_future(one(a)) for a in todo]
            for n, coro in enumerate(asyncio.as_completed(tasks), start=1):
                try:
                    r = await coro
                except asyncio.CancelledError:
                    continue
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
                f.flush()
                if retry:
                    updated[(r["qid"], r["strategy"])] = r
                else:
                    rows.append(r)
                vals = " ".join(f"{SHORT[m]}={fmt(r.get(m))}" for m in METRICS if m in r)
                # soma só os modelos com preço no .env (embeddings sem preço não bloqueiam a trava)
                costs = [u["cost_usd"] for u in meter.report()["models"].values() if u["cost_usd"] is not None]
                spent = sum(costs) if costs else None
                print(f"  [{n}/{len(todo)}] {r['qid']} {r['strategy']:<19} {vals}"
                      + (" ERRO" if r.get("errors") else "") + (" ABSTEVE" if r["abstained"] else "")
                      + (f" | gasto US$ {spent:.3f}" if spent is not None else ""))
                if args.budget and spent is not None and spent >= args.budget:
                    print(f"ORÇAMENTO ATINGIDO (US$ {spent:.3f} >= {args.budget:.2f}): parando; rode de novo para continuar.")
                    for tk in tasks:
                        tk.cancel()
                    break

        if updated:  # reescreve com as linhas refeitas (via arquivo temporário: não corrompe se cair)
            rows = [updated.get((r["qid"], r["strategy"]), r) for r in rows]
            tmp = out.with_suffix(".tmp")
            tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
            os.replace(tmp, out)
            print(f"{len(updated)} linhas refeitas; ainda com erro: {sum(1 for r in updated.values() if r.get('errors'))}")

        rep = meter.report()
        for m, u in rep["models"].items():
            cost = f"US$ {u['cost_usd']:.4f}" if u["cost_usd"] is not None else "custo: defina LLM_PRICE_* no .env"
            print(f"  {m}: {u['calls']} chamadas, in={u['input_tokens']} (cache {u.get('cached_tokens', 0)}) "
                  f"out={u['output_tokens']} | {cost}")
        if rep["models"]:
            usage_log = out.with_suffix(".usage.jsonl")
            with usage_log.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "n": len(todo), **rep}) + "\n")

    summary(rows, answers)


if __name__ == "__main__":
    asyncio.run(main())
