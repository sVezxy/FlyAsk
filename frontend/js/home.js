import { fetchAirports, fetchAirportFlight, resolveAirport, el } from './api.js';

const form = document.getElementById('search');
const airportInput = document.getElementById('airport');
const flightInput = document.getElementById('flight');
const submitBtn = document.getElementById('submit');
const errorBox = document.getElementById('error');

let airports = [];

function showError(text) {
  errorBox.textContent = text;
  errorBox.classList.toggle('hidden', !text);
}

async function init() {
  try {
    airports = await fetchAirports();
  } catch {
    showError('Сервер недоступний. Запустіть бекенд: uvicorn app.api:app --reload');
    return;
  }
  const list = document.getElementById('airport-list');
  const popular = document.getElementById('popular');
  for (const a of airports) {
    list.append(el('option', { value: a.iata }, `${a.city} — ${a.name}`));
    popular.append(el('button', {
      type: 'button',
      class: 'chip',
      onclick: () => { airportInput.value = a.iata; flightInput.focus(); },
    }, el('b', {}, a.iata), a.city));
  }
}

form.addEventListener('submit', async (e) => {
  e.preventDefault();
  showError('');
  const airport = resolveAirport(airports, airportInput.value);
  const flight = flightInput.value.trim();
  if (!airport) { showError('Вкажіть аеропорт: місто або 3-літерний код (KSC, VIE…)'); airportInput.focus(); return; }
  if (!flight) { showError('Вкажіть номер рейсу з квитка, напр. W46158'); flightInput.focus(); return; }

  submitBtn.disabled = true;
  submitBtn.textContent = 'Шукаємо…';
  try {
    const data = await fetchAirportFlight(airport.iata, flight);
    const params = new URLSearchParams({ airport: airport.iata, flight: data.flight });
    location.href = `airport.html?${params}`;
  } catch (err) {
    showError(err.status === 404 ? err.message : 'Не вдалося отримати дані про рейс. Спробуйте ще раз.');
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = '🔍 Знайти';
  }
});

document.querySelectorAll('#langs button').forEach((b) => b.addEventListener('click', () => {
  document.querySelectorAll('#langs button').forEach((x) => x.classList.toggle('active', x === b));
  localStorage.setItem('lang', b.dataset.lang);
}));

init();
