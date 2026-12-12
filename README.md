# LAB01 — BM25 vs Vector Search vs Híbrido (RRF) vs Híbrido + Reranking

Laboratório reproduzível que compara 5 estratégias de recuperação para RAG num cenário real de
equipes brasileiras: **perguntas em português sobre documentação técnica em inglês**.

| estratégia | o que faz |
|---|---|
| `bm25` | busca lexical (Okapi BM25, `rank_bm25`), sem embeddings |
| `vector` | busca densa no pgvector com `BAAI/bge-m3` (multilíngue, 1024 dims) |
| `hybrid` | BM25 + vector fundidos por Reciprocal Rank Fusion (k=60) |
| `hybrid_rerank` | híbrido + reranker `BAAI/bge-reranker-v2-m3` no top-20 |
| `hybrid_rerank_lite` | híbrido + reranker leve `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` |

Tudo o mais fica constante: corpus, chunking, perguntas, K, modelo gerador e juiz.

📝 **Artigo completo:** [wagnerfjr.github.io/lab-rag-bm25-vector-hybrid-rerank](https://wagnerfjr.github.io/lab-rag-bm25-vector-hybrid-rerank/)

🔁 **Atualização v2 (273 perguntas, 248 com resposta, a maioria sintética):** [artigo v2](https://wagnerfjr.github.io/lab-rag-bm25-vector-hybrid-rerank/v2.html) · [resposta à revisão técnica](REVISAO_V2.md)
(gerado de `results/*.json` por `scripts/build_site.py`).

## Resultados (v1)

25 perguntas com resposta + 5 sem resposta · corpus de 135 páginas / 3.080 chunks · top-5 para o gerador.

| estratégia | nDCG@10 | MRR | faithfulness | ctx_recall | desistiu onde havia resposta | ponta a ponta p50 |
|---|---|---|---|---|---|---|
| bm25 | 0.567 | 0.749 | 0.983 | 0.638 | 7/25 | 2.7 s |
| vector | 0.710 | 0.877 | 0.997 | 0.830 | 4/25 | 4.2 s |
| hybrid | 0.736 | 0.880 | 0.996 | 0.742 | 4/25 | 4.3 s |
| hybrid_rerank | **0.793** | **0.953** | 0.997 | 0.837 | **1/25** | 72 s |
| hybrid_rerank_lite | 0.752 | 0.948 | 0.984 | 0.780 | 2/25 | 10.9 s |

As 5 se abstiveram corretamente nas 5 perguntas sem resposta. Latências medidas numa VPS só com CPU
(2 vCPU para o runner). Tabela completa: [`results/final_report_v1.md`](results/final_report_v1.md).

**O que se sustenta estatisticamente** (bootstrap pareado, 10k reamostragens, IC 95% —
[`results/bootstrap_ci_v1.md`](results/bootstrap_ci_v1.md)):

- qualquer estratégia com vetor supera o BM25 puro neste cenário cross-lingual;
- o rerank supera o vector (+0,083 nDCG@10) e, por pouco, o híbrido (+0,057);
- **não** dá para afirmar híbrido > vector (+0,026) nem rerank > lite (+0,041) com 25 perguntas.

Outros achados: o gerador praticamente não alucina (faithfulness ≈ 1 em todas); quando a recuperação
falha ele **desiste** ("NÃO ENCONTRADO"), e é essa taxa que separa as estratégias. O BM25 devolve
**zero** resultados em perguntas cujos termos só existem em português. Avaliar com LLM custou ~200×
mais que gerar (US$ 5,64 de juiz contra US$ 0,03 de geração).

## Como o gabarito foi feito

- 30 perguntas escritas em PT natural: 10 diretas, 10 de termos exatos (identificadores, nomes de
  métodos — terreno do BM25), 5 relacionais, 5 sem resposta no corpus
  ([`data/evaluation/questions_v1.yaml`](data/evaluation/questions_v1.yaml)).
- **Pooling estilo TREC**: une o top-10 de cada uma das 5 estratégias + chunks-semente dos documentos
  esperados; cada candidato recebe nota 0/1/2. Chunks fora do pool contam como irrelevantes.
- Julgamento feito com apoio de um LLM e **revisado e aprovado manualmente**
  ([`data/evaluation/judgments_v1.yaml`](data/evaluation/judgments_v1.yaml),
  revisão legível em [`review_judgments_v1.md`](data/evaluation/review_judgments_v1.md)).
- Métricas de recuperação: Recall@K, Precision@K, MRR, nDCG@K (ganho = nota). Perguntas sem resposta
  ficam fora dessas médias e são avaliadas pela abstenção.
- Respostas: pipeline **LangGraph** (DAG fixo `retrieve → build_context → generate`), gerador
  `gpt-6-luna`; avaliação **Ragas 0.4** (faithfulness, answer relevancy, context precision/recall) com
  juiz diferente e mais forte (`gpt-6.2-sol`).

## Estrutura

```text
config/sources.yaml          as 135 URLs do corpus (com a licença de cada fonte)
database/schema.sql          tabelas e índices (pgvector HNSW)
src/ingestion/               loader, limpeza de boilerplate, chunking, persistência idempotente
src/embeddings/              provedores de embedding
src/retrieval/               bm25, vector, hybrid (RRF), reranker — interface comum
src/generation/              prompt e grafo LangGraph
src/evaluation/              métricas de recuperação
src/llm_usage.py             medidor de tokens/custo (hook httpx; conta cache de prompt)
scripts/                     um script por etapa (abaixo)
data/evaluation/             perguntas e gabarito
results/                     rankings, métricas, respostas, notas do Ragas, relatórios
```

## Reproduzir

Requisitos: Docker. Os scripts rodam dentro do container `app` (Python 3.12, torch CPU).

```bash
cp .env.example .env            # defina POSTGRES_PASSWORD e, para as etapas com LLM, OPENAI_API_KEY
docker compose up -d postgres
docker compose run --rm app python scripts/init_db.py
```

| etapa | comando (`docker compose run --rm app python ...`) | precisa de |
|---|---|---|
| coleta do corpus → `data/raw/` | `scripts/collect.py` | internet |
| chunking + embeddings → Postgres | `scripts/ingest.py` | CPU (~1h40 no BGE-M3 em 2 vCPU) |
| rankings das 5 estratégias + pool | `scripts/pool_candidates.py` | modelos locais |
| métricas de recuperação | `scripts/eval_retrieval.py` | nada (lê `results/`) |
| respostas | `scripts/generate_answers.py` | OpenAI (~US$ 0,03) |
| Ragas | `scripts/eval_ragas.py --budget 6` | OpenAI (~US$ 5,5 com as 4 métricas) |
| tabela final / intervalos | `scripts/final_report.py`, `scripts/bootstrap_ci.py` | nada |

As etapas "nada" rodam em segundos a partir dos arquivos já em `results/`.

**Atenção à reprodução exata:** os sites de documentação mudam. Uma coleta nova gera um corpus
diferente, e os `chunk_id` do gabarito deixam de bater. Cada julgamento guarda também `source_id`,
`chunk_index` e `content_hash` do chunk, o que permite remapear ou detectar o que mudou.

## Sobre o corpus

O texto das documentações (LangChain/LangGraph, Ragas, MCP, pgvector, Qdrant, Weaviate, Azure
Architecture Center e outras) **não é redistribuído** aqui: cada fonte tem a sua licença, listada em
`config/sources.yaml`. Por isso `results/answers_v1.public.jsonl` traz as respostas com os IDs dos
trechos usados, mas sem o texto deles. Os trechos curtos em `review_judgments_v1.md` são citações com
a fonte indicada.

## Licença

Código, perguntas e gabarito: MIT ([LICENSE](LICENSE)). As documentações usadas como corpus
pertencem aos seus autores.
