# Origem das perguntas × vetor/híbrido — v2 (descritivo)

| recorte | n | bm25 | vector | hybrid | rerank | lite | vetor − híbrido | BM25 nDCG=0 | BM25 vazio | sobreposição lexical (média) | v−h quando BM25 acha | v−h quando BM25 = 0 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| origem v1 | 25 | 0.567 | 0.710 | 0.735 | 0.793 | 0.752 | -0.026 | 3 | 1 | 0.36 | -0.059 (n=22) | 0.215 (n=3) |
| origem v2 | 223 | 0.461 | 0.676 | 0.589 | 0.744 | 0.686 | +0.087 | 39 | 3 | 0.32 | 0.019 (n=184) | 0.404 (n=39) |
| v1 × direct | 10 | 0.372 | 0.699 | 0.678 | 0.736 | 0.740 | +0.021 | 2 | 1 | 0.20 | 0.008 (n=8) | 0.074 (n=2) |
| v1 × lexical_exact | 10 | 0.817 | 0.716 | 0.860 | 0.852 | 0.778 | -0.144 | 0 | 0 | 0.56 | -0.144 (n=10) | — (n=0) |
| v1 × relational | 5 | 0.459 | 0.718 | 0.601 | 0.789 | 0.725 | +0.116 | 1 | 0 | 0.28 | 0.021 (n=4) | 0.497 (n=1) |
| v2 × direct | 89 | 0.303 | 0.674 | 0.506 | 0.705 | 0.659 | +0.168 | 26 | 3 | 0.19 | 0.087 (n=63) | 0.362 (n=26) |
| v2 × lexical_exact | 89 | 0.624 | 0.701 | 0.699 | 0.804 | 0.735 | +0.002 | 9 | 0 | 0.44 | -0.050 (n=80) | 0.468 (n=9) |
| v2 × relational | 45 | 0.453 | 0.631 | 0.537 | 0.702 | 0.643 | +0.093 | 4 | 0 | 0.32 | 0.050 (n=41) | 0.536 (n=4) |

Permutação das origens dentro de cada categoria: diferença em (vetor − híbrido) entre v2 e v1.
Só a linha `all_categories` é o contraste exploratório de interesse; as outras são descritivas.

| escopo | papel | n | v2 − v1 | p | Holm (4 testes) |
|---|---|---|---|---|---|
| all_categories | contraste exploratório de interesse | 248 | +0.112 | 0.0289 | 0.1158 |
| direct | descritivo | 99 | +0.147 | 0.0794 | 0.2215 |
| lexical_exact | descritivo | 99 | +0.146 | 0.0738 | 0.2215 |
| relational | descritivo | 50 | -0.023 | 0.8403 | 0.8403 |

Sensibilidade por documento (bootstrap de 81 grupos; 19 contêm perguntas v1, 19 misturam origens): IC 95% da diferença v2 − v1 = +0.046 a +0.171.
