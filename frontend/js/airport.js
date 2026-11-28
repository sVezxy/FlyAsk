// Airport page: header, flight card, tabs, live board, chat.
import {
  fetchAirports, fetchBoard, fetchAirportFlight, fetchTabs, ask,
  ago, statusInfo, el, icon, getLang, bindLangSwitch,
} from './api.js';

const params = new URLSearchParams(location.search);
const iata = (params.get('airport') || '').trim().toUpperCase();
if (!iata) location.replace('index.html');

const state = {
  flight: (params.get('flight') || '').replace(/\s+/g, '').toUpperCase() || null,
  tab: params.get('tab') || 'home',
  airport: { iata, city: iata, name: `Аеропорт ${iata}`, timezone: null },
  tabs: null,
  boardType: 'departures',
  boardFlights: [],
  boardAll: false,
  sources: {},          // key -> {title, url, fetched_at}
  busy: false,
};
const $ = (id) => document.getElementById(id);
const BOARD_LIMIT = 12;
const BOARD_REFRESH_MS = 120_000; // = avionio cache TTL on the backend

function updateUrl() {
  const q = new URLSearchParams({ airport: iata });
  if (state.flight) q.set('flight', state.flight);
  if (state.tab !== 'home') q.set('tab', state.tab);
  history.replaceState(null, '', `?${q}${location.hash}`);
}

// ---------------------------------------------------------------- header
async function loadHeader() {
  try {
    const found = (await fetchAirports()).find((a) => a.iata === iata);
    if (found) state.airport = found;
  } catch { /* keep defaults */ }
  const a = state.airport;
  document.title = `FlyAsk — ${a.name}`;
  $('ap-code').textContent = iata;
  $('ap-name').textContent = a.name;
  $('crumb').textContent = `Аеропорти › ${a.city}`;
  $('chat-sub').textContent = `Відповідає з офіційних джерел ${iata}`;
  const tick = () => {
    const opts = { hour: '2-digit', minute: '2-digit' };
    if (a.timezone) opts.timeZone = a.timezone;
    $('ap-time').textContent = new Date().toLocaleTimeString('uk-UA', opts);
  };
  tick();
  setInterval(tick, 30_000);
}

// ---------------------------------------------------------------- flight card
let flightReq = 0;

function setCard(mode, ...children) {
  const card = $('flight-card');
  card.className = mode;            // 'flight' (grid) or 'flight-msg' (one line)
  card.replaceChildren(...children);
}

function cell(label, value, old) {
  return el('div', { class: 'fl-cell' },
    el('div', { class: 'k' }, label),
    el('div', { class: 'v' }, old && value && old !== value ? el('s', {}, old) : null, value || '—'));
}

function renderFlight(f) {
  const isDep = f.departure.airport === iata;
  const leg = isDep ? f.departure : f.arrival;
  let [cls, text] = statusInfo(f.status || leg.status);
  if (leg.delay_min > 0 && cls !== 'bad') [cls, text] = ['warn', `Затримка ${leg.delay_min} хв`];

  setCard('flight',
    el('div', { class: 'route' },
      el('div', {}, el('div', { class: 'code' }, f.departure.airport), el('div', { class: 'city' }, f.departure.city || '')),
      el('div', { class: 'line' }, icon('plane')),
      el('div', {}, el('div', { class: 'code' }, f.arrival.airport), el('div', { class: 'city' }, f.arrival.city || ''))),
    cell('Рейс', f.flight),
    cell(isDep ? 'Виліт' : 'Приліт', leg.actual_time || leg.scheduled_time, leg.scheduled_time),
    isDep ? cell('Реєстрація', leg.checkin) : cell('Багаж', leg.baggage),
    cell('Термінал', leg.terminal),
    cell('Гейт', leg.gate),
    el('span', { class: `badge badge-${cls}`, style: 'height:32px;padding:0 14px;font-size:13px' }, el('span', { class: 'dot' }), text),
    el('div', { class: 'src-link' },
      [f.airline, f.date].filter(Boolean).join(' · '),
      f.source_url ? [' · ', el('a', { href: f.source_url, target: '_blank', rel: 'noopener' }, 'avionio.com')] : null,
      f.fetched_at ? ` · оновлено ${ago(f.fetched_at)}` : null),
  );
}

