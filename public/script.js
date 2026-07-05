const form = document.querySelector("#weatherForm");
const input = document.querySelector("#locationInput");
const statusEl = document.querySelector("#status");
const placeName = document.querySelector("#placeName");
const weatherLabel = document.querySelector("#weatherLabel");
const currentTemp = document.querySelector("#currentTemp");
const currentHumidity = document.querySelector("#currentHumidity");
const currentWind = document.querySelector("#currentWind");
const canvas = document.querySelector("#weatherChart");
const ctx = canvas.getContext("2d");
const modeButtons = document.querySelectorAll(".mode");

let weatherData = null;
let activeSeries = "temperature";

const seriesConfig = {
  temperature: { label: "기온", unit: "°C", color: "#177ddc" },
  humidity: { label: "습도", unit: "%", color: "#198754" },
  precipitation_probability: { label: "강수확률", unit: "%", color: "#d97706" },
};

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  await loadWeather(input.value.trim());
});

modeButtons.forEach((button) => {
  button.addEventListener("click", () => {
    activeSeries = button.dataset.series;
    modeButtons.forEach((item) => item.classList.toggle("active", item === button));
    drawChart();
  });
});

window.addEventListener("resize", drawChart);

async function loadWeather(location) {
  if (!location) {
    setStatus("위치를 입력해주세요.", true);
    return;
  }

  setStatus("날씨 데이터를 불러오는 중입니다...");
  try {
    const response = await fetch(`/api/weather?location=${encodeURIComponent(location)}`);
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.error || "날씨 데이터를 불러오지 못했습니다.");
    }
    weatherData = data;
    renderSummary(data);
    setStatus(`${data.fetched_at} 기준으로 오늘 시간대별 예보를 불러왔습니다.`);
    drawChart();
  } catch (error) {
    setStatus(error.message, true);
  }
}

function renderSummary(data) {
  const location = data.location;
  const parts = [location.name, location.admin1, location.country].filter(Boolean);
  placeName.textContent = parts.join(", ");
  weatherLabel.textContent = data.current.weather_label;
  currentTemp.textContent = formatValue(data.current.temperature_2m, data.units.temperature);
  currentHumidity.textContent = formatValue(data.current.relative_humidity_2m, data.units.humidity);
  currentWind.textContent = formatValue(data.current.wind_speed_10m, data.units.wind_speed);
}

function setStatus(message, isError = false) {
  statusEl.textContent = message;
  statusEl.classList.toggle("error", isError);
}

function drawChart() {
  resizeCanvas();
  ctx.clearRect(0, 0, canvas.width, canvas.height);

  if (!weatherData) {
    drawEmptyState();
    return;
  }

  const labels = weatherData.hourly.labels;
  const values = weatherData.hourly[activeSeries].map(Number);
  const config = seriesConfig[activeSeries];
  const width = canvas.width;
  const height = canvas.height;
  const padding = { top: 42, right: 34, bottom: 58, left: 58 };
  const chartWidth = width - padding.left - padding.right;
  const chartHeight = height - padding.top - padding.bottom;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const range = max - min || 1;
  const yMin = Math.floor(min - range * 0.12);
  const yMax = Math.ceil(max + range * 0.12);

  drawAxes(padding, chartWidth, chartHeight, yMin, yMax, config);

  const points = values.map((value, index) => {
    const x = padding.left + (chartWidth * index) / Math.max(values.length - 1, 1);
    const y = padding.top + chartHeight - ((value - yMin) / (yMax - yMin)) * chartHeight;
    return { x, y, value, label: labels[index] };
  });

  ctx.beginPath();
  points.forEach((point, index) => {
    if (index === 0) ctx.moveTo(point.x, point.y);
    else ctx.lineTo(point.x, point.y);
  });
  ctx.lineWidth = 3;
  ctx.strokeStyle = config.color;
  ctx.stroke();

  const gradient = ctx.createLinearGradient(0, padding.top, 0, height - padding.bottom);
  gradient.addColorStop(0, withAlpha(config.color, 0.22));
  gradient.addColorStop(1, withAlpha(config.color, 0.02));
  ctx.lineTo(points[points.length - 1].x, padding.top + chartHeight);
  ctx.lineTo(points[0].x, padding.top + chartHeight);
  ctx.closePath();
  ctx.fillStyle = gradient;
  ctx.fill();

  points.forEach((point, index) => {
    if (index % 3 !== 0 && index !== points.length - 1) return;
    ctx.beginPath();
    ctx.arc(point.x, point.y, 4, 0, Math.PI * 2);
    ctx.fillStyle = "#ffffff";
    ctx.fill();
    ctx.lineWidth = 2;
    ctx.strokeStyle = config.color;
    ctx.stroke();
  });

  drawTitle(config);
  drawXAxisLabels(points);
}

function drawAxes(padding, chartWidth, chartHeight, yMin, yMax, config) {
  ctx.strokeStyle = "#d8e0ea";
  ctx.lineWidth = 1;
  ctx.font = "13px Arial";
  ctx.fillStyle = "#637083";
  ctx.textAlign = "right";
  ctx.textBaseline = "middle";

  for (let step = 0; step <= 4; step += 1) {
    const ratio = step / 4;
    const y = padding.top + chartHeight - chartHeight * ratio;
    const value = yMin + (yMax - yMin) * ratio;
    ctx.beginPath();
    ctx.moveTo(padding.left, y);
    ctx.lineTo(padding.left + chartWidth, y);
    ctx.stroke();
    ctx.fillText(`${Math.round(value)}${config.unit}`, padding.left - 10, y);
  }
}

function drawTitle(config) {
  ctx.fillStyle = "#162033";
  ctx.textAlign = "left";
  ctx.textBaseline = "top";
  ctx.font = "700 18px Arial";
  ctx.fillText(`오늘 시간대별 ${config.label}`, 24, 18);
}

function drawXAxisLabels(points) {
  ctx.fillStyle = "#637083";
  ctx.font = "12px Arial";
  ctx.textAlign = "center";
  ctx.textBaseline = "top";
  points.forEach((point, index) => {
    if (index % 3 === 0 || index === points.length - 1) {
      ctx.fillText(point.label, point.x, canvas.height - 38);
    }
  });
}

function drawEmptyState() {
  ctx.fillStyle = "#637083";
  ctx.font = "18px Arial";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText("위치를 검색하면 그래프가 표시됩니다.", canvas.width / 2, canvas.height / 2);
}

function resizeCanvas() {
  const rect = canvas.getBoundingClientRect();
  const width = Math.floor(rect.width);
  const height = Math.floor(rect.height);
  if (canvas.width !== width || canvas.height !== height) {
    canvas.width = width;
    canvas.height = height;
  }
}

function formatValue(value, unit) {
  if (value === null || value === undefined) return "--";
  return `${value}${unit}`;
}

function withAlpha(hex, alpha) {
  const number = Number.parseInt(hex.slice(1), 16);
  const red = (number >> 16) & 255;
  const green = (number >> 8) & 255;
  const blue = number & 255;
  return `rgba(${red}, ${green}, ${blue}, ${alpha})`;
}

drawChart();

