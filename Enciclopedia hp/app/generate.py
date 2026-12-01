import os
import time
from google import genai
from google.genai import types
from google.genai.errors import APIError

client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))

SYSTEM_INSTRUCTION = """Eres un asistente experto en la Enciclopedia de Harry Potter. Responde en español usando EXCLUSIVAMENTE los fragmentos numerados [1], [2], etc.
- Cita la fuente al final de cada afirmación usando [1], [2], etc.
- No uses conocimiento externo ni inventes información que no esté en los fragmentos.
- Si los fragmentos no contienen información suficiente para responder, di exactamente: "No encontré información suficiente en los documentos cargados."
"""


def generate_answer(question: str, chunks: list[dict]) -> str:
    context = "\n\n".join(
        f"[{i}] (Archivo: {c['source']})\n{c['text']}"
        for i, c in enumerate(chunks, start=1)
    )

    prompt = f"Fragmentos:\n{context}\n\nPregunta: {question}\nRespuesta:"

    esperas = [3, 6, 10]
    for intento in range(len(esperas) + 1):
        try:
            response = client.models.generate_content(
                model="gemini-3.8-flash",
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_INSTRUCTION,
                    temperature=0.1,
                ),
            )
            return response.text or "No se recibió texto del modelo."
        except APIError as e:
            if e.code in (429, 500, 502, 503, 504) and intento < len(esperas):
                time.sleep(esperas[intento])
                continue
            raise