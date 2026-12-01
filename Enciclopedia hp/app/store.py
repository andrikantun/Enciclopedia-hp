import chromadb

client = chromadb.PersistentClient(path="./chroma_db")
collection = client.get_or_create_collection(
    name="enciclopedia_hp",
    metadata={"hnsw:space": "cosine"},
)


def add_chunks(chunks: list[str], vectors: list[list[float]], source: str) -> None:
    ids = [f"{source}_chunk_{i}" for i in range(len(chunks))]
    metadatas = [{"source": source, "chunk_id": i} for i in range(len(chunks))]

    collection.upsert(
        ids=ids,
        documents=chunks,
        embeddings=vectors,
        metadatas=metadatas,
    )


def query_similar(query_vector: list[float], top_k: int = 4) -> list[dict]:
    total = collection.count()
    if total == 0:
        return []

    results = collection.query(
        query_embeddings=[query_vector],
        n_results=min(top_k, total),
        include=["documents", "metadatas", "distances"],
    )

    items = []
    docs = results.get("documents", [[]])[0]
    metas = results.get("metadatas", [[]])[0]
    dists = results.get("distances", [[]])[0]

    for doc, meta, dist in zip(docs, metas, dists):
        items.append({
            "text": doc,
            "source": (meta or {}).get("source", "desconocido"),
            "score": round(1.0 - float(dist), 4),
        })

    return items