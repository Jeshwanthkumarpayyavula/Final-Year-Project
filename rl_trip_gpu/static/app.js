const $ = id => document.getElementById(id);
const money = value => new Intl.NumberFormat('en-IN', {
  style: 'currency', currency: 'INR', maximumFractionDigits: 0
}).format(value);
let token = null, current = null, gps = null, saved = false;

const form = $('trip');
const dateInput = $('date');
dateInput.value = new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
dateInput.defaultValue = dateInput.value;

function node(tag, text, className) {
  const element = document.createElement(tag);
  element.textContent = text;
  if (className) element.className = className;
  return element;
}

async function api(path, data) {
  const response = await fetch(path, data === undefined ? {} : {
    method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(data)
  });
  const result = await response.json();
  if (!response.ok) throw Error(result.error || 'Request failed.');
  return result;
}

function googleMapsUrl(place, destination) {
  const {lat, lon} = place;
  const coordinatesValid = Number.isFinite(lat) && Math.abs(lat) <= 90
    && Number.isFinite(lon) && Math.abs(lon) <= 180;
  const query = coordinatesValid && place.map_pin !== false ? lat + ',' + lon
    : [place.name, destination].filter(Boolean).join(', ');
  return query ? 'https://www.google.com/maps/search/?'
    + new URLSearchParams({api: '1', query}) : '';
}

function time(value) {
  return String(Math.floor(value / 60)).padStart(2, '0') + ':'
    + String(Math.floor(value % 60)).padStart(2, '0');
}

function show(plan) {
  current = plan;
  $('plan').hidden = $('itinerary-nav').hidden = false;
  $('route').textContent = plan.origin + ' to ' + plan.destination;
  $('total').textContent = money(plan.estimated_total);
  $('left').textContent = money(plan.estimated_per_person ?? plan.estimated_total / plan.request.people);
  $('places').textContent = plan.visits.length;
  $('feasible').textContent = plan.feasible ? 'Estimate includes contingency.'
    : plan.initial_base_exceeds_budget && plan.budget_mode === 'limit'
      ? 'Base expenses exceed the budget. Adjust spending or raise the limit.'
      : 'No visits fit the available time and costs. Try more sightseeing hours or a different selection.';

  const labels = {
    intercity_return_travel: 'Return travel', hotel_stay: 'Accommodation',
    food: 'Meals', shopping: 'Shopping', taxes_and_other: 'Taxes and extras',
    attractions_and_local_transport: 'Admission and local transport', contingency: 'Contingency'
  };
  $('breakdown').replaceChildren();
  for (const [key, value] of Object.entries(plan.breakdown)) {
    const row = node('div', '', 'costrow');
    row.append(node('span', labels[key] || key), node('strong', money(value)));
    $('breakdown').append(row);
  }
  $('travel').textContent = 'Return travel: ' + plan.travel_estimate.source
    + '. About ' + Math.round(plan.travel_estimate.distance_km) + ' km one way.';
  $('stay').textContent = plan.nights ? plan.rooms + ' room(s) for ' + plan.nights + ' night(s).' : 'No accommodation included.';
  $('hotels').replaceChildren();
  if (plan.hotel_options?.length) {
    $('hotels').append(node('h4', 'Nearby mapped hotels'));
    for (const hotel of plan.hotel_options) {
      const link = node('a', hotel.name);
      link.href = googleMapsUrl(hotel, plan.destination);
      link.target = '_blank';
      link.rel = 'noopener';
      const row = node('p', '');
      row.append(link);
      $('hotels').append(row);
    }
  }
  $('warnings').replaceChildren(...plan.warnings.map(warning => node('li', warning)));
  $('ai').textContent = '';
  $('categoryratings').replaceChildren();
  for (const category of new Set(plan.visits.map(visit => visit.category))) {
    const label = node('label', category + ' rating');
    const select = document.createElement('select');
    select.dataset.category = category;
    for (let i = 1; i <= 5; i++) {
      const option = node('option', String(i));
      option.value = i;
      option.selected = i === 3;
      select.append(option);
    }
    label.append(select);
    $('categoryratings').append(label);
  }
  window.renderTripDetails?.(plan);
  form.dispatchEvent(new CustomEvent('trip:ready', {detail: {plan, token, saved}}));
}

