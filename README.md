# Sara — Personal AI Memory

Your private second brain. Dump anything, find everything.

## Quick Start (3 commands)

```bash
# 1. Get a free Groq API key at console.groq.com
cp .env.example .env
# Edit .env and add your key

# 2. Install
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
playwright install chromium

# 3. Run
python api/main.py
# Open http://localhost:8000
```

## Share with friends (Docker)

```bash
docker compose up
```

## What you can dump

- `https://any-url.com` — scrapes full content
- `/path/to/file.pdf` — extracts all text
- `/path/to/image.png` — OCR extracts text
- Any plain text, notes, birthdays, ideas

## Ask Sara anything

- "What links did I save about AI?"
- "What do I know about Priya?"
- "Show all my AIML roadmaps with dates"
- "Any upcoming birthdays this month?"

## Stack

- LLM: Groq (llama-3.3-70b) — free tier
- Vector DB: ChromaDB — local, offline
- Embeddings: sentence-transformers — local
- Backend: FastAPI
- Scraping: Playwright (headless Chrome)

Built from scratch. No LangChain. No LlamaIndex. Pure RAG.
