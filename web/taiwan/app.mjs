import { comparison, freshness, label, validate } from "./comparison.mjs";

const el = id => document.getElementById(id);
const format = value => value === null ? "—" : value.toFixed(1);
const amount = value => value === null ? "Missing" : `${format(value)} µg/m³`;
const svg = el("tw-chart"), site = el("tw-site"), day = el("tw-day"), slider = el("tw-hour");
let view, snapshot, xPosition;

function draw(tag, attrs, content) {
  const item = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [key, value] of Object.entries(attrs)) item.setAttribute(key, value);
  if (content !== undefined) item.textContent = content;
  svg.append(item);
  return item;
}

function chart() {
  const { rows } = view;
  svg.replaceChildren();
  const width = svg.clientWidth, baseline = svg.clientHeight - 33;
  const left = 40, span = width - left - 13;
  xPosition = i => left + i * span / (rows.length - 1);
  const max = Math.max(4, Math.ceil(Math.max(...rows.flatMap(r => [r.tw, r.bc])) / 4) * 4);
  const y = value => baseline - (baseline - 15) * value / max;
  for (const tick of [0, .25, .5, .75, 1]) {
    draw("line", { x1: left, y1: y(max * tick), x2: width - 10, y2: y(max * tick), stroke: "#cfdbd1" });
    draw("text", { x: left - 5, y: y(max * tick) + 4, "text-anchor": "end" }, max * tick);
  }
  const step = rows.length === 24 ? 6 : width > 650 ? 12 : 24;
  for (const r of rows.filter(r => r.i % step === 0)) {
    const time = label(r.utc);
    const caption = rows.length === 24 || r.i % 24 ? time.slice(11) : time.slice(5, 10);
    draw("text", { x: xPosition(r.i), y: baseline + 23, "text-anchor": "middle" }, caption);
    draw("line", { x1: xPosition(r.i), y1: 15, x2: xPosition(r.i), y2: baseline, stroke: "#d8e2d4" });
  }
  for (const [key, colour] of [["tw", "#08756b"], ["bc", "#ab5126"]]) {
    let path = "", gap = true;
    for (const r of rows) {
      if (r[key] === null) { gap = true; continue; }
      path += `${gap ? "M" : "L"}${xPosition(r.i)} ${y(r[key])} `;
      gap = false;
      draw("circle", { cx: xPosition(r.i), cy: y(r[key]), r: 1.9, fill: colour });
    }
    draw("path", { d: path, stroke: colour, fill: "none", "stroke-width": 2.1,
                   "stroke-dasharray": key === "bc" ? "7 4" : "none" });
  }
  draw("line", { id: "tw-cursor", y1: 10, y2: baseline + 4, stroke: "#233b36", "stroke-width": 1.5 });
  inspect(slider.value);
}

function inspect(index) {
  const r = view.rows[index];
  slider.value = index;
  el("tw-cursor").setAttribute("x1", xPosition(r.i));
  el("tw-cursor").setAttribute("x2", xPosition(r.i));
  el("tw-time").textContent = `${label(r.utc, 8)} Taiwan`;
  el("bc-time").textContent = `${label(r.utc, -8)} PST`;
  el("utc-time").textContent = `${label(r.utc)} UTC`;
  el("tw-value").textContent = amount(r.tw);
  el("bc-value").textContent = amount(r.bc);
  el("tw-difference").textContent = r.diff === null ? "Unpaired hour" :
    r.diff === 0 ? "Equal readings" : `${amount(Math.abs(r.diff))} higher in ${r.diff > 0 ? "Taiwan" : "Langley"}`;
  slider.setAttribute("aria-valuetext", `${label(r.utc)} UTC, Taiwan ${amount(r.tw)}, Langley ${amount(r.bc)}`);
}

function update() {
  view = comparison(snapshot, site.value, day.value);
  const { station, rows, count, meanTw, meanBc, widest } = view;
  const name = station.name.split(" · ")[0];
  el("tw-heading").textContent = `${station.name} (${station.local}, ${station.stationId}) and Langley Central`;
  el("tw-coverage").textContent = count < rows.length * 0.75 ?
    "Fewer than three in four hours match. Missing measurements can strongly influence this comparison." : "";
  el("tw-coverage").hidden = !el("tw-coverage").textContent;
  el("tw-label").textContent = `${name} mean`;
  el("tw-legend").textContent = name;
  el("tw-count").textContent = `${count} of ${rows.length}`;
  el("tw-mean").textContent = count ? amount(meanTw) : "—";
  el("bc-mean").textContent = count ? amount(meanBc) : "—";
  el("tw-gap").textContent = widest ? amount(Math.abs(widest.diff)) : "—";
  el("tw-jump").disabled = !widest;
  el("tw-rows").replaceChildren(...rows.map(r => {
    const tr = document.createElement("tr");
    for (const value of [label(r.utc), label(r.utc, 8), format(r.tw), label(r.utc, -8), format(r.bc), format(r.diff)]) {
      tr.insertCell().textContent = value;
    }
    return tr;
  }));
  slider.max = rows.length - 1;
  slider.value = widest?.i ?? 0;
  chart();
}

async function get(path) {
  const reply = await fetch(path, { cache: "no-cache" });
  if (!reply.ok) throw new Error("Snapshot unavailable");
  return reply.json();
}

async function start() {
  const status = el("status");
  try {
    const [data, health] = await Promise.all([get("../data/taiwan.json"),
      get("../api-health.json").then(rows => rows.find(r => r.key === "MOENV_API_KEY")).catch(() => null)]);
    snapshot = validate(data);
    const notice = freshness(snapshot, health);
    const dates = [0, 1, 2].map(i => label(Date.parse(data.startUtc) + i * 86400000).slice(0, 10));
    status.classList.toggle("warning", Boolean(notice));
    status.textContent = [notice, `Daily snapshot · ${dates[0]} to ${dates[2]} UTC. Taiwan retrieved ${label(Date.parse(data.checkedAt))} UTC · B.C. retrieved ${label(Date.parse(data.bcRetrievedAt))} UTC.`].filter(Boolean).join(" ");
    el("tw-year").textContent = data.checkedAt.slice(0, 4);
    for (const s of data.stations) site.add(new Option(s.name, s.id));
    dates.forEach((date, i) => day.add(new Option(`${date} UTC`, i)));
    site.addEventListener("change", update);
    day.addEventListener("change", update);
    slider.addEventListener("input", () => inspect(slider.value));
    el("tw-jump").addEventListener("click", () => inspect(view.widest.i));
    svg.addEventListener("click", event => {
      const x = event.clientX - svg.getBoundingClientRect().left;
      const nearest = view.rows.reduce((a, b) => Math.abs(xPosition(b.i) - x) < Math.abs(xPosition(a.i) - x) ? b : a);
      inspect(nearest.i);
    });
    el("tw-panel").hidden = false;
    update();
    new ResizeObserver(chart).observe(svg);
  } catch {
    status.classList.add("warning");
    status.textContent = "The saved comparison is unavailable. Try again later or use the source links below.";
    el("tw-panel").hidden = true;
  }
}

start();
