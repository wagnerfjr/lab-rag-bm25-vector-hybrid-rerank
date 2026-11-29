from pathlib import Path
from src.db import connect

schema = Path("database/schema.sql").read_text(encoding="utf-8")
with connect() as conn:
    conn.execute(schema)
    conn.commit()
print("Schema inicializado.")
