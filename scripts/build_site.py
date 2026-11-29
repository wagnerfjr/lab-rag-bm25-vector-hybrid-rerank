"""Gera o artigo do LAB01 (GitHub Pages) a partir do modelo + resultados.

Tabelas, gráficos (SVG inline) e números do texto saem de results/*.json, nunca digitados:
se um resultado mudar, rode de novo e o artigo acompanha.

Entradas:  site/article.template.html, results/{retrieval_metrics,final_report,bootstrap_ci}_v1.json,
           results/ragas_v1.usage.jsonl, results/answers_v1.public.jsonl
Saídas:    site/index.html            (página completa, servida pelo GitHub Pages)
           [--fragment caminho.html]  (só o conteúdo, sem <html>/<head>, para prévia como Artifact)

Uso:  python scripts/build_site.py [--fragment /tmp/artigo.html]
"""
import argparse
import json
import math
from pathlib import Path

R, SITE = Path("results"), Path("site")
ORDER = ["bm25", "vector", "hybrid", "hybrid_rerank", "hybrid_rerank_lite"]
NAME = {"bm25": "BM25", "vector": "Vetor", "hybrid": "Híbrido (RRF)", "hybrid_rerank": "Híbrido + rerank",
        "hybrid_rerank_lite": "Híbrido + rerank leve"}
SHORT = {"bm25": "BM25", "vector": "Vetor", "hybrid": "Híbrido", "hybrid_rerank": "Rerank",
         "hybrid_rerank_lite": "Rerank leve"}
CAT = {"direct": "Diretas", "lexical_exact": "Termos exatos", "relational": "Relacionais"}
JUDGE_IN, JUDGE_OUT = 2.00 / 1e6, 10.00 / 1e6  # só para a execução de teste gravada sem preço


def br(v, nd=3):
    return f"{v:.{nd}f}".replace(".", ",")


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def load():
    ret = json.load(open(R / "retrieval_metrics_v1.json", encoding="utf-8"))
    fin = json.load(open(R / "final_report_v1.json", encoding="utf-8"))
    ci = json.load(open(R / "bootstrap_ci_v1.json", encoding="utf-8"))
    usage = [json.loads(l) for l in open(R / "ragas_v1.usage.jsonl", encoding="utf-8") if l.strip()]
    answers = [json.loads(l) for l in open(R / "answers_v1.public.jsonl", encoding="utf-8") if l.strip()]
    return ret, fin, ci, usage, answers


def costs(usage, answers):
    judge, calls = 0.0, 0
    for u in usage:
        for m, x in u["models"].items():
            if m.startswith("gpt-6.2-sol"):
                calls += x["calls"]
        if u.get("total_cost_usd") is not None:
            judge += u["total_cost_usd"]
        else:
            judge += sum(x["input_tokens"] * JUDGE_IN + x["output_tokens"] * JUDGE_OUT
                         for m, x in u["models"].items() if m.startswith("gpt-6.2-sol"))
    gen = sum(a["usage"]["input_tokens"] * 0.10 / 1e6 + a["usage"]["output_tokens"] * 0.50 / 1e6 for a in answers)
    return judge, gen, calls


def table(head, rows, best_cols=(), lower_better=()):
    """rows = [(nome, [valores numéricos ou str])]; destaca o melhor de cada coluna em best_cols."""
    best = {}
    for c in best_cols:
        vals = [r[1][c] for r in rows]
        best[c] = min(vals) if c in lower_better else max(vals)
    th = "".join(f"<th>{esc(h)}</th>" for h in head)
    trs = []
    for name, vals in rows:
        tds = []
        for c, v in enumerate(vals):
            txt = v if isinstance(v, str) else br(v)
            cls = ' class="best"' if c in best and v == best[c] else ""
            tds.append(f"<td{cls}>{txt}</td>")
        trs.append(f"<tr><td><strong>{esc(name)}</strong></td>{''.join(tds)}</tr>")
    return f'<div class="table-wrap"><table><thead><tr>{th}</tr></thead><tbody>{"".join(trs)}</tbody></table></div>'


def figure(svg, caption, wide=False):
    cls = ' class="wide"' if wide else ""
    return f"<figure{cls}>{svg}<figcaption>{caption}</figcaption></figure>"


