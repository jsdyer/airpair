import test from "node:test";
import assert from "node:assert/strict";
import { label, comparison, validate, freshness } from "../web/taiwan/comparison.mjs";

function data() {
  const readings = (...head) => [...head, ...Array(72 - head.length).fill(null)];
  return {
    startUtc: "2026-12-16T00:00:00Z", endUtcExclusive: "2026-12-19T00:00:00Z",
    checkedAt: "2026-12-19T14:00:00Z", bcRetrievedAt: "2026-12-19T12:00:00Z", unit: "µg/m³",
    langley: { values: readings(0, 15, 40, null, 10) },
    stations: ["taipei", "hualien", "kaohsiung"].map(id => ({ id, values: readings(5, 10, null, 100, 10), matched: 3 })),
  };
}

test("Local date labels straddle midnight. Missing readings never count towards the means", () => {
  const view = comparison(validate(data()), "taipei");
  assert.equal(label(view.rows[0].utc, 8), "2026-12-16 08:00");
  assert.equal(label(view.rows[0].utc, -8), "2026-12-15 16:00");
  assert.equal(view.count, 3);
  assert.equal(view.meanTw, 25 / 3);
  assert.equal(view.meanBc, 25 / 3);
  assert.equal(view.widest.i, 0);
  assert.equal(view.rows[1].diff, -5);
  assert.equal(view.rows[2].diff, null);
  assert.equal(view.rows[4].diff, 0);
});

test("Days without matched hours keep empty values", () => {
  const { meanTw, widest, rows } = comparison(data(), "hualien", "2");
  assert.equal(rows.length, 24);
  assert.equal(label(rows[0].utc), "2026-12-18 00:00");
  assert.equal(meanTw, null);
  assert.equal(widest, null);
});

test("Detect inconsistent counts, invalid samples and old health receipts", () => {
  const changed = data();
  const now = Date.parse(changed.checkedAt);
  const health = { status: "ok", checkedAt: changed.checkedAt, lastSuccessAt: changed.checkedAt };
  assert.equal(freshness(changed, health, now), "");
  assert.match(freshness(changed, health, now + 49 * 3600000), /overdue/);
  assert.match(freshness(changed, { ...health, status: "quota" }, now), /failed/);
  changed.langley.values[0] = null;
  assert.throws(() => validate(changed), /Count/);
  changed.langley.values[0] = -999;
  assert.throws(() => validate(changed), /Unexpected/);
});
