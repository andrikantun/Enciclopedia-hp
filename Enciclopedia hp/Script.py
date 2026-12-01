import re
import time
from pathlib import Path
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

HP_LEXICON_BASE_URL = "https://www.hp-lexicon.org"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}

# Segmentación en los 6 documentos definidos para tu asistente del Mundo Mágico
CATEGORY_SPECS: list[dict[str, str]] = [
    {
        "filename": "01_personajes.md",
        "title": "Personajes del Mundo Mágico",
        "description": "Historias de vida, árboles genealógicos, casas de Hogwarts, varitas, patronus y papel en la trama.",
        "index_url": "https://www.hp-lexicon.org/character/",
        "prefix": "/character/",
        "category_label": "Personajes",
    },
    {
        "filename": "02_lugares_emblematicos.md",
        "title": "Lugares Emblemáticos del Mundo Mágico",
        "description": "Rincones y secretos del castillo de Hogwarts, Callejón Diagon, Hogsmeade, Ministerio de Magia, Azkaban y más.",
        "index_url": "https://www.hp-lexicon.org/place/",
        "prefix": "/place/",
        "category_label": "Lugares emblemáticos",
    },
    {
        "filename": "03_criaturas_magicas.md",
        "title": "Criaturas Mágicas",
        "description": "Clasificación, hábitos y curiosidades de dementores, hipogrifos, elfos domésticos, basiliscos, fénix y thestrals.",
        "index_url": "https://www.hp-lexicon.org/creature/",
        "prefix": "/creature/",
        "category_label": "Criaturas mágicas",
    },
    {
        "filename": "04_hechizos_y_pociones.md",
        "title": "Hechizos y Pociones",
        "description": "Efectos, pronunciación, usos canónicos e ingredientes clave de hechizos y pociones.",
        "index_url": "https://www.hp-lexicon.org/magic/",
        "prefix": "/magic/",
        "category_label": "Hechizos y pociones",
    },
    {
        "filename": "05_acontecimientos_historicos.md",
        "title": "Acontecimientos Históricos",
        "description": "Momentos decisivos de la Primera y Segunda Guerra Mágica, el Torneo de los Tres Magos y la Batalla de Hogwarts.",
        "index_url": "https://www.hp-lexicon.org/event/",
        "prefix": "/event/",
        "category_label": "Acontecimientos históricos",
    },
    {
        "filename": "06_objetos_y_artefactos.md",
        "title": "Objetos y Artefactos Mágicos",
        "description": "Historia y funcionamiento de las Reliquias de la Muerte, Horrocruxes, el Mapa del Merodeador y otros artilugios.",
        "index_url": "https://www.hp-lexicon.org/thing/",
        "prefix": "/thing/",
        "category_label": "Objetos y artefactos",
    },
]


def _clean_text(text: str | None) -> str:
    if not text:
        return ""
    cleaned = re.sub(r"\s+", " ", str(text))
    return cleaned.strip()


def _safe_str(val: object, default: str = "") -> str:
    if val is None:
        return default
    s = str(val).strip()
    return s if s else default


def _fetch_category_links(
    client: httpx.Client,
    index_url: str,
    prefix: str,
    limit: int,
) -> list[str]:
    """Obtiene hasta `limit` enlaces de artículos reales dentro de una sección."""
    resp = client.get(index_url)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    links: list[str] = []
    seen: set[str] = set()

    for tag in soup.find_all("a", href=True):
        href = urljoin(index_url, _safe_str(tag.get("href"))).split("#")[0].split("?")[0]
        parsed = urlparse(href)

        if (
            parsed.netloc == "www.hp-lexicon.org"
            and parsed.path.startswith(prefix)
            and parsed.path.strip("/") != prefix.strip("/")
            and "/page/" not in parsed.path
            and href not in seen
        ):
            seen.add(href)
            links.append(href)

        if len(links) >= limit:
            break

    return links


def _extract_article_entry(
    client: httpx.Client,
    url: str,
    category_label: str,
) -> list[str] | None:
    """Descarga un artículo de HP Lexicon y lo formatea como sección Markdown."""
    resp = client.get(url)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    h1 = soup.find("h1")
    title = _clean_text(h1.get_text(" ", strip=True)) if h1 else ""
    if not title:
        return None

    container = (
        soup.find("div", class_="entry-content")
        or soup.find("article")
        or soup.find("main")
    )
    if not container:
        return None

    for noise in container.select(
        "script, style, nav, footer, aside, form, iframe, .sharedaddy, .jp-relatedposts"
    ):
        noise.decompose()

    paragraphs: list[str] = []
    for elem in container.find_all(["h2", "h3", "p", "li"]):
        text = _clean_text(elem.get_text(" ", strip=True))
        if not text or len(text) < 20:
            continue

        if elem.name in ("h2", "h3"):
            paragraphs.append(f"### {text}")
        elif elem.name == "li":
            paragraphs.append(f"- {text}")
        else:
            paragraphs.append(text)

    body = "\n".join(paragraphs).strip()
    if len(body) < 100:
        return None

    return [
        f"## {title}",
        f"- **Categoría:** {category_label}",
        f"- **Fuente:** {url}",
        "",
        body,
        "",
    ]


def build_corpus_documents(
    max_per_category: int = 10,
    pause_seconds: float = 1.0,
) -> list[tuple[str, str]]:
    """Construye en memoria 6 documentos Markdown del canon de Harry Potter desde HP Lexicon."""
    documents: list[tuple[str, str]] = []

    with httpx.Client(headers=HEADERS, timeout=30.0, follow_redirects=True) as client:
        for spec in CATEGORY_SPECS:
            lines = [
                f"# {spec['title']}",
                spec["description"],
                "",
            ]

            try:
                links = _fetch_category_links(
                    client=client,
                    index_url=spec["index_url"],
                    prefix=spec["prefix"],
                    limit=max_per_category,
                )
            except httpx.HTTPError as exc:
                print(f"[AVISO] No se pudo leer el índice de {spec['category_label']}: {exc}")
                links = []

            for url in links:
                try:
                    entry = _extract_article_entry(
                        client=client,
                        url=url,
                        category_label=spec["category_label"],
                    )
                    if entry:
                        lines.extend(entry)
                    time.sleep(pause_seconds)
                except httpx.HTTPError as exc:
                    print(f"[AVISO] Error al descargar {url}: {exc}")

            documents.append((spec["filename"], "\n".join(lines).strip() + "\n"))

    return documents


def save_corpus_to_disk(
    output_dir: str = "data",
    max_per_category: int = 10,
    pause_seconds: float = 1.0,
) -> list[Path]:
    """Guarda los 6 documentos Markdown generados en la carpeta `data/`."""
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    saved_files: list[Path] = []
    for filename, content in build_corpus_documents(
        max_per_category=max_per_category,
        pause_seconds=pause_seconds,
    ):
        file_path = out_path / filename
        file_path.write_text(content, encoding="utf-8")
        saved_files.append(file_path)
        print(f"Guardado: {file_path} ({len(content.split())} palabras)")

    return saved_files


if __name__ == "__main__":
    save_corpus_to_disk(output_dir="data", max_per_category=10, pause_seconds=1.0)