def chart_category(ret):
    cats = list(CAT)
    vals = {}
    for c in cats:
        qs = [q for q, d in ret["per_question"].items() if d["_category"] == c]
        for s in ORDER:
            vals[(c, s)] = sum(ret["per_question"][q][s]["ndcg@10"] for q in qs) / len(qs)
    W, base, h, bw, gap = 760, 320, 220, 30, 8
    span = 5 * bw + 4 * gap
    gw = 680 / len(cats)
    op = {"bm25": 1, "vector": .45, "hybrid": .6, "hybrid_rerank": 1, "hybrid_rerank_lite": .8}
    parts = [f'<svg viewBox="0 0 {W} 370" role="img" aria-label="O BM25 lidera nos termos exatos e desaba nas perguntas diretas" font-size="12">',
             '<text x="40" y="26" font-size="15" font-weight="600" class="c-ink">O BM25 lidera nos termos exatos e desaba nas perguntas diretas</text>',
             '<text x="40" y="46" font-size="11.5" class="c-muted">nDCG@10 por tipo de pergunta (1,0 = ordem perfeita)</text>']
    for i, s in enumerate(ORDER):
        cls = "c-accent" if s == "bm25" else "c-bar"
        parts.append(f'<rect x="{40 + i * 132}" y="62" width="12" height="12" rx="2" class="{cls}" fill-opacity="{op[s]}"/>'
                     f'<text x="{58 + i * 132}" y="72" font-size="11.5" class="c-muted">{SHORT[s]}</text>')
    for ci_, c in enumerate(cats):
        x0 = 40 + ci_ * gw + (gw - span) / 2
        for i, s in enumerate(ORDER):
            v = vals[(c, s)]
            x, y = x0 + i * (bw + gap), base - v * h
            cls = "c-accent" if s == "bm25" else "c-bar"
            parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw}" height="{base - y:.1f}" rx="2" class="{cls}" fill-opacity="{op[s]}"><title>{CAT[c]} · {SHORT[s]}: {br(v)}</title></rect>')
            wt = ' font-weight="600"' if s == "bm25" else ""
            tc = "c-ink" if s == "bm25" else "c-muted"
            parts.append(f'<text x="{x + bw / 2:.1f}" y="{y - 6:.1f}" text-anchor="middle" font-size="10.5"{wt} class="{tc}">{br(v, 2)}</text>')
        parts.append(f'<text x="{x0 + span / 2:.1f}" y="{base + 24}" text-anchor="middle" font-size="13" class="c-ink">{CAT[c]}</text>')
    parts.append(f'<line x1="40" x2="720" y1="{base}" y2="{base}" class="s-muted" stroke-width="1"/></svg>')
    return figure("".join(parts), "Média de nDCG@10 por grupo de perguntas: 10 diretas, 10 de termos exatos, 5 relacionais. "
                  "Fonte: <code>results/retrieval_metrics_v1.json</code>.")


