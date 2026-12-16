document.addEventListener('DOMContentLoaded', () => {
  // Если уже есть токен — сразу на access.html
  if (window.api.getToken()) {
    window.location.href = 'access.html';
    return;
  }

  const form = document.getElementById('login-form');
  const emailInput = document.getElementById('login-email');
  const passwordInput = document.getElementById('login-password');
  const errorEl = document.getElementById('login-error');
  const submitBtn = document.getElementById('login-submit');

  // Дефолтный email подставляем только для удобства локальной разработки
  if (emailInput && !emailInput.value) emailInput.value = 'admin';

  function showError(message) {
    errorEl.textContent = message || '';
    errorEl.style.display = message ? 'block' : 'none';
  }

  if (form) {
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      showError(null);

      const email = emailInput.value.trim();
      const password = passwordInput.value.trim();

      if (!email || !password) {
        showError('Введите email и пароль');
        return;
      }

      submitBtn.disabled = true;
      submitBtn.textContent = 'Вход...';

      try {
        // На всякий случай инициализируем dev-пользователя (идемпотентно)
        try {
          await window.api.post('/auth/init', {});
        } catch (_) {
          // если ручка недоступна/уже создан — не мешаем логину
        }

        const res = await window.api.post('/auth/login', { email, password });

        if (!res || !res.token) {
          throw new Error('Сервер не вернул токен');
        }

        window.api.setToken(res.token);
        localStorage.setItem('user_full_name', res.full_name || email);

        window.location.href = 'access.html';
      } catch (error) {
        showError(error.message || 'Не удалось войти');
      } finally {
        submitBtn.disabled = false;
        submitBtn.textContent = 'Войти';
      }
    });
  }
});