"""Carregamento de páginas HTML preservando a estrutura do documento.

Por que não usar `WebBaseLoader.load()` direto? Ele faz `soup.get_text()` na página
inteira: menus, rodapé e scripts entram no texto, e a estrutura (títulos, parágrafos,
blocos de código) se perde. Sem estrutura, o splitter não tem onde cortar com sentido.

Aqui percorremos a árvore do conteúdo principal em ordem e serializamos em markdown
simples:
  <h2>Título</h2>     ->  "## Título"
  <p>, <li>, <td>...  ->  um parágrafo por bloco, separados por linha em branco
  <pre>               ->  bloco de código com quebras de linha preservadas
  texto inline solto  ->  vira parágrafo próprio (ex.: Mintlify usa <span> direto
                          dentro de <div>, sem <p>; uma lista fixa de tags perderia isso)
"""
import re

import requests
from bs4 import BeautifulSoup, NavigableString, Comment, Tag
from langchain_core.documents import Document

USER_AGENT = "LAB01-RAG-Benchmark/0.1 (educational research)"

# Nunca são conteúdo (removidos em qualquer lugar da página).
NOISE_TAGS = ["script", "style", "noscript", "svg", "nav", "footer",
              "form", "button", "iframe", "template"]
# Removidos só FORA do conteúdo principal: fora são logo/menu/sidebar; dentro são
# título da página (<header>) e caixas de aviso (Starlight usa <aside> em callouts).
OUTSIDE_ONLY_TAGS = ["header", "aside"]
# Links-âncora ao lado dos títulos ("Section titled ..." no Starlight, "#" no
# Docusaurus, "¶" no Sphinx). Ruído que repete o título e favorece o BM25.
# Atenção: NÃO remover todo `.sr-only` — o Langfuse usa sr-only para descrever
# screenshots/vídeos (~4,7k chars de conteúdo útil na página /docs).
ANCHOR_CLASSES = {"sl-anchor-link", "hash-link", "anchor-link", "headerlink",
                  # Sumário da página (Docusaurus/Weaviate): repete todos os títulos numa
                  # linha só no fim do texto.
                  "table-of-contents", "theme-doc-toc-mobile", "theme-doc-toc-desktop"}

HEADINGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
BLOCK_TAGS = HEADINGS | {"p", "li", "pre", "blockquote", "td", "th", "dt", "dd",
                         "figcaption", "summary"}
INLINE_TAGS = {"a", "span", "code", "strong", "b", "em", "i", "kbd", "sup", "sub",
               "small", "mark", "abbr", "time", "u", "s", "q", "cite", "var", "samp",
               "label", "br", "wbr", "img"}


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _content_root(soup: BeautifulSoup) -> Tag:
    """Prefere <main>/<article>, onde fica o conteúdo da maioria dos sites de docs.

    Se o <main> tem um único <article> que concentra o texto, usa o <article>: no GitHub
    o <main> inclui "Repository navigation", "Latest commit", "260 lines (193 loc)"...
    e o README/markdown de verdade fica em <article class="markdown-body">.
    """
    main = soup.find("main")
    if main is not None:
        articles = main.find_all("article")
        if len(articles) == 1:
            main_len = len(main.get_text(" ", strip=True)) or 1
            if len(articles[0].get_text(" ", strip=True)) / main_len >= 0.5:
                return articles[0]
        return main
    return soup.find("article") or soup.body or soup


def _pre_text(el: Tag) -> str:
    """Código: preserva quebras. Alguns temas (Expressive Code, Shiki) renderizam
    cada linha como <div class="...line...">, sem '\\n' no texto."""
    # match exato da classe: "line-number" (numeração lateral) não pode entrar.
    lines = el.find_all(class_=lambda c: c in ("line", "ec-line"))
    if lines:
        return "\n".join(line.get_text() for line in lines).strip("\n")
    return el.get_text().strip("\n")


def _block_text(el: Tag) -> str:
    if el.name == "pre":
        return _pre_text(el)
    # get_text() sem separador respeita o espaçamento original do HTML;
    # get_text(" ") criaria "harness : planning" em volta de <code>/<a>.
    text = _norm(el.get_text())
    if el.name in HEADINGS and text:
        text = "#" * int(el.name[1]) + " " + text
    return text


def _walk(node: Tag, blocks: list[str]) -> None:
    buffer: list[str] = []

    def flush():
        text = _norm("".join(buffer))
        if text:
            blocks.append(text)
        buffer.clear()

    for child in node.children:
        if isinstance(child, Comment):
            continue
        if isinstance(child, NavigableString):
            buffer.append(str(child))
        elif not isinstance(child, Tag):
            continue
        elif child.name in BLOCK_TAGS:
            flush()
            text = _block_text(child)
            if text:
                blocks.append(text)
        elif child.name in INLINE_TAGS:
            buffer.append(" " if child.name == "br" else child.get_text())
        else:  # contêiner (div, section, ul, table, details...): desce na árvore
            flush()
            _walk(child, blocks)
    flush()


