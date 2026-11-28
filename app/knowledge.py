"""Knowledge base: EU rules documents (data/<ICAO>/docs/*.jsonl) + FAISS search.

Build the index once (and after any data change, then restart the server):
    python -m app.knowledge
"""
import json
import logging
from pathlib import Path

from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_openai import OpenAIEmbeddings

from app.settings import (
    DOCS_DIR, EMBED_MODEL, INDEX_DIR, LLM_API_KEY, LLM_BASE_URL, MAX_DISTANCE, TOP_K,
)

log = logging.getLogger(__name__)


def load_docs() -> list[dict]:
    """Read every JSON line from data/<ICAO>/docs/*.jsonl."""
    docs = []
    for path in sorted(Path(DOCS_DIR).glob('*.jsonl')):
        with open(path, encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    docs.append(json.loads(line))
    return docs


# id -> {title, url, updated}: shown to passengers when a document supports an answer
DOC_SOURCES = {
    doc['id']: {'title': doc['title'], 'url': doc['url'], 'updated': doc['updated']}
    for doc in load_docs()
}


def get_embeddings() -> OpenAIEmbeddings:
    """Embedding model on Perun (OpenAI-compatible API)."""
    return OpenAIEmbeddings(
        model=EMBED_MODEL,
        base_url=LLM_BASE_URL,
        api_key=LLM_API_KEY,
        check_embedding_ctx_length=False,
    )


def build_index() -> FAISS:
    """Embed every document and save the FAISS index to INDEX_DIR."""
    documents = [
        Document(
            page_content=f"{doc['title']}. {doc['text']}",
            metadata={
                'id': doc['id'],
                'category': doc['category'],
                'title': doc['title'],
                'updated': doc['updated'],
            },
        )
        for doc in load_docs()
    ]
    store = FAISS.from_documents(documents, get_embeddings(), normalize_L2=True)
    store.save_local(INDEX_DIR)
    return store


_store = None


def get_store() -> FAISS:
    """Load the saved FAISS index once and reuse it."""
    global _store
    if _store is None:
        _store = FAISS.load_local(
            INDEX_DIR, get_embeddings(), allow_dangerous_deserialization=True, normalize_L2=True
        )
    return _store


def search(query: str, category: str) -> list[tuple[Document, float]]:
    """Return TOP_K documents of `category` closer than MAX_DISTANCE."""
    hits = get_store().similarity_search_with_score(query, k=TOP_K, filter={'category': category})
    log.info('search %r [%s] -> %s', query, category,
             [(doc.metadata['id'], round(float(dist), 3)) for doc, dist in hits])
    return [(doc, dist) for doc, dist in hits if dist < MAX_DISTANCE]


if __name__ == '__main__':
    index = build_index()
    print(f'Index built: {index.index.ntotal} documents')
