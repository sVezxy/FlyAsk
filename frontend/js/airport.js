import { fetchAirports, fetchBoard, fetchAirportFlight, ask, ago, el } from './api.js';

const params = new URLSearchParams(location.search);
const iata = (params.get('airport') || '').toUpperCase();
let flightNo = params.get('flight') || '';
let boardType = 'departures';
let boardFlights = [];
const sources = {}; // key -> {title, url, fetched_at}

const $ = (id) => document.getElementById(id);

if (!iata) location.replace('index.html');

/* ---------- language (visual for now; chat supports en/sk) ---------- */
const lang = localStorage.getItem('lang') || 'uk';
document.querySelectorAll('#langs button').forEach((b) => {
  b.classList.toggle('active', b.dataset.lang === lang);
  b.addEventListener('click', () => { localStorage.setItem('lang', b.dataset.lang); location.reload(); });
});
const chatLang = lang === 'sk' ? 'sk' : 'en';

/* ---------- header ---------- */
async function renderHeader() {
  let airport = { iata, city: iata, name: `Аеропорт ${iata}`, timezone: null };
  try {
    const found = (await fetchAirports()).find((a) => a.iata === iata);
    if (found) airport = found;
  } catch { /* keep defaults */ }
  document.title = `FlyAsk — ${airport.name}`;
  $('ap-code').textContent = iata;
  $('ap-name').textContent = airport.name;
  $('crumb').textContent = `Аеропорти › ${airport.city}`;
  $('chat-sub').textContent = `Відповідає з офіційних джерел ${iata}`;
  const tick = () => {
    const opts = { hour: '2-digit', minute: '2-digit' };
    if (airport.timezone) opts.timeZone = airport.timezone;
    $('ap-time').textContent = `🕑 ${new Date().toLocaleTimeString('uk-UA', opts)} місцевого часу`;
  };
  tick();
  setInterval(tick, 30000);
}

/* ---------- status helpers ---------- */
function statusClass(status = '') {
  const s = status.toLowerCase();
  if (/cancel|divert/.test(s)) return 'bad';
  if (/delay/.test(s)) return 'late';
  if (/depart|land|arriv|on time|boarding/.test(s)) return 'ok';
  return '';
}

function delayBadge(leg, status) {
  const cls = statusClass(status);
  if (cls === 'bad') return el('span', { class: 'badge bad' }, status);
  if (leg.delay_min > 0) return el('span', { class: 'badge late' }, `Затримка ${leg.delay_min} хв`);
  return el('span', { class: 'badge' }, status || 'За розкладом');
}

/* ---------- flight card ---------- */
async function loadFlight(number) {
  const card = $('flight-card');
  card.replaceChildren(el('span', { class: 'fc-empty' }, `Шукаємо рейс ${number}…`));
  try {
    const f = await fetchAirportFlight(iata, number);
    flightNo = f.flight;
    $('flight-input').value = f.flight;
    history.replaceState(null, '', `?${new URLSearchParams({ airport: iata, flight: f.flight })}`);
    renderFlight(f);
    sources.flight = { title: `Рейс ${f.flight} · avionio`, url: f.source_url, fetched_at: f.fetched_at };
    renderSources();
    markSelected();
  } catch (err) {
    card.replaceChildren(el('span', { class: 'error' }, err.status === 404 ? err.message : 'Не вдалося отримати дані рейсу.'));
  }
}

function cell(label, value, old) {
  return el('div', { class: 'fc-cell' },
    el('small', {}, label),
    el('b', {}, old && old !== value ? el('s', {}, old) : null, value || '—'));
}

function renderFlight(f) {
  const isDeparture = f.departure.airport === iata;
  const leg = isDeparture ? f.departure : f.arrival;
  const actual = leg.actual_time || leg.scheduled_time;
  const card = $('flight-card');
  card.replaceChildren(
    el('div', { class: 'route' },
      el('div', {}, el('b', {}, f.departure.airport), el('small', {}, f.departure.city || '')),
      el('span', { class: 'plane' }, '✈'),
      el('div', {}, el('b', {}, f.arrival.airport), el('small', {}, f.arrival.city || ''))),
    cell('Рейс', f.flight),
    cell(isDeparture ? 'Виліт' : 'Приліт', actual, leg.scheduled_time),
    isDeparture ? cell('Реєстрація', leg.checkin) : cell('Багаж', leg.baggage),
    cell('Термінал', leg.terminal),
    cell('Гейт', leg.gate),
    delayBadge(leg, f.status || leg.status),
  );
  if (f.airline) card.title = `${f.airline} · ${f.date || ''}`;
}

