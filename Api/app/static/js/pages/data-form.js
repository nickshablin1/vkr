(() => {
  const form = document.getElementById('dataForm');
  if (!form) return;

  const mode = document.body.dataset.page || 'data-new';
  const equipmentSelect = document.getElementById('fieldEquipment');
  const skuSelect = document.getElementById('fieldSku');
  const dateInput = document.getElementById('fieldDate');
  const quantityInput = document.getElementById('fieldQuantity');
  const commentInput = document.getElementById('fieldComment');
  const recordIdLabel = document.getElementById('recordIdLabel');
  const deleteButton = document.getElementById('deleteRecord');
  const cancelButton = document.getElementById('cancelRecord');
  const backButton = document.getElementById('backToList');

  const fillSelect = (select, items) => {
    if (!select) return;
    select.innerHTML = '<option value="">Выберите...</option>';
    items.forEach((item) => {
      const option = document.createElement('option');
      option.value = item.id;
      option.textContent = item.name;
      select.appendChild(option);
    });
  };

  const initForm = () => {
    fillSelect(equipmentSelect, DemoData.getEquipmentList());
    fillSelect(skuSelect, DemoData.getSkuList());
  };

  const loadRecord = () => {
    if (mode !== 'data-edit') return;
    const params = App.getQueryParams();
    const record = DemoData.getRecordById(params.id);

    if (!record) {
      App.showToast('Запись не найдена (демо)', { variant: 'warning' });
      window.location.href = 'data-list.html';
      return;
    }

    if (recordIdLabel) recordIdLabel.textContent = `ID #${record.id}`;
    if (dateInput) dateInput.value = record.date;
    if (equipmentSelect) equipmentSelect.value = record.equipmentId;
    if (skuSelect) skuSelect.value = record.skuId;
    if (quantityInput) quantityInput.value = record.quantity;
    if (commentInput) commentInput.value = record.comment;
  };

  form.addEventListener('submit', (event) => {
    event.preventDefault();
    // Backend: заменить на сохранение через API.
    App.showToast('Сохранено (демо)', { variant: 'success' });
    window.location.href = 'data-list.html';
  });

  deleteButton?.addEventListener('click', () => {
    // Backend: заменить на удаление через API.
    App.showToast('Удалено (демо)', { variant: 'danger' });
    window.location.href = 'data-list.html';
  });

  cancelButton?.addEventListener('click', (event) => {
    event.preventDefault();
    window.location.href = 'data-list.html';
  });

  backButton?.addEventListener('click', (event) => {
    event.preventDefault();
    window.location.href = 'data-list.html';
  });

  document.addEventListener('DOMContentLoaded', () => {
    initForm();
    loadRecord();
  });
})();
