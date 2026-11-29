// Offline checks of the site translations (frontend/js/i18n.js, i18n-tabs.js) — no browser, no deps.
//   node eval/test_i18n.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

// i18n.js touches localStorage/document only inside functions; a tiny stub is enough here.
const store = {};
globalThis.localStorage = { getItem: (k) => store[k] ?? null, setItem: (k, v) => { store[k] = String(v); } };
globalThis.document = { querySelectorAll: () => [], documentElement: {} };

const { DICT, LANGS, t, translateTabs, bindLangSwitch, setLocalLang, getLang } = await import('../frontend/js/i18n.js');
const { TABS } = await import('../frontend/js/i18n-tabs.js');

const read = (p) => readFileSync(new URL(`../${p}`, import.meta.url), 'utf8');
const HTML = ['frontend/index.html', 'frontend/airport.html'];
const JS = ['frontend/js/airport.js', 'frontend/js/home.js', 'frontend/js/api.js'];
const DATA = ['frontend/data/airport-KSC.json', 'frontend/data/airport-default.json'];
const AIRPORTS_PY = read('app/routes/v1/endpoints/airports.py');
const airports = [...AIRPORTS_PY.matchAll(/"iata": "(\w{3})".*?"country_code": "(\w\w)", "lang": "(\w\w)"/gs)]
  .map(([, iata, country, lang]) => ({ iata, country, lang }));

function setLang(lang, local = null) {
  store.lang = lang;
  bindLangSwitch(local, null);
  setLocalLang(local);
}

/** Every text the airport page translates in data/airport-*.json (same rules as translateTabs). */
function tabTexts(node, field = null, out = new Set()) {
  const F = new Set(['h', 'p', 'ask', 'b', 's', 'em', 'title', 'link', 'link_ask', 'name', 'meta', 'soon', 'line']);
  if (typeof node === 'string') { if (field) out.add(node); return out; }
  if (Array.isArray(node)) {
    if (field === 'badge') out.add(node[1]);
    else if (field !== 'needs') node.forEach((x) => tabTexts(x, F.has(field) ? field : null, out));
    return out;
  }
  if (node && typeof node === 'object') {
    for (const [k, v] of Object.entries(node)) tabTexts(v, F.has(k) || k === 'badge' ? k : null, out);
  }
  return out;
}

test('every dictionary row has all 5 languages and the same {placeholders}', () => {
  for (const [key, row] of Object.entries(DICT)) {
    assert.equal(row.length, LANGS.length, key);
    row.forEach((s, i) => assert.ok(s && s.trim(), `${key}[${LANGS[i]}] is empty`));
    const vars = (s) => (s.match(/\{\w+\}/g) || []).sort().join();
    row.forEach((s, i) => assert.equal(vars(s), vars(row[0]), `${key}[${LANGS[i]}] placeholders`));
  }
});

test('columns are in LANGS order: no Ukrainian outside the first column', () => {
  for (const [key, row] of Object.entries(DICT)) {
    row.slice(1).forEach((s, i) => assert.doesNotMatch(s, /[А-Яа-яЄєІіЇїҐґ]/, `${key}[${LANGS[i + 1]}] has Ukrainian text`));
  }
  for (const [uk, row] of Object.entries(TABS)) row.forEach((s) => assert.doesNotMatch(s, /[А-Яа-яЄєІіЇїҐґ]/, uk));
});

test('every data-t* key in the HTML is in the dictionary', () => {
  for (const file of HTML) {
    for (const [, , key] of read(file).matchAll(/data-t(-html|-ph|-title|-aria|-ask)?="([^"]+)"/g)) {
      assert.ok(DICT[key], `${file}: unknown key ${key}`);
    }
  }
});

