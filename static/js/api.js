function getCookie(name) {
  const parts = document.cookie ? document.cookie.split('; ') : [];
  for (const part of parts) {
    if (part.startsWith(name + '=')) return decodeURIComponent(part.substring(name.length + 1));
  }
  return '';
}

async function apiFetch(url, options = {}) {
  const method = (options.method || 'GET').toUpperCase();
  const headers = options.headers || {};
  if (options.body && !(options.body instanceof FormData) && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json';
  }
  if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) {
    headers['X-CSRFToken'] = getCookie('csrftoken');
  }
  const response = await fetch(url, { ...options, method, headers, credentials: 'same-origin' });
  let data = null;
  const type = response.headers.get('content-type') || '';
  if (type.includes('application/json')) data = await response.json();
  if (!response.ok) {
    const error = new Error((data && (data.detail || JSON.stringify(data))) || 'Request failed');
    error.data = data;
    error.status = response.status;
    throw error;
  }
  return data;
}

function toast(message, type = 'success') {
  let stack = document.querySelector('.toast-stack');
  if (!stack) {
    stack = document.createElement('div');
    stack.className = 'toast-stack';
    stack.setAttribute('role', 'status');
    stack.setAttribute('aria-live', 'polite');
    stack.setAttribute('aria-atomic', 'false');
    document.body.appendChild(stack);
  }
  const node = document.createElement('div');
  node.className = 'toast ' + type;
  node.textContent = message;
  stack.appendChild(node);
  setTimeout(() => node.remove(), 4500);
}

function money(value, currency = 'usd') {
  const amount = Number(value || 0);
  return new Intl.NumberFormat(undefined, { style: 'currency', currency: currency.toUpperCase() }).format(amount);
}

function formatDate(value) {
  if (!value) return '';
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value));
}

window.EventoraAPI = { apiFetch, getCookie, toast, money, formatDate };
