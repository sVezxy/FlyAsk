"""Run all test questions against a running server.

Usage:  uvicorn app.main:app   (in another terminal)
        python eval/run_eval.py
"""
import json

import requests

URL = 'http://localhost:8000/ask'


def main() -> None:
    with open('eval/questions.json', encoding='utf-8') as f:
        cases = json.load(f)

    passed = 0
    for case in cases:
        try:
            r = requests.post(URL, json={'question': case['question'], 'lang': case['lang']}, timeout=180)
            r.raise_for_status()
            data = r.json()
        except requests.RequestException as error:   # one slow question must not stop the whole run
            print(f"ERROR [{case['lang']}] {case['question']}: {error}")
            continue
        ids = [s['id'] for s in data['sources']]
        got = 'answer' if ids else 'dont_know'
        ok = got == case['expect']
        # "source": the answer must cite a source whose id starts with it, e.g. "osm-",
        # or with one of them if it is a list
        if ok and 'source' in case:
            prefixes = case['source'] if isinstance(case['source'], list) else [case['source']]
            ok = any(i.startswith(prefix) for i in ids for prefix in prefixes)
        passed += ok
        print(f"{'PASS' if ok else 'FAIL'}  [{case['lang']}] {case['question']}")
        print(f"      -> {data['answer'][:160]}  sources={ids}")
    print(f'\n{passed}/{len(cases)} passed')


if __name__ == '__main__':
    main()
