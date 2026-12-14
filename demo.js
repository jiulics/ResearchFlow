"use strict";

const $ = selector => document.querySelector(selector);
const $$ = selector => [...document.querySelectorAll(selector)];
const metrics = ["mAP50-95", "mAP50", "Precision"];
const headers = ["epoch", "metrics/mAP50-95(B)", "metrics/mAP50(B)", "metrics/precision(B)"];

// Deterministic synthetic observations, shared by the plot, CSV download and trace.
function syntheticRun(name, variant) {
  let state = variant ? 198 : 72;
  function random() {
    state = (Math.imul(1664525, state) + 1013904223) >>> 0;
    return state / 4294967296 - .5;
  }
  const rows = Array.from({ length: 100 }, (_, i) => {
    const epoch = i + 1;
    const trend = 1 - Math.exp(-epoch / (variant ? 24 : 22));
    const noise = (.08 - .055 * trend) * random() + .008 * Math.sin(epoch / 3);
    const score = .074 + trend * (variant ? .545 : .645) + noise;
    const ap50 = score + .09 + .072 * trend + random() * .022;
    const precision = score + .147 + random() * (.165 - .105 * trend);
    return [String(epoch), ...[score, ap50, precision].map(value => value.toFixed(4))];
  });
  const csv = [headers, ...rows].map(row => row.join(",")).join("\n") + "\n";
  return { name, rows, csv };
}

const runs = [syntheticRun("Augment", false), syntheticRun("Baseline", true)];
const plot = $(".canvas");
const epoch = $("#epoch");
const tooltip = $(".tooltip");
const metric = $(".metric select");
const example = $("#example");
const source = $("#source");
const workbench = $(".workbench");
const preview = $("#preview");
let selected = 0;
let geometry;
let opener;

function drawPlot() {
  const width = plot.clientWidth;
  const height = plot.clientHeight;
  if (!width || !height) return;
  const compact = width < 385;
  const left = compact ? 27 : 35;
  const right = width - (compact ? 11 : 15);
  const bottom = height - 30;
  const top = 14;
  const maximum = metric.value === "0" ? .8 : 1;
  const x = index => left + (right - left) * index / 99;
  const y = value => bottom - (bottom - top) * value / maximum;
  const column = Number(metric.value) + 1;
  geometry = { width, left, right, bottom, x, y, column };

  const grid = [];
  for (let i = 0; i <= Math.round(maximum * 5); i++) {
    const tick = i / 5;
    const pos = y(tick);
    grid.push('<line x1="' + left + '" x2="' + right + '" y1="' + pos + '" y2="' + pos + '" stroke="#dce4f0" stroke-dasharray="' + (i ? "4 4" : "none") + '"/>',
      '<text x="' + (left - 9) + '" y="' + (pos + 4) + '" text-anchor="end">' + tick.toFixed(1) + '</text>');
  }
  const ticks = compact ? [1, 25, 50, 75, 100] : [1, 20, 40, 60, 80, 100];
  for (const tick of ticks) {
    grid.push('<text x="' + x(tick - 1) + '" y="' + (bottom + 20) + '" text-anchor="middle">' + tick + '</text>');
  }
  const paths = runs.map(run => "M" + run.rows.map((row, i) => x(i).toFixed(2) + " " + y(row[column]).toFixed(2)).join(" L"));
  plot.innerHTML = [
    '<defs><linearGradient id="area" x2="0" y2="1"><stop stop-color="#3964ff" stop-opacity=".16"/><stop offset="1" stop-color="#3964ff" stop-opacity=".01"/></linearGradient></defs>',
    ...grid,
    '<path d="' + paths[0] + ' L ' + right + ' ' + bottom + ' H ' + left + ' Z" fill="url(#area)"/>',
    '<g fill="none" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">',
    '<path d="' + paths[1] + '" stroke="var(--teal)" stroke-dasharray="5 4"/>',
    '<path d="' + paths[0] + '" stroke="var(--blue)"/></g>',
    '<g id="cursor"><line y1="' + top + '" y2="' + bottom + '" stroke="#7386a9" stroke-dasharray="4 3"/>',
    '<circle r="5.5" fill="var(--blue)" stroke="white" stroke-width="2"/>',
    '<rect x="-5" width="10" height="10" rx="1" fill="var(--teal)" stroke="white" stroke-width="2"/></g>'
  ].join("");
  epoch.style.left = left + "px";
  epoch.style.width = (right - left) + "px";
  showPoint();
}

