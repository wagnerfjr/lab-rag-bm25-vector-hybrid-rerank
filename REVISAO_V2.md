# LAB01 v2: resposta à revisão técnica

Branch `v2`. Nada foi para a `main` e nada foi publicado no GitHub Pages. Todos os números abaixo saem de
`results/*.json`, regenerados pelos scripts citados; nenhum foi ajustado à mão.

## 1. Arquivos alterados

| arquivo | o que mudou |
|---|---|
| `src/evaluation/paired_stats.py` (novo) | teste de permutação pareado por inversão de sinal, bootstrap percentil pareado (simples e agrupado), Holm, componentes conexos |
| `tests/test_paired_stats.py` (novo) | 12 testes do método estatístico |
| `scripts/bootstrap_v2.py` | reescrito: famílias primária, secundária e de sensibilidade; o p-valor antigo foi removido |
| `scripts/analyze_origin_v2.py` (novo) | análise descritiva origem × categoria, sobreposição lexical e permutação estratificada das origens |
| `scripts/build_judgments_v2.py` | metadado da revisão humana corrigido para "pendente" (as notas não mudaram) |
| `scripts/sample_passages_v2.py` | só o comentário da alocação, que dizia "proporcional" (o comportamento é o mesmo) |
| `scripts/build_site_v2.py`, `site/article_v2.template.html`, `site/v2.html` | artigo reescrito a partir dos novos resultados |
| `site/article.template.html`, `site/index.html` | só o aviso de atualização do v1, reescrito sem a conclusão antiga |
| `results/bootstrap_v2.{json,md}`, `results/origin_analysis_v2.{json,md}`, `data/evaluation/judgments_v2.yaml` | regenerados |
| `.gitignore` | libera `tests/`, `REVISAO_V2.md` e `origin_analysis_v2.*`; continua bloqueando `review_sample_v2.md`, `pool_v2.json`, `passages_v2/` e os rascunhos |

## 2. Método estatístico

- **Teste.** Permutação pareada por inversão de sinal sobre as diferenças por pergunta.
  - H0: as duas estratégias são intercambiáveis em cada pergunta, o que torna a distribuição de d_i simétrica em torno de 0.
  - Estatística: média(d). p = (1 + nº de casos extremos) / (B + 1), com B = 20.000 na família primária. O menor p possível é 1/20.001, e ele é sempre apresentado como "≤".
  - Por que este teste: é exato sob a nula de intercambialidade, não depende de normalidade, preserva o pareamento e tem uma versão agrupada direta (inverte o sinal da soma de cada grupo).
  - O bootstrap centralizado seria a alternativa, mas depende de aproximação assintótica e não acrescenta nada aqui.
- **IC 95%.** Bootstrap percentil pareado da média(d), com B = 10.000 na primária.
  - A implementação anterior do IC estava correta: usava os mesmos índices para todas as estratégias, o que equivale a reamostrar d.
  - Os valores mudaram só pela semente do gerador.
- **Família primária, definida antes de olhar os novos p-valores:** nDCG@10, as 248 perguntas com resposta, os 10 pares de estratégias, com correção de Holm.
- **Família secundária, exploratória (150 testes):**
  - O que entra: Recall@5, Recall@10, MRR e P@5 no geral; nDCG@10 por categoria, por origem e por origem × categoria.
  - O que se reporta: o p bruto e, como referência, o Holm sobre os 150 testes.
  - O artigo não declara significância em nenhum subgrupo.

## 3. Família primária: nDCG@10, n = 248

Os p-valores com "≤" atingiram a resolução do teste.

