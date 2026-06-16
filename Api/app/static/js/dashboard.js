(() => {
  const App = window.App || {
    formatNumber: (value) => String(value),
    formatDate: (dateStr) => dateStr || ''
  };

  const DASHBOARD_ENDPOINT = '/api/dashboard-data';
  const DAY_MINUTES = 24 * 60;
  const FILTER_STORAGE_KEY = 'dashboardFilters';

  const FIELDS = {
    availableTime: 'available_time',
    calcTime: 'calc_time',
    factTime: 'fact_time',
    planProduction: 'plan_production',
    production: 'production',
    rejection: 'rejection',
    plannedDowntime: 'Плановые простои (факт)',
    unplannedDowntime: 'Внеплановые простои (факт)',
    totalDowntime: 'Всего простои (факт)',
    techDowntime: 'Технические простои',
    orgDowntime: 'Организационные простои',
    planDowntime: 'Плановые простои',
    changeover: 'Переналадка',
    otherDowntime: 'Другие причины'
  };

  const CATEGORY_CLASS = {
    'Технические простои': 'is-tech',
    'Организационные простои': 'is-org',
    'Плановые простои': 'is-plan',
    'Переналадка': 'is-change',
    'Другие причины': 'is-other'
  };

  const PLANNED_SET = new Set(['Плановые простои', 'Переналадка']);

  const COLORS = {
    orange: '#f97316',
    blue: '#3b82f6',
    green: '#22c55e',
    red: '#ef4444',
    purple: '#8b5cf6',
    gray: '#94a3b8'
  };


  const CATEGORY_COLORS = {
    'Технические простои': COLORS.red,
    'Организационные простои': COLORS.orange,
    'Плановые простои': COLORS.blue,
    'Переналадка': COLORS.purple,
    'Другие причины': COLORS.gray
  };

  const state = {
    oeeData: [],
    abcData: [],
    lines: [],
    periodOptions: [],
    selectedLineId: null,
    selectedPeriod: 'month',
    appliedPeriod: 'month',
    customRange: { start: null, end: null },
    appliedCustomRange: { start: null, end: null }
  };

  const charts = {
    time: null,
    oeeDonut: null,
    oeeTrend: null,
    downtime: null,
    planFact: null
  };

  let activeTimeMetric = 'available';
  let activeOeeMetric = 'A';
  let timelineTooltip = null;

  function ensureTimelineTooltip() {
    if (timelineTooltip) return timelineTooltip;
    const tooltip = document.createElement('div');
    tooltip.className = 'timeline-tooltip';
    document.body.appendChild(tooltip);
    timelineTooltip = tooltip;
    return tooltip;
  }

  function positionTimelineTooltip(tooltip, event) {
    const padding = 12;
    const rect = tooltip.getBoundingClientRect();
    let left = event.clientX - rect.width / 2;
    left = Math.max(8, Math.min(left, window.innerWidth - rect.width - 8));
    let top = event.clientY - rect.height - padding;
    if (top < 8) {
      top = event.clientY + padding;
    }
    tooltip.style.left = `${left}px`;
    tooltip.style.top = `${top}px`;
  }

  function showTimelineTooltip(event) {
    const target = event.currentTarget;
    if (!target) return;
    const tooltip = ensureTimelineTooltip();
    const category = target.dataset.category || 'Простой';
    const startLabel = target.dataset.start || '';
    const endLabel = target.dataset.end || '';
    const duration = target.dataset.duration || '';
    const info = target.dataset.info || '';
    let text = `${category}\n${startLabel}–${endLabel} (${duration} мин)`;
    if (info) {
      text += `\n${info}`;
    }
    tooltip.textContent = text;
    tooltip.classList.add('is-visible');
    positionTimelineTooltip(tooltip, event);
  }

  function moveTimelineTooltip(event) {
    if (!timelineTooltip || !timelineTooltip.classList.contains('is-visible')) return;
    positionTimelineTooltip(timelineTooltip, event);
  }

  function hideTimelineTooltip() {
    if (!timelineTooltip) return;
    timelineTooltip.classList.remove('is-visible');
  }


  function parseDate(dateStr) {
    if (!dateStr) return null;
    const [year, month, day] = dateStr.split('-').map(Number);
    return new Date(year, month - 1, day);
  }

  function parseDateTime(dateStr) {
    if (!dateStr) return null;
    const value = new Date(dateStr);
    return Number.isNaN(value.getTime()) ? null : value;
  }

  function toDateKey(date) {
    if (!date) return '';
    const year = date.getFullYear();
    const month = String(date.getMonth() + 1).padStart(2, '0');
    const day = String(date.getDate()).padStart(2, '0');
    return `${year}-${month}-${day}`;
  }

  function startOfDay(date) {
    return new Date(date.getFullYear(), date.getMonth(), date.getDate());
  }

  function endOfDay(date) {
    return new Date(date.getFullYear(), date.getMonth(), date.getDate(), 23, 59, 59, 999);
  }

  function addDays(date, days) {
    const next = new Date(date);
    next.setDate(next.getDate() + days);
    return next;
  }

  function minutesBetween(start, end) {
    return (end - start) / 60000;
  }

  function formatMinutes(value) {
    if (!Number.isFinite(value)) return '0';
    return App.formatNumber(Math.round(value));
  }

  function formatPercent(value) {
    if (!Number.isFinite(value)) return '0';
    return `${Math.round(value)}%`;
  }

  function formatTimeFromMinutes(minutes) {
    const total = Math.max(0, Math.round(minutes));
    const hours = String(Math.floor(total / 60)).padStart(2, '0');
    const mins = String(total % 60).padStart(2, '0');
    return `${hours}:${mins}`;
  }

  function normalizeRange(start, end) {
    const normalizedStart = start || end;
    const normalizedEnd = end || start;
    if (!normalizedStart || !normalizedEnd) return { start: null, end: null };
    if (normalizedStart > normalizedEnd) {
      return { start: normalizedEnd, end: normalizedStart };
    }
    return { start: normalizedStart, end: normalizedEnd };
  }

  function getPeriodOptionRange(value) {
    const option = state.periodOptions.find((item) => item.value === value);
    if (!option) {
      const fallback = state.periodOptions[0];
      return fallback ? { start: fallback.start, end: fallback.end } : { start: null, end: null };
    }
    return { start: option.start, end: option.end };
  }

  function getSelectedRange() {
    if (state.selectedPeriod === 'custom') {
      const range = normalizeRange(state.customRange.start, state.customRange.end);
      if (range.start && range.end) return range;
      return getPeriodOptionRange('custom');
    }
    return getPeriodOptionRange(state.selectedPeriod);
  }

  function getAppliedRange() {
    if (state.appliedPeriod === 'custom') {
      const range = normalizeRange(state.appliedCustomRange.start, state.appliedCustomRange.end);
      if (range.start && range.end) return range;
      return getPeriodOptionRange('custom');
    }
    return getPeriodOptionRange(state.appliedPeriod);
  }

  function parseStoredRange(range) {
    if (!range || typeof range !== 'object') {
      return { start: null, end: null };
    }
    return {
      start: parseDate(range.start),
      end: parseDate(range.end)
    };
  }

  function saveFiltersToStorage() {
    if (!window.localStorage) return;
    const payload = {
      selectedPeriod: state.selectedPeriod,
      appliedPeriod: state.appliedPeriod,
      selectedLineId: state.selectedLineId,
      customRange: {
        start: state.customRange.start ? toDateKey(state.customRange.start) : null,
        end: state.customRange.end ? toDateKey(state.customRange.end) : null
      },
      appliedCustomRange: {
        start: state.appliedCustomRange.start ? toDateKey(state.appliedCustomRange.start) : null,
        end: state.appliedCustomRange.end ? toDateKey(state.appliedCustomRange.end) : null
      }
    };
    localStorage.setItem(FILTER_STORAGE_KEY, JSON.stringify(payload));
  }

  function loadFiltersFromStorage() {
    if (!window.localStorage) return null;
    try {
      const raw = localStorage.getItem(FILTER_STORAGE_KEY);
      if (!raw) return null;
      const data = JSON.parse(raw);
      return {
        selectedPeriod: data.selectedPeriod,
        appliedPeriod: data.appliedPeriod,
        selectedLineId: Number.isFinite(Number(data.selectedLineId)) ? Number(data.selectedLineId) : null,
        customRange: parseStoredRange(data.customRange),
        appliedCustomRange: parseStoredRange(data.appliedCustomRange)
      };
    } catch (err) {
      return null;
    }
  }

  function filterOeeData() {
    const { start, end } = getAppliedRange();
    return state.oeeData.filter((row) => {
      if (state.selectedLineId !== null && row.line_id !== state.selectedLineId) return false;
      if (!start || !end) return true;
      const rowDate = parseDate(row.date);
      return rowDate && rowDate >= start && rowDate <= end;
    });
  }

  function filterAbcData() {
    const { start, end } = getAppliedRange();
    return state.abcData.filter((row) => {
      if (state.selectedLineId !== null && row.line_id !== state.selectedLineId) return false;
      if (!start || !end) return true;
      const rowStart = parseDateTime(row.start || row.equipment_failure_time);
      const rowEnd = parseDateTime(row.end || row.task_close_datetime);
      if (!rowStart || !rowEnd) return false;
      return rowEnd >= start && rowStart <= endOfDay(end);
    });
  }

  function buildSummaryByLine(rows) {
    const summary = new Map();
    rows.forEach((row) => {
      const lineId = row.line_id;
      if (lineId === null || lineId === undefined) return;
      if (!summary.has(lineId)) {
        summary.set(lineId, {
          line_id: lineId,
          line_name: row.line_name || `Линия ${lineId}`,
          available_time: 0,
          planned_downtime: 0,
          total_downtime: 0,
          production: 0,
          rejection: 0,
          max_productivity: 0,
          tech: 0,
          org: 0,
          plan: 0,
          changeover: 0,
          other: 0
        });
      }
      const item = summary.get(lineId);
      item.available_time += Number(row[FIELDS.availableTime] || 0);
      item.planned_downtime += Number(row[FIELDS.plannedDowntime] || 0);
      item.total_downtime += Number(row[FIELDS.totalDowntime] || 0);
      item.production += Number(row[FIELDS.production] || 0);
      item.rejection += Number(row[FIELDS.rejection] || 0);
      item.max_productivity = Math.max(item.max_productivity, Number(row.max_productivity || 0));
      item.tech += Number(row[FIELDS.techDowntime] || 0);
      item.org += Number(row[FIELDS.orgDowntime] || 0);
      item.plan += Number(row[FIELDS.planDowntime] || 0);
      item.changeover += Number(row[FIELDS.changeover] || 0);
      item.other += Number(row[FIELDS.otherDowntime] || 0);
    });
    return Array.from(summary.values());
  }

  function getSelectedSummary(rows) {
    const summaryList = buildSummaryByLine(rows);
    if (!summaryList.length) return null;
    return summaryList.find((item) => item.line_id === state.selectedLineId) || summaryList[0];
  }

  function updateKpis(rows) {
    const summary = getSelectedSummary(rows);
    const elements = document.querySelectorAll('[data-kpi]');
    elements.forEach((el) => {
      el.textContent = '—';
    });
    if (!summary) return;
    const available = summary.available_time;
    const planned = summary.planned_downtime;
    const totalDowntime = summary.total_downtime;
    const calcTime = Math.max(0, available - planned);
    const factTime = Math.max(0, available - totalDowntime);

    const plannedFallback = planned || rows.reduce((sum, row) => sum + Number(row[FIELDS.plannedDowntime] || 0), 0);
    const unplannedBase = summary.total_downtime - summary.planned_downtime;
    const unplannedFallback =
      unplannedBase > 0 ? unplannedBase : rows.reduce((sum, row) => sum + Number(row[FIELDS.unplannedDowntime] || 0), 0);

    setKpiValue('available_time', formatMinutes(available));
    setKpiValue('calc_time', formatMinutes(calcTime));
    setKpiValue('fact_time', formatMinutes(factTime));
    setKpiValue('planned_downtime', formatMinutes(plannedFallback));
    setKpiValue('unplanned_downtime', formatMinutes(unplannedFallback));
  }

  function setKpiValue(key, value) {
    const el = document.querySelector(`[data-kpi=\"${key}\"]`);
    if (el) el.textContent = value;
  }

  function buildDailySeries(rows, valueFn, start, end) {
    const map = new Map();
    rows.forEach((row) => {
      const dateKey = row.date;
      const value = valueFn(row);
      map.set(dateKey, (map.get(dateKey) || 0) + value);
    });

    const dates = [];
    if (start && end) {
      let cursor = startOfDay(start);
      const last = startOfDay(end);
      while (cursor <= last) {
        dates.push(new Date(cursor));
        cursor = addDays(cursor, 1);
      }
    } else {
      map.forEach((_, key) => {
        const date = parseDate(key);
        if (date) dates.push(date);
      });
      dates.sort((a, b) => a - b);
    }

    const labels = [];
    const values = [];
    dates.forEach((date) => {
      const key = toDateKey(date);
      labels.push(App.formatDate(key));
      values.push(Math.round(map.get(key) || 0));
    });

    return { labels, values };
  }

  function buildDailyAverage(rows, metricKey, start, end) {
    const sumMap = new Map();
    const countMap = new Map();
    rows.forEach((row) => {
      const dateKey = row.date;
      const value = Number(row[metricKey] || 0);
      sumMap.set(dateKey, (sumMap.get(dateKey) || 0) + value);
      countMap.set(dateKey, (countMap.get(dateKey) || 0) + 1);
    });

    const dates = [];
    if (start && end) {
      let cursor = startOfDay(start);
      const last = startOfDay(end);
      while (cursor <= last) {
        dates.push(new Date(cursor));
        cursor = addDays(cursor, 1);
      }
    } else {
      sumMap.forEach((_, key) => {
        const date = parseDate(key);
        if (date) dates.push(date);
      });
      dates.sort((a, b) => a - b);
    }

    const labels = [];
    const values = [];
    dates.forEach((date) => {
      const key = toDateKey(date);
      const sum = sumMap.get(key) || 0;
      const count = countMap.get(key) || 0;
      const avg = count ? (sum / count) * 100 : 0;
      labels.push(App.formatDate(key));
      values.push(Number(avg.toFixed(2)));
    });
    return { labels, values };
  }

  function buildDowntimeSeries(events, start, end, type) {
    if (!events.length) return { labels: [], values: [] };
    const map = new Map();
    const toKey = (date) => toDateKey(date);

    events.forEach((event) => {
      const startDt = parseDateTime(event.start || event.equipment_failure_time);
      const endDt = parseDateTime(event.end || event.task_close_datetime);
      if (!startDt || !endDt || endDt <= startDt) return;
      const category = event.category || event.equipment_failure_reason || 'Другие причины';
      const isPlanned = PLANNED_SET.has(category);
      if ((type === 'planned' && !isPlanned) || (type === 'unplanned' && isPlanned)) return;

      let cursor = new Date(startDt);
      while (cursor < endDt) {
        const dayStart = startOfDay(cursor);
        const dayEnd = addDays(dayStart, 1);
        const segmentStart = cursor;
        const segmentEnd = endDt < dayEnd ? endDt : dayEnd;
        const minutes = Math.max(0, minutesBetween(segmentStart, segmentEnd));
        const key = toKey(dayStart);
        map.set(key, (map.get(key) || 0) + minutes);
        cursor = segmentEnd;
      }
    });

    const labels = [];
    const values = [];
    let cursor = start ? startOfDay(start) : null;
    const last = end ? startOfDay(end) : null;
    if (cursor && last) {
      while (cursor <= last) {
        const key = toKey(cursor);
        labels.push(App.formatDate(key));
        values.push(Math.round(map.get(key) || 0));
        cursor = addDays(cursor, 1);
      }
    }

    return { labels, values };
  }

  function updateTimeChart(rows, events) {
    if (!charts.time) return;
    const { start, end } = getAppliedRange();
    let series;
    let color = COLORS.blue;
    if (activeTimeMetric === 'available') {
      series = buildDailySeries(rows, (row) => Number(row[FIELDS.availableTime] || 0), start, end);
    } else if (activeTimeMetric === 'calc') {
      color = COLORS.orange;
      series = buildDailySeries(
        rows,
        (row) => {
          const value = row[FIELDS.calcTime];
          if (Number.isFinite(value)) return Number(value);
          const available = Number(row[FIELDS.availableTime] || 0);
          const planned = Number(row[FIELDS.plannedDowntime] || 0);
          return available - planned;
        },
        start,
        end
      );
    } else if (activeTimeMetric === 'fact') {
      color = COLORS.green;
      series = buildDailySeries(
        rows,
        (row) => {
          const value = row[FIELDS.factTime];
          if (Number.isFinite(value)) return Number(value);
          const available = Number(row[FIELDS.availableTime] || 0);
          const planned = Number(row[FIELDS.plannedDowntime] || 0);
          const unplanned = Number(row[FIELDS.unplannedDowntime] || 0);
          return available - planned - unplanned;
        },
        start,
        end
      );
    } else if (activeTimeMetric === 'planned') {
      color = COLORS.blue;
      if (events.length) {
        series = buildDowntimeSeries(events, start, end, 'planned');
      } else {
        series = buildDailySeries(rows, (row) => Number(row[FIELDS.plannedDowntime] || 0), start, end);
      }
    } else {
      color = COLORS.red;
      if (events.length) {
        series = buildDowntimeSeries(events, start, end, 'unplanned');
      } else {
        series = buildDailySeries(rows, (row) => Number(row[FIELDS.unplannedDowntime] || 0), start, end);
      }
    }

    charts.time.data.labels = series.labels;
    charts.time.data.datasets[0].data = series.values;
    charts.time.data.datasets[0].backgroundColor = color;
    charts.time.update();
    toggleEmpty('time', !series.values.length || series.values.every((v) => v === 0));
  }

  function updateOeeDonut(rows) {
    if (!charts.oeeDonut) return;
    const summary = getSelectedSummary(rows);
    const centerValue = document.querySelector('[data-oee-value]');
    const metricEls = document.querySelectorAll('[data-oee-metric]');
    if (!summary) {
      charts.oeeDonut.data.datasets.forEach((dataset) => {
        dataset.data = [0, 100];
      });
      charts.oeeDonut.update();
      if (centerValue) centerValue.textContent = '—';
      metricEls.forEach((el) => {
        el.textContent = '—';
      });
      return;
    }

    const available = summary.available_time;
    const planned = summary.planned_downtime;
    const totalDowntime = summary.total_downtime;
    const calcTime = Math.max(0, available - planned);
    const factTime = Math.max(0, available - totalDowntime);
    const availability = calcTime > 0 ? (factTime / calcTime) * 100 : 0;

    const maxProductivity = summary.max_productivity;
    const performance =
      factTime > 0 && maxProductivity > 0 ? (summary.production / ((factTime / 60) * maxProductivity)) * 100 : 0;
    const quality = summary.production > 0 ? ((summary.production - summary.rejection) / summary.production) * 100 : 0;
    const oee = (availability / 100) * (performance / 100) * (quality / 100) * 100;
    const oeeClamped = Math.max(0, Math.min(oee, 100));

    const values = [
      Math.max(0, Math.min(availability, 100)),
      Math.max(0, Math.min(performance, 100)),
      Math.max(0, Math.min(quality, 100))
    ];

    charts.oeeDonut.data.datasets[0].data = [values[0], 100 - values[0]];
    charts.oeeDonut.data.datasets[1].data = [values[1], 100 - values[1]];
    charts.oeeDonut.data.datasets[2].data = [values[2], 100 - values[2]];
    charts.oeeDonut.update();

    if (centerValue) centerValue.textContent = formatPercent(oeeClamped);
    const metricMap = {
      A: availability,
      P: performance,
      Q: quality
    };
    metricEls.forEach((el) => {
      const key = el.dataset.oeeMetric;
      const value = metricMap[key] ?? 0;
      el.textContent = formatPercent(value);
    });
  }

  function updateDowntimeCategories(rows) {
    if (!charts.downtime) return;
    const summary = getSelectedSummary(rows);
    if (!summary) {
      charts.downtime.data.labels = [];
      charts.downtime.data.datasets[0].data = [];
      charts.downtime.update();
      toggleEmpty('downtime-categories', true);
      return;
    }

    const items = [
      { label: 'Технические простои', value: summary.tech },
      { label: 'Организационные простои', value: summary.org },
      { label: 'Плановые простои', value: summary.plan },
      { label: 'Переналадка', value: summary.changeover },
      { label: 'Другие причины', value: summary.other }
    ].sort((a, b) => b.value - a.value);

    charts.downtime.data.labels = items.map((item) => item.label);
    charts.downtime.data.datasets[0].data = items.map((item) => Math.round(item.value));
    charts.downtime.data.datasets[0].backgroundColor = items.map(
      (item) => CATEGORY_COLORS[item.label] || COLORS.gray
    );
    charts.downtime.update();
    toggleEmpty('downtime-categories', items.every((item) => item.value === 0));
  }

  function updateOeeTrend(rows) {
    if (!charts.oeeTrend) return;
    const { start, end } = getAppliedRange();
    const series = buildDailyAverage(rows, activeOeeMetric, start, end);
    const colorMap = {
      A: COLORS.orange,
      P: COLORS.blue,
      Q: COLORS.green
    };
    const lineColor = colorMap[activeOeeMetric] || COLORS.green;
    charts.oeeTrend.data.labels = series.labels;
    charts.oeeTrend.data.datasets[0].data = series.values;
    charts.oeeTrend.data.datasets[0].borderColor = lineColor;
    charts.oeeTrend.data.datasets[0].backgroundColor = `${lineColor}22`;
    charts.oeeTrend.update();
    toggleEmpty('oee-trend', !series.values.length || series.values.every((v) => v === 0));
  }

  function buildPlanFact(rows) {
    const map = new Map();
    rows.forEach((row) => {
      const dateKey = row.date;
      const plan = Number(row[FIELDS.planProduction] || 0);
      const fact = Number(row[FIELDS.production] || 0);
      if (!map.has(dateKey)) {
        map.set(dateKey, { plan: 0, fact: 0 });
      }
      const item = map.get(dateKey);
      item.plan += plan;
      item.fact += fact;
    });

    const entries = Array.from(map.entries())
      .map(([date, values]) => ({ date, ...values }))
      .sort((a, b) => parseDate(a.date) - parseDate(b.date));

    return entries;
  }

  function updatePlanFact(rows) {
    const entries = buildPlanFact(rows);
    const listBody = document.getElementById('planFactListBody');
    if (listBody) {
      listBody.innerHTML = '';
      if (!entries.length) {
        const empty = document.createElement('div');
        empty.className = 'plan-fact-list__empty';
        empty.textContent = 'Нет данных по плану и факту.';
        listBody.appendChild(empty);
      } else {
        entries.forEach((item) => {
          const diff = item.fact - item.plan;
          const percent = item.plan > 0 ? (diff / item.plan) * 100 : 0;
          const row = document.createElement('div');
          row.className = 'plan-fact-list__row';
          row.setAttribute('role', 'listitem');
          row.innerHTML = `
            <div class="plan-fact-list__cell">${App.formatDate(item.date)}</div>
            <div class="plan-fact-list__cell text-end">${App.formatNumber(Math.round(item.plan))}</div>
            <div class="plan-fact-list__cell text-end">${App.formatNumber(Math.round(item.fact))}</div>
            <div class="plan-fact-list__cell text-end">${App.formatNumber(Math.round(diff))}</div>
            <div class="plan-fact-list__cell text-end">${percent.toFixed(1)}%</div>
          `;
          listBody.appendChild(row);
        });
      }
    }

    if (charts.planFact) {
      charts.planFact.data.labels = entries.map((item) => App.formatDate(item.date));
      charts.planFact.data.datasets[0].data = entries.map((item) => Math.round(item.plan));
      charts.planFact.data.datasets[1].data = entries.map((item) => Math.round(item.fact));
      charts.planFact.update();
      toggleEmpty('plan-fact', entries.length === 0);
    }
  }

  function mergeLongEvents(events) {
    const byCategory = new Map();
    events.forEach((event) => {
      const category = event.category || event.equipment_failure_reason || 'Другие причины';
      if (!byCategory.has(category)) byCategory.set(category, []);
      byCategory.get(category).push(event);
    });

    const result = [];
    byCategory.forEach((group, category) => {
      const sorted = group
        .map((event) => ({
          ...event,
          startDt: parseDateTime(event.start || event.equipment_failure_time),
          endDt: parseDateTime(event.end || event.task_close_datetime)
        }))
        .filter((event) => event.startDt && event.endDt && event.endDt > event.startDt)
        .sort((a, b) => a.startDt - b.startDt);

      if (!sorted.length) return;
      let buffer = [sorted[0]];
      for (let i = 1; i < sorted.length; i += 1) {
        const prev = buffer[buffer.length - 1];
        const next = sorted[i];
        const gap = minutesBetween(prev.endDt, next.startDt);
        if (gap <= 60) {
          buffer.push(next);
        } else {
          result.push(...finalizeBuffer(buffer, category));
          buffer = [next];
        }
      }
      result.push(...finalizeBuffer(buffer, category));
    });
    return result;
  }

  function finalizeBuffer(buffer, category) {
    if (!buffer.length) return [];
    const startDt = buffer[0].startDt;
    const endDt = buffer[buffer.length - 1].endDt;
    const duration = minutesBetween(startDt, endDt);
    if (duration >= DAY_MINUTES) {
      return [
        {
          ...buffer[0],
          start: startDt.toISOString(),
          end: endDt.toISOString(),
          category
        }
      ];
    }
    return buffer.map((event) => ({
      ...event,
      category
    }));
  }

  function buildTimelineIntervals(events) {
    const intervals = new Map();
    const mergedEvents = mergeLongEvents(events);

    mergedEvents.forEach((event) => {
      const startDt = parseDateTime(event.start || event.equipment_failure_time);
      const endDt = parseDateTime(event.end || event.task_close_datetime);
      if (!startDt || !endDt || endDt <= startDt) return;
      let cursor = new Date(startDt);
      while (cursor < endDt) {
        const dayStart = startOfDay(cursor);
        const dayEnd = addDays(dayStart, 1);
        const segmentStart = cursor;
        const segmentEnd = endDt < dayEnd ? endDt : dayEnd;
        const startMin = minutesBetween(dayStart, segmentStart);
        const endMin = minutesBetween(dayStart, segmentEnd);
        const key = toDateKey(dayStart);
        if (!intervals.has(key)) intervals.set(key, []);
        intervals.get(key).push({
          start: Math.max(0, startMin),
          end: Math.min(DAY_MINUTES, endMin),
          category: event.category || event.equipment_failure_reason || 'Другие причины',
          info: event.equipment_failure_info || event.equipment_failure_reason || ''
        });
        cursor = segmentEnd;
      }
    });
    return intervals;
  }

  function buildTimelineSegments(intervals) {
    let segments = [{ start: 0, end: DAY_MINUTES, category: 'Работа', className: 'is-work' }];
    intervals
      .filter((segment) => segment.end > segment.start)
      .sort((a, b) => a.start - b.start)
      .forEach((interval) => {
        const updated = [];
        segments.forEach((segment) => {
          if (segment.category !== 'Работа') {
            updated.push(segment);
            return;
          }
          if (interval.end <= segment.start || interval.start >= segment.end) {
            updated.push(segment);
            return;
          }
          if (interval.start > segment.start) {
            updated.push({
              start: segment.start,
              end: interval.start,
              category: 'Работа',
              className: 'is-work'
            });
          }
          updated.push({
            start: Math.max(segment.start, interval.start),
            end: Math.min(segment.end, interval.end),
            category: interval.category,
            info: interval.info,
            className: CATEGORY_CLASS[interval.category] || 'is-other'
          });
          if (interval.end < segment.end) {
            updated.push({
              start: interval.end,
              end: segment.end,
              category: 'Работа',
              className: 'is-work'
            });
          }
        });
        segments = updated;
      });
    return segments;
  }

  function updateTimeline(events) {
    const container = document.getElementById('timelineBody');
    if (!container) return;
    container.innerHTML = '';
    const { start, end } = getAppliedRange();
    const startDate = start || (events.length ? parseDate(events[0].date) : null);
    const endDate = end || startDate;
    if (!startDate || !endDate) {
      toggleEmpty('timeline', true);
      return;
    }

    const intervalsByDate = buildTimelineIntervals(events);
    const timelineDates = [];
    let cursor = startOfDay(startDate);
    const last = startOfDay(endDate);
    while (cursor <= last) {
      timelineDates.push(new Date(cursor));
      cursor = addDays(cursor, 1);
    }

    timelineDates.forEach((date) => {
      const key = toDateKey(date);
      const intervals = intervalsByDate.get(key) || [];
      const segments = buildTimelineSegments(intervals);
      const row = document.createElement('div');
      row.className = 'timeline-row';
      row.innerHTML = `
        <div class="timeline-date">${App.formatDate(key)}</div>
        <div class="timeline-track"></div>
      `;
      const track = row.querySelector('.timeline-track');
      segments.forEach((segment) => {
        const width = ((segment.end - segment.start) / DAY_MINUTES) * 100;
        if (width <= 0) return;
        const segmentEl = document.createElement('div');
        segmentEl.className = `timeline-segment ${segment.className}`;
        segmentEl.style.left = `${(segment.start / DAY_MINUTES) * 100}%`;
        segmentEl.style.width = `${width}%`;
        if (segment.category !== 'Работа') {
          const duration = Math.round(segment.end - segment.start);
          const startLabel = formatTimeFromMinutes(segment.start);
          const endLabel = formatTimeFromMinutes(segment.end);
          segmentEl.dataset.category = segment.category;
          segmentEl.dataset.start = startLabel;
          segmentEl.dataset.end = endLabel;
          segmentEl.dataset.duration = String(duration);
          if (segment.info) {
            segmentEl.dataset.info = segment.info;
          }
          segmentEl.addEventListener('mouseenter', showTimelineTooltip);
          segmentEl.addEventListener('mousemove', moveTimelineTooltip);
          segmentEl.addEventListener('mouseleave', hideTimelineTooltip);
        }
        track.appendChild(segmentEl);
      });
      container.appendChild(row);
    });

    toggleEmpty('timeline', events.length === 0);
  }

  function toggleEmpty(key, visible) {
    const el = document.querySelector(`[data-empty="${key}"]`);
    if (!el) return;
    el.classList.toggle('is-visible', !!visible);
  }


  function initCharts() {
    if (!window.Chart) return;
    Chart.defaults.font.family = '"Inter", "Segoe UI", sans-serif';
    Chart.defaults.color = '#475569';

    const timeCtx = document.getElementById('timeMetricsChart');
    if (timeCtx) {
      charts.time = new Chart(timeCtx, {
        type: 'bar',
        data: {
          labels: [],
          datasets: [
            {
              label: 'Минуты',
              data: [],
              backgroundColor: COLORS.blue
            }
          ]
        },
        options: {
          maintainAspectRatio: false,
          interaction: { mode: 'index', intersect: false },
          plugins: {
            legend: { display: false },
            tooltip: { callbacks: { label: (ctx) => `${ctx.parsed.y} мин` } }
          },
          scales: {
            x: { grid: { display: false } },
            y: { beginAtZero: true }
          }
        }
      });
    }

    const donutCtx = document.getElementById('oeeDonutChart');
    if (donutCtx) {
      charts.oeeDonut = new Chart(donutCtx, {
        type: 'doughnut',
        data: {
          labels: ['Value', 'Rest'],
          datasets: [
            {
              data: [0, 100],
              backgroundColor: [COLORS.orange, 'rgba(148, 163, 184, 0.2)'],
              borderWidth: 0
            },
            {
              data: [0, 100],
              backgroundColor: [COLORS.blue, 'rgba(148, 163, 184, 0.2)'],
              borderWidth: 0
            },
            {
              data: [0, 100],
              backgroundColor: [COLORS.green, 'rgba(148, 163, 184, 0.2)'],
              borderWidth: 0
            }
          ]
        },
        options: {
          maintainAspectRatio: false,
          cutout: '55%',
          plugins: {
            legend: { display: false },
            tooltip: { enabled: false }
          }
        }
      });
    }

    const downtimeCtx = document.getElementById('downtimeCategoriesChart');
    if (downtimeCtx) {
      charts.downtime = new Chart(downtimeCtx, {
        type: 'bar',
        data: {
          labels: [],
          datasets: [
            {
              label: 'Минуты',
              data: [],
              backgroundColor: [COLORS.red, COLORS.orange, COLORS.blue, COLORS.purple, COLORS.gray]
            }
          ]
        },
        options: {
          maintainAspectRatio: false,
          interaction: { mode: 'index', intersect: false },
          indexAxis: 'y',
          plugins: { legend: { display: false } },
          scales: {
            x: { beginAtZero: true },
            y: { grid: { display: false } }
          }
        }
      });
    }

    const trendCtx = document.getElementById('oeeTrendChart');
    if (trendCtx) {
      charts.oeeTrend = new Chart(trendCtx, {
        type: 'line',
        data: {
          labels: [],
          datasets: [
            {
              label: 'Процент',
              data: [],
              borderColor: COLORS.green,
              backgroundColor: 'rgba(34, 197, 94, 0.15)',
              tension: 0.25,
              fill: true,
              pointRadius: 3
            }
          ]
        },
        options: {
          maintainAspectRatio: false,
          interaction: { mode: 'index', intersect: false },
          plugins: {
            legend: { display: false },
            tooltip: { callbacks: { label: (ctx) => `${ctx.parsed.y}%` } }
          },
          scales: {
            x: { grid: { display: false } },
            y: { beginAtZero: true, max: 100 }
          }
        }
      });
    }

    const planFactCtx = document.getElementById('planFactChart');
    if (planFactCtx) {
      charts.planFact = new Chart(planFactCtx, {
        type: 'line',
        data: {
          labels: [],
          datasets: [
            {
              label: 'План',
              data: [],
              borderColor: COLORS.blue,
              backgroundColor: 'rgba(59, 130, 246, 0.2)',
              tension: 0.25,
              fill: false,
              pointRadius: 3
            },
            {
              label: 'Факт',
              data: [],
              borderColor: COLORS.green,
              backgroundColor: 'rgba(34, 197, 94, 0.2)',
              tension: 0.25,
              fill: false,
              pointRadius: 3
            }
          ]
        },
        options: {
          maintainAspectRatio: false,
          interaction: { mode: 'index', intersect: false },
          plugins: { legend: { position: 'top' } },
          scales: {
            x: { grid: { display: false } },
            y: { beginAtZero: true }
          }
        }
      });
    }
  }

  function updateDashboard() {
    const filteredOee = filterOeeData();
    const filteredAbc = filterAbcData();
    updateKpis(filteredOee);
    updateTimeChart(filteredOee, filteredAbc);
    updateOeeDonut(filteredOee);
    updateDowntimeCategories(filteredOee);
    updateOeeTrend(filteredOee);
    updatePlanFact(filteredOee);
    updateTimeline(filteredAbc);
  }

  let equalHeightObserver = null;

  function syncEqualHeightCards() {
    const oeeCard = document.querySelector('[data-equal-height="oee"]');
    const downtimeCard = document.querySelector('[data-equal-height="downtime"]');
    if (!oeeCard || !downtimeCard) return;
    if (window.innerWidth < 1200) {
      downtimeCard.style.height = '';
      return;
    }
    const height = oeeCard.getBoundingClientRect().height;
    downtimeCard.style.height = height ? `${height}px` : '';
  }

  function initEqualHeightCards() {
    syncEqualHeightCards();
    if (!equalHeightObserver && window.ResizeObserver) {
      const oeeCard = document.querySelector('[data-equal-height="oee"]');
      if (oeeCard) {
        equalHeightObserver = new ResizeObserver(syncEqualHeightCards);
        equalHeightObserver.observe(oeeCard);
      }
    }
    window.addEventListener('resize', syncEqualHeightCards);
  }

  async function fetchDataForPeriod(periodValue, customRange = null) {
    const value = periodValue || state.selectedPeriod;
    let range;
    if (value === 'custom') {
      const normalized = normalizeRange(
        customRange?.start ?? state.customRange.start,
        customRange?.end ?? state.customRange.end
      );
      range = normalized.start && normalized.end ? normalized : getPeriodOptionRange('custom');
    } else {
      range = getPeriodOptionRange(value);
    }
    const { start, end } = range;
    const params = new URLSearchParams();
    if (start) params.set('start', toDateKey(start));
    if (end) params.set('end', toDateKey(end));
    const url = params.toString() ? `${DASHBOARD_ENDPOINT}?${params.toString()}` : DASHBOARD_ENDPOINT;

    const applyState = () => {
      state.appliedPeriod = value === 'custom' ? 'custom' : value;
      if (state.appliedPeriod === 'custom') {
        state.appliedCustomRange = { start, end };
        state.customRange = { start, end };
      }
    };

    try {
      const response = await fetch(url, { cache: 'no-store' });
      const data = await response.json();
      applyState();
      prepareData(data);
      setupFilters();
      updateDashboard();
      saveFiltersToStorage();
    } catch (err) {
      applyState();
      prepareData({ oeeData: [], abcData: [] });
      setupFilters();
      updateDashboard();
      saveFiltersToStorage();
    }
  }

  function setupFilters() {
    const periodSelect = document.getElementById('filterPeriod');
    const lineSelect = document.getElementById('filterEquipment');
    const applyButton = document.getElementById('applyFilters');
    const startInput = document.getElementById('filterStartDate');
    const endInput = document.getElementById('filterEndDate');

    if (periodSelect) {
      periodSelect.innerHTML = '';
      state.periodOptions.forEach((item) => {
        const option = document.createElement('option');
        option.value = item.value;
        option.textContent = item.label;
        periodSelect.appendChild(option);
      });
      if (!state.periodOptions.some((option) => option.value === state.selectedPeriod)) {
        state.selectedPeriod = state.periodOptions[0]?.value || 'month';
      }
      periodSelect.value = state.selectedPeriod;
      if (!periodSelect.dataset.bound) {
        periodSelect.addEventListener('change', () => {
          state.selectedPeriod = periodSelect.value;
          if (periodSelect.value === 'custom') {
            const range = getSelectedRange();
            if (!state.customRange.start && !state.customRange.end) {
              state.customRange = { start: range.start, end: range.end };
            }
            setDateInputs(startInput, endInput, range.start, range.end);
          } else {
            const range = getPeriodOptionRange(periodSelect.value);
            setDateInputs(startInput, endInput, range.start, range.end);
          }
          saveFiltersToStorage();
        });
        periodSelect.dataset.bound = 'true';
      }
    }

    if (lineSelect) {
      lineSelect.innerHTML = '';
      if (!state.lines.length) {
        const option = document.createElement('option');
        option.value = '';
        option.textContent = 'Нет данных';
        lineSelect.appendChild(option);
        lineSelect.disabled = true;
      } else {
        lineSelect.disabled = false;
        state.lines.forEach((line) => {
          const option = document.createElement('option');
          option.value = String(line.id);
          option.textContent = line.name;
          lineSelect.appendChild(option);
        });
        if (state.selectedLineId !== null) {
          lineSelect.value = String(state.selectedLineId);
        }
        if (!lineSelect.dataset.bound) {
          lineSelect.addEventListener('change', () => {
            state.selectedLineId = Number(lineSelect.value);
            updateDashboard();
            saveFiltersToStorage();
          });
          lineSelect.dataset.bound = 'true';
        }
      }
    }

    if (applyButton && !applyButton.dataset.bound) {
      applyButton.addEventListener('click', () => {
        if (periodSelect && periodSelect.value === 'custom') {
          const startDate = startInput?.value ? parseDate(startInput.value) : null;
          const endDate = endInput?.value ? parseDate(endInput.value) : null;
          const range = normalizeRange(startDate, endDate);
          if (range.start || range.end) {
            state.customRange = { start: range.start, end: range.end };
          }
          state.selectedPeriod = 'custom';
          fetchDataForPeriod('custom', range.start || range.end ? range : null);
          return;
        }
        fetchDataForPeriod(state.selectedPeriod);
      });
      applyButton.dataset.bound = 'true';
    }

    if (startInput && endInput) {
      const activeRange = getSelectedRange();
      if (!startInput.value && !endInput.value) {
        setDateInputs(startInput, endInput, activeRange.start, activeRange.end);
      }
      if (!startInput.dataset.bound) {
        startInput.addEventListener('change', () => {
          if (periodSelect) {
            periodSelect.value = 'custom';
            state.selectedPeriod = 'custom';
          }
          syncCustomRangeFromInputs(startInput, endInput);
          saveFiltersToStorage();
        });
        startInput.dataset.bound = 'true';
      }
      if (!endInput.dataset.bound) {
        endInput.addEventListener('change', () => {
          if (periodSelect) {
            periodSelect.value = 'custom';
            state.selectedPeriod = 'custom';
          }
          syncCustomRangeFromInputs(startInput, endInput);
          saveFiltersToStorage();
        });
        endInput.dataset.bound = 'true';
      }
    }
  }

  function setDateInputs(startInput, endInput, start, end) {
    if (startInput) startInput.value = start ? toDateKey(start) : '';
    if (endInput) endInput.value = end ? toDateKey(end) : '';
  }

  function syncCustomRangeFromInputs(startInput, endInput) {
    const startDate = startInput?.value ? parseDate(startInput.value) : null;
    const endDate = endInput?.value ? parseDate(endInput.value) : null;
    state.customRange = { start: startDate, end: endDate };
  }

  function buildPeriodOptions(baseDate = new Date()) {
    const today = startOfDay(baseDate);
    const last7 = addDays(today, -6);
    const last30 = addDays(today, -29);
    const currentMonthStart = new Date(today.getFullYear(), today.getMonth(), 1);
    const prevMonthStart = new Date(today.getFullYear(), today.getMonth() - 1, 1);
    const prevMonthEnd = new Date(today.getFullYear(), today.getMonth(), 0);

    return [
      {
        value: 'month',
        label: 'Текущий месяц',
        start: currentMonthStart,
        end: today
      },
      {
        value: 'custom',
        label: 'Произвольный',
        start: currentMonthStart,
        end: today
      },
      {
        value: 'prev-month',
        label: 'Прошлый месяц',
        start: prevMonthStart,
        end: prevMonthEnd
      },
      {
        value: '7d',
        label: 'Последние 7 дней',
        start: last7,
        end: today
      },
      {
        value: '30d',
        label: 'Последние 30 дней',
        start: last30,
        end: today
      }
    ];
  }

  function initTabs() {
    document.querySelectorAll('[data-tabs="time"] button').forEach((button) => {
      button.addEventListener('click', () => {
        document.querySelectorAll('[data-tabs="time"] button').forEach((btn) => btn.classList.remove('active'));
        button.classList.add('active');
        activeTimeMetric = button.dataset.metric;
        updateDashboard();
      });
    });

    document.querySelectorAll('[data-tabs="oee"] button').forEach((button) => {
      button.addEventListener('click', () => {
        document.querySelectorAll('[data-tabs="oee"] button').forEach((btn) => btn.classList.remove('active'));
        button.classList.add('active');
        activeOeeMetric = button.dataset.metric;
        updateDashboard();
      });
    });
  }

  function prepareData(data) {
    state.oeeData = Array.isArray(data.oeeData) ? data.oeeData : [];
    state.abcData = Array.isArray(data.abcData) ? data.abcData : [];

    const lineMap = new Map();
    state.oeeData.forEach((row) => {
      if (row.line_id === null || row.line_id === undefined) return;
      if (!lineMap.has(row.line_id)) {
        lineMap.set(row.line_id, row.line_name || `Линия ${row.line_id}`);
      }
    });
    state.abcData.forEach((row) => {
      if (row.line_id === null || row.line_id === undefined) return;
      if (!lineMap.has(row.line_id)) {
        lineMap.set(row.line_id, row.line_name || `Линия ${row.line_id}`);
      }
    });
    state.lines = Array.from(lineMap.entries()).map(([id, name]) => ({ id, name }));
    state.lines.sort((a, b) => a.name.localeCompare(b.name, 'ru'));
    if (state.selectedLineId !== null) {
      const exists = state.lines.some((line) => line.id === state.selectedLineId);
      if (!exists) {
        state.selectedLineId = state.lines[0]?.id ?? null;
      }
    } else if (state.lines.length) {
      state.selectedLineId = state.lines[0].id;
    }
  }

  async function initDashboard() {
    state.periodOptions = buildPeriodOptions(new Date());
    const monthOption = state.periodOptions.find((option) => option.value === 'month');
    const defaultPeriod = monthOption ? monthOption.value : (state.periodOptions[0]?.value || 'month');
    const stored = loadFiltersFromStorage();

    state.selectedPeriod = stored?.selectedPeriod || defaultPeriod;
    state.appliedPeriod = stored?.appliedPeriod || state.selectedPeriod;
    state.selectedLineId = stored?.selectedLineId ?? null;
    state.customRange = stored?.customRange || { start: null, end: null };
    state.appliedCustomRange = stored?.appliedCustomRange || { start: null, end: null };

    if (!state.periodOptions.some((option) => option.value === state.selectedPeriod)) {
      state.selectedPeriod = defaultPeriod;
    }
    if (!state.periodOptions.some((option) => option.value === state.appliedPeriod)) {
      state.appliedPeriod = state.selectedPeriod;
    }
    if (state.selectedPeriod === 'custom' && !state.customRange.start && !state.customRange.end) {
      const fallback = getPeriodOptionRange('custom');
      state.customRange = { start: fallback.start, end: fallback.end };
    }
    if (state.appliedPeriod === 'custom' && !state.appliedCustomRange.start && !state.appliedCustomRange.end) {
      if (state.customRange.start && state.customRange.end) {
        state.appliedCustomRange = { start: state.customRange.start, end: state.customRange.end };
      } else {
        const fallback = getPeriodOptionRange('custom');
        state.appliedCustomRange = { start: fallback.start, end: fallback.end };
      }
    }

    initCharts();
    initTabs();
    setupFilters();
    const appliedRange = state.appliedPeriod === 'custom' ? state.appliedCustomRange : null;
    await fetchDataForPeriod(state.appliedPeriod, appliedRange);
    initEqualHeightCards();
  }

  document.addEventListener('DOMContentLoaded', initDashboard);
})();
