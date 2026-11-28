"""Build the FAISS index from data/docs/*.jsonl.

Usage:  python -m app.ingest
Run again every time the data changes, then restart the server.
"""
from app.kb import build_index

if __name__ == '__main__':
    store = build_index()
    print(f'Index built: {store.index.ntotal} chunks')
