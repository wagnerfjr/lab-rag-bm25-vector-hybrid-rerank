"""Busca vetorial (pgvector, distância de cosseno, índice HNSW).

Dois passos com custo separado (vão para as métricas operacionais):
  1. embed_query: pergunta -> vetor (BGE-M3 na CPU; ~0,35 s medido no bench, 2 threads)
  2. search_by_vector: ORDER BY embedding <=> q LIMIT k (milissegundos)

Separar os dois também permite embedar todas as perguntas uma vez e reutilizar o vetor
em Vector, Hybrid e Hybrid+Rerank — e descarregar o modelo antes de carregar o reranker
(os dois juntos, em fp32, passam do limite de 4 GB do container).

HNSW é APROXIMADO. `hnsw.ef_search` (padrão 40) é o tamanho da lista de candidatos da busca;
usamos max(100, 2k) e `exact=True` permite comparar com a busca exata (varredura completa)
para provar que o índice não está escondendo resultados.
"""
import time

import numpy as np

from src.db import connect
from src.retrieval.base import Hit

# Subconsulta: o ORDER BY ... LIMIT fica sozinho na tabela chunks, forma que o planner
# reconhece para usar o índice HNSW (com JOIN direto ele pode preferir varrer tudo).
_SQL = """SELECT c.id, 1 - c.dist AS sim, d.source_id, d.topic, c.content
          FROM (SELECT id, document_id, content, embedding <=> %(q)s AS dist
                FROM chunks ORDER BY embedding <=> %(q)s LIMIT %(k)s) c
          JOIN documents d ON d.id = c.document_id
          ORDER BY c.dist, c.id"""


class VectorRetriever:
    name = "vector"

    def __init__(self, embeddings=None):
        self._emb = embeddings
        self.load_seconds = 0.0

    def _embeddings(self):
        if self._emb is None:
            from src.embeddings.provider import get_embeddings
            t = time.perf_counter()
            self._emb = get_embeddings()
            self.load_seconds = time.perf_counter() - t
        return self._emb

    def embed_query(self, query: str) -> np.ndarray:
        return np.asarray(self._embeddings().embed_query(query), dtype=np.float32)

    def release(self):
        """Libera o modelo de embedding da memória."""
        self._emb = None
        import gc
        gc.collect()

    @staticmethod
    def search_by_vector(qvec: np.ndarray, k: int = 10, exact: bool = False) -> list[Hit]:
        with connect() as conn:
            if exact:  # força varredura sequencial = distância exata em todos os chunks
                conn.execute("SET LOCAL enable_indexscan = off")
            else:
                conn.execute(f"SET LOCAL hnsw.ef_search = {max(100, 2 * k)}")
            rows = conn.execute(_SQL, {"q": qvec, "k": k}).fetchall()
        return [Hit(chunk_id=r[0], score=float(r[1]), rank=i, source_id=r[2], topic=r[3], content=r[4])
                for i, r in enumerate(rows, start=1)]

    def search(self, query: str, k: int = 10) -> list[Hit]:
        return self.search_by_vector(self.embed_query(query), k)
