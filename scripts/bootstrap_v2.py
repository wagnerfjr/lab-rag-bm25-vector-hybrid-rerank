"""v2 — comparação pareada das 5 estratégias (só recuperação), com família confirmatória definida.

Métodos (implementados e testados em src/evaluation/paired_stats.py / tests/test_paired_stats.py):
  - p-valor: teste de permutação pareado por inversão de sinal das diferenças por pergunta (H0: as duas
    estratégias são permutáveis em cada pergunta). p = (1 + extremos) / (B + 1), nunca 0.
  - IC 95%: bootstrap percentil pareado da diferença média (reamostra perguntas).
  A versão anterior deste script tratava a fração de reamostragens bootstrap de um lado do zero como p-valor.
  Isso não é um p-valor (a distribuição bootstrap está centrada na diferença observada, não em H0) e foi trocado.

Famílias de hipóteses:
  PRIMÁRIA (confirmatória): nDCG@10, todas as perguntas com resposta, os 10 pares de estratégias.
    Correção de Holm sobre esses 10 testes. Só aqui se fala em "significativo".
  SECUNDÁRIA (exploratória): outras métricas no geral; nDCG@10 por categoria, por origem e por
    origem × categoria. Mostra-se o p bruto e, como referência, Holm sobre a família secundária inteira.
    Não se declara significância em subgrupos.
  SENSIBILIDADE (dependência entre perguntas): a família primária refeita com reamostragem/inversão por
    GRUPO de perguntas: (a) componentes conexos por documento esperado (perguntas que compartilham qualquer
    documento ficam juntas; cobre as relacionais com 2 fontes) e (b) documento principal (1º expected_source).

Só lê arquivos locais:  python scripts/bootstrap_v2.py  → results/bootstrap_v2.md / .json
"""
import itertools
import json
import random
import sys
import time
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.evaluation.paired_stats import compare, components, holm  # noqa: E402

STRATEGIES = ["bm25", "vector", "hybrid", "hybrid_rerank", "hybrid_rerank_lite"]
SHORT = {"bm25": "bm25", "vector": "vector", "hybrid": "hybrid", "hybrid_rerank": "rerank",
         "hybrid_rerank_lite": "lite"}
PRIMARY_METRIC = "ndcg@10"
SECONDARY_METRICS = ["recall@5", "recall@10", "mrr", "precision@5"]
SEED = 20261211
B_PRIMARY_TEST, B_PRIMARY_CI = 20_000, 10_000
B_SECONDARY = 2_000
R = Path("results")
PAIRS = list(itertools.combinations(STRATEGIES, 2))


def fmt_p(p, p_min):
    return f"≤{p_min:.5f}" if p <= p_min + 1e-15 else f"{p:.4f}"


def fmt_adj(r, key):
    """p ajustado; se o p bruto bateu na resolução do teste, o ajustado também é só um limite superior"""
    return ("≤" if r["p"] <= r["p_min"] + 1e-15 else "") + f"{r[key]:.4f}"


def run_family(per_q, qids, metric, rng, B_test, B_ci, groups=None):
    rows = []
    for a, b in PAIRS:
        r = compare([per_q[q][a][metric] for q in qids], [per_q[q][b][metric] for q in qids],
                    B_test, B_ci, rng, groups)
        rows.append({"a": a, "b": b, **r})
    return rows


def md_table(rows, adj_key, adj_label):
    out = [f"| A − B | Δ | IC 95% | p | {adj_label} | A>B / A<B / = |", "|---|---|---|---|---|---|"]
    for r in rows:
        out.append(f"| {SHORT[r['a']]} − {SHORT[r['b']]} | {r['diff']:+.3f} | {r['lo']:+.3f} a {r['hi']:+.3f} | "
                   f"{fmt_p(r['p'], r['p_min'])} | {fmt_adj(r, adj_key)} | "
                   f"{r['wins']} / {r['losses']} / {r['ties']} |")
    return out


