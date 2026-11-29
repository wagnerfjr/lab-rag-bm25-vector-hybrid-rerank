"""Chunking: RecursiveCharacterTextSplitter + fusão de fragmentos órfãos.

Problema medido no corpus v1 (inspect_db): 71 chunks < 100 chars, quase todos SÓ um título
("## Protocol Messages", "## Message Flow", "# Faithfulness"). O splitter corta primeiro em
"\\n## " e depois em "\\n### "; quando uma seção "## X" começa direto com subseções, o título
fica sozinho num chunk. Efeito no benchmark: um chunk sem conteúdo que casa perfeitamente com
a pergunta no BM25 ("Protocol Messages" aparece em 5 docs do MCP) e ocupa uma posição do top-K.

Correção: fragmento só-título ou muito curto é colado no INÍCIO do chunk seguinte (o título
passa a introduzir o conteúdo que ele nomeia). Se for o último do documento, vai para o fim
do anterior.
"""
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from src.config import env

MIN_CHUNK_CHARS = 100


def _is_orphan(text: str) -> bool:
    t = text.strip()
    if len(t) < MIN_CHUNK_CHARS:
        return True
    lines = [ln for ln in t.splitlines() if ln.strip()]
    return all(ln.lstrip().startswith("#") for ln in lines)


def _merge_orphans(docs: list[Document]) -> list[Document]:
    out: list[Document] = []
    pending: Document | None = None
    for d in docs:
        if pending is not None:
            d = Document(page_content=pending.page_content.rstrip() + "\n\n" + d.page_content.lstrip(),
                         metadata={**d.metadata, "start_index": pending.metadata.get("start_index")})
            pending = None
        if _is_orphan(d.page_content):
            pending = d
            continue
        out.append(d)
    if pending is not None:
        if out:
            last = out[-1]
            out[-1] = Document(page_content=last.page_content.rstrip() + "\n\n" + pending.page_content.lstrip(),
                               metadata=last.metadata)
        else:
            out.append(pending)  # documento inteiro é minúsculo: mantém
    return out


def split_text(text: str) -> list[Document]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=int(env("CHUNK_SIZE", "900")),
        chunk_overlap=int(env("CHUNK_OVERLAP", "150")),
        separators=["\n## ", "\n### ", "\n\n", "\n", ". ", " ", ""],
        add_start_index=True,
    )
    return _merge_orphans(splitter.create_documents([text]))
