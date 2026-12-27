/*
 * Thin Chart.js wrappers.
 *
 * Factories take plain labels/values and own only presentation. The
 * screens decide which data to feed in.
 */
(() => {
const Chart = window.Chart;
const locale = document.documentElement.lang || 'en-US';

const rootStyle = getComputedStyle(document.documentElement);
const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
const animation = reducedMotion ? false : { duration: 600, easing: 'easeOutQuart' };

const token = (name) => rootStyle.getPropertyValue(name).trim();

function withOpacity(hex, alpha) {
  const raw = hex.replace('#', '');
  const full = raw.length === 3 ? raw.split('').map((part) => part + part).join('') : raw;
  const number = Number.parseInt(full, 16);
  const red = (number >> 16) & 255;
  const green = (number >> 8) & 255;
  const blue = number & 255;
  return `rgba(${red}, ${green}, ${blue}, ${alpha})`;
}

if (Chart) {
  Chart.defaults.font.family = 'Manrope, system-ui, sans-serif';
  Chart.defaults.font.size = 12;
  Chart.defaults.color = token('--color-text-muted');
}

const tooltipStyles = {
  backgroundColor: '#fff',
  titleColor: '#0b0b10',
  bodyColor: '#0b0b10',
  displayColors: false,
  padding: 12,
  cornerRadius: 12,
  titleFont: { weight: '700' },
  bodyFont: { weight: '600' },
};

function createBarChart(canvas, { labels, values, unit = 'entries', highlightLast = true }) {
  if (!Chart) throw new Error('Chart.js is not loaded');

  const blue = token('--color-blue');
  const border = token('--color-border');
  const muted = token('--color-text-muted');
  const fill = (index, list) =>
    highlightLast && index === list.length - 1 ? blue : withOpacity(blue, 0.55);

  const chart = new Chart(canvas, {
    type: 'bar',
    data: {
      labels,
      datasets: [
        {
          data: values,
          backgroundColor: values.map((_, index) => fill(index, values)),
          hoverBackgroundColor: values.map(() => blue),
          borderRadius: { topLeft: 12, topRight: 12, bottomLeft: 4, bottomRight: 4 },
          borderSkipped: false,
          maxBarThickness: 56,
          categoryPercentage: 0.78,
          barPercentage: 0.9,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation,
      plugins: {
        legend: { display: false },
        tooltip: {
          ...tooltipStyles,
          callbacks: {
            label: (context) => `${context.parsed.y.toLocaleString(locale)} ${unit}`,
          },
        },
      },
      scales: {
        x: {
          grid: { display: false },
          border: { display: false },
          ticks: { color: muted, font: { size: 12, weight: '500' } },
        },
        y: {
          beginAtZero: true,
          grace: '10%',
          grid: { color: border, drawTicks: false },
          border: { display: false },
          ticks: { display: false },
        },
      },
    },
  });

  return {
    chart,
    setData({ labels: nextLabels, values: nextValues }) {
      chart.data.labels = nextLabels;
      chart.data.datasets[0].data = nextValues;
      chart.data.datasets[0].backgroundColor = nextValues.map((_, index) => fill(index, nextValues));
      chart.data.datasets[0].hoverBackgroundColor = nextValues.map(() => blue);
      chart.update();
    },
  };
}

window.ValleyCharts = { createBarChart };
})();
