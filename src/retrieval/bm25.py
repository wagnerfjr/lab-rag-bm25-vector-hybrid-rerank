"""BM25 lexical (Okapi, rank_bm25). Não usa embeddings.

Índice em memória sobre todos os chunks (3.080 → ~1 s para montar). k1=1.5, b=0.75
(padrão do rank_bm25 e da literatura).

O TOKENIZADOR é a decisão que mais pesa no BM25 em documentação técnica. Objetivo do lab:
dar ao BM25 sua vantagem natural em identificadores — então tratamos código com cuidado:

  "langgraph.checkpoint.postgres.PostgresSaver"
      -> langgraph.checkpoint.postgres.postgressaver   (identificador inteiro: casa exato)
         langgraph, checkpoint, postgres, postgressaver, saver   (partes: casa parcial)
  "create_react_agent" -> create_react_agent, create, react, agent
  "PostgresSaver"      -> postgressaver, postgres, saver          (camelCase)

Sem stemming: o corpus é inglês e as perguntas são em português; um stemmer inglês não
ajudaria as perguntas (e um português não ajudaria os documentos). Stopwords EN+PT
pequenas, para palavras como "como", "the", "de" não pontuarem.
"""
import re
import time

from rank_bm25 import BM25Okapi

from src.db import connect
from src.retrieval.base import Hit

STOPWORDS = set("""
a an and are as at be but by for from has have how i in is it its of on or that the this to was
were what when where which who why will with you your can do does not no if then than so into
o os as um uma uns umas e é de do da dos das em no na nos nas por para com sem que qual quais
como quando onde porque por que se ao aos à às ou mais menos ser ter há eu ele ela isso esse essa
este esta meu minha seu sua me te lhe nao não sim
""".split())

_TOKEN = re.compile(r"\w[\w.$-]*", re.UNICODE)
_CAMEL = re.compile(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|\d+")


def tokenize(text: str) -> list[str]:
    out: list[str] = []
    for raw in _TOKEN.findall(text):
        raw = raw.rstrip(".-$")
        if not raw:
            continue
        whole = raw.lower()
        # camelCase só em ASCII: em "diferença" o regex [a-z] partiria em "diferen" + "a"
        parts = [p for seg in re.split(r"[._$-]+", raw) if seg
                 for p in ((_CAMEL.findall(seg) if seg.isascii() else None) or [seg])]
        terms = {whole} | ({p.lower() for p in parts} if len(parts) > 1 else set())
        # camelCase sem separador também gera o identificador colado de cada segmento
        terms |= {seg.lower() for seg in re.split(r"[._$-]+", raw) if seg}
        out.extend(t for t in terms if len(t) > 1 and t not in STOPWORDS)
    return out


class BM25Retriever:
    name = "bm25"

    def __init__(self):
        t = time.perf_counter()
        with connect() as conn:
            rows = conn.execute(
                """SELECT c.id, d.source_id, d.topic, c.content
                   FROM chunks c JOIN documents d ON d.id = c.document_id ORDER BY c.id""").fetchall()
        if not rows:
            raise RuntimeError("Nenhum chunk encontrado. Execute a ingestão primeiro.")
        self.rows = rows
        self.index = BM25Okapi([tokenize(r[3]) for r in rows])
        self.build_seconds = time.perf_counter() - t

    def search(self, query: str, k: int = 10) -> list[Hit]:
        scores = self.index.get_scores(tokenize(query))
        top = sorted(range(len(scores)), key=scores.__getitem__, reverse=True)[:k]
        return [Hit(chunk_id=self.rows[i][0], score=float(scores[i]), rank=r,
                    source_id=self.rows[i][1], topic=self.rows[i][2], content=self.rows[i][3])
                for r, i in enumerate(top, start=1) if scores[i] > 0]