async function loadFlight(number) {
  number = (number || '').replace(/\s+/g, '').toUpperCase();
  const req = ++flightReq;
  if (!number) {
    state.flight = null;
    setCard('flight-msg', icon('info'), el('span', {}, 'Введіть номер рейсу вгорі або оберіть рейс у табло.'));
    afterFlightChange();
    return;
  }
  setCard('flight-msg', el('span', { class: 'loading' }, `Шукаємо рейс ${number}…`));
  try {
    const f = await fetchAirportFlight(iata, number);
    if (req !== flightReq) return;           // a newer lookup started meanwhile
    state.flight = f.flight;
    renderFlight(f);
    state.sources.flight = { title: `Рейс ${f.flight}`, url: f.source_url, fetched_at: f.fetched_at, ico: 'plane' };
  } catch (err) {
    if (req !== flightReq) return;
    // An unknown number never becomes "the passenger's flight" (chat, suggestions, URL).
    if (state.flight === number) state.flight = null;
    if (!state.flight) delete state.sources.flight;
    setCard('flight-msg', el('span', { class: 'err-text' },
      err.status === 404 ? err.message : 'Не вдалося отримати дані рейсу. Спробуйте ще раз.'));
    afterFlightChange();
    $('flight-input').value = number;      // keep what was typed, so it can be corrected
    return;
  }
  afterFlightChange();
}

function afterFlightChange() {
  $('flight-input').value = state.flight || '';
  updateUrl();
  renderSuggestions();
  renderSources();
  markSelected();
}

// ---------------------------------------------------------------- board
async function loadBoard({ quiet = false } = {}) {
  const box = $('board');
  const type = state.boardType;
  if (!quiet) box.replaceChildren(el('div', { class: 'loading' }, 'Завантажуємо табло…'));
  try {
    const b = await fetchBoard(iata, type);
    if (type !== state.boardType) return;      // user switched meanwhile
    state.boardFlights = b.flights || [];
    state.sources.board = {
      title: `Табло ${type === 'departures' ? 'вильотів' : 'прильотів'}`, url: b.source_url, fetched_at: b.fetched_at, ico: 'gate',
    };
    renderSources();
    renderBoard();
  } catch (err) {
    if (!quiet) box.replaceChildren(el('div', { class: 'err-text' }, err.message || 'Табло зараз недоступне.'));
  }
}

function renderBoard() {
  const all = state.boardFlights;
  const shown = state.boardAll ? all : all.slice(0, BOARD_LIMIT);
  const dep = state.boardType === 'departures';
  const rows = shown.map((f) => {
    const [cls, text] = statusInfo(f.status);
    const open = () => loadFlight(f.flight);
    return el('tr', {
      class: 'row', tabindex: '0', 'data-flight': f.flight.replace(/\s+/g, '').toUpperCase(),
      onclick: open, onkeydown: (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(); } },
    },
    el('td', {}, el('div', { class: 't' }, f.time), el('div', { class: 'muted' }, f.date)),
    el('td', {}, el('div', {}, f.city), el('div', { class: 'muted' }, f.airport_iata)),
    el('td', {}, el('div', { class: 't' }, f.flight), el('div', { class: 'muted' }, f.airline)),
    el('td', {}, el('span', { class: `badge badge-${cls}` }, el('span', { class: 'dot' }), text)));
  });

  if (!rows.length) {
    $('board').replaceChildren(el('div', { class: 'board-sub', style: 'padding:14px 0' }, 'Рейсів зараз немає.'));
    return;
  }
  $('board').replaceChildren(
    el('table', { class: 'board' },
      el('thead', {}, el('tr', {}, el('th', {}, 'Час'), el('th', {}, dep ? 'Куди' : 'Звідки'), el('th', {}, 'Рейс'), el('th', {}, 'Статус'))),
      el('tbody', {}, rows)),
    all.length > BOARD_LIMIT
      ? el('button', { type: 'button', class: 'board-more', onclick: () => { state.boardAll = !state.boardAll; renderBoard(); } },
        state.boardAll ? 'Згорнути' : `Показати всі рейси (${all.length})`)
      : null);
  markSelected();
}

function markSelected() {
  document.querySelectorAll('table.board tr.row').forEach((tr) =>
    tr.classList.toggle('selected', tr.dataset.flight === state.flight));
}

