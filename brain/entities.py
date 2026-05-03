"""
Named Entity Recognition (NER) pipeline.
Extracts people, projects, dates, tags from any text.
This is the core of the self-evolving wiki.
"""
import json
from pathlib import Path
from datetime import datetime
from brain.llm import extract_json
from config import WIKI_PATH

EXTRACT_PROMPT = """Extract entities from this text. Return ONLY this JSON structure:
{
  "people": ["name1", "name2"],
  "projects": ["project or goal name"],
  "dates": [{"label": "what it is", "date": "YYYY-MM-DD or natural language"}],
  "tags": ["topic1", "topic2"],
  "key_facts": ["short fact1", "short fact2"]
}

Rules:
- people: only proper names of real people
- projects: specific goals, trips, work projects (not generic words)  
- dates: birthdays, deadlines, events — include what the date is for
- tags: 2-4 topic keywords (e.g. aiml, health, finance, travel)
- key_facts: 1-3 short factual statements worth remembering
- If nothing found for a field, return empty list []

Text to extract from:
"""

def extract(text: str) -> dict:
    """Run NER on text. Returns structured entity dict."""
    if len(text.strip()) < 10:
        return _empty()
    prompt = EXTRACT_PROMPT + text[:2000]  # cap at 2k chars
    result = extract_json(prompt, fallback=_empty())
    # Ensure all keys exist
    for key in ["people", "projects", "dates", "tags", "key_facts"]:
        if key not in result:
            result[key] = []
    return result

def update_wiki(entities: dict, source_text: str, source_meta: dict):
    """Update or create wiki pages based on extracted entities."""
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    source_ref = f"[{source_meta.get('source_type','note')} • {source_meta.get('source','')[:60]} • {ts}]"

    for person in entities.get("people", []):
        if person and len(person) > 1:
            _upsert_wiki("people", person, entities.get("key_facts", []), source_ref)

    for project in entities.get("projects", []):
        if project and len(project) > 2:
            _upsert_wiki("projects", project, entities.get("key_facts", []), source_ref)

    for tag in entities.get("tags", []):
        if tag:
            _upsert_wiki("topics", tag, [], source_ref, brief=True)

def _upsert_wiki(category: str, name: str, facts: list, source_ref: str,
                 brief: bool = False):
    """Append new info to a wiki page, creating it if needed."""
    safe_name = "".join(c for c in name if c.isalnum() or c in " -_").strip()
    if not safe_name:
        return
    path = WIKI_PATH / category / f"{safe_name}.md"
    ts   = datetime.now().strftime("%Y-%m-%d %H:%M")

    if not path.exists():
        header = f"# {name}\n\n_Auto-created by Sara on {ts}_\n\n"
        path.write_text(header)

    with open(path, "a", encoding="utf-8") as f:
        f.write(f"\n## Update — {ts}\n")
        f.write(f"_Source: {source_ref}_\n\n")
        if not brief and facts:
            for fact in facts[:3]:
                f.write(f"- {fact}\n")
        elif brief:
            f.write(f"- Mentioned in context\n")

def _empty() -> dict:
    return {"people": [], "projects": [], "dates": [],
            "tags": [], "key_facts": []}

def list_wiki() -> dict:
    """Return all wiki pages organized by category."""
    result = {}
    for cat in ["people", "projects", "topics"]:
        pages = []
        cat_path = WIKI_PATH / cat
        for f in sorted(cat_path.glob("*.md")):
            pages.append({
                "name": f.stem,
                "path": str(f),
                "size": f.stat().st_size,
                "modified": datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d"),
            })
        result[cat] = pages
    return result

def read_wiki_page(category: str, name: str) -> str:
    """Read a specific wiki page."""
    safe = "".join(c for c in name if c.isalnum() or c in " -_").strip()
    path = WIKI_PATH / category / f"{safe}.md"
    if path.exists():
        return path.read_text(encoding="utf-8")
    return ""