def chart_ci(ci):
    pairs = ci["nDCG@10"]["pairs"]
    rows = sorted(({"k": k, **v} for k, v in pairs.items()), key=lambda r: -r["diff"])
    vmin, vmax, x0, x1 = -0.1, 0.35, 230, 650
    X = lambda v: x0 + (v - vmin) / (vmax - vmin) * (x1 - x0)
    y0, step = 100, 30
    yend = y0 + (len(rows) - 1) * step
    H = yend + 70
    lab = lambda k: " − ".join(SHORT[p] for p in k.split(" - "))
    sgn = lambda v: ("+" if v > 0 else "") + br(v)
    parts = [f'<svg viewBox="0 0 760 {H}" role="img" aria-label="Híbrido contra vetor e rerank contra rerank leve: os intervalos cruzam o zero" font-size="12.5">',
             '<text x="24" y="26" font-size="15" font-weight="600" class="c-ink">Híbrido × vetor e rerank × rerank leve: os intervalos cruzam o zero</text>',
             '<text x="24" y="46" font-size="11.5" class="c-muted">Diferença de nDCG@10 entre pares, intervalo de 95% (bootstrap pareado, 10 mil reamostragens, n = 25)</text>',
             '<circle cx="30" cy="68" r="5" class="c-accent"/><text x="42" y="72" font-size="11.5" class="c-muted">intervalo acima de zero: diferença consistente</text>',
             '<circle cx="360" cy="68" r="5" class="c-bar"/><text x="372" y="72" font-size="11.5" class="c-muted">cruza o zero: não dá para dizer quem é melhor</text>']
    for t in (-0.1, 0, 0.1, 0.2, 0.3):
        cls = "s-muted" if t == 0 else "s-rule"
        parts.append(f'<line x1="{X(t):.1f}" x2="{X(t):.1f}" y1="86" y2="{yend + 16}" class="{cls}" stroke-width="{1.3 if t == 0 else 1}"/>'
                     f'<text x="{X(t):.1f}" y="{yend + 36}" text-anchor="middle" font-size="11.5" class="c-muted">{"0" if t == 0 else sgn(t)[:-2]}</text>')
    for i, r in enumerate(rows):
        y = y0 + i * step
        real = r["lo"] > 0
        c, s = ("c-accent", "s-accent") if real else ("c-bar", "s-bar")
        parts.append(f'<text x="24" y="{y + 4}" class="c-ink">{lab(r["k"])}</text>'
                     f'<line x1="{X(r["lo"]):.1f}" x2="{X(r["hi"]):.1f}" y1="{y}" y2="{y}" class="{s}" stroke-width="2.5"><title>{lab(r["k"])}: {sgn(r["diff"])} [{sgn(r["lo"])}, {sgn(r["hi"])}]</title></line>'
                     f'<circle cx="{X(r["diff"]):.1f}" cy="{y}" r="5" class="{c}"/>'
                     f'<text x="736" y="{y + 4}" text-anchor="end"{" font-weight=\"600\"" if real else ""} class="{"c-ink" if real else "c-muted"}">{sgn(r["diff"])}</text>')
    parts.append(f'<text x="{x0}" y="{yend + 58}" font-size="11.5" class="c-muted">← a segunda é melhor · a primeira é melhor →</text></svg>')
    return figure("".join(parts), "Cada linha compara duas estratégias sobre as mesmas perguntas sorteadas. Fonte: <code>results/bootstrap_ci_v1.json</code>.")


