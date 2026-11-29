import re

def clean_text(text: str) -> str:
    """Normaliza espaços SEM destruir a estrutura.

    Versão anterior: BeautifulSoup(text).get_text() + re.sub(r"\\s+", " ").
    Problemas: (1) achatava tudo em uma linha, então o splitter nunca via
    "\\n## " nem "\\n\\n"; (2) reparsear texto como HTML apagava trechos como
    "List<str>" em exemplos de código.
    """
    text = text.replace("\r\n", "\n").replace(" ", " ")
    text = re.sub(r"[ \t]+\n", "\n", text)    # espaços no fim da linha
    text = re.sub(r"\n{3,}", "\n\n", text)    # no máximo uma linha em branco
    return text.strip()
