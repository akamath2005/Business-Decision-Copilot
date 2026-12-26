"use strict";

const $ = (id) => document.getElementById(id);
const starter = [{ price: 5, volume: -2, cost: 0 }, { price: -3, volume: 12, cost: -4 }];
const datasets = {
  dataco: { name: "DataCo sales", currency: "USD" },
  sample: { name: "Sample sales", currency: "INR" },
};
let state = { csv: null, dataset: "dataco", name: datasets.dataco.name, scenarios: starter, filters: { product: null, region: null } };
let snapshot;
let revision = 0;
let longBrief;
let busy = false;
const format = (value) => new Intl.NumberFormat($("currency").value === "INR" ? "en-IN" : "en", {
  style: "currency", currency: $("currency").value, maximumFractionDigits: 2, minimumFractionDigits: 0,
}).format(value);
const percent = (value) => value === null ? "—" : `${value.toFixed(2)}%`;
const number = (value) => new Intl.NumberFormat("en").format(value);

function showError(message) {
  $("error").textContent = message;
  $("error").hidden = !message;
}

async function request(path, body) {
  const response = await fetch(path, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Request failed.");
  return data;
}

function selectOptions(field, choices) {
  const all = field === "product" ? "All products" : "All regions";
  $(field).replaceChildren(new Option(all, ""), ...choices.map((choice) => new Option(choice, choice)));
  $(field).value = state.filters[field] || "";
}

function renderRows(id, rows) {
  const fragment = document.createDocumentFragment();
  for (const values of rows) {
    const row = document.createElement("tr");
    values.forEach((value, index) => {
      const cell = document.createElement(index === 0 ? "th" : "td");
      if (index === 0) cell.scope = "row";
      cell.textContent = value;
      row.append(cell);
    });
    fragment.append(row);
  }
  $(id).replaceChildren(fragment);
}

function drawChart() {
  if (!snapshot?.baseline) return;
  const canvas = $("chart");
  const { width, height } = canvas.getBoundingClientRect();
  if (width < 100 || height < 70) return;
  const scale = window.devicePixelRatio || 1;
  canvas.width = Math.round(width * scale);
  canvas.height = Math.round(height * scale);
  const ctx = canvas.getContext("2d");
  ctx.scale(scale, scale);
  const months = snapshot.months;
  const high = Math.max(1, ...months.map((month) => month.revenue));
  const low = Math.min(0, ...months.map((month) => month.profit));
  const left = 61, right = width - 12, top = 10, bottom = height - 24;
  const x = (i) => months.length === 1 ? (left + right) / 2 : left + i * (right - left) / (months.length - 1);
  const y = (value) => bottom - (value - low) / (high - low) * (bottom - top);
  const compact = new Intl.NumberFormat("en", { notation: "compact", maximumFractionDigits: 1 });
  ctx.font = "11px system-ui";
  ctx.fillStyle = "#595e72";
  for (let step = 0; step <= 4; step++) {
    const value = low + (high - low) * step / 4;
    const position = y(value);
    ctx.strokeStyle = "#e5e5ef";
    ctx.beginPath();
    ctx.moveTo(left, position);
    ctx.lineTo(right, position);
    ctx.stroke();
    ctx.fillText(compact.format(value), 2, position + 4);
  }
  const step = Math.max(1, Math.ceil(months.length / Math.max(2, Math.floor((right - left) / 58))));
  months.forEach((month, i) => {
    if (i % step !== 0) return;
    ctx.textAlign = i === 0 ? "left" : i === months.length - 1 ? "right" : "center";
    ctx.fillText(month.label, x(i), height - 5);
  });
  for (const [field, color] of [["revenue", "#6d46d1"], ["profit", "#087e72"]]) {
    ctx.strokeStyle = color;
    ctx.fillStyle = color;
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    months.forEach((month, i) => i ? ctx.lineTo(x(i), y(month[field])) : ctx.moveTo(x(i), y(month[field])));
    ctx.stroke();
    if (months.length <= 12) {
      months.forEach((month, i) => {
        ctx.beginPath();
        ctx.arc(x(i), y(month[field]), 3, 0, Math.PI * 2);
        ctx.fill();
      });
    }
  }
}

function render() {
  if (!snapshot) return;
  const { baseline, period, options, scenarios, products, months, rowCount } = snapshot;
  $("source-name").textContent = state.name;
  $("source-size").textContent = `${number(rowCount)} matching sales records`;
  for (const dataset of Object.keys(datasets)) {
    $(dataset).hidden = state.csv === null && state.dataset === dataset;
  }
  $("data-note").hidden = state.csv !== null || state.dataset !== "dataco";
  $("period").textContent = baseline ? `${period[0]} to ${period[1]}` : "Current selection";
  for (const field of ["product", "region"]) selectOptions(field, options[field]);
  $("empty").hidden = Boolean(baseline);
  $("results").hidden = !baseline;
  $("ai-result").hidden = !longBrief;
  $("ai-result").textContent = longBrief || "";
  if (!baseline) return;
  for (const key of ["revenue", "cost", "profit"]) $(key).textContent = format(baseline[key]);
  $("margin").textContent = percent(baseline.margin);
  const comparisons = [baseline, ...scenarios];
  renderRows("comparison", comparisons.map((row, i) => [
    ["Baseline", "Scenario A", "Scenario B"][i], format(row.revenue), format(row.cost),
    format(row.profit), percent(row.margin), i ? format(row.profitDelta) : "—",
  ]));
  renderRows("product-rows", products.map((row) => [
    row.label, number(row.units), format(row.revenue), format(row.cost), format(row.profit), percent(row.margin),
  ]));
  renderRows("monthly", months.map((row) => [row.label, format(row.revenue), format(row.profit)]));
  const best = Math.max(...comparisons.map((row) => row.profit));
  const winners = comparisons.flatMap((row, i) => row.profit === best ? [["The baseline", "Scenario A", "Scenario B"][i]] : []);
  const headline = winners.length > 1
    ? `${new Intl.ListFormat("en").format(winners).replace("The baseline", "Baseline")} tie at ${format(best)} in gross profit.`
    : `${winners[0]} leads at ${format(best)} in gross profit.`;
  $("brief").textContent = `${headline} ${products[0].label} has the highest baseline product profit at ${format(products[0].profit)}.`;
  drawChart();
}

async function update(candidate, currency) {
  const ticket = ++revision;
  busy = true;
  showError("");
  $("ai").disabled = true;
  try {
    const result = await request("/api/analyze", candidate);
    if (ticket !== revision) return;
    if (currency) $("currency").value = currency;
    state = candidate;
    snapshot = result;
    longBrief = null;
  } catch (error) {
    if (ticket === revision) showError(error.message);
  } finally {
    if (ticket === revision) {
      busy = false;
      $("ai").disabled = false;
      render();
    }
  }
}

for (const field of ["product", "region"]) {
  $(field).addEventListener("change", () => {
    const filters = Object.fromEntries(["product", "region"].map((key) => [key, $(key).value || null]));
    update({ ...state, filters });
  });
}
$("currency").addEventListener("change", () => {
  longBrief = null;
  render();
});
$("scenario-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const data = new FormData(event.currentTarget);
  const scenarios = ["a", "b"].map((prefix) => Object.fromEntries(
    ["price", "volume", "cost"].map((field) => [field, Number(data.get(`${prefix}-${field}`))])
  ));
  update({ ...state, scenarios });
});
$("upload").addEventListener("change", async (event) => {
  const [file] = event.target.files;
  event.target.value = "";
  if (!file) return;
  if (file.size > 1_000_000) {
    showError("Choose a CSV smaller than 1 MB.");
    return;
  }
  try {
    const csv = await file.text();
    await update({ ...state, csv, name: file.name, filters: { product: null, region: null } });
  } catch (error) {
    showError(error.message);
  }
});
for (const [dataset, { name, currency }] of Object.entries(datasets)) {
  $(dataset).addEventListener("click", () => update({
    ...state, csv: null, dataset, name, filters: { product: null, region: null },
  }, currency));
}
$("ai").addEventListener("click", async () => {
  if (busy) return;
  const ticket = revision;
  const currency = $("currency").value;
  $("ai").disabled = true;
  $("ai-result").hidden = false;
  $("ai-result").textContent = "Generating briefing…";
  try {
    const answer = await request("/api/briefing", { ...state, currency });
    if (ticket === revision && currency === $("currency").value) {
      longBrief = answer.summary;
      render();
    }
  } catch (error) {
    if (ticket === revision && currency === $("currency").value) $("ai-result").textContent = error.message;
  } finally {
    if (ticket === revision) $("ai").disabled = false;
  }
});
new ResizeObserver(drawChart).observe($("chart"));
fetch("/api/config").then((response) => response.json()).then(({ aiEnabled }) => {
  $("ai").hidden = $("ai-note").hidden = !aiEnabled;
}).catch(() => {});
update(state);
