(() => {
  const canvas = document.getElementById('basket-price-chart');
  const dataNode = document.getElementById('basket-price-data');
  if (!canvas || !dataNode) return;

  const data = JSON.parse(dataNode.textContent);
  window.ValleyCharts.createBarChart(canvas, {
    labels: data.labels,
    values: data.values,
    unit: 'UZS',
    highlightLast: false,
  });
})();
