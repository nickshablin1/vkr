(() => {
  const tableElement = document.getElementById('dataTable');
  if (!tableElement) return;

  const tableTitle = document.getElementById('dataTableTitle');
  const tableTabs = Array.from(document.querySelectorAll('[data-table]'));
  const editorModalElement = document.getElementById('taskEditorModal');
  const editorModal = editorModalElement ? new bootstrap.Modal(editorModalElement) : null;
  const editorForm = document.getElementById('taskEditForm');
  const saveButton = document.getElementById('taskSaveBtn');
  const closeTaskButton = document.getElementById('taskCloseBtn');
  const closeTaskModalElement = document.getElementById('taskCloseModal');
  const closeTaskModal = closeTaskModalElement ? new bootstrap.Modal(closeTaskModalElement) : null;
  const closeTaskForm = document.getElementById('taskCloseForm');
  const closeTaskDatetime = document.getElementById('taskCloseDatetime');
  const closeTaskConfirm = document.getElementById('taskCloseConfirm');
  const createModalElement = document.getElementById('taskCreateModal');
  const createModal = createModalElement ? new bootstrap.Modal(createModalElement) : null;
  const createForm = document.getElementById('taskCreateForm');
  const createButton = document.getElementById('taskCreateBtn');
  const openCreateButton = document.getElementById('openCreateTask');
  const recordEditorModalElement = document.getElementById('recordEditorModal');
  const recordEditorModal = recordEditorModalElement ? new bootstrap.Modal(recordEditorModalElement) : null;
  const recordEditorForm = document.getElementById('recordEditForm');
  const recordEditorFields = document.getElementById('recordEditFields');
  const recordSaveButton = document.getElementById('recordSaveBtn');
  const recordEditTitle = document.getElementById('recordEditTitle');
  const recordCreateModalElement = document.getElementById('recordCreateModal');
  const recordCreateModal = recordCreateModalElement ? new bootstrap.Modal(recordCreateModalElement) : null;
  const recordCreateForm = document.getElementById('recordCreateForm');
  const recordCreateFields = document.getElementById('recordCreateFields');
  const recordCreateButton = document.getElementById('recordCreateBtn');
  const recordCreateTitle = document.getElementById('recordCreateTitle');
  const tableItemsByTable = {};
  const filterStateByTable = {};
  let activeTableId = 'tasks';
  let dataTable = null;
  let recordFormState = null;

  const referenceData = {
    lines: [],
    skus: [],
    users: [],
    reasons: [],
    statuses: [],
    shifts: [],
    sections: []
  };
  const activeReferenceData = {
    lines: [],
    skus: [],
    users: [],
    reasons: [],
    statuses: [],
    shifts: [],
    sections: []
  };
  let referencePromise = null;

  const fields = {
    uuid: document.getElementById('taskUuid'),
    created: document.getElementById('taskCreated'),
    start: document.getElementById('taskStart'),
    end: document.getElementById('taskEnd'),
    lineId: document.getElementById('taskLineId'),
    skuId: document.getElementById('taskSkuId'),
    supervisorId: document.getElementById('taskSupervisorId'),
    status: document.getElementById('taskStatus'),
    reason: document.getElementById('taskReason'),
    info: document.getElementById('taskInfo')
  };
  const createFields = {
    created: document.getElementById('createTaskDatetime'),
    failureTime: document.getElementById('createFailureTime'),
    lineId: document.getElementById('createLineId'),
    skuId: document.getElementById('createSkuId'),
    supervisorId: document.getElementById('createSupervisorId'),
    reason: document.getElementById('createReason'),
    info: document.getElementById('createInfo')
  };

  const formatValue = (value) => {
    if (value === null || value === undefined || value === '') return '—';
    return value;
  };

  const formatActive = (value) => {
    if (value === null || value === undefined || value === '') return '—';
    return value ? 'Активно' : 'Неактивно';
  };

  const pad = (value) => String(value).padStart(2, '0');

  const formatDateTime = (value) => {
    if (!value) return '—';
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return value;
    return `${pad(date.getDate())}.${pad(date.getMonth() + 1)}.${date.getFullYear()} ${pad(date.getHours())}:${pad(date.getMinutes())}`;
  };

  const formatDate = (value) => {
    if (!value) return '—';
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return value;
    return `${pad(date.getDate())}.${pad(date.getMonth() + 1)}.${date.getFullYear()}`;
  };

  const formatReleaseType = (value) => {
    if (value === null || value === undefined || value === '') return '—';
    const mapped = releaseTypeLabel(value);
    return mapped || value;
  };

  const toInputDateTime = (value) => {
    if (!value) return '';
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return '';
    return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
  };

  const toInputDate = (value) => {
    if (!value) return '';
    if (typeof value === 'string') {
      const match = value.match(/^(\\d{4}-\\d{2}-\\d{2})/);
      if (match) return match[1];
    }
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return '';
    return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
  };

  const toInputTime = (value) => {
    if (!value) return '';
    if (typeof value === 'string') {
      return value.slice(0, 5);
    }
    if (value instanceof Date) {
      return `${pad(value.getHours())}:${pad(value.getMinutes())}`;
    }
    return '';
  };

  const setFieldValue = (field, value) => {
    if (!field) return;
    field.value = value ?? '';
  };

  const normalizeText = (value) => (value ?? '').toString().trim();

  const getFilterState = (tableId) => {
    if (!filterStateByTable[tableId]) {
      filterStateByTable[tableId] = {};
    }
    return filterStateByTable[tableId];
  };

  const setFilterValue = (tableId, key, value) => {
    if (!key) return;
    const normalized = (value ?? '').toString().trim();
    const tableFilters = getFilterState(tableId);
    if (normalized) {
      tableFilters[key] = normalized;
    } else {
      delete tableFilters[key];
    }
  };

  const debounce = (fn, delay) => {
    let timer;
    return (...args) => {
      if (timer) {
        clearTimeout(timer);
      }
      timer = setTimeout(() => {
        fn(...args);
      }, delay);
    };
  };

  const lineOptionLabel = (line) => line.line_name || `ID ${line.id}`;
  const skuOptionLabel = (sku) => sku.name || `ID ${sku.id}`;
  const userOptionLabel = (user) => user.full_name || user.login || `ID ${user.id}`;
  const shiftOptionLabel = (shift) => shift.name || `ID ${shift.id}`;
  const sectionOptionLabel = (section) => section.section_name || `ID ${section.id}`;

  const releaseTypeOptions = [
    { value: 'production', label: 'Выпуск' },
    { value: 'rejection', label: 'Брак' }
  ];

  const releaseTypeLabel = (value) => {
    const found = releaseTypeOptions.find((option) => option.value === value);
    return found ? found.label : value;
  };

  const isActiveRecord = (item) => {
    if (!item || typeof item !== 'object') return false;
    if (Object.prototype.hasOwnProperty.call(item, 'is_active')) {
      return Boolean(item.is_active);
    }
    return true;
  };

  const resolveReferenceLabel = (list, id, labelFn) => {
    if (id === null || id === undefined || id === '') return null;
    const found = list.find((item) => String(item.id) === String(id));
    if (!found) return null;
    return labelFn ? labelFn(found) : String(found.id);
  };

  const lineLabelById = (id) => resolveReferenceLabel(referenceData.lines, id, lineOptionLabel);
  const skuLabelById = (id) => resolveReferenceLabel(referenceData.skus, id, skuOptionLabel);
  const userLabelById = (id) => resolveReferenceLabel(referenceData.users, id, userOptionLabel);
  const shiftLabelById = (id) => resolveReferenceLabel(referenceData.shifts, id, shiftOptionLabel);
  const sectionLabelById = (id) => resolveReferenceLabel(referenceData.sections, id, sectionOptionLabel);

  const editorFields = {
    product_release: [
      { key: 'sku_id', label: 'SKU', type: 'select', required: true, valueType: 'int', options: () => activeReferenceData.skus, optionLabel: skuOptionLabel, placeholder: 'Выберите SKU' },
      { key: 'line_id', label: 'Линия', type: 'select', required: true, valueType: 'int', options: () => activeReferenceData.lines, optionLabel: lineOptionLabel, placeholder: 'Выберите линию' },
      { key: 'supervisor_id', label: 'Супервизер', type: 'select', valueType: 'int', options: () => activeReferenceData.users, optionLabel: userOptionLabel, placeholder: 'Выберите супервизера', allowEmpty: true, allowClear: true },
      { key: 'quantity', label: 'Количество', type: 'number', required: true, valueType: 'float', step: 'any' },
      { key: 'shift', label: 'Смена', type: 'select', required: true, valueType: 'int', options: () => activeReferenceData.shifts, optionLabel: shiftOptionLabel, placeholder: 'Выберите смену' },
      {
        key: 'type',
        label: 'Тип',
        type: 'select',
        required: true,
        options: () => releaseTypeOptions,
        optionLabel: (option) => option.label,
        optionValue: (option) => option.value,
        placeholder: 'Выберите тип'
      },
      { key: 'created_at', label: 'Создано', type: 'datetime-local', readOnly: true, defaultValue: () => toInputDateTime(new Date()) },
      { key: 'release_date', label: 'Дата выпуска', type: 'date', allowClear: true }
    ],
    sessions: [
      { key: 'user_id', label: 'Пользователь', type: 'select', required: true, valueType: 'int', options: () => activeReferenceData.users, optionLabel: userOptionLabel, placeholder: 'Выберите пользователя' },
      { key: 'line_id', label: 'Линия', type: 'select', required: true, valueType: 'int', options: () => activeReferenceData.lines, optionLabel: lineOptionLabel, placeholder: 'Выберите линию' },
      { key: 'shift_id', label: 'Смена', type: 'select', required: true, valueType: 'int', options: () => activeReferenceData.shifts, optionLabel: shiftOptionLabel, placeholder: 'Выберите смену' },
      { key: 'created_at', label: 'Создано', type: 'datetime-local', readOnly: true, defaultValue: () => toInputDateTime(new Date()) },
      { key: 'is_active', label: 'Активна', type: 'boolean', required: true, defaultValue: true }
    ],
    product_sku: [
      { key: 'name', label: 'Название', type: 'text', required: true },
      { key: 'created_at', label: 'Создано', type: 'datetime-local', readOnly: true, defaultValue: () => toInputDateTime(new Date()) },
      { key: 'is_active', label: 'Активен', type: 'boolean', required: true, defaultValue: true },
      { key: 'line_id', label: 'Линия', type: 'select', required: true, valueType: 'int', options: () => activeReferenceData.lines, optionLabel: lineOptionLabel, placeholder: 'Выберите линию', affects: ['section_id'] },
      {
        key: 'section_id',
        label: 'Секция',
        type: 'select',
        required: true,
        valueType: 'int',
        options: (state) => {
          const lineId = state.values.line_id;
          if (lineId === null || lineId === undefined || lineId === '') return [];
          const lineKey = String(lineId);
          return activeReferenceData.sections.filter((section) => String(section.line_id) === lineKey);
        },
        optionLabel: sectionOptionLabel,
        placeholder: 'Выберите секцию'
      }
    ],
    shifts: [
      { key: 'name', label: 'Название', type: 'text', required: true },
      { key: 'starts_at', label: 'Начало', type: 'time', allowClear: true },
      { key: 'ends_at', label: 'Окончание', type: 'time', allowClear: true },
      { key: 'is_active', label: 'Активна', type: 'boolean', required: true, defaultValue: true }
    ],
    users: [
      { key: 'full_name', label: 'ФИО', type: 'text', required: true },
      { key: 'login', label: 'Логин', type: 'text', required: true },
      { key: 'password', label: 'Пароль', type: 'password', required: true, requiredOnEdit: false },
      { key: 'role', label: 'Роль', type: 'text', required: true },
      { key: 'is_active', label: 'Активен', type: 'boolean', required: true, defaultValue: true }
    ],
    lines: [
      { key: 'line_name', label: 'Название линии', type: 'text', required: true },
      { key: 'is_active', label: 'Активна', type: 'boolean', required: true, defaultValue: true }
    ],
    productivity: [
      { key: 'line_id', label: 'Линия', type: 'select', required: true, valueType: 'int', options: () => activeReferenceData.lines, optionLabel: lineOptionLabel, placeholder: 'Выберите линию' },
      { key: 'casting_productivity', label: 'Casting', type: 'number', valueType: 'int', allowClear: true },
      { key: 'molding_productivity', label: 'Molding', type: 'number', valueType: 'int', allowClear: true },
      { key: 'packing_productivity', label: 'Packing', type: 'number', valueType: 'int', allowClear: true },
      { key: 'multihead_productivity', label: 'Multihead', type: 'number', valueType: 'int', allowClear: true },
      { key: 'total_productivity', label: 'Total', type: 'number', valueType: 'int', allowClear: true },
      { key: 'is_active', label: 'Активна', type: 'boolean', required: true, defaultValue: true }
    ]
  };

  const tablesConfig = {
    tasks: {
      title: 'Таблица задач',
      endpoint: '/api/dashboard-downtimes',
      rowKey: 'UUID',
      onRowClick: (item) => fillEditor(item),
      editor: {
        type: 'task'
      },
      defaultOrder: { key: 'task_creation_datetime', dir: 'desc' },
      columns: [
        { title: 'UUID', key: 'UUID', filter: 'uuid', order: 'UUID', formatter: formatValue },
        { title: 'Создано', key: 'task_creation_datetime', filter: 'created', order: 'task_creation_datetime', formatter: formatDateTime },
        { title: 'Начало простоя', key: 'equipment_failure_time', filter: 'failure', order: 'equipment_failure_time', formatter: formatDateTime },
        { title: 'Закрыто', key: 'task_close_datetime', filter: 'closed', order: 'task_close_datetime', formatter: formatDateTime },
        { title: 'Причина', key: 'equipment_failure_reason', filter: 'reason', order: 'equipment_failure_reason', formatter: formatValue },
        { title: 'Описание', key: 'equipment_failure_info', filter: 'info', order: 'equipment_failure_info', formatter: formatValue },
        {
          title: 'Линия',
          key: 'line_name',
          filter: 'line',
          order: 'line_name',
          formatter: formatValue,
          value: (item) => item.line_name || null
        },
        {
          title: 'SKU',
          key: 'sku_name',
          filter: 'sku',
          order: 'sku_name',
          formatter: formatValue,
          value: (item) => item.sku_name || null
        },
        {
          title: 'Супервайзер',
          key: 'supervisor_name',
          filter: 'supervisor',
          order: 'supervisor_name',
          formatter: formatValue,
          value: (item) => item.supervisor_name || null
        },
        { title: 'Статус', key: 'status', filter: 'status', order: 'status', formatter: formatValue }
      ]
    },
    product_release: {
      title: 'Таблица выпусков продукта',
      endpoint: '/api/data-table/product_release',
      editor: {
        type: 'record',
        editTitle: 'Редактирование product_release',
        createTitle: 'Новая запись product_release',
        fields: editorFields.product_release,
        needsReference: true,
        create: { url: '/v1/products/release', method: 'POST' },
        update: { url: (item) => `/v1/products/release/${item.id}`, method: 'PATCH' }
      },
      defaultOrder: { key: 'created_at', dir: 'desc' },
      columns: [
        { title: 'SKU', key: 'sku_id', filter: 'sku_id', order: 'sku_id', formatter: formatValue, value: (item) => skuLabelById(item.sku_id) },
        { title: 'Линия', key: 'line_id', filter: 'line_id', order: 'line_id', formatter: formatValue, value: (item) => lineLabelById(item.line_id) },
        { title: 'Супервайзер', key: 'supervisor_id', filter: 'supervisor_id', order: 'supervisor_id', formatter: formatValue, value: (item) => userLabelById(item.supervisor_id) },
        { title: 'Количество', key: 'quantity', filter: 'quantity', order: 'quantity', formatter: formatValue },
        { title: 'Создано', key: 'created_at', filter: 'created_at', order: 'created_at', formatter: formatDateTime },
        { title: 'Дата выпуска', key: 'release_date', filter: 'release_date', order: 'release_date', formatter: formatDate },
        { title: 'Смена', key: 'shift', filter: 'shift', order: 'shift', formatter: formatValue, value: (item) => shiftLabelById(item.shift) },
        { title: 'Тип', key: 'type', filter: 'type', order: 'type', formatter: formatReleaseType }
      ]
    },
    sessions: {
      title: 'Таблица сессий',
      endpoint: '/api/data-table/sessions',
      editor: {
        type: 'record',
        editTitle: 'Редактирование sessions',
        createTitle: 'Новая запись sessions',
        fields: editorFields.sessions,
        needsReference: true,
        create: {
          url: '/v1/users/sessions',
          method: 'POST',
          wrap: (values) => ({ sessions: [values] })
        },
        update: {
          url: '/v1/users/sessions',
          method: 'PATCH',
          wrap: (values, item) => ({ sessions: [{ token: item.token, ...values }] })
        }
      },
      defaultOrder: { key: 'created_at', dir: 'desc' },
      columns: [
        { title: 'Пользователь', key: 'user_id', filter: 'user_id', order: 'user_id', formatter: formatValue, value: (item) => userLabelById(item.user_id) },
        { title: 'Линия', key: 'line_id', filter: 'line_id', order: 'line_id', formatter: formatValue, value: (item) => lineLabelById(item.line_id) },
        { title: 'Смена', key: 'shift_id', filter: 'shift_id', order: 'shift_id', formatter: formatValue, value: (item) => shiftLabelById(item.shift_id) },
        { title: 'Создано', key: 'created_at', filter: 'created_at', order: 'created_at', formatter: formatDateTime },
        { title: 'Активна', key: 'is_active', filter: 'is_active', order: 'is_active', formatter: formatActive }
      ]
    },
    product_sku: {
      title: 'Таблица SKU',
      endpoint: '/api/data-table/product_sku',
      editor: {
        type: 'record',
        editTitle: 'Редактирование product_sku',
        createTitle: 'Новая запись product_sku',
        fields: editorFields.product_sku,
        needsReference: true,
        create: { url: '/v1/products/sku', method: 'POST' },
        update: { url: (item) => `/v1/products/sku/${item.id}`, method: 'PATCH' }
      },
      defaultOrder: { key: 'created_at', dir: 'desc' },
      columns: [
        { title: 'Название', key: 'name', filter: 'name', order: 'name', formatter: formatValue },
        { title: 'Создано', key: 'created_at', filter: 'created_at', order: 'created_at', formatter: formatDateTime },
        { title: 'Активен', key: 'is_active', filter: 'is_active', order: 'is_active', formatter: formatActive },
        { title: 'Линия', key: 'line_id', filter: 'line_id', order: 'line_id', formatter: formatValue, value: (item) => lineLabelById(item.line_id) },
        { title: 'Секция', key: 'section_id', filter: 'section_id', order: 'section_id', formatter: formatValue, value: (item) => sectionLabelById(item.section_id) }
      ]
    },
    shifts: {
      title: 'Таблица смен',
      endpoint: '/api/data-table/shifts',
      editor: {
        type: 'record',
        editTitle: 'Редактирование shifts',
        createTitle: 'Новая запись shifts',
        fields: editorFields.shifts,
        create: {
          url: '/v1/users/shifts',
          method: 'POST',
          wrap: (values) => ({ shifts: [values] })
        },
        update: {
          url: '/v1/users/shifts',
          method: 'PATCH',
          wrap: (values, item) => ({ shifts: [{ shift_id: item.id, ...values }] })
        }
      },
      defaultOrder: { key: 'name', dir: 'asc' },
      columns: [
        { title: 'Название', key: 'name', filter: 'name', order: 'name', formatter: formatValue },
        { title: 'Начало', key: 'starts_at', filter: 'starts_at', order: 'starts_at', formatter: formatValue },
        { title: 'Окончание', key: 'ends_at', filter: 'ends_at', order: 'ends_at', formatter: formatValue },
        { title: 'Активна', key: 'is_active', filter: 'is_active', order: 'is_active', formatter: formatActive }
      ]
    },
    users: {
      title: 'Таблица пользователей',
      endpoint: '/api/data-table/users',
      editor: {
        type: 'record',
        editTitle: 'Редактирование users',
        createTitle: 'Новая запись users',
        fields: editorFields.users,
        create: {
          url: '/v1/users/register',
          method: 'POST',
          prepare: (values) => ({ ...values, created_at: toInputDateTime(new Date()) })
        },
        update: {
          url: (item) => `/v1/users/modify/${item.id}`,
          method: 'PATCH',
          requiresCorrector: true,
          prepare: (values, item) => ({ ...values, user_id: item.id })
        }
      },
      defaultOrder: { key: 'full_name', dir: 'asc' },
      columns: [
        { title: 'ФИО', key: 'full_name', filter: 'full_name', order: 'full_name', formatter: formatValue },
        { title: 'Логин', key: 'login', filter: 'login', order: 'login', formatter: formatValue },
        { title: 'Активен', key: 'is_active', filter: 'is_active', order: 'is_active', formatter: formatActive },
        { title: 'Роль', key: 'role', filter: 'role', order: 'role', formatter: formatValue }
      ]
    },
    lines: {
      title: 'Таблица линий',
      endpoint: '/api/data-table/lines',
      editor: {
        type: 'record',
        editTitle: 'Редактирование lines',
        createTitle: 'Новая запись lines',
        fields: editorFields.lines,
        create: {
          url: '/v1/lines/create',
          method: 'POST',
          prepare: (values) => ({ ...values, created_at: toInputDateTime(new Date()) })
        },
        update: { url: (item) => `/v1/lines/${item.id}`, method: 'PATCH' }
      },
      defaultOrder: { key: 'line_name', dir: 'asc' },
      columns: [
        { title: 'Название линии', key: 'line_name', filter: 'line_name', order: 'line_name', formatter: formatValue },
        { title: 'Активна', key: 'is_active', filter: 'is_active', order: 'is_active', formatter: formatActive }
      ]
    },
    productivity: {
      title: 'Таблица производительности',
      endpoint: '/api/data-table/productivity',
      editor: {
        type: 'record',
        editTitle: 'Редактирование productivity',
        createTitle: 'Новая запись productivity',
        fields: editorFields.productivity,
        needsReference: true,
        create: { url: '/v1/products/productivity', method: 'POST' },
        update: { url: (item) => `/v1/products/productivity/${item.id}`, method: 'PATCH' }
      },
      defaultOrder: { key: 'line_id', dir: 'asc' },
      columns: [
        { title: 'Линия', key: 'line_id', filter: 'line_id', order: 'line_id', formatter: formatValue, value: (item) => lineLabelById(item.line_id) },
        { title: 'Литьё', key: 'casting_productivity', filter: 'casting_productivity', order: 'casting_productivity', formatter: formatValue },
        { title: 'Формование', key: 'molding_productivity', filter: 'molding_productivity', order: 'molding_productivity', formatter: formatValue },
        { title: 'Упаковка', key: 'packing_productivity', filter: 'packing_productivity', order: 'packing_productivity', formatter: formatValue },
        { title: 'Мультихед', key: 'multihead_productivity', filter: 'multihead_productivity', order: 'multihead_productivity', formatter: formatValue },
        { title: 'Итого', key: 'total_productivity', filter: 'total_productivity', order: 'total_productivity', formatter: formatValue },
        { title: 'Активна', key: 'is_active', filter: 'is_active', order: 'is_active', formatter: formatActive }
      ]
    }
  };

  const populateReasonSelect = (select, selectedValue, placeholder) => {
    if (!select) return;
    const valueStr = normalizeText(selectedValue);
    const placeholderText = placeholder || 'Выберите причину';

    select.innerHTML = '';
    select.appendChild(new Option(placeholderText, ''));

    referenceData.reasons.forEach((reason) => {
      select.appendChild(new Option(reason, reason));
    });

    if (valueStr) {
      const exists = referenceData.reasons.includes(valueStr);
      if (!exists) {
        select.appendChild(new Option(valueStr, valueStr));
      }
      select.value = valueStr;
    }
  };

  const populateStatusSelect = (select, selectedValue, placeholder) => {
    if (!select) return;
    const valueStr = normalizeText(selectedValue);
    const placeholderText = placeholder || 'Выберите статус';

    select.innerHTML = '';
    select.appendChild(new Option(placeholderText, ''));

    referenceData.statuses.forEach((status) => {
      if (status === 'PARSED') return;
      select.appendChild(new Option(status, status));
    });

    if (valueStr) {
      const exists = referenceData.statuses.includes(valueStr);
      if (!exists) {
        const option = new Option(valueStr, valueStr);
        option.disabled = true;
        select.appendChild(option);
      }
      select.value = valueStr;
    }
  };

  const filterSkusByLine = (lineId) => {
    if (lineId === null || lineId === undefined || lineId === '') return [];
    const lineKey = String(lineId);
    return activeReferenceData.skus.filter((sku) => String(sku.line_id) === lineKey);
  };


  const populateSkuSelect = (select, lineId, selectedValue) => {
    if (!select) return;
    if (lineId === null || lineId === undefined || lineId === '') {
      select.innerHTML = '';
      select.appendChild(new Option('Сначала выберите линию', ''));
      select.disabled = true;
      return;
    }

    select.disabled = false;
    const items = filterSkusByLine(lineId);
    populateSelect(
      select,
      items,
      selectedValue,
      (sku) => sku.name || `ID ${sku.id}`,
      'Выберите SKU'
    );
  };

  const populateSelect = (select, items, selectedValue, labelFn, placeholder) => {
    if (!select) return;
    const valueStr = selectedValue === null || selectedValue === undefined ? '' : String(selectedValue);

    select.innerHTML = '';
    select.appendChild(new Option(placeholder, ''));

    items.forEach((item) => {
      const label = labelFn(item);
      const value = String(item.id);
      select.appendChild(new Option(label, value));
    });

    if (valueStr) {
      select.value = valueStr;
    }
  };

  const normalizeReasons = (values) => {
    const list = [];
    const seen = new Set();
    (values || []).forEach((value) => {
      const reason = normalizeText(value);
      if (!reason) return;
      if (seen.has(reason)) return;
      seen.add(reason);
      list.push(reason);
    });
    return list;
  };

  const normalizeStatuses = (values) => {
    const list = [];
    const seen = new Set();
    (values || []).forEach((value) => {
      const status = normalizeText(value);
      if (!status) return;
      if (seen.has(status)) return;
      seen.add(status);
      list.push(status);
    });
    return list;
  };

  const loadReferenceData = () => {
    if (referencePromise) return referencePromise;

    referencePromise = Promise.all([
      fetch('/v1/lines/all').then((r) => (r.ok ? r.json() : [])).catch(() => []),
      fetch('/v1/products/sku').then((r) => (r.ok ? r.json() : [])).catch(() => []),
      fetch('/v1/users').then((r) => (r.ok ? r.json() : [])).catch(() => []),
      fetch('/v1/tasks/reasons').then((r) => (r.ok ? r.json() : [])).catch(() => []),
      fetch('/v1/users/shifts').then((r) => (r.ok ? r.json() : [])).catch(() => []),
      fetch('/v1/lines/sections').then((r) => (r.ok ? r.json() : [])).catch(() => []),
      fetch('/v1/tasks/statuses').then((r) => (r.ok ? r.json() : [])).catch(() => [])
    ]).then(([lines, skus, users, reasons, shifts, sections, statuses]) => {
      referenceData.lines = Array.isArray(lines) ? lines : [];
      referenceData.skus = Array.isArray(skus) ? skus : [];
      referenceData.users = Array.isArray(users) ? users : [];
      referenceData.reasons = normalizeReasons(Array.isArray(reasons) ? reasons : []);
      referenceData.statuses = normalizeStatuses(Array.isArray(statuses) ? statuses : []);
      referenceData.shifts = Array.isArray(shifts) ? shifts : [];
      referenceData.sections = Array.isArray(sections) ? sections : [];

      activeReferenceData.lines = referenceData.lines.filter(isActiveRecord);
      activeReferenceData.skus = referenceData.skus.filter(isActiveRecord);
      activeReferenceData.users = referenceData.users.filter(
        (user) => isActiveRecord(user) && String(user.role || '').toLowerCase() !== 'admin'
      );
      activeReferenceData.reasons = referenceData.reasons;
      activeReferenceData.statuses = referenceData.statuses;
      activeReferenceData.shifts = referenceData.shifts.filter(isActiveRecord);
      activeReferenceData.sections = referenceData.sections.filter(isActiveRecord);
      return referenceData;
    });

    return referencePromise;
  };

  const applySelects = (item) => {
    populateSelect(
      fields.lineId,
      activeReferenceData.lines,
      item?.line_id,
      (line) => line.line_name || `ID ${line.id}`,
      'Выберите линию'
    );

    populateSkuSelect(
      fields.skuId,
      item?.line_id,
      item?.sku_id
    );

    populateSelect(
      fields.supervisorId,
      activeReferenceData.users,
      item?.supervisor_id,
      (user) => user.full_name || user.login || `ID ${user.id}`,
      'Выберите супервайзера'
    );

    populateStatusSelect(fields.status, item?.status, 'Выберите статус');

    populateReasonSelect(fields.reason, item?.equipment_failure_reason, 'Выберите причину');
  };

  const applyCreateSelects = () => {
    const currentLineId = createFields.lineId?.value || '';
    populateSelect(
      createFields.lineId,
      activeReferenceData.lines,
      currentLineId,
      (line) => line.line_name || `ID ${line.id}`,
      '\u0412\u044b\u0431\u0435\u0440\u0438\u0442\u0435 \u043b\u0438\u043d\u0438\u044e'
    );

    populateSkuSelect(
      createFields.skuId,
      currentLineId,
      null
    );

    populateSelect(
      createFields.supervisorId,
      activeReferenceData.users,
      null,
      (user) => user.full_name || user.login || `ID ${user.id}`,
      '\u0412\u044b\u0431\u0435\u0440\u0438\u0442\u0435 \u0441\u0443\u043f\u0435\u0440\u0432\u0430\u0439\u0437\u0435\u0440\u0430'
    );

    populateReasonSelect(createFields.reason, null, '\u0412\u044b\u0431\u0435\u0440\u0438\u0442\u0435 \u043f\u0440\u0438\u0447\u0438\u043d\u0443');
  };

  const setCreateDefaults = () => {
    if (!createFields.created) return;
    createFields.created.value = toInputDateTime(new Date());
    createFields.created.readOnly = true;
  };

  const resetCreateForm = () => {
    if (!createForm) return;
    createForm.reset();
    setCreateDefaults();
    applyCreateSelects();
  };

  function fillEditor(item) {
    if (!item) return;
    setFieldValue(fields.uuid, item.UUID);
    setFieldValue(fields.created, toInputDateTime(item.task_creation_datetime));
    setFieldValue(fields.start, toInputDateTime(item.equipment_failure_time));
    setFieldValue(fields.end, toInputDateTime(item.task_close_datetime));
    setFieldValue(fields.reason, item.equipment_failure_reason ?? '');
    setFieldValue(fields.info, item.equipment_failure_info ?? '');

    applySelects(item);

    loadReferenceData().finally(() => {
      applySelects(item);
    });

    if (editorModal) {
      editorModal.show();
    }
  }

  const getLogin = () => {
    return localStorage.getItem('authLogin') || localStorage.getItem('auth_login') || '';
  };

  const parseNumber = (value) => {
    if (value === null || value === undefined || value === '') return null;
    const num = Number(value);
    return Number.isFinite(num) ? num : null;
  };

  const buildPayload = () => {
    const uuid = fields.uuid?.value || '';
    const corrector = getLogin().trim();

    if (!uuid) {
      throw new Error('Не найден UUID задачи');
    }
    if (!corrector) {
      throw new Error('Не найден логин пользователя');
    }

    const payload = {
      UUID: uuid,
      corrector: corrector
    };

    if (fields.start?.value) payload.equipment_failure_time = fields.start.value;
    if (fields.end?.value) payload.task_close_datetime = fields.end.value;

    const lineId = parseNumber(fields.lineId?.value);
    const skuId = parseNumber(fields.skuId?.value);
    const supervisorId = parseNumber(fields.supervisorId?.value);

    if (lineId !== null) payload.line_id = lineId;
    if (skuId !== null) payload.sku_id = skuId;
    if (supervisorId !== null) payload.supervisor_id = supervisorId;

    const reason = fields.reason?.value?.trim();
    const info = fields.info?.value?.trim();
    const status = fields.status?.value?.trim();

    if (reason) payload.equipment_failure_reason = reason;
    if (info) payload.equipment_failure_info = info;
    if (status) payload.status = status;

    return payload;
  };

  const buildCreatePayload = () => {
    const created = createFields.created?.value;
    const failureTime = createFields.failureTime?.value;
    const reason = createFields.reason?.value?.trim();
    const info = createFields.info?.value?.trim();

    if (!created) {
      throw new Error('\u0423\u043a\u0430\u0436\u0438\u0442\u0435 \u0434\u0430\u0442\u0443 \u0441\u043e\u0437\u0434\u0430\u043d\u0438\u044f');
    }
    if (!failureTime) {
      throw new Error('\u0423\u043a\u0430\u0436\u0438\u0442\u0435 \u0432\u0440\u0435\u043c\u044f \u043f\u0440\u043e\u0441\u0442\u043e\u044f');
    }
    if (!reason) {
      throw new Error('\u0412\u044b\u0431\u0435\u0440\u0438\u0442\u0435 \u043f\u0440\u0438\u0447\u0438\u043d\u0443');
    }
    if (!info) {
      throw new Error('\u0412\u0432\u0435\u0434\u0438\u0442\u0435 \u043e\u043f\u0438\u0441\u0430\u043d\u0438\u0435');
    }

    const lineId = parseNumber(createFields.lineId?.value);
    const skuId = parseNumber(createFields.skuId?.value);
    const supervisorId = parseNumber(createFields.supervisorId?.value);

    if (lineId === null) {
      throw new Error('\u0412\u044b\u0431\u0435\u0440\u0438\u0442\u0435 \u043b\u0438\u043d\u0438\u044e');
    }
    if (skuId === null) {
      throw new Error('\u0412\u044b\u0431\u0435\u0440\u0438\u0442\u0435 SKU');
    }
    if (supervisorId === null) {
      throw new Error('\u0412\u044b\u0431\u0435\u0440\u0438\u0442\u0435 \u0441\u0443\u043f\u0435\u0440\u0432\u0430\u0439\u0437\u0435\u0440\u0430');
    }

    const formData = new FormData();
    formData.set('task_creation_datetime', created);
    formData.set('equipment_failure_time', failureTime);
    formData.set('equipment_failure_reason', reason);
    formData.set('equipment_failure_info', info);
    formData.set('line_id', String(lineId));
    formData.set('sku_id', String(skuId));
    formData.set('supervisor_id', String(supervisorId));
    return formData;
  };

  const closeTaskRequest = (uuid, closeTime) => {
    if (!uuid || !closeTime) {
      if (window.App) {
        App.showToast('Выберите время закрытия', { variant: 'warning' });
      }
      return;
    }

    if (closeTaskConfirm) {
      closeTaskConfirm.disabled = true;
    }

    fetch('/v1/tasks/close', {
      method: 'PATCH',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        UUID: uuid,
        task_close_datetime: closeTime,
        status: 'DONE'
      })
    })
      .then((response) => {
        if (!response.ok) {
          return response.json().then((data) => {
            const message = data?.detail || data?.message || 'Ошибка закрытия задачи';
            throw new Error(message);
          });
        }
        return response.json().catch(() => ({}));
      })
      .then(() => {
        if (fields.end) {
          fields.end.value = closeTime;
        }
        if (window.App) {
          App.showToast('Задача закрыта', { variant: 'success' });
        }
        if (closeTaskModal) {
          closeTaskModal.hide();
        }
        if (dataTable) {
          dataTable.ajax.reload(null, false);
        }
      })
      .catch((error) => {
        if (window.App) {
          App.showToast(error.message || 'Ошибка закрытия задачи', { variant: 'danger' });
        }
      })
      .finally(() => {
        if (closeTaskConfirm) {
          closeTaskConfirm.disabled = false;
        }
      });
  };

  const isFieldRequired = (field, mode) => {
    if (mode === 'create') {
      return Boolean(field.required);
    }
    if (field.requiredOnEdit !== undefined) {
      return Boolean(field.requiredOnEdit);
    }
    return false;
  };

  const isFieldReadOnly = (field, mode) => {
    if (mode === 'edit' && field.readOnlyOnEdit !== undefined) {
      return Boolean(field.readOnlyOnEdit);
    }
    if (mode === 'create' && field.readOnlyOnCreate !== undefined) {
      return Boolean(field.readOnlyOnCreate);
    }
    return Boolean(field.readOnly);
  };

  const parseNumberValue = (raw, valueType) => {
    if (raw === null || raw === undefined || raw === '') return null;
    const num = valueType === 'int' ? parseInt(raw, 10) : parseFloat(raw);
    return Number.isFinite(num) ? num : null;
  };

  const parseFieldValue = (field, raw) => {
    if (raw === null || raw === undefined) return null;
    if (field.type === 'boolean') {
      if (raw === '') return null;
      return raw === true || raw === 'true';
    }
    if (field.type === 'number') {
      return parseNumberValue(raw, field.valueType);
    }
    if (field.type === 'select') {
      if (raw === '') return null;
      if (field.valueType) {
        return parseNumberValue(raw, field.valueType);
      }
      return raw;
    }
    const text = typeof raw === 'string' ? raw.trim() : String(raw);
    if (text === '') return null;
    return text;
  };

  const normalizeItemValue = (field, value) => {
    if (value === null || value === undefined) return null;
    if (field.type === 'boolean') {
      return Boolean(value);
    }
    if (field.type === 'number') {
      return parseNumberValue(value, field.valueType);
    }
    if (field.type === 'select') {
      if (field.valueType) {
        return parseNumberValue(value, field.valueType);
      }
      return String(value);
    }
    if (field.type === 'datetime-local') {
      return toInputDateTime(value) || null;
    }
    if (field.type === 'date') {
      return toInputDate(value) || null;
    }
    if (field.type === 'time') {
      return toInputTime(value) || null;
    }
    const text = String(value).trim();
    return text === '' ? null : text;
  };

  const resolveFieldOptions = (field, state) => {
    if (!field || field.type !== 'select') return [];
    if (typeof field.options === 'function') {
      return field.options(state) || [];
    }
    return field.options || [];
  };

  const fillSelectOptions = (select, field, state, selectedValue) => {
    if (!select) return;
    const options = resolveFieldOptions(field, state);
    const placeholder = field.placeholder || 'Выберите значение';
    const allowEmpty = field.allowEmpty !== undefined ? field.allowEmpty : true;

    select.innerHTML = '';
    if (allowEmpty || placeholder) {
      select.appendChild(new Option(placeholder, ''));
    }

    options.forEach((item) => {
      const value = field.optionValue ? field.optionValue(item) : (item?.id ?? item?.value ?? item);
      const label = field.optionLabel ? field.optionLabel(item) : String(value ?? '');
      select.appendChild(new Option(label, String(value ?? '')));
    });

    if (selectedValue !== null && selectedValue !== undefined && selectedValue !== '') {
      select.value = String(selectedValue);
    }
  };

  const fillBooleanOptions = (select, selectedValue) => {
    if (!select) return;
    select.innerHTML = '';
    select.appendChild(new Option('Выберите значение', ''));
    select.appendChild(new Option('Да', 'true'));
    select.appendChild(new Option('Нет', 'false'));
    if (selectedValue !== null && selectedValue !== undefined && selectedValue !== '') {
      select.value = selectedValue === true || selectedValue === 'true' ? 'true' : 'false';
    }
  };

  const getInitialFieldValue = (field, item, mode) => {
    let value = null;
    if (mode === 'edit' && item) {
      value = item[field.key];
    } else if (mode === 'create' && field.defaultValue !== undefined) {
      value = typeof field.defaultValue === 'function' ? field.defaultValue() : field.defaultValue;
    }

    if (value === null || value === undefined) return '';

    if (field.type === 'datetime-local') return toInputDateTime(value);
    if (field.type === 'date') return toInputDate(value);
    if (field.type === 'time') return toInputTime(value);
    if (field.type === 'boolean') return value ? 'true' : 'false';
    return String(value);
  };

  const refreshSelectField = (state, fieldKey) => {
    const field = state.fieldMap[fieldKey];
    const input = state.inputs[fieldKey];
    if (!field || !input || field.type !== 'select') return;
    const currentValue = input.value;
    fillSelectOptions(input, field, state, currentValue);
    state.values[fieldKey] = parseFieldValue(field, input.value);
  };

  const buildRecordFields = (container, fieldsConfig, item, mode) => {
    const state = {
      fields: fieldsConfig,
      item,
      mode,
      inputs: {},
      fieldMap: {},
      values: {}
    };

    if (!container) return state;
    container.innerHTML = '';

    fieldsConfig.forEach((field) => {
      const wrapper = document.createElement('div');
      wrapper.className = field.col || 'col-12 col-md-4';

      const label = document.createElement('label');
      label.className = 'form-label';
      label.textContent = field.label;

      const inputId = `record-${mode}-${field.key}`;
      label.setAttribute('for', inputId);

      let input;
      if (field.type === 'textarea') {
        input = document.createElement('textarea');
        input.rows = field.rows || 3;
        input.className = 'form-control';
      } else if (field.type === 'select' || field.type === 'boolean') {
        input = document.createElement('select');
        input.className = 'form-select';
      } else {
        input = document.createElement('input');
        input.type = field.type || 'text';
        input.className = 'form-control';
        if (field.step) {
          input.step = field.step;
        }
      }

      input.id = inputId;
      const required = isFieldRequired(field, mode);
      if (required) {
        input.required = true;
      }
      const readOnly = isFieldReadOnly(field, mode);
      if (readOnly) {
        const disableTypes = new Set(['datetime-local', 'date', 'time', 'number']);
        if (input.tagName === 'SELECT' || disableTypes.has(input.type)) {
          input.disabled = true;
        } else {
          input.readOnly = true;
        }
      }
      if (field.placeholder && input.tagName !== 'SELECT') {
        input.placeholder = field.placeholder;
      }

      const initialValue = getInitialFieldValue(field, item, mode);
      if (field.type === 'select') {
        fillSelectOptions(input, field, state, initialValue);
      } else if (field.type === 'boolean') {
        fillBooleanOptions(input, initialValue);
      } else {
        input.value = initialValue;
      }

      state.inputs[field.key] = input;
      state.fieldMap[field.key] = field;
      state.values[field.key] = parseFieldValue(field, input.value);

      if (!readOnly) {
        const eventName = field.type === 'select' || field.type === 'boolean' ? 'change' : 'input';
        input.addEventListener(eventName, () => {
          state.values[field.key] = parseFieldValue(field, input.value);
          if (field.affects && field.affects.length) {
            field.affects.forEach((key) => refreshSelectField(state, key));
          }
        });
      }

      wrapper.appendChild(label);
      wrapper.appendChild(input);
      container.appendChild(wrapper);
    });

    return state;
  };

  const collectRecordPayload = (state) => {
    const payload = {};
    const mode = state.mode;
    const item = state.item;

    for (const field of state.fields) {
      const input = state.inputs[field.key];
      const rawValue = input ? input.value : '';
      const value = parseFieldValue(field, rawValue);
      const required = isFieldRequired(field, mode);
      if (mode === 'edit' && isFieldReadOnly(field, mode)) {
        continue;
      }

      if (required && (value === null || value === '')) {
        return { error: `Заполните поле: ${field.label}` };
      }

      if (mode === 'create') {
        if (value !== null) {
          payload[field.key] = value;
        }
        continue;
      }

      const originalValue = normalizeItemValue(field, item ? item[field.key] : null);
      const normalizedValue = normalizeItemValue(field, value);

      if (value === null) {
        if (field.allowClear && originalValue !== null) {
          payload[field.key] = null;
        }
        continue;
      }

      if (normalizedValue !== originalValue) {
        payload[field.key] = value;
      }
    }

    if (mode === 'edit' && Object.keys(payload).length === 0) {
      return { error: 'Нет изменений для сохранения' };
    }

    return { payload };
  };

  const openRecordEditor = (config, item) => {
    if (!config?.editor || config.editor.type !== 'record' || !recordEditorModal) return;
    const showModal = () => {
      recordFormState = buildRecordFields(recordEditorFields, config.editor.fields, item, 'edit');
      recordFormState.config = config;
      recordFormState.editor = config.editor;
      recordFormState.tableId = activeTableId;
      recordFormState.item = item;
      recordFormState.mode = 'edit';
      if (recordEditTitle) {
        recordEditTitle.textContent = config.editor.editTitle || 'Редактирование записи';
      }
      recordEditorModal.show();
    };

    if (config.editor.needsReference) {
      loadReferenceData().finally(showModal);
    } else {
      showModal();
    }
  };

  const openRecordCreate = (config) => {
    if (!config?.editor || config.editor.type !== 'record' || !recordCreateModal) return;
    const showModal = () => {
      recordFormState = buildRecordFields(recordCreateFields, config.editor.fields, null, 'create');
      recordFormState.config = config;
      recordFormState.editor = config.editor;
      recordFormState.tableId = activeTableId;
      recordFormState.item = null;
      recordFormState.mode = 'create';
      if (recordCreateTitle) {
        recordCreateTitle.textContent = config.editor.createTitle || 'Новая запись';
      }
      recordCreateModal.show();
    };

    if (config.editor.needsReference) {
      loadReferenceData().finally(showModal);
    } else {
      showModal();
    }
  };

  const submitRecordForm = (mode) => {
    if (!recordFormState || recordFormState.mode !== mode) return;
    const editor = recordFormState.editor;
    const action = mode === 'create' ? editor?.create : editor?.update;
    if (!action) return;

    const result = collectRecordPayload(recordFormState);
    if (result.error) {
      if (window.App) {
        App.showToast(result.error, { variant: 'warning' });
      }
      return;
    }

    let payload = result.payload;
    if (action.prepare) {
      payload = action.prepare(payload, recordFormState.item);
    }
    if (action.wrap) {
      payload = action.wrap(payload, recordFormState.item);
    }

    let url = typeof action.url === 'function' ? action.url(recordFormState.item) : action.url;
    if (!url) return;

    if (action.requiresCorrector) {
      const corrector = getLogin().trim();
      if (!corrector) {
        if (window.App) {
          App.showToast('Не найден логин пользователя', { variant: 'warning' });
        }
        return;
      }
      const separator = url.includes('?') ? '&' : '?';
      url = `${url}${separator}corrector=${encodeURIComponent(corrector)}`;
    }

    const method = action.method || (mode === 'create' ? 'POST' : 'PATCH');
    const button = mode === 'create' ? recordCreateButton : recordSaveButton;
    if (button) {
      button.disabled = true;
    }

    fetch(url, {
      method,
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify(payload)
    })
      .then((response) => {
        if (!response.ok) {
          return response.json().then((data) => {
            const message = data?.detail || data?.message || 'Ошибка сохранения';
            throw new Error(message);
          });
        }
        return response.json().catch(() => ({}));
      })
      .then(() => {
        if (window.App) {
          const message = mode === 'create' ? 'Создано' : 'Сохранено';
          App.showToast(message, { variant: 'success' });
        }
        if (mode === 'create' && recordCreateModal) {
          recordCreateModal.hide();
        }
        if (mode === 'edit' && recordEditorModal) {
          recordEditorModal.hide();
        }
        if (dataTable) {
          dataTable.ajax.reload(null, false);
        }
      })
      .catch((error) => {
        if (window.App) {
          App.showToast(error.message || 'Ошибка сохранения', { variant: 'danger' });
        }
      })
      .finally(() => {
        if (button) {
          button.disabled = false;
        }
      });
  };

  const buildTableHead = (config) => {
    const thead = tableElement.querySelector('thead');
    if (!thead) return;
    thead.innerHTML = '';

    const headerRow = document.createElement('tr');
    config.columns.forEach((column) => {
      const th = document.createElement('th');
      th.textContent = column.title;
      headerRow.appendChild(th);
    });

    const filterRow = document.createElement('tr');
    filterRow.className = 'filters';
    config.columns.forEach(() => {
      filterRow.appendChild(document.createElement('th'));
    });

    thead.appendChild(headerRow);
    thead.appendChild(filterRow);
  };

  const getColumnValue = (item, column) => {
    if (typeof column.value === 'function') {
      return column.value(item);
    }
    return item ? item[column.key] : undefined;
  };

  const formatColumnValue = (column, value) => {
    const formatter = column.formatter || formatValue;
    return formatter(value);
  };

  const resetTableDom = () => {
    if (dataTable) {
      dataTable.destroy();
      dataTable = null;
    }
    $(tableElement).off('click', 'tbody tr');
    const head = tableElement.querySelector('thead');
    if (head) head.innerHTML = '';
    const body = tableElement.querySelector('tbody');
    if (body) body.innerHTML = '';
  };

  const initTable = (config) => {
    resetTableDom();
    buildTableHead(config);

    const tableId = activeTableId;
    const tableFilters = getFilterState(tableId);

    const defaultOrder = config.defaultOrder;
    const orderSetting = [];
    if (defaultOrder) {
      const orderIndex = config.columns.findIndex((column) => column.key === defaultOrder.key);
      if (orderIndex >= 0) {
        orderSetting.push([orderIndex, defaultOrder.dir || 'asc']);
      }
    }

    dataTable = $(tableElement).DataTable({
      processing: true,
      serverSide: true,
      orderCellsTop: true,
      order: orderSetting,
      pageLength: 50,
      lengthChange: false,
      dom: "<'d-flex justify-content-end mb-2'p>t<'d-flex justify-content-between align-items-center mt-2'ip>",
      ajax: (data, callback) => {
        const pageSize = data.length || 50;
        const page = Math.floor((data.start || 0) / pageSize) + 1;
        const params = new URLSearchParams();
        params.set('page', String(page));
        params.set('page_size', String(pageSize));

        config.columns.forEach((column) => {
          const filterKey = column.filter || column.key;
          const value = tableFilters[filterKey];
          if (value) {
            params.set(filterKey, value);
          }
        });

        const globalSearch = data?.search?.value?.trim();
        if (globalSearch) {
          params.set('q', globalSearch);
        }

        const order = Array.isArray(data.order) ? data.order[0] : null;
        if (order && typeof order.column === 'number') {
          const meta = config.columns[order.column];
          if (meta?.order) {
            params.set('order_by', meta.order);
            params.set('order_dir', order.dir === 'desc' ? 'desc' : 'asc');
          }
        }

        fetch(`${config.endpoint}?${params.toString()}`)
          .then((response) => {
            if (!response.ok) {
              throw new Error('Request failed');
            }
            return response.json();
          })
          .then((payload) => {
            const items = payload.items || [];
            tableItemsByTable[tableId] = items;

            const rows = items.map((item) =>
              config.columns.map((column) => {
                const rawValue = getColumnValue(item, column);
                return formatColumnValue(column, rawValue);
              })
            );

            callback({
              data: rows,
              recordsTotal: payload.total || 0,
              recordsFiltered: payload.total || 0,
              draw: data.draw
            });
          })
          .catch(() => {
            if (window.App) {
              App.showToast('Не удалось загрузить данные', { variant: 'danger' });
            }
            tableItemsByTable[tableId] = [];
            callback({
              data: [],
              recordsTotal: 0,
              recordsFiltered: 0,
              draw: data.draw
            });
          });
      },
      createdRow(row, data, dataIndex) {
        row.dataset.rowIndex = String(dataIndex);
      },
      language: {
        emptyTable: 'Нет данных',
        search: 'Поиск:',
        info: 'Показано _START_–_END_ из _TOTAL_',
        infoEmpty: 'Показано 0 записей',
        paginate: {
          previous: 'Назад',
          next: 'Вперед'
        }
      },
      initComplete() {
        const api = this.api();
        const filterRow = tableElement.querySelector('thead tr.filters');
        if (!filterRow) return;
        const debounceDelay = 600;
        const applyFilters = () => {
          api.ajax.reload(null, true);
        };
        const debouncedApply = debounce(applyFilters, debounceDelay);

        api.columns().every(function (index) {
          const cell = filterRow.children[index];
          if (!cell) return;
          cell.innerHTML = '';
          const meta = config.columns[index];
          const filterKey = meta?.filter || meta?.key;

          const input = document.createElement('input');
          input.type = 'text';
          input.className = 'form-control form-control-sm';
          input.placeholder = 'Фильтр';
          input.value = filterKey ? (tableFilters[filterKey] || '') : '';
          input.addEventListener('input', () => {
            setFilterValue(tableId, filterKey, input.value);
            debouncedApply();
          });
          cell.appendChild(input);
        });
      }
    });

    $(tableElement).off('click', 'tbody tr');
    const handleRowClick = config.onRowClick
      || (config.editor?.type === 'record' ? (item) => openRecordEditor(config, item) : null);
    if (handleRowClick) {
      $(tableElement).on('click', 'tbody tr', function () {
        const rowIndex = Number(this.dataset.rowIndex);
        if (!Number.isFinite(rowIndex)) return;
        const items = tableItemsByTable[tableId] || [];
        const item = items[rowIndex];
        if (!item) return;
        handleRowClick(item);
      });
    }

    return dataTable;
  };

  const updateTabsUi = (tableId) => {
    tableTabs.forEach((button) => {
      const isActive = button.dataset.table === tableId;
      button.classList.toggle('btn-primary', isActive);
      button.classList.toggle('btn-outline-primary', !isActive);
    });
  };

  const switchTable = (tableId) => {
    const config = tablesConfig[tableId];
    if (!config) return;
    activeTableId = tableId;
    updateTabsUi(tableId);
    if (tableTitle) {
      tableTitle.textContent = config.title;
    }
    if (openCreateButton) {
      openCreateButton.classList.toggle('d-none', !config.editor);
    }
    if (config.editor?.needsReference) {
      loadReferenceData().finally(() => {
        if (activeTableId !== tableId) return;
        initTable(config);
      });
    } else {
      initTable(config);
    }
  };

  const initTabs = () => {
    tableTabs.forEach((button) => {
      button.addEventListener('click', () => {
        const tableId = button.dataset.table;
        if (!tableId || tableId === activeTableId) return;
        switchTable(tableId);
      });
    });
  };

  if (editorForm) {
    editorForm.addEventListener('submit', (event) => {
      event.preventDefault();
      if (saveButton) {
        saveButton.disabled = true;
      }

      let payload;
      try {
        payload = buildPayload();
      } catch (error) {
        if (window.App) {
          App.showToast(error.message, { variant: 'warning' });
        }
        if (saveButton) {
          saveButton.disabled = false;
        }
        return;
      }

      fetch('/v1/tasks/update', {
        method: 'PATCH',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify(payload)
      })
        .then((response) => {
          if (!response.ok) {
            return response.json().then((data) => {
              const message = data?.detail || 'Ошибка сохранения';
              throw new Error(message);
            });
          }
          return response.json();
        })
        .then(() => {
          if (window.App) {
            App.showToast('Сохранено', { variant: 'success' });
          }
          if (dataTable) {
            dataTable.ajax.reload(null, false);
          }
        })
        .catch((error) => {
          if (window.App) {
            App.showToast(error.message || 'Ошибка сохранения', { variant: 'danger' });
          }
        })
        .finally(() => {
          if (saveButton) {
            saveButton.disabled = false;
          }
        });
    });
  }

  if (closeTaskButton) {
    closeTaskButton.addEventListener('click', () => {
      const uuid = fields.uuid?.value || '';
      if (!uuid) {
        if (window.App) {
          App.showToast('Не найден UUID задачи', { variant: 'warning' });
        }
        return;
      }
      if (closeTaskDatetime) {
        closeTaskDatetime.value = fields.end?.value || toInputDateTime(new Date());
      }
      if (closeTaskModal) {
        closeTaskModal.show();
      }
    });
  }

  if (fields.lineId) {
    fields.lineId.addEventListener('change', () => {
      populateSkuSelect(fields.skuId, fields.lineId.value, null);
    });
  }

  if (createFields.lineId) {
    createFields.lineId.addEventListener('change', () => {
      populateSkuSelect(createFields.skuId, createFields.lineId.value, null);
    });
  }

  if (openCreateButton) {
    openCreateButton.addEventListener('click', () => {
      const config = tablesConfig[activeTableId];
      if (!config?.editor) return;
      if (config.editor.type === 'task') {
        if (!createModal) return;
        resetCreateForm();
        loadReferenceData().finally(() => {
          applyCreateSelects();
        });
        createModal.show();
        return;
      }
      openRecordCreate(config);
    });
  }

  if (createForm) {
    createForm.addEventListener('submit', (event) => {
      event.preventDefault();
      if (createButton) {
        createButton.disabled = true;
      }

      let payload;
      try {
        payload = buildCreatePayload();
      } catch (error) {
        if (window.App) {
          App.showToast(error.message, { variant: 'warning' });
        }
        if (createButton) {
          createButton.disabled = false;
        }
        return;
      }

      fetch('/v1/tasks/create_desktop', {
        method: 'POST',
        body: payload
      })
        .then((response) => {
          if (!response.ok) {
            return response.json().then((data) => {
              const message = data?.detail || data?.message || '\u041e\u0448\u0438\u0431\u043a\u0430 \u0441\u043e\u0437\u0434\u0430\u043d\u0438\u044f';
              throw new Error(message);
            });
          }
          return response.json();
        })
        .then(() => {
          if (window.App) {
            App.showToast('\u0421\u043e\u0437\u0434\u0430\u043d\u043e', { variant: 'success' });
          }
          if (createModal) {
            createModal.hide();
          }
          if (dataTable) {
            dataTable.ajax.reload(null, false);
          }
        })
        .catch((error) => {
          if (window.App) {
            App.showToast(error.message || '\u041e\u0448\u0438\u0431\u043a\u0430 \u0441\u043e\u0437\u0434\u0430\u043d\u0438\u044f', { variant: 'danger' });
          }
        })
        .finally(() => {
          if (createButton) {
            createButton.disabled = false;
        }
      });
    });
  }

  if (closeTaskForm) {
    closeTaskForm.addEventListener('submit', (event) => {
      event.preventDefault();
      const uuid = fields.uuid?.value || '';
      const closeTime = closeTaskDatetime?.value || '';
      closeTaskRequest(uuid, closeTime);
    });
  }

  if (recordEditorForm) {
    recordEditorForm.addEventListener('submit', (event) => {
      event.preventDefault();
      submitRecordForm('edit');
    });
  }

  if (recordCreateForm) {
    recordCreateForm.addEventListener('submit', (event) => {
      event.preventDefault();
      submitRecordForm('create');
    });
  }

  initTabs();
  switchTable(activeTableId);
})();
