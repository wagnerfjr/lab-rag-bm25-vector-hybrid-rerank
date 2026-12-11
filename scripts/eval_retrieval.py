"""Etapa 10 — métricas de recuperação das 5 estratégias contra o gabarito (qrels) v1.

Não roda modelo nenhum: lê os rankings já salvos em results/runs_pooling_v1.json (top-20 de
cada estratégia, gerados pelo pool_candidates.py) e o gabarito data/evaluation/judgments_v1.yaml.
Por isso roda em segundos, inclusive fora do servidor.

Saídas: tabela geral + por categoria no terminal e results/retrieval_metrics_v1.json
Uso:    python scripts/eval_retrieval.py [runs.json] [judgments.yaml]
"""
import json
import statistics
import sys
from pathlib import Path

import yaml

from src.evaluation.retrieval_metrics import evaluate

RUNS = Path(sys.argv[1] if len(sys.argv) > 1 else "results/runs_pooling_v1.json")
QRELS = Path(sys.argv[2] if len(sys.argv) > 2 else "data/evaluation/judgments_v1.yaml")
# v2: python scripts/eval_retrieval.py results/runs_pooling_v2.json data/evaluation/judgments_v2.yaml
OUT = Path("results/retrieval_metrics_v2.json" if "v2" in QRELS.name else "results/retrieval_metrics_v1.json")
STRATEGIES = ["bm25", "vector", "hybrid", "hybrid_rerank", "hybrid_rerank_lite"]
SHOW = ["recall@5", "recall@10", "recall2@5", "precision@5", "mrr", "ndcg@5", "ndcg@10"]


def mean(rows: list[dict], key: str) -> float:
    vals = [r[key] for r in rows if r[key] is not None]  # None = métrica indefinida para a pergunta
    return statistics.mean(vals) if vals else float("nan")


def table(title: str, per_q: dict[str, dict[str, dict]], qids: list[str]):
    print(f"\n{title} (n={len(qids)})")
    print(f"  {'estratégia':<20}" + "".join(f"{k:>12}" for k in SHOW))
    for s in STRATEGIES:
        rows = [per_q[q][s] for q in qids]
        print(f"  {s:<20}" + "".join(f"{mean(rows, k):>12.3f}" for k in SHOW))


def main():
    runs = json.loads(RUNS.read_text(encoding="utf-8"))
    judg = yaml.safe_load(QRELS.read_text(encoding="utf-8"))["judgments"]

    per_q, skipped = {}, []
    for qid, j in judg.items():
        qrels = {r["chunk_id"]: r["grade"] for r in j["relevant"] if r["grade"] > 0}
        if not qrels:
            skipped.append(qid)
            continue
        per_q[qid] = {s: evaluate([h["chunk_id"] for h in runs[qid][s]], qrels) for s in STRATEGIES}
        per_q[qid]["_category"] = j["category"]

    qids = sorted(per_q)
    table("GERAL — perguntas com resposta", per_q, qids)
    for cat in sorted({per_q[q]["_category"] for q in qids}):
        table(f"Categoria {cat}", per_q, [q for q in qids if per_q[q]["_category"] == cat])

    lat = runs.get("_latency_ms", {})
    print("\nLatência por pergunta (ms) — medida durante o pooling, host compartilhado")
    for s, v in lat.items():
        if v:
            print(f"  {s:<20} p50={statistics.median(v):>9.1f}  p90={sorted(v)[int(0.9 * (len(v) - 1))]:>9.1f}")
    print(f"\nFora da média (sem resposta no corpus): {', '.join(skipped)}")

    summary = {s: {k: mean([per_q[q][s] for q in qids], k) for k in per_q[qids[0]][s]} for s in STRATEGIES}
    OUT.write_text(json.dumps({"_meta": {"runs": str(RUNS), "qrels": str(QRELS), "n": len(qids),
                                         "excluded_unanswerable": skipped},
                               "summary": summary, "per_question": per_q}, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(f"Arquivo: {OUT}")


if __name__ == "__main__":
    main()
