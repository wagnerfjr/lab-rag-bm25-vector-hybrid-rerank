# Revisão do gabarito v1 (julgado pelo Claude, aprovado pelo autor em 2026-11-28)

Como revisar: para cada pergunta, confira se os chunks marcados fazem sentido. Para mudar uma nota, edite `data/evaluation/judgments_v1.yaml` (grade 0/1/2) e me avise. Chunks do pool que NÃO aparecem aqui receberam 0 (estão em `pool_v1.json`).

Rubrica: **2** = contém a resposta · **1** = parcial/apoio · **0** = irrelevante

## Q01 [lexical_exact] Para que serve o thread_id no config quando uso um checkpointer no LangGraph, e existe algum limite de tamanho para ele no PostgresSaver?

**Resposta de referência:** O thread_id identifica a thread (conversa) cujo estado o checkpointer salva e recupera; é passado em config['configurable']['thread_id']. No PostgresSaver/AsyncPostgresSaver ele fica numa coluna de tamanho limitado: valores acima de 255 caracteres geram erro no banco; a recomendação é usar um UUID ou hash.

Pool: 21 candidatos · relevantes: 8 (nota 2: 4) · _propósito do thread_id: 6345/6346/6428; limite 255: só #17_

- **[2]** `#17` lg-persistence[4] — achado por: bm25:1, vector:2, hybrid:1, hybrid_rerank:2, hybrid_rerank_lite:1
  > ## Troubleshooting common issues ### PostgresSaver: thread_id too long When using PostgresSaver (or AsyncPostgresSaver), the thread_id is stored in a column with limited length. If your thread_id exceeds the column size, you will see a database error. Fix: Keep thread_id values under 255 characters. Use a UUID or hash if you need deterministic IDs: from langchain_core.utils.uuid import uuid7 config = {"configurable":…

- **[2]** `#6345` lg-checkpointers[3] — achado por: bm25:10, vector:6, hybrid:4, hybrid_rerank:3, hybrid_rerank_lite:7
  > ## Core concepts ### Threads A thread is a unique ID or thread identifier assigned to each checkpoint saved by a checkpointer. It contains the accumulated state of a sequence of runs. When a run is executed, the state of the underlying graph of the assistant will be persisted to the thread. When invoking a graph with a checkpointer, you must specify a thread_id as part of the configurable portion of the config: {"con…

- **[2]** `#6346` lg-checkpointers[4] — achado por: vector:5, hybrid:7, hybrid_rerank_lite:3
  > {"configurable": {"thread_id": "1"}} A thread’s current and historical state can be retrieved. To persist state, a thread must be created prior to executing a run. The LangSmith API provides several endpoints for creating and managing threads and thread state. See the API reference for more details. The checkpointer uses thread_id as the primary key for storing and retrieving checkpoints. Without it, the checkpointer…

- **[2]** `#6428` lg-interrupts[1] — achado por: vector:8, hybrid:8, hybrid_rerank:7, hybrid_rerank_lite:6
  > Checkpointing keeps your place: the checkpointer writes the exact graph state so you can resume later, even when in an error state. thread_id is your pointer: set config={"configurable": {"thread_id": ...}} to tell the checkpointer which state to load. Interrupt payloads surface via stream.interrupts: when using event streaming (graph.stream_events(..., version="v3")), the values you pass to interrupt() appear on str…

- **[1]** `#16` lg-persistence[3] — achado por: **nenhuma estratégia (só semente)**
  > ## Checkpointer vs. store Checkpointer Store Persists Graph state snapshots Application-defined key-value data Scope A single thread Across threads Memory type Short-term, thread-scoped memory Long-term, cross-thread memory Use for Conversation continuity, human-in-the-loop, time travel, and fault tolerance User preferences, facts, and shared knowledge Access pattern Pass a thread_id in graph config Read and write it…

- **[1]** `#6173` lc-hitl[8] — achado por: bm25:4, vector:1, hybrid:2, hybrid_rerank:1, hybrid_rerank_lite:2
  > You must configure a checkpointer to persist the graph state across interrupts. In production, use a persistent checkpointer like AsyncPostgresSaver or MongoDBSaver. For testing or prototyping, use InMemorySaver.When invoking the agent, pass a config that includes the thread ID to associate execution with a conversation thread. See the LangGraph interrupts documentation for details. Configuration options dict require…

- **[1]** `#6204` lc-hitl[39] — achado por: hybrid:9, hybrid_rerank:9
  > from langgraph.types import Command # Human-in-the-loop leverages LangGraph's persistence layer. # You must provide a thread ID to associate the execution with a conversation thread, # so the conversation can be paused and resumed (as is needed for human review). config = {"configurable": {"thread_id": "some_id"}} # Run the graph until the interrupt is hit. result = agent.invoke( { "messages": [ { "role": "user", "co…

- **[1]** `#6598` lg-functional-api[4] — achado por: bm25:8, hybrid:6, hybrid_rerank:6, hybrid_rerank_lite:5
  > ### Definition Pass a checkpointer when you need persistence or human-in-the-loop. Identify each run with a thread_id in config. A thread is the durable identity for one conversation or workflow run. An entrypoint is a function decorated with @entrypoint. The function must accept a single positional argument as the workflow input. To pass multiple values, use a dictionary (or similar) as that argument. Decorating the…

## Q02 [lexical_exact] O que o hnsw.ef_search controla no pgvector e qual é o valor padrão?

**Resposta de referência:** hnsw.ef_search é o tamanho da lista dinâmica de candidatos usada na busca HNSW (padrão 40). Valores maiores melhoram o recall ao custo de velocidade; pode ser ajustado com SET hnsw.ef_search ou SET LOCAL dentro de uma transação. Ele também limita quantos resultados uma consulta pode retornar, o que afeta consultas com filtro.

Pool: 16 candidatos · relevantes: 3 (nota 2: 2) · _Qdrant/Weaviate explicam ef de OUTRO banco: 0 (a pergunta restringe ao pgvector)_

- **[2]** `#7260` pgvector-readme[10] — achado por: bm25:1, vector:4, hybrid:1, hybrid_rerank:1, hybrid_rerank_lite:5
  > ### Index Options Specify HNSW parameters m - the max number of connections per layer (16 by default) ef_construction - the size of the dynamic candidate list for constructing the graph (64 by default) CREATE INDEX ON items USING hnsw (embedding vector_l2_ops) WITH (m = 16, ef_construction = 64); A higher value of ef_construction provides better recall at the cost of index build time / insert speed. ### Query Options…

- **[2]** `#7289` pgvector-readme[39] — achado por: bm25:8, hybrid:10
  > BEGIN; SET LOCAL min_parallel_table_scan_size = 1; SET LOCAL parallel_setup_cost = 1; SELECT ... COMMIT; or choose to store vectors inline: ALTER TABLE items ALTER COLUMN embedding SET STORAGE PLAIN; #### Why are there less results for a query after adding an HNSW index? Results are limited by the size of the dynamic candidate list (hnsw.ef_search), which is 40 by default. There may be even less results due to dead t…

- **[1]** `#7269` pgvector-readme[19] — achado por: bm25:2, hybrid:7, hybrid_rerank:6, hybrid_rerank_lite:9
  > CREATE INDEX ON items USING hnsw (embedding vector_l2_ops); With approximate indexes, filtering is applied after the index is scanned. If a condition matches 10% of rows, with HNSW and the default hnsw.ef_search of 40, only 4 rows will match on average. For more rows, enable iterative index scans, which will automatically scan more of the index when needed. SET hnsw.iterative_scan = strict_order; If filtering by only…

## Q03 [lexical_exact] Para que servem o SentenceWindowNodeParser e o MetadataReplacementNodePostProcessor no LlamaIndex?

**Resposta de referência:** O SentenceWindowNodeParser divide os documentos em sentenças individuais e guarda nos metadados de cada nó uma 'janela' com as sentenças vizinhas (invisível para o LLM e para o embedding). Isso gera embeddings de escopo bem específico; depois, o MetadataReplacementNodePostProcessor troca a sentença pela janela de contexto antes de enviar o nó ao LLM.

Pool: 19 candidatos · relevantes: 3 (nota 2: 2) · _6810 é a outra metade (li-postprocessors), fora de expected_sources_

- **[2]** `#6781` li-node-parsers[5] — achado por: bm25:2, vector:1, hybrid:1, hybrid_rerank:1, hybrid_rerank_lite:2
  > ### SentenceWindowNodeParser The SentenceWindowNodeParser is similar to other node parsers, except that it splits all documents into individual sentences. The resulting nodes also contain the surrounding “window” of sentences around each node in the metadata. Note that this metadata will not be visible to the LLM or embedding model. This is most useful for generating embeddings that have a very specific scope. Then, …

- **[2]** `#6810` li-postprocessors[3] — achado por: bm25:3, vector:3, hybrid:3, hybrid_rerank:2, hybrid_rerank_lite:1
  > ## MetadataReplacementPostProcessor Used to replace the node content with a field from the node metadata. If the field is not present in the metadata, then the node text remains unchanged. Most useful when used in combination with the SentenceWindowNodeParser. from llama_index.core.postprocessor import MetadataReplacementPostProcessor postprocessor = MetadataReplacementPostProcessor( target_metadata_key="window", ) p…