/* ---------- board ---------- */
async function loadBoard() {
  const box = $('board');
  box.replaceChildren(el('div', { class: 'loading' }, 'Завантажуємо табло…'));
  try {
    const b = await fetchBoard(iata, boardType);
    boardFlights = b.flights;
    sources.board = { title: `Табло ${boardType === 'departures' ? 'вильотів' : 'прильотів'} ${iata}`, url: b.source_url, fetched_at: b.fetched_at };
    renderSources();
    renderBoard();
  } catch (err) {
    box.replaceChildren(el('div', { class: 'error' }, err.message));
  }
}

function renderBoard() {
  const dirLabel = boardType === 'departures' ? 'Куди' : 'Звідки';
  const rows = boardFlights.slice(0, 15).map((f) => el('tr', {
    class: 'row',
    'data-flight': f.flight,
    onclick: () => loadFlight(f.flight),
  },
  el('td', {}, el('div', { class: 't' }, f.time), el('div', { class: 'muted' }, f.date)),
  el('td', {}, el('div', {}, f.city), el('div', { class: 'muted' }, f.airport_iata)),
  el('td', {}, el('div', { class: 't' }, f.flight), el('div', { class: 'muted' }, f.airline)),
  el('td', {}, el('span', { class: `st ${statusClass(f.status)}` }, f.status || '—'))));

  $('board').replaceChildren(rows.length
    ? el('table', { class: 'board' },
      el('thead', {}, el('tr', {}, el('th', {}, 'Час'), el('th', {}, dirLabel), el('th', {}, 'Рейс'), el('th', {}, 'Статус'))),
      el('tbody', {}, rows))
    : el('div', { class: 'loading' }, 'Рейсів немає.'));
  markSelected();
}

function markSelected() {
  document.querySelectorAll('.board tr.row').forEach((tr) =>
    tr.classList.toggle('selected', tr.dataset.flight === flightNo));
}

/* ---------- sources ---------- */
function renderSources() {
  $('sources').replaceChildren(...Object.values(sources).map((s) =>
    el('a', { class: 'src-chip', href: s.url, target: '_blank', rel: 'noopener' },
      s.title, el('span', {}, ` · ${ago(s.fetched_at)}`))));
}
setInterval(renderSources, 60000);

/* ---------- chat ---------- */
function addMsg(cls, text, srcs = []) {
  const box = el('div', { class: `msg ${cls}` }, text);
  if (srcs.length) {
    box.append(el('div', { class: 'src' }, '📄 ',
      srcs.map((s, i) => [el('a', { href: s.url, target: '_blank', rel: 'noopener' }, s.title),
        s.updated ? ` · ${s.updated}` : '', i < srcs.length - 1 ? ', ' : ''])));
  }
  $('chat').append(box);
  box.scrollIntoView({ block: 'end' });
  return box;
}

async function sendQuestion(question) {
  addMsg('user', question);
  const pending = addMsg('bot', '…');
  try {
    const res = await ask(question, chatLang, flightNo || null);
    pending.remove();
    addMsg('bot', res.answer, res.sources);
  } catch {
    pending.textContent = 'Помічник зараз недоступний. Спробуйте ще раз.';
  }
}

function renderQuick() {
  const qs = [
    flightNo ? `Коли посадка на ${flightNo}?` : 'Коли посадка на мій рейс?',
    'Чи можна павербанк?',
    'Як дістатися до центру?',
  ];
  $('quick').replaceChildren(...qs.map((q) =>
    el('button', { class: 'chip', type: 'button', onclick: () => sendQuestion(q) }, q)));
}

/* ---------- events ---------- */
$('chat-form').addEventListener('submit', (e) => {
  e.preventDefault();
  const q = $('question').value.trim();
  if (!q) return;
  $('question').value = '';
  sendQuestion(q);
});

$('flight-form').addEventListener('submit', (e) => {
  e.preventDefault();
  const n = $('flight-input').value.trim();
  if (n) loadFlight(n).then(renderQuick);
});

document.querySelectorAll('#board-type button').forEach((b) => b.addEventListener('click', () => {
  document.querySelectorAll('#board-type button').forEach((x) => x.classList.toggle('active', x === b));
  boardType = b.dataset.type;
  loadBoard();
}));

document.querySelectorAll('#tabs button').forEach((b) => b.addEventListener('click', () => {
  if (b.dataset.tab === 'soon') addMsg('bot', `Розділ «${b.textContent.trim()}» ще в розробці — поки запитайте помічника в чаті.`);
}));

/* ---------- start ---------- */
renderHeader();
renderQuick();
addMsg('bot', `Вітаю! Я помічник аеропорту ${iata}. Запитайте про рейс, послуги, правила чи дорогу до міста.`);
if (flightNo) loadFlight(flightNo).then(renderQuick);
else $('flight-card').replaceChildren(el('span', { class: 'fc-empty' }, 'Введіть номер рейсу вгорі або оберіть рейс у табло.'));
loadBoard();
