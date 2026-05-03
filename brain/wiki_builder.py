"""
SARA — brain/wiki_builder.py
The self-evolving wiki. Sara's most unique feature.

Every time you dump something, this module:
1. Extracts entities (who/what/when)
2. Checks if a wiki page already exists for each entity
3. Creates it if not, UPDATES it if yes
4. Links pages to each other (backlinks)

Result: a /wiki/ folder full of Markdown files that
auto-build themselves from your dumps. No manual editing ever.

TECH STACK NOTE:
  - This is Knowledge Graph construction
  - Entity linking = classic NLP task
  - The "self-evolving" part is our custom logic
  - In AI research this is called "Knowledge Base Population" (KBP)
"""
from datetime import datetime
from pathlib import Path
from config import WIKI_PATH, APP_NAME


# ── Page types and their emoji headers ────────────────────────────────
PAGE_CONFIGS = {
    "people":   {"emoji": "👤", "dir": "people"},
    "projects": {"emoji": "🚀", "dir": "projects"},
    "topics":   {"emoji": "📚", "dir": "topics"},
    "orgs":     {"emoji": "🏢", "dir": "topics"},
}


def update_wiki(entities: dict, source_text: str,
                source_meta: dict) -> list[str]:
    """
    Main entry point. Call after every dump.
    Returns list of wiki pages that were created or updated.
    """
    updated = []
    ts = datetime.now().strftime("%Y-%m-%d")
    source_label = _make_source_label(source_meta)

    # ── People ────────────────────────────────────────────────────────
    for name in entities.get("people", []):
        if len(name.strip()) < 2:
            continue
        page = _upsert_page(
            category="people",
            title=name.strip().title(),
            new_fact=f"- {source_label}: {entities.get('summary', source_text[:120])}",
            tags=entities.get("tags", []),
            date=ts,
        )
        updated.append(page)

        # If a date is also mentioned, it might be their birthday
        for d in entities.get("dates", []):
            if any(w in d.lower() for w in
                   ["birthday", "bday", "born", "birth"]):
                _append_to_section(page, "Birthdays & Dates",
                                   f"- {d} (mentioned {ts})")

    # ── Projects ──────────────────────────────────────────────────────
    for project in entities.get("projects", []):
        if len(project.strip()) < 2:
            continue
        page = _upsert_page(
            category="projects",
            title=project.strip().title(),
            new_fact=f"- [{ts}] {entities.get('summary', source_text[:120])}",
            tags=entities.get("tags", []),
            date=ts,
        )
        updated.append(page)

    # ── Topics / Tags (knowledge areas) ───────────────────────────────
    for tag in entities.get("tags", []):
        if len(tag.strip()) < 2:
            continue
        page = _upsert_page(
            category="topics",
            title=tag.strip().replace("-", " ").title(),
            new_fact=f"- [{ts}] {entities.get('summary', source_text[:100])} | {source_label}",
            tags=[],
            date=ts,
        )
        updated.append(page)

    return list(set(updated))  # deduplicate


def _upsert_page(category: str, title: str,
                 new_fact: str, tags: list, date: str) -> str:
    """
    Create page if missing, append to it if exists.
    Returns the page file path as string.
    """
    cfg      = PAGE_CONFIGS.get(category, {"emoji": "📄", "dir": "topics"})
    safe     = _safe_filename(title)
    page_dir = WIKI_PATH / cfg["dir"]
    page_dir.mkdir(parents=True, exist_ok=True)
    page_path = page_dir / f"{safe}.md"

    if not page_path.exists():
        _create_page(page_path, title, cfg["emoji"], category)

    _append_to_section(page_path, "Notes", new_fact)
    _update_last_seen(page_path, date)

    return str(page_path)


def _create_page(path: Path, title: str, emoji: str, category: str):
    """Write a fresh wiki page with standard sections."""
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    content = f"""# {emoji} {title}

> Auto-created by Sara on {ts}
> Category: {category}

---

## Notes
<!-- Sara appends here automatically -->

## Dates & Reminders
<!-- Birthdays, deadlines, events -->

## Links & Sources
<!-- Documents and URLs related to this -->

---
*Last updated: {ts}*
"""
    path.write_text(content)
    print(f"[{APP_NAME}] Created wiki page: {path.name}")


def _append_to_section(path: Path, section: str, new_line: str):
    """
    Find a ## Section header in the Markdown file and append below it.
    Creates the section if it doesn't exist.
    """
    if not path.exists():
        return

    content = path.read_text()
    header  = f"## {section}"

    if header in content:
        # Insert new line right after the section header
        content = content.replace(
            header,
            f"{header}\n{new_line}"
        )
    else:
        # Section missing — append it
        content += f"\n\n{header}\n{new_line}\n"

    path.write_text(content)


def _update_last_seen(path: Path, date: str):
    """Update the 'Last updated' timestamp at the bottom."""
    if not path.exists():
        return
    content = path.read_text()
    import re
    content = re.sub(
        r"\*Last updated:.*\*",
        f"*Last updated: {date}*",
        content
    )
    path.write_text(content)


def _make_source_label(meta: dict) -> str:
    """Make a short human-readable label for a source."""
    stype = meta.get("source_type", "note")
    title = meta.get("title", "") or meta.get("source", "")
    ts    = meta.get("timestamp", "")[:10]

    if title:
        label = title[:60]
    else:
        label = stype

    return f"[{stype} {ts}] {label}" if ts else f"[{stype}] {label}"


def _safe_filename(name: str) -> str:
    """Convert any string to a safe filename."""
    import re
    safe = re.sub(r'[^\w\s-]', '', name).strip()
    safe = re.sub(r'[\s]+', '_', safe)
    return safe[:80] or "unnamed"


def list_wiki_pages() -> dict:
    """Return all wiki pages organised by category."""
    result = {}
    for category, cfg in PAGE_CONFIGS.items():
        folder = WIKI_PATH / cfg["dir"]
        if folder.exists():
            pages = list(folder.glob("*.md"))
            result[category] = [
                {
                    "name":    p.stem.replace("_", " "),
                    "path":    str(p),
                    "updated": datetime.fromtimestamp(
                        p.stat().st_mtime
                    ).strftime("%Y-%m-%d"),
                }
                for p in sorted(pages, key=lambda x: -x.stat().st_mtime)
            ]
    return result


def read_page(category: str, name: str) -> str:
    """Read a wiki page's content."""
    cfg  = PAGE_CONFIGS.get(category, {"dir": "topics"})
    safe = _safe_filename(name)
    path = WIKI_PATH / cfg["dir"] / f"{safe}.md"
    if path.exists():
        return path.read_text()
    return f"No wiki page found for '{name}' in {category}."
