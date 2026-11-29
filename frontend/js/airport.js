// Airport page: header, flight card, tabs, live board, chat.
import {
  fetchAirports, onboardAirport, fetchBoard, fetchAirportFlight, fetchTabs, fetchServices, fetchRules, fetchTransport, fetchWeather, ask,
  ago, statusInfo, el, fill, icon,
} from './api.js';
import {
  t, tOr, translateTabs, locale, getLang, bindLangSwitch, setLocalLang, storedLocal,
} from './i18n.js';
import { showLoadingDots } from './onboarding.js';

const params = new URLSearchParams(location.search);
const iata = (params.get('airport') || '').trim().toUpperCase();
if (!iata) location.replace('index.html');

const state = {
  flight: (params.get('flight') || '').replace(/\s+/g, '').toUpperCase() || null,
  tab: params.get('tab') || 'home',
  airport: { iata, city: iata, name: null, timezone: null },
  rawTabs: null,        // data/airport-*.json as loaded (Ukrainian)
  tabs: null,           // the same in the site language
  card: null,           // redraws the flight card (after a language change)
  boardType: 'departures',
  boardFlights: [],
  boardState: 'loading', // 'loading' | 'ok' | 'error'
  boardAll: false,
  sources: {},          // key -> {title: () => text, url, fetched_at}
  busy: false,
  live: {},             // tab key -> {groups, items, ...} from the database, once loaded
  liveCat: {},          // tab key -> selected group
  liveAll: false,
  weather: undefined,   // /weather answer; undefined = loading, null = unavailable
  wxSel: { now: 0, arr: 0 }, // picked hour in each weather card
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
const airportName = () => tOr(`apname.${iata}`, state.airport.name || t('ap.default', { iata }));

async function loadHeader() {
  let onboardedNow = false;
  try {
    let found = (await fetchAirports()).find((a) => a.iata === iata);
    if (!found) {
      const stopDots = showLoadingDots(document.querySelector('.ap-meta'), t('onb.loadingData'));
      try {
        found = await onboardAirport(iata);
        onboardedNow = Boolean(found);
      } finally {
        stopDots();
      }
    }
    if (found) state.airport = found;
  } catch { /* keep defaults */ }
  setLocalLang(state.airport.lang);   // third language button: SK / DE / PL (never switches by itself)
  paintHeader();
  if (onboardedNow) {
    loadWeather();
    loadAvailability().then(() => { applyTabVisibility(); renderTab(state.tab); }).catch(() => {});
  }
  setInterval(tick, 30_000);
}

function tick() {
  const opts = { hour: '2-digit', minute: '2-digit' };
  if (state.airport.timezone) opts.timeZone = state.airport.timezone;
  $('ap-time').textContent = new Date().toLocaleTimeString(locale(), opts);
}

function paintHeader() {
  const a = state.airport;
  document.title = `FlyAsk — ${airportName()}`;
  $('ap-code').textContent = iata;
  $('ap-name').textContent = airportName();
  $('crumb').textContent = t('ap.crumb', { city: a.city });
  $('chat-sub').textContent = t('chat.subIata', { iata });
  tick();
}

// ---------------------------------------------------------------- flight card
let flightReq = 0;

/** Draw the card now and remember how, so a language change can draw it again. */
function showCard(draw) {
  state.card = draw;
  draw();
}

function setCard(mode, ...children) {
  const card = $('flight-card');
  card.className = mode;            // 'flight' (grid) or 'flight-msg' (one line)
  fill(card, ...children);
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
  if (leg.delay_min > 0 && cls !== 'bad') [cls, text] = ['warn', t('fl.delay', { n: leg.delay_min })];

  setCard('flight',
    el('div', { class: 'route' },
      el('div', {}, el('div', { class: 'code' }, f.departure.airport), el('div', { class: 'city' }, f.departure.city || '')),
      el('div', { class: 'line' }, icon('plane')),
      el('div', {}, el('div', { class: 'code' }, f.arrival.airport), el('div', { class: 'city' }, f.arrival.city || ''))),
    cell(t('fl.flight'), f.flight),
    cell(isDep ? t('fl.dep') : t('fl.arr'), leg.actual_time || leg.scheduled_time, leg.scheduled_time),
    isDep ? cell(t('fl.checkin'), leg.checkin) : cell(t('fl.baggage'), leg.baggage),
    cell(t('fl.terminal'), leg.terminal),
    cell(t('fl.gate'), leg.gate),
    el('span', { class: `badge badge-${cls}`, style: 'height:32px;padding:0 14px;font-size:13px' }, el('span', { class: 'dot' }), text),
    el('div', { class: 'src-link' },
      [f.airline, f.date].filter(Boolean).join(' · '),
      f.source_url ? [' · ', el('a', { href: f.source_url, target: '_blank', rel: 'noopener' }, 'avionio.com')] : null,
      f.fetched_at ? ` · ${t('fl.updated', { ago: ago(f.fetched_at) })}` : null),
  );
}

async function loadFlight(number) {
  number = (number || '').replace(/\s+/g, '').toUpperCase();
  const req = ++flightReq;
  if (!number) {
    state.flight = null;
    showCard(() => setCard('flight-msg', icon('info'), el('span', {}, t('fl.enter'))));
    afterFlightChange();
    return;
  }
  showCard(() => setCard('flight-msg', el('span', { class: 'loading' }, t('fl.searching', { n: number }))));
  try {
    const f = await fetchAirportFlight(iata, number);
    if (req !== flightReq) return;           // a newer lookup started meanwhile
    state.flight = f.flight;
    showCard(() => renderFlight(f));
    state.sources.flight = { title: () => t('src.flight', { n: f.flight }), url: f.source_url, fetched_at: f.fetched_at, ico: 'plane' };
  } catch (err) {
    if (req !== flightReq) return;
    // An unknown number never becomes "the passenger's flight" (chat, suggestions, URL).
    if (state.flight === number) state.flight = null;
    if (!state.flight) delete state.sources.flight;
    const key = err.status === 404 ? 'fl.notFound' : 'fl.error';
    showCard(() => setCard('flight-msg', el('span', { class: 'err-text' }, t(key, { n: number, iata }))));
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
  loadWeather();                      // the flight decides the "when you land" card
}

// ---------------------------------------------------------------- board
async function loadBoard({ quiet = false } = {}) {
  const type = state.boardType;
  if (!quiet) { state.boardState = 'loading'; renderBoard(); }
  try {
    const b = await fetchBoard(iata, type);
    if (type !== state.boardType) return;      // user switched meanwhile
    state.boardFlights = b.flights || [];
    state.boardState = 'ok';
    state.sources.board = {
      title: () => t(type === 'departures' ? 'src.dep' : 'src.arr'), url: b.source_url, fetched_at: b.fetched_at, ico: 'gate',
    };
    renderSources();
    renderBoard();
  } catch {
    if (!quiet && type === state.boardType) { state.boardState = 'error'; renderBoard(); }
  }
}

function renderBoard() {
  if (state.boardState === 'loading') { $('board').replaceChildren(el('div', { class: 'loading' }, t('board.loading'))); return; }
  if (state.boardState === 'error') { $('board').replaceChildren(el('div', { class: 'err-text' }, t('board.unavailable'))); return; }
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
    $('board').replaceChildren(el('div', { class: 'board-sub', style: 'padding:14px 0' }, t('board.none')));
    return;
  }
  fill($('board'),
    el('table', { class: 'board' },
      el('thead', {}, el('tr', {}, el('th', {}, t('th.time')), el('th', {}, dep ? t('th.to') : t('th.from')),
        el('th', {}, t('th.flight')), el('th', {}, t('th.status')))),
      el('tbody', {}, rows)),
    all.length > BOARD_LIMIT
      ? el('button', { type: 'button', class: 'board-more', onclick: () => { state.boardAll = !state.boardAll; renderBoard(); } },
        state.boardAll ? t('more.collapse') : t('more.flights', { n: all.length }))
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

function renderStrip(tab) {
  const box = $('nowopen');
  const r = tab.routes && offered(tab.routes) ? tab.routes : null;
  const items = (tab.strip?.items || []).filter(offered);
  const s = items.length ? { ...tab.strip, items } : null;
  if (r) {
    fill(box,
      el('div', { class: 'nowopen-head' }, el('h3', {}, r.title), stripLink({ ...r, link: r.link })),
      el('div', { class: 'route-card' },
        el('div', { class: 'rc-head' },
          el('span', { class: 'line-no' }, r.line),
          el('div', {}, el('b', {}, r.name), el('span', {}, r.meta)),
          el('span', { class: 'badge badge-ok' }, el('span', { class: 'dot' }), r.soon)),
        el('div', { class: 'rc-stops' }, r.stops.map(([n, d]) =>
          el('div', { class: 'rc-stop' }, el('i', { class: 'pt' }), el('div', {}, el('b', {}, n), el('span', {}, d))))),
        el('div', { class: 'rc-deps' }, el('span', {}, t('strip.deps')),
          r.deps.map((d, i) => el('em', { class: i === 0 ? 'next' : '' }, d)))),
      el('div', { class: 'onward' }, el('span', {}, t('strip.onward')),
        r.onward.map((x) => el('button', { type: 'button', class: 'chip', 'data-ask': t('strip.howTo', { x: x.b }) },
          icon(x.ico), x.b, ' ', el('em', {}, `· ${x.s}`)))));
  } else if (s) {
    fill(box,
      el('div', { class: 'nowopen-head' }, el('h3', {}, s.title), stripLink(s)),
      el('div', { class: 'places' }, s.items.map((x) =>
        el('div', { class: 'place' },
          el('div', { class: 'ico' }, icon(x.ico)),
          el('div', {}, el('b', {}, x.b), el('span', {}, x.s), el('em', { class: x.ok ? 'badge-ok' : 'badge-warn' }, x.em))))));
  }
  box.hidden = !(r || s);
}

// ---------------------------------------------------------------- live data (database)
// Tabs with a loader show real data under the tiles; if it fails or is empty,
// the static strip from data/airport-*.json stays, so nothing ever breaks.
// Labels are i18n keys (js/i18n.js): grp.<category>, sub.<subtype>, verdict.<verdict>, mode.<mode>.
const LIVE_LIMIT = 9;
const SERVICE_ICONS = {
  food_and_drinks: 'food', shops: 'bag', cash: 'banknote', parking_and_cars: 'car', pharmacy: 'pill', wifi: 'wifi',
  lounge: 'sofa', family: 'baby', luggage_storage: 'luggage', info: 'info',
};
const SUBTYPES = new Set(['cafe', 'restaurant', 'fast_food', 'bar', 'pub', 'atm', 'bank', 'bureau_de_change',
  'parking', 'car_rental', 'pharmacy']);
const HIDDEN_SUBTYPES = new Set(['taxi']);   // not offered on the site
const VERDICT_CLS = { allowed: 'ok', forbidden: 'bad', declare: 'warn', limited: 'warn' };
const TRANSPORT_ICONS = { bus: 'bus', trolleybus: 'bus', tram: 'train', light_rail: 'train', subway: 'train' };
const RULE_ICONS = {
  cash: 'banknote', liquids: 'droplet', alcohol_tobacco: 'wine', pets: 'paw', food: 'apple', currency: 'euro',
  luggage: 'luggage', dangerous_items: 'ban', customs_allowance: 'bag', duty_free: 'bag', delay: 'clock',
  cancellation: 'ban', denied_boarding: 'ban', connection: 'plane', downgrade: 'sofa', baggage: 'luggage',
  prm: 'wheelchair', complaint: 'doc', legal: 'doc', scope: 'info',
};

// One request each, shared by the tabs and by "what does this airport have" below.
let rulesReq = null;
let servicesReq = null;
let transportReq = null;
const getRules = () => (rulesReq ||= fetchRules(iata).catch((e) => { rulesReq = null; throw e; }));
const getServices = () => (servicesReq ||= fetchServices(iata)
  .then((list) => list.filter((s) => !HIDDEN_SUBTYPES.has(s.subtype) && !HIDDEN_SUBTYPES.has(s.category)))
  .catch((e) => { servicesReq = null; throw e; }));
const getTransport = () => (transportReq ||= fetchTransport(iata).catch((e) => { transportReq = null; throw e; }));

// ---------------------------------------------------------------- what this airport has
// A tile or strip item in data/airport-*.json may say what data it needs: "needs": [keys],
// any one of them is enough. Keys: service:<category>, subtype:<osm subtype>, transport,
// rule:<category>, right:<category>. If the airport has none of them, the tile is not offered
// (no pharmacy -> no "Аптека" tile), and a tab with no tiles left is hidden.
// If a source could not be loaded we don't know, so nothing that depends on it is hidden.
const avail = { keys: new Set(), known: new Set() };
const SOURCE_OF = { service: 'service', subtype: 'service', transport: 'transport', rule: 'rule', right: 'rule' };

async function loadAvailability() {
  const [svc, tr, rules] = await Promise.allSettled([getServices(), getTransport(), getRules()]);
  if (svc.status === 'fulfilled') {
    avail.known.add('service');
    for (const x of svc.value) {
      avail.keys.add(`service:${x.category}`);
      if (x.subtype) avail.keys.add(`subtype:${x.subtype}`);
    }
  }
  if (tr.status === 'fulfilled') {
    avail.known.add('transport');
    if (tr.value.routes?.length) avail.keys.add('transport');
  }
  if (rules.status === 'fulfilled') {
    avail.known.add('rule');
    for (const r of rules.value) avail.keys.add(`${r.kind === 'passenger_right' ? 'right' : 'rule'}:${r.category}`);
  }
}

function offered(x) {
  const needs = x.needs ? [].concat(x.needs) : [];
  if (!needs.length) return true;
  return needs.some((k) => {
    const src = SOURCE_OF[k.split(':')[0]];
    return src ? !avail.known.has(src) || avail.keys.has(k) : false;   // unknown key = no data source yet
  });
}

const visibleTiles = (key) => (state.tabs?.tabs[key]?.tiles || []).filter(offered);
const tabOffered = (key) => key === 'home' || (!!state.tabs?.tabs[key] && visibleTiles(key).length > 0);

/** "Їжа та кава, обмін валют і банкомат": what the target tab really offers. */
function autoP(key) {
  return visibleTiles(key).slice(0, 3)
    .map((x, i) => (i ? x.h.charAt(0).toLowerCase() + x.h.slice(1) : x.h)).join(', ');
}

function applyTabVisibility() {
  document.querySelectorAll('.tab[data-tab]').forEach((b) => { b.hidden = !tabOffered(b.dataset.tab); });
}

async function rulesView(kind, title) {
  const items = (await getRules()).filter((r) => r.kind === kind).map((r) => ({
    ico: RULE_ICONS[r.category] || (kind === 'rule' ? 'shield' : 'info'),
    b: r.title, s: r.text,
    em: VERDICT_CLS[r.verdict] ? t(`verdict.${r.verdict}`) : t('verdict.more'),
    cls: VERDICT_CLS[r.verdict] || 'steel', href: r.source.url,
  }));
  return items.length ? { title, items, groups: [], cols: 2 } : null;
}

const LIVE = {
  async services() {
    // API: list of {name, category, subtype, opening_hours, details, location, source: {url, checked_at}}
    const list = await getServices();
    if (!list.length) return null;
    const checked = list.map((s) => s.source?.checked_at).filter(Boolean).sort().pop();
    if (checked) {
      state.sources.osm = { title: () => 'OpenStreetMap', url: 'https://www.openstreetmap.org/copyright', fetched_at: checked, ico: 'map' };
      renderSources();
    }
    // places with opening hours first, as before
    const sorted = [...list].sort((a, b) => (!a.opening_hours - !b.opening_hours) || a.name.localeCompare(b.name));
    const counts = {};
    const items = sorted.map((s) => {
      counts[s.category] = (counts[s.category] || 0) + 1;
      const kind = SUBTYPES.has(s.subtype) ? t(`sub.${s.subtype}`) : (s.category === 'shops' ? t('sub.shop') : s.subtype);
      return {
        group: s.category, ico: SERVICE_ICONS[s.category] || 'info', b: s.name,
        s: [s.location, kind, s.details].filter(Boolean).join(' · '),
        em: s.opening_hours ? `● ${s.opening_hours}` : t('hours.none'),
        cls: s.opening_hours ? 'ok' : 'steel', href: s.source?.url,
      };
    });
    const groups = Object.keys(SERVICE_ICONS).filter((k) => counts[k])
      .map((k) => ({ key: k, ico: SERVICE_ICONS[k], label: t(`grp.${k}`), count: counts[k] }));
    return { title: t('live.services'), link: ['OpenStreetMap →', 'https://www.openstreetmap.org/'], items, groups };
  },
  async city() {
    const d = await getTransport();
    if (!d.routes.length) return null;
    const items = d.routes.map((r) => {
      const known = r.mode in TRANSPORT_ICONS;
      const mode = known ? t(`mode.${r.mode}`) : t('mode.route');
      return {
        ico: TRANSPORT_ICONS[r.mode] || 'bus',
        b: `${mode} ${r.ref || ''} → ${r.to || r.exit_stop || t('city.centre')}`.replace(/\s+/g, ' '),
        s: [r.exit_stop && t('city.exit', { s: r.exit_stop }), t('city.stops', { n: r.stops }), r.operator].filter(Boolean).join(' · '),
        em: r.exit_km <= 1 ? t('city.toCentre') : t('city.km', { km: r.exit_km }), cls: 'ok', href: r.source_url,
      };
    });
    return { title: t('live.city', { city: d.city }), link: ['OpenStreetMap →', 'https://www.openstreetmap.org/'], items, groups: [], cols: 1 };
  },
  rules: () => rulesView('rule', t('live.rules')),
  help: () => rulesView('passenger_right', t('live.help')),
};
const livePending = {};

function renderLive(key) {
  if (!LIVE[key] || state.live[key] === null) return;   // no loader, or known to be empty
  if (state.live[key]) { drawLive(key); return; }
  const box = $('nowopen');
  box.hidden = false;
  box.replaceChildren(el('div', { class: 'loading' }, t('loading.data')));
  livePending[key] ||= LIVE[key]()
    .then((v) => { state.live[key] = v; })
    .catch(() => { /* not cached: tried again next time the tab opens */ })
    .finally(() => { delete livePending[key]; });
  livePending[key].then(() => {
    if (state.tab !== key) return;                        // user moved on meanwhile
    if (state.live[key]) drawLive(key);
    else renderStrip(state.tabs.tabs[key]);               // fall back to the static strip
  });
}

function drawLive(key) {
  const v = state.live[key];
  const cat = v.groups.some((g) => g.key === state.liveCat[key]) ? state.liveCat[key] : v.groups[0]?.key;
  const items = cat ? v.items.filter((x) => x.group === cat) : v.items;
  const shown = state.liveAll ? items : items.slice(0, LIVE_LIMIT);
  const redraw = () => drawLive(key);

  const box = $('nowopen');
  box.hidden = false;
  fill(box,
    el('div', { class: 'nowopen-head' }, el('h3', {}, v.title),
      v.link ? el('a', { href: v.link[1], target: '_blank', rel: 'noopener' }, v.link[0]) : null),
    v.groups.length > 1
      ? el('div', { class: 'live-cats' }, v.groups.map((g) => el('button', {
        type: 'button', class: `chip${g.key === cat ? ' on' : ''}`, 'aria-pressed': String(g.key === cat),
        onclick: () => { state.liveCat[key] = g.key; state.liveAll = false; redraw(); },
      }, icon(g.ico), g.label, ' ', el('em', {}, g.count))))
      : null,
    el('div', { class: `places${v.cols ? ` cols-${v.cols}` : ''}` }, shown.map((x) =>
      el('a', { class: 'place', href: x.href, target: '_blank', rel: 'noopener', title: `${x.b}\n${x.s}` },
        el('div', { class: 'ico' }, icon(x.ico)),
        el('div', { class: 'tx' }, el('b', {}, x.b), el('span', {}, x.s || ''), el('em', { class: `badge-${x.cls}` }, x.em))))),
    items.length > LIVE_LIMIT
      ? el('button', { type: 'button', class: 'board-more', onclick: () => { state.liveAll = !state.liveAll; redraw(); } },
        state.liveAll ? t('more.collapse') : t('more.all', { n: items.length }))
      : null);
}

function renderTab(key) {
  const tabs = state.tabs?.tabs;
  if (!tabs) return;
  if (!tabs[key] || !tabOffered(key)) key = 'home';
  if (key !== state.tab) state.liveAll = false;
  state.tab = key;
  const tab = tabs[key];

  fill($('help'),
    el('div', { class: 'help-head' },
      el('div', {}, el('h2', {}, tab.h), el('p', {}, tab.p)),
      tab.badge ? el('span', { class: 'badge badge-steel' }, icon(tab.badge[0]), tab.badge[1]) : null),
    el('div', { class: `tiles${tab.list ? ' list' : ''}` }, tab.tiles
      .filter((x) => offered(x) && (!x.go || tabOffered(x.go)))
      .map((x) => el('button', {
        type: 'button', class: `tile ${x.cls || ''}`,
        'data-go': x.go, 'data-ask': x.ask, 'data-action': x.action,
      },
      el('div', { class: 'ico' }, icon(x.ico)), icon('right', 'arr'),
      el('div', { class: 'tx' }, el('h3', {}, x.h), el('p', {}, (x.p_auto && x.go && autoP(x.go)) || x.p))))));

  $('board-panel').hidden = key !== 'home';
  renderWeather();
  renderStrip(tab);
  renderLive(key);
  document.querySelectorAll('.tab[data-tab]').forEach((b) => {
    const on = b.dataset.tab === key;
    b.classList.toggle('on', on);
    b.setAttribute('aria-selected', String(on));
  });
  updateUrl();
}

// ---------------------------------------------------------------- weather (Головна)
// Hourly numbers from Open-Meteo (via the backend). Words and tips are made here from fixed
// thresholds, so nothing is invented: rain -> umbrella, cold -> jacket, and so on.
const WX = {   // kind from app/weather.py -> [icon, dictionary key]
  clear: ['sun', 'wx.k.clear'], partly: ['cloudsun', 'wx.k.partly'], cloudy: ['cloud', 'wx.k.cloudy'],
  fog: ['fog', 'wx.k.fog'], drizzle: ['rain', 'wx.k.drizzle'], rain: ['rain', 'wx.k.rain'],
  showers: ['rain', 'wx.k.showers'], snow: ['snow', 'wx.k.snow'], thunder: ['storm', 'wx.k.thunder'],
  unknown: ['cloud', 'wx.k.unknown'],
};
const WEATHER_REFRESH_MS = 15 * 60_000;   // = weather cache TTL on the backend
let weatherReq = 0;

const deg = (v) => `${Math.round(v)}°`;
const wxKind = (h) => WX[h.kind] || WX.unknown;

function wxTips(h) {
  const tips = [];
  if (h.kind === 'thunder') tips.push(['storm', 'wx.tip.storm', 'bad']);
  if (h.precip >= 0.3 || h.prob >= 50 || ['rain', 'showers', 'drizzle'].includes(h.kind)) tips.push(['umbrella', 'wx.tip.umbrella', 'steel']);
  if (h.temp <= 1 && (h.precip > 0 || h.kind === 'snow')) tips.push(['alert', 'wx.tip.ice', 'bad']);
  else if (h.temp <= 5) tips.push(['thermo', 'wx.tip.cold', 'warn']);
  if (h.temp >= 28) tips.push(['sun', 'wx.tip.heat', 'warn']);
  if (h.kind === 'fog') tips.push(['fog', 'wx.tip.fog', 'warn']);
  if (h.wind >= 35) tips.push(['wind', 'wx.tip.wind', 'warn']);
  return tips.length ? tips : [['check', 'wx.tip.ok', 'ok']];
}

function wxReadout(h) {
  const extra = h.precip > 0 ? t('wx.mm', { n: h.precip }) : (h.prob ? t('wx.prob', { n: h.prob }) : null);
  return el('div', { class: 'wx-now' },
    el('div', { class: `wx-ico k-${h.kind}` }, icon(wxKind(h)[0])),
    el('div', {}, el('b', { class: 'wx-temp' }, deg(h.temp)),
      el('span', { class: 'wx-desc' }, [t(wxKind(h)[1]), t('wx.wind', { n: Math.round(h.wind) }), extra].filter(Boolean).join(' · '))));
}

/** Clickable hours; `labels[i]` is what the chip says (time, or "now"). */
function wxStrip(items, labels, sel, pick) {
  return el('div', { class: 'wx-hours', role: 'group', 'aria-label': t('wx.hours') }, items.map((h, i) =>
    el('button', {
      type: 'button', class: `wx-h${i === sel ? ' on' : ''}`, 'aria-pressed': String(i === sel),
      title: `${labels[i]} · ${deg(h.temp)} · ${t(wxKind(h)[1])}`, onclick: () => pick(i),
    }, el('span', {}, labels[i]), icon(wxKind(h)[0]), el('b', {}, deg(h.temp)))));
}

function wxDay(iso) {
  const d = new Date(`${iso.slice(0, 10)}T12:00:00`);
  return d.toLocaleDateString(locale(), { day: 'numeric', month: 'short' });
}

function renderWeather() {
  const box = $('weather-panel');
  box.hidden = state.tab !== 'home';
  if (box.hidden) return;
  const w = state.weather;
  if (w === undefined) { box.replaceChildren(el('div', { class: 'loading' }, t('loading.data'))); return; }
  if (!w) { box.replaceChildren(el('div', { class: 'err-text' }, t('wx.error'))); return; }

  const here = w.here;
  const nowItems = [here.current, ...here.hours];
  const nowLabels = [t('wx.nowShort'), ...here.hours.map((h) => h.time.slice(11, 16))];
  const nowSel = Math.min(state.wxSel.now, nowItems.length - 1);
  const a = w.arrival;
  const pickNow = (i) => { state.wxSel.now = i; renderWeather(); };
  const pickArr = (i) => { state.wxSel.arr = i; renderWeather(); };

  const nowCard = el('div', { class: 'wx-card' },
    el('h4', {}, t('wx.now', { city: here.city })),
    el('p', { class: 'wx-sub' }, nowSel ? t('wx.at', { time: nowLabels[nowSel] }) : t('wx.current')),
    wxReadout(nowItems[nowSel]),
    wxStrip(nowItems, nowLabels, nowSel, pickNow),
    a ? null : el('div', { class: 'wx-tips' }, wxTips(nowItems[nowSel]).map(([ico, key, cls]) =>
      el('span', { class: `badge badge-${cls}` }, icon(ico), t(key)))));

  let arrCard;
  if (!a && state.flight) {
    arrCard = el('div', { class: 'wx-card' }, el('h4', {}, t('wx.arrivalQ')), el('p', { class: 'wx-desc' }, t('wx.arrNone')));
  } else if (!a) {
    arrCard = el('button', { type: 'button', class: 'wx-card wx-hint', 'data-action': 'flight' },
      el('div', { class: 'wx-ico' }, icon('plane')),
      el('h4', {}, t('wx.arrivalQ')), el('p', {}, t('wx.noFlight')));
  } else {
    const city = a.here ? here.city : a.city;
    const time = a.at.slice(11, 16);
    const day = a.at.slice(0, 10) !== here.current.time.slice(0, 10) ? ` · ${wxDay(a.at)}` : '';
    const head = [el('h4', {}, t('wx.arrival', { city })), el('p', { class: 'wx-sub' }, t('wx.arrAt', { flight: a.flight, time }) + day)];
    if (!a.hours.length) {
      arrCard = el('div', { class: 'wx-card' }, head, el('p', { class: 'wx-desc' }, t('wx.tooFar')));
    } else {
      const sel = Math.min(state.wxSel.arr, a.hours.length - 1);
      const h = a.hours[sel];
      let cmp = null;
      if (!a.here) {
        const diff = Math.round(h.temp) - Math.round(here.current.temp);
        const key = diff > 0 ? 'wx.warmer' : diff < 0 ? 'wx.colder' : 'wx.same';
        cmp = el('p', { class: 'wx-cmp' }, t(key, { n: Math.abs(diff), city: here.city }));
      }
      arrCard = el('div', { class: 'wx-card wx-arr' }, head, wxReadout(h), cmp,
        wxStrip(a.hours, a.hours.map((x) => x.time.slice(11, 16)), sel, pickArr),
        el('div', { class: 'wx-tips' }, wxTips(h).map(([ico, key, cls]) =>
          el('span', { class: `badge badge-${cls}` }, icon(ico), t(key)))));
    }
  }

  fill(box,
    el('div', { class: 'nowopen-head' }, el('h3', {}, t('wx.h')),
      el('a', { href: w.source.url, target: '_blank', rel: 'noopener' }, w.source.title)),
    el('div', { class: 'wx-grid' }, nowCard, arrCard));
}

/** The landing hour among the hours around it (the backend sends 1 hour before .. 4 after). */
function landingIndex(a) {
  if (!a?.hours?.length) return 0;
  const i = a.hours.findIndex((h) => h.time.slice(0, 13) === a.at.slice(0, 13));
  return i < 0 ? 0 : i;
}

async function loadWeather() {
  const req = ++weatherReq;
  try {
    const w = await fetchWeather(iata, state.flight);
    if (req !== weatherReq) return;          // the flight changed meanwhile
    state.weather = w;
    state.wxSel = { now: 0, arr: landingIndex(w.arrival) };
    state.sources.weather = { title: () => t('src.weather'), url: w.source.url, fetched_at: w.fetched_at, ico: 'sun' };
  } catch {
    if (req !== weatherReq) return;
    state.weather = null;
    delete state.sources.weather;
  }
  renderWeather();
  renderSources();
}

// ---------------------------------------------------------------- sources
function renderSources() {
  $('srcs').replaceChildren(...Object.values(state.sources).map((s) =>
    el('a', { class: 'chip', href: s.url, target: '_blank', rel: 'noopener' },
      icon(s.ico || 'doc'), s.title(), ' ', el('em', {}, `· ${ago(s.fetched_at)}`))));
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
        s.updated ? ` · ${t('chat.updated', { d: s.updated })}` : '')));
  }
}