$('gps').onclick = () => {
  if (!navigator.geolocation) {
    $('gpsstatus').textContent = 'Location is unavailable. Enter your starting city.';
    return;
  }
  navigator.geolocation.getCurrentPosition(position => {
    gps = {lat: position.coords.latitude, lon: position.coords.longitude};
    $('gpsstatus').textContent = 'Using your current location as the starting point.';
  }, () => {
    $('gpsstatus').textContent = 'Could not access your location. Enter your starting city.';
  }, {timeout: 12000, enableHighAccuracy: false});
};
form.elements.origin.addEventListener('input', () => { gps = null; $('gpsstatus').textContent = ''; });

const ownCar = form.elements.own_car;
function updateTransportFields() {
  const driving = ownCar.checked;
  $('own-car-cost').hidden = !driving;
  $('standard-transport').hidden = driving;
  form.elements.fuel_total.disabled = !driving;
  form.elements.fuel_total.required = driving;
}
ownCar.addEventListener('change', updateTransportFields);
form.addEventListener('reset', () => queueMicrotask(updateTransportFields));
updateTransportFields();

form.onsubmit = async event => {
  event.preventDefault();
  if ($('build').disabled) return;
  $('build').disabled = true;
  $('build').textContent = 'Building your itinerary…';
  $('formerror').textContent = '';
  try {
    const fields = new FormData(form);
    const data = Object.fromEntries(fields);
    for (const key of ['fuel_total','days','people','hours','hotel','rooms','nights','food','shopping','extras'])
      data[key] = Number(data[key]);
    for (const key of ['hotel_discovery','save','sampled','include_leisure']) data[key] = fields.has(key);
    data.interests = fields.getAll('interest');
    if (fields.has('own_car')) {
      data.local_mode = 'own_car';
      data.intercity_mode = 'car';
    }
    delete data.own_car;
    if (fields.get('budget_limit')) {
      data.budget = Number(fields.get('budget_limit'));
      data.budget_mode = 'target';
    }
    data.excluded_ids = window.tripExcludedIds?.() ?? [];
    data.selected_attractions = fields.getAll('selected_attraction');
    if (gps) Object.assign(data, gps);
    const result = await api('api/plan', data);
    token = result.token;
    saved = result.saved;
    $('actual').value = '';
    $('extra-spend').value = '0';
    $('feedbackstatus').textContent = '';
    show(result.plan);
  } catch (error) {
    $('formerror').textContent = error.message;
  } finally {
    $('build').disabled = false;
    $('build').textContent = 'Build my itinerary';
    form.dispatchEvent(new Event('trip:submitted'));
  }
};

$('download').onclick = () => {
  const url = URL.createObjectURL(new Blob([JSON.stringify(current, null, 2)], {type: 'application/json'}));
  const anchor = node('a', '');
  anchor.href = url;
  anchor.download = 'my-trip.json';
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
};

$('explain').onclick = async () => {
  $('explain').disabled = true;
  $('ai').textContent = 'Preparing an explanation…';
  try {
    $('ai').textContent = (await api('api/explain', {token})).text;
  } catch (error) {
    $('ai').textContent = error.message;
  } finally {
    $('explain').disabled = false;
  }
};

$('feedback').onclick = async () => {
  if (!saved || $('actual').value === '' || !$('actual').checkValidity()) {
    $('feedbackstatus').textContent = saved ? 'Enter the actual group spending first.' : 'Save a plan locally to leave feedback.';
    return;
  }
  $('feedback').disabled = true;
  try {
    const categories = Object.fromEntries([...$('categoryratings').querySelectorAll('select')]
      .map(select => [select.dataset.category, Number(select.value)]));
    const result = await api('api/feedback', {
      token, actual: Number($('actual').value), rating: Number($('rating').value), categories
    });
    $('feedbackstatus').textContent = 'Feedback saved. Your profile preferences and cost estimates have been updated.';
  } catch (error) {
    $('feedbackstatus').textContent = error.message;
  } finally {
    $('feedback').disabled = false;
  }
};
