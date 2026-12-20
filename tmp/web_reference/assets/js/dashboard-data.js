/*
 * Dashboard plug data.
 *
 * The Dashboard module only consumes this shape, so a Django view can set
 * `window.DASHBOARD_DATA` before this script without touching component code.
 */
window.DASHBOARD_DATA = window.DASHBOARD_DATA || {
  stats: [
    {
      label: 'Channel audience',
      value: 12480,
      delta: { label: '+312', tone: 'positive' },
      context: 'new this week',
      highlight: true,
    },
    {
      label: 'Products',
      value: 1240,
      delta: { label: '+32', tone: 'positive' },
      context: 'new this month',
    },
    {
      label: 'Stores',
      value: 48,
      context: 'across 5 cities',
    },
    {
      label: 'Active promotions',
      value: 67,
      delta: { label: '9 ending', tone: 'negative' },
      context: 'within 48 hours',
    },
  ],

  priceEntries: {
    initialPeriod: 'week',
    unit: 'entries',
    periods: {
      week: {
        labels: ['Thu', 'Fri', 'Sat', 'Sun', 'Mon', 'Tue', 'Wed'],
        values: [96, 150, 118, 214, 132, 48, 30],
      },
      month: {
        labels: ['Week 1', 'Week 2', 'Week 3', 'Week 4'],
        values: [512, 638, 704, 788],
      },
    },
  },

  rubricMix: {
    unit: 'posts',
    items: [
      { label: 'Promotions', value: 31, color: 'var(--color-rubric-promotions)' },
      { label: 'Prices', value: 24, color: 'var(--color-rubric-prices)' },
      { label: 'Basket', value: 18, color: 'var(--color-rubric-basket)' },
      { label: 'Review', value: 12, color: 'var(--color-rubric-review)' },
      { label: 'Life hack', value: 8, color: 'var(--color-rubric-life-hack)' },
      { label: 'News', value: 7, color: 'var(--color-rubric-news)' },
    ],
  },

  upcomingPosts: [
    {
      title: 'Flour prices in Margilan',
      city: 'Margilan',
      day: 'Today',
      time: '08:00',
      status: 'failed',
    },
    {
      title: 'Dairy products −20% at Korzinka',
      city: 'Kokand',
      day: 'Today',
      time: '12:00',
      status: 'scheduled',
    },
    {
      title: 'Where is the weekly basket cheapest in Kokand?',
      city: 'Kokand',
      day: 'Today',
      time: '15:30',
      status: 'scheduled',
    },
    {
      title: 'New Havas store opened in Andijan',
      city: 'Andijan',
      day: 'Today',
      time: '19:00',
      status: 'scheduled',
    },
    {
      title: 'Sugar prices across 4 stores',
      city: 'Namangan',
      day: 'Tomorrow',
      time: '09:00',
      status: 'scheduled',
    },
  ],
};
