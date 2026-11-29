"""Snapshot do corpus: o texto EXTRAÍDO de cada fonte, salvo no momento da coleta.

Por quê: páginas de documentação mudam toda semana. Sem snapshot, rodar o benchmark de
novo daqui a um mês usaria outro corpus — e o gabarito (reference_chunk_ids) deixaria de
valer. Com snapshot, `ingest.py --offline` reconstrói exatamente o mesmo corpus.

Formato: data/raw/<source_id>.md
  ---
  id / url / topic / title / fetched_at / content_sha256
  ---
  <texto extraído e limpo, exatamente o que vai para o splitter>
"""
import hashlib
from datetime import datetime, timezone
from pathlib import Path

from langchain_core.documents import Document

SNAPSHOT_DIR = Path("data/raw")


def _path(source_id: str) -> Path:
    return SNAPSHOT_DIR / f"{source_id}.md"


def snapshot_exists(source: dict) -> bool:
    return _path(source["id"]).exists()


def save_snapshot(source: dict, doc: Document) -> Path:
    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
    content = doc.page_content
    header = {
        "id": source["id"],
        "url": source["url"],
        "topic": source.get("topic", ""),
        "title": (doc.metadata.get("title") or "").replace("\n", " "),
        # Re-limpeza offline (collect.py --from-snapshots) preserva a data da coleta original.
        "fetched_at": doc.metadata.get("fetched_at") or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "content_sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
    }
    lines = ["---", *(f"{k}: {v}" for k, v in header.items()), "---", ""]
    path = _path(source["id"])
    path.write_text("\n".join(lines) + content, encoding="utf-8")
    return path


def load_snapshot(source: dict) -> Document:
    path = _path(source["id"])
    if not path.exists():
        raise FileNotFoundError(f"Sem snapshot para {source['id']} ({path}). Rode sem --offline primeiro.")
    raw = path.read_text(encoding="utf-8")
    _, header, content = raw.split("---\n", 2)
    meta = dict(line.split(": ", 1) for line in header.strip().splitlines() if ": " in line)
    content = content.lstrip("\n")
    if hashlib.sha256(content.encode("utf-8")).hexdigest() != meta.get("content_sha256"):
        raise ValueError(f"Snapshot {path} foi alterado (hash não confere).")
    return Document(page_content=content,
                    metadata={"source": meta["url"], "title": meta.get("title") or None,
                              "fetched_at": meta.get("fetched_at")})