- **[1]** `#6782` li-node-parsers[6] — achado por: bm25:1, vector:2, hybrid:2, hybrid_rerank:3, hybrid_rerank_lite:3
  > from llama_index.core.node_parser import SentenceWindowNodeParser node_parser = SentenceWindowNodeParser.from_defaults( # how many sentences on either side to capture window_size=3, # the metadata key that holds the window of surrounding sentences window_metadata_key="window", # the metadata key that holds the original sentence original_text_metadata_key="original_sentence", ) A full example can be found here in comb…

## Q04 [lexical_exact] No MCP, quando o resultado de uma tool vem com isError: true, o que isso significa?

**Resposta de referência:** isError: true indica um erro de execução da ferramenta (falha de API, entrada inválida, erro de regra de negócio) reportado DENTRO do resultado da tool, com feedback acionável para o modelo se corrigir e tentar de novo — diferente de erros de protocolo JSON-RPC.

Pool: 26 candidatos · relevantes: 2 (nota 2: 1) · _7134 = os dois mecanismos de erro (contexto do protocol error)_

- **[2]** `#7135` mcp-tools[31] — achado por: bm25:1, vector:1, hybrid:1, hybrid_rerank:1, hybrid_rerank_lite:1
  > Tool Execution Errors contain actionable feedback that language models can use to self-correct and retry with adjusted parameters: API failures Input validation errors (e.g., date in wrong format, value out of range) Business logic errors They are reported in tool results with isError: true: { "jsonrpc": "2.0", "id": 4, "result": { "resultType": "complete", "content": [ { "type": "text", "text": "Invalid departure da…

- **[1]** `#7134` mcp-tools[30] — achado por: hybrid_rerank_lite:5
  > ## Error Handling Tools use two error reporting mechanisms: Protocol Errors indicate issues with the request structure itself that models are less likely to be able to fix: Unknown tool Malformed requests (requests that fail to satisfy CallToolRequest schema) Server errors They are returned as standard JSON-RPC errors: { "jsonrpc": "2.0", "id": 3, "error": { "code": -32602, "message": "Unknown tool: invalid_tool_name…

## Q05 [lexical_exact] Para que serve o cabeçalho MCP-Protocol-Version no transporte Streamable HTTP e o que acontece se ele não bater com o corpo da requisição?

**Resposta de referência:** Toda requisição POST ao endpoint MCP deve incluir o cabeçalho MCP-Protocol-Version (ex.: 2026-07-28). O valor precisa coincidir com o campo io.modelcontextprotocol/protocolVersion do _meta no corpo; se não coincidir, o servidor deve rejeitar com 400 Bad Request.

Pool: 18 candidatos · relevantes: 5 (nota 2: 1) · _7030 (mcp-versioning) também traz o header; 7062 = código do HeaderMismatch_

- **[2]** `#7044` mcp-streamable-http[12] — achado por: bm25:5, vector:2, hybrid:2, hybrid_rerank:2
  > ### Protocol Version Header Every POST request to the MCP endpoint MUST include an MCP-Protocol-Version header. For example: MCP-Protocol-Version: 2026-07-28 The header value MUST match the io.modelcontextprotocol/protocolVersion field carried in the request body’s _meta. If the values do not match, the server MUST reject the request with 400 Bad Request and a HeaderMismatch JSON-RPC error (see Server Validation). If…

- **[1]** `#7030` mcp-versioning[2] — achado por: bm25:1, vector:1, hybrid:1, hybrid_rerank:1, hybrid_rerank_lite:1
  > ## Negotiation Every request declares the protocol version it is using via the io.modelcontextprotocol/protocolVersion key in its _meta field, and the server accepts or rejects each request independently. On Streamable HTTP, the same value is also carried in the MCP-Protocol-Version header. Clients and servers MAY support multiple protocol versions simultaneously. If the server does not support the requested version,…

- **[1]** `#7045` mcp-streamable-http[13] — achado por: bm25:4, vector:3, hybrid:3
  > . The JSON-RPC error body distinguishes this case from a 404 returned by a legacy HTTP+SSE server that does not host the modern MCP endpoint (see Backward Compatibility). A server that supports clients implementing protocol versions earlier than 2025-06-18 (which did not define the MCP-Protocol-Version header) MAY treat a request that omits the header as protocol version 2025-03-26. A server that does not support suc…

- **[1]** `#7062` mcp-streamable-http[30] — achado por: hybrid:8, hybrid_rerank:5, hybrid_rerank_lite:9
  > Code Name Description -32020 HeaderMismatch The HTTP headers do not match the corresponding values in the request body, or required headers are missing/malformed. This error code is allocated from the sub-range the MCP specification reserves for protocol-defined errors. See Error Codes. Example error response: { "jsonrpc": "2.0", "id": 1, "error": { "code": -32020, "message": "Header mismatch: Mcp-Name header value '…

- **[1]** `#7063` mcp-streamable-http[31] — achado por: bm25:7, vector:9, hybrid:6, hybrid_rerank:7
  > A header value contains invalid characters. Intermediaries MUST return an appropriate HTTP error status (e.g., 400 Bad Request) for validation failures but are not required to return a JSON-RPC error response. Intermediaries that enforce policy based on mirrored headers (e.g., routing or rate-limiting by tenant) SHOULD verify that the MCP-Protocol-Version header indicates a version that requires header–body validatio…

## Q06 [lexical_exact] Como uso o Command com goto no LangGraph para atualizar o estado e escolher o próximo nó ao mesmo tempo?

**Resposta de referência:** Um nó pode retornar Command(update={...}, goto='nome_do_no'): o update altera o estado e o goto define o próximo nó, combinando atualização de estado e roteamento num só passo (o destino pode ser calculado dinamicamente). Com graph=Command.PARENT, o goto pode apontar para um nó do grafo pai a partir de um subgrafo.

Pool: 19 candidatos · relevantes: 7 (nota 2: 2) · _874 = Command(update+goto) em error handler; 6445 só goto: 0_

- **[2]** `#596` lg-send-command[5] — achado por: bm25:3, vector:1, hybrid:2, hybrid_rerank:2, hybrid_rerank_lite:1
  > ## Combine control flow and state updates with Command Return a Command from a node when that step must both update state and choose what runs next. For routing alone, prefer conditional edges. Shape of a Command return (full graph below): def my_node(state: State) -> Command[Literal["my_other_node"]]: return Command( # state update update={"foo": "bar"}, # control flow goto="my_other_node", ) The end-to-end example …

- **[2]** `#597` lg-send-command[6] — achado por: bm25:2, vector:5, hybrid:3, hybrid_rerank:4, hybrid_rerank_lite:4
  > from langgraph.graph import START, StateGraph from langgraph.types import Command class State(TypedDict): foo: str def node_a(state: State) -> Command[Literal["node_b", "node_c"]]: print("Called A") value = random.choice(["b", "c"]) goto = "node_b" if value == "b" else "node_c" return Command( update={"foo": value}, goto=goto, ) def node_b(state: State): print("Called B") return {"foo": state["foo"] + "b"} def node_c…

- **[1]** `#591` lg-send-command[0] — achado por: bm25:7, vector:3, hybrid:4, hybrid_rerank:1, hybrid_rerank_lite:2
  > # Use Send and Command Build map-reduce workflows with Send and combine state updates with routing using Command in LangGraph. Send runs the same node once per item with a custom input when the item count is known only at runtime (map-reduce). Command updates state and chooses the next node in one return. For ordinary sequences, branches, and loops, see Control flow. For concepts, see Send and Command on the Graph AP…

- **[1]** `#598` lg-send-command[7] — achado por: bm25:9
  > graph = builder.compile() Annotate the return type as Command with the possible destinations, for example Command[Literal["node_b", "node_c"]]. That declaration is required for graph rendering and tells LangGraph that node_a can navigate to node_b and node_c. from IPython.display import Image, display display(Image(graph.get_graph().draw_mermaid_png())) Dashed edges are Command routes from node_a. Repeated invokes ta…

- **[1]** `#599` lg-send-command[8] — achado por: bm25:4, hybrid:5, hybrid_rerank:7, hybrid_rerank_lite:3
  > ### Navigate to a node in a parent graph From a node inside a subgraph, route to a node in the parent graph with graph=Command.PARENT: def my_node(state: State) -> Command[Literal["other_subgraph"]]: return Command( update={"foo": "bar"}, goto="other_subgraph", # node in the parent graph graph=Command.PARENT, ) The example below turns node A into a single-node subgraph and adds it to a parent graph that still contain…

- **[1]** `#600` lg-send-command[9] — achado por: bm25:1, vector:2, hybrid:1, hybrid_rerank:3, hybrid_rerank_lite:5
  > from langgraph.graph import START, StateGraph from langgraph.types import Command class State(TypedDict): foo: Annotated[str, operator.add] def node_a(state: State) -> Command: print("Called A") value = random.choice(["a", "b"]) goto = "node_b" if value == "a" else "node_c" return Command( update={"foo": value}, goto=goto, # Closest parent graph relative to this subgraph graph=Command.PARENT, ) subgraph = StateGraph(…

- **[1]** `#874` lg-fault-tolerance[22] — achado por: bm25:6, hybrid:6, hybrid_rerank:6, hybrid_rerank_lite:7
  > ### Route with Command Error handlers can return a Command to update state and route to a specific node, enabling Saga / compensation patterns: from langgraph.errors import NodeError from langgraph.types import Command, RetryPolicy from langgraph.graph import StateGraph, START from typing_extensions import TypedDict class State(TypedDict): status: str def reserve_inventory(state: State) -> State: return {"status": "r…

## Q07 [lexical_exact] No full-text search do PostgreSQL, qual a diferença entre to_tsquery, plainto_tsquery e websearch_to_tsquery?

**Resposta de referência:** to_tsquery dá acesso a mais recursos (operadores) mas é menos tolerante com a entrada. plainto_tsquery recebe texto sem formatação, normaliza as palavras como o to_tsvector e insere o operador & (AND) entre elas. websearch_to_tsquery aceita uma sintaxe estilo buscador (texto simples é válido e reconhece alguns operadores) e nunca gera erro de sintaxe, por isso serve para entrada bruta do usuário.

Pool: 16 candidatos · relevantes: 8 (nota 2: 5) · _resposta espalhada em 5 chunks consecutivos_

- **[2]** `#7335` pg-ts-controls[6] — achado por: bm25:1, vector:1, hybrid:1, hybrid_rerank:1, hybrid_rerank_lite:1
  > ### 12.3.2. Parsing Queries # PostgreSQL provides the functions to_tsquery, plainto_tsquery, phraseto_tsquery and websearch_to_tsquery for converting a query to the tsquery data type. to_tsquery offers access to more features than either plainto_tsquery or phraseto_tsquery, but it is less forgiving about its input. websearch_to_tsquery is a simplified version of to_tsquery with an alternative syntax, similar to the o…

- **[2]** `#7336` pg-ts-controls[7] — achado por: vector:7, hybrid:9, hybrid_rerank:3, hybrid_rerank_lite:4
  > to_tsquery([ config regconfig, ] querytext text) returns tsquery to_tsquery creates a tsquery value from querytext, which must consist of single tokens separated by the tsquery operators & (AND), | (OR), ! (NOT), and <-> (FOLLOWED BY), possibly grouped using parentheses. In other words, the input to to_tsquery must already follow the general rules for tsquery input, as described in Section 8.11.2. The difference is t…

- **[2]** `#7338` pg-ts-controls[9] — achado por: bm25:4, vector:5, hybrid:3, hybrid_rerank:6, hybrid_rerank_lite:6
  > SELECT to_tsquery('''supernovae stars'' & !crab'); to_tsquery --------------- 'sn' & !'crab' Without quotes, to_tsquery will generate a syntax error for tokens that are not separated by an AND, OR, or FOLLOWED BY operator. plainto_tsquery([ config regconfig, ] querytext text) returns tsquery plainto_tsquery transforms the unformatted text querytext to a tsquery value. The text is parsed and normalized much as for to_…

- **[2]** `#7340` pg-ts-controls[11] — achado por: bm25:3, vector:2, hybrid:2, hybrid_rerank:2, hybrid_rerank_lite:2
  > Example: SELECT phraseto_tsquery('english', 'The Fat Rats'); phraseto_tsquery ------------------ 'fat' <-> 'rat' Like plainto_tsquery, the phraseto_tsquery function will not recognize tsquery operators, weight labels, or prefix-match labels in its input: SELECT phraseto_tsquery('english', 'The Fat & Rats:C'); phraseto_tsquery ----------------------------- 'fat' <-> 'rat' <-> 'c' websearch_to_tsquery([ config regconfi…

- **[2]** `#7341` pg-ts-controls[12] — achado por: bm25:2, vector:8, hybrid:4, hybrid_rerank:4, hybrid_rerank_lite:3
  > unquoted text: text not inside quote marks will be converted to terms separated by & operators, as if processed by plainto_tsquery. "quoted text": text inside quote marks will be converted to terms separated by <-> operators, as if processed by phraseto_tsquery. OR: the word “or” will be converted to the | operator. -: a dash will be converted to the ! operator. Other punctuation is ignored. So like plainto_tsquery a…

- **[1]** `#7318` pg-ts-intro[11] — achado por: bm25:7, vector:6, hybrid:6, hybrid_rerank:5, hybrid_rerank_lite:5
  > SELECT 'fat & cow'::tsquery @@ 'a fat cat sat on a mat and ate a fat rat'::tsvector; ?column? ---------- f As the above example suggests, a tsquery is not just raw text, any more than a tsvector is. A tsquery contains search terms, which must be already-normalized lexemes, and may combine multiple terms using AND, OR, NOT, and FOLLOWED BY operators. (For syntax details see Section 8.11.2.) There are functions to_tsqu…

- **[1]** `#7339` pg-ts-controls[10] — achado por: bm25:9, vector:3, hybrid:5, hybrid_rerank:10, hybrid_rerank_lite:8
  > SELECT plainto_tsquery('english', 'The Fat & Rats:C'); plainto_tsquery --------------------- 'fat' & 'rat' & 'c' Here, all the input punctuation was discarded. phraseto_tsquery([ config regconfig, ] querytext text) returns tsquery phraseto_tsquery behaves much like plainto_tsquery, except that it inserts the <-> (FOLLOWED BY) operator between surviving words instead of the & (AND) operator. Also, stop words are not s…

- **[1]** `#7342` pg-ts-controls[13] — achado por: bm25:5, hybrid:8, hybrid_rerank:7, hybrid_rerank_lite:9
  > SELECT websearch_to_tsquery('english', '"sad cat" or "fat rat"'); websearch_to_tsquery ----------------------------------- 'sad' <-> 'cat' | 'fat' <-> 'rat' (1 row) SELECT websearch_to_tsquery('english', 'signal -"segmentation fault"'); websearch_to_tsquery --------------------------------------- 'signal' & !( 'segment' <-> 'fault' ) (1 row) SELECT websearch_to_tsquery('english', '""" )( dummy \\ query <->'); websear…

## Q08 [lexical_exact] O que faz o parâmetro rescore na busca com quantização do Qdrant?

**Resposta de referência:** Rescoring reavalia os melhores resultados usando os vetores originais (não quantizados), recuperando a precisão perdida na compressão; melhora a qualidade mas pode deixar a busca mais lenta por ler os vetores originais. Em profundidades de bits menores o Qdrant faz rescore por padrão, e o parâmetro de busca rescore permite sobrescrever esse padrão por consulta.

Pool: 17 candidatos · relevantes: 8 (nota 2: 3) · _Weaviate rescoreLimit = outro banco: 0_

- **[2]** `#7443` qd-quantization[7] — achado por: vector:3, hybrid:5, hybrid_rerank:3, hybrid_rerank_lite:4
  > ### Distance Metric Support TurboQuant fully supports Cosine, Dot, and Euclidean (L2) distance with SIMD-accelerated scoring. Manhattan (L1) distance is supported but requires full vector reconstruction per comparison, making it significantly slower than the other metrics. Use Cosine, Dot, or Euclidean distance for best performance with TurboQuant. ### Rescoring Rescoring re-evaluates the top search results with the …

- **[2]** `#7474` qd-quantization[38] — achado por: bm25:1, vector:2, hybrid:1, hybrid_rerank:2, hybrid_rerank_lite:1
  > ignore - Toggle whether to ignore quantized vectors during the search process. By default, Qdrant will use quantized vectors if they are available. rescore - Qdrant can re-evaluate top-k search results using the original vectors. While this can improve search quality, it may decrease search speed, especially if the original vectors are stored on disk. In such cases, it is recommended to disable rescoring. By default,…

- **[2]** `#7478` qd-quantization[42] — achado por: bm25:4, vector:1, hybrid:2, hybrid_rerank:1, hybrid_rerank_lite:3
  > Enable rescoring: Qdrant can re-evaluate top-k search results using the original vectors. While this can improve search quality, it may decrease search speed, especially if the original vectors are stored on disk. In such cases, it is recommended to disable rescoring. By default, rescoring is only enabled for four quantization methods: binary quantization, TurboQuant 1 Bit, TurboQuant 1.5 Bit, and TurboQuant 2 Bit. O…

- **[1]** `#2198` qd-candidate-depth[14] — achado por: bm25:5, hybrid:8, hybrid_rerank_lite:8
  > ## When RAM Is the Constraint limit is a query-time budget. Lowering it cuts retrieval work and the candidates a later stage receives, and it leaves the collection’s disk and RAM footprint where it was. Quantization moves that footprint, so test it on your labels before lowering limit for memory reasons. TurboQuant in Qdrant compares the storage classes. Int8 scalar quantization stores a compressed copy at one-quarte…

- **[1]** `#2199` qd-candidate-depth[15] — achado por: bm25:6, vector:5, hybrid:3
  > 0.984 -0.0001 to +0.0000 rescore=True 0.997 to 1.000 -0.0001 to +0.0000 rescore=True, oversampling=4 0.998 to 1.000 +0.0000 to +0.0001 Quantization does reorder the candidate list: without rescoring, 1.6% of the dense prefetch’s top 10 moves, though almost none of that reached our fused results, because the default RRF fusion used ranks. rescore rescores the shortlist with the original vectors, oversampling fetches e…

- **[1]** `#7448` qd-quantization[12] — achado por: vector:9, hybrid_rerank:9
  > We recommend using binary quantization with rescoring enabled, because the binary pass alone loses accuracy that rescoring recovers. Keep in mind that if the original vectors are stored on disk, rescoring can significantly decrease search speed. Additionally, oversampling can be used to tune the tradeoff between search speed and search quality at query time.

- **[1]** `#7473` qd-quantization[37] — achado por: bm25:3, hybrid:7, hybrid_rerank:4, hybrid_rerank_lite:2
  > ### Searching with Quantization Once you have configured quantization for a collection, you don’t need to do anything extra to search with quantization. Qdrant will automatically use quantized vectors if they are available. However, there are a few options that you can use to control the search process: from qdrant_client import QdrantClient, models client = QdrantClient(url="http://localhost:6333") client.query_poin…

- **[1]** `#7481` qd-quantization[45] — achado por: bm25:2, hybrid:4, hybrid_rerank:6, hybrid_rerank_lite:5
  > . This shrinks the on-disk footprint further, but it can reduce recall and search quality. Weigh these trade-offs before you use turbo4 in your setup. The memory tier itself is set by the memory parameters alone, so you can use this mode without turbo4.In this scenario, the number of disk reads may play a significant role in the search speed. In a system with high disk latency, the re-scoring step may become a bottle…

## Q09 [lexical_exact] No OpenAI Agents SDK, para que serve o handoff_description de um agente?

**Resposta de referência:** Quando se passa um Agent diretamente em handoffs, o handoff_description (se definido) é anexado à descrição padrão da ferramenta de handoff, dando ao modelo uma dica de quando escolher aquele handoff sem precisar criar um objeto handoff() completo. Handoffs aparecem para o LLM como ferramentas (ex.: transfer_to_refund_agent).

Pool: 20 candidatos · relevantes: 2 (nota 2: 2) · _5338 (oa-agents, tabela de propriedades) define handoff_description; tool_description_override não é a mesma coisa: 0_

- **[2]** `#5338` oa-agents[2] — achado por: bm25:2, vector:6, hybrid:2, hybrid_rerank:2, hybrid_rerank_lite:1
  > ## Basic configuration The most common properties of an agent are: Property Required Description name yes Human-readable agent name. instructions no System prompt or dynamic instructions callback. Strongly recommended. See Dynamic instructions. prompt no OpenAI Responses API prompt configuration. Accepts a static prompt object or a function. See Prompt templates. handoff_description no Short description exposed when …

- **[2]** `#5481` oa-handoffs[1] — achado por: bm25:1, vector:1, hybrid:1, hybrid_rerank:1, hybrid_rerank_lite:2
  > ## Creating a handoff All agents have a handoffs param, which can either take an Agent directly, or a Handoff object that customizes the Handoff. If you pass plain Agent instances, their handoff_description (when set) is appended to the default tool description. Use it to hint when the model should pick that handoff without writing a full handoff() object. You can create a handoff using the handoff() function provide…

## Q10 [lexical_exact] No Ragas, qual a diferença entre as métricas ContextPrecision e ContextUtilization?

**Resposta de referência:** As duas avaliam se os contextos recuperados são úteis e bem ranqueados (média da precision@k), mas ContextPrecision compara cada contexto com uma resposta de referência, enquanto ContextUtilization compara com a resposta gerada — para quando não há referência.

Pool: 15 candidatos · relevantes: 6 (nota 2: 2) · _6851/6852 = versões legadas (sem/com reference) que mapeiam a diferença_

- **[2]** `#6846` rg-ctx-precision[2] — achado por: bm25:2, vector:3, hybrid:2, hybrid_rerank:1, hybrid_rerank_lite:7
  > ## Examples ### Context Precision The ContextPrecision metric evaluates whether retrieved contexts are useful for answering a question by comparing each context against a reference answer. Use this when you have a reference answer available. from openai import AsyncOpenAI from ragas.llms import llm_factory from ragas.metrics.collections import ContextPrecision # Setup LLM client = AsyncOpenAI() llm = llm_factory("gpt…

- **[2]** `#6848` rg-ctx-precision[4] — achado por: bm25:1, vector:9, hybrid:4, hybrid_rerank:2, hybrid_rerank_lite:2
  > ### Context Utilization The ContextUtilization metric evaluates whether retrieved contexts are useful by comparing each context against the generated response. Use this when you don't have a reference answer but have the response that was generated. from openai import AsyncOpenAI from ragas.llms import llm_factory from ragas.metrics.collections import ContextUtilization # Setup LLM client = AsyncOpenAI() llm = llm_fa…

- **[1]** `#6844` rg-ctx-precision[0] — achado por: bm25:9, vector:5, hybrid:6, hybrid_rerank:3, hybrid_rerank_lite:5
  > # Context Precision Context Precision is a metric that evaluates the retriever's ability to rank relevant chunks higher than irrelevant ones for a given query in the retrieved context. Specifically, it assesses the degree to which relevant chunks in the retrieved context are placed at the top of the ranking. It is calculated as the mean of the precision@k for each chunk in the context. Precision@k is the ratio of the…

- **[1]** `#6849` rg-ctx-precision[5] — achado por: bm25:3, hybrid_rerank:10, hybrid_rerank_lite:10
  > Output: Context Utilization Score: 0.9999999999 Note that even if an irrelevant chunk is present at the second position in the array, context precision remains the same. However, if this irrelevant chunk is placed at the first position, context precision reduces: result = await scorer.ascore( user_input="Where is the Eiffel Tower located?", response="The Eiffel Tower is located in Paris.", retrieved_contexts=[ "The B…

- **[1]** `#6851` rg-ctx-precision[7] — achado por: bm25:6, hybrid:8, hybrid_rerank:4, hybrid_rerank_lite:4
  > ### Context Precision without reference The LLMContextPrecisionWithoutReference metric can be used without the availability of a reference answer. To estimate if the retrieved contexts are relevant, this method uses the LLM to compare each chunk in retrieved_contexts with the response. #### Example from ragas import SingleTurnSample from ragas.metrics import LLMContextPrecisionWithoutReference context_precision = LLM…

- **[1]** `#6852` rg-ctx-precision[8] — achado por: bm25:7, vector:6, hybrid:5, hybrid_rerank:5, hybrid_rerank_lite:6
  > ### Context Precision with reference The LLMContextPrecisionWithReference metric can be used when you have both retrieved contexts and also a reference response associated with a user_input. To estimate if the retrieved contexts are relevant, this method uses the LLM to compare each chunk in retrieved_contexts with the reference. #### Example from ragas import SingleTurnSample from ragas.metrics import LLMContextPrec…

## Q11 [direct] Em que situações não vale a pena usar CQRS?

**Resposta de referência:** Quando o domínio ou as regras de negócio são simples, ou quando uma interface e um acesso a dados no estilo CRUD simples já bastam.

Pool: 17 candidatos · relevantes: 3 (nota 2: 1) · _só #4438 lista "not suitable"; 4433/4443 = complexidade (motivo de apoio)_

- **[2]** `#4438` az-cqrs[18] — achado por: vector:1, hybrid:6, hybrid_rerank:1, hybrid_rerank_lite:1
  > You need system integration: Systems that integrate with other subsystems, especially systems that use the Event Sourcing pattern, remain available even if a subsystem temporarily fails. CQRS isolates failures, which prevents a single component from affecting the entire system. This pattern might not be suitable when: The domain or the business rules are simple. A simple CRUD-style user interface and data access oper…

- **[1]** `#4433` az-cqrs[13] — achado por: bm25:5, vector:4, hybrid:2, hybrid_rerank:7, hybrid_rerank_lite:2
  > ## Problems and considerations Consider the following points as you decide how to implement this pattern: Increased complexity. The core concept of CQRS is straightforward, but it can introduce significant complexity into the application design, specifically when combined with the Event Sourcing pattern. Messaging challenges. Messaging isn't a requirement for CQRS, but you often use it to process commands and publish…

- **[1]** `#4443` az-cqrs[23] — achado por: bm25:3, vector:9, hybrid:4
  > ### Considerations for how to combine the Event Sourcing and CQRS patterns Before you combine the CQRS pattern with the Event Sourcing pattern, evaluate the following considerations: Eventual consistency: Because the write and read data stores are separate, updates to the read data store might lag behind event generation. This delay results in eventual consistency. Increased complexity: Combining the CQRS pattern wit…

## Q12 [direct] Quais são as duas formas de implementar uma saga e como elas diferem?

**Resposta de referência:** Coreografia e orquestração. Na coreografia os serviços trocam eventos sem controlador central: cada transação local publica eventos de domínio que disparam transações em outros serviços. Na orquestração um orquestrador central diz aos participantes quais transações locais executar e trata falhas com transações de compensação.

Pool: 16 candidatos · relevantes: 2 (nota 2: 2) · _coreografia (#4568) + orquestração (#4569)_

- **[2]** `#4568` az-saga[6] — achado por: bm25:5, vector:1, hybrid:1, hybrid_rerank:1, hybrid_rerank_lite:1
  > ### Saga implementation approaches The two typical saga implementation approaches are choreography and orchestration. Each approach has its own set of challenges and technologies to coordinate the workflow. #### Choreography In the choreography approach, services exchange events without a centralized controller. With choreography, each local transaction publishes domain events that trigger local transactions in other…

- **[2]** `#4569` az-saga[7] — achado por: bm25:7, vector:4, hybrid:5, hybrid_rerank:3
  > There's a risk of cyclic dependency between saga participants because they have to consume each other's commands. Doesn't introduce a single point of failure because the responsibilities are distributed across the saga participants. Integration testing is difficult because all services must run to simulate a transaction. #### Orchestration In orchestration, a centralized controller, or orchestrator, handles all the t…

## Q13 [direct] Que problema o padrão Strangler Fig resolve numa migração de sistema legado?

**Resposta de referência:** Substituir um sistema legado complexo de uma vez é difícil; o padrão migra de forma incremental, trocando funcionalidades específicas por novos serviços enquanto o sistema antigo atende o que ainda não foi migrado (normalmente atrás de uma fachada/proxy que roteia as requisições), até o novo sistema cobrir tudo e o antigo poder ser desligado.

Pool: 13 candidatos · relevantes: 5 (nota 2: 3) · _#7565 (Context and problem) não foi achado por NENHUMA estratégia_

- **[2]** `#7564` az-strangler-fig[0] — achado por: bm25:3, vector:3, hybrid:1, hybrid_rerank:3, hybrid_rerank_lite:1
  > # Strangler Fig pattern Incrementally migrate a legacy system by gradually replacing specific pieces of functionality with new applications and services. As you replace features from the legacy system, the new system eventually comprises all of the old system's features. This approach suppresses the old system so that you can decommission it.

- **[2]** `#7565` az-strangler-fig[1] — achado por: **nenhuma estratégia (só semente)**
  > ## Context and problem As systems age, the development tools, hosting technology, and system architectures that they're built on can become obsolete. As new features and functionality are added, these applications become more complex, which can make them harder to maintain or extend. It's difficult to replace an entire complex system. Instead, you can migrate to a new system gradually and use the old system for unmig…

- **[2]** `#7569` az-strangler-fig[5] — achado por: bm25:9, vector:2, hybrid:5, hybrid_rerank:1, hybrid_rerank_lite:2
  > The Strangler Fig pattern provides a controlled and phased approach to modernization. It allows the existing application to continue functioning during the modernization effort. A faÃ§ade (proxy) intercepts requests that go to the back-end legacy system. The faÃ§ade routes these requests either to the legacy application or to the new services. This pattern reduces risks in migration by enabling your teams to move for…

- **[1]** `#7567` az-strangler-fig[3] — achado por: bm25:1, vector:6, hybrid:2, hybrid_rerank:6, hybrid_rerank_lite:7
  > Four diagrams that show the four phases of the Strangler Fig pattern. In the first diagram, a Strangler Fig faÃ§ade routes client requests between the legacy system and the new system. The client app sends requests through the Strangler Fig faÃ§ade, which routes some requests to the legacy system and other requests to the new system. In the second diagram, incremental decomposition shifts functionality from the legac…

- **[1]** `#7570` az-strangler-fig[6] — achado por: vector:4, hybrid:8, hybrid_rerank:2, hybrid_rerank_lite:3
  > The Strangler Fig pattern begins by introducing a faÃ§ade (proxy) between the client app, the legacy system, and the new system. The faÃ§ade acts as an intermediary. It allows the client app to interact with the legacy system and the new system. Initially, the faÃ§ade routes most requests to the legacy system. As the migration progresses, the faÃ§ade incrementally shifts requests from the legacy system to the new sys…

## Q14 [direct] Como funciona a troca de mensagens no transporte stdio do MCP e para que o servidor pode usar o stderr?

**Resposta de referência:** O cliente inicia o servidor como subprocesso e as mensagens JSON-RPC trafegam por stdin/stdout, uma por linha (delimitadas por quebra de linha, sem quebras internas). O servidor pode escrever no stderr para logs (informativos, debug, erro) e o cliente não deve assumir que saída no stderr indica erro.

Pool: 18 candidatos · relevantes: 6 (nota 2: 1) · _6964/3090 = "log to stderr" (substitui Logging)_

- **[2]** `#2572` mcp-stdio[0] — achado por: bm25:1, vector:1, hybrid:1, hybrid_rerank:1, hybrid_rerank_lite:1
  > Transports # stdio In the stdio transport, the client launches the MCP server as a subprocess. The two ends communicate over the subprocess’s standard streams: The server reads JSON-RPC messages from stdin and writes JSON-RPC messages to stdout. Each message is a single JSON-RPC request, notification, or response. Messages are delimited by newlines, and MUST NOT contain embedded newlines. The server MAY write UTF-8 s…

- **[1]** `#2573` mcp-stdio[1] — achado por: vector:6, hybrid:6, hybrid_rerank:3, hybrid_rerank_lite:4
  > The client MUST NOT write anything to the server’s stdin that is not a valid MCP message. Standard streams are the canonical channel, but nothing in this binding depends on them except the process lifecycle. The wire format (one newline-delimited JSON-RPC message per line over a reliable bidirectional byte stream) works unchanged over Unix domain sockets, TCP connections, or any similar channel. Custom transports bui…

- **[1]** `#2576` mcp-stdio[4] — achado por: hybrid_rerank_lite:6
  > ## Request Metadata All request metadata for the stdio transport is carried inline in the JSON-RPC message body. The protocol version, per-request capabilities, and optional client identity live in _meta.io.modelcontextprotocol/*; the method name and arguments live where JSON-RPC puts them. There is no header layer. ## Cancellation To cancel an in-flight request, the client MUST send a notifications/cancelled notific…

- **[1]** `#3090` mcp-changelog[11] — achado por: bm25:10
  > ## Deprecated Features listed here remain part of the specification but are scheduled for removal under the feature lifecycle and deprecation policy. New implementations should not adopt them. The deprecated features registry tracks every feature currently in the Deprecated state. Deprecate the Roots, Sampling, and Logging features (SEP-2577). These features remain fully functional during the deprecation window but n…

- **[1]** `#6958` mcp-architecture[7] — achado por: vector:2, hybrid:7, hybrid_rerank:2, hybrid_rerank_lite:3
  > Stdio transport: Uses standard input/output streams for direct process communication between local processes on the same machine, providing optimal performance with no network overhead. Streamable HTTP transport: Uses HTTP POST for client-to-server messages with optional Server-Sent Events for streaming capabilities. This transport enables remote server communication and supports standard HTTP authentication methods …

- **[1]** `#6964` mcp-architecture[13] — achado por: bm25:4, hybrid:10, hybrid_rerank:4, hybrid_rerank_lite:2
  > Sampling: Integrate directly with LLM provider APIs. The protocol does not define a replacement for requesting completions through the client. Logging: Log to stderr for stdio servers, or use OpenTelemetry. Besides server and client primitives, the protocol supports optional extensions that build on the core protocol. For example, the Tasks extension lets servers return a durable handle for long-running requests, so …

## Q15 [direct] Como faço o grafo parar no meio da execução para esperar a aprovação de uma pessoa antes de continuar?

**Resposta de referência:** Com interrupts: chamando interrupt() no ponto desejado (payload serializável em JSON), o LangGraph salva o estado do grafo na camada de persistência (exige checkpointer e thread_id) e espera indefinidamente; a execução é retomada enviando a resposta humana com Command(resume=...).

Pool: 15 candidatos · relevantes: 11 (nota 2: 3) · _OpenAI Agents SDK HITL e middleware LangChain = outra API: 0_

- **[2]** `#6427` lg-interrupts[0] — achado por: vector:8, hybrid:8, hybrid_rerank:2, hybrid_rerank_lite:1
  > # Interrupts Interrupts allow you to pause graph execution at specific points and wait for external input before continuing. This enables human-in-the-loop patterns where you need external input to proceed. When an interrupt is triggered, LangGraph saves the graph state using its persistence layer and waits indefinitely until you resume execution. Interrupts work by calling the interrupt() function at any point in yo…

- **[2]** `#6429` lg-interrupts[2] — achado por: vector:1, hybrid:1, hybrid_rerank:1, hybrid_rerank_lite:2
  > ## Pause using interrupt The interrupt function pauses graph execution and returns a value to the caller. When you call interrupt within a node, LangGraph saves the current graph state and waits for you to resume execution with input. To use interrupt, you need: A checkpointer to persist the graph state (use a durable checkpointer in production) A thread ID in your config so the runtime knows which state to resume fr…

- **[2]** `#6445` lg-interrupts[18] — achado por: vector:2, hybrid:2, hybrid_rerank:7, hybrid_rerank_lite:4
  > ### Approve or reject One of the most common uses of interrupts is to pause before a critical action and ask for approval. For example, you might want to ask a human to approve an API call, a database change, or any other important decision. from typing import Literal from langgraph.types import interrupt, Command def approval_node(state: State) -> Command[Literal["proceed", "cancel"]]: # Pause execution; payload sho…

- **[1]** `#6446` lg-interrupts[19] — achado por: vector:5, hybrid:5, hybrid_rerank:5
  > When you resume the graph, pass True to approve or False to reject: # To approve graph.stream_events(Command(resume=True), config=config, version="v3").output # To reject graph.stream_events(Command(resume=False), config=config, version="v3").output Full example from typing import Literal, Optional, TypedDict from langgraph.checkpoint.memory import InMemorySaver from langgraph.graph import END, START, StateGraph from…

- **[1]** `#6448` lg-interrupts[21] — achado por: hybrid_rerank:10
  > # Use a more durable checkpointer in production checkpointer = InMemorySaver() graph = builder.compile(checkpointer=checkpointer) config = {"configurable": {"thread_id": "approval-123"}} initial = graph.stream_events( {"action_details": "Transfer $500", "status": "pending"}, config=config, version="v3", ) _ = initial.output # drive the stream to completion print(initial.interrupts) # -> (Interrupt(value={'question': …

- **[1]** `#6451` lg-interrupts[24] — achado por: vector:10, hybrid:10
  > checkpointer = MemorySaver() graph = builder.compile(checkpointer=checkpointer) config = {"configurable": {"thread_id": "review-42"}} initial = graph.stream_events( {"generated_text": "Initial draft"}, config=config, version="v3" ) _ = initial.output # drive the stream to completion print(initial.interrupts) # -> (Interrupt(value={'instruction': ..., 'content': ...}),) # Resume with the edited text from the reviewer …

- **[1]** `#6452` lg-interrupts[25] — achado por: hybrid_rerank_lite:7
  > ### Interrupts in tools You can also place interrupts directly inside tool functions. This makes the tool itself pause for approval whenever it’s called, and allows for human review and editing of the tool call before it is executed. First, define a tool that uses interrupt: from langchain.tools import tool from langgraph.types import interrupt @tool def send_email(to: str, subject: str, body: str): """Send an email …

- **[1]** `#6453` lg-interrupts[26] — achado por: hybrid_rerank:4, hybrid_rerank_lite:10
  > if response.get("action") == "approve": # Resume value can override inputs before executing final_to = response.get("to", to) final_subject = response.get("subject", subject) final_body = response.get("body", body) return f"Email sent to {final_to} with subject '{final_subject}'" return "Email cancelled by user" This approach is useful when you want the approval logic to live with the tool itself, making it reusable …

- **[1]** `#6480` lg-interrupts[53] — achado por: vector:7, hybrid:7, hybrid_rerank_lite:5
  > ## Debugging with interrupts To debug and test a graph, you can use static interrupts as breakpoints to step through the graph execution one node at a time. Static interrupts are triggered at defined points either before or after a node executes. You can set these by specifying interrupt_before and interrupt_after when compiling the graph. Static interrupts are not recommended for human-in-the-loop workflows. Use the…

- **[1]** `#6481` lg-interrupts[54] — achado por: hybrid_rerank_lite:6
  > # Resume the graph graph.invoke(None, config=config) The breakpoints are set during compile time. interrupt_before specifies the nodes where execution should pause before the node is executed. interrupt_after specifies the nodes where execution should pause after the node is executed. A checkpointer is required to enable breakpoints. The graph is run until the first breakpoint is hit. The graph is resumed by passing …

- **[1]** `#6640` lg-subgraphs[20] — achado por: hybrid_rerank:3, hybrid_rerank_lite:3
  > Interrupts Multi-turn Multiple subgraph calls Each invocation can use interrupt() to pause and resume. Add interrupt() to a tool function to require user approval before proceeding: @tool def fruit_info(fruit_name: str) -> str: """Look up fruit info.""" interrupt("continue?") return f"Info about {fruit_name}" from langgraph.types import Command config = {"configurable": {"thread_id": "1"}} # Stream events - the subag…

## Q16 [direct] O que a métrica de fidelidade (faithfulness) do Ragas mede e como o score é calculado?

**Resposta de referência:** Mede se a resposta é factualmente consistente com o contexto recuperado: identifica as afirmações (claims) da resposta, verifica se cada uma pode ser inferida do contexto e calcula claims suportadas / total de claims (0 a 1).

Pool: 18 candidatos · relevantes: 5 (nota 2: 1) · _2050/2051 (qd-pipeline-quality) definem faithfulness fora do doc esperado_

- **[2]** `#6858` rg-faithfulness[0] — achado por: bm25:2, vector:1, hybrid:1, hybrid_rerank:1, hybrid_rerank_lite:1
  > # Faithfulness ## Faithfulness The Faithfulness metric measures how factually consistent a response is with the retrieved context. It ranges from 0 to 1, with higher scores indicating better consistency. A response is considered faithful if all its claims can be supported by the retrieved context. To calculate this: 1. Identify all the claims in the response. 2. Check each claim to see if it can be inferred from the …

- **[1]** `#2050` qd-pipeline-quality[2] — achado por: vector:2, hybrid:8, hybrid_rerank:2, hybrid_rerank_lite:10
  > ## Choose Metrics for Your Question Use recall@10 to measure retrieval coverage and Ragas metrics to assess the answer and retrieved context. Follow the companion notebook’s pinned dependencies and scoring calls to reproduce its results. Metric What it measures Reference data recall@10 The share of labeled relevant passages retrieved in the first 10 results. Passage relevance labels. context_precision Whether passage…

- **[1]** `#2051` qd-pipeline-quality[3] — achado por: bm25:6, hybrid:7
  > No reference answer or relevance labels. FactualCorrectness Whether the answer agrees with the reference answer. Reference answers. Faithfulness measures support, rather than factual correctness or completeness. An answer can repeat an error in a source faithfully, or omit important information. Use correctness checks and human review for the failures your application must catch. Score reference-based metrics only on…

- **[1]** `#6859` rg-faithfulness[1] — achado por: bm25:1, vector:9, hybrid:2, hybrid_rerank:4, hybrid_rerank_lite:4
  > ### Example from openai import AsyncOpenAI from ragas.llms import llm_factory from ragas.metrics.collections import Faithfulness # Setup LLM client = AsyncOpenAI() llm = llm_factory("gpt-4o-mini", client=client) # Create metric scorer = Faithfulness(llm=llm) # Evaluate result = await scorer.ascore( user_input="When was the first super bowl?", response="The first superbowl was held on Jan 15, 1967", retrieved_contexts…

- **[1]** `#6864` rg-faithfulness[6] — achado por: bm25:3, vector:10, hybrid:3, hybrid_rerank:7, hybrid_rerank_lite:6
  > ### Faithfulness with HHEM-2.1-Open Vectara's HHEM-2.1-Open is a classifier model (T5) that is trained to detect hallucinations from LLM generated text. This model can be used in the second step of calculating faithfulness, i.e. when claims are cross-checked with the given context to determine if it can be inferred from the context. The model is free, small, and open-source, making it very efficient in production use…

## Q17 [direct] Na busca híbrida do Weaviate, como se controla o peso entre a busca por palavra-chave e a vetorial?

**Resposta de referência:** Pelo parâmetro alpha, de 0 a 1: 0 = só palavra-chave (BM25), abaixo de 0,5 mais peso para palavra-chave, 0,5 = pesos iguais, acima de 0,5 mais peso para o vetor, 1 = só vetorial. O padrão é 0,75.

Pool: 25 candidatos · relevantes: 4 (nota 2: 2) · _#4246 (alpha) é semente que NENHUMA estratégia achou; #4247 só pelos híbridos_

- **[2]** `#4246` wv-hybrid-concept[7] — achado por: **nenhuma estratégia (só semente)**
  > ### Alpha parameter The alpha value determines the weight of the vector search results in the final hybrid search results. The alpha value can range from 0 to 1: alpha = 0: Keyword search only alpha < 0.5: More weight to keyword search alpha = 0.5: Equal weight to both searches alpha > 0.5: More weight to vector search (0.75 is the default) alpha = 1: Vector search only Lower alpha towards 0 to give the keyword compo…

- **[2]** `#4247` wv-hybrid-concept[8] — achado por: hybrid:10, hybrid_rerank:2, hybrid_rerank_lite:3
  > alpha = 1: Vector search only Lower alpha towards 0 to give the keyword component more influence. Set alpha explicitly 0.75 is the server default. It applies only when a request reaches Weaviate with no alpha value, which is the case for GraphQL, and over gRPC from Weaviate v1.36.7 and later, which added the ability for a client to leave alpha unset.Client libraries do not all leave alpha unset. Depending on your cli…

- **[1]** `#4240` wv-hybrid-concept[1] — achado por: vector:1, hybrid:4, hybrid_rerank:1, hybrid_rerank_lite:1
  > ## How hybrid search works In Weaviate, a hybrid search performs the following steps: Executes both searches in parallel: Vector search to find semantically similar content BM25 search to find keyword matches Combines the normalized scores using a fusion method Returns results ranked by the combined scores

- **[1]** `#4241` wv-hybrid-concept[2] — achado por: vector:2
  > ### Fusion strategies Weaviate supports two strategies (relativeScoreFusion and rankedFusion) for combining vector and keyword search scores: With relativeScoreFusion (default from v1.24), each object is scored by normalizing the metrics output by the vector search and keyword search respectively. The highest value becomes 1, the lowest value becomes 0, and others end up in between according to this scale. The total …

## Q18 [direct] O que o 12-factor agents quer dizer com ser dono da própria janela de contexto?

**Resposta de referência:** Que você não precisa usar o formato padrão de mensagens: em qualquer momento a entrada do LLM é 'eis o que aconteceu até agora, qual o próximo passo', e tudo é engenharia de contexto — LLMs são funções sem estado, então controlar exatamente o que entra (prompt, instruções, documentos, histórico, erros, formato) é o que produz as melhores saídas.

Pool: 18 candidatos · relevantes: 3 (nota 2: 1) · _ATENÇÃO: f12-context-window[1..10] não entraram no pool (só [0] e [11]) — limitação do pooling_

- **[2]** `#5808` f12-context-window[0] — achado por: vector:6, hybrid:9, hybrid_rerank:7, hybrid_rerank_lite:6
  > ### 3. Own your context window You don't necessarily need to use standard message-based formats for conveying context to an LLM. At any given point, your input to an LLM in an agent is "here's what's happened so far, what's the next step" Everything is context engineering. LLMs are stateless functions that turn inputs into outputs. To get the best outputs, you need to give them the best inputs. Creating great context…

- **[1]** `#5819` f12-context-window[11] — achado por: bm25:1, vector:1, hybrid:1, hybrid_rerank:2, hybrid_rerank_lite:4
  > ### Don't take it from me About 2 months after 12-factor agents was published, context engineering started to become a pretty popular term. There's also a quite good Context Engineering Cheat Sheet from @lenadroid from July 2025. Recurring theme here: I don't know what's the best approach, but I know you want the flexibility to be able to try EVERYTHING. ← Own Your Prompts | Tools Are Structured Outputs →

- **[1]** `#5838` f12-compact-errors[3] — achado por: bm25:2, vector:3, hybrid:2, hybrid_rerank:3, hybrid_rerank_lite:1
  > factor-9-errors-crop.mp4 [GIF Version](https://github.com/humanlayer/12-factor-agents/blob/main/img/195-factor-09-errors.gif) Benefits: Self-Healing: The LLM can read the error message and figure out what to change in a subsequent tool call Durable: The agent can continue to run even if one tool call fails I'm sure you will find that if you do this TOO much, your agent will start to spin out and might repeat the same…

## Q19 [direct] Como saber se vale a pena colocar um reranker no meu pipeline de busca?

**Resposta de referência:** Medindo o ganho possível antes: reordenar idealmente os candidatos que o pipeline já recupera e comparar com o resultado atual (ex.: nDCG@10). A diferença é tudo o que um estágio de ranking melhor pode recuperar; uma diferença grande indica que vale investir no reranker. Cross-encoders leem pergunta e candidato juntos, mas custam uma passada por candidato, por isso ficam no estágio de reranking.

Pool: 24 candidatos · relevantes: 6 (nota 2: 3) · _2201 (qd-candidate-depth) = "gap grande -> teste reranker"_

- **[2]** `#2201` qd-candidate-depth[17] — achado por: bm25:5, hybrid:3, hybrid_rerank:3, hybrid_rerank_lite:4
  > ## What to Tune Next The gap between the best possible score and the current score tells you whether the next experiment should focus on ranking or retrieval. A large gap means relevant candidates are present but not ranked highly enough. In hybrid search, test fusion settings; in any pipeline with a downstream stage, test whether a reranker can recover the gap. A small gap means ranking is already close to the best …

- **[2]** `#4058` qd-reranker-worth[0] — achado por: bm25:3, vector:3, hybrid:2, hybrid_rerank:2, hybrid_rerank_lite:2
  > # When Is a Reranker Worth It? Before you tune a reranker, use the pre-tuning checks to verify index state and set a labeled baseline. Your candidate list can already contain documents your ranking never shows. Score those candidates as if they were perfectly ordered, then compare that with the score your pipeline returns today. The gap between the two is everything a better ranking stage could recover, so measure it…

- **[2]** `#4063` qd-reranker-worth[5] — achado por: vector:5, hybrid:4, hybrid_rerank:7, hybrid_rerank_lite:5
  > ## Test a Reranker in Three Steps Establish the baseline the reranker has to beat: tuned fusion if you run hybrid search, your current ranking if you run dense-only or sparse-only. Confirm the documents your labels mark relevant reach the candidate list. A reranker only reorders what it receives; missing documents are a candidate depth or retrieval problem. Rerank 10 candidates with the model you would actually serve…

- **[1]** `#2123` qd-rerank-semantic[33] — achado por: vector:4
  > ## Conclusion Reranking is a powerful way to boost the relevance and precision of search results in RAG systems. It comes with a trade-off: every query makes an extra call to the reranker, which adds latency and, with a hosted model like Cohere Rerank, usage-based costs. This guide demonstrated how reranking enhances precision, delivering sharper, context-rich results. Now you’re equipped to create search systems tha…

- **[1]** `#4061` qd-reranker-worth[3] — achado por: bm25:2, vector:1, hybrid:1, hybrid_rerank:1, hybrid_rerank_lite:1
  > Agent Prompt Decide whether to rerank Help me decide whether a reranker is worth adding to my search. First, read https://skills.qdrant.tech/qdrant-search-quality/search-strategies/SKILL.md and https://skills.qdrant.tech/qdrant-search-quality/search-strategies/relevance-feedback/SKILL.md. Ask me how I currently rank results, which queries I have relevance labels for, and what my latency budget is. Wait until I provid…

- **[1]** `#4076` qd-reranker-worth[18] — achado por: hybrid_rerank_lite:10
  > jina-reranker-v2-base-multilingual 0.571635 0.457996 DBPedia-entity 200 0.114618 jina-reranker-v2-base-multilingual 0.572614 0.457996 Step 1 confirmed that your relevant documents reach the candidate list. Run that same check at each count you are considering, before you run the reranker at any of them. The share of queries whose relevant documents are already in the candidate list limits how much increasing the coun…

## Q20 [direct] O que são guardrails de entrada e de saída no OpenAI Agents SDK e o que acontece quando um deles é acionado?

**Resposta de referência:** Guardrails de entrada rodam sobre a entrada inicial do usuário (só no primeiro agente da cadeia) e os de saída sobre a resposta final (só no agente que a produz). Se o tripwire é acionado, é lançada uma exceção (ex.: InputGuardrailTripwireTriggered). Podem rodar em paralelo ao agente (menor latência) ou em modo bloqueante, que impede o agente de executar e gastar tokens.

Pool: 20 candidatos · relevantes: 7 (nota 2: 4) · _7659 (oa-running) define as exceções TripwireTriggered; LangChain guardrails: 0_

- **[2]** `#5522` oa-guardrails[0] — achado por: vector:3, hybrid_rerank:10
  > # Guardrails Guardrails enable you to do checks and validations of user input and agent output. For example, imagine you have an agent that uses a very smart (and hence slow/expensive) model to help with customer requests. You wouldn't want malicious users to ask the model to help them with their math homework. So, you can run a guardrail with a fast/cheap model. If the guardrail detects malicious usage, it can immed…

- **[2]** `#5524` oa-guardrails[2] — achado por: bm25:8, vector:2, hybrid:2, hybrid_rerank:5, hybrid_rerank_lite:1
  > ## Input guardrails A guardrail can call an external classifier directly; it does not need to run another agent. For a native OpenAI Decisions client example, see Decisions API. Input guardrails run in 3 steps: First, the guardrail receives the same input passed to the agent. Next, the guardrail function runs to produce a GuardrailFunctionOutput, which is then wrapped in an InputGuardrailResult Finally, we check if .…

- **[2]** `#5527` oa-guardrails[5] — achado por: vector:5, hybrid:7
  > ## Output guardrails Output guardrails run in 3 steps: First, the guardrail receives the output produced by the agent. Next, the guardrail function runs to produce a GuardrailFunctionOutput, which is then wrapped in an OutputGuardrailResult Finally, we check if .tripwire_triggered is true. If true, an OutputGuardrailTripwireTriggered exception is raised, so you can appropriately respond to the user or handle the exce…

- **[2]** `#7659` oa-running[45] — achado por: vector:10, hybrid:5, hybrid_rerank:3, hybrid_rerank_lite:4
  > UserError: This exception is raised when you (the person writing code using the SDK) make an error while using the SDK. This typically results from incorrect code implementation, invalid configuration, or misuse of the SDK's API. InputGuardrailTripwireTriggered, OutputGuardrailTripwireTriggered: InputGuardrailTripwireTriggered is raised when an input guardrail's conditions are met, and OutputGuardrailTripwireTriggere…

- **[1]** `#5352` oa-agents[16] — achado por: vector:4, hybrid_rerank:6, hybrid_rerank_lite:9
  > ## Guardrails Guardrails allow you to run checks/validations on user input in parallel to the agent running, and on the agent's output once it is produced. For example, you could screen the user's input and agent's output for relevance. Read more in the guardrails documentation.

- **[1]** `#5523` oa-guardrails[1] — achado por: vector:6, hybrid:6, hybrid_rerank:4, hybrid_rerank_lite:5
  > ## Workflow boundaries Guardrails are attached to agents and tools, but they do not all run at the same points in a workflow: Input guardrails run only for the first agent in the chain. Output guardrails run only for the agent that produces the final output. Tool guardrails run on every guarded function-tool invocation, including local MCP tools when their server configures guardrails, with input guardrails before ex…

- **[1]** `#5525` oa-guardrails[3] — achado por: hybrid:9, hybrid_rerank:9, hybrid_rerank_lite:8
  > Note Input guardrails are intended to run on user input, so an agent's guardrails only run if the agent is the first agent. You might wonder, why is the guardrails property on the agent instead of passed to Runner.run? It's because guardrails tend to be related to the actual Agent - you'd run different guardrails for different agents, so colocating the code is useful for readability.

## Q21 [relational] Qual a diferença entre os padrões Retry e Circuit Breaker e como dá para usá-los juntos?

**Resposta de referência:** O Retry repete uma operação esperando que ela acabe dando certo (falhas transitórias); o Circuit Breaker impede a aplicação de executar uma operação que provavelmente vai falhar. Podem ser combinados chamando a operação via Retry através de um circuit breaker, e o Retry deve parar de tentar quando o circuit breaker indicar que a falha não é transitória.

Pool: 16 candidatos · relevantes: 8 (nota 2: 2) · _7533 tem tudo (diferença + combinar); 4736 "combining" do lado do Retry_

- **[2]** `#4736` az-retry[18] — achado por: bm25:2, vector:2, hybrid:2, hybrid_rerank:3, hybrid_rerank_lite:4
  > ## Related resources For most Azure services, the client SDKs include built-in retry logic. Circuit Breaker pattern. If a failure is expected to be more long lasting, it might be more appropriate to implement the Circuit Breaker pattern. Combining the Retry and Circuit Breaker patterns provides a comprehensive approach to handling faults.

- **[2]** `#7533` az-circuit-breaker[4] — achado por: bm25:1, vector:1, hybrid:1, hybrid_rerank:1, hybrid_rerank_lite:1
  > Note The Circuit Breaker pattern serves a different purpose than the Retry pattern. The Retry pattern enables an application to retry an operation with the expectation that it eventually succeeds. The Circuit Breaker pattern prevents an application from performing an operation that's likely to fail. An application can combine these two patterns by using the Retry pattern to invoke an operation through a circuit break…

- **[1]** `#4728` az-retry[10] — achado por: hybrid:8, hybrid_rerank:6, hybrid_rerank_lite:7
  > An aggressive retry policy with minimal delay between attempts, and a large number of retries, could further degrade a busy service that's running close to or at capacity. This retry policy could also affect the responsiveness of the application if it's continually trying to perform a failing operation. If a request still fails after a significant number of retries, it's better for the application to prevent further …

- **[1]** `#4732` az-retry[14] — achado por: hybrid_rerank:10
  > Log all connectivity failures that cause a retry so that underlying problems with the application, services, or resources can be identified. Investigate the faults that are most likely to occur for a service or a resource to discover if they're likely to be long lasting or terminal. If they are, it's better to handle the fault as an exception. The application can report or log the exception, and then try to continue …

- **[1]** `#7529` az-circuit-breaker[0] — achado por: vector:5, hybrid:9, hybrid_rerank:4, hybrid_rerank_lite:5
  > # Circuit Breaker pattern Temporarily block access to a remote service or resource after failures reach a threshold, instead of repeatedly retrying an operation that's likely to fail. This approach handles faults that take varying amounts of time to recover from, lets the failing service recover, and improves the stability and resiliency of an application.

- **[1]** `#7532` az-circuit-breaker[3] — achado por: bm25:9, vector:8, hybrid:7, hybrid_rerank:9, hybrid_rerank_lite:8
  > ## Solution The Circuit Breaker pattern helps prevent an application from repeatedly trying to run an operation that's likely to fail. This pattern enables the application to continue running without waiting for the fault to be fixed or wasting CPU cycles on determining that the fault is persistent. The Circuit Breaker pattern also enables an application to detect when the fault is resolved. If the fault is resolved,…

- **[1]** `#7549` az-circuit-breaker[20] — achado por: bm25:3, vector:4, hybrid:3, hybrid_rerank:5, hybrid_rerank_lite:10
  > You need to use it as a substitute for handling exceptions in the business logic of your applications. Well-known retry algorithms are sufficient and your dependencies are designed to handle retry mechanisms. In this scenario, a circuit breaker in your application might add unnecessary complexity to your system. Waiting for a circuit breaker to reset might introduce unacceptable delays. You have a message-driven or e…

- **[1]** `#7563` az-circuit-breaker[34] — achado por: bm25:7, vector:3, hybrid:4, hybrid_rerank:2, hybrid_rerank_lite:3
  > ## Related resources The Retry pattern describes how an application can handle anticipated temporary failures when it tries to connect to a service or network resource by transparently retrying an operation that previously failed. The Health Endpoint Monitoring pattern describes how a circuit breaker can test the health of a service by sending a request to an endpoint that the service exposes. The service should retu…

## Q22 [relational] Qual a diferença entre checkpointer e store no LangGraph e quando usar cada um?

**Resposta de referência:** O checkpointer salva o estado completo do grafo por thread (memória de curto prazo de uma conversa: retomar, time travel, interrupts). A store guarda dados chave-valor arbitrários acessíveis de qualquer thread (memória de longo prazo: preferências do usuário, fatos que devem sobreviver além de uma conversa). Eles se complementam.

Pool: 19 candidatos · relevantes: 7 (nota 2: 4) · _#16 = tabela "Checkpointer vs. store"_

- **[2]** `#13` lg-persistence[0] — achado por: vector:4, hybrid:9, hybrid_rerank:4, hybrid_rerank_lite:3
  > # Persistence LangGraph’s persistence layer gives agents short-term memory through checkpointers and long-term memory through stores. Persistence lets LangGraph applications keep useful information beyond a single graph run. It matters when an agent needs to continue a conversation, resume after an interruption, recover from a failure, or remember information across interactions. LangGraph provides two complementary …

- **[2]** `#16` lg-persistence[3] — achado por: vector:6, hybrid_rerank:5, hybrid_rerank_lite:7
  > ## Checkpointer vs. store Checkpointer Store Persists Graph state snapshots Application-defined key-value data Scope A single thread Across threads Memory type Short-term, thread-scoped memory Long-term, cross-thread memory Use for Conversation continuity, human-in-the-loop, time travel, and fault tolerance User preferences, facts, and shared knowledge Access pattern Pass a thread_id in graph config Read and write it…

- **[2]** `#6405` lg-stores[0] — achado por: bm25:7, vector:2, hybrid:3, hybrid_rerank:2, hybrid_rerank_lite:2
  > # Stores LangGraph stores provide cross-thread long-term memory, complementing per-thread checkpointer persistence. Stores let agents persist information across threads, including user preferences, accumulated knowledge, and facts that should survive beyond a single conversation. Unlike checkpointers, which save the full graph state scoped to one thread, stores hold arbitrary key-value data accessible from any thread…

- **[2]** `#6414` lg-stores[9] — achado por: bm25:1, vector:1, hybrid:1, hybrid_rerank:1, hybrid_rerank_lite:1
  > ## Using in LangGraph The store works hand-in-hand with the checkpointer: the checkpointer saves state to threads, as discussed above, and the store allows you to store arbitrary information for access across threads. Compile the graph with both the checkpointer and the store as follows. from dataclasses import dataclass from langgraph.checkpoint.memory import InMemorySaver @dataclass class Context: user_id: str # We…

- **[1]** `#14` lg-persistence[1] — achado por: vector:8
  > Most applications can use both: a checkpointer tracks the current thread, and a store tracks durable information across threads.

- **[1]** `#15` lg-persistence[2] — achado por: bm25:3, hybrid:5, hybrid_rerank:7, hybrid_rerank_lite:5
  > ## Quickstart Compile your graph with a checkpointer, a store, or both: from langgraph.checkpoint.memory import InMemorySaver from langgraph.store.memory import InMemoryStore checkpointer = InMemorySaver() store = InMemoryStore() graph = builder.compile(checkpointer=checkpointer, store=store) result = graph.invoke( {"messages": [{"role": "user", "content": "Hi, my name is Bob."}]}, {"configurable": {"thread_id": "thr…

- **[1]** `#6342` lg-checkpointers[0] — achado por: bm25:6, vector:7, hybrid:4, hybrid_rerank:8, hybrid_rerank_lite:4
  > # Checkpointers LangGraph checkpointers save graph state as checkpoints at each step, enabling persistence, human-in-the-loop, and fault-tolerant execution. A checkpointer saves a snapshot of graph state at each super-step, organized into threads. Compile a graph with a checkpointer to enable human-in-the-loop workflows, time travel debugging, fault-tolerant execution, and conversational memory. Agent Server handles …

## Q23 [relational] Como se faz busca híbrida no pgvector comparado com o Qdrant?

**Resposta de referência:** No pgvector não há busca híbrida embutida: combina-se a busca vetorial com o full-text search do Postgres (tsvector/tsquery, ts_rank_cd) e os resultados são fundidos na aplicação com Reciprocal Rank Fusion ou um cross-encoder. No Qdrant a Query API faz isso nativamente: subconsultas via prefetch (ex.: densa e esparsa) e fusão no servidor com RRF ou DBSF.

Pool: 27 candidatos · relevantes: 7 (nota 2: 2) · _#7276 (pgvector Hybrid Search) NENHUMA estratégia achou; BM25 trouxe 9 chunks de instalação do pgvector (termo "pgvector" domina)_

- **[2]** `#3941` qd-hybrid-queries[2] — achado por: vector:2, hybrid_rerank:6, hybrid_rerank_lite:3
  > ## Hybrid Search One of the most common problems when you have different representations of the same data is to combine the queried points for each representation into a single result. For example, in text search, it is often useful to combine dense vectors with BM25 full-text search to get the best of both worlds: semantic understanding from dense vectors and precise word matching from BM25. Qdrant has a few ways of…

- **[2]** `#7276` pgvector-readme[26] — achado por: **nenhuma estratégia (só semente)**
  > ## Sparse Vectors Use the sparsevec type to store sparse vectors CREATE TABLE items (id bigserial PRIMARY KEY, embedding sparsevec(5)); Insert vectors INSERT INTO items (embedding) VALUES ('{1:1,3:2,5:3}/5'), ('{1:4,3:5,5:6}/5'); The format is {index1:value1,index2:value2}/dimensions and indices start at 1 like SQL arrays Get the nearest neighbors by L2 distance SELECT * FROM items ORDER BY embedding <-> '{1:3,3:1,5:…

- **[1]** `#2145` qd-tune-hybrid[0] — achado por: vector:9, hybrid:4, hybrid_rerank:2, hybrid_rerank_lite:1
  > # How to Tune Hybrid Search in Qdrant Before you tune fusion, use the pre-tuning checks to verify index state and set a labeled baseline. Hybrid search retrieves dense and sparse candidate lists, then fuses them into one ranking. The dense prefetch finds similar meaning; the sparse prefetch finds matching keywords. Fusion reorders the candidates the prefetches return, so a document missing from both lists cannot appe…

- **[1]** `#2217` qd-hybrid-tuning[0] — achado por: vector:6
  > # Hybrid Search in Qdrant A search result can look plausible and still be wrong. Dense retrieval can return a document on the right topic but miss an exact identifier copied into the query. Sparse retrieval can miss a relevant document when the query describes it with terms the corpus doesn’t use. Either way, your logs record a successful query. Hybrid search runs dense and sparse retrieval over the same query, then …

- **[1]** `#2221` qd-hybrid-tuning[4] — achado por: vector:4, hybrid_rerank:1, hybrid_rerank_lite:2
  > ## Fusion Merges Two Rankings Into One In Qdrant, a prefetch runs a search and passes its candidates to the main query. Hybrid search uses one prefetch for dense retrieval and another for sparse retrieval. Fusion combines their candidate lists into one ordering. Dense similarity and BM25 scores use different scales. Dense similarity is bounded, while BM25’s magnitude depends on how many query terms match and how rare…

- **[1]** `#2228` qd-hybrid-tuning[11] — achado por: hybrid:9, hybrid_rerank_lite:7
  > limit=10, ) using selects the named vector for each prefetch, and FusionQuery merges the two lists. Both prefetch limits start at 100. models.Document with Qdrant/bm25 makes Qdrant compute the BM25 vector itself, so the sparse side needs no client library. It requires Qdrant v1.15.3 or later. Upsert your documents the same way so indexed and query vectors come from the same model.

- **[1]** `#3939` qd-hybrid-queries[0] — achado por: vector:1, hybrid_rerank:4, hybrid_rerank_lite:5
  > # Hybrid and Multi-Stage Queries Available as of v1.10.0. You can search the same data in several ways: with dense vectors for semantic search, with sparse vectors from learned models like SPLADE++, and with BM25 full-text search on text payload fields that have a full-text index. Often, the best results come from combining these queries, or from searching in more than one stage, for example, fetching candidates with…

## Q24 [relational] Em sistemas multiagente, qual a diferença entre usar subagentes e usar handoffs?

**Resposta de referência:** Com subagentes, um agente principal coordena os outros como ferramentas: todo o roteamento passa por ele, que decide quando e como chamar cada subagente e recebe o resultado de volta. Com handoffs, o controle é transferido: chamadas de ferramenta mudam uma variável de estado que troca o agente ativo (ou suas ferramentas e prompt), e o novo agente passa a conduzir a conversa.

Pool: 20 candidatos · relevantes: 11 (nota 2: 4) · _resposta existe nos dois frameworks (LangChain e OpenAI)_

- **[2]** `#5345` oa-agents[9] — achado por: vector:3, hybrid:7, hybrid_rerank:1, hybrid_rerank_lite:1
  > ## Multi-agent system design patterns There are many ways to design multi‑agent systems, but we commonly see two broadly applicable patterns: Manager (agents as tools): A central manager/orchestrator invokes specialized sub‑agents as tools and retains control of the conversation. Handoffs: Peer agents hand off control to a specialized agent that takes over the conversation. This is decentralized. See our practical gu…

- **[2]** `#5556` oa-multi-agent[3] — achado por: vector:10, hybrid_rerank_lite:4
  > Use agents as tools when a specialist should help with a bounded subtask but should not take over the user-facing conversation. Use handoffs when routing itself is part of the workflow and you want the chosen specialist to own the remainder of the current turn. You can also combine the two. A triage agent might hand off to a specialist, and that specialist can still call other agents as tools for narrow subtasks. Thi…

- **[2]** `#5977` lc-multi-agent[3] — achado por: vector:5, hybrid:10, hybrid_rerank:3, hybrid_rerank_lite:3
  > ## Patterns Here are the main patterns for building multi-agent systems, each suited to different use cases: Pattern How it works Subagents A main agent coordinates subagents as tools. All routing passes through the main agent, which decides when and how to invoke each subagent. Handoffs Behavior changes dynamically based on state. Tool calls update a state variable that triggers routing or configuration changes, swi…

- **[2]** `#5980` lc-multi-agent[6] — achado por: vector:7, hybrid_rerank:9
  > ### Visual overview Subagents Handoffs Skills Router A main agent coordinates subagents as tools. All routing passes through the main agent. Agents transfer control to each other via tool calls. Each agent can hand off to others or respond directly to the user. A single agent loads specialized prompts and knowledge on-demand while staying in control. A routing step classifies input and directs it to specialized agent…

- **[1]** `#5347` oa-agents[11] — achado por: bm25:6, hybrid:5, hybrid_rerank_lite:10
  > ### Handoffs Configured handoff targets are sub‑agents to which the agent can delegate. When a handoff occurs, the delegated agent receives the conversation history and takes over the conversation. This pattern enables modular, specialized agents that excel at a single task. Read more in the handoffs documentation. from agents import Agent booking_agent = Agent(...) refund_agent = Agent(...) triage_agent = Agent( nam…

- **[1]** `#5480` oa-handoffs[0] — achado por: bm25:3, hybrid:4, hybrid_rerank:6, hybrid_rerank_lite:9
  > # Handoffs Handoffs allow an agent to delegate tasks to another agent. This is particularly useful in scenarios where different agents specialize in distinct areas. For example, a customer support app might have agents that each specifically handle tasks like order status, refunds, FAQs, etc. Handoffs are represented as tools to the LLM. So if there's a handoff to an agent named Refund Agent, the tool would be named …

- **[1]** `#5982` lc-multi-agent[8] — achado por: bm25:4, hybrid:9
  > ### One-shot request User: “Buy coffee” A specialized coffee agent/skill can call a buy_coffee tool. Pattern Model calls Best fit Subagents 4 Handoffs 3 ✅ Skills 3 ✅ Router 3 ✅ Subagents Handoffs Skills Router 4 model calls: 3 model calls: 3 model calls: 3 model calls: Key insight: Handoffs, Skills, and Router are most efficient for single tasks (3 calls each). Subagents adds one extra call because results flow back …

- **[1]** `#5985` lc-multi-agent[11] — achado por: bm25:10, hybrid_rerank:7
  > ### Multi-domain User: “Compare Python, JavaScript, and Rust for web development” Each language agent/skill contains ~2000 tokens of documentation. All patterns can make parallel tool calls. Pattern Model calls Total tokens Best fit Subagents 5 ~9K ✅ Handoffs 7+ ~14K+ Skills 3 ~15K Router 5 ~9K ✅ Subagents Handoffs Skills Router 5 calls, ~9K tokens Each subagent works in isolation with only its relevant context. Tota…

- **[1]** `#5986` lc-multi-agent[12] — achado por: hybrid_rerank:2, hybrid_rerank_lite:2
  > 5 calls, ~9K tokens Router uses an LLM for routing, then invokes agents in parallel. Similar to Subagents but with explicit routing step. Total: 9K tokens. Key insight: For multi-domain tasks, patterns with parallel execution (Subagents, Router) are most efficient. Skills has fewer calls but high token usage due to context accumulation. Handoffs is inefficient here—it must execute sequentially and can’t leverage para…

- **[1]** `#5987` lc-multi-agent[13] — achado por: bm25:9, hybrid_rerank:8
  > ### Summary Here’s how patterns compare across all three scenarios: Pattern One-shot Repeat request Multi-domain Subagents 4 calls 8 calls (4+4) 5 calls, 9K tokens Handoffs 3 calls 5 calls (3+2) 7+ calls, 14K+ tokens Skills 3 calls 5 calls (3+2) 3 calls, 15K tokens Router 3 calls 6 calls (3+3) 5 calls, 9K tokens Choosing a pattern: Optimize for Subagents Handoffs Skills Router Single requests ✅ ✅ ✅ Repeat requests ✅ …

- **[1]** `#6012` lc-handoffs[0] — achado por: bm25:2, vector:6, hybrid:1, hybrid_rerank:10
  > # Handoffs In the handoffs architecture, behavior changes dynamically based on state. The core mechanism: tools update a state variable (e.g., current_step or active_agent) that persists across turns, and the system reads this variable to adjust behavior—either applying different configuration (system prompt, tools) or routing to a different agent. This pattern supports both handoffs between distinct agents and dynam…

## Q25 [relational] Qual a diferença entre sampling e elicitation no MCP? Ainda devo implementar sampling num servidor novo?

**Resposta de referência:** Os dois são recursos do cliente que o servidor pode pedir: sampling permite ao servidor solicitar uma geração (completion) ao modelo de linguagem via cliente; elicitation permite ao servidor pedir informações adicionais ao USUÁRIO via cliente, que mantém o controle da interação. Na versão 2026-07-28 o sampling está depreciado (SEP-2577): implementações novas não devem adotá-lo e as existentes devem migrar para integração direta com as APIs dos provedores de LLM.

Pool: 20 candidatos · relevantes: 7 (nota 2: 5) · _#7170 (Sampling deprecated, SEP-2577) só o BM25 achou, e no rank 10_

- **[2]** `#2436` mcp-client-concepts[15] — achado por: bm25:7, hybrid:6, hybrid_rerank:6
  > ## Deprecated Features Roots and sampling are deprecated as of protocol version 2026-07-28 and scheduled for removal. New implementations should use the following alternatives: Roots: Pass directories or files through tool parameters, resource URIs, or server configuration. Sampling: Integrate directly with LLM provider APIs. The protocol does not define a replacement for requesting completions through the client.

- **[2]** `#6963` mcp-architecture[12] — achado por: bm25:3, vector:2, hybrid:1, hybrid_rerank:1, hybrid_rerank_lite:1
  > Elicitation: Allows servers to request additional information from users. This is useful when server authors want to get more information from the user, or ask for confirmation of an action. Servers request user input with the elicitation/create method. Elicitation requests are delivered through the Multi Round-Trip Requests pattern, explained in the elicitation overview. For more details about client primitives see …

- **[2]** `#7170` mcp-sampling[0] — achado por: bm25:10
  > Client Features # Sampling Deprecated: The Sampling feature is deprecated as of protocol version 2026-07-28 (SEP-2577). Under the feature lifecycle policy, it remains in the specification for at least twelve months after this revision’s release before it becomes eligible for removal. New implementations SHOULD NOT adopt it; existing implementations SHOULD migrate to integrating directly with LLM provider APIs. See th…

- **[2]** `#7171` mcp-sampling[1] — achado por: bm25:9, vector:9, hybrid:5, hybrid_rerank:8
  > The Model Context Protocol (MCP) provides a standardized way for servers to request LLM sampling (“completions” or “generations”) from language models via clients. This flow allows clients to maintain control over model access, selection, and permissions while enabling servers to leverage AI capabilities—with no server API keys necessary. Servers can request text, audio, or image-based interactions and optionally inc…

- **[2]** `#7201` mcp-elicitation[0] — achado por: vector:1, hybrid:9, hybrid_rerank:7, hybrid_rerank_lite:9
  > Client Features # Elicitation The Model Context Protocol (MCP) provides a standardized way for servers to request additional information from users through the client during interactions. This flow allows clients to maintain control over user interactions and data sharing while enabling servers to gather necessary information dynamically. Elicitation supports two modes: Form mode: Servers can request structured data …

- **[1]** `#7172` mcp-sampling[2] — achado por: bm25:1, vector:6, hybrid:2, hybrid_rerank:3, hybrid_rerank_lite:8
  > ## User Interaction Model Sampling in MCP allows servers to implement agentic behaviors, by enabling LLM calls to occur nested inside other MCP server features. Implementations are free to expose sampling through any interface pattern that suits their needs—the protocol itself does not mandate any specific user interaction model. For trust & safety and security, there SHOULD always be a human in the loop with the abi…

- **[1]** `#7202` mcp-elicitation[1] — achado por: vector:3, hybrid:10, hybrid_rerank:2, hybrid_rerank_lite:4
  > ## User Interaction Model Elicitation in MCP allows servers to implement interactive workflows by enabling user input requests to occur nested inside other MCP server features. Implementations are free to expose elicitation through any interface pattern that suits their needs—the protocol itself does not mandate any specific user interaction model. For trust & safety and security: Servers MUST NOT use form mode elici…

## Q26 [unanswerable] Como configuro o número de shards e réplicas de um índice no Elasticsearch?

**Resposta de referência:** (sem resposta no corpus)

Pool: 19 candidatos · relevantes: 0 (nota 2: 0) · _sem resposta: nenhum chunk fala de Elasticsearch (Qdrant shard_number = outro sistema)_

_Nenhum chunk relevante (pergunta sem resposta no corpus)._

## Q27 [unanswerable] Como crio um índice DiskANN no pgvector?

**Resposta de referência:** (sem resposta no corpus)

Pool: 22 candidatos · relevantes: 0 (nota 2: 0) · _sem resposta: nenhum chunk cita DiskANN; pgvector só tem HNSW/IVFFlat_

_Nenhum chunk relevante (pergunta sem resposta no corpus)._

## Q28 [unanswerable] Como faço o deploy de um servidor MCP no AWS Lambda?

**Resposta de referência:** (sem resposta no corpus)

Pool: 27 candidatos · relevantes: 0 (nota 2: 0) · _sem resposta: nenhum chunk cita AWS Lambda/deploy serverless_

_Nenhum chunk relevante (pergunta sem resposta no corpus)._

## Q29 [unanswerable] Como implementar eleição de líder entre várias réplicas de um serviço?

**Resposta de referência:** (sem resposta no corpus)

Pool: 16 candidatos · relevantes: 0 (nota 2: 0) · _sem resposta: nenhum chunk trata de eleição de líder_

_Nenhum chunk relevante (pergunta sem resposta no corpus)._

## Q30 [unanswerable] Como uso um modelo local rodando no llama.cpp como LLM de um agente do OpenAI Agents SDK?

**Resposta de referência:** (sem resposta no corpus)

Pool: 22 candidatos · relevantes: 0 (nota 2: 0) · _sem resposta: nenhum chunk cita llama.cpp; LIMÍTROFE #5722 (oa-tracing) mostra AnyLLMModel p/ modelos não-OpenAI — deixei 0, revisar_

_Nenhum chunk relevante (pergunta sem resposta no corpus)._
