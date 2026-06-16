(() => {
  // === DEMO_DATA_START ===
  const seed = 73;
  const rng = (() => {
    let value = seed;
    return () => {
      value = (value * 9301 + 49297) % 233280;
      return value / 233280;
    };
  })();

  const equipmentList = [
    { id: 'EQ-101', name: 'Линия розлива #1' },
    { id: 'EQ-102', name: 'Линия розлива #2' },
    { id: 'EQ-203', name: 'Упаковочный модуль A' },
    { id: 'EQ-204', name: 'Упаковочный модуль B' },
    { id: 'EQ-305', name: 'Смеситель B-12' },
    { id: 'EQ-306', name: 'Смеситель C-05' }
  ];

  const skuList = [
    { id: 'SKU-1001', name: 'Сок яблочный 1л', category: 'Напитки' },
    { id: 'SKU-1002', name: 'Сок апельсиновый 1л', category: 'Напитки' },
    { id: 'SKU-2101', name: 'Чипсы классические 120г', category: 'Снэки' },
    { id: 'SKU-2102', name: 'Ореховый микс 80г', category: 'Снэки' },
    { id: 'SKU-3201', name: 'ПЭТ бутылка 1л', category: 'Упаковка' },
    { id: 'SKU-3202', name: 'Картонная коробка 12шт', category: 'Упаковка' },
    { id: 'SKU-4101', name: 'Концентрат яблочный', category: 'Сырье' },
    { id: 'SKU-4102', name: 'Концентрат апельсиновый', category: 'Сырье' }
  ];

  const categories = ['Напитки', 'Снэки', 'Упаковка', 'Сырье'];
  const comments = [
    'Плановый цикл',
    'Оперативная проверка',
    'Переналадка',
    'Контроль качества',
    'Смена оператора'
  ];

  const statusPool = [
    { id: 'OK', label: 'OK', weight: 0.7 },
    { id: 'WARNING', label: 'Предупреждение', weight: 0.2 },
    { id: 'ERROR', label: 'Сбой', weight: 0.1 }
  ];

  const pick = (list) => list[Math.floor(rng() * list.length)];
  const randInt = (min, max) => Math.floor(rng() * (max - min + 1)) + min;
  const formatIso = (date) => {
    const pad = (value) => value.toString().padStart(2, '0');
    return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
  };
  const weightedPick = () => {
    const roll = rng();
    let acc = 0;
    for (const item of statusPool) {
      acc += item.weight;
      if (roll <= acc) return item;
    }
    return statusPool[0];
  };

  const today = new Date();
  const records = Array.from({ length: 64 }, (_, index) => {
    const equipment = pick(equipmentList);
    const sku = pick(skuList);
    const date = new Date(today);
    date.setDate(today.getDate() - randInt(0, 90));
    const status = weightedPick();

    return {
      id: 1001 + index,
      date: formatIso(date),
      equipmentId: equipment.id,
      equipmentName: equipment.name,
      skuId: sku.id,
      skuName: sku.name,
      category: sku.category,
      quantity: randInt(20, 820),
      status: status.label,
      comment: pick(comments)
    };
  }).sort((a, b) => b.date.localeCompare(a.date));
  // === DEMO_DATA_END ===

  const equipmentMap = Object.fromEntries(equipmentList.map((item) => [item.id, item.name]));
  const skuMap = Object.fromEntries(skuList.map((item) => [item.id, item.name]));

  const parseDate = (dateStr) => {
    const [year, month, day] = dateStr.split('-').map(Number);
    return new Date(year, month - 1, day);
  };

  const isWithinDays = (dateStr, days) => {
    const target = parseDate(dateStr);
    const cutoff = new Date();
    cutoff.setDate(cutoff.getDate() - days + 1);
    cutoff.setHours(0, 0, 0, 0);
    return target >= cutoff;
  };

  const normalizeFilters = (filters = {}) => ({
    periodDays: filters.periodDays || null,
    equipmentId: filters.equipmentId || null,
    skuId: filters.skuId || null,
    category: filters.category || null,
    search: filters.search || ''
  });

  const matchesSearch = (record, search) => {
    const haystack = [
      record.id,
      record.equipmentName,
      record.skuName,
      record.category,
      record.comment
    ]
      .join(' ')
      .toLowerCase();
    return haystack.includes(search);
  };

  const groupSum = (items, key) => {
    const map = new Map();
    items.forEach((record) => {
      const label = record[key];
      const current = map.get(label) || 0;
      map.set(label, current + record.quantity);
    });
    return map;
  };

  const buildSeriesFromMap = (map) => {
    const entries = Array.from(map.entries()).sort((a, b) => b[1] - a[1]);
    return {
      labels: entries.map((item) => item[0]),
      values: entries.map((item) => item[1])
    };
  };

  const getDailySeries = (items, days) => {
    const labels = [];
    const values = [];
    const todayLocal = new Date();

    for (let i = days - 1; i >= 0; i -= 1) {
      const date = new Date(todayLocal);
      date.setDate(todayLocal.getDate() - i);
      const label = date.toLocaleDateString('ru-RU', { day: '2-digit', month: '2-digit' });
      labels.push(label);

      const total = items
        .filter((record) => record.date === formatIso(date))
        .reduce((sum, record) => sum + record.quantity, 0);
      values.push(total);
    }

    return { labels, values };
  };

  const filterRecords = (filters = {}) => {
    const normalized = normalizeFilters(filters);
    return records.filter((record) => {
      if (normalized.periodDays && !isWithinDays(record.date, normalized.periodDays)) {
        return false;
      }
      if (normalized.equipmentId && record.equipmentId !== normalized.equipmentId) {
        return false;
      }
      if (normalized.skuId && record.skuId !== normalized.skuId) {
        return false;
      }
      if (normalized.category && record.category !== normalized.category) {
        return false;
      }
      if (normalized.search && !matchesSearch(record, normalized.search.toLowerCase())) {
        return false;
      }
      return true;
    });
  };

  const getKpis = () => {
    const totalQuantity = records.reduce((sum, record) => sum + record.quantity, 0);
    const activeEquipment = new Set(
      records.filter((record) => isWithinDays(record.date, 7)).map((record) => record.equipmentId)
    );
    const alerts = records.filter((record) => record.status !== 'OK').length;

    return {
      totalRecords: records.length,
      totalQuantity,
      activeEquipment: activeEquipment.size,
      alerts
    };
  };

  const getRecentRecords = (limit = 8) => records.slice(0, limit);

  const getRecordById = (id) => records.find((record) => record.id === Number(id));

  const DemoData = {
    equipmentList,
    skuList,
    categories,
    records,
    getEquipmentList: () => [...equipmentList],
    getSkuList: () => [...skuList],
    getCategories: () => [...categories],
    getRecords: () => [...records],
    getRecordById,
    getRecentRecords,
    getKpis,
    filterRecords,
    getDailySeries,
    getEquipmentBreakdown: (items) => buildSeriesFromMap(groupSum(items, 'equipmentName')),
    getSkuBreakdown: (items) => buildSeriesFromMap(groupSum(items, 'skuName')),
    getCategoryBreakdown: (items) => buildSeriesFromMap(groupSum(items, 'category')),
    getEquipmentName: (id) => equipmentMap[id] || id,
    getSkuName: (id) => skuMap[id] || id
  };

  // Backend: заменить DemoData на реальные запросы API.
  window.DemoData = DemoData;
})();
