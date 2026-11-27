const segmentFilter = document.querySelector("[data-segment]");
const monthFilter = document.querySelector("[data-month]");
segmentFilter?.addEventListener("change", () => {
  if (monthFilter) monthFilter.disabled = true;
  segmentFilter.form.requestSubmit();
});

document.querySelector("[data-delete]")?.addEventListener("submit", (event) => {
  if (!window.confirm("Удалить этот элемент иерархии?")) event.preventDefault();
});

const canvas = document.querySelector("#trend");
const chartSource = document.querySelector("#chart-data");

function drawTrend(canvas, points) {
  const context = canvas.getContext("2d");
  const { width, height } = canvas.getBoundingClientRect();
  if (!width || !height) return;
  const pixelRatio = window.devicePixelRatio || 1;
  canvas.width = Math.round(width * pixelRatio);
  canvas.height = Math.round(height * pixelRatio);
  context.scale(pixelRatio, pixelRatio);

  const left = 34;
  const right = width - 25;
  const top = 22;
  const bottom = height - 32;
  const x = (index) => points.length === 1 ? (left + right) / 2 :
    left + index / (points.length - 1) * (right - left);
  const y = (score) => bottom - (bottom - top) * score / 100;
  context.font = "12px system-ui";
  context.lineWidth = 1;
  context.textAlign = "right";
  context.textBaseline = "middle";

  for (const tick of [0, 25, 50, 75, 100]) {
    context.strokeStyle = "#dce5eb";
    context.beginPath();
    context.moveTo(left, y(tick));
    context.lineTo(right, y(tick));
    context.stroke();
    context.fillStyle = "#506276";
    context.fillText(tick, left - 7, y(tick));
  }

  context.textAlign = "center";
  const labelStep = Math.ceil(points.length / Math.max(2, Math.floor((right - left) / 38)));
  for (const [index, point] of points.entries()) {
    if (index % labelStep === 0) context.fillText(point.label, x(index), bottom + 17);
  }

  let previous = null;
  for (const [index, point] of points.entries()) {
    if (point.value === null) {
      previous = null;
      continue;
    }
    const position = { x: x(index), y: y(point.value) };
    if (previous) {
      context.strokeStyle = "#008576";
      context.lineWidth = 3;
      context.beginPath();
      context.moveTo(previous.x, previous.y);
      context.lineTo(position.x, position.y);
      context.stroke();
    }
    previous = position;
  }

  for (const [index, point] of points.entries()) {
    if (point.value === null) continue;
    context.beginPath();
    context.arc(x(index), y(point.value), 4, 0, Math.PI * 2);
    context.fillStyle = point.coverage < 100 ? "#fff" : "#008576";
    context.fill();
    context.strokeStyle = "#008576";
    context.lineWidth = 2;
    context.stroke();
  }
}

if (canvas?.getContext("2d") && chartSource) {
  const points = JSON.parse(chartSource.textContent);
  if (points.some((point) => point.value !== null)) {
    canvas.hidden = false;
    document.querySelector(".chart-details").open = false;
    if (window.ResizeObserver) {
      new ResizeObserver(() => drawTrend(canvas, points)).observe(canvas);
    }
    drawTrend(canvas, points);
  }
}
