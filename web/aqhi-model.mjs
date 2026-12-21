// The hourly forecasts come in separate editions. Never fill a hole with an older forecast.
export const HOUR = 3600000;
export const defaultPair = ['CBUCG', 'CAPHL'];

export function selection(hash, places) {
  if (!hash.startsWith('#aqhi=')) return defaultPair;
  const ids = hash.slice(6).toUpperCase().split(',');
  return ids.length <= 2 && new Set(ids).size === ids.length &&
    ids.every(id => /^[A-Z]{5}$/.test(id) && Object.hasOwn(places,id)) ? ids : null;
}

export function endpoint(id, forecasts) {
  if (!/^[A-Z]{5}$/.test(id)) throw Error('Invalid GeoMet location');
  const group = forecasts ? 'forecasts' : 'observations';
  const order = forecasts ? 'publication' : 'observation';
  return 'https://api.weather.gc.ca/collections/aqhi-' + group +
    '-realtime/items?f=json&location_id=' + id + '&limit=100&sortby=-' + order + '_datetime';
}

function instant(v) {
  return typeof v==='string' && /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/.test(v) ? Date.parse(v) : NaN;
}
function value(row) {
  return Number.isFinite(row.aqhi) && row.aqhi >= 0 ? row.aqhi : null;
}
function readings(feed, code, type) {
  if (!Array.isArray(feed?.features)) return [];
  return feed.features.map(f => f?.properties).filter(p =>
    p?.location_id === code && p.aqhi_type === 'AQHI-' + type);
}
function hour(rows, key, time) {
  const items = rows.filter(row => instant(row[key]) === time);
  if (!items.length || value(items[0]) === null || items.some(r => value(r) !== value(items[0]))) return null;
  const item = items[0];
  return {time, raw: item.aqhi, local: item[key+'_text_en'] || new Date(time).toISOString(),
    note:typeof item.special_notes_en==='string' ? item.special_notes_en.trim() : ''};
}

export function observation(feed, id, now) {
  const rows = readings(feed, id, 'Observation').filter(p=>p.latest===true);
  if (!rows.length) return null;
  const time = Math.max(...rows.map(r=>instant(r.observation_datetime)));
  if (!Number.isFinite(time) || time>now) return null;
  const item = hour(rows, 'observation_datetime', time);
  return item && {...item, stale: now-time > 3*HOUR};
}

export function outlook(feed, id, now) {
  const rows = readings(feed, id, 'Forecast');
  if (!rows.length) return null;
  const published = Math.max(...rows.map(r=>instant(r.publication_datetime)));
  if (!Number.isFinite(published) || published>now || now-published>18*HOUR) return null;
  const edition = rows.filter(r=>instant(r.publication_datetime)===published);
  const first = Math.min(...edition.map(r=>instant(r.forecast_datetime)).filter(t=>t>now));
  if (!Number.isFinite(first)) return null;
  // Keep missing leading slots empty, including locations reporting on the half hour.
  const start = first - Math.floor((first-now-1)/HOUR)*HOUR;
  const hours = Array.from({length:12},(_,i)=>hour(edition,'forecast_datetime',start+i*HOUR));
  const available = hours.filter(Boolean);
  if (!available.length) return null;
  const peak = available.reduce((a,b)=>a.raw>=b.raw?a:b);
  return {start, hours, peak, count:available.length, published};
}

export function displayAQHI(raw) {
  const n = Math.max(1,Math.round(raw));
  return n>10?'10+':String(n);
}

export function compareReports(a,b,names) {
  if (!a || !b || a.stale || b.stale) return 'Two recent observations are needed to compare places.';
  if (a.time!==b.time) return 'The reports cover different hours. Check each observation time.';
  const levels = [displayAQHI(a.raw),displayAQHI(b.raw)];
  if (levels[0]===levels[1]) return 'Same hour · both places report AQHI ' + levels[0] + ' after rounding.';
  const high = a.raw > b.raw ? 0 : 1;
  return 'Same hour · ' + names[high] + ' has a higher AQHI (' + levels[high] + ' vs ' + levels[1-high] + ').';
}
