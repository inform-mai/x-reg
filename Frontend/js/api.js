const API_BASE = 'http://localhost:8159/api/v1';

async function apiRequest(endpoint, options = {}) {
  const url = `${API_BASE}${endpoint}`;
  const config = {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    },
  };

  const response = await fetch(url, config);

  if (options.responseType === 'blob') {
    if (!response.ok) throw new Error('Ошибка при скачивании файла');
    return await response.blob();
  }

  if (response.status === 204) return null;

  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.detail || `Ошибка HTTP: ${response.status}`);
  }
  return data;
}

window.api = {
  get: (endpoint) => apiRequest(endpoint, { method: 'GET' }),
  post: (endpoint, body) =>
    apiRequest(endpoint, { method: 'POST', body: JSON.stringify(body ?? {}) }),
  download: (endpoint) => apiRequest(endpoint, { method: 'GET', responseType: 'blob' }),
};