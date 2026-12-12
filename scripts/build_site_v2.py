"""Gera o artigo v2 do LAB01 (site/v2.html).

Mesmo princípio do build_site.py: tabelas, gráficos e números do texto saem de results/*.json, nunca digitados.
O CSS vem do site/article.template.html do v1 (uma fonte só para o visual dos dois artigos).

Entradas:  site/article_v2.template.html, site/article.template.html (só o <style>),
           results/{retrieval_metrics_v1,bootstrap_ci_v1,retrieval_metrics_v2,bootstrap_v2,origin_analysis_v2}.json,
           results/runs_pooling_v2.json (latência), results/judge_v2.usage.jsonl,
           results/judge_v2_agreement_{luna,sol}.json, data/evaluation/{questions_v2,judgments_v2}.yaml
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


def pfmt(r, key="p"):
    """p para o texto: na resolução do teste vira '≤ 1/(B+1)' (ou o ajustado correspondente), nunca 0"""
    at_floor = r["p"] <= r["p_min"] + 1e-15
    v = r[key]
    if at_floor:
        return "≤ " + br(v, 4 if v >= 1e-4 else 5)
    return br(v, 3) if v >= 0.001 else br(v, 4)


def load():
    j = lambda p: json.loads((R / p).read_text(encoding="utf-8"))
    usage = [json.loads(l) for l in (R / "judge_v2.usage.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    qrels = yaml.safe_load(Path("data/evaluation/judgments_v2.yaml").read_text(encoding="utf-8"))
    return (j("retrieval_metrics_v1.json"), j("bootstrap_ci_v1.json"), j("retrieval_metrics_v2.json"),
            j("bootstrap_v2.json"), j("origin_analysis_v2.json"), j("runs_pooling_v2.json")["_latency_ms"], usage,
            {m: j(f"judge_v2_agreement_{m}.json") for m in ("luna", "sol")}, qrels)


def orient(r, a, b):
    if (r["a"], r["b"]) == (a, b):
        return r
    return {**r, "a": a, "b": b, "diff": -r["diff"], "lo": -r["hi"], "hi": -r["lo"],
            "wins": r["losses"], "losses": r["wins"]}


def find(rows, a, b):
    for r in rows:
        if {r["a"], r["b"]} == {a, b}:
            return orient(r, a, b)
    raise KeyError((a, b))


def family(bs, label):
    return next(f for f in bs["secondary"] if f["label"] == label)


def chart_ci_compare(ci1, bs2):
    """Para cada par: o intervalo do v1 (n=25, cinza fino) e o do v2 (grosso; azul se significativo após Holm)."""
    rows = []
    for k, v1 in ci1["nDCG@10"]["pairs"].items():
        a, b = k.split(" - ")
        rows.append((a, b, v1, find(bs2["primary"], a, b)))
    rows.sort(key=lambda r: -r[3]["diff"])
    vmin, vmax, x0, x1 = -0.15, 0.35, 250, 650
    X = lambda v: x0 + (v - vmin) / (vmax - vmin) * (x1 - x0)
    y0, step = 104, 38
    yend = y0 + (len(rows) - 1) * step
    H = yend + 74
    parts = [f'<svg viewBox="0 0 760 {H}" role="img" aria-label="Intervalos de 95% das diferenças de nDCG@10 no v1 e no v2" font-size="12.5">',
             '<text x="24" y="26" font-size="15" font-weight="600" class="c-ink">Com mais perguntas, os intervalos encolhem</text>',
             '<text x="24" y="46" font-size="11.5" class="c-muted">Diferença de nDCG@10 entre pares, IC 95% (bootstrap pareado). Fina: v1 (25 perguntas). Grossa: v2 (248, conjunto majoritariamente sintético).</text>',
             '<circle cx="30" cy="70" r="5" class="c-accent"/><text x="42" y="74" font-size="11.5" class="c-muted">v2: significativo na família primária (permutação + Holm)</text>',
             '<circle cx="420" cy="70" r="5" class="c-bar"/><text x="432" y="74" font-size="11.5" class="c-muted">v2: não significativo</text>']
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
    return figure("".join(parts), "Cada linha compara duas estratégias sobre as mesmas perguntas. O v1 usa as 25 perguntas do primeiro artigo; o v2, "
                  "as 248 com resposta (as 25 do v1 mais 223 sintéticas). Fontes: <code>results/bootstrap_ci_v1.json</code> e "
                  "<code>results/bootstrap_v2.json</code>.", wide=True)


def chart_origin(oa):
    """vetor − híbrido por categoria, separado por origem"""
    cats = list(CAT)
    g = oa["by_origin_category"]
    vals = {(o, c): g[f"{o}|{c}"]["vector_minus_hybrid"] for o in ("v1", "v2") for c in cats}
    ns = {(o, c): g[f"{o}|{c}"]["n"] for o in ("v1", "v2") for c in cats}
    base, scale = 190, 450  # y do zero; px por unidade de nDCG
    parts = ['<svg viewBox="0 0 760 350" role="img" aria-label="Vetor menos híbrido por categoria, separado por origem das perguntas" font-size="12">',
             '<text x="40" y="26" font-size="15" font-weight="600" class="c-ink">Diretas e termos exatos: o vetor ganha mais do híbrido nas perguntas sintéticas</text>',
             '<text x="40" y="46" font-size="11.5" class="c-muted">nDCG@10 do vetor menos o do híbrido, por categoria e origem (acima de zero: vetor melhor)</text>',
             '<rect x="40" y="60" width="12" height="12" rx="2" class="c-bar"/><text x="58" y="70" font-size="11.5" class="c-muted">v1 — escritas pelo autor</text>',
             '<rect x="250" y="60" width="12" height="12" rx="2" class="c-accent"/><text x="268" y="70" font-size="11.5" class="c-muted">v2 — sintéticas (geradas a partir de trechos)</text>']
    gw, bw = 220, 56
    for ci, c in enumerate(cats):
        x0 = 70 + ci * gw
        for oi, o in enumerate(("v1", "v2")):
            v = vals[(o, c)]
            x = x0 + oi * (bw + 14)
            y, h = (base - v * scale, v * scale) if v >= 0 else (base, -v * scale)
            parts.append(f'<rect x="{x}" y="{y:.1f}" width="{bw}" height="{max(h, 1):.1f}" rx="2" class="{"c-accent" if o == "v2" else "c-bar"}">'
                         f'<title>{CAT[c]} · {o}: {sgn(v)} (n={ns[(o, c)]})</title></rect>')
            ty = (y - 6) if v >= 0 else (base + h + 14)
            parts.append(f'<text x="{x + bw / 2}" y="{ty:.1f}" text-anchor="middle" font-size="11" class="c-ink">{sgn(v, 2)}</text>'
                         f'<text x="{x + bw / 2}" y="{base + 140}" text-anchor="middle" font-size="10.5" class="c-muted">n={ns[(o, c)]}</text>')
        parts.append(f'<text x="{x0 + bw + 7}" y="{base + 122}" text-anchor="middle" font-size="13" class="c-ink">{CAT[c]}</text>')
    parts.append(f'<line x1="40" x2="720" y1="{base}" y2="{base}" class="s-muted" stroke-width="1"/></svg>')
    return figure("".join(parts), "Descritivo. Com 5 a 10 perguntas por grupo no v1, cada barra cinza é muito incerta. "
                  "Fonte: <code>results/origin_analysis_v2.json</code>.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fragment")
    args = ap.parse_args()
    ret1, ci1, ret2, bs2, oa, lat, usage, agree, qrels = load()
    s1, s2 = ret1["summary"], ret2["summary"]
    n2 = ret2["_meta"]["n"]
    qs = yaml.safe_load(Path("data/evaluation/questions_v2.yaml").read_text(encoding="utf-8"))["questions"]
    n_new = sum(q["origin"] == "v2" for q in qs)
    n_new_ans = sum(q["origin"] == "v2" and q["answerable"] for q in qs)
    ncat = {c: sum(1 for q in qs if q["origin"] == "v2" and q["category"] == c) for c in CAT}
    P = bs2["primary"]
    rl, vh, lv = find(P, "hybrid_rerank", "hybrid_rerank_lite"), find(P, "vector", "hybrid"), find(P, "hybrid_rerank_lite", "vector")
    sens = bs2["sensitivity"]["doc_components"]
    rl_c, vh_c = find(sens["rows"], "hybrid_rerank", "hybrid_rerank_lite"), find(sens["rows"], "vector", "hybrid")
    rl_v1 = find(family(bs2, "origem v1 · ndcg@10")["rows"], "hybrid_rerank", "hybrid_rerank_lite")
    vh_v1 = find(family(bs2, "origem v1 · ndcg@10")["rows"], "vector", "hybrid")
    vh_v2 = find(family(bs2, "origem v2 · ndcg@10")["rows"], "vector", "hybrid")
    cost = {u["out"]: u["total_cost_usd"] for u in usage}
    pilot_luna, pilot_sol = cost["results/judge_v2.pilot_luna.jsonl"], cost["results/judge_v2.pilot_sol.jsonl"]
    full = cost["results/judge_v2.jsonl"]
    total = sum(cost.values())
    po = qrels["_meta"]["pairs_by_origin"]
    med = lambda k: statistics.median(lat[k])
    og, oc, perm = oa["by_origin"], oa["by_origin_category"], oa["origin_permutation"]

    t_ret = table(["estratégia", "nDCG@10 v1 (25)", f"nDCG@10 v2 ({n2})", "Recall@5", "Recall@10", "MRR"],
                  [(NAME[s], [s1[s]["ndcg@10"], s2[s]["ndcg@10"], s2[s]["recall@5"], s2[s]["recall@10"], s2[s]["mrr"]])
                   for s in ORDER], best_cols=(0, 1, 2, 3, 4))
    t_prim = table(["comparação (A − B)", "Δ nDCG@10", "IC 95%", "p (Holm)", "A melhor / B melhor / empate"],
                   [(f"{SHORT[r['a']]} − {SHORT[r['b']]}", [sgn(r["diff"]), f'{sgn(r["lo"])} a {sgn(r["hi"])}', pfmt(r, "p_holm"),
                                                           f'{r["wins"]} / {r["losses"]} / {r["ties"]}'])
                    for r in sorted((orient(x, x["a"], x["b"]) if x["diff"] >= 0 else orient(x, x["b"], x["a"]) for x in P),
                                    key=lambda r: -r["diff"])])
    sub = [("diretas", "categoria direct · ndcg@10"), ("termos exatos", "categoria lexical_exact · ndcg@10"),
           ("relacionais", "categoria relational · ndcg@10"), ("só as 25 do v1", "origem v1 · ndcg@10"),
           ("só as 223 sintéticas", "origem v2 · ndcg@10")]
    t_rl = table(["recorte (exploratório)", "n", "rerank − leve", "IC 95%", "p bruto"],
                 [(lab, [str(f["n"]), sgn(r["diff"]), f'{sgn(r["lo"])} a {sgn(r["hi"])}', pfmt(r)])
                  for lab, key in sub for f in [family(bs2, key)] for r in [find(f["rows"], "hybrid_rerank", "hybrid_rerank_lite")]])
    t_origin = table(["origem × categoria", "n", "BM25", "vetor", "híbrido", "vetor − híbrido", "BM25 sem relevante", "sobreposição lexical"],
                     [(f"{o} · {CAT[c].lower()}", [str(oc[f'{o}|{c}']["n"]), oc[f"{o}|{c}"]["ndcg"]["bm25"], oc[f"{o}|{c}"]["ndcg"]["vector"],
                                                   oc[f"{o}|{c}"]["ndcg"]["hybrid"], sgn(oc[f"{o}|{c}"]["vector_minus_hybrid"]),
                                                   f'{oc[f"{o}|{c}"]["bm25_ndcg_zero"]} ({oc[f"{o}|{c}"]["bm25_ndcg_zero"] / oc[f"{o}|{c}"]["n"]:.0%})',
                                                   br(oc[f"{o}|{c}"]["lexical_overlap_mean"], 2)])
                      for c in CAT for o in ("v1", "v2")])
    t_judge = table(["juiz", "concordância exata", "relevante sim/não", "kappa ponderado", "custo do piloto"],
                    [("gpt-6-luna", [f'{agree["luna"]["exact"]:.0%}', f'{agree["luna"]["binary"]:.0%}', agree["luna"]["weighted_kappa"], f"US$ {br(pilot_luna, 2)}"]),
                     ("gpt-6.2-sol", [f'{agree["sol"]["exact"]:.0%}', f'{agree["sol"]["binary"]:.0%}', agree["sol"]["weighted_kappa"], f"US$ {br(pilot_sol, 2)}"])],
                    best_cols=(2,))
    cm_l, cm_s = agree["luna"]["confusion_human_rows_llm_cols"], agree["sol"]["confusion_human_rows_llm_cols"]
    up = lambda cm: cm[0][1] + cm[0][2] + cm[1][2]
    down = lambda cm: cm[1][0] + cm[2][0] + cm[2][1]
    ov = lambda o, c: br(oc[f"{o}|{c}"]["lexical_overlap_mean"], 2)
    nd = lambda o, c, s: br(oc[f"{o}|{c}"]["ndcg"][s])

    subs = {
        "{{N2}}": str(n2), "{{NQ}}": str(len(qs)), "{{NUNANS}}": str(len(qs) - n2),
        "{{N_NEW}}": str(n_new), "{{N_NEW_ANS}}": str(n_new_ans), "{{N_NEW_UNANS}}": str(n_new - n_new_ans),
        "{{N_DIR}}": str(ncat["direct"]), "{{N_LEX}}": str(ncat["lexical_exact"]), "{{N_REL}}": str(ncat["relational"]),
        "{{RL_D}}": sgn(rl["diff"]), "{{RL_LO}}": sgn(rl["lo"]), "{{RL_HI}}": sgn(rl["hi"]), "{{RL_PH}}": pfmt(rl, "p_holm"),
        "{{RL_W}}": str(rl["wins"]), "{{RL_L}}": str(rl["losses"]), "{{RL_T}}": str(rl["ties"]),
        "{{RL_C_LO}}": sgn(rl_c["lo"]), "{{RL_C_HI}}": sgn(rl_c["hi"]),
        "{{RL_V1_D}}": sgn(rl_v1["diff"]), "{{RL_V1_LO}}": sgn(rl_v1["lo"]), "{{RL_V1_HI}}": sgn(rl_v1["hi"]),
        "{{VH_D}}": sgn(vh["diff"]), "{{VH_LO}}": sgn(vh["lo"]), "{{VH_HI}}": sgn(vh["hi"]), "{{VH_PH}}": pfmt(vh, "p_holm"),
        "{{VH_C_LO}}": sgn(vh_c["lo"]), "{{VH_C_HI}}": sgn(vh_c["hi"]), "{{VH_C_PH}}": pfmt(vh_c, "p_holm"),
        "{{VH_V1}}": sgn(vh_v1["diff"]), "{{VH_V1_LO}}": sgn(vh_v1["lo"]), "{{VH_V1_HI}}": sgn(vh_v1["hi"]),
        "{{VH_V2}}": sgn(vh_v2["diff"]), "{{VH_V2_LO}}": sgn(vh_v2["lo"]), "{{VH_V2_HI}}": sgn(vh_v2["hi"]),
        "{{LV_D}}": sgn(lv["diff"]), "{{LV_LO}}": sgn(lv["lo"]), "{{LV_HI}}": sgn(lv["hi"]), "{{LV_PH}}": pfmt(lv, "p_holm"),
        "{{SENS_GROUPS}}": str(sens["groups"]), "{{SENS_MAX}}": str(sens["largest"][0]),
        "{{B_TEST}}": f'{bs2["_meta"]["B_primary_test"]:,}'.replace(",", "."), "{{N_SEC}}": str(bs2["_meta"]["secondary_tests"]),
        "{{V1_HYB}}": br(s1["hybrid"]["ndcg@10"]), "{{V1_VEC}}": br(s1["vector"]["ndcg@10"]),
        "{{V2_HYB}}": br(s2["hybrid"]["ndcg@10"]), "{{V2_VEC}}": br(s2["vector"]["ndcg@10"]),
        "{{BM25_V1_LEX}}": nd("v1", "lexical_exact", "bm25"), "{{BM25_V2_LEX}}": nd("v2", "lexical_exact", "bm25"),
        "{{OV_V1_LEX}}": ov("v1", "lexical_exact"), "{{OV_V2_LEX}}": ov("v2", "lexical_exact"),
        "{{BM25_V2_DIR}}": nd("v2", "direct", "bm25"),
        "{{Z_V2_DIR}}": f'{oc["v2|direct"]["bm25_ndcg_zero"] / oc["v2|direct"]["n"]:.0%}',
        "{{VH_BM25_ZERO}}": sgn(og["v2"]["vector_minus_hybrid_when_bm25_zero"]),
        "{{VH_BM25_FINDS}}": sgn(og["v2"]["vector_minus_hybrid_when_bm25_finds"]),
        "{{PERM_GAP}}": sgn(perm["all_categories"]["gap_v2_minus_v1"]), "{{PERM_P}}": br(perm["all_categories"]["p"], 3),
        "{{PERM_P_HOLM}}": br(perm["all_categories"]["p_holm_4_tests"], 3),
        "{{PERM_CI_LO}}": sgn(perm["all_categories"]["clustered_ci95"][0]), "{{PERM_CI_HI}}": sgn(perm["all_categories"]["clustered_ci95"][1]),
        "{{PERM_V1_GROUPS}}": str(perm["all_categories"]["clusters"]["groups_with_v1"]),
        "{{OV_V1_DIR}}": ov("v1", "direct"), "{{OV_V2_DIR}}": ov("v2", "direct"), "{{BM25_V1_DIR}}": nd("v1", "direct", "bm25"),
        "{{OV_V1_REL}}": ov("v1", "relational"), "{{OV_V2_REL}}": ov("v2", "relational"),
        "{{BM25_V1_REL}}": nd("v1", "relational", "bm25"), "{{BM25_V2_REL}}": nd("v2", "relational", "bm25"),
        "{{LAT_RR}}": br(med("rerank") / 1000, 0), "{{LAT_LITE}}": br(med("rerank_lite") / 1000, 1),
        "{{LAT_X}}": str(round(med("rerank") / med("rerank_lite"))),
        # mediana da SOMA por pergunta (as listas de latência estão na mesma ordem das perguntas)
        "{{LAT_UP}}": br(statistics.median(map(sum, zip(*(lat[k] for k in ("bm25", "embed_query", "vector_search", "hybrid_fusion"))))) / 1000, 1),
        "{{K_LUNA}}": br(agree["luna"]["weighted_kappa"], 2), "{{K_SOL}}": br(agree["sol"]["weighted_kappa"], 2),
        "{{AG_PAIRS}}": str(agree["luna"]["pairs"]),
        "{{UP_LUNA}}": str(up(cm_l)), "{{DOWN_LUNA}}": str(down(cm_l)), "{{UP_SOL}}": str(up(cm_s)), "{{DOWN_SOL}}": str(down(cm_s)),
        "{{PAIRS_LLM}}": f'{po["llm"]:,}'.replace(",", "."), "{{PAIRS_AUTHOR}}": str(po["author_v1"]),
        "{{REVIEW_N}}": str(qrels["_meta"]["human_review"]["sample_size"]),
        "{{USD_FULL}}": br(full, 2), "{{USD_PILOTS}}": br(pilot_luna + pilot_sol, 2),
        "{{USD_TOTAL}}": br(total, 2), "{{BRL_TOTAL}}": br(total * 6, 2),
        "{{TABLE_RETRIEVAL}}": t_ret, "{{TABLE_PRIMARY}}": t_prim, "{{TABLE_RL}}": t_rl, "{{TABLE_JUDGE}}": t_judge,
        "{{TABLE_ORIGIN}}": t_origin,
        "{{CHART_CI}}": chart_ci_compare(ci1, bs2), "{{CHART_ORIGIN}}": chart_origin(oa),
    }
    assert qrels["_meta"]["human_review"]["status"] == "pendente", "atualize o texto da revisão humana no template"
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
    print(f"site/v2.html ({len(page) // 1024} KB) · rerank − leve {sgn(rl['diff'])} (Holm {pfmt(rl, 'p_holm')}) · "
          f"juiz US$ {full:.2f} final + US$ {pilot_luna + pilot_sol:.2f} pilotos")
    if args.fragment:
        Path(args.fragment).write_text(html, encoding="utf-8")


if __name__ == "__main__":
    main()
