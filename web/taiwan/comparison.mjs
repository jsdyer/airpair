const hour = 3600000;

export function label(utc, offset = 0) {
  return new Date(utc + offset * hour).toISOString().slice(0, 16).replace("T", " ");
}

export function validate(data) {
  const start = Date.parse(data.startUtc);
  const series = [data.langley, ...data.stations];
  if (data.unit !== "µg/m³" || start % (24 * hour) !== 0 ||
      Date.parse(data.endUtcExclusive) - start !== 72 * hour ||
      ![data.checkedAt, data.bcRetrievedAt].every(t => Number.isFinite(Date.parse(t))) ||
      data.stations.map(s => s.id).join() !== "taipei,hualien,kaohsiung" ||
      !series.every(s => Array.isArray(s.values) && s.values.length === 72 &&
        s.values.every(v => v === null || (Number.isFinite(v) && v >= 0 && v <= 2000)))) {
    throw new Error("Unexpected station data");
  }
  for (const station of data.stations) {
    if (comparison(data, station.id).count !== station.matched) throw new Error("Count mismatch");
  }
  return data;
}

export function comparison(data, stationId, day = "all") {
  const station = data.stations.find(s => s.id === stationId);
  const start = Date.parse(data.startUtc);
  const offset = day === "all" ? 0 : Number(day) * 24;
  const hours = day === "all" ? 72 : 24;
  const rows = station.values.slice(offset, offset + hours).map((tw, i) => {
    const bc = data.langley.values[offset + i];
    return { i, utc: start + (offset + i) * hour, tw, bc, diff: tw === null || bc === null ? null : tw - bc };
  });
  const matched = rows.filter(r => r.diff !== null);
  const mean = key => matched.length ? matched.reduce((sum, r) => sum + r[key], 0) / matched.length : null;
  const widest = matched.reduce((best, r) => !best || Math.abs(r.diff) > Math.abs(best.diff) ? r : best, null);
  return { station, rows, count: matched.length, meanTw: mean("tw"), meanBc: mean("bc"), widest };
}

// Retrieval can succeed even when a monitor has no recent values. Measure
// each series independently over the hours actually selected on the page.
export function coverageNotice({ rows, count, station }) {
  const notices = [];
  for (const [key, name] of [["tw", station.name.split(" · ")[0]], ["bc", "Langley Central"]]) {
    const last = rows.findLastIndex(row => row[key] !== null);
    if (last === -1) {
      notices.push(`No readings from ${name} in this period.`);
      continue;
    }
    const missing = rows.length - last - 1;
    if (missing) {
      const span = missing === 1 ? "hour is" : `${missing} hours are`;
      notices.push(`${name} readings end at ${label(rows[last].utc)} UTC. The final ${span} missing.`);
    }
  }
  if (count < rows.length * 0.75) {
    notices.push("Fewer than three in four hours match. Missing measurements can strongly influence this comparison.");
  }
  return notices.join(" ");
}

export function freshness(data, health, now = Date.now()) {
  if (!health || now - Date.parse(health.checkedAt) > 48 * hour ||
      !Number.isFinite(Date.parse(health.checkedAt))) return "Daily check is overdue or unavailable.";
  if (health.status !== "ok") return "The latest daily comparison failed. Showing the previous edition.";
  if (health.lastSuccessAt !== data.checkedAt || now - Date.parse(data.checkedAt) > 48 * hour)
    return "This is an older saved comparison.";
  return "";
}
