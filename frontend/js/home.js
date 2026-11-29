// Landing page: airport + flight search, popular chips, airport cards, site language.
import { fetchAirports, onboardAirport, fetchAirportFlight, resolveAirport, el, icon } from './api.js';
import { t, tOr, bindLangSwitch } from './i18n.js';

const form = document.getElementById('search');
const btn = document.getElementById('search-btn');
const btnText = btn.querySelector('[data-t]');
// Dots after the text in the search button while searching: 1, 2, 3, 1, 2, 3… (css/onboarding.css).
btn.append(el('b', { class: 'btn-dots', 'aria-hidden': 'true' }, el('i'), el('i'), el('i')));
const errorBox = document.getElementById('search-err');
const PLANE = 'M17.8 19.2 16 11l3.5-3.5C21 6 21.5 4 21 3c-1-.5-3 0-4.5 1.5L13 8 4.8 6.2c-.5-.1-.9.1-1.1.5l-.3.5c-.2.5-.1 1 .3 1.3L9 12l-2 3H4l-1 1 3 2 2 3 1-1v-3l3-2 3.5 5.3c.3.4.8.5 1.3.3l.5-.2c.4-.3.6-.7.5-1.2z';

let airports = [];
let error = null;          // [key, vars] of the message shown under the search, or null
let busy = false;

const airportUrl = (iata, flight) =>
  `airport.html?${new URLSearchParams(flight ? { airport: iata, flight } : { airport: iata })}`;
const apName = (a) => tOr(`apname.${a.iata}`, a.name);
const apCountry = (a) => tOr(`country.${a.country_code}`, a.country);

/** Error under the search: an i18n key (redrawn on language change) or a text from the server. */
function showError(key, vars = {}) {
  error = key ? [key, vars] : null;
  paintError();
}
function paintError() {
  errorBox.textContent = error ? t(...error) : '';
  errorBox.hidden = !error;
}
function paintButton() {
  btn.disabled = busy;
  btn.classList.toggle('is-loading', busy);
  // the animated dots replace the "…" of "Searching…"
  btnText.textContent = busy ? t('search.busy').replace(/…$/, '') : t('search.btn');
}

function renderAirports() {
  const list = document.getElementById('airport-list');
  const popular = document.getElementById('popular');
  const cards = document.getElementById('airport-cards');
  list.replaceChildren();
  cards.replaceChildren();
  popular.replaceChildren(t('popular'));

  airports.forEach((a, i) => {
    list.append(el('option', { value: a.iata }, `${a.city} — ${apName(a)}`));
    popular.append(' ', el('button', {
      type: 'button', class: 'chip', title: t('home.pick', { city: a.city }),
      onclick: () => { form.airport.value = a.iata; showError(null); form.flight.focus(); },
    }, el('b', {}, a.iata), ` ${a.city}`));

    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('class', 'ap-plane i');
    svg.setAttribute('viewBox', '0 0 24 24');
    svg.innerHTML = `<path d="${PLANE}"/>`;
    cards.append(el('a', { class: `ap${i === 0 ? ' featured' : ''}`, href: airportUrl(a.iata) },
      svg,
      el('div', { class: 'ap-code' }, a.iata),
      el('h3', {}, apName(a)),
      el('p', {}, `${a.city}, ${apCountry(a)}`),
      el('div', { class: 'ap-foot' },
        el('span', { class: 'badge badge-ok' }, el('span', { class: 'dot' }), t('home.boardOnline')),
        el('span', { class: 'go' }, icon('right')))));
  });
  if (airports.length % 4) {
    cards.append(el('div', { class: 'ap soon' },
      el('div', { class: 'ap-code' }, '+'),
      el('h3', {}, t('home.soon.h')),
      el('p', {}, t('home.soon.p')),
      el('div', { class: 'ap-foot' }, el('span', { class: 'badge badge-steel' }, t('home.soon.badge')))));
  }
}

function onLangChange() {
  document.title = t('home.title');
  renderAirports();
  paintError();
  paintButton();
}

async function init() {
  try {
    airports = await fetchAirports();
    renderAirports();
  } catch {
    showError('home.err.server');
  }
}

form.addEventListener('submit', async (e) => {
  e.preventDefault();
  showError(null);
  const rawAirport = form.airport.value.trim();
  const flight = form.flight.value.trim().replace(/\s+/g, '').toUpperCase();
  if (!rawAirport) {
    showError('home.err.airport');
    form.airport.focus();
    return;
  }

  let airport = resolveAirport(airports, rawAirport);
  const isKnown = airport && airports.some((a) => a.iata === airport.iata);

  // Unknown airport (new IATA, ICAO, or city name): automatically discover & onboard from open data.
  if (!isKnown) {
    busy = true;
    paintButton();
    try {
      airport = await onboardAirport(rawAirport);
      if (!airports.some((a) => a.iata === airport.iata)) airports.push(airport);
    } catch {
      showError('home.err.airport');
      busy = false;
      paintButton();
      form.airport.focus();
      return;
    }
  }

  if (!flight) { location.href = airportUrl(airport.iata); return; }

  // Check the flight first, so a typo is reported here and not on an empty page.
  busy = true;
  paintButton();
  try {
    const data = await fetchAirportFlight(airport.iata, flight);
    location.href = airportUrl(airport.iata, data.flight);
  } catch (err) {
    showError(err.status === 404 ? 'fl.notFound' : 'fl.error', { n: flight, iata: airport.iata });
    busy = false;
    paintButton();
  }
});
form.airport.addEventListener('input', () => showError(null));
form.flight.addEventListener('input', () => showError(null));
// Back/forward cache: never come back to a stuck "Шукаємо…" button.
window.addEventListener('pageshow', () => { busy = false; paintButton(); });

// Landing: always EN | УКР. The airport country's language (SK, DE, PL) is offered only on
// airport pages; a choice made there is kept for them, the landing shows English meanwhile.
bindLangSwitch(null, onLangChange);
document.title = t('home.title');
popularPlaceholder();
init();

function popularPlaceholder() {
  document.getElementById('popular').textContent = t('popular');
}