| A − B | Δ | IC 95% | p (Holm) |
|---|---|---|---|
| rerank − bm25 | +0,277 | +0,241 a +0,313 | ≤ 0,0005 |
| lite − bm25 | +0,221 | +0,180 a +0,260 | ≤ 0,0005 |
| vector − bm25 | +0,207 | +0,165 a +0,250 | ≤ 0,0005 |
| rerank − hybrid | +0,145 | +0,119 a +0,171 | ≤ 0,0005 |
| hybrid − bm25 | +0,132 | +0,108 a +0,157 | ≤ 0,0005 |
| lite − hybrid | +0,089 | +0,059 a +0,119 | ≤ 0,0005 |
| vector − hybrid | +0,075 | +0,044 a +0,107 | ≤ 0,0005 |
| rerank − vector | +0,069 | +0,048 a +0,091 | ≤ 0,0005 |
| rerank − lite | +0,056 | +0,040 a +0,072 | ≤ 0,0005 |
| vector − lite | +0,013 | −0,008 a +0,034 | 0,216 |

## 4. As conclusões mudaram?

**Os números da análise primária não mudaram.** Os mesmos 9 pares continuam significativos e vector − lite continua inconclusivo. Os p-valores antigos estavam errados no método, mas a direção da decisão se manteve.

**A interpretação de vetor × híbrido mudou**, e o artigo foi reescrito:

- Antes, o artigo dizia que o híbrido perdia para o vetor e atribuía isso ao BM25 nas perguntas diretas.
- Agora diz que o vetor superou o híbrido **no conjunto ampliado, majoritariamente sintético**, que a inversão acompanha a origem das perguntas e que isso precisa ser validado com perguntas reais.

Também ficou mais cuidadosa a leitura de rerank × lite: a maior parte da evidência vem das perguntas sintéticas, e nas 25 do v1 o IC ainda cruza o zero.

## 5. Sensibilidade por documento

A família primária foi refeita reamostrando grupos inteiros de perguntas, de duas formas:

- **Componentes conexos por documento esperado:** perguntas que compartilham qualquer documento ficam no mesmo grupo, o que cobre as relacionais com 2 fontes. São 81 grupos, os maiores com 30, 25, 13, 10 e 8 perguntas.
  - vector − hybrid: +0,075, IC de +0,037 a +0,110, p Holm = 0,0014.
  - rerank − lite: +0,056, IC de +0,041 a +0,071, p Holm ≤ 0,0005.
  - vector − lite: p = 0,289.
  - Nenhuma decisão muda, e os intervalos alargam pouco.
- **Documento principal** (1º expected_source): 134 grupos com até 4 perguntas. Os resultados são praticamente idênticos aos não agrupados.

O agrupamento por componentes é conservador e defensável porque une todas as perguntas que podem compartilhar erro pelo mesmo documento. Agrupar por tema (6 grupos) daria poucos grupos para um bootstrap confiável, por isso não foi feito. A correlação dentro de um tema fica registrada como limitação no artigo.

## 6. Vetor × híbrido: explicação revisada

Fonte: `results/origin_analysis_v2.md`. A análise é descritiva, com um único teste exploratório.

- **Composição:** a proporção de categorias é praticamente igual nas duas origens (40% / 40% / 20%). A inversão não vem da proporção de cada tipo de pergunta.
- **Por origem:** vector − hybrid é −0,026 nas 25 do v1 (IC −0,099 a +0,049) e +0,087 nas 223 sintéticas (IC +0,053 a +0,121).
- **Dentro das categorias:**
  - Termos exatos: nas perguntas do v1, hybrid > vector por 0,144. Nas sintéticas, empatam (+0,002). As perguntas do autor reaproveitam mais termos dos trechos nota 2 (sobreposição lexical 0,56 contra 0,44), e o BM25 vai muito melhor nelas (0,817 contra 0,624).
  - Diretas: +0,021 no v1 e +0,168 nas sintéticas. O BM25 não traz nenhum trecho relevante no top-10 em 29% das diretas sintéticas.
