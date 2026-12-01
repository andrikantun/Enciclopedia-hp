from fastapi import FastAPI, UploadFile, File, HTTPException
from pydantic import BaseModel

from app.chunk import chunk_text
from app.embed import embed_text
from app.store import add_chunks, query_similar, collection
from app.generate import generate_answer

app = FastAPI(title="API RAG - Enciclopedia HP")


class QueryRequest(BaseModel):
    question: str
    top_k: int = 8
    min_score: float = 0.58


@app.get("/health")
def health():
    return {"status": "ok", "chunks_indexed": collection.count()}


@app.post("/ingest")
async def ingest(file: UploadFile = File(...)):
    if not file.filename.endswith((".txt", ".md")):
        raise HTTPException(status_code=400, detail="Solo se permiten archivos .txt o .md")

    text = (await file.read()).decode("utf-8", errors="ignore").strip()
    if not text:
        raise HTTPException(status_code=400, detail="El archivo está vacío")

    chunks = chunk_text(text)
    vectors = [embed_text(c) for c in chunks]
    add_chunks(chunks=chunks, vectors=vectors, source=file.filename)

    return {"filename": file.filename, "chunks": len(chunks)}


@app.post("/query")
def query(req: QueryRequest):
    try:
        q_vector = embed_text(req.question)
        candidates = query_similar(query_vector=q_vector, top_k=req.top_k)

        valid = [c for c in candidates if c["score"] >= req.min_score]

        if not valid:
            return {
                "answer": "No encontré información suficiente en los documentos cargados.",
                "sources": [],
            }

        answer = generate_answer(req.question, valid)
        return {"answer": answer, "sources": valid}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"{type(e).__name__}: {e}")