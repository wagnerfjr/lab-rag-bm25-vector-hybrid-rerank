"""Interface comum dos retrievers.

Todas as estratégias devolvem a MESMA estrutura (lista de `Hit` ordenada, rank 1 = melhor).
É isso que permite comparar BM25, Vector, Hybrid e Hybrid+Rerank com as mesmas métricas
(Recall@K, MRR, NDCG@K) e o mesmo gabarito (chunk_ids).

Os scores NÃO são comparáveis entre estratégias (BM25 ~0–40, cosseno 0–1, RRF ~0,03,
cross-encoder em logits). Só o RANK importa para as métricas — e é por isso que a fusão
usa RRF (baseado em rank) e não soma de scores.
"""
from dataclasses import dataclass, field, replace

from src.db import connect


@dataclass(frozen=True)
class Hit:
    chunk_id: int
    score: float
    rank: int
    source_id: str = ""
    topic: str = ""
    content: str = ""
    extra: dict = field(default_factory=dict)  # ex.: ranks de origem no RRF, rank antes do rerank


def rerank_positions(hits: list[Hit]) -> list[Hit]:
    """Renumera rank 1..n na ordem atual."""
    return [replace(h, rank=i) for i, h in enumerate(hits, start=1)]


def fill_payload(hits: list[Hit]) -> list[Hit]:
    """Completa source_id/topic/content dos hits que só têm chunk_id (1 query só)."""
    missing = [h.chunk_id for h in hits if not h.content]
    if not missing:
        return hits
    with connect() as conn:
        rows = conn.execute(
            """SELECT c.id, d.source_id, d.topic, c.content
               FROM chunks c JOIN documents d ON d.id = c.document_id
               WHERE c.id = ANY(%s)""", (missing,)).fetchall()
    by_id = {r[0]: r for r in rows}
    return [h if h.content else replace(h, source_id=by_id[h.chunk_id][1],
                                        topic=by_id[h.chunk_id][2], content=by_id[h.chunk_id][3])
            for h in hits]
