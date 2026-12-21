import {dayKey,monthDays,point,shade,select,describe,peakDay,windURL,parseWind} from "./calendar.mjs";

const $ = name=>document.getElementById("sm-"+name);
const status = document.getElementById("smoke-status");
const full = (date,options={weekday:"long",month:"long",day:"numeric",year:"numeric"}) =>
  new Date(date+"T00:00:00Z").toLocaleDateString("en-CA",{timeZone:"UTC",...options});
const menu = (name,choices,selected)=> {
  $(name).replaceChildren(...choices.map(([id,text])=>new Option(text,id)));
  $(name).value=selected;
};
const stationName = site => site.id==="030120" ? "Lake Major (Dartmouth)" : site.city.replace(/^Metro Vancouver - /,"");
const winds=new Map(), pictures=new Map(), pending=new Set(), failed=new Set();
const get = async url=>{
  const response=await fetch(url,{credentials:"omit",referrerPolicy:"no-referrer"});
  if (!response.ok) throw Error("Unable to load");
  return response.json();
};
let index,state,data,version=0;
const key = ()=> state.site.id+"-"+state.date.slice(0,7);
const fragment = ()=>"#smoke="+state.site.id+","+state.date+","+state.radius;
const countText = d => (d.partial?"At least ":"")+d.count+" nearby detection"+(d.count===1?"":"s");

function detail(d) {
  const {site,radius}=state;
  const [hours=0, ,peak,end]=d.obs||[];
  $("date").textContent=full(d.date);
  $("pm").textContent=d.value===null ? "Too few hours for a mean" : d.value.toFixed(1)+" µg/m³ daily mean";
  $("peak-time").textContent=hours ? hours+"/24 hours measured · highest "+peak+" µg/m³ in the hour ending "+String(end).padStart(2,"0")+":00." : "No hourly readings at this station.";
  $("edge").textContent="Outer ring · "+radius+" km";
  $("nearest").setAttribute("visibility",d.near?"visible":"hidden");
  if (d.near) {
    const [km,bearing,utc,sensor,lat,lon]=d.near;
    $("nearest").setAttribute("transform","rotate("+bearing+") translate(0 "+(-96*km/radius)+")");
    $("fire").textContent=countText(d)+". Closest was "+km.toFixed(1)+" km "+point(bearing)+" at "+utc+" UTC ("+(sensor||"satellite")+", "+lat+", "+lon+").";
  } else {
    $("fire").textContent=d.partial ? "Incomplete satellite day. No nearby detection in the available hours." :
      "No recorded hotspot within "+radius+" km. Smoke can travel from much farther away.";
  }
  const id=key(), record=data.wind||winds.get(id);
  const [speed,bearing]=record?.hours[d.date]||[];
  $("getwind").hidden=Boolean(record);
  $("request").disabled=pending.has(id);
  $("request").textContent=pending.has(id)?"Loading winds…":"Load winds for this month";
  const hasWind=Number.isFinite(speed) && Number.isFinite(bearing);
  $("from").setAttribute("visibility",hasWind && speed>0?"visible":"hidden");
  $("interpret").textContent="";
  if (hasWind) {
    const when=site.offset%60?"12:30":"12:00";
    $("from").setAttribute("transform","rotate("+bearing+")");
    $("wind").textContent="ERA5 wind at "+when+" · "+(speed===0?"calm":speed.toFixed(1)+" km/h from "+point(bearing)+" ("+bearing+"°)")+".";
    if (d.near && speed>0) {
      const gap=Math.round(Math.abs((bearing-d.near[1]+540)%360-180));
      $("interpret").textContent="The closest hotspot was "+gap+"° from the wind’s source direction. Zero means aligned. A single surface wind cannot trace a smoke plume.";
    }
  } else {
    $("wind").textContent=failed.has(id)?"Wind lookup unavailable. The PM2.5 and detection records are still here.":
      record?"Wind missing this day.":"Add the modelled midday wind to the compass.";
  }
  $("source").textContent="NAPS "+site.id+" · method "+site.method+" · "+site.lat+", "+site.lon+". "+
    (record?"ERA5 grid point "+record.lat+", "+record.lon+". ":"")+"Archive assembled "+index[state.year].checked+".";
  $("share").href=fragment();
}

