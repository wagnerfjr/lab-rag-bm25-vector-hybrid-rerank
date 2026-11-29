"""Intervalos de confiança por bootstrap PAREADO sobre as 25 perguntas com resposta.

Pareado = cada reamostragem sorteia perguntas (com reposição) e calcula a métrica de TODAS as estratégias
sobre as MESMAS perguntas. Assim a diferença A−B tira a dificuldade da pergunta da conta, e o intervalo
da diferença é bem mais estreito do que comparar dois intervalos soltos.

Leitura: se o IC 95% da diferença não cruza o zero, a diferença é consistente nesta amostra de perguntas.
Com n=25 e 10 pares comparados, trate "cruza por pouco" como inconclusivo (não há correção de múltiplas
comparações aqui; ver a coluna de discordâncias para a abstenção).

Só lê arquivos locais, sem API:  python scripts/bootstrap_ci.py  → imprime e grava results/bootstrap_ci_v1.md/.json
"""
import itertools
import json
import random
from pathlib import Path

STRATEGIES = ["bm25", "vector", "hybrid", "hybrid_rerank", "hybrid_rerank_lite"]
SHORT = {"bm25": "bm25", "vector": "vector", "hybrid": "hybrid", "hybrid_rerank": "rerank",
         "hybrid_rerank_lite": "lite"}
B, SEED = 10_000, 20261128
R = Path("results")


def load_jsonl(p):
    return [json.loads(line) for line in open(p, encoding="utf-8") if line.strip()]


def pct(xs, q):
    xs = sorted(xs)
    i = q * (len(xs) - 1)
    lo, hi = int(i), min(int(i) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (i - lo)


def main():
    ret = json.load(open(R / "retrieval_metrics_v1.json", encoding="utf-8"))
    answers = {(a["qid"], a["strategy"]): a for a in load_jsonl(R / "answers_v1.jsonl")}
    ragas = {(r["qid"], r["strategy"]): r for r in load_jsonl(R / "ragas_v1.jsonl")}
    qids = sorted(q for q in ret["per_question"])  # as 25 com resposta (sem resposta já excluídas)
    assert all(answers[(q, "bm25")]["answerable"] for q in qids) and len(qids) == 25

    # valor por pergunta × estratégia. "acerto" = 1 − abstenção falsa (maior é melhor, como as outras)
    metrics = {
        "nDCG@10": lambda q, s: ret["per_question"][q][s]["ndcg@10"],
        "R@5": lambda q, s: ret["per_question"][q][s]["recall@5"],
        "MRR": lambda q, s: ret["per_question"][q][s]["mrr"],
        "ctx_rec (Ragas)": lambda q, s: ragas[(q, s)]["context_recall"],
        "respondeu (1−abst.falsa)": lambda q, s: 0.0 if answers[(q, s)]["abstained"] else 1.0,
    }
    vals = {m: {s: [f(q, s) for q in qids] for s in STRATEGIES} for m, f in metrics.items()}

    rng = random.Random(SEED)
    n = len(qids)
    samples = [[rng.randrange(n) for _ in range(n)] for _ in range(B)]

    out, md = {}, ["# LAB01 — intervalos de confiança (bootstrap pareado, v1)", "",
                   f"n = {n} perguntas com resposta · {B:,} reamostragens · IC 95% por percentil · semente {SEED}", ""]
    for m in metrics:
        V = vals[m]
        boot = {s: [sum(V[s][i] for i in idx) / n for idx in samples] for s in STRATEGIES}
        md += [f"## {m}", "", "| estratégia | média | IC 95% |", "|---|---|---|"]
        out[m] = {"per_strategy": {}, "pairs": {}}
        for s in STRATEGIES:
            mu, lo, hi = sum(V[s]) / n, pct(boot[s], .025), pct(boot[s], .975)
            out[m]["per_strategy"][s] = dict(mean=mu, lo=lo, hi=hi)
            md.append(f"| {s} | {mu:.3f} | [{lo:.3f}, {hi:.3f}] |")
        md += ["", "| A − B | diferença | IC 95% | P(A ≤ B) | perguntas A>B / A<B | veredito |",
               "|---|---|---|---|---|---|"]
        for a, b in itertools.combinations(STRATEGIES, 2):
            # orienta para a diferença ficar positiva (o melhor primeiro), fica mais fácil de ler
            if sum(V[a]) < sum(V[b]):
                a, b = b, a
            d = [x - y for x, y in zip(boot[a], boot[b])]
            mu = (sum(V[a]) - sum(V[b])) / n
            lo, hi = pct(d, .025), pct(d, .975)
            p = sum(1 for x in d if x <= 0) / B
            wins = sum(1 for i in range(n) if V[a][i] > V[b][i] + 1e-12)
            losses = sum(1 for i in range(n) if V[a][i] < V[b][i] - 1e-12)
            verdict = "**real**" if lo > 0 else ("empate" if wins + losses == 0 else "inconclusivo")
            out[m]["pairs"][f"{a} - {b}"] = dict(diff=mu, lo=lo, hi=hi, p_le0=p, wins=wins, losses=losses)
            md.append(f"| {SHORT[a]} − {SHORT[b]} | {mu:+.3f} | [{lo:+.3f}, {hi:+.3f}] | {p:.3f} | "
                      f"{wins} / {losses} | {verdict} |")
        md.append("")
    md += ["**Como ler:** \"real\" = IC 95% da diferença inteiro acima de zero nesta amostra. \"P(A ≤ B)\" é a fração "
           "das reamostragens em que A não superou B (não é um p-valor formal). Com 10 pares por métrica, alguns "
           "\"real\" de borda (P perto de 0,02) podem ser sorte; os que têm P < 0,005 são sólidos.", ""]

    text = "\n".join(md)
    (R / "bootstrap_ci_v1.md").write_text(text, encoding="utf-8")
    json.dump(out, open(R / "bootstrap_ci_v1.json", "w", encoding="utf-8"), indent=1)
    print(text)


if __name__ == "__main__":
    main()
