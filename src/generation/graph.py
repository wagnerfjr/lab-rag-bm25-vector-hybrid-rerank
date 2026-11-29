"""Pipeline de resposta em LangGraph — DAG fixo, sem agente:

    START -> retrieve -> build_context -> generate -> END

Por que um grafo se é uma linha reta? Porque cada nó vira um passo observável (tempo, entrada,
saída), o estado é explícito e dá para trocar uma peça (o retriever) sem mexer no resto. Não há
decisão do LLM sobre o fluxo: o mesmo caminho para todas as perguntas e estratégias = comparação justa.

O retriever é injetado. No benchmark usamos o CachedRetriever: ele REPRODUZ os rankings já
calculados no pooling (results/runs_pooling_v1.json), com o texto dos chunks do pool_v1.json.
Vantagens: as respostas usam exatamente os rankings que o gabarito avaliou, não precisa recarregar
BGE-M3/rerankers (40 min de CPU no servidor) e nem do banco. A latência de recuperação reportada é
a medida no pooling.
"""
import json
import operator
import time
from pathlib import Path
from typing import Annotated, Callable

from openai import OpenAI
from typing_extensions import TypedDict
from langgraph.graph import END, START, StateGraph

from src.generation.prompts import SYSTEM_PROMPT, format_context, is_abstention, user_message

# Composição da latência de recuperação a partir dos estágios medidos no runner.
RETRIEVAL_STAGES = {
    "bm25": ["bm25"],
    "vector": ["embed_query", "vector_search"],
    "hybrid": ["bm25", "embed_query", "vector_search", "hybrid_fusion"],
    "hybrid_rerank": ["bm25", "embed_query", "vector_search", "hybrid_fusion", "rerank"],
    "hybrid_rerank_lite": ["bm25", "embed_query", "vector_search", "hybrid_fusion", "rerank_lite"],
}


class CachedRetriever:
    def __init__(self, runs_path="results/runs_pooling_v1.json", pool_path="data/evaluation/pool_v1.json",
                 question_ids: list[str] | None = None):
        self.runs = json.loads(Path(runs_path).read_text(encoding="utf-8"))
        pool = json.loads(Path(pool_path).read_text(encoding="utf-8"))
        self.text = {c["chunk_id"]: (c["source_id"], c["content"])
                     for qid, p in pool.items() if qid != "_meta" for c in p["candidates"]}
        # latências no runs estão na ordem das perguntas do questions_v1.yaml
        self.order = {qid: i for i, qid in enumerate(question_ids or [])}

    def __call__(self, qid: str, strategy: str, k: int) -> tuple[list[dict], float | None]:
        hits = self.runs[qid][strategy][:k]
        missing = [h["chunk_id"] for h in hits if h["chunk_id"] not in self.text]
        if missing:  # top-k <= profundidade do pool (10), então não deveria acontecer
            raise KeyError(f"{qid}/{strategy}: chunks sem texto no pool {missing}")
        chunks = [{"chunk_id": h["chunk_id"], "rank": h["rank"], "source_id": self.text[h["chunk_id"]][0],
                   "content": self.text[h["chunk_id"]][1]} for h in hits]
        lat, i = self.runs.get("_latency_ms", {}), self.order.get(qid)
        ms = None
        if i is not None and all(len(lat.get(s, [])) > i for s in RETRIEVAL_STAGES[strategy]):
            ms = sum(lat[s][i] for s in RETRIEVAL_STAGES[strategy])
        return chunks, ms


class RAGState(TypedDict, total=False):
    qid: str
    question: str
    strategy: str
    top_k: int
    chunks: list[dict]
    retrieval_ms_recorded: float | None
    context: str
    answer: str
    abstained: bool
    usage: dict
    timings_ms: Annotated[dict, operator.or_]   # cada nó acrescenta o seu tempo


def build_graph(retriever: Callable, client: OpenAI, model: str, max_output_tokens: int = 1200,
                reasoning_effort: str | None = None):
    def retrieve(state: RAGState) -> dict:
        t = time.perf_counter()
        chunks, recorded = retriever(state["qid"], state["strategy"], state["top_k"])
        return {"chunks": chunks, "retrieval_ms_recorded": recorded,
                "timings_ms": {"retrieve": (time.perf_counter() - t) * 1000}}

    def build_context(state: RAGState) -> dict:
        return {"context": format_context(state["chunks"])}

    def generate(state: RAGState) -> dict:
        kwargs = {"reasoning": {"effort": reasoning_effort}} if reasoning_effort else {}
        t = time.perf_counter()
        resp = client.responses.create(model=model, instructions=SYSTEM_PROMPT,
                                       input=user_message(state["question"], state["context"]),
                                       max_output_tokens=max_output_tokens, **kwargs)
        ms = (time.perf_counter() - t) * 1000
        answer = (resp.output_text or "").strip()
        u = resp.usage
        # status "incomplete" = estourou max_output_tokens (modelos de raciocínio gastam tokens pensando)
        usage = {"model": resp.model, "status": getattr(resp, "status", None), "input_tokens": u.input_tokens, "output_tokens": u.output_tokens,
                 "reasoning_tokens": getattr(getattr(u, "output_tokens_details", None), "reasoning_tokens", None)}
        return {"answer": answer, "abstained": is_abstention(answer), "usage": usage,
                "timings_ms": {"generate": ms}}

    g = StateGraph(RAGState)
    g.add_node("retrieve", retrieve)
    g.add_node("build_context", build_context)
    g.add_node("generate", generate)
    g.add_edge(START, "retrieve")
    g.add_edge("retrieve", "build_context")
    g.add_edge("build_context", "generate")
    g.add_edge("generate", END)
    return g.compile()
