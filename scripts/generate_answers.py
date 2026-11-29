"""Etapa 11 — gera as respostas das 30 perguntas × 5 estratégias com o grafo LangGraph.

Retomável: grava uma linha JSON por (pergunta, estratégia) em results/answers_v1.jsonl e pula o que
já existe. Interrompeu? Rode de novo. Quer refazer? Apague o arquivo (ou use --out outro).
Não usa banco nem modelos locais (os rankings vêm do pooling), só a API da OpenAI.

Uso:
  python scripts/generate_answers.py --limit 1 --strategies bm25          # teste: 1 chamada
  python scripts/generate_answers.py --questions Q01,Q11,Q26              # piloto
  python scripts/generate_answers.py                                      # tudo (150 chamadas)
"""
import argparse
import json
import statistics
import time
from pathlib import Path

import yaml
from openai import OpenAI

from src.config import env
from src.generation.graph import RETRIEVAL_STAGES, CachedRetriever, build_graph
from src.llm_usage import UsageMeter

STRATEGIES = list(RETRIEVAL_STAGES)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--strategies", default=",".join(STRATEGIES))
    ap.add_argument("--questions", default="", help="ex.: Q01,Q02 (vazio = todas)")
    ap.add_argument("--limit", type=int, default=0, help="no máximo N perguntas")
    ap.add_argument("--top-k", type=int, default=int(env("GEN_TOP_K", "5")))
    ap.add_argument("--out", default="results/answers_v1.jsonl")
    args = ap.parse_args()

    questions = yaml.safe_load(Path("data/evaluation/questions_v1.yaml").read_text(encoding="utf-8"))["questions"]
    all_ids = [q["id"] for q in questions]
    if args.questions:
        wanted = set(args.questions.split(","))
        questions = [q for q in questions if q["id"] in wanted]
    if args.limit:
        questions = questions[:args.limit]
    strategies = args.strategies.split(",")

    out = Path(args.out)
    out.parent.mkdir(exist_ok=True)
    done = set()
    if out.exists():
        for line in out.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            done.add((r["qid"], r["strategy"]))

    model = env("LLM_MODEL", "gpt-6-luna")
    meter = UsageMeter()
    client = OpenAI(http_client=meter.sync_client(), max_retries=5)
    graph = build_graph(CachedRetriever(question_ids=all_ids), client, model,
                        max_output_tokens=int(env("LLM_MAX_OUTPUT_TOKENS", "1200")),
                        reasoning_effort=env("LLM_REASONING_EFFORT") or None)

    todo = [(q, s) for q in questions for s in strategies if (q["id"], s) not in done]
    print(f"modelo={model} top_k={args.top_k} | a fazer: {len(todo)} (já prontas: {len(done)})")
    gen_ms, errors = [], 0
    with out.open("a", encoding="utf-8") as f:
        for n, (q, s) in enumerate(todo, start=1):
            t = time.perf_counter()
            try:
                st = graph.invoke({"qid": q["id"], "question": q["question"], "strategy": s, "top_k": args.top_k})
            except Exception as e:  # erro de API não derruba a rodada; a linha fica para a próxima execução
                errors += 1
                print(f"  [{n}/{len(todo)}] {q['id']} {s:<19} ERRO {type(e).__name__}: {e}")
                continue
            row = {"qid": q["id"], "strategy": s, "category": q["category"], "answerable": q["answerable"],
                   "question": q["question"], "answer": st["answer"], "abstained": st["abstained"],
                   "top_k": args.top_k, "chunk_ids": [c["chunk_id"] for c in st["chunks"]],
                   "contexts": [c["content"] for c in st["chunks"]],
                   "sources": [c["source_id"] for c in st["chunks"]],
                   "usage": st["usage"], "timings_ms": st["timings_ms"],
                   "retrieval_ms_recorded": st["retrieval_ms_recorded"],
                   "total_ms": (time.perf_counter() - t) * 1000}
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            f.flush()
            gen_ms.append(st["timings_ms"]["generate"])
            flag = " ABSTEVE" if st["abstained"] else ""
            if st["usage"].get("status") not in (None, "completed"):
                flag += f" [{st['usage']['status']}]"
            print(f"  [{n}/{len(todo)}] {q['id']} {s:<19} {st['timings_ms']['generate']:>7.0f} ms "
                  f"in={st['usage']['input_tokens']} out={st['usage']['output_tokens']}{flag}")

    rep = meter.report()
    print(f"\nGeração: {len(gen_ms)} ok, {errors} erros"
          + (f" | p50 {statistics.median(gen_ms):.0f} ms" if gen_ms else ""))
    for m, u in rep["models"].items():
        cost = f"US$ {u['cost_usd']:.4f}" if u["cost_usd"] is not None else "custo: defina LLM_PRICE_* no .env"
        print(f"  {m}: {u['calls']} chamadas, in={u['input_tokens']} out={u['output_tokens']} | {cost}")
    print(f"Arquivo: {out}")


if __name__ == "__main__":
    main()