function resetChat() {
  body.replaceChildren(el('span', { class: 'day' },
    t('chat.today', { time: new Date().toLocaleTimeString(locale(), { hour: '2-digit', minute: '2-digit' }) })));
  addMsg('msg-bot', t('chat.hello', { city: state.airport.city }));
}

function renderSuggestions() {
  const items = [
    ['plane', state.flight ? t('sug.boarding', { f: state.flight }) : t('sug.boardingMine')],
    ['wheelchair', t('sug.wheelchair')],
    ['shield', t('sug.powerbank')],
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
    const res = await ask(question, getLang(), state.flight, iata);
    typing.remove();
    addAnswerSources(addMsg('msg-bot', res.answer), res.sources || []);
  } catch {
    typing.remove();
    addMsg('msg-bot error', t('chat.error'));
  } finally {
    body.scrollTop = body.scrollHeight;
    state.busy = false;
    $('send').disabled = false;
  }
}

// ---------------------------------------------------------------- voice input
// Browser speech recognition (Web Speech API: Chrome, Edge, Safari). The recognised text is
// typed into the field as you speak and sent as a normal question when you stop. Recognition
// uses the site language. Without browser support (Firefox) the mic button stays hidden.
const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
const mic = $('mic');
const voice = { rec: null, text: '', hint: null };

