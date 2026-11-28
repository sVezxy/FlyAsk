// Landing page: airport + flight search, popular chips, airport cards, answer language.
import { fetchAirports, fetchAirportFlight, resolveAirport, bindLangSwitch, el, icon } from './api.js';

const form = document.getElementById('search');
const btn = document.getElementById('search-btn');
const errorBox = document.getElementById('search-err');
const PLANE = 'M17.8 19.2 16 11l3.5-3.5C21 6 21.5 4 21 3c-1-.5-3 0-4.5 1.5L13 8 4.8 6.2c-.5-.1-.9.1-1.1.5l-.3.5c-.2.5-.1 1 .3 1.3L9 12l-2 3H4l-1 1 3 2 2 3 1-1v-3l3-2 3.5 5.3c.3.4.8.5 1.3.3l.5-.2c.4-.3.6-.7.5-1.2z';

let airports = [];

const airportUrl = (iata, flight) =>
  `airport.html?${new URLSearchParams(flight ? { airport: iata, flight } : { airport: iata })}`;

function showError(text) {
  errorBox.textContent = text;
  errorBox.hidden = !text;
}

function renderAirports() {
  const list = document.getElementById('airport-list');
  const popular = document.getElementById('popular');
  const cards = document.getElementById('airport-cards');
  list.replaceChildren();
  cards.replaceChildren();
  popular.replaceChildren('Популярні:');

  airports.forEach((a, i) => {
    list.append(el('option', { value: a.iata }, `${a.city} — ${a.name}`));
    popular.append(' ', el('button', {
      type: 'button', class: 'chip', title: `Обрати ${a.city}`,
      onclick: () => { form.airport.value = a.iata; showError(''); form.flight.focus(); },
    }, el('b', {}, a.iata), ` ${a.city}`));

    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('class', 'ap-plane i');
    svg.setAttribute('viewBox', '0 0 24 24');
    svg.innerHTML = `<path d="${PLANE}"/>`;
    cards.append(el('a', { class: `ap${i === 0 ? ' featured' : ''}`, href: airportUrl(a.iata) },
      svg,
      el('div', { class: 'ap-code' }, a.iata),
      el('h3', {}, a.name),
      el('p', {}, `${a.city}, ${a.country}`),
      el('div', { class: 'ap-foot' },
        el('span', { class: 'badge badge-ok' }, el('span', { class: 'dot' }), 'Табло онлайн'),
        el('span', { class: 'go' }, icon('right')))));
  });
  if (airports.length % 4) {
    cards.append(el('div', { class: 'ap soon' },
      el('div', { class: 'ap-code' }, '+'),
      el('h3', {}, 'Ваш аеропорт'),
      el('p', {}, 'Підключимо дані за кілька днів'),
      el('div', { class: 'ap-foot' }, el('span', { class: 'badge badge-steel' }, 'Скоро'))));
  }
}

async function init() {
  try {
    airports = await fetchAirports();
    renderAirports();
  } catch {
    showError('Сервер недоступний. Запустіть бекенд: uvicorn app.main:app --reload');
  }
}

form.addEventListener('submit', async (e) => {
  e.preventDefault();
  showError('');
  const airport = resolveAirport(airports, form.airport.value);
  const flight = form.flight.value.trim().replace(/\s+/g, '').toUpperCase();
  if (!airport) {
    showError('Вкажіть аеропорт: місто або 3-літерний код (KSC, VIE…)');
    form.airport.focus();
    return;
  }
  if (!flight) { location.href = airportUrl(airport.iata); return; }

  // Check the flight first, so a typo is reported here and not on an empty page.
  btn.disabled = true;
  btn.querySelector('span').textContent = 'Шукаємо…';
  try {
    const data = await fetchAirportFlight(airport.iata, flight);
    location.href = airportUrl(airport.iata, data.flight);
  } catch (err) {
    showError(err.status === 404 ? err.message : 'Не вдалося отримати дані про рейс. Спробуйте ще раз.');
    btn.disabled = false;
    btn.querySelector('span').textContent = 'Знайти';
  }
});
form.airport.addEventListener('input', () => showError(''));
form.flight.addEventListener('input', () => showError(''));
// Back/forward cache: never come back to a stuck "Шукаємо…" button.
window.addEventListener('pageshow', () => { btn.disabled = false; btn.querySelector('span').textContent = 'Знайти'; });

bindLangSwitch();
init();