def chart_tradeoff(fin):
    lo_s, hi_s = 2, 100
    X = lambda s: 90 + (math.log10(s) - math.log10(lo_s)) / (math.log10(hi_s) - math.log10(lo_s)) * 610
    Y = lambda v: 330 - (v - 0.5) / 0.35 * 250
    # posição do rótulo de cada ponto (dx, dy, âncora): Vetor e Híbrido caem quase no mesmo lugar
    off = {"bm25": (12, 4, "start"), "vector": (12, 20, "start"), "hybrid": (-12, -10, "end"),
           "hybrid_rerank": (-12, -12, "end"), "hybrid_rerank_lite": (12, -12, "start")}
    parts = ['<svg viewBox="0 0 760 390" role="img" aria-label="O rerank leve chega perto da qualidade do pesado em um sétimo do tempo" font-size="12">',
             '<text x="24" y="26" font-size="15" font-weight="600" class="c-ink">O rerank leve chega perto do pesado em um sétimo do tempo</text>',
             '<text x="24" y="46" font-size="11.5" class="c-muted">nDCG@10 contra tempo de resposta ponta a ponta (mediana, escala logarítmica) · desistências em 25</text>']
    for v in (0.5, 0.6, 0.7, 0.8):
        parts.append(f'<line x1="90" x2="700" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="s-rule"/>'
                     f'<text x="80" y="{Y(v) + 4:.1f}" text-anchor="end" font-size="11.5" class="c-muted">{br(v, 1)}</text>')
    for s in (2, 5, 10, 20, 50, 100):
        parts.append(f'<line x1="{X(s):.1f}" x2="{X(s):.1f}" y1="{Y(0.5):.1f}" y2="{Y(0.5) + 5:.1f}" class="s-muted"/>'
                     f'<text x="{X(s):.1f}" y="{Y(0.5) + 20:.1f}" text-anchor="middle" font-size="11.5" class="c-muted">{s} s</text>')
    parts.append(f'<line x1="90" x2="700" y1="{Y(0.5):.1f}" y2="{Y(0.5):.1f}" class="s-muted"/>')
    for s in ORDER:
        d = fin[s]
        x, y = X(d["e2e_ms"] / 1000), Y(d["ndcg10"])
        acc = s == "hybrid_rerank_lite"
        dx, dy, anc = off[s]
        sec = f'{br(d["e2e_ms"] / 1000, 1)} s · desistiu {len(d["false_abst"])}/{d["n_ans"]}'
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{7 if acc else 6}" class="{"c-accent" if acc else "c-bar"}"><title>{NAME[s]}: nDCG@10 {br(d["ndcg10"])}, {sec}</title></circle>'
                     f'<text x="{x + dx:.1f}" y="{y + dy:.1f}" text-anchor="{anc}" font-weight="600" class="c-ink">{SHORT[s]} · {br(d["ndcg10"])}</text>'
                     f'<text x="{x + dx:.1f}" y="{y + dy + 15:.1f}" text-anchor="{anc}" font-size="11" class="c-muted">{sec}</text>')
    parts.append("</svg>")
    return figure("".join(parts), "O custo de gerar a resposta é o mesmo nas cinco (cerca de US$ 0,19 por mil respostas); o que muda é o tempo. "
                  "Latência medida uma vez por pergunta numa VPS com 2 vCPU, sem GPU. Fonte: <code>results/final_report_v1.json</code>.", wide=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fragment", help="grava também só o conteúdo (sem <html>/<head>) neste caminho")
    args = ap.parse_args()
    ret, fin, ci, usage, answers = load()
    judge, gen, calls = costs(usage, answers)
    sm = ret["summary"]

    t_ret = table(["estratégia", "nDCG@10", "Recall@5", "Recall@10", "MRR", "1º relevante"],
                  [(NAME[s], [sm[s]["ndcg@10"], sm[s]["recall@5"], sm[s]["recall@10"], sm[s]["mrr"],
                              f'{sm[s]["precision@1"]:.0%}']) for s in ORDER], best_cols=(0, 1, 2, 3))
    t_ans = table(["estratégia", "faithfulness", "answer relevancy", "context precision", "context recall", "desistências"],
                  [(NAME[s], [fin[s]["faith"], fin[s]["ans_rel"], fin[s]["ctx_prec"], fin[s]["ctx_rec"],
                              f'{len(fin[s]["false_abst"])} de {fin[s]["n_ans"]}']) for s in ORDER], best_cols=(2, 3))

    subs = {
        "{{BEST_NDCG}}": br(max(sm[s]["ndcg@10"] for s in ORDER)),
        "{{ABST_BM25}}": str(len(fin["bm25"]["false_abst"])),
        "{{ABST_RERANK}}": str(len(fin["hybrid_rerank"]["false_abst"])),
        "{{RERANK_S}}": str(round(fin["hybrid_rerank"]["e2e_ms"] / 1000)),
        "{{JUDGE_X}}": str(int(round(judge / gen, -1))),
        "{{JUDGE_USD}}": br(judge, 2),
        "{{GEN_USD}}": br(gen, 2),
        "{{JUDGE_CALLS}}": f"{calls:,}".replace(",", "."),
        "{{TABLE_RETRIEVAL}}": t_ret,
        "{{TABLE_ANSWER}}": t_ans,
        "{{CHART_CATEGORY}}": chart_category(ret),
        "{{CHART_CI}}": chart_ci(ci),
        "{{CHART_TRADEOFF}}": chart_tradeoff(fin),
    }
    html = (SITE / "article.template.html").read_text(encoding="utf-8")
    for k, v in subs.items():
        html = html.replace(k, v)
    assert "{{" not in html, "placeholder sem valor: " + html[html.index("{{"):html.index("{{") + 30]

    page = ('<!doctype html>\n<html lang="pt-BR">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
            '<style>html{color-scheme:light}:root{padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}'
            'body{margin:0}img{max-width:100%}[hidden]{display:none!important}</style>\n'
            + html.replace("<main", "</head>\n<body>\n<main", 1) + "\n</body>\n</html>\n")
    (SITE / "index.html").write_text(page, encoding="utf-8")
    print(f"site/index.html ({len(page) // 1024} KB) · juiz US$ {judge:.2f} · geração US$ {gen:.4f} · {calls} chamadas")
    if args.fragment:
        Path(args.fragment).write_text(html, encoding="utf-8")
        print("fragmento →", args.fragment)


if __name__ == "__main__":
    main()
