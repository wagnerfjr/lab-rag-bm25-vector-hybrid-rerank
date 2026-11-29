"""Estima o corpus ANTES de ingerir: baixa cada fonte, extrai, faz o chunking e conta.

Não gera embeddings nem toca no banco. Serve para equilibrar os temas por nº de chunks
e achar fontes problemáticas (página vazia/JS, redirecionamento, erro HTTP).

Uso:
  python scripts/estimate_corpus.py config/sources.candidate.yaml
Saída: tabela por fonte + totais por tema; CSV em results/corpus_estimate.csv
"""
import csv
import sys
import time
from collections import defaultdict
from pathlib import Path

import requests
import yaml

from src.config import env
from src.ingestion.cleaner import clean_text
from src.ingestion.loader import USER_AGENT, html_to_structured_text
from src.ingestion.splitter import split_text


def main():
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "config/sources.yaml")
    sources = yaml.safe_load(path.read_text(encoding="utf-8"))["sources"]
    delay = float(env("REQUEST_DELAY_SECONDS", "1.0"))
    rows = []
    for i, s in enumerate(sources, 1):
        row = {"id": s["id"], "topic": s["topic"], "url": s["url"], "status": "", "final_url": "",
               "chars": 0, "chunks": 0, "flag": ""}
        try:
            r = requests.get(s["url"], headers={"User-Agent": USER_AGENT}, timeout=30)
            row["status"], row["final_url"] = r.status_code, r.url
            if r.status_code == 200:
                text = clean_text(html_to_structured_text(r.text)[0])
                row["chars"], row["chunks"] = len(text), len(split_text(text)) if text else 0
                if row["chars"] < 800:
                    row["flag"] = "POUCO TEXTO (JS?)"
                elif r.url.rstrip("/") != s["url"].rstrip("/"):
                    row["flag"] = "REDIRECT"
            else:
                row["flag"] = f"HTTP {r.status_code}"
        except Exception as exc:
            row["flag"] = f"ERRO {type(exc).__name__}"
        rows.append(row)
        print(f"[{i:>3}/{len(sources)}] {row['topic']:<22} {row['id']:<22} {row['chars']:>6} chars "
              f"{row['chunks']:>3} chunks {row['flag']}", flush=True)
        time.sleep(delay)

    by_topic = defaultdict(lambda: [0, 0, 0])
    for r in rows:
        t = by_topic[r["topic"]]
        t[0] += 1
        t[1] += r["chunks"]
        t[2] += bool(r["flag"] and r["flag"] != "REDIRECT")
    total = sum(v[1] for v in by_topic.values())
    print(f"\n{'tema':<22} {'docs':>4} {'chunks':>6} {'%':>5} {'problemas':>9}")
    for topic, (d, c, p) in sorted(by_topic.items()):
        print(f"{topic:<22} {d:>4} {c:>6} {c / max(total, 1):>5.0%} {p:>9}")
    print(f"{'TOTAL':<22} {len(rows):>4} {total:>6}")

    out = Path("results/corpus_estimate.csv")
    out.parent.mkdir(exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"\nCSV: {out}")


if __name__ == "__main__":
    main()
