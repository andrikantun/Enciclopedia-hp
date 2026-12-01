def chunk_text(text: str, chunk_size: int = 250, overlap: int = 50) -> list[str]:
    words = text.split()
    if not words:
        return []

    chunks = []
    step = max(1, chunk_size - overlap)

    for i in range(0, len(words), step):
        fragment = " ".join(words[i : i + chunk_size])
        chunks.append(fragment)
        if i + chunk_size >= len(words):
            break

    return chunks