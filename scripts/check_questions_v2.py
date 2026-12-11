"""v2 — valida os rascunhos de perguntas (data/evaluation/questions_v2_draft/*.yaml).

Confere:
- se cada seed_phrase existe literalmente (sem diferenciar maiúsculas, espaços normalizados) em algum expected_source;
- se os expected_sources existem no corpus;
- se não há perguntas duplicadas;
- a contagem por categoria e por tópico.

  python scripts/check_questions_v2.py
"""
from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
DRAFT = ROOT / "data" / "evaluation" / "questions_v2_draft"


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def main() -> int:
    bodies = {}
    for p in RAW.glob("*.md"):
        txt = p.read_text(encoding="utf-8")
        did = re.search(r"^id: (.+)$", txt, re.M).group(1).strip()
        bodies[did] = norm(txt.split("\n---\n", 1)[1])
    errors, qs, skipped = [], [], []
    for f in sorted(DRAFT.glob("batch_*.yaml")):
        data = yaml.safe_load(f.read_text(encoding="utf-8"))
        skipped += data.get("skipped") or []
        for q in data["questions"]:
            q["_file"] = f.name
            qs.append(q)
    seen = set()
    for q in qs:
        tag = f"{q['_file']}:{q.get('passage')}"
        if norm(q["question"]) in seen:
            errors.append(f"{tag} pergunta duplicada")
        seen.add(norm(q["question"]))
        if q["category"] == "unanswerable":
            continue
        for s in q["expected_sources"]:
            if s not in bodies:
                errors.append(f"{tag} fonte inexistente: {s}")
        for sp in q["seed_phrases"]:
            if not any(norm(sp) in bodies.get(s, "") for s in q["expected_sources"]):
                errors.append(f"{tag} seed não encontrada: {sp!r}")
        if not q["seed_phrases"]:
            errors.append(f"{tag} sem seed_phrases")
    print(f"{len(qs)} perguntas | puladas: {len(skipped)}")
    print("categorias:", dict(Counter(q["category"] for q in qs)))
    print("tópicos:   ", dict(Counter(q["topic"] for q in qs)))
    for e in errors:
        print("ERRO", e)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
