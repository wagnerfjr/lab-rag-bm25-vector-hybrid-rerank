"""Gera results/answers_v1.public.jsonl: as respostas sem o campo `contexts`.

`contexts` traz o texto integral dos trechos da documentação de terceiros entregues ao gerador.
Para não redistribuir esse texto no repositório público, a versão pública guarda só os IDs dos
trechos (`chunk_ids`) e as fontes (`sources`); quem reproduzir o lab recria os textos com
scripts/collect.py + scripts/ingest.py.

Uso:  python scripts/export_public_answers.py
"""
import json
from pathlib import Path

src, dst = Path("results/answers_v1.jsonl"), Path("results/answers_v1.public.jsonl")
n = 0
with src.open(encoding="utf-8") as fi, dst.open("w", encoding="utf-8") as fo:
    for line in fi:
        if line.strip():
            row = json.loads(line)
            row.pop("contexts", None)
            fo.write(json.dumps(row, ensure_ascii=False) + "\n")
            n += 1
print(f"{n} respostas → {dst}")
