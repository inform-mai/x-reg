document.addEventListener('DOMContentLoaded', async () => {
  // Защита: если мы не на login.html и токена нет — на логин
  const isLoginPage = window.location.pathname.endsWith('login.html');
  if (!isLoginPage && window.api && !window.api.getToken()) {
    window.location.href = 'login.html';
    return;
  }

  const placeholder = document.getElementById('header-placeholder');
  if (!placeholder) return;

  placeholder.innerHTML =
    '<div style="text-align: center; padding: 10px; color: #888; font-size: 14px;">Загрузка шапки...</div>';

  const slowLoadingTimer = setTimeout(() => {
    placeholder.innerHTML =
      '<div style="text-align: center; padding: 10px; color: #888; font-size: 14px;">Загрузка занимает больше времени, чем обычно...</div>';
  }, 2000);

  try {
    const response = await fetch('partials/header.html');
    if (!response.ok) {
      throw new Error(`Ошибка HTTP: ${response.status} ${response.statusText}`);
    }
    const html = await response.text();
    clearTimeout(slowLoadingTimer);
    placeholder.innerHTML = html;
    initProfileDropdown();
  } catch (error) {
    console.error('Не удалось загрузить шапку:', error);
    clearTimeout(slowLoadingTimer);
    placeholder.innerHTML = `
      <div style="text-align: center; padding: 10px; color: #e74c3c; font-size: 14px; background-color: #fdf2f2; border-bottom: 1px solid #f5c6cb;">
        !Не удалось загрузить шапку. Пожалуйста, обновите страницу.
      </div>
    `;
  }
});

function initProfileDropdown() {
  const btn = document.getElementById('profile-btn');
  const dropdown = document.getElementById('profile-dropdown');
  const logoutBtn = document.getElementById('logout-btn');

  // Подставим имя пользователя в аватар, если есть
  const savedName = localStorage.getItem('user_full_name');
  if (savedName) {
    const avatar = document.querySelector('.avatar');
    if (avatar) {
      avatar.textContent = savedName.trim().charAt(0).toUpperCase() || 'U';
    }
  }

  if (btn && dropdown) {
    btn.addEventListener('click', (e) => {
      e.stopPropagation();
      dropdown.classList.toggle('show');
    });

    document.addEventListener('click', (e) => {
      if (!btn.contains(e.target) && !dropdown.contains(e.target)) {
        dropdown.classList.remove('show');
      }
    });
  }

  if (logoutBtn) {
    logoutBtn.addEventListener('click', async (e) => {
      e.preventDefault();
      const confirmed = confirm('Выйти из системы?');
      if (!confirmed) return;

      try {
        await window.api.post('/auth/logout', {});
      } catch (err) {
        console.warn('Не удалось выполнить logout на сервере:', err.message);
      }

      window.api.setToken(null);
      localStorage.removeItem('user_full_name');
      window.location.href = 'login.html';
    });
  }
}