// ---------------------------------------------------------------- tabs
function stripLink(s) {
  if (s.link_url) return el('a', { href: s.link_url, target: '_blank', rel: 'noopener' }, s.link);
  if (s.link_tab) return el('button', { type: 'button', 'data-go': s.link_tab }, s.link);
  if (s.link_ask) return el('button', { type: 'button', 'data-ask': s.link_ask }, s.link);
  return null;
}

function renderStrip(t) {
  const box = $('nowopen');
  const r = t.routes;
  const s = t.strip;
  if (r) {
    box.replaceChildren(
      el('div', { class: 'nowopen-head' }, el('h3', {}, r.title), stripLink({ ...r, link: r.link })),
      el('div', { class: 'route-card' },
        el('div', { class: 'rc-head' },
          el('span', { class: 'line-no' }, r.line),
          el('div', {}, el('b', {}, r.name), el('span', {}, r.meta)),
          el('span', { class: 'badge badge-ok' }, el('span', { class: 'dot' }), r.soon)),
        el('div', { class: 'rc-stops' }, r.stops.map(([n, d]) =>
          el('div', { class: 'rc-stop' }, el('i', { class: 'pt' }), el('div', {}, el('b', {}, n), el('span', {}, d))))),
        el('div', { class: 'rc-deps' }, el('span', {}, 'Відправлення:'),
          r.deps.map((d, i) => el('em', { class: i === 0 ? 'next' : '' }, d)))),
      el('div', { class: 'onward' }, el('span', {}, 'Далі з вокзалу:'),
        r.onward.map((x) => el('button', { type: 'button', class: 'chip', 'data-ask': `Як доїхати до ${x.b}?` },
          icon(x.ico), x.b, ' ', el('em', {}, `· ${x.s}`)))));
  } else if (s) {
    box.replaceChildren(
      el('div', { class: 'nowopen-head' }, el('h3', {}, s.title), stripLink(s)),
      el('div', { class: 'places' }, s.items.map((x) =>
        el('div', { class: 'place' },
          el('div', { class: 'ico' }, icon(x.ico)),
          el('div', {}, el('b', {}, x.b), el('span', {}, x.s), el('em', { class: x.ok ? 'badge-ok' : 'badge-warn' }, x.em))))));
  }
  box.hidden = !(r || s);
}

function renderTab(key) {
  const tabs = state.tabs?.tabs;
  if (!tabs) return;
  if (!tabs[key]) key = 'home';
  state.tab = key;
  const t = tabs[key];

  $('help').replaceChildren(
    el('div', { class: 'help-head' },
      el('div', {}, el('h2', {}, t.h), el('p', {}, t.p)),
      t.badge ? el('span', { class: 'badge badge-steel' }, icon(t.badge[0]), t.badge[1]) : null),
    el('div', { class: `tiles${t.list ? ' list' : ''}` }, t.tiles.map((x) =>
      el('button', {
        type: 'button', class: `tile ${x.cls || ''}`,
        'data-go': x.go, 'data-ask': x.ask, 'data-action': x.action,
      },
      el('div', { class: 'ico' }, icon(x.ico)), icon('right', 'arr'),
      el('div', { class: 'tx' }, el('h3', {}, x.h), el('p', {}, x.p))))));

  $('board-panel').hidden = key !== 'home';
  renderStrip(t);
  document.querySelectorAll('.tab[data-tab]').forEach((b) => {
    const on = b.dataset.tab === key;
    b.classList.toggle('on', on);
    b.setAttribute('aria-selected', String(on));
  });
  updateUrl();
}

// ---------------------------------------------------------------- sources
function renderSources() {
  $('srcs').replaceChildren(...Object.values(state.sources).map((s) =>
    el('a', { class: 'chip', href: s.url, target: '_blank', rel: 'noopener' },
      icon(s.ico || 'doc'), s.title, ' ', el('em', {}, `· ${ago(s.fetched_at)}`))));
}
setInterval(renderSources, 60_000);

// ---------------------------------------------------------------- chat
const body = $('chat-body');

function addMsg(cls, text) {
  const div = el('div', { class: `msg ${cls}` }, el('span', { class: 'text' }, text));
  body.append(div);
  body.scrollTop = body.scrollHeight;
  return div;
}

