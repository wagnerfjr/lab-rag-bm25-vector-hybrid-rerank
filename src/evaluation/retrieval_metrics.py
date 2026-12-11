"""Métricas de recuperação (IR clássico) a partir de um ranking e de um gabarito graduado.

Gabarito (qrels): {chunk_id: grade}, grade 2 = contém a resposta, 1 = parcial/apoio.
Ausente do gabarito = 0 (inclui tudo que ficou fora do pool).

- Recall@K     relevantes (grade >= min_grade) no top-K / total de relevantes da pergunta
- Precision@K  relevantes no top-K / K   (K fixo: lista curta é penalizada, como no trec_eval)
- MRR          1 / posição do primeiro relevante (0 se nenhum aparece no ranking avaliado)
- nDCG@K       ganho graduado (gain = grade), desconto log2(posição + 1), normalizado pelo
               ranking ideal do gabarito. Única métrica que distingue nota 2 de nota 1.

Perguntas sem nenhum relevante (as "sem resposta") não entram na média: Recall e nDCG
ficam indefinidos. Elas são avaliadas na etapa de geração (o modelo deve se abster).
"""
import math


def _relevant(qrels: dict[int, int], min_grade: int) -> set[int]:
    return {c for c, g in qrels.items() if g >= min_grade}


def recall_at_k(ranking: list[int], qrels: dict[int, int], k: int, min_grade: int = 1) -> float | None:
    rel = _relevant(qrels, min_grade)
    if not rel:  # v2: pergunta com chunks nota 1 mas nenhum nota 2 -> recall2 indefinido (fica fora da média)
        return None
    return len(rel & set(ranking[:k])) / len(rel)


def precision_at_k(ranking: list[int], qrels: dict[int, int], k: int, min_grade: int = 1) -> float:
    rel = _relevant(qrels, min_grade)
    return sum(1 for c in ranking[:k] if c in rel) / k


def reciprocal_rank(ranking: list[int], qrels: dict[int, int], min_grade: int = 1) -> float:
    rel = _relevant(qrels, min_grade)
    for i, c in enumerate(ranking, start=1):
        if c in rel:
            return 1.0 / i
    return 0.0


def ndcg_at_k(ranking: list[int], qrels: dict[int, int], k: int) -> float:
    dcg = sum(qrels.get(c, 0) / math.log2(i + 1) for i, c in enumerate(ranking[:k], start=1))
    ideal = sorted(qrels.values(), reverse=True)[:k]
    idcg = sum(g / math.log2(i + 1) for i, g in enumerate(ideal, start=1))
    return dcg / idcg if idcg else 0.0


def evaluate(ranking: list[int], qrels: dict[int, int], ks=(1, 3, 5, 10)) -> dict[str, float]:
    m = {"mrr": reciprocal_rank(ranking, qrels)}
    for k in ks:
        m[f"recall@{k}"] = recall_at_k(ranking, qrels, k)
        m[f"recall2@{k}"] = recall_at_k(ranking, qrels, k, min_grade=2)  # só o que responde
        m[f"precision@{k}"] = precision_at_k(ranking, qrels, k)
        m[f"ndcg@{k}"] = ndcg_at_k(ranking, qrels, k)
    return m
