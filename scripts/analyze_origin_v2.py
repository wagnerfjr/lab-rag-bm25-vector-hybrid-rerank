"""v2 — a inversão vetor × híbrido vem da origem das perguntas? Análise descritiva por origem × categoria.

Pergunta do revisor: as perguntas novas (escritas por LLM a partir de trechos sorteados) parafraseiam o
trecho em inglês e por isso prejudicam o BM25 (e, pelo RRF, o híbrido)?

Medidas, separadas por origem (v1 = escritas pelo autor; v2 = sintéticas) e por categoria:
  - nDCG@10 médio das 5 estratégias e a diferença vetor − híbrido
  - BM25 sem nenhum resultado (lista vazia)
  - sobreposição lexical pergunta × resposta: fração dos termos da pergunta (tokenizador do PRÓPRIO BM25,
    sem stopwords) que aparecem em algum chunk nota 2 do gabarito daquela pergunta. Mede quanto a pergunta
    "copia" palavras do texto que a responde — o que o BM25 precisa para funcionar.
  - vetor − híbrido condicionado a o BM25 ter achado algo relevante (nDCG@10 do BM25 > 0) ou não

Exploratório: o único teste aqui é uma permutação das ORIGENS dentro de cada categoria (estratificada), para
ver se a diferença vetor − híbrido entre perguntas v1 e v2 vai além do acaso com a mesma mistura de
categorias. Não faz parte da família confirmatória (que está no bootstrap_v2.py).
Precisa do pool_v2.json (texto dos chunks; não é público) e do tokenizador do BM25 → roda no container:
  docker compose run --rm -T app python scripts/analyze_origin_v2.py   → results/origin_analysis_v2.{json,md}
"""
import json
import random
import statistics
from pathlib import Path

import yaml

from src.retrieval.bm25 import tokenize

R = Path("results")
STRATS = ["bm25", "vector", "hybrid", "hybrid_rerank", "hybrid_rerank_lite"]
CATS = ["direct", "lexical_exact", "relational"]


