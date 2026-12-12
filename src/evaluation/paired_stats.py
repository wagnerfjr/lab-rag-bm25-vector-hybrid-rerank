"""Testes pareados para comparar duas estratégias de recuperação sobre as MESMAS perguntas.

Só biblioteca padrão (roda sem numpy). Usado por scripts/bootstrap_v2.py e testado em tests/test_paired_stats.py.

Unidade de análise: a diferença por pergunta d_i = métrica_A(i) − métrica_B(i).

Teste de hipótese — permutação pareada por inversão de sinal (sign-flip):
  H0: para cada pergunta, os rótulos A/B são permutáveis (as duas estratégias são equivalentes), o que implica
  que d_i tem distribuição simétrica em torno de 0. Sob H0, trocar o sinal de qualquer d_i gera um conjunto de
  dados igualmente provável. Estatística: T = média(d). p = (1 + #{|T*| ≥ |T_obs|}) / (B + 1), com B inversões
  aleatórias (Monte Carlo). Esse estimador nunca dá 0: a menor resposta possível é 1/(B+1).
  Por que não o bootstrap usado antes: a fração de reamostragens bootstrap de um lado do zero NÃO é um p-valor
  (a distribuição bootstrap está centrada na diferença observada, não em H0).
  Diferenças nulas (empates) não mudam com a inversão; entram no denominador da média, como devem.
  Alcance: o teste é exato SÓ sob essa intercambialidade dos sinais (diferenças simétricas em torno de 0 e
  unidades independentes). Não é um teste de igualdade de médias válido para qualquer distribuição: com
  diferenças assimétricas de média zero, o nível pode não ser o nominal.

Intervalo de confiança — bootstrap percentil pareado: reamostra perguntas com reposição e recalcula média(d).

Versão agrupada (análise de sensibilidade): quando perguntas não são independentes (ex.: várias perguntas do
mesmo documento), a unidade passa a ser o grupo. O IC reamostra grupos inteiros; o teste inverte o sinal da
SOMA de cada grupo (válido se os grupos são independentes entre si sob H0).
"""
from __future__ import annotations

import random
from statistics import mean


def sign_flip_p(d: list[float], B: int, rng: random.Random, groups: list[int] | None = None) -> float:
    """p bilateral do teste de inversão de sinal; groups = id do grupo de cada pergunta (None = pergunta a pergunta)."""
    if groups is None:
        units = list(d)
    else:
        acc: dict[int, float] = {}
        for g, x in zip(groups, d):
            acc[g] = acc.get(g, 0.0) + x
        units = list(acc.values())
    obs = abs(sum(units))
    if obs == 0:
        return 1.0
    eps = 1e-12 * max(1.0, obs)  # tolerância de ponto flutuante: empates contam como "tão extremo quanto"
    n, hits = len(units), 0
    for _ in range(B):
        bits = rng.getrandbits(n)
        t = 0.0
        for i in range(n):
            t += units[i] if (bits >> i) & 1 else -units[i]
        if abs(t) >= obs - eps:
            hits += 1
    return (1 + hits) / (B + 1)


def bootstrap_ci(d: list[float], B: int, rng: random.Random, groups: list[int] | None = None,
                 level: float = 0.95) -> tuple[float, float]:
    """IC percentil da média de d; com groups, reamostra grupos inteiros (média sobre as perguntas sorteadas)."""
    if groups is None:
        blocks = [[x] for x in d]
    else:
        by: dict[int, list[float]] = {}
        for g, x in zip(groups, d):
            by.setdefault(g, []).append(x)
        blocks = list(by.values())
    sums = [sum(b) for b in blocks]
    sizes = [len(b) for b in blocks]
    k = len(blocks)
    stats = []
    for _ in range(B):
        s = n = 0
        for _ in range(k):
            j = rng.randrange(k)
            s += sums[j]
            n += sizes[j]
        stats.append(s / n)
    a = (1 - level) / 2
    return percentile(stats, a), percentile(stats, 1 - a)


def percentile(xs: list[float], q: float) -> float:
    xs = sorted(xs)
    i = q * (len(xs) - 1)
    lo, hi = int(i), min(int(i) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (i - lo)


def holm(ps: list[float]) -> list[float]:
    """p ajustados de Holm–Bonferroni (controle do erro por família), na ordem de entrada."""
    m = len(ps)
    order = sorted(range(m), key=lambda i: ps[i])
    out, running = [0.0] * m, 0.0
    for k, i in enumerate(order):
        running = max(running, min(1.0, (m - k) * ps[i]))
        out[i] = running
    return out


def compare(a: list[float], b: list[float], B_test: int, B_ci: int, rng: random.Random,
            groups: list[int] | None = None) -> dict:
    d = [x - y for x, y in zip(a, b)]
    lo, hi = bootstrap_ci(d, B_ci, rng, groups)
    return {"diff": mean(d), "lo": lo, "hi": hi, "p": sign_flip_p(d, B_test, rng, groups),
            "p_min": 1 / (B_test + 1), "n": len(d), "units": len(set(groups)) if groups else len(d),
            "wins": sum(x > 0 for x in d), "losses": sum(x < 0 for x in d), "ties": sum(x == 0 for x in d)}


def components(items: list[list[str]]) -> list[int]:
    """Agrupa itens que compartilham qualquer rótulo (componentes conexos). -> id do grupo de cada item."""
    parent: dict[str, str] = {}

    def find(x):
        while parent.setdefault(x, x) != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for labels in items:
        for l in labels[1:]:
            parent[find(l)] = find(labels[0])
        find(labels[0])
    roots: dict[str, int] = {}
    return [roots.setdefault(find(labels[0]), len(roots)) for labels in items]
