"""Compara o chunking ANTES (pipeline do bootstrap) vs DEPOIS (extração estruturada).

Uso:
  python scripts/compare_chunking.py                 # todas as fontes do sources.yaml
  python scripts/compare_chunking.py langgraph-overview pgvector-readme
  python scripts/compare_chunking.py --show 2        # imprime 2 chunks de exemplo por pipeline

Não grava nada no banco e não gera embeddings.
"""
import re
import sys
import time
from pathlib import Path

import requests
import yaml
from bs4 import BeautifulSoup

from src.config import env
from src.ingestion.cleaner import clean_text
from src.ingestion.loader import USER_AGENT, html_to_structured_text
from src.ingestion.splitter import split_text


def legacy_pipeline(html: str) -> str:
    """Reproduz o bootstrap: WebBaseLoader (soup.get_text()) + cleaner antigo."""
    text = BeautifulSoup(html, "html.parser").get_text()
    text = BeautifulSoup(text, "html.parser").get_text(" ", strip=True)
    return re.sub(r"\s+", " ", text).strip()


def new_pipeline(html: str) -> str:
    text, _ = html_to_structured_text(html)
    return clean_text(text)


def stats(text: str) -> dict:
    chunks = split_text(text)
    n = len(chunks)
    if n == 0:
        return {"chars": len(text), "chunks": 0}
    clean_end = 0
    for c in chunks:
        end = c.metadata["start_index"] + len(c.page_content)
        nxt = text[end:end + 1]
        if nxt in ("", "\n") or c.page_content.rstrip()[-1:] in ".!?:":
            clean_end += 1
    return {
        "chars": len(text),
        "lines": text.count("\n") + 1,
        "chunks": n,
        "avg_len": sum(len(c.page_content) for c in chunks) // n,
        "starts_heading": sum(c.page_content.lstrip().startswith("#") for c in chunks) / n,
        "clean_end": clean_end / n,
        "samples": chunks,
    }


def main():
    args = sys.argv[1:]
    show = 0
    if "--show" in args:
        i = args.index("--show")
        show = int(args[i + 1])
        args = args[:i] + args[i + 2:]

    sources = yaml.safe_load(Path("config/sources.yaml").read_text(encoding="utf-8"))["sources"]
    if args:
        sources = [s for s in sources if s["id"] in args]

    print(f"CHUNK_SIZE={env('CHUNK_SIZE', '900')} CHUNK_OVERLAP={env('CHUNK_OVERLAP', '150')}\n")
    header = f"{'fonte':<22} {'pipeline':<7} {'chars':>7} {'linhas':>6} {'chunks':>6} {'média':>5} {'abre c/ título':>14} {'corte limpo':>11}"
    print(header)
    print("-" * len(header))

    for src in sources:
        try:
            resp = requests.get(src["url"], headers={"User-Agent": USER_AGENT}, timeout=30)
            resp.raise_for_status()
        except Exception as exc:
            print(f"{src['id']:<22} ERRO: {exc}")
            continue

        results = {"antes": stats(legacy_pipeline(resp.text)),
                   "depois": stats(new_pipeline(resp.text))}
        for name, s in results.items():
            if not s["chunks"]:
                print(f"{src['id']:<22} {name:<7} sem chunks")
                continue
            print(f"{src['id']:<22} {name:<7} {s['chars']:>7} {s['lines']:>6} {s['chunks']:>6} "
                  f"{s['avg_len']:>5} {s['starts_heading']:>13.0%} {s['clean_end']:>11.0%}")

        for name, s in results.items():
            for c in s.get("samples", [])[:show]:
                print(f"\n  [{src['id']} | {name} | chunk {s['samples'].index(c)}]")
                print("  " + c.page_content[:400].replace("\n", "\n  ") + " ...")
        print()
        time.sleep(float(env("REQUEST_DELAY_SECONDS", "1.0")))


if __name__ == "__main__":
    main()
