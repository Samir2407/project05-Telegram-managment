(() => {
  const canvas = document.getElementById('basket-price-chart');
  const dataNode = document.getElementById('basket-price-data');
  if (!canvas || !dataNode) return;

  const data = JSON.parse(dataNode.textContent);
  const palette = [
    '--color-blue',
    '--color-green',
    '--color-yellow',
    '--color-orange',
    '--color-violet',
    '--color-pink',
    '--color-red',
  ];
  window.ValleyCharts.createPieChart(canvas, {
    labels: data.labels,
    values: data.values,
    colors: data.labels.map((_, index) => palette[index % palette.length]),
    unit: 'UZS',
  });
})();