def html_to_structured_text(html: str) -> tuple[str, str | None]:
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.get_text(strip=True) if soup.title else None

    for tag in soup(NOISE_TAGS):
        tag.decompose()
    for tag in soup.find_all(class_=lambda c: c in ANCHOR_CLASSES):
        tag.decompose()
    for tag in soup.find_all(attrs={"aria-hidden": "true"}):
        tag.decompose()

    root = _content_root(soup)
    for tag in soup.find_all(OUTSIDE_ONLY_TAGS):
        if tag is not root and root not in tag.parents:
            tag.decompose()

    _drop_non_python_tabs(root)

    blocks: list[str] = []
    _walk(root, blocks)
    return "\n\n".join(blocks), title


_LANG_ALIASES = {"py": "python", "python3": "python", "ts": "typescript", "js": "javascript",
                 "cs": "csharp", "c#": "csharp", "golang": "go", "sh": "bash", "shell": "bash"}


def _code_lang(pre: Tag) -> str | None:
    code = pre.find("code")
    attrs = " ".join([*(pre.get("class") or []), *((code.get("class") or []) if code else []),
                      pre.get("data-language") or "", (code.get("data-language") or "") if code else ""])
    m = re.search(r"(?:language-|lang-)?\b(python3?|py|typescript|ts|javascript|js|rust|java|"
                  r"csharp|cs|go|golang|kotlin|ruby|php|swift|http|bash|sh|shell|curl|json|yaml)\b", attrs)
    if not m:
        return None
    lang = m.group(1)
    return _LANG_ALIASES.get(lang, lang)


def _code_box(pre: Tag, root: Tag) -> Tag:
    """Maior ancestral que contém SÓ este <pre> (a "caixa" do exemplo de código)."""
    box = pre
    while box.parent is not None and box.parent is not root and len(box.parent.find_all("pre")) == 1:
        box = box.parent
    return box


def _is_code_box(el, max_extra_text: int = 40) -> bool:
    """Irmão que é só uma caixa de código (sem parágrafo de texto junto)."""
    if not isinstance(el, Tag):
        return False
    pres = el.find_all("pre") if el.name != "pre" else [el]
    if len(pres) != 1:
        return False
    extra = len(el.get_text(strip=True)) - len(pres[0].get_text(strip=True))
    return extra <= max_extra_text


def _sibling_run(box: Tag) -> list[Tag]:
    """Caixas de código consecutivas (irmãs, sem texto entre elas) = grupo de abas."""
    def walk(step):
        out, cur = [], getattr(box, step)
        while cur is not None:
            if isinstance(cur, NavigableString) and not cur.strip():
                cur = getattr(cur, step)
                continue
            if not _is_code_box(cur):
                break
            out.append(cur)
            cur = getattr(cur, step)
        return out
    return list(reversed(walk("previous_sibling"))) + [box] + walk("next_sibling")


def _drop_non_python_tabs(root: Tag, max_group: int = 12) -> None:
    """Docs de bancos vetoriais mostram cada exemplo em 6–7 linguagens (abas).
    Medido: Qdrant /indexing = 66% de código, 144 <pre> (~20 exemplos × 7 linguagens).
    Isso infla o corpus com quase-duplicatas e faz o BM25 premiar identificadores
    repetidos artificialmente. Regra: se um bloco não-Python está num GRUPO DE ABAS que
    também tem a versão Python, removemos o bloco. Blocos isolados (JSON, HTTP de exemplo
    num spec) ficam intactos.

    Dois formatos de "grupo de abas" encontrados:
      (a) contêiner comum com vários <pre> (Weaviate, Docusaurus Tabs)
      (b) caixas de código irmãs e consecutivas, sem contêiner (Qdrant/Hugo: div.highlight)
    """
    to_drop: list[Tag] = []
    for pre in root.find_all("pre"):
        if _code_lang(pre) in (None, "python"):
            continue
        box = _code_box(pre, root)
        parent = box.parent
        n_parent = len(parent.find_all("pre")) if parent is not None else 0
        if parent is not root and 2 <= n_parent <= max_group:
            group = parent.find_all("pre")                                   # formato (a)
        else:
            group = [p for b in _sibling_run(box)                           # formato (b)
                     for p in (b.find_all("pre") if b.name != "pre" else [b])]
        langs = {_code_lang(p) for p in group} - {None}
        # Grupo de abas = MESMO exemplo em várias linguagens. Exigimos ≥3 linguagens:
        # um par "bash (pip install) + python (uso)" consecutivo NÃO é aba — são passos
        # diferentes (falso positivo pego na regressão do LlamaIndex).
        if len(group) <= max_group and len(langs) >= 3 and "python" in langs:
            to_drop.append(box)
    for box in to_drop:  # decide tudo antes de remover, para não alterar os grupos no meio
        if box.parent is not None:
            box.decompose()


def load_url(url: str, timeout: int = 30) -> Document:
    resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=timeout)
    resp.raise_for_status()
    text, title = html_to_structured_text(resp.text)
    if not text.strip():
        raise ValueError(f"Nenhum conteúdo extraído de {url}")
    return Document(page_content=text, metadata={"source": url, "title": title})
