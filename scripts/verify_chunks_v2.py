"""v2 — confere se a reinstalação reproduziu os MESMOS chunks do v1.

Os chunk_ids (BIGSERIAL) mudam a cada instalação, então a comparação é pelo conteúdo:
(source_id, chunk_index, content_hash). Se todos os chunks citados no gabarito v1 existem iguais no
banco novo, o gabarito v1 continua válido (só os ids mudam, e o build_judgments_v2.py casa por hash).

Passo 1 (no servidor, dentro do container):  python scripts/verify_chunks_v2.py --export
          -> results/chunks_v2.tsv  (source_id, chunk_index, content_hash, chunk_id)
Passo 2 (local, com o pool_v1.json):         python scripts/verify_chunks_v2.py
"""
import json
import sys
from collections import Counter
from pathlib import Path

import yaml

TSV = Path("results/chunks_v2.tsv")


def export():
    from src.db import connect
    with connect() as conn:
        rows = conn.execute("""SELECT d.source_id, c.chunk_index, c.content_hash, c.id
                               FROM chunks c JOIN documents d ON d.id = c.document_id
                               ORDER BY d.source_id, c.chunk_index""").fetchall()
    TSV.parent.mkdir(exist_ok=True)
    TSV.write_text("".join(f"{s}\t{i}\t{h}\t{cid}\n" for s, i, h, cid in rows), encoding="utf-8")
    print(f"{TSV}: {len(rows)} chunks de {len({r[0] for r in rows})} documentos")


def verify():
    rows = [line.split("\t") for line in TSV.read_text(encoding="utf-8").splitlines()]
    by_hash = {h: (s, int(i)) for s, i, h, _ in rows}
    print(f"Banco novo: {len(rows)} chunks, {len({r[0] for r in rows})} documentos, "
          f"{len(by_hash)} hashes distintos")
    pool = json.loads(Path("data/evaluation/pool_v1.json").read_text(encoding="utf-8"))
    pool.pop("_meta")
    judg = yaml.safe_load(Path("data/evaluation/judgments_v1.yaml").read_text(encoding="utf-8"))["judgments"]
    checks = Counter()
    problems = []
    for qid, p in pool.items():
        for c in p["candidates"]:
            got = by_hash.get(c["content_hash"])
            if got is None:
                checks["pool_v1_missing"] += 1
                problems.append(f"{qid} pool: {c['source_id']}#{c['chunk_index']} sumiu")
            elif got != (c["source_id"], c["chunk_index"]):
                checks["pool_v1_moved"] += 1
                problems.append(f"{qid} pool: {c['source_id']}#{c['chunk_index']} agora em {got}")
            else:
                checks["pool_v1_ok"] += 1
    for qid, j in judg.items():
        for r in j["relevant"]:
            ok = by_hash.get(r["content_hash"]) == (r["source_id"], r["chunk_index"])
            checks["judgments_v1_ok" if ok else "judgments_v1_bad"] += 1
    print("Resultado:", dict(checks))
    for p in problems[:20]:
        print("  ", p)
    return 0 if not problems and not checks["judgments_v1_bad"] else 1


if __name__ == "__main__":
    if "--export" in sys.argv:
        export()
    else:
        sys.exit(verify())
