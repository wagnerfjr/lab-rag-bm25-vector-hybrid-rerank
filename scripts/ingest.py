"""FASE 2 — Indexação: snapshots (data/raw/) -> chunks -> embeddings -> PostgreSQL.

Lê SOMENTE os snapshots gerados por `scripts/collect.py` (corpus congelado); não acessa
a internet. É idempotente e retomável: documento com texto E chunks idênticos é pulado (SKIP),
então se a execução cair no meio, basta rodar de novo — continua de onde parou.
Chunks cujo texto já tem embedding na base são reaproveitados (só o que é novo vai ao modelo).
ATENÇÃO: não rode duas instâncias ao mesmo tempo (não há lock; ambas embedariam tudo).

Uso:
  python scripts/ingest.py
"""
import time
from collections import Counter
from pathlib import Path

import yaml
from tqdm import tqdm

from src.config import env
from src.ingestion.repository import save_document_and_chunks
from src.ingestion.snapshot import load_snapshot
from src.ingestion.splitter import split_text


class LazyEmbeddings:
    """Só carrega o modelo (~40 s para o BGE-M3) se houver algo para embedar."""

    def __init__(self):
        self._emb = None
        self.load_seconds = 0.0

    def _get(self):
        if self._emb is None:
            from src.embeddings.provider import get_embeddings
            t = time.time()
            self._emb = get_embeddings()
            self.load_seconds = time.time() - t
            tqdm.write(f"Modelo carregado em {self.load_seconds:.1f}s")
        return self._emb

    def embed_documents(self, texts):
        return self._get().embed_documents(texts)


def main():
    sources = yaml.safe_load(Path("config/sources.yaml").read_text(encoding="utf-8"))["sources"]
    print(f"Fontes: {len(sources)} | embeddings: {env('EMBEDDING_MODEL')} "
          f"(dim={env('EMBEDDING_DIMENSION')}) | chunk={env('CHUNK_SIZE')}/{env('CHUNK_OVERLAP')}\n")
    t0 = time.time()
    embeddings = LazyEmbeddings()
    summary, total_chunks, embedded = Counter(), 0, 0

    for source in tqdm(sources, desc="Indexação"):
        try:
            doc = load_snapshot(source)
            chunks = split_text(doc.page_content)
            if not chunks:
                tqdm.write(f"[VAZIO  ] {source['id']}: sem chunks")
                summary["vazio"] += 1
                continue
            t = time.time()
            doc_id, count, status, n_new = save_document_and_chunks(source, doc, chunks, embeddings)
            summary[status] += 1
            total_chunks += count
            embedded += n_new
            reused = f", reaproveitados={count - n_new}" if status != "skip" else ""
            tqdm.write(f"[{status.upper():<7}] {source['id']}: document_id={doc_id}, "
                       f"chunks={count}{reused}, {time.time() - t:.1f}s")
        except Exception as exc:
            summary["erro"] += 1
            tqdm.write(f"[ERRO   ] {source['id']}: {exc}")

    elapsed = time.time() - t0
    rate = (elapsed - embeddings.load_seconds) / embedded if embedded else 0
    print(f"\nResumo: {dict(summary)} | chunks na base: {total_chunks} | embedados agora: {embedded} "
          f"({rate:.2f} s/chunk) | carga do modelo: {embeddings.load_seconds:.1f}s | total: {elapsed:.0f}s")


if __name__ == "__main__":
    main()
