"""Medidor de tokens/custo das chamadas à OpenAI, independente de quem chama.

O Ragas chama a API por dentro (instructor + embeddings) e não devolve o uso de cada chamada.
Em vez de depender disso, plugamos um hook no cliente HTTP (httpx): toda resposta da API passa
por aqui e somamos o campo `usage` por modelo. Funciona igual para o gerador e para o juiz.

Preços NÃO são inventados: vêm do .env (US$ por 1M tokens). Sem preço configurado, o custo
sai como None e só os tokens são reportados.
"""
import json
import re
import threading
from collections import defaultdict

import httpx

from src.config import env


def price_per_token(model: str) -> tuple[float | None, float | None]:
    """Procura LLM_PRICE_<MODELO>_IN / _OUT (US$/1M tokens); ex.: LLM_PRICE_GPT_6_LUNA_IN=0.10"""
    p = prices(model)
    return (p[0], p[2]) if p else (None, None)


def prices(model: str) -> tuple[float, float, float] | None:
    """(entrada, entrada em cache, saída) em US$/token. Sem _CACHED no .env, cache = preço cheio (conservador)."""
    # a API costuma devolver o snapshot com data (gpt-x-2026-10-01): tenta o nome exato e depois sem a data
    for name in (model, re.sub(r"-\d{4}-\d{2}-\d{2}$", "", model)):
        key = "LLM_PRICE_" + "".join(c if c.isalnum() else "_" for c in name).upper()
        p_in, p_out, p_cached = env(key + "_IN"), env(key + "_OUT"), env(key + "_CACHED")
        if p_in and p_out:
            return float(p_in) / 1e6, float(p_cached or p_in) / 1e6, float(p_out) / 1e6
    return None


class UsageMeter:
    def __init__(self):
        self._lock = threading.Lock()
        self.by_model = defaultdict(lambda: {"calls": 0, "input_tokens": 0, "cached_tokens": 0, "output_tokens": 0})

    def _record(self, body: bytes):
        try:
            data = json.loads(body)
        except (ValueError, UnicodeDecodeError):
            return
        usage, model = data.get("usage") or {}, data.get("model", "?")
        # Responses API: input/output_tokens · Chat Completions: prompt/completion_tokens · Embeddings: prompt_tokens
        tin = usage.get("input_tokens", usage.get("prompt_tokens", 0)) or 0
        tout = usage.get("output_tokens", usage.get("completion_tokens", 0)) or 0
        # parte do input que veio do cache de prompt (cobrada ~1/10): input_tokens_details / prompt_tokens_details
        details = usage.get("input_tokens_details") or usage.get("prompt_tokens_details") or {}
        tcached = details.get("cached_tokens", 0) or 0
        with self._lock:
            m = self.by_model[model]
            m["calls"] += 1
            m["input_tokens"] += tin
            m["output_tokens"] += tout
            m["cached_tokens"] += tcached

    def sync_client(self) -> httpx.Client:
        def hook(response: httpx.Response):
            response.read()
            self._record(response.content)
        return httpx.Client(timeout=120, event_hooks={"response": [hook]})

    def async_client(self) -> httpx.AsyncClient:
        async def hook(response: httpx.Response):
            await response.aread()
            self._record(response.content)
        return httpx.AsyncClient(timeout=120, event_hooks={"response": [hook]})

    def report(self) -> dict:
        out, total, known = {}, 0.0, True
        for model, m in self.by_model.items():
            p = prices(model)
            cost = None if p is None else                 (m["input_tokens"] - m["cached_tokens"]) * p[0] + m["cached_tokens"] * p[1] + m["output_tokens"] * p[2]
            known &= cost is not None
            total += cost or 0.0
            out[model] = dict(m, cost_usd=cost)
        return {"models": out, "total_cost_usd": total if known and out else None}
