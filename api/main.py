"""
Sara — FastAPI server + full web UI
Run: python api/main.py
Access: http://localhost:8000
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
import monitor
from ingest.universal import ingest
from store.chroma import store, search, count, recent, get_by_type
from brain.llm import chat
from brain.entities import extract, update_wiki, list_wiki, read_wiki_page
from config import SARA_NAME

app = FastAPI(title="Sara", description="Your personal AI memory")

# ── Pydantic models ────────────────────────────────────────────────
class DumpRequest(BaseModel):
    content: str

class AskRequest(BaseModel):
    text: str
    history: list[dict] | None = None

class WikiRequest(BaseModel):
    category: str
    name: str

# ── Core endpoints ─────────────────────────────────────────────────
@app.post("/dump")
async def dump(req: DumpRequest):
    """Ingest any content — URL, file path, or text."""
    chunks  = ingest(req.content)
    total   = store(chunks)
    # Run entity extraction on first chunk (representative)
    sample_text = " ".join(c.text for c in chunks[:2])[:1500]
    entities    = extract(sample_text)
    update_wiki(entities, sample_text,
                {"source_type": chunks[0].source_type,
                 "source": chunks[0].source})
    return {
        "status":      "stored",
        "chunks":      len(chunks),
        "total_db":    total,
        "source_type": chunks[0].source_type,
        "title":       chunks[0].title,
        "entities":    entities,
        "quota":       monitor.status(),
    }

@app.post("/ask")
async def ask(req: AskRequest):
    """Chat with Sara about your stored memory."""
    results = search(req.text, n=6)
    if not results:
        return {
            "answer":  f"Sara: Nothing in memory yet about that. Dump something in and I'll remember it for you!",
            "sources": [],
            "quota":   monitor.status(),
        }
    context = "\n\n---\n".join(
        f"[{r['source_type'].upper()} | {r['timestamp'][:10]} | {r['title'] or r['source'][:50]}]\n{r['text']}"
        for r in results
    )
    prompt = f"""Context from memory:\n{context}\n\nUser question: {req.text}