function setMic(on) {
  mic.classList.toggle('on', on);
  mic.setAttribute('aria-pressed', String(on));
  mic.dataset.tTitle = on ? 'mic.stop' : 'mic.start';
  mic.dataset.tAria = mic.dataset.tTitle;
  mic.title = t(mic.dataset.tTitle);
  mic.setAttribute('aria-label', mic.title);
  if (on) $('question').placeholder = t('mic.listening');
  else if (!voice.hint) $('question').placeholder = t('ask.anything');   // keep an error hint visible
}

/** Short message in the field's placeholder (mic denied, nothing heard...). */
function micHint(key) {
  const input = $('question');
  input.value = '';
  input.placeholder = t(key);
  clearTimeout(voice.hint);
  voice.hint = setTimeout(() => { input.placeholder = t('ask.anything'); }, 5000);
}

function startVoice() {
  if (state.busy) return;
  const rec = new Recognition();
  rec.lang = locale();
  rec.interimResults = true;
  rec.continuous = false;
  rec.maxAlternatives = 1;
  voice.rec = rec;
  voice.text = '';
  rec.onresult = (e) => {
    voice.text = [...e.results].map((r) => r[0].transcript).join('').trim();
    $('question').value = voice.text;
  };
  rec.onerror = (e) => {
    voice.text = '';
    if (e.error === 'aborted') return;        // stopped by us (language change)
    micHint({ 'not-allowed': 'mic.denied', 'service-not-allowed': 'mic.denied', 'no-speech': 'mic.noSpeech',
      'audio-capture': 'mic.noDevice' }[e.error] || 'mic.error');
  };
  rec.onend = () => {
    voice.rec = null;
    const text = voice.text;
    setMic(false);
    if (voice.hint && !text) return;          // keep the error hint visible
    if (text) { $('question').value = ''; sendQuestion(text); }
  };
  clearTimeout(voice.hint);
  voice.hint = null;
  setMic(true);
  try {
    rec.start();
  } catch {
    voice.rec = null;
    setMic(false);
    micHint('mic.error');
  }
}

