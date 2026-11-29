"""Smoke test dos 4 retrievers lado a lado (etapa 8). NÃO é o benchmark: sem gabarito,
só para ver se cada estratégia funciona, o que ela traz e quanto custa.

Estratégias (todas com a interface comum de src/retrieval/base.py):
  bm25          léxico, rank_bm25 em memória
  vector        BGE-M3 + pgvector HNSW (cosseno)
  hybrid        RRF(bm25 top-N, vector top-N)
  hybrid_rerank      hybrid top-RERANK_DEPTH reordenado pelo bge-reranker-v2-m3 (referência, 568M)
  hybrid_rerank_lite idem com mmarco-mMiniLMv2-L12-H384-v1 (leve, 118M) — mesma profundidade

Ordem de execução pensada para caber em 4 GB: embedding de todas as perguntas -> descarrega
o BGE-M3 -> carrega o reranker. (Os dois modelos juntos em fp32 ≈ 4,6 GB.)

Uso:
  python scripts/try_retrievers.py                         # 6 perguntas de exemplo
  python scripts/try_retrievers.py "minha pergunta" ...    # perguntas próprias
  python scripts/try_retrievers.py --no-rerank             # pula os rerankers
  python scripts/try_retrievers.py --lite-only             # só o reranker leve
Saída: tabela por pergunta + resumo de latência + results/try_retrievers.json
"""
import json
import statistics
import sys
from pathlib import Path

from src.retrieval.runner import STRATEGIES, run_strategies

DEFAULT_QUERIES = [
    # termos exatos (vantagem natural do BM25)
    "Qual a diferença entre PostgresSaver e InMemorySaver no LangGraph?",
    "O que o parâmetro hnsw.ef_search controla no pgvector?",
    # conceituais em PT puro (vantagem esperada do vetor)
    "Como o padrão circuit breaker evita falhas em cascata?",
    "Como o servidor MCP pede ao cliente para gerar texto com o modelo de linguagem?",
    # mistas
    "Por que usar Reciprocal Rank Fusion na busca híbrida?",
    "Como passar o controle de um agente para outro no OpenAI Agents SDK?",
]

SHOW = 5


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    queries = args or DEFAULT_QUERIES
    res, lat, info = run_strategies(queries, use_rerank="--no-rerank" not in sys.argv,
                                    lite_only="--lite-only" in sys.argv)
    overlap = info["hnsw_overlap"]

    strategies = [s for s in STRATEGIES if s in res[queries[0]]]
    for q in queries:
        print(f"\n{'=' * 100}\n{q}")
        for s in strategies:
            print(f"  {s}:")
            for h in res[q][s][:SHOW]:
                snippet = " ".join(h.content.split())[:70]
                origin = h.extra.get("ranks") or (f"antes={h.extra['rank_before_rerank']}"
                                                  if "rank_before_rerank" in h.extra else "")
                print(f"    {h.rank}. [{h.source_id:<20}] #{h.chunk_id:<5} {h.score:>8.3f}  {snippet}  {origin}")

    print(f"\n{'=' * 100}\nLatência por pergunta (ms) — n={len(queries)}")
    for s, v in lat.items():
        if v:
            print(f"  {s:<14} p50={statistics.median(v):>8.1f}  max={max(v):>8.1f}")
    print(f"HNSW vs busca exata (top-10 iguais): média {statistics.mean(overlap):.0%}")
    print(f"Pico de RAM do processo: {info['peak_mb']:.0f} MB | candidatos={info['retrieval_candidates']} "
          f"rerank_depth={info['rerank_depth']} rrf_k={info['rrf_k']}")

    out = Path("results/try_retrievers.json")
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(
        {q: {s: [{"rank": h.rank, "chunk_id": h.chunk_id, "source_id": h.source_id, "score": h.score,
                  **h.extra} for h in res[q][s][:10]] for s in strategies} for q in queries} |
        {"_latency_ms": lat, "_hnsw_overlap": overlap}, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
