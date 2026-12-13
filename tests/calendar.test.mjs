import test from "node:test";
import assert from "node:assert/strict";
import {monthDays,shade,select,describe,peakDay,point,windURL,parseWind} from "../web/calendar.mjs";
const site={id:"999001",lat:49,lon:-121,offset:480};
const ed={sites:[site],radii:[25,50,100],partial:["2032-12-31"]};
test("added year, monitor, leap day and invalid fragments",()=>{
  assert.equal(monthDays(2032,2),29);
  const x=select({2032:ed},"#smoke=999001,2032-02-29,50");
  assert.deepEqual(x,{site,year:"2032",date:"2032-02-29",radius:50});
  assert.equal(select({2032:ed},"#smoke=000000,2032-02-30,500").radius,100);
  assert.equal(select({2032:ed},"#smoke").date,"2032-05-30");
});
test("missing hours, radius, real zero, tied peak and partial days",()=>{
  const mock={days:{"2032-12-28":[17,55],"2032-12-29":[18,0],"2032-12-30":[24,0]},fires:{"2032-12-28":[0,2,3,[42,60]]}};
  assert.equal(peakDay(mock),"2032-12-29");
  const d=describe(mock,ed,25,"2032-12-28");
  assert.equal(d.value,null);assert.equal(d.near,null);
  assert.deepEqual(describe(mock,ed,50,"2032-12-28").near,[42,60]);
  assert.equal(describe(mock,ed,50,"2032-12-31").partial,true);
  assert.deepEqual([null,0,10,25,50].map(shade),["gap","low","med","high","top"]);
});
test("wind uses only public monitor and month, at local noon",()=>{
  const url=new URL(windURL(site,"2032-02"));
  assert.equal(url.searchParams.get("end_date"),"2032-02-29");
  assert.equal(url.searchParams.get("longitude"),"-121");
  const data={utc_offset_seconds:0,hourly_units:{wind_speed_10m:"km/h",wind_direction_10m:"°"},
    hourly:{time:["2032-02-01T12:00","2032-02-01T20:00"],wind_speed_10m:[4,15],wind_direction_10m:[90,345]}};
  assert.deepEqual(parseWind(data,site,"2032-02").hours,{"2032-02-01":[15,345]});
  assert.equal(point(345),"N");
  assert.throws(()=>parseWind({...data,utc_offset_seconds:60},site,"2032-02"));
});
