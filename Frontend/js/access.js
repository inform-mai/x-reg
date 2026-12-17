document.addEventListener('DOMContentLoaded', async () => {
  const tableBody = document.getElementById('table-body');
  const filterBtns = document.querySelectorAll('.filter-btn');
  const searchInput = document.getElementById('search-input');

  let currentFilter = '';
  let currentSearch = '';
  let searchTimeout = null;
  let pendingAction = null;
  let employees = [];
  let currentReportId = null;
  let currentReportFileName = null;

  // === Загрузка модалок ===
  async function loadModals() {
    try {
      const res = await fetch('partials/modals/access-modals.html');
      if (!res.ok) throw new Error('Ошибка загрузки модальных окон');
      const html = await res.text();
      document.getElementById('modals-placeholder').innerHTML = html;
      initModalsLogic();
    } catch (e) {
      console.error('Не удалось загрузить модальные окна:', e);
    }
  }

  // === Загрузка сотрудников с бэкенда ===
  async function fetchEmployees() {
    tableBody.innerHTML =
      '<tr><td colspan="7" style="text-align:center;">Загрузка...</td></tr>';
    try {
      const params = new URLSearchParams();
      if (currentFilter) params.append('access_status', currentFilter);
      if (currentSearch.trim()) params.append('q', currentSearch.trim());

      const query = params.toString();
      const data = await window.api.get(`/employees${query ? '?' + query : ''}`);

      employees = data.items || [];
      renderTable();
      updateCounters(data.counts_by_status || {});
    } catch (error) {
      tableBody.innerHTML = `<tr><td colspan="7" style="text-align:center; color:#c34d4d;">Ошибка загрузки: ${error.message}</td></tr>`;
    }
  }

  // === Рендер таблицы ===
  function renderTable() {
    if (!employees.length) {
      tableBody.innerHTML =
        '<tr><td colspan="7" style="text-align:center;">Ничего не найдено</td></tr>';
      return;
    }

    tableBody.innerHTML = employees
      .map(
        (emp) => `
      <tr>
        <td data-label="ФИО">${emp.full_name}</td>
        <td data-label="Должность">${emp.position || '—'}</td>
        <td data-label="Отдел">${emp.department_title || '—'}</td>
        <td data-label="Телефон">${emp.phone || '—'}</td>
        <td data-label="E-mail">${emp.email || '—'}</td>
        <td data-label="Учетная запись">${renderAccountCell(emp)}</td>
        <td data-label="Доступ">${renderAccessCell(emp)}</td>
      </tr>`
      )
      .join('');
  }

  // Колонка «Учетная запись» — статус + точечное действие по статусу
  function renderAccountCell(emp) {
    const id = emp.id;

    switch (emp.access_status) {
      case 'need_revoke':
        return `
          <span class="status-badge status-red">Увольнение</span>
          <button class="btn-action btn-action-danger" data-action="revoke" data-id="${id}">Удалить</button>
        `;
      case 'need_grant':
        return `
          <span class="status-badge status-blue">Прием</span>
          <button class="btn-action btn-action-blue" data-action="grant" data-id="${id}">Добавить</button>
        `;
      case 'actual':
        return `<span class="status-badge status-green">Актуальная УЗ</span>`;
      case 'blacklisted':
        return `<span class="status-badge status-gray">Исключен из списка</span>`;
      case 'revoked':
        return `<span class="status-badge status-gray">Отозвана</span>`;
      default:
        return `<span class="status-badge">${emp.access_status_title || emp.access_status}</span>`;
    }
  }

  // Колонка «Доступ» — Исключить / Вернуть
  function renderAccessCell(emp) {
    const id = emp.id;

    if (emp.access_status === 'blacklisted') {
      return `<button class="btn-action btn-action-success" data-action="restore" data-id="${id}">Вернуть</button>`;
    }

    return `<button class="btn-action btn-action-danger" data-action="blacklist" data-id="${id}">Исключить</button>`;
  }

  // === Счётчики из бэкенда ===
  function updateCounters(counts) {
    const total = Object.values(counts).reduce((a, b) => a + b, 0);

    filterBtns.forEach((btn) => {
      const status = btn.dataset.status;
      const baseText = btn.textContent.split('(')[0].trim();

      let count = 0;
      if (status === '') count = total;
      else if (counts[status] !== undefined) count = counts[status];

      btn.textContent = `${baseText} (${count})`;
    });
  }

  // === Отчёт (массовый): шаг 1 → шаг 2 → скачивание ===
  function openReportModal() {
    pendingAction = { action: 'report' };
    document.getElementById('modal-create-report').style.display = 'flex';
  }

  function openReportPreview(reportDetails) {
    const titleEl = document.getElementById('report-preview-title');
    const metaEl = document.getElementById('report-preview-meta');
    const bodyEl = document.getElementById('report-preview-body');

    titleEl.textContent = `Приложение к служебной записке — ${reportDetails.mode_title}`;
    metaEl.textContent = `${reportDetails.file_name} · ${reportDetails.employee_count} сотр. · ${new Date(reportDetails.created_at).toLocaleString('ru-RU')}`;

    if (!reportDetails.items || !reportDetails.items.length) {
      bodyEl.innerHTML =
        '<tr><td colspan="5" style="text-align:center;">В отчёте нет записей</td></tr>';
    } else {
      bodyEl.innerHTML = reportDetails.items
        .map(
          (it) => `
        <tr>
          <td>${it.full_name}</td>
          <td>${it.position || '—'}</td>
          <td>${it.email || '—'}</td>
          <td>${it.phone || '—'}</td>
          <td>${it.action_title}</td>
        </tr>`
        )
        .join('');
    }

    document.getElementById('modal-report-preview').style.display = 'flex';
  }

  async function downloadReportFile(reportId, fileName) {
    const blob = await window.api.download(`/reports/${reportId}/download`);
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = fileName ? `${fileName}.pdf` : 'report.pdf';
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  }

  // === Логика модалок и кнопок ===
  function initModalsLogic() {
    const btnCreateReport = document.getElementById('btn-create-report');
    if (btnCreateReport) {
      btnCreateReport.addEventListener('click', openReportModal);
    }

    const btnDownloadTop = document.getElementById('btn-download-top');
    if (btnDownloadTop) {
      btnDownloadTop.addEventListener('click', async () => {
        if (!currentReportId) {
          alert('Сначала сформируйте список для допуска');
          return;
        }
        try {
          await downloadReportFile(currentReportId, currentReportFileName);
        } catch (e) {
          alert('Ошибка скачивания: ' + e.message);
        }
      });
    }

    // Клики по кнопкам в таблице
    tableBody.addEventListener('click', async (e) => {
      const btn = e.target.closest('.btn-action');
      if (!btn) return;

      const id = btn.dataset.id;
      const action = btn.dataset.action;
      const emp = employees.find((x) => x.id === id);
      pendingAction = { id, action, emp };

      if (action === 'blacklist') {
        document.getElementById('modal-blacklist-name').textContent = emp.full_name;
        document.getElementById('modal-blacklist').style.display = 'flex';
      } else if (action === 'restore') {
        document.getElementById('modal-restore-name').textContent = emp.full_name;
        document.getElementById('modal-restore').style.display = 'flex';
      } else if (action === 'grant') {
        try {
          await window.api.post(`/employees/${id}/grant`);
          await fetchEmployees();
        } catch (error) {
          alert('Ошибка: ' + error.message);
        }
      } else if (action === 'revoke') {
        try {
          await window.api.post(`/employees/${id}/revoke`);
          await fetchEmployees();
        } catch (error) {
          alert('Ошибка: ' + error.message);
        }
      }
    });

    // Закрытие модалок
    document.querySelectorAll('.modal .btn-cancel, .modal .modal-close').forEach((btn) => {
      btn.addEventListener('click', () => {
        btn.closest('.modal').style.display = 'none';
      });
    });

    // Подтверждение blacklist / restore (точечные)
    document.querySelectorAll('.modal .btn-confirm[data-action]').forEach((btn) => {
      btn.addEventListener('click', async () => {
        if (!pendingAction) return;
        const { id, action } = pendingAction;
        const modal = btn.closest('.modal');
        try {
          if (action === 'blacklist') {
            const reasonEl = document.getElementById('blacklist-reason');
            const reason = reasonEl ? reasonEl.value.trim() : null;
            await window.api.post(`/employees/${id}/blacklist`, { reason });
            modal.style.display = 'none';
            await fetchEmployees();
          } else if (action === 'restore') {
            await window.api.post(`/employees/${id}/restore`);
            modal.style.display = 'none';
            await fetchEmployees();
          }
        } catch (error) {
          alert('Ошибка: ' + error.message);
        }
      });
    });

    // Создать отчёт (шаг 1)
    const btnConfirmCreate = document.getElementById('btn-confirm-create-report');
    if (btnConfirmCreate) {
      btnConfirmCreate.addEventListener('click', async () => {
        const modal = btnConfirmCreate.closest('.modal');
        try {
          const modeEl = document.querySelector('input[name="report-mode"]:checked');
          const mode = modeEl ? modeEl.value : 'changes_only';
          const commentEl = document.getElementById('report-comment');
          const comment = commentEl ? commentEl.value.trim() || null : null;

          btnConfirmCreate.disabled = true;
          const report = await window.api.post('/reports', { mode, comment });
          currentReportId = report.id;
          currentReportFileName = report.file_name;

          const details = await window.api.get(`/reports/${report.id}`);
          modal.style.display = 'none';
          openReportPreview(details);

          await fetchEmployees();
        } catch (error) {
          alert('Ошибка формирования отчёта: ' + error.message);
        } finally {
          btnConfirmCreate.disabled = false;
        }
      });
    }

    // Скачать PDF (шаг 2)
    const btnDownloadReport = document.getElementById('btn-download-report');
    if (btnDownloadReport) {
      btnDownloadReport.addEventListener('click', async () => {
        if (!currentReportId) return;
        try {
          await downloadReportFile(currentReportId, currentReportFileName);
        } catch (error) {
          alert('Ошибка скачивания: ' + error.message);
        }
      });
    }
  }

  // === Фильтры ===
  filterBtns.forEach((btn) => {
    btn.addEventListener('click', () => {
      filterBtns.forEach((b) => b.classList.remove('active'));
      btn.classList.add('active');
      currentFilter = btn.dataset.status;
      fetchEmployees();
    });
  });

  // === Поиск ===
  if (searchInput) {
    searchInput.addEventListener('input', (e) => {
      clearTimeout(searchTimeout);
      currentSearch = e.target.value;
      searchTimeout = setTimeout(() => fetchEmployees(), 300);
    });
  }

  // === Инициализация ===
  await loadModals();
  await fetchEmployees();
});