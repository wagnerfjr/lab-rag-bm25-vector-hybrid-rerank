"""Teste de sanidade: o modelo de embedding entende pergunta em PT contra texto em EN?

Para cada pergunta em português existe exatamente UM trecho correto em inglês.
Medimos se o trecho correto fica em 1º lugar e a "margem" (score do correto menos
o melhor errado). Não usa banco; serve para escolher/validar o modelo antes da ingestão.

Uso:
  python scripts/sanity_crosslingual.py                          # MiniLM vs BGE-M3
  python scripts/sanity_crosslingual.py BAAI/bge-m3 intfloat/multilingual-e5-small
"""
import sys
import time

import numpy as np
from sentence_transformers import SentenceTransformer

PASSAGES = [
    "LangGraph is a low-level orchestration framework for building long-running, stateful agents. It provides durable execution, streaming and human-in-the-loop.",
    "pgvector supports HNSW and IVFFlat indexes. HNSW has better query performance than IVFFlat, but slower build times and uses more memory.",
    "Checkpointers save a snapshot of the graph state at every super-step, enabling memory between interactions, time travel and fault tolerance.",
    "Ragas provides metrics such as context precision, context recall and faithfulness to evaluate retrieval-augmented generation pipelines.",
    "A tsvector value is a sorted list of distinct lexemes, which are words that have been normalized to merge different variants of the same word.",
    "The Model Context Protocol is an open standard that lets AI applications connect to external data sources and tools through servers.",
]
QUERIES = [  # (pergunta em PT natural, índice do trecho correto)
    ("o que é o LangGraph e pra que serve?", 0),
    ("qual índice do pgvector é mais rápido na consulta e qual o custo disso?", 1),
    ("como o grafo guarda o estado entre uma execução e outra?", 2),
    ("quais métricas posso usar pra avaliar meu RAG?", 3),
    ("como o postgres normaliza as palavras na busca textual?", 4),
    ("o que é o protocolo MCP?", 5),
]


def evaluate(model_name: str):
    t0 = time.time()
    model = SentenceTransformer(model_name, device="cpu")
    load_s = time.time() - t0
    t0 = time.time()
    p = model.encode(PASSAGES, normalize_embeddings=True)
    q = model.encode([x for x, _ in QUERIES], normalize_embeddings=True)
    enc_s = time.time() - t0
    sims = q @ p.T

    print(f"\n=== {model_name}  (dim={p.shape[1]}, max_seq={model.max_seq_length}, "
          f"carga {load_s:.1f}s, encode {enc_s:.2f}s)")
    hits, margins = 0, []
    for (query, gold), row in zip(QUERIES, sims):
        best = int(np.argmax(row))
        wrong = max(s for i, s in enumerate(row) if i != gold)
        margin = row[gold] - wrong
        hits += best == gold
        margins.append(margin)
        print(f"  {'OK ' if best == gold else 'ERR'} correto={row[gold]:.3f} melhor_errado={wrong:.3f} "
              f"margem={margin:+.3f}  {query}")
    print(f"  -> acertos@1: {hits}/{len(QUERIES)} | margem média: {np.mean(margins):+.3f}")


if __name__ == "__main__":
    for name in (sys.argv[1:] or ["sentence-transformers/all-MiniLM-L6-v2", "BAAI/bge-m3"]):
        evaluate(name)
