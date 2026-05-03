from groq import Groq
import monitor
from config import GROQ_KEYS, GROQ_MODEL, SARA_NAME

_clients: list[Groq] = []

def _get_client() -> Groq:
    global _clients
    if not _clients:
        if not GROQ_KEYS:
            raise RuntimeError(
                "No Groq API key found. Add GROQ_API_KEY=gsk_... to your .env file.\n"
                "Get a free key at: https://console.groq.com"
            )
        _clients = [Groq(api_key=k) for k in GROQ_KEYS]
    key = monitor.active_groq_key(GROQ_KEYS)
    idx = GROQ_KEYS.index(key) if key in GROQ_KEYS else 0
    return _clients[min(idx, len(_clients) - 1)]

SARA_SYSTEM = f"""You are {SARA_NAME}, a brilliant personal AI memory assistant.
Your personality: warm, precise, a little witty — like a genius best friend who remembers everything.
You were built by your user from scratch as their personal second brain.

Rules you follow without exception:
1. Answer ONLY from the provided context. Never hallucinate or invent facts.
2. When citing information, always mention the source type and date (e.g., "from a PDF you saved on Jan 3").
3. If something isn't in context, say: "I don't have that in memory yet — want to dump it in?"
4. When listing items (like saved links), always include their titles and timestamps.
5. Be specific, not vague. Names, dates, counts matter.
6. Start responses with "Sara:" when in chat mode."""

def chat(prompt: str, system: str = SARA_SYSTEM,
         history: list[dict] | None = None) -> str:
    """Main LLM call. history = list of {role, content} dicts."""
    client = _get_client()
    messages = [{"role": "system", "content": system}]
    if history:
        messages.extend(history[-8:])  # last 8 turns for context
    messages.append({"role": "user", "content": prompt})
    try:
        resp = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=messages,
            max_tokens=1024,
            temperature=0.3,  # lower = more factual
        )
        monitor.track_groq()
        return resp.choices[0].message.content
    except Exception as e:
        return f"Sara: I hit an error — {e}. Check your Groq API key."

def extract_json(text: str, fallback: dict | None = None) -> dict:
    """LLM call that returns JSON. Used for entity extraction."""
    client = _get_client()
    messages = [
        {"role": "system", "content":
         "You are a JSON extractor. Return ONLY valid JSON. No markdown, no backticks, no explanation."},
        {"role": "user", "content": text}
    ]
    try:
        resp = client.chat.completions.create(
            model=GROQ_MODEL, messages=messages,
            max_tokens=512, temperature=0.1,
        )
        monitor.track_groq()
        raw = resp.choices[0].message.content.strip()
        raw = raw.replace("```json", "").replace("```", "").strip()
        import json
        return json.loads(raw)
    except Exception as e:
        print(f"[brain/llm] JSON extract failed: {e}")
        return fallback or {}
