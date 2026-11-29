# LAB01 — tabela final (v1)

25 perguntas com resposta + 5 sem resposta · 5 estratégias · 150 respostas · top-K=5 trechos para o gerador · linhas com erro no Ragas: 0

## 1. Visão geral

| estratégia | nDCG@10 | R@5 | MRR | faithful | ans_rel | ctx_prec | ctx_rec | abst. falsa ↓ | abst. correta ↑ | recup. p50 | ponta a ponta p50 | US$/1k resp. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **bm25** | 0.567 | 0.449 | 0.749 | 0.983 | 0.790 | 0.693 | 0.638 | 7/25 | 5/5 | 21 ms | 2.7 s | 0.184 |
| **vector** | 0.710 | 0.519 | 0.877 | 0.997 | 0.765 | 0.886 | 0.830 | 4/25 | 5/5 | 1.3 s | 4.2 s | 0.189 |
| **hybrid** | 0.736 | 0.535 | 0.880 | 0.996 | 0.778 | 0.796 | 0.742 | 4/25 | 5/5 | 1.4 s | 4.3 s | 0.192 |
| **hybrid_rerank** | 0.793 | 0.577 | 0.953 | 0.997 | 0.785 | 0.894 | 0.837 | 1/25 | 5/5 | 69.4 s | 72.0 s | 0.188 |
| **hybrid_rerank_lite** | 0.752 | 0.579 | 0.948 | 0.984 | 0.771 | 0.904 | 0.780 | 2/25 | 5/5 | 8.4 s | 10.9 s | 0.191 |

- **nDCG@10 / R@5 / MRR**: recuperação medida contra o gabarito humano (qrels 0/1/2), 25 perguntas com resposta.
- **faithful / ans_rel**: Ragas, juiz gpt-6.2-sol, média nas respostas que NÃO se abstiveram.
- **ctx_prec / ctx_rec**: Ragas sobre os 5 trechos entregues ao gerador, nas 25 com resposta (recuperação vazia conta 0).
- **abst. falsa**: respondeu "NÃO ENCONTRADO" onde o corpus tinha a resposta (menor é melhor). **abst. correta**: se absteve nas perguntas sem resposta.
- **recup. p50**: latência da etapa de recuperação na VPS (CPU, 2 vCPU), medida uma vez por pergunta. **ponta a ponta** = recuperação + geração (gpt-6-luna).
- **US$/1k resp.**: custo de GERAÇÃO por 1.000 respostas (gpt-6-luna, tokens reais). Não inclui o juiz, que é custo de avaliação, não de produção.

## 2. Por categoria (nDCG@10 · abstenções falsas)

| estratégia | direct | lexical_exact | relational |
|---|---|---|---|
| **bm25** | 0.372 · 6/10 | 0.817 · 0/10 | 0.459 · 1/5 |
| **vector** | 0.699 · 2/10 | 0.716 · 1/10 | 0.718 · 1/5 |
| **hybrid** | 0.679 · 3/10 | 0.860 · 0/10 | 0.601 · 1/5 |
| **hybrid_rerank** | 0.736 · 0/10 | 0.852 · 0/10 | 0.789 · 1/5 |
| **hybrid_rerank_lite** | 0.740 · 1/10 | 0.778 · 0/10 | 0.725 · 1/5 |

## 3. Abstenções falsas, pergunta a pergunta

| Q | categoria | pergunta | bm25 | vector | hybrid | hybrid_rerank | hybrid_rerank_lite |
|---|---|---|---|---|---|---|---|
| Q10 | lexical_exact | No Ragas, qual a diferença entre as métricas ContextPrecision e Contex | ✓ | ✗ desistiu | ✓ | ✓ | ✓ |
| Q11 | direct | Em que situações não vale a pena usar CQRS? | ✗ desistiu | ✓ | ✗ desistiu | ✓ | ✓ |
| Q12 | direct | Quais são as duas formas de implementar uma saga e como elas diferem? | ✗ desistiu | ✓ | ✓ | ✓ | ✓ |
| Q15 | direct | Como faço o grafo parar no meio da execução para esperar a aprovação d | ✗ desistiu | ✓ | ✓ | ✓ | ✓ |
| Q17 | direct | Na busca híbrida do Weaviate, como se controla o peso entre a busca po | ✗ desistiu | ✗ desistiu | ✗ desistiu | ✓ | ✓ |
| Q18 | direct | O que o 12-factor agents quer dizer com ser dono da própria janela de  | ✗ desistiu | ✗ desistiu | ✗ desistiu | ✓ | ✗ desistiu |
| Q20 | direct | O que são guardrails de entrada e de saída no OpenAI Agents SDK e o qu | ✗ desistiu | ✓ | ✓ | ✓ | ✓ |
| Q23 | relational | Como se faz busca híbrida no pgvector comparado com o Qdrant? | ✗ desistiu | ✗ desistiu | ✗ desistiu | ✗ desistiu | ✗ desistiu |

## 4. Quanto custou o experimento (API OpenAI)

| item | US$ |
|---|---|
| geração (150 respostas, gpt-6-luna) | 0.0283 |
| juiz Ragas (gpt-6.2-sol, 1404 chamadas em 5 execuções) | 5.64 |
| **total (medidor)** | **5.67** |

O medidor da rodada principal cobrava o input em cache pelo preço cheio, então o total é um teto; o valor real está no painel da OpenAI. O juiz custou ~200× a geração: avaliar com LLM é a parte cara.
