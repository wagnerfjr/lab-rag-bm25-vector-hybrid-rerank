"""v2 — monta o gabarito (qrels) data/evaluation/judgments_v2.yaml a partir do pool julgado.

Origem de cada nota:
  author_v1  Q01–Q30, chunk que já estava no pool v1: nota do gabarito v1 (revisado pelo autor),
             casada por content_hash (os chunk_ids mudaram na reinstalação da VPS)
  llm        todo o resto das perguntas com resposta (results/judge_v2.jsonl)
  rule       perguntas sem resposta: nenhum chunk relevante, por construção (grep)

Também gera data/evaluation/review_sample_v2.md: amostra aleatória (seed fixa) de pares julgados
pelo LLM, para o autor conferir. Estratificada: metade com nota > 0, metade com nota 0.

Roda na máquina local (precisa do pool_v1.json, que não é público).
  python scripts/build_judgments_v2.py [--sample 300]
"""
from __future__ import annotations

import argparse
import json
import random
from collections import Counter
from datetime import date
from pathlib import Path

import yaml

EVAL = Path("data/evaluation")
POOL = EVAL / "pool_v2.json"
V1_POOL = EVAL / "pool_v1.json"
V1_JUDG = EVAL / "judgments_v1.yaml"
QUESTIONS = EVAL / "questions_v2.yaml"
JUDGE = Path("results/judge_v2.jsonl")
OUT = EVAL / "judgments_v2.yaml"
SAMPLE_OUT = EVAL / "review_sample_v2.md"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", type=int, default=300)
    args = ap.parse_args()

    pool = json.loads(POOL.read_text(encoding="utf-8"))
    meta = pool.pop("_meta")
    questions = {q["id"]: q for q in yaml.safe_load(QUESTIONS.read_text(encoding="utf-8"))["questions"]}
    llm = {}
    for line in JUDGE.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if "error" not in r:
            llm[r["qid"]] = {g["content_hash"]: g for g in r["grades"]}
    v1 = yaml.safe_load(V1_JUDG.read_text(encoding="utf-8"))["judgments"]
    v1_pool = json.loads(V1_POOL.read_text(encoding="utf-8"))
    human = {}
    for qid, j in v1.items():
        rel = {r["content_hash"]: r["grade"] for r in j["relevant"]}
        human[qid] = {c["content_hash"]: rel.get(c["content_hash"], 0) for c in v1_pool[qid]["candidates"]}

    judgments, origin_count, missing, llm_pairs = {}, Counter(), [], []
    for qid, p in pool.items():
        q = questions[qid]
        entry = {"category": p["category"], "answerable": p["answerable"], "origin": q.get("origin"),
                 "pool_size": len(p["candidates"]), "relevant": []}
        if not p["answerable"]:
            origin_count["rule"] += len(p["candidates"])
            judgments[qid] = entry
            continue
        for c in p["candidates"]:
            h = c["content_hash"]
            if h in human.get(qid, {}):
                grade, by, reason = human[qid][h], "author_v1", None
            elif h in llm.get(qid, {}):
                grade, by, reason = llm[qid][h]["grade"], "llm", llm[qid][h]["reason"]
                llm_pairs.append((qid, c, grade, reason))
            else:
                missing.append(qid)
                continue
            origin_count[by] += 1
            if grade > 0:
                entry["relevant"].append({
                    "chunk_id": c["chunk_id"], "grade": grade, "judged_by": by, "source_id": c["source_id"],
                    "chunk_index": c["chunk_index"], "content_hash": h, "found_by": c["found_by"],
                    "seed": bool(c["seeds"]), **({"reason": reason} if reason else {})})
        entry["relevant"].sort(key=lambda r: (-r["grade"], r["source_id"], r["chunk_index"]))
        judgments[qid] = entry

    if missing:
        raise SystemExit(f"Pares sem nota (rode o judge_pool.py antes): {sorted(set(missing))[:10]}…")
    no_rel = [qid for qid, j in judgments.items() if j["answerable"] and not j["relevant"]]
    doc = {"_meta": {
        "version": "v2",
        "judged_by": f"Q01–Q30: gabarito v1 (autor) casado por content_hash; demais: LLM "
                     f"({json.loads(JUDGE.read_text(encoding='utf-8').splitlines()[-1]).get('model', '?')}) "
                     f"com a mesma rubrica, validado em piloto contra as notas do autor (Q01–Q30)",
        "human_review": {"status": "pendente", "sample_size": args.sample, "sample_seed": 20261211,
                         "note": "amostra estratificada de pares julgados pelo LLM gerada para revisão do autor; "
                                 "nenhuma correção humana incorporada a este gabarito ainda"},
        "rubric": {2: "contém a resposta ou parte central dela", 1: "parcial / apoio (ajuda, mas sozinho não responde)",
                   0: "irrelevante (inclui chunk de OUTRO sistema quando a pergunta restringe o sistema)"},
        "method": "pooling TREC: top-10 de cada uma das 5 estratégias + sementes (seed_phrases); chunks fora do "
                  "pool contam como não relevantes",
        "pool_file": str(POOL), "pool_created_at": meta["created_at"], "built_at": str(date.today()),
        "pairs_by_origin": dict(origin_count),
        "answerable_without_relevant_chunk": no_rel},
        "judgments": judgments}
    OUT.write_text("# Gabarito (qrels) v2 — gerado por scripts/build_judgments_v2.py. Edite só o campo grade.\n"
                   + yaml.safe_dump(doc, allow_unicode=True, sort_keys=False, width=120), encoding="utf-8")
    print(f"{OUT}: {len(judgments)} perguntas | pares por origem: {dict(origin_count)}")
    print(f"Perguntas com resposta mas sem nenhum chunk relevante: {no_rel or 'nenhuma'}")
    print("Notas LLM:", dict(sorted(Counter(g for _, _, g, _ in llm_pairs).items())))

    # amostra para o autor revisar (só pares julgados pelo LLM)
    rng = random.Random(20261211)
    pos = [x for x in llm_pairs if x[2] > 0]
    neg = [x for x in llm_pairs if x[2] == 0]
    k = args.sample // 2
    sample = rng.sample(pos, min(k, len(pos))) + rng.sample(neg, min(args.sample - min(k, len(pos)), len(neg)))
    rng.shuffle(sample)
    lines = ["# Revisão da amostra do juiz LLM — v2", "",
             f"{len(sample)} pares sorteados (seed 20261211) entre os {len(llm_pairs)} julgados pelo LLM: "
             f"metade com nota > 0, metade com nota 0.",
             "Para cada um, marque se concorda. Se discordar, escreva a nota certa (0/1/2) em `autor:`.",
             "Rubrica: 2 = contém a resposta ou parte central · 1 = parcial/apoio · 0 = irrelevante "
             "(inclui outro sistema quando a pergunta restringe).", ""]
    for i, (qid, c, grade, reason) in enumerate(sample, start=1):
        q = questions[qid]
        lines += [f"## {i}. {qid} · chunk {c['chunk_id']} ({c['source_id']} #{c['chunk_index']})", "",
                  f"**Pergunta:** {q['question']}", "",
                  f"**Referência:** {q.get('reference_answer')}", "",
                  "```text", c["content"].strip(), "```", "",
                  f"**LLM:** {grade} — {reason}", "", "autor: ", ""]
    SAMPLE_OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"Amostra para revisão: {SAMPLE_OUT} ({len(sample)} pares)")


if __name__ == "__main__":
    main()
