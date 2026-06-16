(() => {
  const filters = {
    periodDays: 30,
    equipmentId: '',
    skuId: '',
    category: '',
    search: ''
  };

  const elements = {
    period: document.getElementById('filterPeriod'),
    equipment: document.getElementById('filterEquipment'),
    sku: document.getElementById('filterSku'),
    search: document.getElementById('filterSearch'),
    activeFilters: document.getElementById('activeFilters'),
    resetFilters: document.getElementById('resetFilters')
  };

  let lineChart;
  let barChart;
  let doughnutChart;
  let table;

  const periodOptions = [
    { value: '7', label: '7 дней' },
    { value: '30', label: '30 дней' },
    { value: '90', label: '90 дней' },
    { value: 'all', label: 'Все время' }
  ];

  const buildSelectOptions = (select, items, placeholder) => {
    if (!select) return;
    select.innerHTML = '';

    const initial = document.createElement('option');
    initial.value = '';
    initial.textContent = placeholder;
    select.appendChild(initial);

    items.forEach((item) => {
      const option = document.createElement('option');
      option.value = item.value;
      option.textContent = item.label;
      select.appendChild(option);
    });
  };

  const initFilters = () => {
    buildSelectOptions(
      elements.period,
      periodOptions.map((item) => ({ value: item.value, label: item.label })),
      'Период'
    );
    if (elements.period) elements.period.value = String(filters.periodDays);

    const equipmentItems = DemoData.getEquipmentList().map((item) => ({
      value: item.id,
      label: item.name
    }));
    buildSelectOptions(elements.equipment, equipmentItems, 'Оборудование');

    const skuItems = DemoData.getSkuList().map((item) => ({
      value: item.id,
      label: item.name
    }));
    buildSelectOptions(elements.sku, skuItems, 'SKU');

    if (elements.search) {
      elements.search.addEventListener('input', (event) => {
        filters.search = event.target.value.trim();
        refresh();
      });
    }

    elements.period?.addEventListener('change', (event) => {
      const value = event.target.value;
      filters.periodDays = value === 'all' ? null : Number(value);
      refresh();
    });

    elements.equipment?.addEventListener('change', (event) => {
      filters.equipmentId = event.target.value;
      refresh();
    });

    elements.sku?.addEventListener('change', (event) => {
      filters.skuId = event.target.value;
      refresh();
    });

    elements.resetFilters?.addEventListener('click', () => {
      filters.periodDays = 30;
      filters.equipmentId = '';
      filters.skuId = '';
      filters.category = '';
      filters.search = '';
      if (elements.period) elements.period.value = String(filters.periodDays);
      if (elements.equipment) elements.equipment.value = '';
      if (elements.sku) elements.sku.value = '';
      if (elements.search) elements.search.value = '';
      refresh();
    });
  };

  const getFilteredRecords = () => DemoData.filterRecords(filters);

  const renderActiveFilters = () => {
    if (!elements.activeFilters) return;
    elements.activeFilters.innerHTML = '';

    const badges = [];

    if (filters.periodDays) {
      const label = periodOptions.find((item) => Number(item.value) === filters.periodDays)?.label;
      badges.push({ label: `Период: ${label}` });
    }

    if (filters.equipmentId) {
      badges.push({ label: `Оборудование: ${DemoData.getEquipmentName(filters.equipmentId)}` });
    }

    if (filters.skuId) {
      badges.push({ label: `SKU: ${DemoData.getSkuName(filters.skuId)}` });
    }

    if (filters.category) {
      badges.push({ label: `Категория: ${filters.category}` });
    }

    if (filters.search) {
      badges.push({ label: `Поиск: ${filters.search}` });
    }

    if (badges.length === 0) {
      elements.activeFilters.innerHTML = '<span class="text-muted small">Фильтры не заданы</span>';
      if (elements.resetFilters) elements.resetFilters.classList.add('d-none');
      return;
    }

    badges.forEach((badge) => {
      const span = document.createElement('span');
      span.className = 'badge rounded-pill badge-filter';
      span.textContent = badge.label;
      elements.activeFilters.appendChild(span);
    });
    if (elements.resetFilters) elements.resetFilters.classList.remove('d-none');
  };

  const renderCharts = (records) => {
    const lineCanvas = document.getElementById('reportsLineChart');
    const barCanvas = document.getElementById('reportsBarChart');
    const doughnutCanvas = document.getElementById('reportsDoughnutChart');

    if (lineCanvas) {
      const series = DemoData.getDailySeries(records, 14);
      if (!lineChart) {
        lineChart = new Chart(lineCanvas, {
          type: 'line',
          data: {
            labels: series.labels,
            datasets: [
              {
                label: 'Производство, шт',
                data: series.values,
                borderColor: '#22c55e',
                backgroundColor: 'rgba(34, 197, 94, 0.18)',
                tension: 0.35,
                fill: true
              }
            ]
          },
          options: {
            plugins: { legend: { display: false } },
            scales: {
              x: { ticks: { color: '#64748b' } },
              y: { ticks: { color: '#64748b' } }
            }
          }
        });
      } else {
        lineChart.data.labels = series.labels;
        lineChart.data.datasets[0].data = series.values;
        lineChart.update();
      }
    }

    if (barCanvas) {
      const breakdown = DemoData.getEquipmentBreakdown(records);
      if (!barChart) {
        barChart = new Chart(barCanvas, {
          type: 'bar',
          data: {
            labels: breakdown.labels,
            datasets: [
              {
                label: 'Объем по оборудованию',
                data: breakdown.values,
                backgroundColor: 'rgba(14, 165, 233, 0.6)'
              }
            ]
          },
          options: {
            plugins: { legend: { display: false } },
            onClick: (_event, activeElements) => {
              if (!activeElements.length) return;
              const label = barChart.data.labels[activeElements[0].index];
              const equipment = DemoData.getEquipmentList().find((item) => item.name === label);
              if (equipment) {
                filters.equipmentId = equipment.id;
                if (elements.equipment) elements.equipment.value = equipment.id;
                refresh();
              }
            },
            scales: {
              x: { ticks: { color: '#64748b' } },
              y: { ticks: { color: '#64748b' } }
            }
          }
        });
      } else {
        barChart.data.labels = breakdown.labels;
        barChart.data.datasets[0].data = breakdown.values;
        barChart.update();
      }
    }

    if (doughnutCanvas) {
      const breakdown = DemoData.getCategoryBreakdown(records);
      if (!doughnutChart) {
        doughnutChart = new Chart(doughnutCanvas, {
          type: 'doughnut',
          data: {
            labels: breakdown.labels,
            datasets: [
              {
                data: breakdown.values,
                backgroundColor: ['#38bdf8', '#f97316', '#22c55e', '#eab308']
              }
            ]
          },
          options: {
            plugins: { legend: { position: 'bottom' } },
            onClick: (_event, activeElements) => {
              if (!activeElements.length) return;
              const label = doughnutChart.data.labels[activeElements[0].index];
              filters.category = label;
              refresh();
            }
          }
        });
      } else {
        doughnutChart.data.labels = breakdown.labels;
        doughnutChart.data.datasets[0].data = breakdown.values;
        doughnutChart.update();
      }
    }
  };

  const renderTable = (records) => {
    const rows = records.map((record) => [
      record.id,
      App.formatDate(record.date),
      record.equipmentName,
      record.skuName,
      record.category,
      App.formatNumber(record.quantity),
      record.status,
      record.comment
    ]);

    if (!table) {
      table = $('#reportsTable').DataTable({
        data: rows,
        pageLength: 8,
        lengthChange: false,
        order: [[1, 'desc']],
        columns: [
          { title: 'ID' },
          { title: 'Дата' },
          { title: 'Оборудование' },
          { title: 'SKU' },
          { title: 'Категория' },
          { title: 'Кол-во' },
          { title: 'Статус' },
          { title: 'Комментарий' }
        ]
      });
      return;
    }

    table.clear();
    table.rows.add(rows);
    table.draw();
  };

  const refresh = () => {
    const records = getFilteredRecords();
    renderActiveFilters();
    renderCharts(records);
    renderTable(records);
  };

  document.addEventListener('DOMContentLoaded', () => {
    // Backend: заменить DemoData на реальные источники данных.
    initFilters();
    refresh();
  });
})();
