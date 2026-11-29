"""Reranking com cross-encoder multilíngue (BAAI/bge-reranker-v2-m3).

Diferença para o embedding (bi-encoder): o bi-encoder gera UM vetor por texto, pergunta e
chunk separados, e compara por cosseno — rápido, mas a pergunta nunca "vê" o chunk. O
cross-encoder lê o PAR (pergunta, chunk) junto, com atenção cruzada entre as palavras:
muito mais preciso, mas custa uma passada do modelo POR CHUNK. Por isso só reordena os
top-N candidatos do híbrido (RERANK_DEPTH, padrão 20), nunca a base inteira.

Por que este modelo: multilíngue (mesma base XLM-RoBERTa do BGE-M3), então entende pergunta
em PT contra chunk em EN — um reranker só-inglês (ms-marco-MiniLM) repetiria o erro do
MiniLM no embedding. ~568M parâmetros, ~2,3 GB em fp32.

O custo é o ponto do lab: é o estágio mais caro por pergunta (medido em latência/CPU).
Medido na VPS (2 vCPU): ~3,6 s por par → 107 s/pergunta com 30 candidatos. Por isso o lab
compara DOIS rerankers (opção A, decidida com o usuário):
  referência: BAAI/bge-reranker-v2-m3            (568M, XLM-R large)  RERANKER_MODEL
  leve:       cross-encoder/mmarco-mMiniLMv2-L12-H384-v1 (118M, mMARCO, 14 línguas incl. PT)
                                                                       RERANKER_LITE_MODEL
O leve foi treinado em pares monolíngues traduzidos (pergunta e passagem na MESMA língua);
o cenário do lab é cross-lingual (PT → EN) — se ele aguenta isso é uma das perguntas.
"""
import time
from dataclasses import replace

from src.config import env
from src.retrieval.base import Hit, rerank_positions


class Reranker:
    name = "rerank"

    def __init__(self, model_name: str | None = None, max_length: int = 512, label: str = "rerank"):
        from sentence_transformers import CrossEncoder
        self.name = label
        self.model_name = model_name or env("RERANKER_MODEL", "BAAI/bge-reranker-v2-m3")
        t = time.perf_counter()
        self.model = CrossEncoder(self.model_name, max_length=max_length, device="cpu")
        self.load_seconds = time.perf_counter() - t

    def release(self):
        self.model = None
        import gc
        gc.collect()

    def rerank(self, query: str, hits: list[Hit], top: int | None = None) -> list[Hit]:
        if not hits:
            return []
        scores = self.model.predict([(query, h.content) for h in hits],
                                    batch_size=int(env("RERANK_BATCH_SIZE", "8")))
        order = sorted(range(len(hits)), key=lambda i: (-float(scores[i]), hits[i].chunk_id))[:top]
        out = [replace(hits[i], score=float(scores[i]),
                       extra={**hits[i].extra, "rank_before_rerank": hits[i].rank}) for i in order]
        return rerank_positions(out)
