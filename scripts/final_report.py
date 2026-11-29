"""Tabela final do LAB01: recuperação (gabarito humano) + resposta (Ragas) + custo/latência, por estratégia.

Só lê arquivos já gerados (nenhuma chamada a API, nenhum banco):
  results/retrieval_metrics_v1.json   (scripts/eval_retrieval.py)
  results/answers_v1.jsonl            (scripts/generate_answers.py)
  results/ragas_v1.jsonl              (scripts/eval_ragas.py)
  results/ragas_v1.usage.jsonl        (gasto do juiz por execução)

Uso:  python scripts/final_report.py            → imprime e grava results/final_report_v1.md
"""
import json
import os
import statistics
from collections import defaultdict
from pathlib import Path

STRATEGIES = ["bm25", "vector", "hybrid", "hybrid_rerank", "hybrid_rerank_lite"]
R = Path("results")

# preço do gerador (US$/1M) — página oficial conferida em 2026-11-28; o .env, se existir, prevalece
GEN_IN = float(os.getenv("LLM_PRICE_GPT_6_LUNA_IN", "0.10")) / 1e6
GEN_OUT = float(os.getenv("LLM_PRICE_GPT_6_LUNA_OUT", "0.50")) / 1e6
JUDGE_IN, JUDGE_OUT = 2.00 / 1e6, 10.00 / 1e6  # só para a execução de teste, gravada antes de haver preço no .env


def load_jsonl(p):
    return [json.loads(line) for line in open(p, encoding="utf-8") if line.strip()]


def mean(xs):
    xs = [x for x in xs if isinstance(x, (int, float))]
    return sum(xs) / len(xs) if xs else None


def p50(xs):
    return statistics.median(xs) if xs else None


def f3(v):
    return "–" if v is None else f"{v:.3f}"