def main():
    t0 = time.time()
    ret = json.loads((R / "retrieval_metrics_v2.json").read_text(encoding="utf-8"))
    per_q = ret["per_question"]
    qs = {q["id"]: q for q in yaml.safe_load(
        Path("data/evaluation/questions_v2.yaml").read_text(encoding="utf-8"))["questions"]}
    qids = sorted(per_q)
    rng = random.Random(SEED)
    out = {"_meta": {"seed": SEED, "n": len(qids), "test": "permutação pareada por inversão de sinal",
                     "ci": "bootstrap percentil pareado", "B_primary_test": B_PRIMARY_TEST,
                     "B_primary_ci": B_PRIMARY_CI, "B_secondary": B_SECONDARY,
                     "primary_family": f"{PRIMARY_METRIC}, todas as perguntas com resposta, 10 pares, Holm"}}

    # ---------- primária
    prim = run_family(per_q, qids, PRIMARY_METRIC, rng, B_PRIMARY_TEST, B_PRIMARY_CI)
    for r, ph in zip(prim, holm([r["p"] for r in prim])):
        r["p_holm"] = ph
    out["primary"] = prim
    means = {s: sum(per_q[q][s][PRIMARY_METRIC] for q in qids) / len(qids) for s in STRATEGIES}
    out["primary_means"] = means

    # ---------- sensibilidade por grupo
    groupings = {
        "doc_components": components([qs[q]["expected_sources"] for q in qids]),
        "primary_doc": components([[qs[q]["expected_sources"][0]] for q in qids]),
    }
    out["sensitivity"] = {}
    for name, g in groupings.items():
        rows = run_family(per_q, qids, PRIMARY_METRIC, rng, B_PRIMARY_TEST, B_PRIMARY_CI, groups=g)
        for r, ph in zip(rows, holm([r["p"] for r in rows])):
            r["p_holm"] = ph
        sizes = sorted((g.count(x) for x in set(g)), reverse=True)
        out["sensitivity"][name] = {"groups": len(set(g)), "largest": sizes[:5], "rows": rows}

    # ---------- secundária (exploratória)
    sec = []
    for m in SECONDARY_METRICS:
        sec.append((f"geral · {m}", qids, m))
    cats = sorted({per_q[q]["_category"] for q in qids})
    for c in cats:
        sec.append((f"categoria {c} · {PRIMARY_METRIC}", [q for q in qids if per_q[q]["_category"] == c], PRIMARY_METRIC))
    for o in ("v1", "v2"):
        sec.append((f"origem {o} · {PRIMARY_METRIC}", [q for q in qids if qs[q]["origin"] == o], PRIMARY_METRIC))
    for o in ("v1", "v2"):
        for c in cats:
            sub = [q for q in qids if qs[q]["origin"] == o and per_q[q]["_category"] == c]
            sec.append((f"origem {o} × {c} · {PRIMARY_METRIC}", sub, PRIMARY_METRIC))
    secondary = []
    for label, sub, m in sec:
        rows = run_family(per_q, sub, m, rng, B_SECONDARY, B_SECONDARY)
        secondary.append({"label": label, "n": len(sub), "metric": m,
                          "means": {s: sum(per_q[q][s][m] for q in sub) / len(sub) for s in STRATEGIES},
                          "rows": rows})
    flat = [r for f in secondary for r in f["rows"]]
    for r, ph in zip(flat, holm([r["p"] for r in flat])):
        r["p_holm_secondary"] = ph
    out["secondary"] = secondary
    out["_meta"]["secondary_tests"] = len(flat)

    # ---------- markdown
    md = ["# Comparação pareada — v2 (recuperação)", "",
          f"n = {len(qids)} perguntas com resposta. Teste: permutação pareada por inversão de sinal "
          f"(B = {B_PRIMARY_TEST:,} na primária; p mínimo = 1/(B+1)). IC 95%: bootstrap percentil pareado. Seed {SEED}.", "",
          "## Família primária (confirmatória): nDCG@10, 10 pares, correção de Holm", "",
          "| estratégia | nDCG@10 |", "|---|---|"]
    md += [f"| {SHORT[s]} | {v:.3f} |" for s, v in means.items()]
    md += [""] + md_table(prim, "p_holm", "p (Holm)")
    for name, sres in out["sensitivity"].items():
        md += ["", f"## Sensibilidade: família primária agrupada por `{name}` "
               f"({sres['groups']} grupos; maiores: {sres['largest']})", ""]
        md += md_table(sres["rows"], "p_holm", "p (Holm)")
    md += ["", f"## Família secundária (exploratória, {len(flat)} testes)", "",
           "p bruto e, só como referência, Holm sobre os testes secundários juntos. Não usada para declarar significância.", ""]
    for f in secondary:
        md += [f"### {f['label']} (n={f['n']})", "",
               " · ".join(f"{SHORT[s]} {v:.3f}" for s, v in f["means"].items()), ""]
        md += md_table(f["rows"], "p_holm_secondary", "p (Holm sec.)") + [""]
    (R / "bootstrap_v2.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    (R / "bootstrap_v2.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for r in prim:
        print(f"{SHORT[r['a']]:>6} − {SHORT[r['b']]:<6} {r['diff']:+.3f} [{r['lo']:+.3f}, {r['hi']:+.3f}] "
              f"p={fmt_p(r['p'], r['p_min'])} holm={fmt_adj(r, 'p_holm')}")
    print(f"Arquivos: results/bootstrap_v2.md | .json  ({time.time() - t0:.0f}s)")


if __name__ == "__main__":
    main()
