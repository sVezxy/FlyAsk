// End-to-end: voice input in the chat (Web Speech API), in a real headless Chrome (no npm deps).
// Headless Chrome has no microphone, so a fake SpeechRecognition "says" a given text;
// /ask is intercepted in the page, so no LLM is called.
// Needs the server running:  uvicorn app.main:app --port 8000
//   BASE=http://127.0.0.1:8000 node eval/test_frontend_voice.mjs
import assert from 'node:assert/strict';
import { after, before, test } from 'node:test';

import { launch } from './cdp.mjs';

let page; let errors; let close; let fakeId;

// window.__voice controls the fake: what is said, an error to raise, or wait for a manual stop.
const FAKE_SPEECH = `
  window.__voice = { said: 'Where is the pharmacy?', error: null, manualStop: false, recs: [] };
  window.__asked = [];
  class FakeRecognition {
    constructor() { window.__voice.recs.push(this); }
    start() {
      const v = window.__voice;
      setTimeout(() => {
        if (v.error) { this.onerror?.({ error: v.error }); this.onend?.(); return; }
        const part = v.said.split(' ').slice(0, 2).join(' ');
        this.onresult?.({ results: [Object.assign([{ transcript: part }], { isFinal: false })] });
        v.interim = document.getElementById('question').value;
        if (v.manualStop) return;                       // wait for stop()
        setTimeout(() => {
          this.onresult?.({ results: [Object.assign([{ transcript: v.said }], { isFinal: true })] });
          this.onend?.();
        }, 100);
      }, 100);
    }
    stop() { this.onend?.(); }
    abort() { this.onerror?.({ error: 'aborted' }); this.onend?.(); }
  }
  window.SpeechRecognition = FakeRecognition;
  window.webkitSpeechRecognition = FakeRecognition;
  const realFetch = window.fetch;
  window.fetch = (url, opts) => {
    if (String(url).endsWith('/ask')) {
      window.__asked.push(JSON.parse(opts.body));
      return Promise.resolve(new Response(JSON.stringify({ answer: 'fake answer', sources: [] }),
        { headers: { 'Content-Type': 'application/json' } }));
    }
    return realFetch(url, opts);
  };
`;

before(async () => {
  ({ page, errors, close } = await launch(9334));
  fakeId = await page.addInitScript(FAKE_SPEECH);
});
after(() => close?.());

async function openKsc(lang = 'en') {
  await page.open('/');
  await page.eval(`localStorage.setItem('lang', '${lang}')`);
  await page.open('/airport.html?airport=KSC');
  await page.until(`document.querySelector('[data-lang-seg] [data-lang-local]:not([hidden])') && !document.getElementById('mic').hidden`);
}
const click = () => page.eval(`document.getElementById('mic').click()`);
const micOn = () => page.eval(`document.getElementById('mic').classList.contains('on')`);

test('speak -> text appears in the field while speaking -> sent as a question in English', async () => {
  await openKsc('en');
  await click();
  assert.equal(await micOn(), true);
  assert.equal(await page.eval(`document.getElementById('question').placeholder`), 'Listening… speak now');
  await page.until('window.__asked.length === 1');
  assert.equal(await page.eval('window.__voice.interim'), 'Where is');          // typed while speaking
  assert.deepEqual(await page.eval('window.__asked[0]'), { question: 'Where is the pharmacy?', lang: 'en', flight: null, airport: 'KSC' });
  assert.equal(await page.eval('window.__voice.recs[0].lang'), 'en-GB');
  assert.equal(await micOn(), false);
  assert.equal(await page.eval(`document.getElementById('question').value`), '');
  await page.until(`[...document.querySelectorAll('#chat-body .msg-user')].some((m) => m.textContent === 'Where is the pharmacy?')`);
  await page.until(`[...document.querySelectorAll('#chat-body .msg-bot')].some((m) => m.textContent.includes('fake answer'))`);
});

test('recognition and the question use the chosen site language (Slovak)', async () => {
  await openKsc('sk');
  await page.eval(`window.__voice.said = 'Kde je lekáreň?'`);
  await click();
  await page.until('window.__asked.length === 1');
  assert.equal(await page.eval('window.__voice.recs[0].lang'), 'sk-SK');
  assert.equal(await page.eval('window.__asked[0].lang'), 'sk');
  assert.equal(await page.eval('window.__asked[0].question'), 'Kde je lekáreň?');
  assert.match(await page.eval(`document.getElementById('mic').title`), /Hlasový vstup/);
});

test('second click stops listening and sends what was heard so far', async () => {
  await openKsc('en');
  await page.eval('window.__voice.manualStop = true');
  await click();
  await page.until(`window.__voice.interim === 'Where is'`);
  assert.equal(await micOn(), true);
  await click();
  await page.until('window.__asked.length === 1');
  assert.equal(await page.eval('window.__asked[0].question'), 'Where is');
  assert.equal(await micOn(), false);
});

test('microphone blocked: a clear hint, nothing is sent', async () => {
  await openKsc('en');
  await page.eval(`window.__voice.error = 'not-allowed'`);
  await click();
  await page.until(`document.getElementById('question').placeholder.includes('blocked')`);
  assert.equal(await micOn(), false);
  assert.equal(await page.eval('window.__asked.length'), 0);
});

test('nothing heard: hint, nothing sent', async () => {
  await openKsc('en');
  await page.eval(`window.__voice.error = 'no-speech'`);
  await click();
  await page.until(`document.getElementById('question').placeholder.startsWith('Didn’t hear')`);
  assert.equal(await page.eval('window.__asked.length'), 0);
});

test('switching the language while listening stops recognition without an error hint', async () => {
  await openKsc('en');
  await page.eval('window.__voice.manualStop = true');
  await click();
  await page.until(`window.__voice.interim === 'Where is'`);
  await page.eval(`[...document.querySelectorAll('[data-lang-seg] button')].find((b) => b.textContent === 'SK').click()`);
  await page.until(`document.documentElement.lang === 'sk'`);
  assert.equal(await micOn(), false);
  assert.equal(await page.eval(`document.getElementById('question').placeholder`), 'Opýtajte sa na čokoľvek…');
  assert.equal(await page.eval('window.__asked.length'), 0);
});

test('browser without speech recognition (Firefox): no mic button, chat still works', async () => {
  await page.removeInitScript(fakeId);
  const noSpeech = await page.addInitScript('delete window.SpeechRecognition; delete window.webkitSpeechRecognition;');
  await page.open('/airport.html?airport=KSC');
  await page.until(`document.querySelector('#help .tile')`);
  assert.equal(await page.eval(`document.getElementById('mic').hidden`), true);
  assert.equal(await page.eval(`getComputedStyle(document.getElementById('mic')).display`), 'none');
  await page.removeInitScript(noSpeech);
});

test('no JavaScript errors in the console', () => {
  assert.deepEqual(errors.filter((e) => !/404 \(Not Found\)|status of 404/.test(e)), []);
});