function addAnswerSources(div, sources) {
  for (const s of sources) {
    div.append(el('div', { class: 'src' }, icon('doc'),
      el('span', {}, el('a', { href: s.url, target: '_blank', rel: 'noopener' }, s.title),
        s.updated ? ` · оновлено ${s.updated}` : '')));
  }
}

function resetChat() {
  body.replaceChildren(el('span', { class: 'day' },
    `Сьогодні, ${new Date().toLocaleTimeString('uk-UA', { hour: '2-digit', minute: '2-digit' })}`));
  addMsg('msg-bot', `Вітаю! Я помічник аеропорту ${state.airport.city}. Запитайте про рейс, послуги, правила чи дорогу до міста — відповім із джерелом.`);
}

function renderSuggestions() {
  const items = [
    ['plane', state.flight ? `Коли посадка на ${state.flight}?` : 'Коли посадка на мій рейс?'],
    ['wheelchair', 'Рейс скасовано, я на візку'],
    ['shield', 'Чи можна павербанк?'],
  ];
  $('suggest').replaceChildren(...items.map(([ico, q]) =>
    el('button', { type: 'button', class: 'chip', 'data-ask': q }, icon(ico), q)));
}

async function sendQuestion(question) {
  question = question.trim();
  if (!question || state.busy) return;
  state.busy = true;
  $('send').disabled = true;
  addMsg('msg-user', question);
  const typing = el('div', { class: 'typing' }, el('i'), el('i'), el('i'));
  body.append(typing);
  body.scrollTop = body.scrollHeight;
  try {
    const res = await ask(question, getLang(), state.flight);
    typing.remove();
    addAnswerSources(addMsg('msg-bot', res.answer), res.sources || []);
  } catch {
    typing.remove();
    addMsg('msg-bot error', 'Не вдалося з’єднатися з помічником. Спробуйте ще раз або зверніться до інфостійки.');
  } finally {
    body.scrollTop = body.scrollHeight;
    state.busy = false;
    $('send').disabled = false;
  }
}

// ---------------------------------------------------------------- events
$('composer').addEventListener('submit', (e) => {
  e.preventDefault();
  const input = $('question');
  sendQuestion(input.value);
  input.value = '';
  input.focus();
});
$('chat-reset').addEventListener('click', resetChat);
$('chat-info').addEventListener('click', () => $('how-known').scrollIntoView({ behavior: 'smooth', block: 'center' }));

$('flight-form').addEventListener('submit', (e) => { e.preventDefault(); loadFlight($('flight-input').value); });

document.querySelectorAll('#board-type button').forEach((b) => b.addEventListener('click', () => {
  if (b.dataset.type === state.boardType) return;
  document.querySelectorAll('#board-type button').forEach((x) => x.classList.toggle('on', x === b));
  state.boardType = b.dataset.type;
  state.boardAll = false;
  loadBoard();
}));

// One delegated handler for tabs, tiles, strip links and suggestion chips.
document.addEventListener('click', (e) => {
  const t = e.target.closest('[data-tab], [data-go], [data-ask], [data-action]');
  if (!t) return;
  if (t.dataset.tab || t.dataset.go) { renderTab(t.dataset.tab || t.dataset.go); return; }
  if (t.dataset.action === 'flight') {
    if (state.flight) sendQuestion(`Коли посадка на ${state.flight}?`);
    else { window.scrollTo({ top: 0, behavior: 'smooth' }); $('flight-input').focus(); }
    return;
  }
  if (t.dataset.ask) {
    sendQuestion(t.dataset.ask);
    if (window.innerWidth <= 1100) $('chat').scrollIntoView({ behavior: 'smooth' });
  }
});

bindLangSwitch();

// ---------------------------------------------------------------- start
resetChat();
renderSuggestions();
Promise.all([
  // re-greet with the real city name, unless the passenger already started talking
  loadHeader().then(() => { if (body.querySelectorAll('.msg').length <= 1) resetChat(); }),
  fetchTabs(iata).then((t) => { state.tabs = t; renderTab(state.tab); })
    .catch(() => $('help').replaceChildren(el('div', { class: 'err-text' }, 'Не вдалося завантажити розділи.'))),
  loadFlight(state.flight),
  loadBoard(),
]).then(() => {
  if (location.hash === '#chat') { $('chat').scrollIntoView(); $('question').focus(); }
});
setInterval(() => { if (!document.hidden) loadBoard({ quiet: true }); }, BOARD_REFRESH_MS);
