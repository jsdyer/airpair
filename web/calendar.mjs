const pad = n => String(n).padStart(2, "0");
export const dayKey = (year, month, day) => year + "-" + pad(month) + "-" + pad(day);
export const monthDays = (year, month) => new Date(Date.UTC(year,month,0)).getUTCDate();
export const point = bearing => ["N","NE","E","SE","S","SW","W","NW"][Math.round(bearing/45)%8];
export const shade = value => value == null ? "gap" : value<10 ? "low" : value<25 ? "med" : value<50 ? "high" : "top";
export function select(index, hash) {
  const [,id,stamp,r] = hash.match(/^#smoke=(\d+),(\d{4}-\d\d-\d\d),(\d+)$/) || [];
  const year = index[stamp?.slice(0,4)] ? stamp.slice(0,4) : index[2023] ? "2023" : Object.keys(index).sort().at(-1);
  const {sites,radii} = index[year];
  const site = sites.find(s=>s.id === id) || sites.find(s=>s.id==="030120") || sites[0];
  const month = +stamp?.slice(5,7);
  const day = +stamp?.slice(-2);
  const date = month>=1 && month<=12 && day>=1 && day<=monthDays(year,month) ? dayKey(year,month,day) : year+"-05-30";
  return {site,year,date,radius:radii.includes(+r) ? +r : radii.at(-1)};
}
export function describe(data, edition, radius, date) {
  const obs = data.days[date], f = data.fires[date];
  const value = obs && obs[0]>=18 ? obs[1] : null;
  const partial = edition.partial.includes(date);
  const count = f?.[edition.radii.indexOf(radius)] ?? 0;
  return {date,obs,value,count,partial,near: count ? f[3] : null};
}
export function peakDay(data) {
  return Object.keys(data.days).sort().filter(d=>data.days[d][0]>=18)
    .reduce((best,d)=>!best || data.days[d][1] > data.days[best][1] ? d : best, null);
}
export function windURL(site, month) {
  const [year,m] = month.split("-").map(Number);
  const params = new URLSearchParams({latitude:site.lat,longitude:site.lon,start_date:month+"-01",
    end_date:dayKey(year,m,monthDays(year,m)),hourly:"wind_speed_10m,wind_direction_10m",timezone:"GMT",models:"era5"});
  return "https://archive-api.open-meteo.com/v1/archive?"+params;
}
export function parseWind(body, site, month) {
  const {hourly:h,hourly_units:u} = body;
  const hours = {};
  if (body.utc_offset_seconds!==0 || u.wind_speed_10m!=="km/h" || u.wind_direction_10m!=="°") throw Error("Unexpected units");
  const clock = 12+Math.round(site.offset/60);
  h.time.forEach((time,i)=>{
    if (!time.startsWith(month+"-") || !time.endsWith("T"+clock+":00")) return;
    const speed=h.wind_speed_10m[i], direction=h.wind_direction_10m[i];
    if (Number.isFinite(speed) && speed>=0 && Number.isFinite(direction) && direction>=0 && direction<=360) {
      hours[time.slice(0,10)]=[speed,direction];
    }
  });
  if (!Object.keys(hours).length) throw Error("No matching winds");
  return {lat:body.latitude,lon:body.longitude,hours};
}
