(() => {
  const locale = document.documentElement.lang || 'en-US';
  const dataNode = document.getElementById('dashboard-data');
  const data = dataNode ? JSON.parse(dataNode.textContent) : null;

  const priceCanvas = document.getElementById('price-entry-chart');
  const priceControl = document.getElementById('price-entries-period');
  if (data && priceCanvas && priceControl) {
    const chart = window.ValleyCharts.createBarChart(priceCanvas, {
      ...data.periods[data.initialPeriod],
      unit: data.unit,
    });
    let currentPeriod = data.initialPeriod;

    priceControl.addEventListener('click', (event) => {
      const button = event.target.closest('button[data-period]');
      if (!button || button.dataset.period === currentPeriod) return;
      if (!data.periods[button.dataset.period]) return;

      currentPeriod = button.dataset.period;
      chart.setData(data.periods[currentPeriod]);
      priceControl.querySelectorAll('button').forEach((item) => {
        item.classList.toggle('is-active', item === button);
      });
    });
  }

  const rubricCanvas = document.getElementById('rubric-chart');
  if (data && data.rubrics && rubricCanvas) {
    window.ValleyCharts.createPieChart(rubricCanvas, data.rubrics);
  }

  const audience = document.querySelector('[data-channel-audience]');
  if (audience) {
    const audienceLabel = document.querySelector('[data-channel-audience-label]');
    fetch(audience.dataset.url)
      .then((response) => {
        if (!response.ok) throw new Error('Audience request failed');
        return response.json();
      })
      .then(({ count }) => {
        if (count === null || count === undefined) return;
        audience.textContent = count.toLocaleString(locale);
        if (audienceLabel) audienceLabel.textContent = audienceLabel.dataset.successLabel;
      })
      .catch(() => {});
  }
})();
