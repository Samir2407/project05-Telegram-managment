(() => {
  const canvas = document.getElementById('price-history-chart');
  const dataNode = document.getElementById('price-history-data');
  const legend = document.getElementById('store-legend');
  if (!canvas || !dataNode || !legend) return;

  const data = JSON.parse(dataNode.textContent);
  const style = getComputedStyle(document.documentElement);
  const muted = style.getPropertyValue('--color-text-muted').trim();
  const border = style.getPropertyValue('--color-border').trim();
  const compact = new Intl.NumberFormat('en-US', { notation: 'compact', maximumFractionDigits: 1 });
  const legendButtons = [...legend.querySelectorAll('button[data-series]')];
  const colors = legendButtons.map(
    (button) => getComputedStyle(button.querySelector('i')).backgroundColor,
  );
  const labelStep = Math.max(1, Math.ceil((data.labels.length - 1) / 6));

  Chart.defaults.font.family = 'Manrope, system-ui, sans-serif';
  Chart.defaults.font.size = 12;
  Chart.defaults.color = muted;

  const chart = new Chart(canvas, {
    type: 'line',
    data: {
      labels: data.labels,
      datasets: data.series.map((series, index) => ({
        label: series.name,
        data: series.values,
        borderColor: colors[index],
        backgroundColor: index === 0 ? style.getPropertyValue('--chart-area-fill').trim() : 'transparent',
        fill: index === 0 ? 'origin' : false,
        borderWidth: 3,
        pointRadius: 0,
        pointHoverRadius: 5,
        pointHoverBorderWidth: 3,
        pointHoverBorderColor: style.getPropertyValue('--color-surface').trim(),
        tension: 0.35,
        spanGaps: true,
      })),
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: 'index', intersect: false },
      plugins: {
        legend: { display: false },
        tooltip: {
          backgroundColor: '#fff',
          titleColor: '#0b0b10',
          bodyColor: '#0b0b10',
          displayColors: false,
          padding: 12,
          cornerRadius: 12,
          titleFont: { weight: '700' },
          bodyFont: { weight: '600' },
          callbacks: {
            label: (context) =>
              `${context.dataset.label}: ${context.parsed.y.toLocaleString('en-US')} UZS`,
          },
        },
      },
      scales: {
        x: {
          grid: { display: false },
          border: { display: false },
          ticks: {
            color: muted,
            autoSkip: false,
            maxRotation: 0,
            minRotation: 0,
            font: { size: 11, weight: '500' },
            callback: (value, index) => {
              const isLast = index === data.labels.length - 1;
              return isLast || index % labelStep === 0 ? data.labels[index] : '';
            },
          },
        },
        y: {
          grid: { color: border, drawTicks: false },
          border: { display: false },
          ticks: {
            color: muted,
            maxTicksLimit: 5,
            callback: (value) => compact.format(value),
          },
        },
      },
    },
  });

  legend.addEventListener('click', (event) => {
    const button = event.target.closest('button[data-series]');
    if (!button) return;

    const index = Number(button.dataset.series);
    const visible = chart.isDatasetVisible(index);
    chart.setDatasetVisibility(index, !visible);
    chart.update();
    button.classList.toggle('is-active', !visible);
    button.setAttribute('aria-pressed', String(!visible));
  });
})();