- **Mecanismo:** nas sintéticas, quando o BM25 tem nDCG@10 = 0, o vetor supera o híbrido em média por +0,404. Quando o BM25 acha algo, a vantagem cai para +0,019. O RRF não pondera as listas.
- **Teste exploratório:** a permutação das origens dentro de cada categoria dá diferença v2 − v1 em (vector − hybrid) de +0,112, com p = 0,029. Do lado do v1 são só 25 perguntas.
- **Conclusão do artigo:** o processo de geração tende a parafrasear e desfavorece sistematicamente o BM25 e, pelo RRF, o híbrido. O aumento de amostra sozinho não explica a inversão.

## 7. Custos e latências

- **Custos** (`judge_v2.usage.jsonl`): julgamento final de 4.623 pares com gpt-6-luna, US$ 0,2023; piloto com luna, US$ 0,0205; piloto com sol, US$ 0,3642. Total de US$ 0,587. O destaque do artigo agora diz "US$ 0,20 para julgar 4.623 pares (US$ 0,59 com os pilotos)", e a recomendação lista os três valores.
- **Latências:**
  - O que mede cada campo: `_latency_ms.rerank` e `rerank_lite` cronometram só `Reranker.rerank` sobre os 20 primeiros candidatos do híbrido (`src/retrieval/runner.py`, função `timed`), sem incluir BM25, embedding, busca vetorial, fusão ou geração.
  - O artigo apresenta os valores como medianas da etapa de reranking (24 s e 2,2 s), medidas uma vez por pergunta durante o pooling, numa VPS compartilhada de 2 vCPU sem GPU.
  - Informa à parte as etapas anteriores, com mediana de cerca de 0,4 s.
  - Diz explicitamente que esses tempos não são comparáveis aos tempos ponta a ponta do v1.

## 8. Revisão humana

- A amostra de 300 pares **não foi revisada**. O metadado de `judgments_v2.yaml` dizia "amostra revisada pelo autor", o que estava errado.
- Agora diz `human_review.status: pendente`, e nenhuma correção humana entrou no gabarito das perguntas novas.
- Para garantir que só o metadado mudou, o novo `judgments_v2.yaml` foi comparado com o anterior: as notas são idênticas.
- `build_site_v2.py` só gera o artigo enquanto o status for "pendente". Quando a revisão for feita, o texto dessa seção precisa ser atualizado.
- `review_sample_v2.md` contém texto do corpus e continua fora do Git.

## 9. Testes

- `python -m unittest discover -s tests -t .`: 12 testes OK, localmente (Windows, Python 3.12) e no container da VPS (Linux).
- O que os testes cobrem:
  - diferenças nulas (p = 1 e IC = [0, 0]);
  - p nunca zero (piso de 1/(B+1));
  - Monte Carlo contra a enumeração exata de 2^10 sinais;
  - erro tipo I com dados simulados sob H0: taxa entre 2% e 9% a α = 5%, em 400 simulações;
  - poder sob a alternativa;
  - versão agrupada com um só grupo (p = 1), e com grupos unitários igual à versão não agrupada;
  - cobertura do IC (entre 88% e 99%);
  - IC agrupado mais largo quando há correlação dentro dos grupos;
  - Holm num exemplo conhecido;
  - componentes conexos.
- Também conferi:
  - a contagem 225 − 4 + 2 = 223 a partir dos rascunhos (`questions_v2_draft`). Os 4 trechos descartados são P018 (frases fictícias de exemplo), P021 (código sem cercas de marcação), P111 (descrição textual de um diagrama) e P114 (exemplo de código). P101 e P110 renderam duas perguntas cada;
  - os 135 documentos com janelas elegíveis. O documento `az-anti-corruption` ficou sem pergunta porque o seu único trecho (P111) foi descartado. O texto antigo do artigo dizia "estratificados por tema", o que estava errado, e foi corrigido.

## 10. Limitações em aberto

