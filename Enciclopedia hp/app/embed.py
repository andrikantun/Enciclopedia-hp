import os
import time
from google import genai
from google.genai.errors import ClientError

client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))


def _call_with_retry(contents: str | list[str]):
    while True:
        try:
            return client.models.embed_content(
                model="gemini-embedding-001",
                contents=contents,
            )
        except ClientError as e:
            if e.code == 429:
                print("Límite de 30,000 tokens/min alcanzado. Esperando 60s para continuar...")
                time.sleep(60)
            else:
                raise


def embed_text(text: str) -> list[float]:
    response = _call_with_retry(text)
    return response.embeddings[0].values


def embed_batch(texts: list[str]) -> list[list[float]]:
    response = _call_with_retry(texts)
    return [emb.values for emb in response.embeddings]