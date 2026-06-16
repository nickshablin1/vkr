(() => {
  const STATUS_COLOR_MAP = {
    'поломка ленты': '#22c55e',
    'отсутствие сырья': '#8b5cf6',
    'плановая остановка': '#f97316',
    'переналадка': '#0ea5e9',
    'профилактика': '#eab308',
    'аварийная остановка': '#ef4444'
  };

  const STATUS_COLOR_PALETTE = [
    '#0ea5e9',
    '#22c55e',
    '#f97316',
    '#8b5cf6',
    '#ef4444',
    '#eab308',
    '#14b8a6',
    '#f43f5e',
    '#10b981',
    '#6366f1',
    '#84cc16',
    '#ec4899',
    '#06b6d4',
    '#f59e0b',
    '#a855f7',
    '#3b82f6',
    '#fb7185',
    '#16a34a',
    '#facc15',
    '#0d9488',
    '#e11d48',
    '#d97706',
    '#1d4ed8',
    '#7c3aed',
    '#65a30d',
    '#0284c7',
    '#b91c1c',
    '#c026d3',
    '#0891b2',
    '#9333ea'
  ];

  let timelineChart;

  // DEMO DATA START
  const DEMO_TIMELINE_DATA = [
    {
      line: 'Линия 1',
      events: [
        { date: '2026-02-01', start: '09:10', end: '09:40', status: 'Поломка ленты' },
        { date: '2026-02-01', start: '13:00', end: '13:15', status: 'Отсутствие сырья' },
        { date: '2026-02-02', start: '08:30', end: '09:05', status: 'Плановая остановка' }
      ]
    },
    {
      line: 'Линия 2',
      events: [
        { date: '2026-02-01', start: '08:30', end: '10:00', status: 'Поломка ленты' },
        { date: '2026-02-02', start: '11:20', end: '11:50', status: 'Переналадка' }
      ]
    },
    {
      line: 'Линия 3',
      events: [
        { date: '2026-02-02', start: '07:45', end: '08:20', status: 'Профилактика' },
        { date: '2026-02-02', start: '15:10', end: '15:45', status: 'Аварийная остановка' }
      ]
    }
  ];
  // DEMO DATA END

  const hashString = (value) => {
    let hash = 0;
    for (let i = 0; i < value.length; i += 1) {
      hash = (hash << 5) - hash + value.charCodeAt(i);
      hash |= 0;
    }
    return Math.abs(hash);
  };

  const getStatusColor = (statusName) => {
    const key = (statusName || 'без статуса').trim().toLowerCase();
    if (STATUS_COLOR_MAP[key]) {
      return STATUS_COLOR_MAP[key];
    }
    const index = hashString(key) % STATUS_COLOR_PALETTE.length;
    return STATUS_COLOR_PALETTE[index];
  };

  const parseDateTime = (dateStr, timeStr) => {
    if (!dateStr || !timeStr) return null;
    const [year, month, day] = dateStr.split('-').map(Number);
    const [hour, minute] = timeStr.split(':').map(Number);
    if ([year, month, day, hour, minute].some(Number.isNaN)) return null;
    return new Date(year, month - 1, day, hour, minute).getTime();
  };

  const formatDate = (ms) => {
    const date = new Date(ms);
    if (Number.isNaN(date.getTime())) return '—';
    return date.toLocaleDateString('ru-RU', { day: '2-digit', month: '2-digit', year: 'numeric' });
  };

  const formatTime = (ms) => {
    const date = new Date(ms);
    if (Number.isNaN(date.getTime())) return '—';
    return date.toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' });
  };

  const formatAxisTick = (value) => {
    const numericValue = typeof value === 'string' ? Number(value) : value;
    const date = new Date(numericValue);
    if (Number.isNaN(date.getTime())) return '';
    const day = date.toLocaleDateString('ru-RU', { day: '2-digit', month: '2-digit' });
    const time = date.toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' });
    return `${day} ${time}`;
  };

  const formatDuration = (ms) => {
    if (!Number.isFinite(ms)) return '—';
    const totalMinutes = Math.max(0, Math.round(ms / 60000));
    const hours = Math.floor(totalMinutes / 60);
    const minutes = totalMinutes % 60;
    if (hours > 0) {
      return `${hours} ч ${minutes} мин`;
    }
    return `${minutes} мин`;
  };

  const buildTimelineDatasets = (data) => {
    const lineLabels = [];
    const points = [];
    const statusSet = new Set();
    let minTime = null;
    let maxTime = null;

    data.forEach((lineItem, index) => {
      const lineName = (lineItem?.line || `Линия ${index + 1}`).trim();
      if (!lineLabels.includes(lineName)) {
        lineLabels.push(lineName);
      }

      const events = Array.isArray(lineItem?.events) ? lineItem.events : [];
      events.forEach((event) => {
        const startMs = parseDateTime(event?.date, event?.start);
        const endMsRaw = parseDateTime(event?.date, event?.end);
        if (startMs === null || endMsRaw === null) return;

        let endMs = endMsRaw;
        if (endMs <= startMs) {
          endMs += 24 * 60 * 60 * 1000;
        }

        const status = (event?.status || 'Без статуса').trim();
        statusSet.add(status);

        points.push({
          x: [startMs, endMs],
          y: lineName,
          status,
          date: event?.date || '',
          start: event?.start || '',
          end: event?.end || '',
          startMs,
          endMs,
          durationMs: endMs - startMs,
          line: lineName
        });

        minTime = minTime === null ? startMs : Math.min(minTime, startMs);
        maxTime = maxTime === null ? endMs : Math.max(maxTime, endMs);
      });
    });

    return {
      datasets: [
        {
          label: 'Простои',
          data: points,
          backgroundColor: points.map((item) => getStatusColor(item.status)),
          borderWidth: 0,
          borderRadius: 6,
          borderSkipped: false,
          barPercentage: 0.8,
          categoryPercentage: 0.9
        }
      ],
      statuses: Array.from(statusSet),
      lineLabels,
      minTime,
      maxTime
    };
  };

  const renderTimelineLegend = (statuses) => {
    const container = document.getElementById('timeline-legend-container');
    if (!container) return;
    container.innerHTML = '';

    const fallbackStatuses = ['Поломка ленты', 'Отсутствие сырья', 'Плановая остановка', 'Переналадка'];
    const sourceStatuses = statuses && statuses.length ? statuses : fallbackStatuses;

    const fragment = document.createDocumentFragment();
    sourceStatuses.forEach((status) => {
      const item = document.createElement('div');
      item.className = 'timeline-legend__item';

      const swatch = document.createElement('span');
      swatch.className = 'timeline-legend__swatch';
      swatch.style.backgroundColor = getStatusColor(status);

      const label = document.createElement('span');
      label.textContent = status;

      item.appendChild(swatch);
      item.appendChild(label);
      fragment.appendChild(item);
    });

    container.appendChild(fragment);
  };

  const renderTimelineChart = (data) => {
    const canvas = document.getElementById('timelineChart');
    if (!canvas) return;

    const hasEvents = Array.isArray(data)
      && data.some((line) => Array.isArray(line?.events) && line.events.length > 0);
    const sourceData = hasEvents ? data : DEMO_TIMELINE_DATA;

    const { datasets, statuses, lineLabels, minTime, maxTime } = buildTimelineDatasets(sourceData);
    renderTimelineLegend(statuses);

    const container = canvas.closest('.timeline-chart');
    if (container) {
      container.style.height = `${Math.max(240, lineLabels.length * 48)}px`;
    }

    if (timelineChart) {
      timelineChart.destroy();
    }

    const padding = 15 * 60 * 1000;
    timelineChart = new Chart(canvas, {
      type: 'bar',
      data: {
        labels: lineLabels,
        datasets
      },
      options: {
        indexAxis: 'y',
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: 'nearest', axis: 'x', intersect: true },
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              title: (items) => items[0]?.raw?.line || items[0]?.label || '',
              label: (context) => {
                const raw = context.raw || {};
                return [
                  `Дата: ${formatDate(raw.startMs)}`,
                  `Статус: ${raw.status || 'Без статуса'}`,
                  `Начало: ${formatDate(raw.startMs)} ${formatTime(raw.startMs)}`,
                  `Конец: ${formatDate(raw.endMs)} ${formatTime(raw.endMs)}`,
                  `Длительность: ${formatDuration(raw.durationMs)}`
                ];
              }
            }
          }
        },
        scales: {
          x: {
            type: 'linear',
            min: minTime !== null ? minTime - padding : undefined,
            max: maxTime !== null ? maxTime + padding : undefined,
            ticks: {
              color: '#64748b',
              callback: (value) => formatAxisTick(value)
            },
            grid: { color: 'rgba(148, 163, 184, 0.2)' }
          },
          y: {
            ticks: { color: '#64748b' },
            grid: { display: false }
          }
        }
      }
    });
  };

  const renderKpis = () => {
    const kpis = DemoData.getKpis();
    const map = {
      totalRecords: kpis.totalRecords,
      totalQuantity: App.formatNumber(kpis.totalQuantity),
      activeEquipment: kpis.activeEquipment,
      alerts: kpis.alerts
    };

    Object.keys(map).forEach((key) => {
      const el = document.querySelector(`[data-kpi="${key}"]`);
      if (el) el.textContent = map[key];
    });
  };

  const renderChart = () => {
    const ctx = document.getElementById('dashboardLineChart');
    if (!ctx) return;

    const series = DemoData.getDailySeries(DemoData.getRecords(), 14);
    new Chart(ctx, {
      type: 'line',
      data: {
        labels: series.labels,
        datasets: [
          {
            label: 'Объем, шт',
            data: series.values,
            borderColor: '#0ea5e9',
            backgroundColor: 'rgba(14, 165, 233, 0.15)',
            tension: 0.4,
            fill: true,
            pointRadius: 3
          }
        ]
      },
      options: {
        responsive: true,
        plugins: {
          legend: { display: false }
        },
        scales: {
          y: {
            ticks: { color: '#64748b' }
          },
          x: {
            ticks: { color: '#64748b' }
          }
        }
      }
    });
  };

  const renderRecentTable = () => {
    const tbody = document.querySelector('#recentRecords tbody');
    if (!tbody) return;

    const records = DemoData.getRecentRecords(6);
    tbody.innerHTML = '';

    records.forEach((record) => {
      const row = document.createElement('tr');
      row.innerHTML = `
        <td>${record.id}</td>
        <td>${App.formatDate(record.date)}</td>
        <td>${record.equipmentName}</td>
        <td>${record.skuName}</td>
        <td>${App.formatNumber(record.quantity)}</td>
        <td>${record.status}</td>
      `;
      tbody.appendChild(row);
    });
  };

  document.addEventListener('DOMContentLoaded', () => {
    // Backend: заменить DemoData на реальные источники данных.
    renderKpis();
    renderChart();
    renderRecentTable();
    // Backend: заменить TimelineData на реальные данные простоев.
    renderTimelineChart(window.TimelineData || []);
  });
})();
