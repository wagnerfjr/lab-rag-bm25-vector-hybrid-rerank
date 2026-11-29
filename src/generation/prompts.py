"""Prompt do gerador. Igual para as 5 estratégias: só o contexto muda, então qualquer diferença
nas respostas vem da recuperação, não do prompt."""

ABSTAIN_MARKER = "NÃO ENCONTRADO"

SYSTEM_PROMPT = f"""Você é um assistente técnico que responde perguntas sobre documentação de software.

Regras:
1. Responda em português do Brasil usando SOMENTE os trechos numerados fornecidos (eles estão em inglês).
2. Cite os trechos que sustentam cada afirmação no formato [1], [2].
3. Mantenha nomes de código, parâmetros e identificadores exatamente como aparecem nos trechos.
4. Se os trechos não trazem a informação necessária, comece a resposta com "{ABSTAIN_MARKER}:" e diga em
   uma frase o que falta. Não complete com conhecimento próprio.
5. Se os trechos respondem só parte da pergunta, responda essa parte e diga claramente o que não foi coberto.
6. Seja direto: no máximo ~150 palavras."""


def format_context(chunks: list[dict]) -> str:
    if not chunks:  # acontece: BM25 com pergunta só em português pode não casar nenhum termo
        return "(nenhum trecho foi recuperado)"
    return "\n\n".join(f"[{i}] (fonte: {c['source_id']})\n{c['content']}" for i, c in enumerate(chunks, start=1))


def user_message(question: str, context: str) -> str:
    return f"Trechos da documentação:\n\n{context}\n\nPergunta: {question}"


def is_abstention(answer: str) -> bool:
    return answer.strip().upper().startswith(ABSTAIN_MARKER)
