const API_BASE = '/api/v1';

function getToken() {
  return localStorage.getItem('auth_token');
}

function setToken(token) {
  if (token) localStorage.setItem('auth_token', token);
  else localStorage.removeItem('auth_token');
}

async function apiRequest(endpoint, options = {}) {
  const url = `${API_BASE}${endpoint}`;
  const token = getToken();

  const headers = {
    'Content-Type': 'application/json',
    ...(options.headers || {}),
  };
  if (token) headers['Authorization'] = `Bearer ${token}`;

  const config = { ...options, headers };
  const response = await fetch(url, config);

  if (options.responseType === 'blob') {
    if (!response.ok) throw new Error('Ошибка при скачивании файла');
    return await response.blob();
  }

  if (response.status === 204) return null;

  let data = null;
  try {
    data = await response.json();
  } catch (_) {
    // пустой ответ
  }

  if (!response.ok) {
    if (response.status === 403) {
      // токен просрочен/невалиден — уводим на страницу входа
      setToken(null);
      if (!window.location.pathname.endsWith('login.html')) {
        window.location.href = 'login.html';
      }
    }
    throw new Error((data && data.detail) || `Ошибка HTTP: ${response.status}`);
  }

  return data;
}

window.api = {
  get: (endpoint) => apiRequest(endpoint, { method: 'GET' }),
  post: (endpoint, body) =>
    apiRequest(endpoint, { method: 'POST', body: JSON.stringify(body ?? {}) }),
  download: (endpoint) => apiRequest(endpoint, { method: 'GET', responseType: 'blob' }),
  setToken,
  getToken,
};