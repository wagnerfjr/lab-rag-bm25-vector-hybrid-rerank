"""v2 — junta as 30 perguntas do v1 com os rascunhos validados (questions_v2_draft/)
num único data/evaluation/questions_v2.yaml.

- Q01–Q30: copiadas do questions_v1.yaml sem mudança (origin: v1).
- Q31 em diante: rascunhos do v2, na ordem dos lotes (origin: v2, com a passagem sorteada).
- Recusa duplicatas entre v1 e v2.

  python scripts/check_questions_v2.py && python scripts/build_questions_v2.py
"""
from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
EVAL = ROOT / "data" / "evaluation"
FIELDS = ["id", "origin", "category", "topic", "question", "reference_answer",
          "expected_sources", "seed_phrases", "answerable", "difficulty", "passage", "note"]

HEADER = """\
# Gabarito v2 — LAB01 (mesmo corpus congelado em 2026-11-28: 135 docs, 3.080 chunks)
#
# 273 perguntas em PORTUGUÊS sobre documentação em INGLÊS (cenário cross-lingual).
#   Q01–Q30   = as 30 do v1, sem alteração (origin: v1)
#   Q31–Q273  = novas do v2 (origin: v2), escritas a partir de passagens sorteadas com
#               seed 20261211 (scripts/sample_passages_v2.py) — 1 passagem por doc + extras
#               nos maiores docs + 45 pares do mesmo tema (perguntas relational).
#
# Motivo do v2: com 25 respondíveis, a diferença entre os dois rerankers (Δ nDCG@10 ≈ 0,04,
# desvio por pergunta ≈ 0,16) não se separava do ruído. Estimativa HEURÍSTICA de planejamento (fórmula
# normal n ≈ ((1,96+0,84)·sd/Δ)², tratando os valores do v1 como verdadeiros): ~125–170 perguntas.
# Não é uma análise formal de poder; o v2 usou 248.
#
# Campos: os mesmos do questions_v1.yaml, mais
#   origin   v1 | v2
#   passage  id da passagem sorteada que originou a pergunta (só v2)
#   note     para unanswerable: o grep que confirma a ausência no corpus
"""


def main() -> int:
    v1 = yaml.safe_load((EVAL / "questions_v1.yaml").read_text(encoding="utf-8"))["questions"]
    out, seen = [], set()
    for q in v1:
        q = dict(q, origin="v1")
        out.append(q)
        seen.add(re.sub(r"\s+", " ", q["question"]).strip().lower())
    n = len(out)
    for f in sorted((EVAL / "questions_v2_draft").glob("batch_*.yaml")):
        for d in yaml.safe_load(f.read_text(encoding="utf-8"))["questions"]:
            key = re.sub(r"\s+", " ", d["question"]).strip().lower()
            if key in seen:
                print("ERRO duplicada com o v1:", d["question"])
                return 1
            seen.add(key)
            n += 1
            q = dict(d, id=f"Q{n:02d}", origin="v2", answerable=d["category"] != "unanswerable")
            out.append(q)
    # reference_answer fica mesmo quando é null (unanswerable); os demais campos nulos saem
    ordered = [{k: q[k] for k in FIELDS
                if k in q and (q[k] is not None or k == "reference_answer")} for q in out]
    body = yaml.safe_dump({"questions": ordered}, allow_unicode=True, sort_keys=False, width=10_000)
    (EVAL / "questions_v2.yaml").write_text(HEADER + "\n" + body, encoding="utf-8")
    ans = [q for q in out if q["answerable"]]
    print(f"{len(out)} perguntas ({len(ans)} respondíveis) -> data/evaluation/questions_v2.yaml")
    print("categorias:", dict(Counter(q["category"] for q in out)))
    print("origem:    ", dict(Counter(q["origin"] for q in out)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
