(() => {
const { createBarChart, createDoughnutChart, resolveColor } = window.ValleyCharts;

const formatValue = (value) =>
  typeof value === 'number' ? value.toLocaleString('en-US') : String(value);

const escape = (value) =>
  String(value).replace(/[&<>"']/g, (character) => {
    const entities = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
    return entities[character];
  });

const statusLabels = {
  scheduled: 'Scheduled',
  failed: 'Failed',
  draft: 'Draft',
  published: 'Published',
};

function renderStats(container, stats) {
  container.innerHTML = stats
    .map((stat) => {
      const highlight = stat.highlight ? ' stat-card--highlight' : '';
      const delta = stat.delta
        ? `<span class="metric-delta is-${stat.delta.tone}">${escape(stat.delta.label)}</span>`
        : '';

      return `<div class="card stat-card${highlight}">
        <span class="metric-label">${escape(stat.label)}</span>
        <div class="metric-value">${formatValue(stat.value)}${delta}</div>
        <span class="metric-label">${escape(stat.context)}</span>
        <span class="stat-link"><i data-icon="arrow"></i></span>
      </div>`;
    })
    .join('');

  if (window.hydrateIcons) window.hydrateIcons(container);
}

function renderUpcoming(container, posts) {
  container.innerHTML = posts
    .map((post) => {
      const status = statusLabels[post.status] ? post.status : 'draft';

      return `<div class="post-row">
        <div><b>${escape(post.time)}</b><small>${escape(post.day)}</small></div>
        <div class="post-row__title"><b>${escape(post.title)}</b><small>${escape(post.city)}</small></div>
        <span class="status-label status-${status}"><span class="status-dot"></span>${escape(statusLabels[status])}</span>
      </div>`;
    })
    .join('');
}

function initPriceEntries(canvas, control, config) {
  const periods = config.periods;
  const activeButton = control.querySelector('.is-active');
  const initial =
    activeButton && periods[activeButton.dataset.period]
      ? activeButton.dataset.period
      : config.initialPeriod;

  const bar = createBarChart(canvas, { ...periods[initial], unit: config.unit });
  let currentPeriod = initial;

  control.addEventListener('click', (event) => {
    const button = event.target.closest('button[data-period]');
    if (!button) return;

    const period = button.dataset.period;
    if (period === currentPeriod || !periods[period]) return;

    currentPeriod = period;
    control.querySelectorAll('button[data-period]').forEach((item) => {
      item.classList.toggle('is-active', item === button);
    });
    bar.setData(periods[period]);
  });
}

function initRubricMix(canvas, legend, config) {
  const items = config.items;
  const total = items.reduce((sum, item) => sum + item.value, 0);
  const colors = items.map((item) => resolveColor(item.color));

  createDoughnutChart(canvas, {
    labels: items.map((item) => item.label),
    values: items.map((item) => item.value),
    colors,
    unit: config.unit,
  });

  legend.innerHTML = items
    .map((item, index) => {
      const percent = total ? Math.round((item.value / total) * 100) : 0;
      return `<div class="donut-legend__item">
        <i class="donut-legend__dot" style="background-color:${colors[index]}"></i><span class="donut-legend__label">${escape(item.label)}</span><b class="donut-legend__value">${percent}%</b>
      </div>`;
    })
    .join('');
}

function initDashboard(data) {
  const stats = document.getElementById('dashboard-stats');
  if (stats) renderStats(stats, data.stats || []);

  const upcoming = document.getElementById('upcoming-posts');
  if (upcoming) renderUpcoming(upcoming, data.upcomingPosts || []);

  const initCharts = () => {
    if (!window.Chart) return;

    const barCanvas = document.getElementById('price-entry-chart');
    const periodControl = document.getElementById('price-entries-period');
    if (barCanvas && periodControl) initPriceEntries(barCanvas, periodControl, data.priceEntries);

    const donutCanvas = document.getElementById('rubric-mix-chart');
    const legend = document.getElementById('rubric-legend');
    if (donutCanvas && legend) initRubricMix(donutCanvas, legend, data.rubricMix);
  };

  if (document.fonts && document.fonts.ready) {
    document.fonts.ready.then(initCharts);
  } else {
    initCharts();
  }
}

window.ValleyDashboard = { init: initDashboard };
const data = window.DASHBOARD_DATA;
if (data && document.getElementById('dashboard')) initDashboard(data);
})();