if (Recognition) {
  mic.hidden = false;
  mic.addEventListener('click', () => (voice.rec ? voice.rec.stop() : startVoice()));
}

// ---------------------------------------------------------------- language
/** The passenger picked another language: redraw everything JS has drawn (static HTML is done by i18n.js). */
function onLangChange() {
  voice.rec?.abort();                 // recognition runs in the old language: stop it
  paintHeader();
  state.card?.();
  renderBoard();
  if (state.rawTabs) {
    state.tabs = translateTabs(state.rawTabs);
    // live views hold translated labels: rebuild them (data itself is cached); keep "known empty"
    for (const k of Object.keys(state.live)) if (state.live[k]) delete state.live[k];
    renderTab(state.tab);
  } else renderWeather();
  renderSources();
  renderSuggestions();
  if (body.querySelectorAll('.msg').length <= 1) resetChat();   // only the greeting: greet again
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
  const el2 = e.target.closest('[data-tab], [data-go], [data-ask], [data-action]');
  if (!el2) return;
  if (el2.dataset.tab || el2.dataset.go) { renderTab(el2.dataset.tab || el2.dataset.go); return; }
  if (el2.dataset.action === 'flight') {
    if (state.flight) sendQuestion(t('sug.boarding', { f: state.flight }));
    else { window.scrollTo({ top: 0, behavior: 'smooth' }); $('flight-input').focus(); }
    return;
  }
  if (el2.dataset.ask) {
    sendQuestion(el2.dataset.ask);
    if (window.innerWidth <= 1100) $('chat').scrollIntoView({ behavior: 'smooth' });
  }
});

// Until /api/v1/airports answers, assume a third language saved earlier belongs to this
// airport's country; loadHeader() corrects it (and falls back to Ukrainian if it doesn't).
bindLangSwitch(storedLocal(), onLangChange);

// ---------------------------------------------------------------- start
paintHeader();
resetChat();
renderSuggestions();
Promise.all([
  // re-greet with the real city name, unless the passenger already started talking
  loadHeader().then(() => { if (body.querySelectorAll('.msg').length <= 1) resetChat(); }),
  Promise.all([fetchTabs(iata), loadAvailability()])
    .then(([raw]) => {
      state.rawTabs = raw;
      state.tabs = translateTabs(raw);
      applyTabVisibility();
      renderTab(state.tab);
    })
    .catch(() => $('help').replaceChildren(el('div', { class: 'err-text' }, t('tabs.error')))),
  loadFlight(state.flight),
  loadBoard(),
]).then(() => {
  if (location.hash === '#chat') { $('chat').scrollIntoView(); $('question').focus(); }
});
setInterval(() => { if (!document.hidden) loadBoard({ quiet: true }); }, BOARD_REFRESH_MS);
setInterval(() => { if (!document.hidden) loadWeather(); }, WEATHER_REFRESH_MS);
