// Backend client. API_BASE is empty when the frontend is served by the same FastAPI app;
// set it (e.g. "http://localhost:8000") if the frontend is served separately.
const API_BASE = '';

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
export const fetchBoard = (iata, type = 'departures') =>
  request(`/api/v1/airports/${enc(iata)}/board?type=${enc(type)}`);
export const fetchAirportFlight = (iata, number) =>
  request(`/api/v1/airports/${enc(iata)}/flights/${enc(number)}`);
export const ask = (question, lang, flight) =>
  request('/ask', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question, lang, flight }),
  });

/** Find an airport by IATA code or city name (case/diacritics-insensitive). */
export function resolveAirport(airports, query) {
  const norm = (s) => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().trim();
  const q = norm(query);
  if (!q) return null;
  return airports.find((a) => norm(a.iata) === q || norm(a.city) === q)
    || airports.find((a) => norm(a.city).startsWith(q) || norm(a.name).includes(q))
    || (/^[a-z]{3}$/.test(q) ? { iata: q.toUpperCase(), city: q.toUpperCase(), name: q.toUpperCase() } : null);
}

/** "оновлено N хв тому" from an ISO timestamp. */
export function ago(iso) {
  const min = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 60000));
  if (min < 1) return 'щойно';
  if (min < 60) return `${min} хв тому`;
  return `${Math.round(min / 60)} год тому`;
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
