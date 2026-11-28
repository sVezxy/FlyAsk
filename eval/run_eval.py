"""Run all test questions against a running server.

Usage:  uvicorn app.api:app   (in another terminal)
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
        r = requests.post(URL, json={'question': case['question'], 'lang': case['lang']}, timeout=60)
        r.raise_for_status()
        data = r.json()
        got = 'answer' if data['sources'] else 'dont_know'
        ok = got == case['expect']
        passed += ok
        print(f"{'PASS' if ok else 'FAIL'}  [{case['lang']}] {case['question']}")
        print(f"      -> {data['answer'][:100]}  sources={[s['id'] for s in data['sources']]}")
    print(f'\n{passed}/{len(cases)} passed')


if __name__ == '__main__':
    main()
