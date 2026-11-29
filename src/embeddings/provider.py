from src.config import env


def _check_dimension(embeddings):
    """Falha cedo se o modelo não bate com o schema (VECTOR(N)).

    Sem isso, o erro só aparece no INSERT — depois de baixar o modelo e gerar
    embeddings — ou pior, passa despercebido ao trocar de modelo.
    """
    expected = int(env("EMBEDDING_DIMENSION", "0"))
    got = len(embeddings.embed_query("dimension check"))
    if expected and got != expected:
        raise ValueError(f"Modelo gera {got} dimensões, mas EMBEDDING_DIMENSION={expected}. "
                         "Ajuste o .env e o VECTOR(N) do schema.")
    return embeddings


def get_embeddings():
    provider = env("EMBEDDING_PROVIDER", "sentence-transformers")
    if provider == "openai":
        from langchain_openai import OpenAIEmbeddings
        return _check_dimension(OpenAIEmbeddings(
            model=env("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")))
    if provider == "sentence-transformers":
        from langchain_huggingface import HuggingFaceEmbeddings
        # BGE-M3: embedding denso = [CLS] normalizado; NÃO usa instrução/prefixo
        # na query (diferente de multilingual-e5 e Qwen3-Embedding). Normalizar
        # deixa o vetor com norma 1, então cosseno == produto interno.
        return _check_dimension(HuggingFaceEmbeddings(
            model_name=env("EMBEDDING_MODEL", "BAAI/bge-m3"),
            model_kwargs={"device": "cpu"},
            encode_kwargs={"normalize_embeddings": True,
                           "batch_size": int(env("EMBEDDING_BATCH_SIZE", "8"))},
        ))
    raise ValueError(f"EMBEDDING_PROVIDER não suportado: {provider}")
