document.addEventListener('DOMContentLoaded', async () => {
  const tableBody = document.getElementById('history-body');

  async function loadHistory() {
    tableBody.innerHTML =
      '<tr><td colspan="5" style="text-align:center;">Загрузка...</td></tr>';

    try {
      const reports = await window.api.get('/reports');

      if (!reports || reports.length === 0) {
        tableBody.innerHTML =
          '<tr><td colspan="5" style="text-align:center;">История пуста</td></tr>';
        return;
      }

      tableBody.innerHTML = reports
        .map((report) => {
          const date = new Date(report.created_at).toLocaleString('ru-RU', {
            day: '2-digit',
            month: '2-digit',
            year: 'numeric',
            hour: '2-digit',
            minute: '2-digit',
          });

          // В колонке "Сотрудник" — режим отчёта + число сотрудников,
          // в "Выгрузил" — кто создал
          const employeeCell = `${report.mode_title} (${report.employee_count})`;
          const uploadedBy = report.created_by_full_name || '—';
          const comment = report.comment || '—';

          return `
            <tr>
              <td>${date}</td>
              <td>${employeeCell}</td>
              <td>${uploadedBy}</td>
              <td>${comment}</td>
              <td>
                <button class="btn-download-icon" data-id="${report.id}" data-filename="${report.file_name || ''}" title="Скачать PDF">
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3"/>
                  </svg>
                </button>
              </td>
            </tr>`;
        })
        .join('');

      tableBody.querySelectorAll('.btn-download-icon').forEach((btn) => {
        btn.addEventListener('click', async () => {
          const id = btn.dataset.id;
          const filename = btn.dataset.filename;
          try {
            const blob = await window.api.download(`/reports/${id}/download`);
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = filename ? `${filename}.pdf` : 'report.pdf';
            document.body.appendChild(a);
            a.click();
            a.remove();
            window.URL.revokeObjectURL(url);
          } catch (error) {
            alert('Ошибка скачивания: ' + error.message);
          }
        });
      });
    } catch (error) {
      tableBody.innerHTML = `<tr><td colspan="5" style="text-align:center; color:#c34d4d;">Ошибка загрузки: ${error.message}</td></tr>`;
    }
  }

  await loadHistory();
});