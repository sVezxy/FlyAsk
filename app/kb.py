"""Knowledge base: FAISS index over data/docs/*.jsonl.

Build:   python -m app.ingest
Search:  search('pharmacy', category='service')
"""
import logging
from functools import lru_cache

from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_openai import OpenAIEmbeddings

from app.config import EMBED_MODEL, INDEX_DIR, LLM_API_KEY, LLM_BASE_URL, MAX_DISTANCE, TOP_K
from app.sources import load_docs

log = logging.getLogger(__name__)


def get_embeddings() -> Embeddings:
    return OpenAIEmbeddings(
        model=EMBED_MODEL,
        base_url=LLM_BASE_URL,
        api_key=LLM_API_KEY,
        # IMPORTANT for non-OpenAI servers: send plain text, not OpenAI token ids
        check_embedding_ctx_length=False,
    )


def build_index(embeddings: Embeddings | None = None) -> FAISS:
    """data/docs/*.jsonl -> FAISS index saved to INDEX_DIR."""
    docs = [
        Document(
            page_content=f"{d['title']}. {d['text']}",
            metadata={
                'id': d['id'],
                'category': d['category'],
                'airport': d.get('airport', 'KSC'),
                'updated': d['updated'],
            },
        )
        for d in load_docs()
    ]
    store = FAISS.from_documents(docs, embeddings or get_embeddings(), normalize_L2=True)
    store.save_local(INDEX_DIR)
    return store


@lru_cache
def get_store() -> FAISS:
    """Load the saved index once and reuse it."""
    return FAISS.load_local(
        INDEX_DIR, get_embeddings(), allow_dangerous_deserialization=True, normalize_L2=True
    )


def search(query: str, category: str | None = None,
           store: FAISS | None = None) -> list[tuple[Document, float]]:
    """Closest documents (optionally only one category), dropping those beyond MAX_DISTANCE.

    Returns (document, distance) pairs; smaller distance = closer.
    """
    flt = {'category': category} if category else None
    hits = (store or get_store()).similarity_search_with_score(query, k=TOP_K, filter=flt)
    # Use these numbers to calibrate MAX_DISTANCE
    log.info('search %r [%s] -> %s', query, category or 'all',
             [(d.metadata['id'], round(float(s), 3)) for d, s in hits])
    return [(doc, dist) for doc, dist in hits if dist < MAX_DISTANCE]
