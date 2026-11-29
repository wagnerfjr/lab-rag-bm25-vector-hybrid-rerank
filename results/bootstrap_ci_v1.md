# LAB01 — intervalos de confiança (bootstrap pareado, v1)

n = 25 perguntas com resposta · 10,000 reamostragens · IC 95% por percentil · semente 20261128

## nDCG@10

| estratégia | média | IC 95% |
|---|---|---|
| bm25 | 0.567 | [0.449, 0.683] |
| vector | 0.710 | [0.641, 0.774] |
| hybrid | 0.736 | [0.650, 0.813] |
| hybrid_rerank | 0.793 | [0.734, 0.849] |
| hybrid_rerank_lite | 0.752 | [0.672, 0.825] |

| A − B | diferença | IC 95% | P(A ≤ B) | perguntas A>B / A<B | veredito |
|---|---|---|---|---|---|
| vector − bm25 | +0.142 | [+0.017, +0.262] | 0.013 | 20 / 4 | **real** |
| hybrid − bm25 | +0.168 | [+0.094, +0.247] | 0.000 | 20 / 3 | **real** |
| rerank − bm25 | +0.226 | [+0.137, +0.316] | 0.000 | 21 / 2 | **real** |
| lite − bm25 | +0.185 | [+0.060, +0.305] | 0.002 | 19 / 5 | **real** |
| hybrid − vector | +0.026 | [-0.049, +0.100] | 0.234 | 14 / 8 | inconclusivo |
| rerank − vector | +0.083 | [+0.027, +0.145] | 0.002 | 19 / 5 | **real** |
| lite − vector | +0.043 | [-0.024, +0.101] | 0.095 | 17 / 8 | inconclusivo |
| rerank − hybrid | +0.057 | [+0.001, +0.117] | 0.023 | 15 / 8 | **real** |
| lite − hybrid | +0.017 | [-0.075, +0.102] | 0.361 | 15 / 9 | inconclusivo |
| rerank − lite | +0.041 | [-0.019, +0.108] | 0.095 | 11 / 12 | inconclusivo |

## R@5

| estratégia | média | IC 95% |
|---|---|---|
| bm25 | 0.449 | [0.345, 0.553] |
| vector | 0.519 | [0.449, 0.596] |
| hybrid | 0.535 | [0.442, 0.627] |
| hybrid_rerank | 0.577 | [0.502, 0.658] |
| hybrid_rerank_lite | 0.579 | [0.502, 0.663] |

| A − B | diferença | IC 95% | P(A ≤ B) | perguntas A>B / A<B | veredito |
|---|---|---|---|---|---|
| vector − bm25 | +0.070 | [-0.030, +0.169] | 0.084 | 11 / 7 | inconclusivo |
| hybrid − bm25 | +0.086 | [+0.020, +0.148] | 0.005 | 12 / 2 | **real** |
| rerank − bm25 | +0.128 | [+0.038, +0.216] | 0.003 | 12 / 3 | **real** |
| lite − bm25 | +0.130 | [+0.032, +0.228] | 0.004 | 13 / 3 | **real** |
| hybrid − vector | +0.015 | [-0.047, +0.082] | 0.323 | 8 / 5 | inconclusivo |
| rerank − vector | +0.057 | [-0.011, +0.132] | 0.050 | 8 / 3 | inconclusivo |
| lite − vector | +0.060 | [-0.029, +0.146] | 0.092 | 12 / 5 | inconclusivo |
| rerank − hybrid | +0.042 | [-0.020, +0.110] | 0.105 | 7 / 4 | inconclusivo |
| lite − hybrid | +0.045 | [-0.045, +0.134] | 0.161 | 9 / 4 | inconclusivo |
| lite − rerank | +0.003 | [-0.081, +0.084] | 0.471 | 9 / 6 | inconclusivo |

## MRR

| estratégia | média | IC 95% |
|---|---|---|
| bm25 | 0.749 | [0.594, 0.893] |
| vector | 0.877 | [0.770, 0.970] |
| hybrid | 0.880 | [0.780, 0.970] |
| hybrid_rerank | 0.953 | [0.880, 1.000] |
| hybrid_rerank_lite | 0.948 | [0.864, 1.000] |