function render(focus=false) {
  const {year,date,site,radius}=state, month=Number(date.slice(5,7));
  const edition=index[year];
  const sites=edition.sites.filter(x=>x.province===site.province).sort((a,b)=>stationName(a).localeCompare(stationName(b)));
  const provinces=[...new Set(edition.sites.map(s=>s.province))].sort();
  const years=Object.keys(index).sort();
  menu("year",years.map(y=>[y,y]),year);
  menu("province",provinces.map(p=>[p,p==="YU"?"YT":p]),site.province);
  menu("monitor",sites.map(s=>[s.id,stationName(s)+" · "+s.id]),site.id);
  menu("radius",edition.radii.map(r=>[r,r+" km"]),radius);
  menu("month",Array.from({length:12},(_,i)=>[i+1,full(dayKey(year,i+1,1),{month:"long",year:"numeric"})]),month);
  $("prev").disabled=month===1;
  $("next").disabled=month===12;
  const otherYears=years.filter(y=>index[y].sites.some(s=>s.id===site.id));
  const other=otherYears[(otherYears.indexOf(year)+1)%otherYears.length];
  $("same").hidden=other===year;
  $("same").textContent="Compare "+other;
  $("same").onclick=()=>switchYear(other);
  $("coverage").textContent=edition.sites.length+" monitors in "+year+" · Station days use standard time (UTC−"+Math.floor(site.offset/60)+(site.offset%60?":30":"")+").";
  $("peak").disabled=!peakDay(data);
  const calendar=$("calendar"), cols=["Sun","Mon","Tue","Wed","Thu","Fri","Sat"];
  calendar.replaceChildren(...cols.map(name=>{const cell=document.createElement("span");cell.textContent=name;return cell;}));
  let measured=0, hot=0, coincident=0;
  for (let n=1;n<=monthDays(year,month);n++) {
    const day=dayKey(year,month,n), d=describe(data,edition,radius,day);
    if(d.value!==null) measured++;
    if(d.count) hot++;
    if(d.count && d.value>=25) coincident++;
    const btn=document.createElement("button");
    btn.className="sm-"+shade(d.value);
    btn.type="button";
    if(n===1) btn.style.gridColumnStart=1+new Date(day+"T00:00:00Z").getUTCDay();
    btn.setAttribute("aria-pressed",String(day===date));
    const title=full(day)+", "+(d.value===null?"no daily mean":d.value.toFixed(1)+" µg/m³")+", "+countText(d)+(d.partial?", incomplete satellite day":"");
    btn.title=title;
    btn.setAttribute("aria-label",title);
    const top=document.createElement("span"), value=document.createElement("strong");
    top.textContent=String(n)+(d.count?" ◆":"")+(d.partial?" ?":"");
    value.textContent=d.value===null?"—":String(d.value);
    btn.append(top,value);
    btn.onclick=()=>move(day);
    calendar.append(btn);
    if (day===date)detail(d);
  }
  $("month-note").textContent=measured+" days with a mean · "+hot+" with nearby hotspots · "+coincident+" with both a hotspot and a mean of at least 25 µg/m³.";
  if(focus) calendar.querySelector('[aria-pressed="true"]').focus({preventScroll:true});
  history.replaceState(null,"",fragment());
  document.getElementById("smoke-link").href=fragment();
}
function move(day) {
  state.date=day;
  render(true);
}
function adjust(year,month) {
  return dayKey(year,month,Math.min(Number(state.date.slice(-2)),monthDays(year,month)));
}
function switchYear(year) {
  const list=index[year].sites;
  const site=list.find(s=>s.id===state.site.id)||list.find(s=>s.province===state.site.province)||list[0];
  load({...state,year,site,date:adjust(year,Number(state.date.slice(5,7)))},site.id!==state.site.id);
}
async function load(next,changed=false) {
  const action=++version;
  const path="./data/smoke/"+next.year+"/"+next.site.id+".json";
  $("ui").hidden=true;
  status.textContent="Loading "+stationName(next.site)+"…";
  try {
    if (!pictures.has(path)) pictures.set(path,await get(path));
    if (action!==version)return;
    data=pictures.get(path);
    state=next;
    $("ui").hidden=false;
    status.textContent=changed?"Previous monitor unavailable in "+state.year+". Showing "+stationName(state.site)+" instead.":"";
    render();
  } catch {
    if(action===version) status.textContent="Calendar unavailable. Reload or try another saved example.";
  }
}
$("year").onchange=e=>switchYear(e.target.value);
$("province").onchange=e=>load({...state,site:index[state.year].sites.find(s=>s.province===e.target.value)});
$("monitor").onchange=e=>load({...state,site:index[state.year].sites.find(s=>s.id===e.target.value)});
$("radius").onchange=e=>{state.radius=+e.target.value; render();};
$("month").onchange=e=>{state.date=adjust(state.year,+e.target.value);render();};
for(const [name,step] of [["prev",-1],["next",1]]) $(name).onclick=()=>{
  state.date=adjust(state.year,+$("month").value+step); render();
};
$("peak").onclick=()=>move(peakDay(data));
$("request").onclick=async()=>{
  const {site,date}=state, month=date.slice(0,7), id=key();
  pending.add(id);failed.delete(id);
  const update=()=>{if(key()===id)detail(describe(data,index[state.year],state.radius,state.date));};
  update();
  try {winds.set(id,parseWind(await get(windURL(site,month)),site,month));}
  catch {failed.add(id);}
  finally {pending.delete(id);update();}
};
async function view() {
  const enabled=/^#smoke(?:=|$)/.test(location.hash), action=++version;
  const historyView = location.hash==="#compare" || (!location.hash && new URLSearchParams(location.search).has("station"));
  document.getElementById("aqhi").hidden=enabled;
  document.getElementById("aqhi-link").setAttribute("aria-current",!enabled&&!historyView?"page":"false");
  document.getElementById("comparison-panel").hidden=enabled;
  document.getElementById("smoke-panel").hidden=!enabled;
  document.getElementById("pairs-link").setAttribute("aria-current",historyView?"page":"false");
  document.getElementById("smoke-link").setAttribute("aria-current",enabled?"page":"false");
  if(!enabled)return;
  status.textContent="Loading smoke calendar…";
  try {
    index??=await get("./data/smoke/index.json");
    if (action===version) await load(select(index,location.hash));
  } catch {status.textContent="Could not load the calendar. Please reload.";}
}
window.addEventListener("hashchange",view);
view();
