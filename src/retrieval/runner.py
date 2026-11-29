"""Executa as 5 estratégias para uma lista de perguntas, em estágios que cabem em 4 GB.

Usado pelo smoke test (scripts/try_retrievers.py), pelo pooling do gabarito
(scripts/pool_candidates.py) e, depois, pelo benchmark.

Estágios (a ordem importa por causa da memória):
  1. BM25 (em memória)
  2. embedding de TODAS as perguntas + busca vetorial -> descarrega o BGE-M3
  3. RRF (só aritmética sobre as listas)
  4. reranker de referência -> descarrega; reranker leve -> descarrega
Os dois rerankers reordenam o MESMO top-RERANK_DEPTH do híbrido.
"""
import os
import resource
import time
from pathlib import Path

from src.config import env
from src.retrieval.bm25 import BM25Retriever
from src.retrieval.rrf import reciprocal_rank_fusion
from src.retrieval.vector import VectorRetriever

STRATEGIES = ["bm25", "vector", "hybrid", "hybrid_rerank", "hybrid_rerank_lite"]
LATENCY_KEYS = ["bm25", "embed_query", "vector_search", "hybrid_fusion", "rerank", "rerank_lite"]


def peak_mb() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024  # Linux: KB


def cpu_snapshot() -> dict:
    """Throttling do container (cgroup v2) e 'steal' do host (CPU tomada por vizinhos da VPS)."""
    snap = {}
    try:
        for line in Path("/sys/fs/cgroup/cpu.stat").read_text().splitlines():
            k, v = line.split()
            snap[k] = int(v)
    except OSError:
        pass
    try:
        f = Path("/proc/stat").read_text().splitlines()[0].split()[1:]
        snap["host_total"], snap["host_steal"] = sum(map(int, f)), int(f[7])
    except (OSError, IndexError):
        pass
    return snap


def cpu_report(a: dict, b: dict) -> str:
    d = {k: b.get(k, 0) - a.get(k, 0) for k in b}
    steal = d.get("host_steal", 0) / max(d.get("host_total", 1), 1)
    try:
        load = Path("/proc/loadavg").read_text().split()[0]
    except OSError:
        load = "?"
    return (f"load1 do host {load} | throttled {d.get('nr_throttled', '?')}/{d.get('nr_periods', '?')} períodos "
            f"({d.get('throttled_usec', 0) / 1e6:.1f}s pausado) | steal do host {steal:.1%}")


def timed(fn, *a, **kw):
    t = time.perf_counter()
    out = fn(*a, **kw)
    return out, (time.perf_counter() - t) * 1000


def run_strategies(queries: list[str], use_rerank: bool = True, lite_only: bool = False, log=print):
    """-> (res {query: {strategy: [Hit]}}, lat {stage: [ms]}, info {hnsw_overlap, config...})"""
    n_cand = int(env("RETRIEVAL_CANDIDATES", "50"))
    depth = int(env("RERANK_DEPTH", "20"))
    rrf_k = int(env("RRF_K", "60"))
    lat = {k: [] for k in LATENCY_KEYS}
    res = {q: {} for q in queries}

    bm25 = BM25Retriever()
    log(f"BM25: índice de {len(bm25.rows)} chunks em {bm25.build_seconds:.2f}s")
    for q in queries:
        res[q]["bm25"], ms = timed(bm25.search, q, n_cand)
        lat["bm25"].append(ms)
    del bm25

    import torch
    vec = VectorRetriever()
    vec.embed_query("aquecimento")  # 1ª chamada carrega o modelo; não entra na latência
    log(f"Embedding carregado em {vec.load_seconds:.1f}s | pico de RAM: {peak_mb():.0f} MB | "
        f"torch threads={torch.get_num_threads()} OMP={os.environ.get('OMP_NUM_THREADS')} cpu_count={os.cpu_count()}")
    cpu0, overlap = cpu_snapshot(), []
    for q in queries:
        qv, ms = timed(vec.embed_query, q)
        lat["embed_query"].append(ms)
        res[q]["vector"], ms = timed(vec.search_by_vector, qv, n_cand)
        lat["vector_search"].append(ms)
        exact = {h.chunk_id for h in vec.search_by_vector(qv, 10, exact=True)}
        overlap.append(len(exact & {h.chunk_id for h in res[q]["vector"][:10]}) / 10)
    log(f"CPU durante embed/busca vetorial: {cpu_report(cpu0, cpu_snapshot())}")
    vec.release()

    for q in queries:
        res[q]["hybrid"], ms = timed(reciprocal_rank_fusion,
                                     {"bm25": res[q]["bm25"], "vector": res[q]["vector"]}, rrf_k)
        lat["hybrid_fusion"].append(ms)

    if use_rerank:
        from src.retrieval.reranker import Reranker
        models = [("hybrid_rerank_lite", "rerank_lite",
                   env("RERANKER_LITE_MODEL", "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"))]
        if not lite_only:
            models.insert(0, ("hybrid_rerank", "rerank", env("RERANKER_MODEL", "BAAI/bge-reranker-v2-m3")))
        for key, lat_key, model in models:
            rr = Reranker(model, label=key)
            log(f"Reranker {rr.model_name} carregado em {rr.load_seconds:.1f}s | pico de RAM: {peak_mb():.0f} MB")
            rr.rerank("aquecimento", res[queries[0]]["hybrid"][:2])
            cpu0 = cpu_snapshot()
            for i, q in enumerate(queries, start=1):
                res[q][key], ms = timed(rr.rerank, q, res[q]["hybrid"][:depth])
                lat[lat_key].append(ms)
                if len(queries) > 6:
                    log(f"  {key}: {i}/{len(queries)} ({ms / 1000:.1f}s)")
            log(f"CPU durante {key}: {cpu_report(cpu0, cpu_snapshot())}")
            rr.release()

    info = {"hnsw_overlap": overlap, "retrieval_candidates": n_cand, "rerank_depth": depth, "rrf_k": rrf_k,
            "peak_mb": peak_mb()}
    return res, {k: v for k, v in lat.items() if v}, info
