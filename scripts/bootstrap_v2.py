"""v2 — bootstrap PAREADO das métricas de recuperação (sem Ragas) sobre as perguntas com resposta.

O mesmo método do bootstrap_ci.py (v1): cada reamostragem sorteia perguntas com reposição e calcula
todas as estratégias sobre as MESMAS perguntas. Novidades do v2:
  - n ≈ 248 em vez de 25: a pergunta "qual reranker é melhor?" passa a ter poder estatístico;
  - p-valor bootstrap bilateral e correção de Holm para as 10 comparações (no v1 isso ficou como ressalva);
  - recortes: por categoria e por origem (as 30 do v1 × as novas do v2).

Só lê arquivos locais:  python scripts/bootstrap_v2.py  → results/bootstrap_v2.md / .json
"""
import itertools
import json
import random
import statistics
from pathlib import Path

STRATEGIES = ["bm25", "vector", "hybrid", "hybrid_rerank", "hybrid_rerank_lite"]
SHORT = {"bm25": "bm25", "vector": "vector", "hybrid": "hybrid", "hybrid_rerank": "rerank",
         "hybrid_rerank_lite": "lite"}
METRICS = ["ndcg@10", "recall@5", "recall@10", "mrr", "precision@5"]
B, SEED = 10_000, 20261211
R = Path("results")


def pct(xs, q):
    xs = sorted(xs)
    i = q * (len(xs) - 1)
    lo, hi = int(i), min(int(i) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (i - lo)


def boot(per_q, qids, metric, rng):
    """-> {strategy: [média por reamostra]} usando os mesmos índices para todas as estratégias"""
    vals = {s: [per_q[q][s][metric] for q in qids] for s in STRATEGIES}
    n = len(qids)
    out = {s: [] for s in STRATEGIES}
    for _ in range(B):
        idx = [rng.randrange(n) for _ in range(n)]
        for s in STRATEGIES:
            v = vals[s]
            out[s].append(sum(v[i] for i in idx) / n)
    return vals, out


def compare(vals, bs, a, b):
    diffs = [x - y for x, y in zip(vals[a], vals[b])]
    d = [x - y for x, y in zip(bs[a], bs[b])]
    mean = statistics.mean(diffs)
    # p bilateral: fração das reamostras do lado oposto ao da média, ×2 (limitado a 1)
    p = min(1.0, 2 * min(sum(x <= 0 for x in d), sum(x >= 0 for x in d)) / B)
    return {"a": a, "b": b, "diff": mean, "lo": pct(d, 0.025), "hi": pct(d, 0.975), "p": p,
            "sd_per_q": statistics.stdev(diffs), "wins": sum(x > 0 for x in diffs),
            "losses": sum(x < 0 for x in diffs), "ties": sum(x == 0 for x in diffs)}


def holm(rows):
    order = sorted(range(len(rows)), key=lambda i: rows[i]["p"])
    m, running = len(rows), 0.0
    for k, i in enumerate(order):
        running = max(running, min(1.0, (m - k) * rows[i]["p"]))
        rows[i]["p_holm"] = running


def section(per_q, qids, title, rng, md, out_json, key):
    if len(qids) < 2:
        return
    md += [f"\n## {title} (n={len(qids)})\n"]
    res = {}
    for metric in METRICS:
        vals, bs = boot(per_q, qids, metric, rng)
        means = {s: (statistics.mean(vals[s]), pct(bs[s], 0.025), pct(bs[s], 0.975)) for s in STRATEGIES}
        rows = [compare(vals, bs, a, b) for a, b in itertools.combinations(STRATEGIES, 2)]
        holm(rows)
        res[metric] = {"means": means, "pairs": rows}
        if metric not in ("ndcg@10", "recall@5", "mrr"):
            continue
        md += [f"\n### {metric}\n", "| estratégia | média | IC 95% |", "|---|---|---|"]
        md += [f"| {SHORT[s]} | {m:.3f} | {lo:.3f} – {hi:.3f} |" for s, (m, lo, hi) in means.items()]
        md += ["", "| A − B | Δ | IC 95% | p | p (Holm) | sd/pergunta | A>B / A<B / = |", "|---|---|---|---|---|---|---|"]
        for r in rows:
            flag = " **" if r["p_holm"] < 0.05 else ""
            fp = lambda x: f"{x:.4f}" if x > 0 else f"<{1 / B:.4f}"  # p = 0 nas reamostras = abaixo de 1/B
            md.append(f"| {SHORT[r['a']]} − {SHORT[r['b']]} | {r['diff']:+.3f} | {r['lo']:+.3f} – {r['hi']:+.3f} | "
                      f"{fp(r['p'])} | {fp(r['p_holm'])}{flag} | {r['sd_per_q']:.3f} | "
                      f"{r['wins']} / {r['losses']} / {r['ties']} |")
    out_json[key] = res


def main():
    ret = json.loads((R / "retrieval_metrics_v2.json").read_text(encoding="utf-8"))
    per_q = ret["per_question"]
    qs = {q["id"]: q for q in __import__("yaml").safe_load(
        Path("data/evaluation/questions_v2.yaml").read_text(encoding="utf-8"))["questions"]}
    qids = sorted(per_q)
    rng = random.Random(SEED)
    md = ["# Bootstrap pareado — v2 (recuperação)", "",
          f"{B} reamostras, seed {SEED}. ** = diferença significativa após Holm (10 comparações), α = 0,05."]
    out = {"_meta": {"B": B, "seed": SEED, "n": len(qids)}}
    section(per_q, qids, "Geral — perguntas com resposta", rng, md, out, "all")
    for cat in sorted({per_q[q]["_category"] for q in qids}):
        section(per_q, [q for q in qids if per_q[q]["_category"] == cat], f"Categoria {cat}", rng, md, out, cat)
    for origin in ("v1", "v2"):
        sub = [q for q in qids if qs[q].get("origin") == origin]
        section(per_q, sub, f"Origem {origin}", rng, md, out, f"origin_{origin}")
    (R / "bootstrap_v2.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    (R / "bootstrap_v2.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    focus = next(r for r in out["all"]["ndcg@10"]["pairs"] if {r["a"], r["b"]} == {"hybrid_rerank", "hybrid_rerank_lite"})
    print(f"rerank − lite, nDCG@10: Δ {focus['diff']:+.4f} IC [{focus['lo']:+.4f}, {focus['hi']:+.4f}] "
          f"p={focus['p']:.4f} p_holm={focus['p_holm']:.4f} | {focus['wins']}/{focus['losses']}/{focus['ties']}")
    print("Arquivos: results/bootstrap_v2.md | results/bootstrap_v2.json")


if __name__ == "__main__":
    main()
