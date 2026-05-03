import json, os, time, shutil
from pathlib import Path
from datetime import date

from config import (QUOTA_FILE, ALERT_LOG, GROQ_DAILY_LIMIT,
                    CHROMA_WARN_LIMIT, DISK_WARN_MB, CHROMA_PATH)

THRESHOLDS = [0.50, 0.75, 0.95]
LABELS     = {0.50: "50% heads-up", 0.75: "75% — act soon", 0.95: "95% — URGENT"}

def _load() -> dict:
    p = Path(QUOTA_FILE)
    if p.exists():
        s = json.loads(p.read_text())
        if s.get("date") != str(date.today()):
            s["groq_requests"] = 0
            s["groq_alerted"]  = []
            s["date"]          = str(date.today())
            _save(s)
        return s
    return {
        "date": str(date.today()),
        "groq_requests": 0,
        "chroma_entries": 0,
        "groq_alerted": [],
        "chroma_alerted": [],
        "disk_alerted": [],
    }

def _save(s: dict):
    Path(QUOTA_FILE).write_text(json.dumps(s, indent=2))

def _alert(service: str, pct: float, threshold: float, used, limit):
    label = LABELS[threshold]
    msg   = f"[Sara Alert] {service}: {label} — {pct*100:.0f}% ({used}/{limit})"
    print(f"\n{'='*55}\n{msg}\n{'='*55}\n")
    action = ""
    if threshold >= 0.75:
        action = "Add a new free Groq API key to .env as GROQ_API_KEY_2"
    with open(ALERT_LOG, "a") as f:
        f.write(f"{time.time()}|{service}|{pct:.4f}|{label}|{action}\n")

def _check(s: dict, key: str, service: str, used, limit):
    pct = used / limit
    for t in THRESHOLDS:
        alerted_key = f"{key}_alerted"
        if pct >= t and t not in s.get(alerted_key, []):
            _alert(service, pct, t, used, limit)
            s.setdefault(alerted_key, []).append(t)

def track_groq(n: int = 1) -> int:
    s = _load()
    s["groq_requests"] += n
    _check(s, "groq", "Groq API (daily)", s["groq_requests"], GROQ_DAILY_LIMIT)
    _save(s)
    return s["groq_requests"]

def update_chroma(count: int):
    s = _load()
    s["chroma_entries"] = count
    _check(s, "chroma", "ChromaDB entries", count, CHROMA_WARN_LIMIT)
    _save(s)

def check_disk():
    try:
        total, used, _ = shutil.disk_usage(str(CHROMA_PATH))
        used_mb = used / (1024 ** 2)
        s = _load()
        _check(s, "disk", "Disk space (MB)", used_mb, DISK_WARN_MB)
        _save(s)
        return round(used_mb, 1)
    except Exception:
        return 0.0

def status() -> dict:
    s = _load()
    g_pct = round(s["groq_requests"] / GROQ_DAILY_LIMIT * 100, 1)
    c_pct = round(s["chroma_entries"] / CHROMA_WARN_LIMIT * 100, 1)
    disk  = check_disk()
    d_pct = round(disk / DISK_WARN_MB * 100, 1)
    alerts = _read_recent_alerts()
    return {
        "groq":   {"used": s["groq_requests"], "limit": GROQ_DAILY_LIMIT,  "pct": g_pct},
        "chroma": {"used": s["chroma_entries"], "limit": CHROMA_WARN_LIMIT, "pct": c_pct},
        "disk":   {"used_mb": disk,             "limit_mb": DISK_WARN_MB,   "pct": d_pct},
        "alerts": alerts,
        "healthy": g_pct < 75 and c_pct < 75 and d_pct < 75,
    }

def _read_recent_alerts() -> list:
    p = Path(ALERT_LOG)
    if not p.exists():
        return []
    lines = p.read_text().strip().splitlines()
    out = []
    for line in lines[-10:]:
        parts = line.split("|")
        if len(parts) >= 4:
            out.append({"service": parts[1], "pct": float(parts[2]), "label": parts[3]})
    return out

def active_groq_key(keys: list, threshold_pct: float = 90.0) -> str:
    """Return primary key; rotate to next if usage > threshold."""
    if not keys:
        return ""
    s = _load()
    pct = s["groq_requests"] / GROQ_DAILY_LIMIT * 100
    if pct > threshold_pct and len(keys) > 1:
        print(f"[Sara] Groq key rotated at {pct:.0f}%")
        return keys[1]
    return keys[0]
