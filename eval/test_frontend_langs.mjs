// End-to-end: the site language per airport country in a real headless Chrome (no npm deps).
// Needs the server running:  uvicorn app.main:app --port 8000
//   BASE=http://127.0.0.1:8000 node eval/test_frontend_langs.mjs
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { after, before, test } from 'node:test';

const BASE = process.env.BASE || 'http://127.0.0.1:8000';
const CHROME = process.env.CHROME || 'google-chrome';
const PORT = 9333;
const CYRILLIC = /[А-Яа-яЄєІіЇїҐґ]+/g;
const TAXI = /таксі|taxi|taxík|taksówk/i;

let chrome; let profile; let page;
const errors = [];

class Page {
  constructor(ws) {
    this.ws = ws; this.id = 0; this.wait = new Map();
    ws.onmessage = ({ data }) => {
      const m = JSON.parse(data);
      if (m.id && this.wait.has(m.id)) { this.wait.get(m.id)(m); this.wait.delete(m.id); }
      if (m.method === 'Runtime.exceptionThrown') errors.push(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text);
      if (m.method === 'Runtime.consoleAPICalled' && m.params.type === 'error') errors.push(m.params.args.map((a) => a.value ?? a.description).join(' '));
      if (m.method === 'Log.entryAdded' && m.params.entry.level === 'error' && !/favicon/.test(m.params.entry.url || '')) {
        errors.push(`${m.params.entry.text} ${m.params.entry.url || ''}`);
      }
    };
  }
  send(method, params = {}) {
    const id = ++this.id;
    this.ws.send(JSON.stringify({ id, method, params }));
    return new Promise((res) => this.wait.set(id, res));
  }
  async eval(expr) {
    const r = await this.send('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true });
    if (r.result.exceptionDetails) throw new Error(`${expr}: ${r.result.exceptionDetails.exception?.description}`);
    return r.result.result.value;
  }
  async until(expr, ms = 15000) {
    const end = Date.now() + ms;
    while (Date.now() < end) {
      if (await this.eval(expr).catch(() => false)) return;
      await new Promise((r) => setTimeout(r, 150));
    }
    throw new Error(`timeout: ${expr}`);
  }
  async open(path) {
    await this.send('Page.navigate', { url: BASE + path });
    await this.until('document.readyState === "complete"');
  }
}

before(async () => {
  profile = mkdtempSync(join(tmpdir(), 'flyask-chrome-'));
  chrome = spawn(CHROME, ['--headless=new', `--remote-debugging-port=${PORT}`, `--user-data-dir=${profile}`,
    '--no-first-run', '--no-default-browser-check', '--disable-gpu', 'about:blank'], { stdio: 'ignore' });
  let target;
  for (let i = 0; i < 50 && !target; i++) {
    await new Promise((r) => setTimeout(r, 200));
    target = await fetch(`http://127.0.0.1:${PORT}/json/new?about:blank`, { method: 'PUT' }).then((r) => r.json()).catch(() => null);
  }
  const ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((r) => { ws.onopen = r; });
  page = new Page(ws);
  await page.send('Runtime.enable');
  await page.send('Log.enable');
  await page.send('Page.enable');
});

after(() => {
  chrome?.kill();
  try { rmSync(profile, { recursive: true, force: true }); } catch { /* chrome may still hold files */ }
});

const state = () => page.eval(`({
  lang: document.documentElement.lang,
  buttons: [...document.querySelectorAll('[data-lang-seg] button')].filter((b) => !b.hidden).map((b) => b.textContent),
  on: document.querySelector('[data-lang-seg] button.on')?.textContent,
})`);
// Visible text of the page, minus what comes from data sources (place/rule names), the chat log
// and the language switch itself (its "УКР" label is meant to stay).
const pageText = (skip = '') => page.eval(`(() => {
  const clone = document.body.cloneNode(true);
  clone.querySelectorAll('script, [data-lang-seg], .place b, .place .tx span, #chat-body .msg-user${skip}').forEach((n) => n.remove());
  return clone.innerText;
})()`);
const clickLang = (label) => page.eval(`[...document.querySelectorAll('[data-lang-seg] button')].find((b) => b.textContent === '${label}').click()`);
const pageReady = () => page.until(`document.querySelector('#help .tile') && document.querySelector('#board table, #board .err-text, #board .board-sub') && document.querySelector('[data-lang-seg] [data-lang-local]:not([hidden])')`);

async function openAirport(iata) {
  await page.open(`/airport.html?airport=${iata}`);
  await pageReady();
}

async function checkTranslated(iata, label, lang) {
  await clickLang(label);
  await page.until(`document.documentElement.lang === '${lang}'`);
  await page.until(`!document.querySelector('#nowopen .loading')`);
  const s = await state();
  assert.equal(s.on, label);
  // every tab: no Ukrainian text left (data from the database is excluded above)
  for (const tab of ['home', 'services', 'rules', 'city', 'help']) {
    const shown = await page.eval(`(() => { const b = document.querySelector('.tab[data-tab="${tab}"]'); if (b.hidden) return false; b.click(); return true; })()`);
    if (!shown) continue;
    await page.until(`!document.querySelector('#nowopen .loading')`);
    const text = await pageText();
    assert.deepEqual(text.match(CYRILLIC) || [], [], `${iata}/${lang}/${tab}: Ukrainian text left`);
    assert.doesNotMatch(text, TAXI, `${iata}/${lang}/${tab}: taxi`);
  }
  await page.eval(`document.querySelector('.tab[data-tab="home"]').click()`);
}

test('KSC: English by default, Slovak offered but not switched on; full page in Slovak after a click', async () => {
  await openAirport('KSC');
  let s = await state();
  assert.deepEqual(s.buttons, ['EN', 'УКР', 'SK']);
  assert.equal(s.on, 'EN');
  assert.equal(s.lang, 'en');
  const first = await pageText();
  assert.deepEqual(first.match(CYRILLIC) || [], [], 'first visit is all English');
  assert.doesNotMatch(first, TAXI);
  await checkTranslated('KSC', 'SK', 'sk');
  assert.equal(await page.eval(`document.querySelector('.tab[data-tab="home"]').textContent.trim()`), 'Úvod');
  s = await state();
  assert.equal(s.lang, 'sk');
});

test('BTS (Slovakia): SK kept from KSC', async () => {
  await openAirport('BTS');
  const s = await state();
  assert.deepEqual(s.buttons, ['EN', 'УКР', 'SK']);
  assert.equal(s.on, 'SK');                 // chosen at KSC, same country
  assert.equal(s.lang, 'sk');
});

test('VIE (Austria): DE offered; SK chosen before is not offered, so English; German after a click', async () => {
  await openAirport('VIE');
  let s = await state();
  assert.deepEqual(s.buttons, ['EN', 'УКР', 'DE']);
  assert.equal(s.on, 'EN');
  await checkTranslated('VIE', 'DE', 'de');
  s = await state();
  assert.equal(s.lang, 'de');
});

test('KRK (Poland): PL offered, DE from Vienna falls back to English; Polish after a click', async () => {
  await openAirport('KRK');
  const s = await state();
  assert.deepEqual(s.buttons, ['EN', 'УКР', 'PL']);
  assert.equal(s.on, 'EN');
  assert.equal(await page.eval(`localStorage.getItem('lang')`), 'de');   // kept for Vienna
  await checkTranslated('KRK', 'PL', 'pl');
});

test('KRK in Ukrainian, then Vienna stays Ukrainian', async () => {
  await clickLang('УКР');
  await page.until(`document.documentElement.lang === 'uk'`);
  assert.equal(await page.eval(`document.querySelector('#help h2').textContent`), 'Чим допомогти?');
  await openAirport('VIE');
  assert.equal((await state()).on, 'УКР');
});

test('chat question goes with the chosen language', async () => {
  await openAirport('KRK');
  await clickLang('PL');
  const sent = await page.eval(`(async () => {
    let body = null;
    const orig = window.fetch;
    window.fetch = (url, opts) => { if (String(url).endsWith('/ask')) { body = JSON.parse(opts.body); return Promise.resolve(new Response('{"answer":"ok","sources":[]}', { headers: { 'Content-Type': 'application/json' } })); } return orig(url, opts); };
    document.querySelector('#suggest .chip').click();
    await new Promise((r) => setTimeout(r, 300));
    window.fetch = orig;
    return body;
  })()`);
  assert.equal(sent.lang, 'pl');
  assert.equal(sent.airport, 'KRK');
  assert.match(sent.question, /boarding/i);   // the suggestion itself is Polish
});

test('landing: no third language until an airport is chosen; it follows the airport typed', async () => {
  await page.eval(`localStorage.clear()`);
  await page.open('/');
  await page.until(`document.querySelector('#airport-cards .ap')`);
  let s = await state();
  assert.deepEqual([s.buttons, s.on, s.lang], [['EN', 'УКР'], 'EN', 'en']);
  assert.deepEqual((await pageText()).replace('«Где здесь камера хранения?»', '').match(CYRILLIC) || [], [], 'landing is English');
  await page.eval(`(() => { const i = document.querySelector('[name=airport]'); i.value = 'Kraków'; i.dispatchEvent(new Event('input')); })()`);
  s = await state();
  assert.deepEqual(s.buttons, ['EN', 'УКР', 'PL']);
  assert.equal(s.on, 'EN');                  // offered, not switched
  await page.eval(`(() => { const i = document.querySelector('[name=airport]'); i.value = 'VIE'; i.dispatchEvent(new Event('input')); })()`);
  assert.deepEqual((await state()).buttons, ['EN', 'УКР', 'DE']);
  await clickLang('DE');
  await page.until(`document.documentElement.lang === 'de'`);
  // the Russian example question in "No language barrier" is intentional
  const left = (await pageText()).replace('«Где здесь камера хранения?»', '').match(CYRILLIC) || [];
  assert.deepEqual(left, []);
  assert.equal(await page.eval('document.title'), 'FlyAsk — der Flughafen, der antwortet');
  // chosen DE stays offered even if another airport is typed
  await page.eval(`(() => { const i = document.querySelector('[name=airport]'); i.value = 'KSC'; i.dispatchEvent(new Event('input')); })()`);
  s = await state();
  assert.deepEqual([s.buttons, s.on], [['EN', 'УКР', 'DE'], 'DE']);
  assert.doesNotMatch(await pageText(), TAXI);
});

test('unknown flight message in the chosen language', async () => {
  await page.eval(`localStorage.setItem('lang', 'sk')`);
  await page.open('/airport.html?airport=KSC&flight=ZZ9999');
  await page.until(`document.querySelector('#flight-card .err-text')`);
  const msg = await page.eval(`document.querySelector('#flight-card').textContent`);
  assert.match(msg, /ZZ9999/);
  assert.deepEqual(msg.match(CYRILLIC) || [], []);
});

test('no JavaScript errors in the console', () => {
  assert.deepEqual(errors.filter((e) => !/404 \(Not Found\)|status of 404/.test(e)), []);
});
