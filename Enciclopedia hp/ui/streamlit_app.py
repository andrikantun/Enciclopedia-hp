import requests
import streamlit as st

API_URL = "http://localhost:8000"

st.set_page_config(page_title="Enciclopedia HP - RAG", layout="wide")
st.title("Chatbot Enciclopedia Harry Potter (RAG)")

with st.sidebar:
    st.header("Agregar nuevo documento")
    archivo = st.file_uploader("Subir .txt o .md", type=["txt", "md"])
    if archivo and st.button("Indexar"):
        res = requests.post(
            f"{API_URL}/ingest",
            files={"file": (archivo.name, archivo.getvalue(), "text/plain")},
        )
        if res.ok:
            st.success(f"Indexado: {res.json()}")
        else:
            st.error(res.text)

    st.divider()
    min_score = st.slider("Umbral mínimo (min_score)", 0.0, 1.0, 0.58, 0.02)

if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg.get("sources"):
            with st.expander("Ver fuentes recuperadas"):
                for i, src in enumerate(msg["sources"], start=1):
                    st.markdown(f"**[{i}] {src['source']}** (similitud: `{src['score']}`)")
                    st.caption(src["text"])

if pregunta := st.chat_input("Pregunta sobre personajes, lugares, hechizos o criaturas..."):
    st.session_state.messages.append({"role": "user", "content": pregunta})
    with st.chat_message("user"):
        st.markdown(pregunta)

    with st.chat_message("assistant"):
        with st.spinner("Buscando en la enciclopedia..."):
            try:
                res = requests.post(
                    f"{API_URL}/query",
                    json={"question": pregunta, "top_k": 4, "min_score": min_score},
                    timeout=120,
                )
                if not res.ok:
                    st.error(f"Error HTTP {res.status_code}: {res.text}")
                else:
                    data = res.json()
                    st.markdown(data["answer"])

                    if data["sources"]:
                        with st.expander("Ver fuentes recuperadas"):
                            for i, src in enumerate(data["sources"], start=1):
                                st.markdown(f"**[{i}] {src['source']}** (similitud: `{src['score']}`)")
                                st.caption(src["text"])

                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": data["answer"],
                        "sources": data["sources"],
                    })
            except requests.RequestException as e:
                st.error(f"No se pudo conectar con la API: {e}")