| A − B | diferença | IC 95% | P(A ≤ B) | perguntas A>B / A<B | veredito |
|---|---|---|---|---|---|
| vector − bm25 | +0.128 | [-0.053, +0.309] | 0.083 | 7 / 4 | inconclusivo |
| hybrid − bm25 | +0.131 | [+0.022, +0.252] | 0.008 | 8 / 1 | **real** |
| rerank − bm25 | +0.204 | [+0.057, +0.359] | 0.002 | 8 / 1 | **real** |
| lite − bm25 | +0.199 | [+0.023, +0.377] | 0.014 | 8 / 2 | **real** |
| hybrid − vector | +0.003 | [-0.123, +0.130] | 0.486 | 4 / 3 | inconclusivo |
| rerank − vector | +0.077 | [-0.027, +0.190] | 0.076 | 4 / 2 | inconclusivo |
| lite − vector | +0.071 | [+0.005, +0.149] | 0.016 | 4 / 1 | **real** |
| rerank − hybrid | +0.073 | [-0.023, +0.183] | 0.084 | 4 / 2 | inconclusivo |
| lite − hybrid | +0.068 | [-0.046, +0.180] | 0.130 | 4 / 1 | inconclusivo |
| rerank − lite | +0.005 | [-0.093, +0.109] | 0.480 | 2 / 2 | inconclusivo |

## ctx_rec (Ragas)

| estratégia | média | IC 95% |
|---|---|---|
| bm25 | 0.638 | [0.490, 0.783] |
| vector | 0.830 | [0.711, 0.930] |
| hybrid | 0.742 | [0.595, 0.875] |
| hybrid_rerank | 0.837 | [0.731, 0.929] |
| hybrid_rerank_lite | 0.780 | [0.662, 0.887] |

| A − B | diferença | IC 95% | P(A ≤ B) | perguntas A>B / A<B | veredito |
|---|---|---|---|---|---|
| vector − bm25 | +0.192 | [+0.070, +0.320] | 0.001 | 11 / 2 | **real** |
| hybrid − bm25 | +0.103 | [+0.029, +0.189] | 0.002 | 8 / 2 | **real** |
| rerank − bm25 | +0.199 | [+0.088, +0.322] | 0.000 | 11 / 1 | **real** |
| lite − bm25 | +0.142 | [+0.012, +0.280] | 0.014 | 9 / 4 | **real** |
| vector − hybrid | +0.088 | [-0.002, +0.195] | 0.030 | 6 / 1 | inconclusivo |
| rerank − vector | +0.007 | [-0.063, +0.078] | 0.424 | 4 / 4 | inconclusivo |
| vector − lite | +0.050 | [-0.023, +0.128] | 0.094 | 7 / 3 | inconclusivo |
| rerank − hybrid | +0.095 | [-0.002, +0.203] | 0.027 | 9 / 2 | inconclusivo |
| lite − hybrid | +0.038 | [-0.073, +0.162] | 0.277 | 6 / 4 | inconclusivo |
| rerank − lite | +0.057 | [+0.013, +0.112] | 0.002 | 7 / 1 | **real** |

## respondeu (1−abst.falsa)

| estratégia | média | IC 95% |
|---|---|---|
| bm25 | 0.720 | [0.520, 0.880] |
| vector | 0.840 | [0.680, 0.960] |
| hybrid | 0.840 | [0.680, 0.960] |
| hybrid_rerank | 0.960 | [0.880, 1.000] |
| hybrid_rerank_lite | 0.920 | [0.800, 1.000] |

| A − B | diferença | IC 95% | P(A ≤ B) | perguntas A>B / A<B | veredito |
|---|---|---|---|---|---|
| vector − bm25 | +0.120 | [-0.040, +0.280] | 0.120 | 4 / 1 | inconclusivo |
| hybrid − bm25 | +0.120 | [+0.000, +0.240] | 0.042 | 3 / 0 | inconclusivo |
| rerank − bm25 | +0.240 | [+0.080, +0.400] | 0.001 | 6 / 0 | **real** |
| lite − bm25 | +0.200 | [+0.040, +0.360] | 0.004 | 5 / 0 | **real** |
| vector − hybrid | +0.000 | [-0.120, +0.120] | 0.648 | 1 / 1 | inconclusivo |
| rerank − vector | +0.120 | [+0.000, +0.240] | 0.040 | 3 / 0 | inconclusivo |
| lite − vector | +0.080 | [+0.000, +0.200] | 0.123 | 2 / 0 | inconclusivo |
| rerank − hybrid | +0.120 | [+0.000, +0.280] | 0.042 | 3 / 0 | inconclusivo |
| lite − hybrid | +0.080 | [+0.000, +0.200] | 0.124 | 2 / 0 | inconclusivo |
| rerank − lite | +0.040 | [+0.000, +0.120] | 0.362 | 1 / 0 | inconclusivo |

**Como ler:** "real" = IC 95% da diferença inteiro acima de zero nesta amostra. "P(A ≤ B)" é a fração das reamostragens em que A não superou B (não é um p-valor formal). Com 10 pares por métrica, alguns "real" de borda (P perto de 0,02) podem ser sorte; os que têm P < 0,005 são sólidos.
