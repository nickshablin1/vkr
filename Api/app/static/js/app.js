(() => {
  const THEME_KEY = 'appTheme';
  const DEFAULT_THEME = 'light';

  const App = {
    getTheme() {
      return document.documentElement.getAttribute('data-bs-theme') || DEFAULT_THEME;
    },
    setTheme(theme) {
      applyTheme(theme);
    },
    toggleTheme() {
      applyTheme(App.getTheme() === 'dark' ? 'light' : 'dark');
    },
    getQueryParams() {
      return Object.fromEntries(new URLSearchParams(window.location.search));
    },
    formatNumber(value) {
      return new Intl.NumberFormat('ru-RU').format(value);
    },
    formatDate(dateStr) {
      if (!dateStr) return '';
      const [year, month, day] = dateStr.split('-');
      return [day, month, year].join('.');
    },
    showToast(message, options = {}) {
      const container = ensureToastContainer();
      const toast = document.createElement('div');
      const variant = options.variant || 'primary';
      toast.className = `toast align-items-center text-bg-${variant} border-0`;
      toast.setAttribute('role', 'alert');
      toast.setAttribute('aria-live', 'assertive');
      toast.setAttribute('aria-atomic', 'true');

      const body = document.createElement('div');
      body.className = 'toast-body';
      body.textContent = message;

      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'btn-close btn-close-white me-2 m-auto';
      button.setAttribute('data-bs-dismiss', 'toast');
      button.setAttribute('aria-label', 'Close');

      const wrapper = document.createElement('div');
      wrapper.className = 'd-flex';
      wrapper.appendChild(body);
      wrapper.appendChild(button);
      toast.appendChild(wrapper);
      container.appendChild(toast);

      const toastInstance = new bootstrap.Toast(toast, {
        delay: options.delay || 2200
      });
      toastInstance.show();

      toast.addEventListener('hidden.bs.toast', () => {
        toast.remove();
      });
    }
  };

  function applyTheme(theme) {
    const nextTheme = theme === 'dark' ? 'dark' : 'light';
    document.documentElement.setAttribute('data-bs-theme', nextTheme);
    localStorage.setItem(THEME_KEY, nextTheme);
    updateThemeControls(nextTheme);
  }

  function updateThemeControls(theme) {
    const label = theme === 'dark' ? 'Тема: Темная' : 'Тема: Светлая';
    document.querySelectorAll('.js-theme-toggle').forEach((btn) => {
      btn.textContent = label;
      btn.setAttribute('aria-pressed', theme === 'dark');
    });
    document.querySelectorAll('.js-theme-switch').forEach((input) => {
      input.checked = theme === 'dark';
    });
    document.querySelectorAll('.js-theme-label').forEach((el) => {
      el.textContent = theme === 'dark' ? 'Темная' : 'Светлая';
    });
  }

  function initThemeControls() {
    document.addEventListener('click', (event) => {
      const button = event.target.closest('.js-theme-toggle');
      if (!button) return;
      App.toggleTheme();
    });

    document.querySelectorAll('.js-theme-switch').forEach((input) => {
      input.addEventListener('change', () => {
        App.setTheme(input.checked ? 'dark' : 'light');
      });
    });
  }

  function setActiveNav() {
    const path = window.location.pathname.replace(/\/+$/, '');
    const page = path.split('/').pop();
    const map = {
      '': 'dashboard',
      'dashboard.html': 'dashboard',
      'reports.html': 'reports',
      'data-list': 'data',
      'data-list.html': 'data',
      'data-new.html': 'data',
      'data-edit.html': 'data',
      'settings': 'settings',
      'settings.html': 'settings'
    };
    const activeKey = map[page];
    if (!activeKey) return;

    document.querySelectorAll('[data-nav]').forEach((link) => {
      if (link.dataset.nav === activeKey) {
        link.classList.add('active');
      }
    });
  }

  function initLoginForm() {
    const form = document.querySelector('[data-login-form]');
    if (!form) return;
    const loginInput = form.querySelector('#login');
    const passwordInput = form.querySelector('#password');
    const submitButton = form.querySelector('button[type="submit"]');
    const submitLabel = submitButton ? submitButton.textContent : '';

    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      const login = loginInput ? loginInput.value.trim() : '';
      const password = passwordInput ? passwordInput.value : '';

      if (!login || !password) {
        App.showToast('Введите логин и пароль', { variant: 'warning' });
        return;
      }

      if (submitButton) {
        submitButton.disabled = true;
        submitButton.textContent = 'Входим...';
      }

      try {
        const response = await fetch('/v1/users/login', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json'
          },
          body: JSON.stringify({ login, password })
        });

        const contentType = response.headers.get('content-type') || '';
        const payload = contentType.includes('application/json') ? await response.json() : null;

        if (!response.ok || !payload || payload.success !== true) {
          const message = payload?.detail || payload?.message || 'Ошибка авторизации';
          App.showToast(message, { variant: 'danger' });
          return;
        }

        const userLogin = payload?.user?.login || login;
        if (userLogin) {
          localStorage.setItem('authLogin', userLogin);
        }
        const userFullName = payload?.user?.full_name;
        if (userFullName) {
          localStorage.setItem('authFullName', userFullName);
        }
        const userRole = payload?.user?.role;
        if (userRole) {
          localStorage.setItem('authRole', userRole);
        }


        window.location.href = '/';
      } catch (error) {
        App.showToast('Не удалось связаться с сервером', { variant: 'danger' });
      } finally {
        if (submitButton) {
          submitButton.disabled = false;
          submitButton.textContent = submitLabel;
        }
      }
    });
  }

  function ensureToastContainer() {
    let container = document.querySelector('#toast-container');
    if (!container) {
      container = document.createElement('div');
      container.id = 'toast-container';
      container.className = 'toast-container position-fixed bottom-0 end-0 p-3';
      document.body.appendChild(container);
    }
    return container;
  }

  function updateStickyOffset() {
    const topbar = document.querySelector('.app-topbar');
    if (!topbar) return;
    document.documentElement.style.setProperty('--app-topbar-offset', `${topbar.offsetHeight}px`);
  }

  function populateUserProfile() {
    const name = localStorage.getItem('authFullName')
      || localStorage.getItem('authLogin')
      || '—';
    const role = localStorage.getItem('authRole') || '—';

    document.querySelectorAll('[data-user-name]').forEach((el) => {
      el.textContent = name;
    });
    document.querySelectorAll('[data-user-role]').forEach((el) => {
      el.textContent = role;
    });
  }

  document.addEventListener('DOMContentLoaded', () => {
    const savedTheme = localStorage.getItem(THEME_KEY) || DEFAULT_THEME;
    applyTheme(savedTheme);
    initThemeControls();
    setActiveNav();
    initLoginForm();
    populateUserProfile();
    updateStickyOffset();
    window.addEventListener('resize', updateStickyOffset);
  });

  window.App = App;
})();