def table(header, rows):
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def main():
    ret = json.load(open(R / "retrieval_metrics_v1.json", encoding="utf-8"))
    answers = {(a["qid"], a["strategy"]): a for a in load_jsonl(R / "answers_v1.jsonl")}
    ragas = {(r["qid"], r["strategy"]): r for r in load_jsonl(R / "ragas_v1.jsonl")}
    assert set(answers) == set(ragas), "answers e ragas com linhas diferentes"
    errors = [k for k, r in ragas.items() if r.get("errors")]

    md = ["# LAB01 — tabela final (v1)", "",
          f"25 perguntas com resposta + 5 sem resposta · 5 estratégias · {len(answers)} respostas · "
          f"top-K={next(iter(answers.values()))['top_k']} trechos para o gerador · linhas com erro no Ragas: {len(errors)}", ""]

    # ---------- 1. visão geral ----------
    rows, per = [], {}
    for s in STRATEGIES:
        A = [a for (q, st), a in answers.items() if st == s]
        ans = [a for a in A if a["answerable"]]
        una = [a for a in A if not a["answerable"]]
        rg = {a["qid"]: ragas[(a["qid"], s)] for a in A}
        not_abst = [a for a in A if not a["abstained"]]
        sm = ret["summary"][s]
        d = dict(
            ndcg10=sm["ndcg@10"], r5=sm["recall@5"], mrr=sm["mrr"],
            faith=mean([rg[a["qid"]].get("faithfulness") for a in not_abst]),
            ans_rel=mean([rg[a["qid"]].get("answer_relevancy") for a in not_abst]),
            ctx_prec=mean([rg[a["qid"]].get("context_precision") for a in ans]),
            ctx_rec=mean([rg[a["qid"]].get("context_recall") for a in ans]),
            false_abst=[a["qid"] for a in ans if a["abstained"]],
            ok_abst=sum(a["abstained"] for a in una), n_una=len(una), n_ans=len(ans),
            ret_ms=p50([a["retrieval_ms_recorded"] for a in A]),
            gen_ms=p50([a["timings_ms"]["generate"] for a in A]),
            e2e_ms=p50([a["retrieval_ms_recorded"] + a["timings_ms"]["generate"] for a in A]),
            cost=mean([a["usage"]["input_tokens"] * GEN_IN + a["usage"]["output_tokens"] * GEN_OUT for a in A]),
        )
        per[s] = d
        rows.append([f"**{s}**", f3(d["ndcg10"]), f3(d["r5"]), f3(d["mrr"]),
                     f3(d["faith"]), f3(d["ans_rel"]), f3(d["ctx_prec"]), f3(d["ctx_rec"]),
                     f"{len(d['false_abst'])}/{d['n_ans']}", f"{d['ok_abst']}/{d['n_una']}",
                     f"{d['ret_ms'] / 1000:.1f} s" if d["ret_ms"] >= 1000 else f"{d['ret_ms']:.0f} ms",
                     f"{d['e2e_ms'] / 1000:.1f} s", f"{d['cost'] * 1000:.3f}"])
    md += ["## 1. Visão geral", "",
           table(["estratégia", "nDCG@10", "R@5", "MRR", "faithful", "ans_rel", "ctx_prec", "ctx_rec",
                  "abst. falsa ↓", "abst. correta ↑", "recup. p50", "ponta a ponta p50", "US$/1k resp."], rows), "",
           "- **nDCG@10 / R@5 / MRR**: recuperação medida contra o gabarito humano (qrels 0/1/2), 25 perguntas com resposta.",
           "- **faithful / ans_rel**: Ragas, juiz gpt-6.2-sol, média nas respostas que NÃO se abstiveram.",
           "- **ctx_prec / ctx_rec**: Ragas sobre os 5 trechos entregues ao gerador, nas 25 com resposta "
           "(recuperação vazia conta 0).",
           "- **abst. falsa**: respondeu \"NÃO ENCONTRADO\" onde o corpus tinha a resposta (menor é melhor). "
           "**abst. correta**: se absteve nas perguntas sem resposta.",
           "- **recup. p50**: latência da etapa de recuperação na VPS (CPU, 2 vCPU), medida uma vez por pergunta. "
           "**ponta a ponta** = recuperação + geração (gpt-6-luna).",
           "- **US$/1k resp.**: custo de GERAÇÃO por 1.000 respostas (gpt-6-luna, tokens reais). "
           "Não inclui o juiz, que é custo de avaliação, não de produção.", ""]

    # ---------- 2. por categoria ----------
    cats = sorted({a["category"] for a in answers.values() if a["answerable"]})
    rows = []
    for s in STRATEGIES:
        r = [f"**{s}**"]
        for c in cats:
            qs = [a for (q, st), a in answers.items() if st == s and a["category"] == c]
            ndcg = mean([ret["per_question"][a["qid"]][s]["ndcg@10"] for a in qs])
            fa = sum(a["abstained"] for a in qs)
            r.append(f"{f3(ndcg)} · {fa}/{len(qs)}")
        rows.append(r)
    md += ["## 2. Por categoria (nDCG@10 · abstenções falsas)", "", table(["estratégia"] + cats, rows), ""]

    # ---------- 3. onde cada estratégia desistiu ----------
    allq = sorted({q for s in STRATEGIES for q in per[s]["false_abst"]})
    rows = []
    for q in allq:
        a0 = answers[(q, STRATEGIES[0])]
        marks = []
        for s in STRATEGIES:
            a = answers[(q, s)]
            marks.append("✗ desistiu" if a["abstained"] else ("✓" if a["contexts"] else "✓ (sem trechos?)"))
        rows.append([q, a0["category"], a0["question"][:70]] + marks)
    md += ["## 3. Abstenções falsas, pergunta a pergunta", "",
           table(["Q", "categoria", "pergunta"] + STRATEGIES, rows), ""]

    # ---------- 4. custo da avaliação ----------
    runs = load_jsonl(R / "ragas_v1.usage.jsonl")
    judge_total = 0.0
    for u in runs:
        if u.get("total_cost_usd") is not None:
            judge_total += u["total_cost_usd"]
        else:  # execução de teste, antes de haver preço no .env
            for m, x in u["models"].items():
                if m.startswith("gpt-6.2-sol"):
                    judge_total += x["input_tokens"] * JUDGE_IN + x["output_tokens"] * JUDGE_OUT
    gen_total = sum(a["usage"]["input_tokens"] * GEN_IN + a["usage"]["output_tokens"] * GEN_OUT
                    for a in answers.values())
    calls = sum(x["calls"] for u in runs for m, x in u["models"].items() if m.startswith("gpt-6.2-sol"))
    md += ["## 4. Quanto custou o experimento (API OpenAI)", "",
           table(["item", "US$"], [
               ["geração (150 respostas, gpt-6-luna)", f"{gen_total:.4f}"],
               [f"juiz Ragas (gpt-6.2-sol, {calls} chamadas em {len(runs)} execuções)", f"{judge_total:.2f}"],
               ["**total (medidor)**", f"**{gen_total + judge_total:.2f}**"]]), "",
           "O medidor da rodada principal cobrava o input em cache pelo preço cheio, então o total é um teto; "
           "o valor real está no painel da OpenAI. O juiz custou ~200× a geração: avaliar com LLM é a parte cara.", ""]

    text = "\n".join(md)
    (R / "final_report_v1.md").write_text(text, encoding="utf-8")
    json.dump({s: {k: v for k, v in d.items()} for s, d in per.items()},
              open(R / "final_report_v1.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(text)


if __name__ == "__main__":
    main()