Remember: answer only from context above. Cite source type and date for every fact."""
    answer = chat(prompt, history=req.history)
    return {
        "answer":  answer,
        "sources": results[:4],
        "quota":   monitor.status(),
    }

@app.get("/status")
async def status():
    return {
        "name":          SARA_NAME,
        "total_entries": count(),
        "recent_24h":    len(recent(24)),
        "wiki":          list_wiki(),
        "quota":         monitor.status(),
    }

@app.get("/wiki")
async def wiki():
    return list_wiki()

@app.post("/wiki/read")
async def wiki_read(req: WikiRequest):
    content = read_wiki_page(req.category, req.name)
    if not content:
        raise HTTPException(404, "Page not found")
    return {"content": content, "name": req.name, "category": req.category}

@app.get("/recent")
async def get_recent():
    return {"items": recent(hours=24)}

@app.get("/memory/links")
async def get_links():
    return {"items": get_by_type("url", limit=50)}

@app.get("/memory/pdfs")
async def get_pdfs():
    return {"items": get_by_type("pdf", limit=50)}

# ── UI ─────────────────────────────────────────────────────────────
@app.get("/", response_class=HTMLResponse)
async def ui():
    return get_ui_html()

def get_ui_html() -> str:
    return r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<link rel="manifest" href="/manifest.json">
<title>Sara</title>
<link href="https://fonts.googleapis.com/css2?family=DM+Serif+Display:ital@0;1&family=DM+Mono:wght@400;500&family=Sora:wght@300;400;500;600&display=swap" rel="stylesheet">
<style>
:root {
  --bg:       #0c0c0f;
  --surface:  #14141a;
  --card:     #1c1c26;
  --border:   #2a2a38;
  --accent:   #7c6bff;
  --accent2:  #3ecfb2;
  --warn:     #f5a623;
  --danger:   #ef4444;
  --text:     #e8e8f0;
  --muted:    #7878a0;
  --serif:    'DM Serif Display', Georgia, serif;
  --sans:     'Sora', system-ui, sans-serif;
  --mono:     'DM Mono', monospace;
}
* { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: var(--sans); background: var(--bg); color: var(--text);
       min-height: 100vh; font-size: 14px; }
/* Layout */
.shell { display: grid; grid-template-columns: 260px 1fr; min-height: 100vh; }
.sidebar { background: var(--surface); border-right: 1px solid var(--border);
           padding: 24px 16px; display: flex; flex-direction: column; gap: 8px; }
.main { display: flex; flex-direction: column; height: 100vh; overflow: hidden; }
/* Sidebar */
.logo { font-family: var(--serif); font-size: 26px; color: var(--accent);
        padding: 0 8px 20px; letter-spacing: -0.5px; }
.logo span { color: var(--accent2); font-style: italic; }
.nav-section { font-size: 10px; font-weight: 600; letter-spacing: .1em;
               color: var(--muted); padding: 12px 8px 6px; text-transform: uppercase; }
.nav-item { padding: 9px 12px; border-radius: 8px; cursor: pointer; transition: all .15s;
            color: var(--muted); font-size: 13px; display: flex; align-items: center; gap: 10px; }
.nav-item:hover { background: var(--card); color: var(--text); }
.nav-item.active { background: var(--card); color: var(--accent); border: 1px solid var(--border); }
.nav-dot { width: 6px; height: 6px; border-radius: 50%; background: currentColor; }
.quota-mini { margin-top: auto; padding: 12px; background: var(--card);
              border-radius: 10px; border: 1px solid var(--border); }
.quota-label { font-size: 10px; color: var(--muted); margin-bottom: 6px; text-transform: uppercase; letter-spacing: .05em; }
.quota-bar-wrap { height: 4px; background: var(--border); border-radius: 2px; margin-bottom: 4px; overflow: hidden; }
.quota-bar { height: 100%; border-radius: 2px; transition: width .5s, background .3s; }
.quota-text { font-size: 11px; color: var(--muted); }
/* Top bar */
.topbar { padding: 16px 24px; border-bottom: 1px solid var(--border);
          display: flex; align-items: center; justify-content: space-between;
          background: var(--surface); flex-shrink: 0; }
.topbar h2 { font-family: var(--serif); font-size: 20px; font-weight: 400; }
.status-pill { padding: 4px 12px; border-radius: 20px; font-size: 11px; font-weight: 500;
               background: color-mix(in srgb, var(--accent2) 15%, transparent);
               color: var(--accent2); border: 1px solid color-mix(in srgb, var(--accent2) 30%, transparent); }
/* Content area */
.content { flex: 1; overflow-y: auto; padding: 24px; }
/* Chat */
.chat-wrap { display: flex; flex-direction: column; height: 100%; }
.messages { flex: 1; overflow-y: auto; padding: 24px; display: flex; flex-direction: column; gap: 16px; }
.msg { max-width: 78%; }
.msg.user { align-self: flex-end; }
.msg.sara { align-self: flex-start; }
.msg-bubble { padding: 12px 16px; border-radius: 16px; font-size: 14px; line-height: 1.65; }
.msg.user .msg-bubble { background: var(--accent); color: #fff; border-bottom-right-radius: 4px; }
.msg.sara .msg-bubble { background: var(--card); border: 1px solid var(--border);
                         border-bottom-left-radius: 4px; white-space: pre-wrap; }
.msg-meta { font-size: 11px; color: var(--muted); margin-top: 4px; padding: 0 4px; }
.msg.user .msg-meta { text-align: right; }
.sources-row { display: flex; gap: 6px; flex-wrap: wrap; margin-top: 8px; }
.source-chip { padding: 3px 10px; border-radius: 20px; font-size: 11px;
               background: var(--surface); border: 1px solid var(--border); color: var(--muted); }
.source-chip.url { border-color: color-mix(in srgb, var(--accent) 40%, transparent); color: var(--accent); }
.source-chip.pdf { border-color: color-mix(in srgb, var(--warn) 40%, transparent); color: var(--warn); }
.source-chip.text { border-color: color-mix(in srgb, var(--accent2) 40%, transparent); color: var(--accent2); }
/* Input */
.input-area { padding: 16px 24px; border-top: 1px solid var(--border);
              background: var(--surface); flex-shrink: 0; }
.input-row { display: flex; gap: 10px; align-items: flex-end; }
.input-box { flex: 1; background: var(--card); border: 1px solid var(--border);
             border-radius: 14px; padding: 12px 16px; color: var(--text);
             font-family: var(--sans); font-size: 14px; resize: none;
             min-height: 44px; max-height: 140px; line-height: 1.5;
             transition: border-color .2s; outline: none; }
.input-box:focus { border-color: var(--accent); }
.btn-send { width: 44px; height: 44px; border-radius: 12px; border: none;
            background: var(--accent); color: white; cursor: pointer;
            font-size: 18px; display: flex; align-items: center; justify-content: center;
            transition: all .15s; flex-shrink: 0; }
.btn-send:hover { background: #9180ff; transform: scale(1.05); }
.input-hints { display: flex; gap: 8px; margin-bottom: 10px; flex-wrap: wrap; }
.hint-chip { padding: 5px 12px; border-radius: 20px; font-size: 12px; cursor: pointer;
             background: var(--card); border: 1px solid var(--border); color: var(--muted);
             transition: all .15s; }
.hint-chip:hover { border-color: var(--accent); color: var(--text); }
/* Memory view */
.memory-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 12px; }
.mem-card { background: var(--card); border: 1px solid var(--border); border-radius: 12px;
            padding: 14px; cursor: pointer; transition: all .2s; }
.mem-card:hover { border-color: var(--accent); transform: translateY(-2px); }
.mem-type { font-size: 10px; font-weight: 600; letter-spacing: .08em; text-transform: uppercase;
            color: var(--muted); margin-bottom: 6px; }
.mem-type.url { color: var(--accent); }
.mem-type.pdf { color: var(--warn); }
.mem-type.text { color: var(--accent2); }
.mem-title { font-size: 13px; color: var(--text); margin-bottom: 4px;
             overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.mem-date { font-size: 11px; color: var(--muted); }
/* Wiki */
.wiki-col { display: flex; gap: 16px; }
.wiki-list { width: 240px; flex-shrink: 0; }
.wiki-cat { margin-bottom: 16px; }
.wiki-cat-label { font-size: 10px; font-weight: 600; letter-spacing: .1em;
                  text-transform: uppercase; color: var(--muted); margin-bottom: 8px; }
.wiki-page-item { padding: 8px 10px; border-radius: 8px; cursor: pointer;
                  font-size: 13px; color: var(--muted); transition: all .15s;
                  display: flex; align-items: center; gap: 8px; }
.wiki-page-item:hover { background: var(--card); color: var(--text); }
.wiki-page-item.active { background: var(--card); color: var(--accent); }
.wiki-content { flex: 1; background: var(--card); border: 1px solid var(--border);
                border-radius: 12px; padding: 20px; min-height: 300px; }
.wiki-content pre { font-family: var(--sans); white-space: pre-wrap; line-height: 1.7;
                    font-size: 14px; color: var(--text); }
/* Dump view */
.dump-zone { background: var(--card); border: 2px dashed var(--border);
             border-radius: 16px; padding: 32px; text-align: center;
             transition: all .2s; margin-bottom: 20px; }
.dump-zone:hover { border-color: var(--accent); }
.dump-zone h3 { font-family: var(--serif); font-size: 20px; font-weight: 400;
                color: var(--text); margin-bottom: 8px; }
.dump-zone p { font-size: 13px; color: var(--muted); }
.dump-input { width: 100%; background: var(--surface); border: 1px solid var(--border);
              border-radius: 12px; padding: 14px; color: var(--text);
              font-family: var(--sans); font-size: 14px; resize: vertical;
              min-height: 80px; margin-top: 16px; outline: none; }
.dump-input:focus { border-color: var(--accent); }
.btn { padding: 10px 20px; border-radius: 10px; border: 1px solid var(--border);
       background: var(--card); color: var(--text); cursor: pointer;
       font-family: var(--sans); font-size: 13px; transition: all .15s; }
.btn:hover { background: var(--border); }
.btn.primary { background: var(--accent); border-color: var(--accent); color: white; }
.btn.primary:hover { background: #9180ff; }
.entity-chips { display: flex; gap: 6px; flex-wrap: wrap; margin-top: 12px; }
.entity-chip { padding: 4px 10px; border-radius: 20px; font-size: 12px; font-weight: 500; }
.ec-person { background: color-mix(in srgb, var(--accent) 15%, transparent);
             color: var(--accent); border: 1px solid color-mix(in srgb, var(--accent) 30%, transparent); }
.ec-project { background: color-mix(in srgb, var(--accent2) 15%, transparent);
              color: var(--accent2); border: 1px solid color-mix(in srgb, var(--accent2) 30%, transparent); }
.ec-tag { background: color-mix(in srgb, var(--warn) 15%, transparent);
          color: var(--warn); border: 1px solid color-mix(in srgb, var(--warn) 30%, transparent); }
/* Alert banner */
.alert-banner { padding: 10px 16px; border-radius: 10px; font-size: 13px; margin-bottom: 12px; }
.alert-warn { background: color-mix(in srgb, var(--warn) 15%, transparent);
              color: var(--warn); border: 1px solid color-mix(in srgb, var(--warn) 30%, transparent); }
.alert-danger { background: color-mix(in srgb, var(--danger) 15%, transparent);
                color: var(--danger); border: 1px solid color-mix(in srgb, var(--danger) 30%, transparent); }
/* Stats */
.stats-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 10px; margin-bottom: 20px; }
.stat-card { background: var(--card); border: 1px solid var(--border); border-radius: 12px;
             padding: 16px; }
.stat-num { font-family: var(--mono); font-size: 28px; color: var(--text); margin-bottom: 4px; }
.stat-label { font-size: 11px; color: var(--muted); text-transform: uppercase; letter-spacing: .06em; }
/* Thinking animation */
.thinking { display: flex; gap: 5px; padding: 14px 16px; }
.thinking span { width: 7px; height: 7px; border-radius: 50%; background: var(--muted); }
.thinking span:nth-child(1) { animation: blink 1.2s .0s infinite; }
.thinking span:nth-child(2) { animation: blink 1.2s .2s infinite; }
.thinking span:nth-child(3) { animation: blink 1.2s .4s infinite; }
@keyframes blink { 0%,100%{opacity:.3} 50%{opacity:1} }
/* Mobile */
@media(max-width:700px){
  .shell{grid-template-columns:1fr}
  .sidebar{display:none}
}
.hidden{display:none}
</style>
</head>
<body>
<div class="shell">
  <!-- SIDEBAR -->
  <aside class="sidebar">
    <div class="logo">Sa<span>ra</span></div>
    <div class="nav-section">Navigate</div>
    <div class="nav-item active" onclick="showView('chat')" id="nav-chat">
      <div class="nav-dot"></div> Chat with Sara
    </div>
    <div class="nav-item" onclick="showView('dump')" id="nav-dump">
      <div class="nav-dot"></div> Dump memory
    </div>
    <div class="nav-item" onclick="showView('memory')" id="nav-memory">
      <div class="nav-dot"></div> Browse memory
    </div>
    <div class="nav-item" onclick="showView('wiki')" id="nav-wiki">
      <div class="nav-dot"></div> Wiki pages
    </div>
    <div class="nav-section">Status</div>
    <div class="quota-mini" id="quota-mini">
      <div class="quota-label">Groq API today</div>
      <div class="quota-bar-wrap"><div class="quota-bar" id="qbar" style="width:0%;background:var(--accent2)"></div></div>
      <div class="quota-text" id="qtext">Loading...</div>
    </div>
  </aside>

  <!-- MAIN -->
  <main class="main">

    <!-- CHAT VIEW -->
    <div id="view-chat" class="chat-wrap">
      <div class="topbar">
        <h2>Chat</h2>
        <span class="status-pill" id="sara-status">Sara is ready</span>
      </div>
      <div class="messages" id="messages">
        <div class="msg sara">
          <div class="msg-bubble">Sara: Hey! I'm Sara — your personal AI memory. Dump anything into me (links, notes, PDFs, ideas) and ask me anything later. What would you like to do?</div>
          <div class="msg-meta">Just now</div>
        </div>
      </div>
      <div class="input-area">
        <div class="input-hints" id="hints">
          <div class="hint-chip" onclick="setHint('Show me everything I saved today')">What did I save today?</div>
          <div class="hint-chip" onclick="setHint('Show all my saved links with titles')">All my links</div>
          <div class="hint-chip" onclick="setHint('What AI or ML stuff do I have?')">AI/ML resources</div>
          <div class="hint-chip" onclick="setHint('Show upcoming dates and reminders')">Reminders</div>
        </div>
        <div class="input-row">
          <textarea class="input-box" id="chat-input" placeholder="Ask Sara anything..." rows="1"
            onkeydown="if(event.key==='Enter'&&!event.shiftKey){event.preventDefault();sendChat()}"></textarea>
          <button class="btn-send" onclick="sendChat()">&#10148;</button>
        </div>
      </div>
    </div>

    <!-- DUMP VIEW -->
    <div id="view-dump" class="hidden">
      <div class="topbar"><h2>Dump memory</h2></div>
      <div class="content">
        <div id="dump-alerts"></div>
        <div class="dump-zone">
          <h3>Drop anything into Sara</h3>
          <p>Paste a URL, file path, note, birthday, link — anything at all</p>
          <textarea class="dump-input" id="dump-input"
            placeholder="https://example.com/article&#10;or: /path/to/file.pdf&#10;or: Met Priya today, she works at Google, birthday April 20"></textarea>
          <div style="margin-top:12px;display:flex;gap:8px">
            <button class="btn primary" onclick="doDump()">Store in Sara</button>
            <button class="btn" onclick="document.getElementById('dump-input').value=''">Clear</button>
          </div>
        </div>
        <div id="dump-result"></div>
        <div class="dump-zone" style="margin-top:16px">
          <p style="font-size:13px;color:var(--muted)">Recent dumps (last 24h)</p>
          <div id="recent-dumps" style="margin-top:12px;text-align:left"></div>
        </div>
      </div>
    </div>

    <!-- MEMORY VIEW -->
    <div id="view-memory" class="hidden">
      <div class="topbar"><h2>Memory</h2></div>
      <div class="content">
        <div class="stats-grid" id="stats-grid"></div>
        <div style="display:flex;gap:8px;margin-bottom:16px;flex-wrap:wrap">
          <button class="btn primary" onclick="loadMemory('all')">All</button>
          <button class="btn" onclick="loadMemory('url')">Links</button>
          <button class="btn" onclick="loadMemory('pdf')">PDFs</button>
          <button class="btn" onclick="loadMemory('text')">Notes</button>
        </div>
        <div class="memory-grid" id="memory-grid"></div>
      </div>
    </div>

    <!-- WIKI VIEW -->
    <div id="view-wiki" class="hidden">
      <div class="topbar"><h2>Wiki</h2></div>
      <div class="content">
        <div class="wiki-col">
          <div class="wiki-list" id="wiki-list"></div>
          <div class="wiki-content">
            <pre id="wiki-content-text">Select a page from the left to read it.</pre>
          </div>
        </div>
      </div>
    </div>

  </main>
</div>

<script>
let chatHistory = [];
let statusData  = {};

async function api(path, method='GET', body=null) {
  const opts = { method, headers: {'Content-Type':'application/json'} };
  if (body) opts.body = JSON.stringify(body);
  const r = await fetch(path, opts);
  return r.json();
}

function showView(v) {
  ['chat','dump','memory','wiki'].forEach(n => {
    document.getElementById('view-'+n).classList.toggle('hidden', n!==v);
    document.getElementById('nav-'+n).classList.toggle('active', n===v);
  });
  if(v==='memory') loadMemory('all');
  if(v==='wiki')   loadWiki();
  if(v==='dump')   loadRecent();
}

function setHint(text) {
  document.getElementById('chat-input').value = text;
  sendChat();
}

async function sendChat() {
  const inp   = document.getElementById('chat-input');
  const text  = inp.value.trim();
  if (!text) return;
  inp.value   = '';
  appendMsg('user', text, []);
  chatHistory.push({role:'user', content:text});
  appendThinking();
  try {
    const d = await api('/ask','POST',{text, history: chatHistory.slice(-8)});
    removeThinking();
    appendMsg('sara', d.answer, d.sources || []);
    chatHistory.push({role:'assistant', content:d.answer});
    updateQuota(d.quota);
  } catch(e) {
    removeThinking();
    appendMsg('sara','Sara: Something went wrong — check your Groq key in .env',[]);
  }
}

function appendMsg(role, text, sources) {
  const msgs = document.getElementById('messages');
  const el   = document.createElement('div');
  el.className = `msg ${role}`;
  const time = new Date().toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'});
  let srcs = '';
  if (sources.length) {
    srcs = '<div class="sources-row">' +
      sources.map(s=>`<span class="source-chip ${s.source_type}">${s.source_type} · ${s.timestamp?.slice(0,10)||''}</span>`).join('') +
      '</div>';
  }
  el.innerHTML = `
    <div class="msg-bubble">${escapeHtml(text)}</div>
    ${srcs}
    <div class="msg-meta">${time}</div>`;
  msgs.appendChild(el);
  msgs.scrollTop = msgs.scrollHeight;
}

let thinkId = null;
function appendThinking() {
  const msgs = document.getElementById('messages');
  const el   = document.createElement('div');
  el.className = 'msg sara'; el.id = 'thinking-msg';
  el.innerHTML = '<div class="msg-bubble"><div class="thinking"><span></span><span></span><span></span></div></div>';
  msgs.appendChild(el); msgs.scrollTop = msgs.scrollHeight;
}
function removeThinking() {
  const el = document.getElementById('thinking-msg');
  if (el) el.remove();
}

async function doDump() {
  const content = document.getElementById('dump-input').value.trim();
  if (!content) return;
  document.getElementById('dump-result').innerHTML =
    '<p style="color:var(--muted);font-size:13px;padding:8px 0">Storing...</p>';
  try {
    const d = await api('/dump','POST',{content});
    let chips = '';
    const ent = d.entities || {};
    (ent.people||[]).forEach(p  => chips += `<span class="entity-chip ec-person">${p}</span>`);
    (ent.projects||[]).forEach(p=> chips += `<span class="entity-chip ec-project">${p}</span>`);
    (ent.tags||[]).forEach(t    => chips += `<span class="entity-chip ec-tag">${t}</span>`);
    document.getElementById('dump-result').innerHTML = `
      <div style="background:var(--card);border:1px solid var(--border);border-radius:12px;padding:16px;margin-top:4px">
        <p style="font-size:13px;color:var(--accent2);margin-bottom:8px">
          Stored ${d.chunks} chunk${d.chunks!==1?'s':''} — ${d.source_type} · total memory: ${d.total_db} entries
        </p>
        ${chips ? '<div class="entity-chips">'+chips+'</div>' : ''}
      </div>`;
    updateQuota(d.quota);
    loadRecent();
  } catch(e) {
    document.getElementById('dump-result').innerHTML =
      '<p style="color:var(--danger);font-size:13px;padding:8px 0">Error storing. Check your Groq API key.</p>';
  }
}

async function loadRecent() {
  const d = await api('/recent');
  const items = d.items || [];
  const el = document.getElementById('recent-dumps');
  if (!items.length) { el.innerHTML = '<p style="color:var(--muted);font-size:13px">Nothing yet today.</p>'; return; }
  const seen = new Set();
  el.innerHTML = items.slice(0,8).map(it => {
    const src = it.source||'note';
    if (seen.has(src)) return '';
    seen.add(src);
    const type = it.source_type||'text';
    const title = it.title || src.slice(0,60) || 'note';
    const date  = (it.timestamp||'').slice(0,10);
    return `<div class="mem-card" style="margin-bottom:8px">
      <div class="mem-type ${type}">${type}</div>
      <div class="mem-title">${escapeHtml(title)}</div>
      <div class="mem-date">${date}</div>
    </div>`;
  }).join('');
}

async function loadMemory(type) {
  let items = [];
  if (type === 'all') {
    const d = await api('/recent?hours=999999');
    items = d.items||[];
  } else {
    const d = await api(`/memory/${type==='url'?'links':type+'s'}`);
    items = d.items||[];
  }
  const grid = document.getElementById('memory-grid');
  grid.innerHTML = items.slice(0,40).map(it => {
    const t = it.source_type||'text';
    const title = it.title || it.source?.slice(0,50) || 'note';
    const date  = (it.timestamp||'').slice(0,10);
    return `<div class="mem-card">
      <div class="mem-type ${t}">${t}</div>
      <div class="mem-title" title="${escapeHtml(it.source||'')}">${escapeHtml(title)}</div>
      <div class="mem-date">${date}</div>
    </div>`;
  }).join('') || '<p style="color:var(--muted)">Nothing stored yet.</p>';

  const s = statusData;
  document.getElementById('stats-grid').innerHTML = `
    <div class="stat-card"><div class="stat-num">${s.total||0}</div><div class="stat-label">Total chunks</div></div>
    <div class="stat-card"><div class="stat-num">${s.recent||0}</div><div class="stat-label">Added today</div></div>
    <div class="stat-card"><div class="stat-num">${s.wiki_total||0}</div><div class="stat-label">Wiki pages</div></div>
  `;
}

async function loadWiki() {
  const d  = await api('/wiki');
  const el = document.getElementById('wiki-list');
  let html = '';
  for (const [cat, pages] of Object.entries(d)) {
    if (!pages.length) continue;
    html += `<div class="wiki-cat"><div class="wiki-cat-label">${cat}</div>`;
    pages.forEach(p => {
      html += `<div class="wiki-page-item" onclick="readWiki('${cat}','${p.name}',this)">
        <div class="nav-dot"></div> ${p.name}
      </div>`;
    });
    html += '</div>';
  }
  el.innerHTML = html || '<p style="color:var(--muted);font-size:13px">No wiki pages yet. Dump something mentioning a person or project!</p>';
}

async function readWiki(cat, name, el) {
  document.querySelectorAll('.wiki-page-item').forEach(e => e.classList.remove('active'));
  el.classList.add('active');
  const d = await api('/wiki/read','POST',{category:cat, name});
  document.getElementById('wiki-content-text').textContent = d.content || 'Empty page.';
}

function updateQuota(q) {
  if (!q) return;
  const g    = q.groq;
  const pct  = g.pct || 0;
  const bar  = document.getElementById('qbar');
  const text = document.getElementById('qtext');
  bar.style.width      = Math.min(pct,100)+'%';
  bar.style.background = pct>=95?'var(--danger)':pct>=75?'var(--warn)':'var(--accent2)';
  text.textContent     = `${g.used} / ${g.limit} (${pct}%)`;
  const alerts = q.alerts || [];
  const urgent = alerts.filter(a => a.pct >= 0.75);
  const dumpAl = document.getElementById('dump-alerts');
  if (dumpAl) {
    dumpAl.innerHTML = urgent.map(a =>
      `<div class="alert-banner ${a.pct>=0.95?'alert-danger':'alert-warn'}">${a.label} — ${a.service}</div>`
    ).join('');
  }
}

async function loadStatus() {
  const d = await api('/status');
  statusData = {
    total: d.total_entries, recent: d.recent_24h,
    wiki_total: Object.values(d.wiki||{}).reduce((a,b)=>a+(b.length||0),0),
  };
  updateQuota(d.quota);
  const pill = document.getElementById('sara-status');
  if (d.quota?.healthy === false) {
    pill.textContent = 'Quota warning'; pill.style.color='var(--warn)';
  }
}

function escapeHtml(s) {
  return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
}

loadStatus();
setInterval(loadStatus, 30000);
</script>
</body>
</html>"""

if __name__ == "__main__":
    import uvicorn
    print("""
╔══════════════════════════════════════╗
║   Sara is starting up...             ║
║   Open http://localhost:8000         ║
╚══════════════════════════════════════╝
""")
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=False)
