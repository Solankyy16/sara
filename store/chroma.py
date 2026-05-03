"""
ChromaDB vector store.
Handles embedding + storage + semantic search.
"""
import chromadb
from chromadb.utils import embedding_functions
import monitor
from config import CHROMA_PATH
from ingest.universal import Chunk

_embed_fn = embedding_functions.DefaultEmbeddingFunction()

_client = chromadb.PersistentClient(path=str(CHROMA_PATH))
_col    = _client.get_or_create_collection(
    name="sara_memory",
    embedding_function=_embed_fn,
    metadata={"hnsw:space": "cosine"},
)

def store(chunks: list[Chunk]) -> int:
    if not chunks:
        return count()
    _col.upsert(
        ids        = [c.id for c in chunks],
        documents  = [c.text for c in chunks],
        metadatas  = [{
            "source":      c.source,
            "source_type": c.source_type,
            "timestamp":   c.timestamp,
            "title":       c.title,
        } for c in chunks],
    )
    total = count()
    monitor.update_chroma(total)
    monitor.check_disk()
    return total

def search(query: str, n: int = 6) -> list[dict]:
    if count() == 0:
        return []
    n = min(n, count())
    r = _col.query(query_texts=[query], n_results=n)
    results = []
    for doc, meta, dist in zip(r["documents"][0],
                                r["metadatas"][0],
                                r["distances"][0]):
        results.append({
            "text":        doc,
            "source":      meta.get("source", ""),
            "source_type": meta.get("source_type", ""),
            "timestamp":   meta.get("timestamp", ""),
            "title":       meta.get("title", ""),
            "relevance":   round((1 - dist) * 100, 1),
        })
    return results

def count() -> int:
    return _col.count()

def recent(hours: int = 24) -> list[dict]:
    from datetime import datetime, timedelta
    cutoff = (datetime.now() - timedelta(hours=hours)).isoformat()
    try:
        r = _col.get(
            where={"timestamp": {"$gte": cutoff}},
            include=["documents", "metadatas"],
        )
        return [{"text": d, **m}
                for d, m in zip(r["documents"], r["metadatas"])]
    except Exception:
        return []

def get_by_type(source_type: str, limit: int = 20) -> list[dict]:
    try:
        r = _col.get(
            where={"source_type": source_type},
            include=["documents", "metadatas"],
            limit=limit,
        )
        return [{"text": d, **m}
                for d, m in zip(r["documents"], r["metadatas"])]
    except Exception:
        return []
