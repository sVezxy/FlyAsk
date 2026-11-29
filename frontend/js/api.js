// Backend client — the ONLY place that talks to the server.
// API_BASE is empty when the frontend is served by the same FastAPI app;
// set it (e.g. "http://localhost:8000") if the frontend is served separately.
const API_BASE = '';
import { t } from './i18n.js';

async function request(path, options) {
  const res = await fetch(API_BASE + path, options);
  let data = null;
  try { data = await res.json(); } catch { /* empty body */ }
  if (!res.ok) {
    const err = new Error((data && data.detail) || `HTTP ${res.status}`);
    err.status = res.status;
    throw err;
  }
  return data;
}

const enc = encodeURIComponent;

export const fetchAirports = () => request('/api/v1/airports');
/** Automatically discover and onboard any airport not yet in the list (by IATA, ICAO, or city). */
export const onboardAirport = (query) =>
  request('/api/v1/airports/onboard', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ query }),
  });
export const fetchBoard = (iata, type = 'departures') =>
  request(`/api/v1/airports/${enc(iata)}/board?type=${enc(type)}`);
export const fetchAirportFlight = (iata, number) =>
  request(`/api/v1/airports/${enc(iata)}/flights/${enc(number.replace(/\s+/g, ''))}`);
/** From the database: places (OSM + manual), rules and passenger rights. */
export const fetchServices = (iata) => request(`/api/v1/airports/${enc(iata)}/services`);
export const fetchRules = (iata) => request(`/api/v1/airports/${enc(iata)}/rules`);
export const fetchTransport = (iata) => request(`/api/v1/airports/${enc(iata)}/transport`);
/** Open-Meteo via the backend: now at the airport and, with a flight, the hours around landing. */
export const fetchWeather = (iata, flight) =>
  request(`/api/v1/airports/${enc(iata)}/weather${flight ? `?flight=${enc(flight)}` : ''}`);
/** Chat: `airport` is the IATA code of the open airport, so the answer is about it. */
export const ask = (question, lang, flight, airport) =>
  request('/ask', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question, lang, flight, airport }),
  });

/** Static tab content (services, rules, transport): curated file per airport, generic otherwise. */
export async function fetchTabs(iata) {
  try {
    return await request(`data/airport-${enc(iata.toUpperCase())}.json`);
  } catch {
    return request('data/airport-default.json');
  }
}

/** Find an airport by IATA code or city name (case/diacritics-insensitive). */
export function resolveAirport(airports, query) {
  const norm = (s) => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().trim();
  const q = norm(query);
  if (!q) return null;
  return airports.find((a) => norm(a.iata) === q || norm(a.city) === q)
    || airports.find((a) => norm(a.city).startsWith(q) || norm(a.name).includes(q))
    || (/^[a-z]{3}$/.test(q) ? { iata: q.toUpperCase(), city: q.toUpperCase(), name: q.toUpperCase() } : null);
}

/** "N хв тому" from an ISO timestamp, in the site language. */
export function ago(iso) {
  const min = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 60000));
  if (min < 1) return t('ago.now');
  if (min < 60) return t('ago.min', { n: min });
  if (min < 24 * 60) return t('ago.h', { n: Math.round(min / 60) });
  return t('ago.d', { n: Math.round(min / 1440) });
}

/** avionio status ("Delayed", "Estimated 21:15", "Landed 14:02") -> [badge class, text in the site language]. */
const STATUS = [
  [/cancel/, 'bad', 'st.cancelled'],
  [/divert/, 'bad', 'st.diverted'],
  [/delay/, 'warn', 'st.delayed'],
  [/boarding/, 'ok', 'st.boarding'],
  [/gate clos/, 'warn', 'st.gateClosed'],
  [/check-?in/, 'ok', 'st.checkin'],
  [/depart/, 'steel', 'st.departed'],
  [/land/, 'steel', 'st.landed'],
  [/arriv/, 'steel', 'st.arrived'],
  [/estimat|expect/, 'ok', 'st.expected'],
  [/on time/, 'ok', 'st.onTime'],
  [/schedul/, 'ok', 'st.scheduled'],
];
export function statusInfo(status = '') {
  const s = status.toLowerCase();
  const time = (status.match(/\d{1,2}:\d{2}/) || [])[0];
  for (const [re, cls, key] of STATUS) {
    if (re.test(s)) return [cls, time ? `${t(key)} ${time}` : t(key)];
  }
  return ['steel', status || t('st.scheduled')];
}

/** Tiny DOM helper: el('div', {class: 'x'}, 'text', child). Text is always textContent. */
export function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v == null || v === false) continue;
    if (k === 'class') node.className = v;
    else if (k.startsWith('on')) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v);
  }
  for (const c of children.flat()) {
    if (c == null || c === false) continue;
    node.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return node;
}

/** node.replaceChildren() that skips null/false (replaceChildren would print them as "null"). */
export function fill(node, ...children) {
  node.replaceChildren(...children.flat().filter((c) => c != null && c !== false));
  return node;
}

/** Inline SVG icon from js/icons.js (loaded as a classic script before the modules). */
export function icon(name, cls = '') {
  const t = document.createElement('template');
  t.innerHTML = `<svg class="i ${cls}" viewBox="0 0 24 24" aria-hidden="true">${window.ICONS?.[name] || ''}</svg>`;
  return t.content.firstChild;
}

// Site language (interface + chat answers): js/i18n.js.
export { getLang, bindLangSwitch, setLocalLang } from './i18n.js';
