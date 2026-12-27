(() => {
  const dataNode = document.getElementById('dashboard-data');
  const canvas = document.getElementById('price-entry-chart');
  const control = document.getElementById('price-entries-period');
  if (!dataNode || !canvas || !control) return;

  const data = JSON.parse(dataNode.textContent);
  const chart = window.ValleyCharts.createBarChart(canvas, {
    ...data.periods[data.initialPeriod],
    unit: data.unit,
  });
  let currentPeriod = data.initialPeriod;

  control.addEventListener('click', (event) => {
    const button = event.target.closest('button[data-period]');
    if (!button || button.dataset.period === currentPeriod) return;
    if (!data.periods[button.dataset.period]) return;

    currentPeriod = button.dataset.period;
    chart.setData(data.periods[currentPeriod]);
    control.querySelectorAll('button').forEach((item) => {
      item.classList.toggle('is-active', item === button);
    });
  });
})();