test("every t('key') in the JS is in the dictionary", () => {
  for (const file of JS) {
    for (const [, key] of read(file).matchAll(/\bt(?:Or)?\('([\w.]+)'/g)) assert.ok(DICT[key], `${file}: unknown key ${key}`);
  }
});

test('keys built at runtime exist (groups, subtypes, verdicts, modes, airports, countries)', () => {
  const src = read('frontend/js/airport.js');
  const keysOf = (name) => [...src.match(new RegExp(`const ${name} = [^;]+;`))[0].matchAll(/(\w+):/g)].map((m) => m[1]);
  const setOf = (name) => [...src.match(new RegExp(`const ${name} = new Set\\(\\[([^\\]]+)`))[1].matchAll(/'(\w+)'/g)].map((m) => m[1]);
  for (const k of keysOf('SERVICE_ICONS')) assert.ok(DICT[`grp.${k}`], `grp.${k}`);
  for (const k of setOf('SUBTYPES')) assert.ok(DICT[`sub.${k}`], `sub.${k}`);
  for (const k of keysOf('VERDICT_CLS')) assert.ok(DICT[`verdict.${k}`], `verdict.${k}`);
  for (const k of keysOf('TRANSPORT_ICONS')) assert.ok(DICT[`mode.${k}`], `mode.${k}`);
  assert.ok(airports.length >= 4, 'AIRPORTS parsed');
  for (const a of airports) {
    assert.ok(DICT[`apname.${a.iata}`], `apname.${a.iata}`);
    assert.ok(DICT[`country.${a.country}`], `country.${a.country}`);
    assert.ok(LANGS.includes(a.lang) && !['uk', 'en'].includes(a.lang), `${a.iata}: third language ${a.lang}`);
  }
});

test('every tab text in data/airport-*.json has 4 translations', () => {
  for (const file of DATA) {
    for (const s of tabTexts(JSON.parse(read(file)).tabs)) {
      const row = TABS[s];
      assert.ok(row, `${file}: no translation for "${s}"`);
      assert.equal(row.length, 4, s);
      row.forEach((x) => assert.ok(x && x.trim(), `empty translation of "${s}"`));
    }
  }
});

test('translated tabs keep their structure (icons, needs, go, ask present)', () => {
  const raw = JSON.parse(read('frontend/data/airport-default.json'));
  for (const lang of ['en', 'sk', 'de', 'pl']) {
    setLang(lang, lang === 'en' ? null : lang);
    const tr = translateTabs(raw);
    assert.deepEqual(Object.keys(tr.tabs), Object.keys(raw.tabs));
    for (const [key, tab] of Object.entries(raw.tabs)) {
      tab.tiles.forEach((tile, i) => {
        const x = tr.tabs[key].tiles[i];
        assert.deepEqual([x.ico, x.go, x.action, x.cls, x.needs], [tile.ico, tile.go, tile.action, tile.cls, tile.needs]);
        assert.notEqual(x.h, tile.h, `${lang}: "${tile.h}" not translated`);
        if (tile.ask) assert.notEqual(x.ask, tile.ask);
      });
      if (tab.badge) assert.equal(tr.tabs[key].badge[0], tab.badge[0]);
    }
  }
  setLang('uk');
  assert.deepEqual(translateTabs(raw), raw);
});

test('no taxi left on the site', () => {
  for (const file of [...HTML, ...JS, ...DATA]) {
    assert.doesNotMatch(read(file), /таксі|"subtype:taxi"|service:taxi/i, file);
  }
  const words = /taxi|таксі|taxík|Taxi|taksówk/i;
  for (const row of [...Object.values(DICT), ...Object.values(TABS)]) row.forEach((s) => assert.doesNotMatch(s, words));
});

test('English by default; the language never switches by itself', () => {
  delete store.lang;
  bindLangSwitch('sk', null);
  setLocalLang('sk');
  assert.equal(getLang(), 'en');            // first visit: English, although the airport offers SK
  setLang('uk', 'sk');
  assert.equal(getLang(), 'uk');            // chosen Ukrainian stays
  setLang('pl', 'pl');
  assert.equal(getLang(), 'pl');            // chosen earlier and offered here
  setLang('de', 'pl');
  assert.equal(getLang(), 'en');            // DE chosen at Vienna, this is Kraków: fall back to English
  assert.equal(store.lang, 'de');           // ...but the choice is kept for Vienna
  setLang('xx', null);
  assert.equal(getLang(), 'en');            // garbage in storage
});

test('t() fills placeholders and falls back to the key for unknown keys', () => {
  setLang('pl', 'pl');
  assert.equal(t('fl.searching', { n: 'W46158' }), 'Szukamy lotu W46158…');
  assert.equal(t('no.such.key'), 'no.such.key');
  setLang('uk');
});
