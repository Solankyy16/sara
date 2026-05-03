"""
Universal ingestor — handles URLs, PDFs, images, plain text.
Single function: ingest(input_str) -> list[Chunk]
"""
import re, hashlib
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

@dataclass
class Chunk:
    id:          str
    text:        str
    source:      str
    source_type: str   # url | pdf | image | text
    title:       str   = ""
    timestamp:   str   = field(default_factory=lambda: datetime.now().isoformat())

def _make_id(source: str, idx: int) -> str:
    h = hashlib.md5(f"{source}{idx}".encode()).hexdigest()[:10]
    return f"{h}_{idx}"

def _chunk(text: str, size: int = 400, overlap: int = 50) -> list[str]:
    words = text.split()
    chunks, i = [], 0
    while i < len(words):
        chunk = " ".join(words[i:i+size])
        if chunk.strip():
            chunks.append(chunk)
        i += size - overlap
    return chunks or [text[:1000]]

def is_url(s: str) -> bool:
    return bool(re.match(r'https?://', s.strip()))

def is_pdf(s: str) -> bool:
    p = Path(s.strip())
    return p.suffix.lower() == ".pdf" and p.exists()

def is_image(s: str) -> bool:
    return Path(s.strip()).suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".gif"}

def ingest(raw: str) -> list[Chunk]:
    """Give this function ANYTHING. It returns Chunks ready for storage."""
    raw = raw.strip()
    if is_url(raw):        return _from_url(raw)
    elif is_pdf(raw):      return _from_pdf(raw)
    elif is_image(raw):    return _from_image(raw)
    else:                  return _from_text(raw)

def _from_url(url: str) -> list[Chunk]:
    print(f"[Sara] Scraping {url}...")
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page    = browser.new_page()
            page.goto(url, timeout=25000, wait_until="domcontentloaded")
            title = page.title()
            text  = page.evaluate("""() => {
                for (const s of ['article','main','[role=main]','.content','body']) {
                    const el = document.querySelector(s);
                    if (el && el.innerText.length > 200) return el.innerText;
                }
                return document.body.innerText;
            }""")
            browser.close()
        text = re.sub(r'\n{3,}', '\n\n', text).strip()
        if len(text) < 80:
            return _from_text(f"[Link saved — could not extract content] {url}")
        return [Chunk(id=_make_id(url, i), text=c,
                      source=url, source_type="url", title=title)
                for i, c in enumerate(_chunk(text))]
    except Exception as e:
        print(f"[Sara] Scrape failed ({e}) — saving as link reference")
        return _from_text(f"[Link] {url}")

def _from_pdf(path: str) -> list[Chunk]:
    print(f"[Sara] Reading PDF {path}...")
    try:
        import pdfplumber
        text = ""
        with pdfplumber.open(path) as pdf:
            for pg in pdf.pages:
                text += (pg.extract_text() or "") + "\n"
        name = Path(path).name
        return [Chunk(id=_make_id(path, i), text=c,
                      source=path, source_type="pdf", title=name)
                for i, c in enumerate(_chunk(text))]
    except Exception as e:
        return _from_text(f"[PDF: {Path(path).name} — read error: {e}]")

def _from_image(path: str) -> list[Chunk]:
    print(f"[Sara] OCR on {path}...")
    try:
        import pytesseract
        from PIL import Image
        text = pytesseract.image_to_string(Image.open(path))
        name = Path(path).name
        return [Chunk(id=_make_id(path, 0),
                      text=text.strip() or f"[Image: {name} — no text found]",
                      source=path, source_type="image", title=name)]
    except Exception as e:
        return _from_text(f"[Image: {Path(path).name} — OCR error: {e}]")

def _from_text(text: str) -> list[Chunk]:
    return [Chunk(id=_make_id(text, i), text=c,
                  source="manual", source_type="text")
            for i, c in enumerate(_chunk(text))]
