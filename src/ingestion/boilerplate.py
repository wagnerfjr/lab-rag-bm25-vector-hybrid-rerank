"""Remoção de boilerplate por frequência, só nas PONTAS do documento.

Cada site deixa "lixo" de interface no início e no fim do texto extraído:
  Microsoft Learn: "Read in English Edit", "Access to this page requires authorization",
                   "Was this page helpful?", "Last updated on 2025-02-21"
  Qdrant:          menu "Develop / Deploy / Ecosystem...", "Was this page useful?"
Ruído que vira chunk e compete na busca (ex.: pergunta sobre "feedback" puxa
"Was this page helpful?" de 20 documentos).

Técnica clássica de limpeza de corpus web: um bloco que se repete em muitos documentos
do MESMO site é interface, não conteúdo. Restringimos às pontas (prefixo e sufixo) para
nunca tocar no meio do texto — um `from qdrant_client import QdrantClient` repetido no
meio dos documentos é código legítimo.

max_block_len=2000 (era 300): o aviso "Note for AI agents: this documentation is built for
programmatic access..." do LlamaIndex tem ~1.000 chars, fica no fim de todas as páginas e
escapou na v1 (virou 12 chunks duplicados, incluindo um sobre "MCP server" — distrator falso
para as perguntas de MCP).
"""
import re
from collections import Counter, defaultdict
from urllib.parse import urlparse


# Blocos de interface que aparecem no MEIO do texto (não só nas pontas). Lista explícita e
# exata — nunca heurística — para não arriscar conteúdo. Achados na revisão do corpus v1.
UI_BLOCKS = {
    "## View example trace",                              # widget LangSmith (docs LangChain)
    "Open a public LangSmith run for this example.",
    "Download a Visio file of this architecture.",        # MS Learn (Azure patterns)
}


def drop_ui_blocks(text: str) -> tuple[str, list[str]]:
    blocks = text.split("\n\n")
    keep = [b for b in blocks if b.strip() not in UI_BLOCKS]
    return "\n\n".join(keep), [b for b in blocks if b.strip() in UI_BLOCKS]


def _key(block: str) -> str:
    # Datas/números variam ("Last updated on 2025-02-21"): normaliza dígitos.
    return re.sub(r"\d", "0", re.sub(r"\s+", " ", block).strip().lower())


def trim_edges(docs: dict[str, tuple[str, str]], min_docs: int = 3, min_ratio: float = 0.3,
               max_block_len: int = 2000) -> tuple[dict[str, str], dict[str, list[str]]]:
    """docs: {source_id: (url, text)} -> ({source_id: texto_limpo}, {source_id: blocos_removidos})."""
    by_domain = defaultdict(list)
    for sid, (url, _) in docs.items():
        by_domain[urlparse(url).netloc].append(sid)

    cleaned, removed = {}, {}
    for domain, sids in by_domain.items():
        n = len(sids)
        threshold = max(min_docs, int(n * min_ratio + 0.999))
        freq = Counter()
        for sid in sids:
            blocks = docs[sid][1].split("\n\n")
            freq.update({_key(b) for b in blocks if len(b) <= max_block_len})

        def boiler(block: str) -> bool:
            # Exige letras: "0.9165088378587264" e "1.0" viram a mesma chave após normalizar
            # dígitos e eram removidos como boilerplate (saídas de exemplo do Ragas).
            return (n >= min_docs and len(block) <= max_block_len and re.search(r"[A-Za-z]", block)
                    and freq[_key(block)] >= threshold)

        for sid in sids:
            text = docs[sid][1]
            blocks = text.split("\n\n")
            start, end = 0, len(blocks)
            while start < end and boiler(blocks[start]):
                start += 1
            while end > start and boiler(blocks[end - 1]):
                end -= 1
            cleaned[sid] = "\n\n".join(blocks[start:end])
            removed[sid] = blocks[:start] + blocks[end:]
    return cleaned, removed
