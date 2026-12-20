import test from 'node:test';
import assert from 'node:assert/strict';
import {describe, lookup, langley} from '../web/airnow/model.mjs';

const checkedAt='2026-12-19T21:30:00Z';
const now=Date.parse(checkedAt);
const areas={'98230':'Bellingham','98225':'Bellingham','98101':'Seattle-Bellevue-Kent Valley','98801':'Wenatchee'};
const sample={areas,count:4,checkedAt};
const doc={sample,checkedAt,status:'ok',directoryStatus:'ok',lastSuccessAt:checkedAt};

test('look up any saved assignment, share area only',()=>{
  const result=lookup(areas,'98230');
  assert.deepEqual(result.codes,['98225','98230']);
  assert.equal(result.href,'https://www.airnow.gov/?city=Bellingham&state=WA&country=USA');
  assert.equal(lookup(areas,'98801').name,'Wenatchee');
  for (const code of ['00000','9822','toString','98101?']) assert.equal(lookup(areas,code),null);
});

test('reject invalid counts, dates, silent stale data or reflected content',()=>{
  assert.equal(describe(doc,now).warning,false);
  assert.equal(describe(doc,now+43*3600000).warning,true);
  for (const update of [{checkedAt:'2099-12-01T00:00:00Z'}, {sample:{...sample,count:3}},
                        {sample:{...sample,areas:{...areas,'98101':'<b>'}}}, {lastSuccessAt:null}])
    assert.throws(()=>describe({...doc,...update},now));
  const next='2026-12-20T21:30:00Z';
  const stale=describe({...doc,checkedAt:next,status:'rejected',directoryStatus:'upstream'},Date.parse(next));
  assert.ok(stale.warning);
  assert.match(stale.note,/failed/);
  assert.equal(stale.areas,areas);
});

test('the station example uses the last finite hour and preserves a zero',()=>{
  const readings=Array(168).fill(null);
  readings[3]=0;
  const data={unit:'µg/m³',stations:{langley:{stationId:'E209178',windows:[
    {startUtc:'2026-12-01T00:00Z',monitor:{PM25_T640:readings}}]}}};
  assert.match(langley(data),/03:00 UTC · 0 µg/);
  readings[3]=null;
  assert.equal(langley(data),'');
});