function showPoint() {
  if (!geometry) return;
  const index = epoch.valueAsNumber - 1;
  const { width, left, right, bottom, column, x, y } = geometry;
  const values = runs.map(run => run.rows[index][column]);
  const pos = x(index);
  $("#cursor").setAttribute("transform", "translate(" + pos + " 0)");
  $("#cursor circle").setAttribute("cy", y(values[0]));
  $("#cursor rect").setAttribute("y", y(values[1]) - 5);
  $("#point").textContent = epoch.value;
  $$(".tooltip output").forEach((output, i) => { output.textContent = values[i]; });
  const tipWidth = tooltip.offsetWidth;
  const tipX = pos + tipWidth + 12 <= right ? pos + 12 : Math.max(left, pos - tipWidth - 12);
  const tipY = pos > width * .4 ? bottom - tooltip.offsetHeight - 10 : 10;
  tooltip.style.left = tipX + "px";
  tooltip.style.top = tipY + "px";
  $("#source-file").textContent = runs[selected].name + "/results.csv";
  $("#source-line").textContent = "第 " + (index + 2) + " 行";
  epoch.setAttribute("aria-valuetext", "第 " + epoch.value + " 轮，" + metrics[column - 1] + "，Augment " + values[0] + "，Baseline " + values[1]);
  $("[data-source]").setAttribute("aria-label", "查看来源，" + runs[selected].name + "，第 " + (index + 2) + " 行");
}

epoch.addEventListener("input", showPoint);
metric.addEventListener("change", drawPlot);
$$("[data-run]").forEach(button => button.addEventListener("click", () => {
  selected = Number(button.dataset.run);
  $$("[data-run]").forEach(item => item.setAttribute("aria-pressed", String(item === button)));
  showPoint();
}));

$$("[data-open]").forEach(button => button.addEventListener("click", () => {
  opener = button;
  preview.style.height = preview.offsetHeight + "px";
  $("#stage").append(workbench);
  example.showModal();
  drawPlot();
  epoch.focus({ preventScroll: true });
}));
example.addEventListener("close", () => {
  preview.append(workbench);
  preview.style.height = "";
  drawPlot();
  opener?.focus({ preventScroll: true });
});
$$("[data-close]").forEach(button => button.addEventListener("click", () => button.closest("dialog").close()));
$$("dialog").forEach(dialog => dialog.addEventListener("click", event => {
  if (event.target !== dialog) return;
  const bounds = dialog.getBoundingClientRect();
  if (event.clientX < bounds.left || event.clientX > bounds.right || event.clientY < bounds.top || event.clientY > bounds.bottom) dialog.close();
}));

$("[data-source]").addEventListener("click", async () => {
  const { name, rows, csv } = runs[selected];
  const index = epoch.valueAsNumber - 1;
  const { column } = geometry;
  const row = rows[index];
  $(".result").textContent = name + " · " + metrics[column - 1] + " = " + row[column];
  $("#origin").textContent = name + "/results.csv";
  $("#location").textContent = "第 " + (index + 2) + " 行 · 第 " + (column + 1) + " 列 · Epoch " + row[0];
  $("#column").textContent = headers[column];
  $("#line").replaceChildren();
  for (const values of [headers, row]) {
    if (values === row) $("#line").append("\n");
    values.forEach((value, i) => {
      if (i) $("#line").append(",", document.createElement("wbr"));
      if (i !== column) $("#line").append(value);
      else {
        const mark = document.createElement("mark");
        mark.textContent = value;
        $("#line").append(mark);
      }
    });
  }
  $("#save").download = name.toLowerCase() + "-results.csv";
  $("#save").href = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
  source.showModal();
  $("#hash").textContent = "当前浏览器环境不支持校验";
  if (window.crypto?.subtle) {
    const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(csv));
    $("#hash").textContent = Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, "0")).join("");
  }
});
source.addEventListener("close", () => URL.revokeObjectURL($("#save").href));

function menu(open) {
  $(".menu").setAttribute("aria-expanded", String(open));
  $("nav").classList.toggle("visible", open);
  if (open) $("nav a").focus();
}
$(".menu").addEventListener("click", () => menu(!$("nav").classList.contains("visible")));
document.addEventListener("click", event => { if (!event.target.closest(".menu")) menu(false); });
document.addEventListener("keydown", event => {
  if (event.key === "Escape" && $("nav").classList.contains("visible")) {
    menu(false);
    $(".menu").focus();
  }
});
function activeSection() {
  const end = window.scrollY + innerHeight >= document.documentElement.scrollHeight - 3;
  const links = $$("nav a");
  const target = links.find(a => a.hash === location.hash && $(a.hash).getBoundingClientRect().top >= 0);
  const active = end ? target ?? (window.scrollY ? links.at(-1) : links[0]) :
    links.filter(a => $(a.hash).getBoundingClientRect().top < innerHeight * .4).at(-1);
  links.forEach(a => {
    if (a === active) a.setAttribute("aria-current", "location");
    else a.removeAttribute("aria-current");
  });
}
$(".waves").innerHTML = Array.from({ length: 21 }, (_, i) =>
  '<path d="M -40 ' + (410 + i * 6) + ' C 360 ' + (580 - i * 3) + ' 480 ' + (220 + i * 10) + ' 840 ' + (354 + i * 4) + ' S 1290 ' + (200 + i * 11) + ' 1500 ' + (48 + i * 11) + '"/>'
).join("");
window.addEventListener("scroll", activeSection, { passive: true });
window.addEventListener("hashchange", activeSection);
window.addEventListener("resize", activeSection);
new ResizeObserver(drawPlot).observe(plot);
activeSection();
drawPlot();
