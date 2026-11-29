"""FASE 1 — Coleta: baixa as fontes, extrai, limpa, remove boilerplate e salva snapshots.

Separar coleta (online) de indexação (offline) traz duas vantagens:
  1. A limpeza de boilerplate precisa ver TODOS os documentos de um site antes de
     decidir o que é interface repetida — impossível documento a documento.
  2. O corpus fica congelado em data/raw/: a indexação (ingest.py) e qualquer rerun
     futuro do benchmark usam exatamente o mesmo texto, mesmo que os sites mudem.

Uso:
  python scripts/collect.py                   # coleta tudo do config/sources.yaml (online)
  python scripts/collect.py --from-snapshots  # NÃO baixa nada: reaplica a limpeza aos snapshots
                                              # existentes (mantém o fetched_at original)
Saída: data/raw/<id>.md (snapshots) + results/collect_report.csv
"""
import csv
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlparse

import yaml
from tqdm import tqdm

from src.config import env
from src.ingestion.boilerplate import drop_ui_blocks, trim_edges
from src.ingestion.cleaner import clean_text
from src.ingestion.loader import load_url
from src.ingestion.snapshot import load_snapshot, save_snapshot
from src.ingestion.splitter import split_text


def main():
    sources = yaml.safe_load(Path("config/sources.yaml").read_text(encoding="utf-8"))["sources"]
    delay = float(env("REQUEST_DELAY_SECONDS", "1.0"))
    t0 = time.time()

    offline = "--from-snapshots" in sys.argv
    fetched, errors, ui_removed = {}, {}, 0
    for s in tqdm(sources, desc="Re-limpeza" if offline else "Coleta"):
        try:
            doc = load_snapshot(s) if offline else load_url(s["url"])
            doc.page_content, dropped = drop_ui_blocks(clean_text(doc.page_content))
            ui_removed += len(dropped)
            fetched[s["id"]] = (s, doc)
        except Exception as exc:
            errors[s["id"]] = str(exc)
            tqdm.write(f"[ERRO] {s['id']}: {exc}")
        if not offline:
            time.sleep(delay)
    print(f"Blocos de UI removidos no meio do texto: {ui_removed}")

    cleaned, removed = trim_edges({sid: (s["url"], d.page_content) for sid, (s, d) in fetched.items()})

    rows, by_topic = [], defaultdict(lambda: [0, 0])
    for sid, (s, doc) in fetched.items():
        before = len(doc.page_content)
        doc.page_content = cleaned[sid]
        if not doc.page_content.strip():
            errors[sid] = "vazio após limpeza"
            continue
        save_snapshot(s, doc)
        n_chunks = len(split_text(doc.page_content))
        by_topic[s["topic"]][0] += 1
        by_topic[s["topic"]][1] += n_chunks
        rows.append({"id": sid, "topic": s["topic"], "chars_before": before,
                     "chars_after": len(doc.page_content), "removed_blocks": len(removed[sid]),
                     "chunks": n_chunks})

    # Quais blocos foram removidos, por site (bom para conferir e para o post)
    print("\nBoilerplate removido (top 6 blocos por site):")
    per_domain = defaultdict(Counter)
    for sid, blocks in removed.items():
        domain = urlparse(fetched[sid][0]["url"]).netloc
        per_domain[domain].update(b[:70].replace("\n", " ") for b in blocks)
    for domain, cnt in sorted(per_domain.items()):
        if cnt:
            print(f"  {domain}:")
            for block, k in cnt.most_common(6):
                print(f"     {k:>3}x  {block}")

    total = sum(c for _, c in by_topic.values())
    print(f"\n{'tema':<22} {'docs':>4} {'chunks':>6} {'%':>5}")
    for topic, (d, c) in sorted(by_topic.items()):
        print(f"{topic:<22} {d:>4} {c:>6} {c / max(total, 1):>5.0%}")
    print(f"{'TOTAL':<22} {len(rows):>4} {total:>6}")
    removed_chars = sum(r["chars_before"] - r["chars_after"] for r in rows)
    print(f"\nSnapshots: {len(rows)} em data/raw/ | erros: {len(errors)} {list(errors)[:5]} | "
          f"boilerplate removido: {removed_chars} chars | tempo: {time.time() - t0:.0f}s")

    out = Path("results/collect_report.csv")
    out.parent.mkdir(exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
