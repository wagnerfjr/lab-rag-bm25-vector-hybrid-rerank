"""Gera o artigo v2 do LAB01 (site/v2.html): "o que mudou com 248 perguntas".

Mesmo princípio do build_site.py: tabelas, gráficos e números do texto saem de results/*.json.
O CSS vem do site/article.template.html do v1 (uma fonte só para o visual dos dois artigos).

Entradas:  site/article_v2.template.html, site/article.template.html (só o <style>),
           results/{retrieval_metrics_v1,bootstrap_ci_v1,retrieval_metrics_v2,bootstrap_v2}.json,
           results/runs_pooling_v2.json (latência), results/judge_v2.usage.jsonl,
           results/judge_v2_agreement_{luna,sol}.json, data/evaluation/judgments_v2.yaml
Saída:     site/v2.html  [--fragment caminho.html]

Uso:  python scripts/build_site_v2.py
"""
import argparse
import json
import statistics
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
from build_site import CAT, NAME, ORDER, SHORT, br, figure, table  # noqa: E402

R, SITE = Path("results"), Path("site")


def sgn(v, nd=3):
    return ("+" if v > 0 else "") + br(v, nd)


def load():
    j = lambda p: json.loads((R / p).read_text(encoding="utf-8"))
    usage = [json.loads(l) for l in (R / "judge_v2.usage.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    qrels = yaml.safe_load(Path("data/evaluation/judgments_v2.yaml").read_text(encoding="utf-8"))
    return (j("retrieval_metrics_v1.json"), j("bootstrap_ci_v1.json"), j("retrieval_metrics_v2.json"),
            j("bootstrap_v2.json"), j("runs_pooling_v2.json")["_latency_ms"], usage,
            {m: j(f"judge_v2_agreement_{m}.json") for m in ("luna", "sol")}, qrels)


def pair_v2(bs, key, a, b, metric="ndcg@10"):
    """diferença a − b no bootstrap v2 (que guarda os pares numa ordem fixa)"""
    for r in bs[key][metric]["pairs"]:
        if (r["a"], r["b"]) == (a, b):
            return r
        if (r["a"], r["b"]) == (b, a):
            return {**r, "a": a, "b": b, "diff": -r["diff"], "lo": -r["hi"], "hi": -r["lo"],
                    "wins": r["losses"], "losses": r["wins"]}
    raise KeyError((a, b))


def chart_ci_compare(ci1, bs2):
    """Para cada par: o intervalo do v1 (n=25, cinza) e o do v2 (n=248, colorido se não cruza o zero)."""
    keys = list(ci1["nDCG@10"]["pairs"])
    rows = []
    for k in keys:
        a, b = k.split(" - ")
        v1 = ci1["nDCG@10"]["pairs"][k]
        v2 = pair_v2(bs2, "all", a, b)
        rows.append((a, b, v1, v2))
    rows.sort(key=lambda r: -r[3]["diff"])
    vmin, vmax, x0, x1 = -0.15, 0.35, 250, 650
    X = lambda v: x0 + (v - vmin) / (vmax - vmin) * (x1 - x0)
    y0, step = 104, 38
    yend = y0 + (len(rows) - 1) * step
    H = yend + 74
    parts = [f'<svg viewBox="0 0 760 {H}" role="img" aria-label="Com 248 perguntas os intervalos encolhem e rerank contra rerank leve deixa de cruzar o zero" font-size="12.5">',
             '<text x="24" y="26" font-size="15" font-weight="600" class="c-ink">Com 10 vezes mais perguntas, os intervalos encolhem</text>',
             '<text x="24" y="46" font-size="11.5" class="c-muted">Diferença de nDCG@10 entre pares, intervalo de 95% (bootstrap pareado). Linha fina: v1 (n = 25). Linha grossa: v2 (n = 248).</text>',
             '<circle cx="30" cy="70" r="5" class="c-accent"/><text x="42" y="74" font-size="11.5" class="c-muted">v2: diferença significativa (Holm, 10 comparações)</text>',
             '<circle cx="390" cy="70" r="5" class="c-bar"/><text x="402" y="74" font-size="11.5" class="c-muted">v2: não dá para dizer quem é melhor</text>']
    for t in (-0.1, 0, 0.1, 0.2, 0.3):
        cls = "s-muted" if t == 0 else "s-rule"
        parts.append(f'<line x1="{X(t):.1f}" x2="{X(t):.1f}" y1="88" y2="{yend + 18}" class="{cls}" stroke-width="{1.3 if t == 0 else 1}"/>'
                     f'<text x="{X(t):.1f}" y="{yend + 38}" text-anchor="middle" font-size="11.5" class="c-muted">{"0" if t == 0 else sgn(t, 1)}</text>')
    for i, (a, b, v1, v2) in enumerate(rows):
        y = y0 + i * step
        sig = v2["p_holm"] < 0.05
        c, s = ("c-accent", "s-accent") if sig else ("c-bar", "s-bar")
        lab = f"{SHORT[a]} − {SHORT[b]}"
        parts.append(f'<text x="24" y="{y + 4}" class="c-ink">{lab}</text>'
                     f'<line x1="{X(v1["lo"]):.1f}" x2="{X(v1["hi"]):.1f}" y1="{y - 8}" y2="{y - 8}" class="s-muted" stroke-width="1.2" stroke-opacity=".7"><title>v1: {sgn(v1["diff"])} [{sgn(v1["lo"])}, {sgn(v1["hi"])}]</title></line>'
                     f'<circle cx="{X(v1["diff"]):.1f}" cy="{y - 8}" r="2.6" class="c-muted"/>'
                     f'<line x1="{X(v2["lo"]):.1f}" x2="{X(v2["hi"]):.1f}" y1="{y + 4}" y2="{y + 4}" class="{s}" stroke-width="3"><title>v2: {sgn(v2["diff"])} [{sgn(v2["lo"])}, {sgn(v2["hi"])}]</title></line>'
                     f'<circle cx="{X(v2["diff"]):.1f}" cy="{y + 4}" r="5" class="{c}"/>'
                     f'<text x="736" y="{y + 8}" text-anchor="end"{" font-weight=\"600\"" if sig else ""} class="{"c-ink" if sig else "c-muted"}">{sgn(v2["diff"])}</text>')
    parts.append(f'<text x="{x0}" y="{yend + 60}" font-size="11.5" class="c-muted">← a segunda é melhor · a primeira é melhor →</text></svg>')
    return figure("".join(parts), "Cada linha compara duas estratégias sobre as mesmas perguntas sorteadas. O ponto do v2 é a diferença média; "
                  "o número à direita também. Fontes: <code>results/bootstrap_ci_v1.json</code> e <code>results/bootstrap_v2.json</code>.", wide=True)


def chart_category(ret, n):
    cats = list(CAT)
    vals = {}
    for c in cats:
        qs = [q for q, d in ret["per_question"].items() if d["_category"] == c]
        for s in ORDER:
            vals[(c, s)] = statistics.mean(ret["per_question"][q][s]["ndcg@10"] for q in qs)
    W, base, h, bw, gap = 760, 320, 220, 30, 8
    span = 5 * bw + 4 * gap
    gw = 680 / len(cats)
    hi = {"hybrid": 1, "vector": 1}
    parts = [f'<svg viewBox="0 0 {W} 370" role="img" aria-label="Nas perguntas diretas o híbrido cai junto com o BM25 e fica bem abaixo do vetor" font-size="12">',
             '<text x="40" y="26" font-size="15" font-weight="600" class="c-ink">Nas perguntas diretas, o BM25 puxa o híbrido para baixo do vetor</text>',
             '<text x="40" y="46" font-size="11.5" class="c-muted">nDCG@10 por tipo de pergunta, v2 (1,0 = ordem perfeita)</text>']
    color = lambda s: "c-accent" if s in hi else "c-bar"
    op = {"bm25": .5, "vector": .55, "hybrid": 1, "hybrid_rerank": .9, "hybrid_rerank_lite": .7}
    for i, s in enumerate(ORDER):
        parts.append(f'<rect x="{40 + i * 132}" y="62" width="12" height="12" rx="2" class="{color(s)}" fill-opacity="{op[s]}"/>'
                     f'<text x="{58 + i * 132}" y="72" font-size="11.5" class="c-muted">{SHORT[s]}</text>')
    for ci_, c in enumerate(cats):
        x0 = 40 + ci_ * gw + (gw - span) / 2
        for i, s in enumerate(ORDER):
            v = vals[(c, s)]
            x, y = x0 + i * (bw + gap), base - v * h
            parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw}" height="{base - y:.1f}" rx="2" class="{color(s)}" fill-opacity="{op[s]}"><title>{CAT[c]} · {SHORT[s]}: {br(v)}</title></rect>')
            wt = ' font-weight="600"' if s in hi else ""
            parts.append(f'<text x="{x + bw / 2:.1f}" y="{y - 6:.1f}" text-anchor="middle" font-size="10.5"{wt} class="{"c-ink" if s in hi else "c-muted"}">{br(v, 2)}</text>')
        parts.append(f'<text x="{x0 + span / 2:.1f}" y="{base + 24}" text-anchor="middle" font-size="13" class="c-ink">{CAT[c]} ({n[c]})</text>')
    parts.append(f'<line x1="40" x2="720" y1="{base}" y2="{base}" class="s-muted" stroke-width="1"/></svg>')
    return figure("".join(parts), "Média de nDCG@10 por grupo de perguntas do v2 (entre parênteses, quantas). "
                  "Fonte: <code>results/retrieval_metrics_v2.json</code>.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fragment")
    args = ap.parse_args()
    ret1, ci1, ret2, bs2, lat, usage, agree, qrels = load()
    s1, s2 = ret1["summary"], ret2["summary"]
    n2 = ret2["_meta"]["n"]
    ncat = {c: sum(1 for d in ret2["per_question"].values() if d["_category"] == c) for c in CAT}
    rl = pair_v2(bs2, "all", "hybrid_rerank", "hybrid_rerank_lite")
    vh = pair_v2(bs2, "all", "vector", "hybrid")
    lv = pair_v2(bs2, "all", "hybrid_rerank_lite", "vector")
    rl_v1 = pair_v2(bs2, "origin_v1", "hybrid_rerank", "hybrid_rerank_lite")
    rl_new = pair_v2(bs2, "origin_v2", "hybrid_rerank", "hybrid_rerank_lite")
    vh_dir = pair_v2(bs2, "direct", "vector", "hybrid")
    vh_lex = pair_v2(bs2, "lexical_exact", "vector", "hybrid")
    cost = {u["out"]: u["total_cost_usd"] for u in usage}
    pilot_luna = cost["results/judge_v2.pilot_luna.jsonl"]
    pilot_sol = cost["results/judge_v2.pilot_sol.jsonl"]
    full = cost["results/judge_v2.jsonl"]
    total = sum(cost.values())
    po = qrels["_meta"]["pairs_by_origin"]
    med = lambda k: statistics.median(lat[k])

    t_ret = table(["estratégia", "nDCG@10 v1 (25)", f"nDCG@10 v2 ({n2})", "Recall@5", "Recall@10", "MRR"],
                  [(NAME[s], [s1[s]["ndcg@10"], s2[s]["ndcg@10"], s2[s]["recall@5"], s2[s]["recall@10"], s2[s]["mrr"]])
                   for s in ORDER], best_cols=(0, 1, 2, 3, 4))
    t_cat = table(["recorte", "n", "rerank − leve", "IC 95%", "p (Holm)"],
                  [(lab, [str(len([q for q in ret2["per_question"] if f(q)])), sgn(r["diff"]),
                          f'{sgn(r["lo"])} a {sgn(r["hi"])}', ("< 0,001" if r["p_holm"] < 0.001 else br(r["p_holm"]))])
                   for lab, key, f in (
                       ("todas", "all", lambda q: True),
                       ("diretas", "direct", lambda q: ret2["per_question"][q]["_category"] == "direct"),
                       ("termos exatos", "lexical_exact", lambda q: ret2["per_question"][q]["_category"] == "lexical_exact"),
                       ("relacionais", "relational", lambda q: ret2["per_question"][q]["_category"] == "relational"),
                       ("só as 25 do v1 (nota humana)", "origin_v1", lambda q: q <= "Q30" and len(q) == 3),
                       ("só as novas", "origin_v2", lambda q: not (q <= "Q30" and len(q) == 3)))
                   for r in [pair_v2(bs2, key, "hybrid_rerank", "hybrid_rerank_lite")]])
    t_judge = table(["juiz", "concordância exata", "relevante sim/não", "kappa ponderado", "custo do piloto"],
                    [("gpt-6-luna", [f'{agree["luna"]["exact"]:.0%}', f'{agree["luna"]["binary"]:.0%}', agree["luna"]["weighted_kappa"], f"US$ {br(pilot_luna, 2)}"]),
                     ("gpt-6.2-sol", [f'{agree["sol"]["exact"]:.0%}', f'{agree["sol"]["binary"]:.0%}', agree["sol"]["weighted_kappa"], f"US$ {br(pilot_sol, 2)}"])],
                    best_cols=(2,))

    cm_l, cm_s = agree["luna"]["confusion_human_rows_llm_cols"], agree["sol"]["confusion_human_rows_llm_cols"]
    up = lambda cm: cm[0][1] + cm[0][2] + cm[1][2]
    down = lambda cm: cm[1][0] + cm[2][0] + cm[2][1]
    subs = {
        "{{N2}}": str(n2), "{{NQ}}": str(n2 + len(ret2["_meta"]["excluded_unanswerable"])),
        "{{NUNANS}}": str(len(ret2["_meta"]["excluded_unanswerable"])),
        "{{N_DIR}}": str(ncat["direct"]), "{{N_LEX}}": str(ncat["lexical_exact"]), "{{N_REL}}": str(ncat["relational"]),
        "{{RL_D}}": sgn(rl["diff"]), "{{RL_LO}}": sgn(rl["lo"]), "{{RL_HI}}": sgn(rl["hi"]),
        "{{RL_W}}": str(rl["wins"]), "{{RL_L}}": str(rl["losses"]), "{{RL_T}}": str(rl["ties"]),
        "{{RL_SD}}": br(rl["sd_per_q"]),
        "{{RL_V1_D}}": sgn(rl_v1["diff"]), "{{RL_V1_LO}}": sgn(rl_v1["lo"]), "{{RL_V1_HI}}": sgn(rl_v1["hi"]),
        "{{RL_NEW_D}}": sgn(rl_new["diff"]),
        "{{VH_D}}": sgn(vh["diff"]), "{{VH_LO}}": sgn(vh["lo"]), "{{VH_HI}}": sgn(vh["hi"]),
        "{{VH_DIR}}": sgn(vh_dir["diff"]), "{{VH_LEX}}": sgn(vh_lex["diff"]),
        "{{LV_D}}": sgn(lv["diff"]), "{{LV_LO}}": sgn(lv["lo"]), "{{LV_HI}}": sgn(lv["hi"]),
        "{{V1_HYB}}": br(s1["hybrid"]["ndcg@10"]), "{{V1_VEC}}": br(s1["vector"]["ndcg@10"]),
        "{{V2_HYB}}": br(s2["hybrid"]["ndcg@10"]), "{{V2_VEC}}": br(s2["vector"]["ndcg@10"]),
        "{{V2_RR}}": br(s2["hybrid_rerank"]["ndcg@10"]), "{{V2_LITE}}": br(s2["hybrid_rerank_lite"]["ndcg@10"]),
        "{{BM25_DIR}}": br(statistics.mean(d["bm25"]["ndcg@10"] for d in ret2["per_question"].values() if d["_category"] == "direct"), 2),
        "{{LAT_RR}}": br(med("rerank") / 1000, 0), "{{LAT_LITE}}": br(med("rerank_lite") / 1000, 1),
        "{{LAT_X}}": str(round(med("rerank") / med("rerank_lite"))),
        "{{K_LUNA}}": br(agree["luna"]["weighted_kappa"], 2), "{{K_SOL}}": br(agree["sol"]["weighted_kappa"], 2),
        "{{AG_PAIRS}}": str(agree["luna"]["pairs"]),
        "{{UP_LUNA}}": str(up(cm_l)), "{{DOWN_LUNA}}": str(down(cm_l)),
        "{{UP_SOL}}": str(up(cm_s)), "{{DOWN_SOL}}": str(down(cm_s)),
        "{{PAIRS_LLM}}": f'{po["llm"]:,}'.replace(",", "."), "{{PAIRS_AUTHOR}}": str(po["author_v1"]),
        "{{USD_FULL}}": br(full, 2), "{{USD_TOTAL}}": br(total, 2), "{{BRL_TOTAL}}": br(total * 6, 2),
        "{{TABLE_RETRIEVAL}}": t_ret, "{{TABLE_RL}}": t_cat, "{{TABLE_JUDGE}}": t_judge,
        "{{CHART_CI}}": chart_ci_compare(ci1, bs2), "{{CHART_CATEGORY}}": chart_category(ret2, ncat),
    }
    style = (SITE / "article.template.html").read_text(encoding="utf-8")
    style = style[style.index("<style>"):style.index("</style>") + len("</style>")]
    html = (SITE / "article_v2.template.html").read_text(encoding="utf-8").replace("{{STYLE}}", style)
    for k, v in subs.items():
        html = html.replace(k, v)
    assert "{{" not in html, "placeholder sem valor: " + html[html.index("{{"):html.index("{{") + 30]
    page = ('<!doctype html>\n<html lang="pt-BR">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
            '<style>html{color-scheme:light}:root{padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}'
            'body{margin:0}img{max-width:100%}[hidden]{display:none!important}</style>\n'
            + html.replace("<main", "</head>\n<body>\n<main", 1) + "\n</body>\n</html>\n")
    (SITE / "v2.html").write_text(page, encoding="utf-8")
    print(f"site/v2.html ({len(page) // 1024} KB) · rerank − leve {sgn(rl['diff'])} · gasto juiz US$ {total:.2f}")
    if args.fragment:
        Path(args.fragment).write_text(html, encoding="utf-8")


if __name__ == "__main__":
    main()