def main():
    per_q = json.loads((R / "retrieval_metrics_v2.json").read_text(encoding="utf-8"))["per_question"]
    runs = json.loads((R / "runs_pooling_v2.json").read_text(encoding="utf-8"))
    pool = json.loads(Path("data/evaluation/pool_v2.json").read_text(encoding="utf-8"))
    judg = yaml.safe_load(Path("data/evaluation/judgments_v2.yaml").read_text(encoding="utf-8"))["judgments"]
    qs = {q["id"]: q for q in yaml.safe_load(Path("data/evaluation/questions_v2.yaml").read_text(encoding="utf-8"))["questions"]}

    rows = {}
    for qid in per_q:
        gold = {r["content_hash"] for r in judg[qid]["relevant"] if r["grade"] == 2}
        text = " ".join(c["content"] for c in pool[qid]["candidates"] if c["content_hash"] in gold)
        doc_terms = set(tokenize(text))
        q_terms = set(tokenize(qs[qid]["question"]))
        rows[qid] = {
            "origin": qs[qid]["origin"], "category": per_q[qid]["_category"],
            "ndcg": {s: per_q[qid][s]["ndcg@10"] for s in STRATS},
            "bm25_empty": len(runs[qid]["bm25"]) == 0,
            "overlap": (len(q_terms & doc_terms) / len(q_terms)) if (q_terms and gold) else None,
            "q_terms": len(q_terms)}

    def summarize(ids):
        if not ids:
            return None
        ov = [rows[q]["overlap"] for q in ids if rows[q]["overlap"] is not None]
        vh = [rows[q]["ndcg"]["vector"] - rows[q]["ndcg"]["hybrid"] for q in ids]
        hit = [q for q in ids if rows[q]["ndcg"]["bm25"] > 0]
        miss = [q for q in ids if rows[q]["ndcg"]["bm25"] == 0]
        dvh = lambda xs: statistics.mean(rows[q]["ndcg"]["vector"] - rows[q]["ndcg"]["hybrid"] for q in xs) if xs else None
        return {"n": len(ids),
                "ndcg": {s: statistics.mean(rows[q]["ndcg"][s] for q in ids) for s in STRATS},
                "vector_minus_hybrid": statistics.mean(vh),
                "bm25_empty": sum(rows[q]["bm25_empty"] for q in ids),
                "bm25_ndcg_zero": len(miss),
                "lexical_overlap_mean": statistics.mean(ov) if ov else None,
                "lexical_overlap_median": statistics.median(ov) if ov else None,
                "vector_minus_hybrid_when_bm25_finds": dvh(hit), "n_bm25_finds": len(hit),
                "vector_minus_hybrid_when_bm25_zero": dvh(miss), "n_bm25_zero": len(miss)}

    out = {"by_origin": {}, "by_origin_category": {}}
    for o in ("v1", "v2"):
        ids = [q for q in rows if rows[q]["origin"] == o]
        out["by_origin"][o] = summarize(ids)
        for c in CATS:
            out["by_origin_category"][f"{o}|{c}"] = summarize([q for q in ids if rows[q]["category"] == c])
    # permutação estratificada: embaralha o rótulo de origem dentro de cada categoria
    rng, B = random.Random(20261212), 20_000
    vh = {q: rows[q]["ndcg"]["vector"] - rows[q]["ndcg"]["hybrid"] for q in rows}

    def gap(lab):  # média(v2) − média(v1) de vetor − híbrido
        a = [vh[q] for q in lab if lab[q] == "v2"]
        b = [vh[q] for q in lab if lab[q] == "v1"]
        return statistics.mean(a) - statistics.mean(b)

    perms = {}
    for scope, cats in [("all_categories", CATS)] + [(c, [c]) for c in CATS]:
        ids = [q for q in rows if rows[q]["category"] in cats]
        lab = {q: rows[q]["origin"] for q in ids}
        obs = gap(lab)
        hits = 0
        strata = {c: [q for q in ids if rows[q]["category"] == c] for c in cats}
        for _ in range(B):
            new = {}
            for c, qq in strata.items():
                labels = [lab[q] for q in qq]
                rng.shuffle(labels)
                new.update(zip(qq, labels))
            hits += abs(gap(new)) >= abs(obs) - 1e-12
        perms[scope] = {"gap_v2_minus_v1": obs, "p": (1 + hits) / (B + 1), "B": B, "n": len(ids)}
    out["origin_permutation"] = perms
    out["per_question"] = rows
    (R / "origin_analysis_v2.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    f = lambda v, nd=3: "—" if v is None else f"{v:.{nd}f}"
    md = ["# Origem das perguntas × vetor/híbrido — v2 (descritivo)", "",
          "| recorte | n | bm25 | vector | hybrid | rerank | lite | vetor − híbrido | BM25 nDCG=0 | BM25 vazio | sobreposição lexical (média) | v−h quando BM25 acha | v−h quando BM25 = 0 |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    items = [(f"origem {o}", out["by_origin"][o]) for o in ("v1", "v2")] + \
            [(f"{k.split('|')[0]} × {k.split('|')[1]}", v) for k, v in out["by_origin_category"].items()]
    for lab, s in items:
        n = s["ndcg"]
        md.append(f"| {lab} | {s['n']} | {f(n['bm25'])} | {f(n['vector'])} | {f(n['hybrid'])} | {f(n['hybrid_rerank'])} | "
                  f"{f(n['hybrid_rerank_lite'])} | {s['vector_minus_hybrid']:+.3f} | {s['bm25_ndcg_zero']} | {s['bm25_empty']} | "
                  f"{f(s['lexical_overlap_mean'], 2)} | {f(s['vector_minus_hybrid_when_bm25_finds'])} (n={s['n_bm25_finds']}) | "
                  f"{f(s['vector_minus_hybrid_when_bm25_zero'])} (n={s['n_bm25_zero']}) |")
    md += ["", "Permutação das origens dentro de cada categoria (exploratória): diferença em (vetor − híbrido) entre v2 e v1", "",
           "| escopo | n | v2 − v1 | p |", "|---|---|---|---|"]
    md += [f"| {k} | {v['n']} | {v['gap_v2_minus_v1']:+.3f} | {v['p']:.4f} |" for k, v in perms.items()]
    (R / "origin_analysis_v2.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
