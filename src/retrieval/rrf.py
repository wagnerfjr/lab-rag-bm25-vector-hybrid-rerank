"""Reciprocal Rank Fusion (Cormack, Clarke & Büttcher, SIGIR 2009).

    score_RRF(d) = Σ_listas 1 / (k + rank_lista(d))      k = 60

Por que RRF e não somar scores: BM25 dá 0–40, cosseno dá 0–1 — escalas incomparáveis, e
normalizar (min-max) é instável entre perguntas. RRF só usa a POSIÇÃO: um chunk em 1º no
BM25 e 10º no vetor soma 1/61 + 1/70. Documento que aparece nas duas listas sobe; o que
aparece numa só ainda entra. k=60 é o valor do artigo original; amortece a diferença entre
1º e 2º lugar para que nenhuma lista domine sozinha.

Profundidade: fundimos os top-N de cada lista (N = RETRIEVAL_CANDIDATES, padrão 50), não só
os top-K finais — senão um chunk 11º no BM25 e 11º no vetor (forte nas duas) sumiria.
"""
from dataclasses import replace

from src.retrieval.base import Hit, rerank_positions


def reciprocal_rank_fusion(rankings: dict[str, list[Hit]], k: int = 60, top: int | None = None) -> list[Hit]:
    scores: dict[int, float] = {}
    first: dict[int, Hit] = {}
    origin: dict[int, dict[str, int]] = {}
    for name, ranking in rankings.items():
        for hit in ranking:
            scores[hit.chunk_id] = scores.get(hit.chunk_id, 0.0) + 1.0 / (k + hit.rank)
            first.setdefault(hit.chunk_id, hit)
            origin.setdefault(hit.chunk_id, {})[name] = hit.rank
    # desempate determinístico: score RRF, depois menor chunk_id
    ordered = sorted(scores, key=lambda cid: (-scores[cid], cid))[:top]
    fused = [replace(first[cid], score=scores[cid], extra={"ranks": origin[cid]}) for cid in ordered]
    return rerank_positions(fused)
