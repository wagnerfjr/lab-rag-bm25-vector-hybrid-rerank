"""Etapa 9 — Pooling do gabarito (estilo TREC).

Problema: para medir Recall@K precisamos saber TODOS os chunks relevantes de cada pergunta.
Ler 3.080 chunks × 30 perguntas é inviável; marcar só o que UM retriever traz enviesa o
gabarito a favor dele (o que os outros acham e ele não acha vira "irrelevante").

Pooling: une o top-POOL_DEPTH de CADA estratégia (bm25, vector, hybrid, hybrid_rerank,
hybrid_rerank_lite) + "sementes" (chunks dos documentos esperados que contêm as
seed_phrases do questions_v1.yaml — garante o chunk certo no pool mesmo que TODAS as
estratégias o percam). Só os chunks do pool são julgados; fora do pool = não relevante
(limitação conhecida do método, reduzida pela profundidade e pela diversidade das 5 runs).

Saídas:
  data/evaluation/pool_v1.json        candidatos por pergunta (com texto completo) para julgar
  results/runs_pooling_v1.json        rankings top-20 de cada estratégia + latências + config
                                      (reaproveitáveis nas métricas sem rodar o reranker de novo)

Uso: python scripts/pool_candidates.py            (~40 min: o reranker de referência domina)
     python scripts/pool_candidates.py --v2       (v2: questions_v2.yaml -> pool_v2.json /
                                                   runs_pooling_v2.json; 273 perguntas, horas)
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

from src.config import env
from src.db import connect
from src.retrieval.runner import STRATEGIES, run_strategies

VERSION = "v2" if "--v2" in sys.argv else "v1"
QUESTIONS = Path(f"data/evaluation/questions_{VERSION}.yaml")
POOL_OUT = Path(f"data/evaluation/pool_{VERSION}.json")
RUNS_OUT = Path(f"results/runs_pooling_{VERSION}.json")
POOL_DEPTH = int(env("POOL_DEPTH", "10"))
RUN_KEEP = 20


def seed_chunks(conn, sources: list[str], phrase: str) -> list[int]:
    like = "%" + phrase.replace("\\", "\\\\").replace("%", r"\%").replace("_", r"\_") + "%"
    rows = conn.execute(
        """SELECT c.id FROM chunks c JOIN documents d ON d.id = c.document_id
           WHERE d.source_id = ANY(%s)
             AND regexp_replace(c.content, '\\s+', ' ', 'g') ILIKE %s ESCAPE '\\'""",
        (sources, like)).fetchall()
    return [r[0] for r in rows]


def main():
    questions = yaml.safe_load(QUESTIONS.read_text(encoding="utf-8"))["questions"]
    texts = [q["question"] for q in questions]
    res, lat, info = run_strategies(texts, use_rerank="--no-rerank" not in sys.argv)

    pool, seed_misses = {}, []
    with connect() as conn:
        for q in questions:
            found: dict[int, dict] = {}
            for s in STRATEGIES:
                for h in res[q["question"]].get(s, [])[:POOL_DEPTH]:
                    found.setdefault(h.chunk_id, {"found_by": {}, "seeds": []})["found_by"][s] = h.rank
            for phrase in q.get("seed_phrases") or []:
                ids = seed_chunks(conn, q["expected_sources"], phrase)
                if not ids:
                    seed_misses.append(f"{q['id']}: {phrase!r}")
                for cid in ids:
                    found.setdefault(cid, {"found_by": {}, "seeds": []})["seeds"].append(phrase)
            rows = conn.execute(
                """SELECT c.id, c.content_hash, d.source_id, c.chunk_index, c.content
                   FROM chunks c JOIN documents d ON d.id = c.document_id WHERE c.id = ANY(%s)""",
                (list(found),)).fetchall()
            cands = [{"chunk_id": r[0], "content_hash": r[1], "source_id": r[2], "chunk_index": r[3],
                      **found[r[0]], "content": r[4]} for r in rows]
            # ordem de leitura: sementes e documentos esperados primeiro, depois por nº de estratégias
            cands.sort(key=lambda c: (not c["seeds"], c["source_id"] not in q["expected_sources"],
                                      -len(c["found_by"]), c["source_id"], c["chunk_index"]))
            pool[q["id"]] = {k: q[k] for k in ("question", "category", "answerable", "expected_sources")} | \
                {"candidates": cands}

    meta = {"created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "embedding_model": env("EMBEDDING_MODEL"), "reranker": env("RERANKER_MODEL", "BAAI/bge-reranker-v2-m3"),
            "reranker_lite": env("RERANKER_LITE_MODEL", "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"),
            "pool_depth": POOL_DEPTH, "questions_file": str(QUESTIONS), **{k: v for k, v in info.items() if k != "hnsw_overlap"}}
    POOL_OUT.write_text(json.dumps({"_meta": meta, **pool}, ensure_ascii=False, indent=1), encoding="utf-8")
    RUNS_OUT.parent.mkdir(exist_ok=True)
    RUNS_OUT.write_text(json.dumps({
        "_meta": meta, "_latency_ms": lat, "_hnsw_overlap": info["hnsw_overlap"],
        **{q["id"]: {s: [{"rank": h.rank, "chunk_id": h.chunk_id, "score": h.score, **h.extra}
                         for h in res[q["question"]].get(s, [])[:RUN_KEEP]] for s in STRATEGIES}
           for q in questions}}, ensure_ascii=False, indent=1), encoding="utf-8")

    sizes = [len(p["candidates"]) for p in pool.values()]
    print(f"\nPool: {sum(sizes)} candidatos em {len(pool)} perguntas "
          f"(min {min(sizes)}, média {sum(sizes) / len(sizes):.1f}, max {max(sizes)}) | profundidade {POOL_DEPTH}")
    for qid, p in pool.items():
        seeds = sum(1 for c in p["candidates"] if c["seeds"])
        seeds_found = sum(1 for c in p["candidates"] if c["seeds"] and c["found_by"])
        print(f"  {qid} [{p['category']:<13}] {len(p['candidates']):>3} candidatos | sementes {seeds} "
              f"(achadas por alguma estratégia: {seeds_found})")
    print(f"Sementes sem chunk correspondente: {seed_misses or 'nenhuma'}")
    print(f"Arquivos: {POOL_OUT} | {RUNS_OUT}")


if __name__ == "__main__":
    main()
