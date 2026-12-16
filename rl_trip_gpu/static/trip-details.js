(() => {
  const form = $('trip');
  const destination = form.elements.destination;
  const skipped = new Map();
  let latest = null;
  let samplePending = false;
  const sampleStatus = $('sample-status');

  $('sample-trip').onclick = () => {
    if ($('build').disabled) return;
    const sample = {
      origin: 'Chennai', destination: 'Mysuru', days: 2, people: 2, hours: 7,
      intercity_mode: 'train', local_mode: 'public',
      fuel_total: '', hotel: 1500, rooms: 1, nights: 1,
      food: 500, shopping: 500, extras: 300, destination_mode: 'offline'
    };
    for (const [name, value] of Object.entries(sample)) form.elements[name].value = value;
    for (const name of ['save', 'hotel_discovery', 'own_car', 'include_leisure']) form.elements[name].checked = false;
    form.elements.own_car.dispatchEvent(new Event('change'));
    for (const interest of form.querySelectorAll('[name="interest"]'))
      interest.checked = ['heritage', 'nature'].includes(interest.value);
    form.elements.origin.dispatchEvent(new Event('input', {bubbles: true}));
    destination.dispatchEvent(new Event('input', {bubbles: true}));
    if (!form.reportValidity()) return;
    samplePending = true;
    extra.value = '0';
    sampleStatus.textContent = 'Generating the offline sample…';
    form.requestSubmit();
  };
  form.addEventListener('trip:submitted', () => {
    if (!samplePending) return;
    samplePending = false;
    sampleStatus.textContent = $('formerror').textContent || 'The sample could not be generated.';
  });

  window.tripExcludedIds = () => [...skipped.keys()];
  function updateSkipped() {
    $('excluded-summary').hidden = $('reset-exclusions').hidden = !skipped.size;
    $('excluded-summary').textContent = skipped.size
      ? 'Skipped stops for your next plan: ' + [...skipped.values()].join(', ') : '';
  }
  destination.addEventListener('input', () => { skipped.clear(); updateSkipped(); });
  $('reset-exclusions').onclick = () => { skipped.clear(); updateSkipped(); };

  function visitMapUrl(visit, plan) {
    return googleMapsUrl(visit, visit.area || plan.destination);
  }

  window.addTripStopDetails = (row, visit, plan) => {
    const link = visitMapUrl(visit, plan);
    if (link) {
      const anchor = node('a', 'Open in Google Maps');
      anchor.href = link;
      anchor.target = '_blank';
      anchor.rel = 'noopener';
      row.append(anchor, document.createTextNode(' '));
    }
    const skip = node('button', 'Skip and replan', 'secondary small');
    skip.type = 'button';
    skip.onclick = () => {
      skipped.set(visit.id, visit.name);
      updateSkipped();
      form.requestSubmit();
    };
    row.append(skip);
    if (visit.venue_kind && visit.source?.startsWith('https://')) {
      const official = node('a', 'Official venue site');
      official.href = visit.source;
      official.target = '_blank';
      official.rel = 'noopener';
      row.append(official);
    }
  };

  const extra = $('extra-spend');
  function budgetAmounts() {
    const extraCost = extra.validity.valid ? Number(extra.value || 0) : 0;
    const base = Number(latest.estimated_total);
    const revised = Math.round((base + extraCost) * 100) / 100;
    return {extraCost, base, revised};
  }
  const rupees = value => dayMoney.format(value);

  function budgetRows() {
    const {extraCost, base, revised} = budgetAmounts();
    return [
      ['Original estimate', rupees(base)],
      ['Extra expense', rupees(extraCost)],
      ['Revised estimate', rupees(revised)]
    ];
  }
  function updateBudget() {
    const metrics = $('budget-status');
    metrics.replaceChildren();
    for (const [label, value] of budgetRows()) {
      const card = node('div', '');
      card.append(node('dt', label), node('dd', value));
      metrics.append(card);
    }
  }
  const costLabels = {
    intercity_return_travel: 'Intercity transport or group fuel',
    hotel_stay: 'Accommodation',
    food: 'Meals',
    shopping: 'Shopping',
    taxes_and_other: 'Other expenses',
    attractions_and_local_transport: 'Visits and local travel',
    contingency: 'Contingency'
  };
  const dayMoney = new Intl.NumberFormat('en-IN', {style: 'currency', currency: 'INR'});
  const formatDate = new Intl.DateTimeFormat('en-IN', {
    weekday: 'short', day: 'numeric', month: 'short', timeZone: 'UTC'
  });

  async function showDestinationPhoto(plan) {
    const container = $('destination-photo');
    container.replaceChildren();
    const unavailable = () => {
      const message = node('p', 'Landmark photo unavailable. ', 'hint');
      const link = node('a', 'Explore ' + plan.destination + ' in Google Maps');
      link.href = googleMapsUrl({name: plan.request.destination});
      link.target = '_blank';
      link.rel = 'noopener';
      message.append(link);
      container.replaceChildren(message);
    };
    let photos;
    try {
      ({photos} = await api('api/destination-photo/' + encodeURIComponent(token)));
    } catch {
      if (latest === plan) unavailable();
      return;
    }
    if (latest !== plan) return;

    function showPhoto(index) {
      const photo = photos[index];
      if (!photo) { unavailable(); return; }
      const figure = node('figure', '', 'destination-photo');
      const image = node('img', '');
      image.alt = photo.title;
      image.loading = 'lazy';
      image.referrerPolicy = 'no-referrer';
      let backup = photo.backup_image;
      image.addEventListener('error', () => {
        if (latest !== plan) return;
        if (backup && backup !== photo.image) {
          image.src = backup;
          backup = null;
        } else {
          showPhoto(index + 1);
        }
      });
      const caption = node('figcaption', photo.title + ' · ');
      const source = node('a', photo.credit ? photo.credit + ' / Wikimedia Commons' : 'Wikimedia Commons');
      source.href = photo.source;
      source.target = '_blank';
      source.rel = 'noopener';
      const license = node('a', photo.license);
      license.href = photo.license_url;
      license.target = '_blank';
      license.rel = 'noopener';
      caption.append(source, document.createTextNode(' · '), license);
      figure.append(image, caption);
      container.replaceChildren(figure);
      image.src = photo.image;
    }
    showPhoto(0);
  }

  function planDays(plan) {
    if (plan.daily_schedule) return plan.daily_schedule;
    return Array.from({length: plan.request.days}, (_, i) => ({
      day: i + 1, reminders: [],
      schedule: plan.visits.filter(v => v.day === i + 1).map(v => ({
        kind: 'visit', start: v.arrival, end: v.finish, label: v.name, visit_id: v.id
      }))
    }));
  }

  function renderDays(plan) {
    const container = $('visits');
    container.replaceChildren();
    const byId = new Map(plan.visits.map(visit => [visit.id, visit]));
    if (plan.visits.some(visit => visit.admission_known === false)) {
      container.append(node('p',
        'Some ticket prices are unavailable and excluded from the estimate. Confirm tickets and hours before visiting.',
        'hint'));
    }
    for (const day of planDays(plan)) {
      const card = node('section', '', 'day-card');
      const heading = node('div', '', 'day-card-heading');
      const label = 'Day ' + day.day + (day.date ? ' · ' + formatDate.format(new Date(day.date)) : '');
      const title = node('h4', label);
      const stopCount = day.schedule.filter(activity => activity.kind === 'visit').length;
      title.append(node('small', stopCount ? stopCount + (stopCount === 1 ? ' stop' : ' stops') : 'Flexible day', 'day-stop-count'));
      heading.append(title);
      if (day.estimated_total !== undefined) {
        const total = node('div', 'Estimated group cost', 'day-total');
        total.append(node('strong', dayMoney.format(day.estimated_total)));
        heading.append(total);
      }
      card.append(heading);

      if (!day.schedule.length) {
        const options = node('div', '', 'day-notes');
        options.append(node('strong', 'Flexible day ideas'));
        const list = node('ul', '');
        for (const idea of day.flexible_ideas ?? []) {
          const item = node('li', '');
          const link = node('a', idea.label);
          link.href = 'https://www.google.com/maps/search/?api=1&query=' + encodeURIComponent(idea.search);
          link.target = '_blank';
          link.rel = 'noopener';
          item.append(link);
          list.append(item);
        }
        options.append(list, node('p', day.free_day_reason ?? 'Choose an activity that suits your schedule.', 'hint'));
        options.append(node('p', 'Optional activities and any extra costs are outside the estimate.', 'hint'));
        card.append(options);
      } else {
        const table = node('table', '', 'day-table');
        table.setAttribute('aria-label', label + ' schedule');
        const head = node('thead', '');
        const headerRow = node('tr', '');
        for (const text of ['Time', 'Activity']) {
          const th = node('th', text);
          th.scope = 'col';
          headerRow.append(th);
        }
        head.append(headerRow);
        const body = node('tbody', '');
        for (const activity of day.schedule) {
          const row = node('tr', '', activity.kind === 'visit' ? 'schedule-visit' : 'schedule-travel');
          row.append(node('td', time(activity.start) + '–' + time(activity.end), 'schedule-time'));
          const description = node('td', '');
          const visit = byId.get(activity.visit_id);
          if (visit) {
            description.append(node('strong', activity.label));
            if (visit.venue_kind) description.append(node('small', visit.venue_kind));
            if (visit.planner_added) description.append(node('small', 'Added by the planner'));
            window.addTripStopDetails(description, visit, plan);
          } else {
            description.textContent = activity.label;
          }
          row.append(description);
          body.append(row);
        }
        table.append(head, body);
        card.append(table);
      }
      if (day.reminders.length) {
        const notes = node('div', '', 'day-notes');
        notes.append(node('strong', 'Plan separately'));
        const list = node('ul', '');
        for (const reminder of day.reminders) list.append(node('li', reminder));
        notes.append(list);
        card.append(notes);
      }
      if (day.costs) {
        const details = node('details', '', 'day-costs');
        details.append(node('summary', 'Daily cost breakdown'));
        const costs = node('dl', '', 'day-cost-list');
        for (const [key, value] of Object.entries(day.costs)) {
          if (value > 0) costs.append(node('dt', costLabels[key] || key), node('dd', dayMoney.format(value)));
        }
        details.append(costs);
        details.append(node('p', 'Group estimate includes the day’s visits and local travel, plus a share of trip expenses.', 'hint'));
        card.append(details);
      }
      container.append(card);
    }
  }

  window.renderTripDetails = plan => {
    latest = plan;
    const prefs = plan.request.interests.map(value => value[0].toUpperCase() + value.slice(1));
    $('trip-summary').textContent = [plan.request.days + ' days / ' + plan.nights + ' nights',
      plan.request.people + ' travellers', ...prefs].join(' · ');
    showDestinationPhoto(plan);
    renderDays(plan);
    updateBudget();
    if (samplePending) {
      samplePending = false;
      sampleStatus.textContent = 'Sample itinerary ready.';
      $('plan').focus({preventScroll: true});
      $('plan').scrollIntoView({behavior: 'smooth', block: 'start'});
    }
  };
  extra.addEventListener('input', () => { if (latest) updateBudget(); });

  $('download-report').onclick = () => {
    if (!latest) return;
    const lines = [
      latest.origin + ' → ' + latest.destination,
      latest.request.days + ' days · ' + latest.request.people + ' travellers',
      '', 'BUDGET', ...budgetRows().map(([label, value]) => label + ': ' + value),
      ...Object.entries(latest.breakdown).map(([name, cost]) =>
        name.replaceAll('_', ' ') + ': INR ' + Number(cost).toFixed(2)),
      '', 'ITINERARY'
    ];
    const byId = new Map(latest.visits.map(visit => [visit.id, visit]));
    for (const day of planDays(latest)) {
      lines.push('', 'Day ' + day.day + (day.date ? ' · ' + day.date : ''));
      for (const idea of day.flexible_ideas ?? []) lines.push('Optional activity: ' + idea.label);
      if (day.flexible_ideas?.length) lines.push('Optional activities and any extra costs are outside the estimate.');
      for (const item of day.schedule) {
        lines.push(time(item.start) + '–' + time(item.end) + ' ' + item.label);
        const visit = byId.get(item.visit_id);
        if (!visit) continue;
        const link = visitMapUrl(visit, latest);
        if (link) lines.push(link);
      }
      if (day.estimated_total !== undefined) {
        lines.push('Estimated group cost: ' + dayMoney.format(day.estimated_total));
        for (const [key, value] of Object.entries(day.costs)) {
          if (value > 0) lines.push((costLabels[key] || key) + ': ' + dayMoney.format(value));
        }
      }
      for (const reminder of day.reminders) lines.push('Plan separately: ' + reminder);
    }
    if (latest.hotel_options?.length) lines.push('', 'MAPPED HOTELS (rates unverified)',
      ...latest.hotel_options.map(hotel => hotel.name));
    if (latest.visits.some(visit => visit.admission_known === false))
      lines.push('', 'Unavailable ticket prices are excluded from the estimate.');
    lines.push('', 'ASSUMPTIONS', ...latest.warnings);
    const url = URL.createObjectURL(new Blob([lines.join('\n')], {type: 'text/plain;charset=utf-8'}));
    const anchor = node('a', '');
    anchor.href = url;
    anchor.download = 'trip-report.txt';
    anchor.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };

})();
