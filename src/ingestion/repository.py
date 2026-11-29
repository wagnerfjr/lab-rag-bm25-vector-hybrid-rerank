import hashlib
from psycopg.types.json import Jsonb
from src.db import connect


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def unchanged_document(url: str, content_hash: str, chunk_hashes: list[str]) -> int | None:
    """Retorna o document_id se a URL já existe com o MESMO texto E os MESMOS chunks.

    Por que importa: o gabarito do benchmark (reference_chunk_ids) aponta para IDs
    de chunks. Reingerir conteúdo idêntico com DELETE+INSERT geraria IDs novos e
    invalidaria o gabarito — além de recalcular embeddings à toa.
    Compara também os chunks: mudar o splitter com o texto intacto TEM que reindexar
    (na v1 só o hash do texto era comparado — uma mudança de chunking passaria batido).
    """
    with connect() as conn:
        row = conn.execute("SELECT id FROM documents WHERE url=%s AND content_hash=%s",
                           (url, content_hash)).fetchone()
        if not row:
            return None
        existing = [r[0] for r in conn.execute(
            "SELECT content_hash FROM chunks WHERE document_id=%s ORDER BY chunk_index", (row[0],))]
    return row[0] if existing == chunk_hashes else None


def cached_embeddings(chunk_hashes: list[str]) -> dict:
    """Embeddings já calculados para chunks com o mesmo texto (qualquer documento).

    Válido porque a tabela guarda um único modelo (provider.py checa a dimensão no startup).
    Numa re-chunkagem, a maioria dos chunks não muda: só os novos vão para o modelo.
    """
    with connect() as conn:
        rows = conn.execute(
            """SELECT DISTINCT ON (content_hash) content_hash, embedding FROM chunks
               WHERE content_hash = ANY(%s) AND embedding IS NOT NULL""", (chunk_hashes,)).fetchall()
    return dict(rows)


def save_document_and_chunks(source, doc, chunks, embeddings):
    """Grava documento + chunks. Retorna (document_id, n_chunks, status, n_embedados).

    status: "skip" (texto e chunks idênticos, nada tocado) | "new" | "updated".
    """
    content = doc.page_content
    content_hash = sha256(content)
    chunk_hashes = [sha256(c.page_content) for c in chunks]

    existing_id = unchanged_document(source["url"], content_hash, chunk_hashes)
    if existing_id is not None:
        return existing_id, len(chunks), "skip", 0

    title = doc.metadata.get("title") or source["id"]
    cache = cached_embeddings(chunk_hashes)
    missing = [i for i, h in enumerate(chunk_hashes) if h not in cache]
    fresh = embeddings.embed_documents([chunks[i].page_content for i in missing]) if missing else []
    fresh_by_index = dict(zip(missing, fresh))
    vectors = [cache[h] if h in cache else fresh_by_index[i] for i, h in enumerate(chunk_hashes)]

    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM documents WHERE url=%s", (source["url"],))
            status = "updated" if cur.fetchone() else "new"
            cur.execute(
                """INSERT INTO documents(source_id,url,title,topic,content_hash,metadata)
                   VALUES (%s,%s,%s,%s,%s,%s)
                   ON CONFLICT(url) DO UPDATE SET
                     source_id=EXCLUDED.source_id, title=EXCLUDED.title,
                     topic=EXCLUDED.topic, content_hash=EXCLUDED.content_hash,
                     fetched_at=NOW(), metadata=EXCLUDED.metadata
                   RETURNING id""",
                (source["id"], source["url"], title, source.get("topic"),
                 content_hash, Jsonb(doc.metadata)),
            )
            document_id = cur.fetchone()[0]
            # Conteúdo mudou: os chunks antigos não valem mais (e o gabarito que
            # apontava para eles precisa ser revisado).
            cur.execute("DELETE FROM chunks WHERE document_id=%s", (document_id,))
            for i, (chunk, vector) in enumerate(zip(chunks, vectors)):
                cur.execute(
                    """INSERT INTO chunks
                       (document_id,chunk_index,content,content_hash,token_count_estimate,embedding,metadata)
                       VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                    (document_id, i, chunk.page_content, chunk_hashes[i],
                     max(1, len(chunk.page_content) // 4), vector,
                     Jsonb({"topic": source.get("topic"), "source_url": source["url"],
                            "start_index": chunk.metadata.get("start_index")})),
                )
        conn.commit()
    return document_id, len(chunks), status, len(missing)
