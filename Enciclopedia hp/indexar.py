import time
from pathlib import Path
from app.chunk import chunk_text
from app.embed import embed_batch
from app.store import add_chunks, collection

BATCH_SIZE = 15       # ~5,000 tokens por lote
SLEEP_SECONDS = 13    # Mantiene el consumo debajo de 30,000 tokens/min

files = sorted(p for p in Path("data").iterdir() if p.is_file())

if not files:
    print("ERROR: No se encontraron archivos en data/")
else:
    for path in files:
        text = path.read_text(encoding="utf-8", errors="ignore").strip()
        if not text:
            continue

        chunks = chunk_text(text)
        vectors = []

        for i in range(0, len(chunks), BATCH_SIZE):
            batch = chunks[i : i + BATCH_SIZE]
            batch_vectors = embed_batch(batch)
            vectors.extend(batch_vectors)
            print(f"  {path.name}: {len(vectors)}/{len(chunks)} chunks vectorizados...")
            if i + BATCH_SIZE < len(chunks):
                time.sleep(SLEEP_SECONDS)

        add_chunks(chunks=chunks, vectors=vectors, source=path.name)
        print(f"Guardado: {path.name} ({len(chunks)} chunks)\n")
        time.sleep(SLEEP_SECONDS)

    print(f"LISTO. Total guardado en ChromaDB: {collection.count()} chunks")