- 223 das 248 perguntas com resposta são sintéticas. Falta validar com perguntas reais de usuários.
- O gabarito das perguntas novas vem de um juiz LLM (kappa 0,79 contra o autor, com tendência a notas altas). A revisão humana dos 300 pares está pendente, e o efeito desse viés por estratégia não foi medido.
- Um corpus e um modelo de embedding.
- A dependência dentro de um tema não foi modelada.
- A latência é uma medição única, só da etapa de reranking.
- O v2 não refez geração nem Ragas.
- A análise por origem tem apenas 25 perguntas do lado do v1.

---

# Segunda rodada: ajustes pedidos depois da revisão do commit d1a48c0

1. **Os quatro testes de origem.** O recorte geral (todas as categorias) passa a ser declarado como o **único contraste exploratório de interesse**. Os três recortes por categoria ficam marcados como descritivos, no JSON (`role`) e no `origin_analysis_v2.md`.
   - Por transparência, o JSON também traz o Holm dos 4 testes tratados como família.
   - Resultados:

     | recorte | papel | p | Holm (4 testes) |
     |---|---|---|---|
     | geral | contraste de interesse | 0,029 | 0,116 |
     | diretas | descritivo | 0,079 | 0,22 |
     | termos exatos | descritivo | 0,074 | 0,22 |
     | relacionais | descritivo | 0,84 | 0,84 |

   - O artigo cita os dois valores do recorte geral, 0,029 e 0,116.
2. **Dependência por documento no teste de origem.**
   - O que foi feito: um IC 95% da diferença v2 − v1 em (vetor − híbrido) por bootstrap de grupos, usando os mesmos componentes conexos do `bootstrap_v2.py`. Resultado: de +0,046 a +0,171.
   - Por que não há teste de permutação agrupado: os grupos que contêm perguntas v1 (19 de 81) misturam as duas origens, então permutar a origem grupo a grupo não é válido.
   - Como o artigo apresenta: como indício exploratório, citando os 19 grupos com perguntas v1, e não como confirmação de causa.
3. **BM25 menos categórico.** O artigo agora descreve o padrão categoria por categoria:
   - termos exatos: sobreposição 0,56 → 0,44, BM25 0,817 → 0,624;
   - diretas: sobreposição praticamente igual (0,20 / 0,19), BM25 0,372 → 0,303. A sobreposição não explica essa diferença;
   - relacionais: sobreposição maior nas sintéticas (0,32 / 0,28), BM25 praticamente igual (0,459 / 0,453).

   A conclusão passa a ser: "neste conjunto, as perguntas sintéticas têm desempenho pior do BM25, com diferenças que variam por categoria; os dados são compatíveis com um efeito da construção das perguntas, mas não isolam essa causa". A palavra "sistematicamente" saiu do texto.
4. **Hipóteses do teste de inversão de sinal**, explícitas no artigo e no docstring de `paired_stats.py`: o teste é exato só sob intercambialidade dos sinais, ou seja, diferenças simétricas em torno de 0 e unidades independentes. Não é um teste universal de igualdade de médias.
5. **Documentação.**
   - O cabeçalho de `questions_v2.yaml`, gerado por `build_questions_v2.py`, agora marca o "~125–170" como estimativa heurística de planejamento, não como análise formal de poder. As perguntas são idênticas; só o comentário mudou.
   - As etapas antes do reranking agora usam a **mediana da soma por pergunta**: 403,7 ms, contra 401,2 ms da soma das medianas. O artigo continua dizendo "cerca de 0,4 s" e passa a explicar que a soma é feita pergunta a pergunta.
6. **CI.** O novo workflow `.github/workflows/tests.yml` roda `python -m unittest discover -s tests -t .` a cada push que mexa em `src/evaluation/`, em `tests/` ou no próprio workflow. Ele não publica nada; o Pages continua restrito a pushes na `main`.

Nada mudou na análise primária: o `bootstrap_v2.py` reexecutado gerou um `bootstrap_v2.json` idêntico.
