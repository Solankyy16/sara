import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR    = Path(__file__).parent
CHROMA_PATH = BASE_DIR / "sara_db"
WIKI_PATH   = BASE_DIR / "wiki"
BRIEF_PATH  = BASE_DIR / "briefings"
ALERT_LOG   = BASE_DIR / "alerts.log"
QUOTA_FILE  = BASE_DIR / "quota_state.json"

for p in [CHROMA_PATH, WIKI_PATH, BRIEF_PATH,
          WIKI_PATH/"people", WIKI_PATH/"projects", WIKI_PATH/"topics"]:
    p.mkdir(parents=True, exist_ok=True)

# LLM backend — only groq for now
LLM_BACKEND  = "groq"
GROQ_MODEL   = "llama-3.3-70b-versatile"
SARA_NAME    = "Sara"

# Collect all GROQ keys (supports key rotation)
GROQ_KEYS = [v for k, v in sorted(os.environ.items())
             if k.startswith("GROQ_API_KEY") and v]
if not GROQ_KEYS and os.getenv("GROQ_API_KEY"):
    GROQ_KEYS = [os.getenv("GROQ_API_KEY")]

# Quota thresholds
GROQ_DAILY_LIMIT  = 14400
CHROMA_WARN_LIMIT = 10000
DISK_WARN_MB      = 900
