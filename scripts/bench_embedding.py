"""Mede a velocidade do embedding em CPU para diferentes números de threads.

Por quê: dentro de um container com `cpus: 2`, o PyTorch ainda enxerga todos os vCPUs
do host e abre uma thread por vCPU. Com cota para só 2, o kernel pausa as threads
(throttling do CFS) — e isso infla a ingestão E a latência da busca vetorial
(o embedding da pergunta faz parte do tempo do Vector Search).

Só LÊ chunks do banco (nada é gravado).

Uso:
  python scripts/bench_embedding.py --threads 4
  python scripts/bench_embedding.py --threads 2 --chunks 32
"""
import argparse
import os
import statistics
import time

QUERIES = [
    "o que é o LangGraph e pra que serve?",
    "qual índice do pgvector é mais rápido na consulta?",
    "como o grafo guarda o estado entre uma execução e outra?",
    "quais métricas posso usar pra avaliar meu RAG?",
    "como o postgres normaliza as palavras na busca textual?",
    "o que é o protocolo MCP?",
    "qual a diferença entre vector_cosine_ops e vector_l2_ops?",
    "como configurar o ef_search no HNSW?",
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--threads", type=int, required=True)
    ap.add_argument("--chunks", type=int, default=32, help="quantos chunks do banco embedar")
    args = ap.parse_args()

    import torch
    torch.set_num_threads(args.threads)

    from src.db import connect
    from src.embeddings.provider import get_embeddings

    with connect() as conn:
        texts = [r[0] for r in conn.execute(
            "SELECT content FROM chunks ORDER BY id LIMIT %s", (args.chunks,)).fetchall()]

    t0 = time.perf_counter()
    emb = get_embeddings()
    load_s = time.perf_counter() - t0

    emb.embed_query("aquecimento")  # 1ª chamada paga custos de inicialização

    t0 = time.perf_counter()
    emb.embed_documents(texts)
    docs_s = time.perf_counter() - t0

    lat = []
    for q in QUERIES * 2:
        t = time.perf_counter()
        emb.embed_query(q)
        lat.append((time.perf_counter() - t) * 1000)
    lat.sort()

    print(f"threads={torch.get_num_threads()} (os.cpu_count={os.cpu_count()}) | "
          f"carga={load_s:.1f}s | {len(texts)} chunks em {docs_s:.1f}s = "
          f"{docs_s / len(texts):.2f} s/chunk | query: p50={statistics.median(lat):.0f} ms "
          f"p95={lat[int(len(lat) * 0.95) - 1]:.0f} ms")


if __name__ == "__main__":
    main()
