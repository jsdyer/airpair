import {compareReports, HOUR, selection, endpoint, observation, outlook, displayAQHI} from './aqhi-model.mjs';

const byID = name => document.getElementById('aq-' + name);
const first = byID('first'), second = byID('second'), check = byID('check');
const status = byID('status'), results = byID('results'), link = byID('permalink');
let places, pending, saved;

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text) node.textContent = text;
  return node;
}
function utc(time) {
  return new Date(time).toISOString().slice(0,16).replace('T',' ') + ' UTC';
}
function renderForecast(card, report, failed) {
  if (!report) {
    card.append(element('p', failed ? 'Hourly forecast request failed.' : 'No recent hourly forecast available.', 'aq-missing'));
    return;
  }
  const {hours, peak, start, published, count} = report;
  const high = displayAQHI(peak.raw);
  card.append(element('p', (count===12 ? 'Next 12 hours' : count + ' of 12 hours available') +
    ' · highest forecast ' + high, 'aq-peak'));
  const firstPeak = hours.find(item=>item && displayAQHI(item.raw)===high);
  if (count===12 && hours.some(item=>displayAQHI(item.raw)!==high)) {
    card.append(element('p','First forecast at this level · ' + firstPeak.local, 'aq-fine'));
  }
  const bars = element('div', '', 'aq-chart');
  bars.setAttribute('aria-hidden','true');
  const details = element('details');
  details.append(element('summary','Hourly values and times'));
  const list = element('ol', '', 'aq-list');
  hours.forEach((item, i) => {
    const date = item?.local || utc(start+i*HOUR);
    const value = item ? displayAQHI(item.raw) : '—';
    const bar = element('span', value);
    const level = element('i');
    level.style.height = item ? Math.min(11,Math.max(1,Math.round(item.raw)))*5 + 'px' : '0';
    bar.append(level);
    bar.title = date + ' · ' + (item ? 'AQHI ' + value : 'Unavailable');
    bars.append(bar);
    const row = element('li', date);
    row.append(element('strong', value));
    list.append(row);
  });
  details.append(list);
  const range = element('p','','aq-range');
  for (const i of [0,11]) {
    const local = hours[i]?.local;
    range.append(element('span',local ? local.split(' ').slice(0,3).join(' ') : utc(start+i*HOUR)));
  }
  card.append(bars, range, element('p','Forecast issued ' + utc(published),'aq-fine'), details);
}
function renderCard({id, actual, predicted}, report, forecast, expanded) {
  const card = element('article', '', 'aq-card');
  card.append(element('h3', places[id]));
  if (report) {
    const reading = element('div','','aq-reading' + (report.stale ? ' aq-old' : ''));
    const info = element('div');
    info.append(element('strong', report.stale ? 'Older report · over 3 hours ago' : 'Observed AQHI'),
      element('p',report.local), element('p','Source value ' + report.raw, 'aq-fine'));
    reading.append(element('b', displayAQHI(report.raw)),info);
    card.append(reading);
    if (report.note) card.append(element('p',report.note,'aq-fine'));
  } else {
    card.append(element('p', actual===null ? 'Observation request failed.' : 'Latest observation unavailable.', 'aq-missing'));
  }
  renderForecast(card, forecast, predicted===null);
  if (expanded && card.querySelector('details')) card.querySelector('details').open = true;
  const sources = element('p','GeoMet · ','aq-fine');
  for (const forecast of [false,true]) {
    const anchor = element('a',forecast ? 'Forecast data' : 'Observation data');
    anchor.href = endpoint(id,forecast);
    if (forecast) sources.append(' · ');
    sources.append(anchor);
  }
  card.append(sources);
  return card;
}
function render() {
  if (!saved) return;
  const now = Date.now();
  const reports = saved.data.map(entry=>observation(entry.actual,entry.id,now));
  const forecasts = saved.data.map(entry=>outlook(entry.predicted,entry.id,now));
  const signature = JSON.stringify([reports, forecasts]);
  if (saved.signature===signature) return;
  saved.signature = signature;
  status.textContent = 'Checked ' + utc(saved.time) + '. ' +
    (reports.length>1 ? compareReports(...reports, saved.data.map(entry=>places[entry.id])) : 'Check again for new reports.');
  results.replaceChildren(...saved.data.map((entry,i) =>
    renderCard(entry, reports[i], forecasts[i], results.children[i]?.querySelector('details')?.open)));
}
function reset() {
  pending?.abort();
  pending = saved = null;
  results.replaceChildren();
  status.textContent = '';
  check.textContent = 'Check AQHI';
  link.hidden = check.disabled = !first.value || first.value===second.value;
  if (first.value && first.value===second.value) status.textContent = 'Choose two different places or leave the second blank.';
}
function selected() {
  return [first.value,second.value].filter(Boolean);
}
function setLink() {
  const url = new URL(location.pathname,location.origin);
  url.hash = 'aqhi=' + selected().join(',');
  link.href = url.href;
}
function useLocationLink() {
  history.replaceState(null,'',check.disabled ? '#aqhi' : link.href);
  document.getElementById('aqhi-link').setAttribute('aria-current','page');
  document.getElementById('pairs-link').setAttribute('aria-current','false');
}
function restore() {
  const ids = selection(location.hash, places);
  if (location.hash.startsWith('#aqhi=') && ids?.join(',')===selected().join(',')) return;
  first.value = ids?.[0] || '';
  second.value = ids?.[1] || '';
  reset();
  if (!ids) status.textContent = 'Unknown or repeated location in this link. Choose a reporting area to continue.';
  setLink();
}
async function request(id, forecast, signal) {
  try {
    const response = await fetch(endpoint(id, forecast), {
      credentials:'omit',referrerPolicy:'no-referrer',cache:'no-store',signal
    });
    if (response.ok) return await response.json();
  } catch { /* Each unavailable stream has its own message and official source link. */ }
  return null;
}
byID('form').addEventListener('submit', async event => {
  event.preventDefault();
  if (check.disabled) return;
  useLocationLink();
  const controller = pending = new AbortController();
  check.disabled = true;
  results.replaceChildren();
  saved = null;
  status.textContent = 'Checking observations and forecasts with Environment Canada…';
  const timer = setTimeout(()=>controller.abort(), 15000);
  const data = await Promise.all(selected().map(async id => {
    const [actual,predicted] = await Promise.all([false,true].map(f => request(id,f,controller.signal)));
    return {id, actual, predicted};
  }));
  clearTimeout(timer);
  if (pending!==controller) return;
  saved = {data, time:Date.now()};
  pending = null;
  check.disabled = false;
  check.textContent = 'Refresh AQHI';
  render();
  if (check.getBoundingClientRect().top >= 0 && check.getBoundingClientRect().bottom <= innerHeight) {
    status.scrollIntoView({block:'nearest'});
  }
});

async function init() {
  const response = await fetch('./data/aqhi-places.json');
  if (!response.ok) throw Error();
  const directory = await response.json();
  places = directory.places;
  byID('vintage').textContent = '(' + directory.retrieved + ')';
  for (const input of [first,second]) {
    input.replaceChildren(new Option(input===first ? 'Select a place' : 'Just one location',''));
    for (const [id,name] of Object.entries(places)) input.add(new Option(name,id));
    input.disabled = false;
    input.addEventListener('change', () => {
      reset();
      setLink();
      useLocationLink();
    });
  }
  restore();
  window.addEventListener('hashchange', () => {
    if (location.hash.startsWith('#aqhi=')) restore();
  });
  // Only age the existing reports. No background requests.
  setInterval(render,60000);
  document.addEventListener('visibilitychange',()=>{ if (!document.hidden) render(); });
}
init().catch(()=>{
  status.textContent = 'Could not load the place directory. Use the official reports link above.';
});
