/**
 * Глобален десен sidebar — Home, Welcome, режими, нива на ароми, профил.
 */
(function () {
  const NO_SIDEBAR = ['/login', '/register'];
  const path = window.location.pathname;

  if (NO_SIDEBAR.some((p) => path === p || path.startsWith(p + '?'))) return;
  if (document.querySelector('.app-sidebar')) return;

  const PAGE_MAP = {
    '/': 'home',
    '/manual': 'manual',
    '/queue': 'queue',
    '/color': 'color',
    '/emotion': 'emotion',
    '/object': 'object',
    '/profile': 'profile',
  };

  const MODES = [
    { href: '/manual', page: 'manual', icon: '✋', label: 'Ръчен' },
    { href: '/queue', page: 'queue', icon: '⏱', label: 'Сценарий' },
    { href: '/color', page: 'color', icon: '🎨', label: 'Цвят' },
    { href: '/emotion', page: 'emotion', icon: '😊', label: 'Емоция' },
    { href: '/object', page: 'object', icon: '📦', label: 'Обект' },
  ];

  const DEFAULT_AROMAS = {
    1: 'Lavender', 2: 'Lemon', 3: 'Frankincense', 4: 'Peppermint',
    5: 'Rose', 6: 'Eucalyptus', 7: 'Grapefruit', 8: 'Cinnamon',
  };

  function wrapApp() {
    const shell = document.createElement('div');
    shell.className = 'app-shell';

    const main = document.createElement('div');
    main.className = 'app-main';

    const nodes = [...document.body.childNodes];
    nodes.forEach((n) => main.appendChild(n));

    shell.appendChild(main);
    document.body.appendChild(shell);
    return { shell, main };
  }

  function linkClass(page) {
    return 'sidebar-link' + (PAGE_MAP[path] === page ? ' active' : '');
  }

  function buildSidebar() {
    const aside = document.createElement('aside');
    aside.className = 'app-sidebar';
    aside.setAttribute('aria-label', 'Навигация');

    const modeLinks = MODES.map(
      (m) =>
        `<a href="${m.href}" class="${linkClass(m.page)}">
          <span class="sidebar-link-icon">${m.icon}</span>
          <span>${m.label}</span>
        </a>`
    ).join('');

    aside.innerHTML = `
      <div class="sidebar-brand">S.Y.N.A.P.S.<span>E</span></div>

      <div class="sidebar-welcome">
        <span class="sidebar-welcome-label">Welcome</span>
        <strong class="sidebar-welcome-name" id="sidebarUserName">Потребител</strong>
      </div>

      <nav class="sidebar-nav">
        <div class="sidebar-section-title">Menu</div>
        <a href="/" class="${linkClass('home')}">
          <span class="sidebar-link-icon">🏠</span>
          <span>Home</span>
        </a>

        <div class="sidebar-section-title">Choose your mode</div>
        <div class="sidebar-modes">${modeLinks}</div>

        <a href="/profile" class="${linkClass('profile')}">
          <span class="sidebar-link-icon">👤</span>
          <span>Профил</span>
        </a>
      </nav>

      <div class="sidebar-footer">
        <div class="sidebar-footer-actions">
          <button type="button" class="sidebar-btn" id="sidebarThemeBtn" title="Тема">☀️</button>
          <button type="button" class="sidebar-btn sidebar-btn-logout" id="sidebarLogoutBtn">Изход</button>
        </div>
      </div>
    `;

    const { shell } = wrapApp();
    shell.insertBefore(aside, shell.firstChild);

    // Mobile drawer: ☰ button + dimmed backdrop
    const toggle = document.createElement('button');
    toggle.type = 'button';
    toggle.className = 'sidebar-toggle';
    toggle.setAttribute('aria-label', 'Меню');
    toggle.textContent = '☰';
    const backdrop = document.createElement('div');
    backdrop.className = 'sidebar-backdrop';
    shell.appendChild(backdrop);
    shell.appendChild(toggle);

    const setOpen = (open) => {
      shell.classList.toggle('sidebar-open', open);
      toggle.textContent = open ? '✕' : '☰';
    };
    toggle.addEventListener('click', () => setOpen(!shell.classList.contains('sidebar-open')));
    backdrop.addEventListener('click', () => setOpen(false));
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape') setOpen(false); });
    return aside;
  }

  function getAromaName(id) {
    if (window.SynapseAromas && typeof SynapseAromas.get === 'function') {
      return SynapseAromas.get(id);
    }
    return DEFAULT_AROMAS[id];
  }

  async function refreshLevels() {
    const dot = document.getElementById('sidebarStatusDot');
    const text = document.getElementById('sidebarStatusText');
    if (!dot || !text) return;

    try {
      if (window.SynapseAromas && SynapseAromas.load) await SynapseAromas.load();
      const r = await fetch('/api/levels');
      if (!r.ok) throw new Error('levels');
      const levels = await r.json();

      for (let i = 1; i <= 8; i++) {
        const row = document.querySelector('.sidebar-level-item[data-id="' + i + '"]');
        if (!row) continue;
        const data = levels[i] || levels[String(i)];
        const pct = data ? Math.round(data.percentage) : 100;
        const status = data ? data.status : 'ok';

        row.querySelector('.sidebar-level-name').textContent = getAromaName(i);
        const fill = row.querySelector('.sidebar-level-fill');
        fill.style.width = pct + '%';
        fill.className = 'sidebar-level-fill' +
          (status === 'warning' ? ' warning' : status === 'blocked' ? ' blocked' : '');
        row.querySelector('.sidebar-level-pct').textContent = pct + '%';
      }

      dot.classList.remove('offline');
      text.textContent = 'Online · ' + new Date().toLocaleTimeString('bg-BG', { hour: '2-digit', minute: '2-digit' });
    } catch (_) {
      dot.classList.add('offline');
      text.textContent = 'Offline';
    }
  }

  async function loadUser() {
    const el = document.getElementById('sidebarUserName');
    const headerPill = document.getElementById('userPill');
    try {
      const r = await fetch('/api/auth/me');
      if (!r.ok) return;
      const d = await r.json();
      const name = d.full_name || d.username || 'Потребител';
      if (el) el.textContent = name;
      if (headerPill) headerPill.textContent = name;
    } catch (_) {}
  }

  function bindTheme() {
    const btn = document.getElementById('sidebarThemeBtn');
    const pageBtn = document.getElementById('themeToggle');
    const root = document.documentElement;

    function syncIcon() {
      const dark = root.getAttribute('data-theme') === 'dark';
      const icon = dark ? '☀️' : '🌙';
      if (btn) btn.textContent = icon;
      const pageIcon = document.getElementById('themeIcon');
      if (pageIcon) pageIcon.textContent = icon;
    }

    function toggle() {
      const next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
      root.setAttribute('data-theme', next);
      localStorage.setItem('synapse-theme', next);
      syncIcon();
    }

    syncIcon();
    if (btn) btn.addEventListener('click', toggle);
    if (pageBtn) pageBtn.addEventListener('click', toggle);
  }

  function bindLogout() {
    const btn = document.getElementById('sidebarLogoutBtn');
    const pageBtn = document.getElementById('logoutBtn');
    async function logout() {
      await fetch('/api/auth/logout', { method: 'POST' });
      window.location.href = '/login';
    }
    if (btn) btn.addEventListener('click', logout);
    if (pageBtn) pageBtn.addEventListener('click', logout);
  }

  buildSidebar();
  loadUser();
  refreshLevels();
  bindTheme();
  bindLogout();
  setInterval(refreshLevels, 8000);
})();
