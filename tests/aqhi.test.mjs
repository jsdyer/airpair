import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {HOUR, selection, endpoint, observation, outlook, displayAQHI, compareReports} from '../web/aqhi-model.mjs';

const {places} = JSON.parse(readFileSync(new URL('../web/data/aqhi-places.json',import.meta.url)));
const id = 'CBUCG', now = Date.parse('2026-12-21T13:00:00Z');
const iso = hours => new Date(now+hours*HOUR).toISOString().replace('.000','');
const feed = (...rows) => ({features:rows.map(properties=>({properties}))});
const observed = {aqhi_type:'AQHI-Observation', location_id:id, observation_datetime:iso(0),
  observation_datetime_text_en:'9:00 AM AST Monday 21 December 2026', latest:true, aqhi:1.84};
const fc = (at,issue=-1,aqhi=2) => ({aqhi_type:'AQHI-Forecast',location_id:id,
  publication_datetime:iso(issue),forecast_datetime:iso(at),aqhi});

test('local directory supports place links and rejects duplicates, unknown codes and query injection',()=>{
  assert.equal(places.CBUCG,'Halifax');
  assert.deepEqual(selection('#aqhi=FEUZB,FCWYG',places),['FEUZB','FCWYG']);
  assert.deepEqual(selection('#aqhi=gbein',places),['GBEIN']);
  for (const link of ['CBUCG,CBUCG','XXXXX','CBUCG,CAPHL,GBEIN','CBUCG&limit=1','']) {
    assert.equal(selection('#aqhi='+link,places),null);
  }
  assert.throws(()=>endpoint('CBUCG&limit=1',true));
  assert.match(endpoint(id,false),/observations-realtime.*location_id=CBUCG.*-observation_datetime/);
  assert.match(endpoint(id,true),/forecasts-realtime.*location_id=CBUCG.*-publication_datetime/);
});
test('observations require agency latest flag, a valid time and a matching, non-conflicting value',()=>{
  for (const change of [{latest:false},{location_id:'CAPHL'},{aqhi:-99},{aqhi:null},{aqhi:'1'},
      {observation_datetime:'bad'},{observation_datetime:iso(1)}]) {
    assert.equal(observation(feed({...observed,...change}),id,now),null);
  }
  assert.equal(observation(feed(observed,{...observed,aqhi:1}),id,now), null);
  const report = observation(feed(observed),id,now);
  assert.equal(report.local, observed.observation_datetime_text_en);
  assert.equal(report.raw,1.84);
  assert.equal(report.stale,false);
  assert.equal(observation(feed(observed),id,now+3*HOUR+1).stale,true);
  assert.deepEqual([0,1.6,10,11.4].map(displayAQHI),['1','2','10','10+']);
});
test('comparison only for same-hour recent observations and uses displayed levels',()=>{
  const a = observation(feed(observed),id,now), names=['Halifax','Halifax Downtown'];
  assert.match(compareReports(a,{...a,raw:1.59},names),/both places/);
  assert.match(compareReports(a,{...a,raw:3},names),/Halifax Downtown has a higher/);
  assert.match(compareReports(a,{...a,time:now-HOUR},names),/different hours/);
  for (const b of [null,{...a,stale:true}]) assert.match(compareReports(a,b,names),/needed/);
});
test('forecasts never mix issues or silently interpolate missing and conflicting hours',()=>{
  const report = outlook(feed(fc(1,-2,10),fc(2),fc(3,-1,3),fc(3,-1,4),fc(4,-1,5),fc(13,-1,8)),id,now);
  assert.equal(report.start,now+HOUR);
  assert.equal(report.hours.length,12);
  assert.equal(report.hours[0],null);
  assert.equal(report.hours[2],null);
  assert.equal(report.count,2);
  assert.equal(report.peak.raw,5);
  assert.equal(outlook(feed(fc(1,-19)),id,now),null);
  assert.equal(outlook(feed(fc(1,1)),id,now),null);
  assert.equal(outlook(feed(fc(1)),id,now+HOUR),null);
});
test('12 future slots preserve the time grid across day boundaries',()=>{
  const rows = Array.from({length:16},(_,i)=>fc(i+.5));
  const report = outlook(feed(...rows),id,now+HOUR/2);
  assert.equal(report.count,12);
  assert.equal(report.start,now+1.5*HOUR);
  assert.equal(report.hours[11].time,now+12.5*HOUR);
});
