"""Raio-x da base: volume, distribuição de tamanho e checagens de qualidade.

Uso:
  python scripts/inspect_db.py            # estatísticas via SQL
  python scripts/inspect_db.py --tokens   # + contagem real de tokens do modelo de embedding
"""
import sys

from src.config import env
from src.db import connect

with connect() as conn:
    q = lambda sql, *a: conn.execute(sql, a).fetchall()
    docs = q("SELECT COUNT(*) FROM documents")[0][0]
    chunks = q("SELECT COUNT(*) FROM chunks")[0][0]
    print(f"Documentos: {docs}\nChunks: {chunks}")
    if chunks == 0:
        sys.exit(0)

    print("\nPor tema (documentos / chunks):")
    for topic, d, c in q("""SELECT COALESCE(d.topic,'sem_tema'), COUNT(DISTINCT d.id), COUNT(c.id)
                            FROM documents d LEFT JOIN chunks c ON c.document_id=d.id
                            GROUP BY 1 ORDER BY 1"""):
        print(f"  {topic:<18} {d:>3} / {c:>4}")

    mn, p50, avg, p95, mx = q("""SELECT MIN(length(content)),
                                 percentile_cont(0.5) WITHIN GROUP (ORDER BY length(content))::int,
                                 AVG(length(content))::int,
                                 percentile_cont(0.95) WITHIN GROUP (ORDER BY length(content))::int,
                                 MAX(length(content)) FROM chunks""")[0]
    print(f"\nTamanho dos chunks (chars): min={mn} p50={p50} média={avg} p95={p95} max={mx}")

    no_emb = q("SELECT COUNT(*) FROM chunks WHERE embedding IS NULL")[0][0]
    dup = q("""SELECT COALESCE(SUM(n-1),0) FROM
               (SELECT COUNT(*) n FROM chunks GROUP BY content_hash HAVING COUNT(*)>1) t""")[0][0]
    heading = q("SELECT COUNT(*) FROM chunks WHERE ltrim(content) LIKE '#%%'")[0][0]
    tiny = q("SELECT COUNT(*) FROM chunks WHERE length(content) < 100")[0][0]
    dims = q("SELECT DISTINCT vector_dims(embedding) FROM chunks WHERE embedding IS NOT NULL")
    print(f"Sem embedding: {no_emb} | duplicados exatos: {dup} | começam com título: "
          f"{heading} ({heading/chunks:.0%}) | muito curtos (<100 chars): {tiny}")
    print(f"Dimensão dos vetores: {[d[0] for d in dims]} (esperado: {env('EMBEDDING_DIMENSION')})")

    if "--tokens" in sys.argv and env("EMBEDDING_PROVIDER") == "sentence-transformers":
        # Modelos de embedding TRUNCAM silenciosamente o que passa do limite:
        # o fim do chunk simplesmente não entra no vetor (mas entra no BM25!).
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer(env("EMBEDDING_MODEL"))
        limit = model.max_seq_length
        texts = [r[0] for r in q("SELECT content FROM chunks ORDER BY id")]
        lens = [len(model.tokenizer(t, add_special_tokens=True)["input_ids"]) for t in texts]
        over = sum(l > limit for l in lens)
        lens_sorted = sorted(lens)
        print(f"\nTokens ({env('EMBEDDING_MODEL')}, limite {limit}): "
              f"p50={lens_sorted[len(lens)//2]} p95={lens_sorted[int(len(lens)*0.95)]} max={max(lens)}")
        print(f"Chunks truncados no embedding: {over} de {len(lens)} ({over/len(lens):.0%})")
