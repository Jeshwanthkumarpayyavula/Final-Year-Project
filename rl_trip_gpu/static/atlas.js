(() => {
  const planner = $('trip');
  const destination = planner.elements.destination;
  const mapStatus = $('map-status');
  const dayPicker = $('map-days');
  const weatherContent = $('weather-content');
  const colors = ['#206454', '#bb6638', '#6158a6', '#987126', '#a64767', '#24698a'];
  let map, layers, activePlan, activeToken, completedToken, weatherVersion = 0;

  function chooseDestination(name) {
    destination.value = name;
    planner.elements.destination_mode.value = 'auto';
    destination.dispatchEvent(new Event('input', {bubbles: true}));
    destination.focus({preventScroll: true});
  }

  function coordinates(place) {
    return place && Number.isFinite(place.lat) && Number.isFinite(place.lon)
      ? [place.lat, place.lon] : null;
  }

  function configureMap() {
    if (!window.L) {
      mapStatus.hidden = false;
      mapStatus.textContent = 'The map could not load. You can still search destinations and use Google Maps links in your itinerary.';
      return;
    }
    map = L.map('trip-map', {scrollWheelZoom: false, minZoom: 3}).setView([21.0, 79.8], 5);
    const tiles = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>'
    });
    let tilesLoaded = false;
    tiles.on('tileload', () => { tilesLoaded = true; mapStatus.hidden = true; });
    tiles.on('tileerror', () => {
      if (tilesLoaded) return;
      mapStatus.hidden = false;
      mapStatus.textContent = 'Basemap tiles are unavailable. Destination and itinerary markers still work.';
    });
    tiles.addTo(map);
    layers = L.layerGroup().addTo(map);
    api('api/map-destinations').then(places => {
      if (activePlan) return;
      for (const place of places) {
        const point = coordinates(place);
        if (!point) continue;
        const popup = node('div', '', 'map-popup');
        const choose = node('button', 'Plan this destination', 'small primary');
        choose.type = 'button';
        choose.onclick = () => chooseDestination(place.name);
        popup.append(node('strong', place.name), choose);
        const mark = L.circleMarker(point, {radius: 6, color: '#ffffff', weight: 2,
          fillColor: '#216555', fillOpacity: 1}).addTo(layers);
        mark.bindTooltip(node('span', place.name));
        mark.bindPopup(popup);
      }
    }).catch(() => {
      mapStatus.hidden = false;
      mapStatus.textContent = 'Destination markers are unavailable. Search by name in the form.';
    });
  }

  function fitStops(points) {
    if (!points.length) return;
    if (points.length === 1) map.setView(points[0], 13);
    else map.fitBounds(points, {padding: [28, 28], maxZoom: 14});
  }

  function renderRoute(dayNumber = 0) {
    $('map-heading').textContent = activePlan.destination;
    $('map-hint').textContent = 'Stops are connected in visit order. Lines show approximate connections.';
    for (const choice of dayPicker.querySelectorAll('button'))
      choice.setAttribute('aria-pressed', String(Number(choice.dataset.day) === dayNumber));
    if (!layers) return;
    layers.clearLayers();
    const bounds = [];
    const base = coordinates(activePlan.map_base);
    if (base) {
      bounds.push(base);
      L.circleMarker(base, {radius: 8, color: '#fff', weight: 2, fillColor: '#192d25', fillOpacity: 1})
        .bindTooltip('Sightseeing base').addTo(layers);
    }
    for (let day = 1; day <= activePlan.request.days; day++) {
      if (dayNumber && dayNumber !== day) continue;
      const visits = activePlan.visits.filter(visit => visit.day === day && coordinates(visit));
      const color = colors[(day - 1) % colors.length];
      const points = visits.map(coordinates);
      bounds.push(...points);
      const route = base && points.length ? [base, ...points, base] : points;
      if (route.length > 1) L.polyline(route, {color, weight: 3, dashArray: '7 7'}).addTo(layers);
      visits.forEach((visit, index) => {
        const popup = node('div', '', 'map-popup');
        popup.append(node('strong', visit.name), node('p', 'Day ' + day + ' · ' + time(visit.arrival)));
        const link = node('a', 'Open in Google Maps');
        link.href = googleMapsUrl({...visit, map_pin: visit.map_pin === true}, visit.area || activePlan.destination);
        link.target = '_blank';
        link.rel = 'noopener';
        popup.append(link);
        const icon = L.divIcon({
          className: 'route-marker', html: '<span style="--pin:' + color + '">' + (index + 1) + '</span>',
          iconSize: [29, 29], iconAnchor: [14, 14]
        });
        L.marker(points[index], {icon, alt: visit.name}).bindPopup(popup).addTo(layers);
      });
    }
    fitStops(bounds);
  }

  function showMap(plan) {
    dayPicker.replaceChildren();
    for (let day = 0; day <= plan.request.days; day++) {
      const choice = node('button', day ? 'Day ' + day : 'All days', 'secondary small');
      choice.type = 'button';
      choice.dataset.day = day;
      choice.onclick = () => renderRoute(day);
      dayPicker.append(choice);
    }
    renderRoute();
  }

  function conditions(code) {
    if (code == null) return 'Forecast';
    if (code === 0) return 'Clear';
    if (code <= 3) return 'Cloud cover';
    if (code <= 48) return 'Fog';
    if (code <= 57) return 'Drizzle';
    if (code <= 67) return 'Rain';
    if (code <= 77) return 'Snow';
    if (code <= 82) return 'Showers';
    if (code < 95) return 'Snow showers';
    return 'Thunderstorms';
  }

  async function showWeather(tripToken) {
    const version = ++weatherVersion;
    weatherContent.replaceChildren(node('p', 'Checking the destination’s weather…', 'hint'));
    try {
      const data = await api('api/trip-weather/' + encodeURIComponent(tripToken));
      if (version !== weatherVersion) return;
      weatherContent.replaceChildren();
      if (data.past_trip) {
        weatherContent.append(node('p', 'Choose future travel dates for a forecast or seasonal outlook.', 'hint'));
        return;
      }
      const available = data.forecast.filter(day =>
        Number.isFinite(day.temperature_2m_min) && Number.isFinite(day.temperature_2m_max));
      if (available.length) {
        const cards = node('div', '', 'weather-cards');
        const format = new Intl.DateTimeFormat('en-IN', {
          weekday: 'short', day: 'numeric', month: 'short', timeZone: 'UTC'
        });
        for (const forecast of available) {
          const card = node('div', '', 'weather-reading');
          const rain = forecast.precipitation_probability_max;
          card.append(node('small', format.format(new Date(forecast.date))),
            node('strong', Math.round(forecast.temperature_2m_min) + '–' + Math.round(forecast.temperature_2m_max) + '°C'),
            node('span', conditions(forecast.weather_code) + (rain == null ? '' : ' · Rain up to ' + rain + '%')));
          cards.append(card);
        }
        weatherContent.append(cards);
      }
      for (const outlook of data.season) {
        const label = outlook.month + ' seasonal outlook';
        const group = node('div', '', 'season-reading');
        group.append(node('strong', label), node('p',
          'Typical daily low and high: ' + outlook.low + '–' + outlook.high + '°C. '
          + outlook.wet_days_pct + '% of days had at least 1 mm of precipitation in '
          + outlook.years.join('–') + '. Historical averages only.', 'hint'));
        weatherContent.append(group);
      }
      if (!available.length && !data.season.length) {
        weatherContent.append(node('p', 'Weather data is unavailable right now. Try again closer to your trip.', 'hint'));
        return;
      }
      if (available.length && available.length < data.date_count) {
        weatherContent.append(node('p', 'Daily forecasts are shown only for dates within the available forecast window.', 'hint'));
      }
      const source = node('a', 'Weather data by Open-Meteo', 'hint');
      source.href = 'https://open-meteo.com/';
      source.target = '_blank';
      source.rel = 'noopener';
      weatherContent.append(source);
    } catch {
      if (version === weatherVersion)
        weatherContent.textContent = 'Weather data could not be loaded. Your itinerary is ready.';
    }
  }

  planner.addEventListener('trip:ready', event => {
    const {plan, token, saved} = event.detail;
    activePlan = plan;
    activeToken = token;
    $('completion').hidden = !plan.feasible || completedToken === token;
    $('after-trip').hidden = completedToken !== token;
    $('use-split-total').hidden = $('feedback-details').hidden = !saved;
    showMap(plan);
    showWeather(token);
  });
  $('complete-trip').onclick = () => {
    if (!activePlan?.feasible || !activeToken) return;
    completedToken = activeToken;
    $('completion').hidden = true;
    $('completed-route').textContent = activePlan.origin + ' to ' + activePlan.destination
      + ' · Enter the group’s actual shared expenses.';
    $('after-trip').hidden = false;
    $('after-trip').focus();
  };
  for (const button of planner.querySelectorAll('[data-budget]')) {
    button.onclick = () => {
      planner.elements.budget_limit.value = button.dataset.budget;
      planner.elements.budget_limit.dispatchEvent(new Event('input', {bubbles: true}));
    };
  }
  planner.elements.budget_limit.addEventListener('input', () => {
    for (const button of planner.querySelectorAll('[data-budget]'))
      button.setAttribute('aria-pressed', String(button.dataset.budget === planner.elements.budget_limit.value));
  });
  $('reset-form').onclick = () => {
    planner.reset();
    planner.elements.budget_limit.dispatchEvent(new Event('input', {bubbles:true}));
    planner.elements.origin.dispatchEvent(new Event('input', {bubbles:true}));
    destination.dispatchEvent(new Event('input', {bubbles:true}));
    $('formerror').textContent = '';
    $('sample-status').textContent = '';
  };
  planner.addEventListener('invalid', event => {
    const details = event.target.closest('details');
    if (details) details.open = true;
  }, true);
  configureMap();
})();
