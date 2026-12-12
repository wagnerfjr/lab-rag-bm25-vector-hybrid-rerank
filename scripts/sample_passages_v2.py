"""v2 — sorteia os trechos do corpus que servem de base para as perguntas novas.

Por que sortear: no v1 as perguntas saíram de trechos escolhidos à mão. Com 225 perguntas, o sorteio garante
cobertura do corpus inteiro (todo documento contribui) e evita que o autor puxe para os assuntos que já conhece.

Saída: data/evaluation/passages_v2/batch_NN.md (só para quem escreve as perguntas; não é publicado, porque
contém texto do corpus). Cada trecho tem um id estável P###.

  python scripts/sample_passages_v2.py            # 180 trechos isolados + 45 pares (relacionais)
"""
from __future__ import annotations

import random
import re
from collections import defaultdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "evaluation" / "passages_v2"
SEED = 20261211
N_SINGLE = 180          # direct + lexical_exact
N_PAIRS = 45            # relational
BATCH = 25
MIN_CHARS, MAX_CHARS = 500, 1300


def load_docs() -> dict[str, dict]:
    docs = {}
    for p in sorted(RAW.glob("*.md")):
        txt = p.read_text(encoding="utf-8")
        m = re.match(r"^---\n(.*?)\n---\n(.*)$", txt, re.S)
        # frontmatter "chave: valor" por linha (títulos têm ":" e não são YAML válido)
        meta = dict(l.split(": ", 1) for l in m.group(1).splitlines() if ": " in l)
        body = m.group(2)
        docs[meta["id"]] = {"topic": meta["topic"], "title": meta.get("title", ""), "body": body}
    return docs


def windows(body: str) -> list[str]:
    """Junta parágrafos em janelas de ~500–1300 caracteres, pulando as dominadas por código."""
    out, cur = [], ""
    in_code = False
    paras, buf = [], []
    for line in body.splitlines():
        if line.strip().startswith("```"):
            in_code = not in_code
        buf.append(line)
        if not line.strip() and not in_code:
            if "".join(buf).strip():
                paras.append("\n".join(buf).strip())
            buf = []
    if "".join(buf).strip():
        paras.append("\n".join(buf).strip())
    for para in paras:
        if len(cur) + len(para) > MAX_CHARS and len(cur) >= MIN_CHARS:
            out.append(cur)
            cur = ""
        cur = (cur + "\n\n" + para).strip()
    if len(cur) >= MIN_CHARS:
        out.append(cur)

    def prose_ratio(w: str) -> float:
        code = sum(len(b) for b in re.findall(r"```.*?```", w, re.S))
        return 1 - code / max(len(w), 1)

    return [w for w in out if prose_ratio(w) >= 0.5]


def v1_seeds() -> list[str]:
    qs = yaml.safe_load((ROOT / "data/evaluation/questions_v1.yaml").read_text(encoding="utf-8"))["questions"]
    return [s.lower() for q in qs for s in q.get("seed_phrases") or []]


def main() -> None:
    rng = random.Random(SEED)
    docs = load_docs()
    seeds = v1_seeds()
    pool = {}
    for did, d in docs.items():
        ws = [w for w in windows(d["body"]) if not any(s in w.lower() for s in seeds)]
        if ws:
            pool[did] = ws

    # 1 trecho por documento; o resto vai em rodízio para os documentos com MAIS janelas (ordem decrescente),
    # +1 por documento por volta. Com 135 docs e 180 trechos: os 45 maiores recebem 1 a mais (não é proporcional).
    alloc = {did: 1 for did in pool}
    extra = N_SINGLE - len(alloc)
    weights = sorted(pool, key=lambda d: -len(pool[d]))
    i = 0
    while extra > 0:
        did = weights[i % len(weights)]
        if alloc[did] < len(pool[did]):
            alloc[did] += 1
            extra -= 1
        i += 1

    used = defaultdict(set)
    singles = []
    for did in sorted(alloc):
        idx = rng.sample(range(len(pool[did])), alloc[did])
        used[did].update(idx)
        singles += [(did, j) for j in idx]
    rng.shuffle(singles)

    by_topic = defaultdict(list)
    for did in pool:
        by_topic[docs[did]["topic"]].append(did)
    pairs = []
    topics = sorted(by_topic)
    while len(pairs) < N_PAIRS:
        t = topics[len(pairs) % len(topics)]
        a, b = rng.sample(sorted(by_topic[t]), 2)
        ja = rng.choice([j for j in range(len(pool[a])) if j not in used[a]] or range(len(pool[a])))
        jb = rng.choice([j for j in range(len(pool[b])) if j not in used[b]] or range(len(pool[b])))
        used[a].add(ja); used[b].add(jb)
        pairs.append(((a, ja), (b, jb)))

    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("batch_*.md"):
        old.unlink()
    items = [("single", s) for s in singles] + [("pair", p) for p in pairs]
    n = 0
    for b in range(0, len(items), BATCH):
        lines = []
        for kind, it in items[b:b + BATCH]:
            n += 1
            pid = f"P{n:03d}"
            parts = [it] if kind == "single" else list(it)
            lines.append(f"## {pid} [{kind}] " + " + ".join(f"{d} ({docs[d]['topic']})" for d, _ in parts))
            for d, j in parts:
                lines.append(f"### {d}\n{pool[d][j]}\n")
        (OUT / f"batch_{b // BATCH + 1:02d}.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"{len(pool)} docs com trechos | {len(singles)} isolados + {len(pairs)} pares | {n} itens em {OUT}")


if __name__ == "__main__":
    main()
