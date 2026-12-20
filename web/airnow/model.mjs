// Destination examples can change independently of the published directory.
export const stops = [
  ['Blaine', '98230'], ['Lynden', '98264'], ['Bellingham', '98225'],
  ['Mount Vernon', '98273'], ['Seattle', '98101'], ['Spokane', '99201']
];
const time = s => new Date(s).toISOString().replace('.000Z', 'Z') === s;
const statuses = ['ok','rejected','missing','invalid','upstream','quota'];
const stamp = s => s.slice(0,16).replace('T',' ') + ' UTC';

export function describe(doc, now=Date.now()) {
  const {sample, checkedAt, status, directoryStatus, lastSuccessAt} = doc;
  if (!time(checkedAt) || Date.parse(checkedAt)>now+300000 ||
      !statuses.includes(status) || !statuses.includes(directoryStatus) ||
      (lastSuccessAt!==null && (!time(lastSuccessAt) || lastSuccessAt>checkedAt)) ||
      (status==='ok')!==(lastSuccessAt===checkedAt) ||
      (directoryStatus==='ok')!==(sample?.checkedAt===checkedAt)) throw Error();
  const warnings=[];
  if (status!=='ok') warnings.push('The Bellingham API check failed.');
  if (directoryStatus!=='ok') warnings.push('Directory update failed.');
  if (now-Date.parse(checkedAt)>42*3600000) warnings.push('The daily check is overdue.');
  if (!sample) return {warning:true, note:'No saved directory is available. '+warnings.join(' ')};
  const {count, areas}=sample;
  if (!time(sample.checkedAt) || sample.checkedAt>checkedAt || !Number.isInteger(count) ||
      count<1 || count>2000 || Object.keys(areas).length!==count ||
      !Object.entries(areas).every(([k,v])=>/^9[89]\d{3}$/.test(k) &&
        typeof v==='string' && /^[A-Za-z][A-Za-z0-9 .()&/'-]{0,99}$/.test(v))) throw Error();
  const note = [count+' ZIP codes · '+new Set(Object.values(areas)).size+' reporting areas · Directory saved '+stamp(sample.checkedAt)+'.',
    status==='ok'?'Bellingham API match verified '+stamp(checkedAt)+'.':'',...warnings].filter(Boolean).join(' ');
  return {areas,note,warning:!!warnings.length};
}

export function lookup(areas, zip) {
  if (!/^\d{5}$/.test(zip) || !Object.hasOwn(areas,zip)) return null;
  const name=areas[zip];
  const codes=Object.keys(areas).filter(z=>areas[z]===name).sort();
  // Share only the area when the user follows the link.
  const href='https://www.airnow.gov/?city='+encodeURIComponent(name)+'&state=WA&country=USA';
  return {name,codes,href};
}

export function langley(data) {
  const station=data.stations.langley;
  const week=station.windows[0];
  const values=week.monitor.PM25_T640;
  if (station.stationId!=='E209178' || data.unit!=='µg/m³' || values.length!==168) throw Error();
  const i=values.findLastIndex(Number.isFinite);
  if (i<0) return '';
  const when=new Date(Date.parse(week.startUtc)+i*3600000).toISOString();
  return 'Saved week · '+stamp(when)+' · '+values[i]+' µg/m³ (preliminary)';
}
