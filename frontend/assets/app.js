/* =========================================================================
   CloudLab Manager — Shared frontend logic (app.js)
   Dipakai bersama oleh index.html, admin_dashboard.html, user_dashboard.html
   ========================================================================= */

const CloudLab = (() => {
  const API_BASE = 'http://localhost:5000';

  function setSession(token, role, username) {
    sessionStorage.setItem('cl_token', token);
    sessionStorage.setItem('cl_role', role);
    sessionStorage.setItem('cl_username', username);
  }

  function getToken() { return sessionStorage.getItem('cl_token'); }
  function getRole() { return sessionStorage.getItem('cl_role'); }
  function getUsername() { return sessionStorage.getItem('cl_username'); }

  function clearSession() {
    sessionStorage.removeItem('cl_token');
    sessionStorage.removeItem('cl_role');
    sessionStorage.removeItem('cl_username');
  }

  /** Redirect ke halaman login kalau belum ada token, atau kalau role
   *  tidak sesuai dengan halaman yang diminta. Dipanggil di tiap dashboard. */
  function guard(requiredRole) {
    const token = getToken();
    if (!token) {
      window.location.href = 'index.html';
      return false;
    }
    if (requiredRole && getRole() !== requiredRole) {
      window.location.href = getRole() === 'admin' ? 'admin_dashboard.html' : 'user_dashboard.html';
      return false;
    }
    return true;
  }

  /** Wrapper fetch yang otomatis menyisipkan header Authorization dan
   *  menangani sesi kedaluwarsa (401) dengan redirect ke login. */
  async function apiFetch(path, options = {}) {
    const headers = options.headers || {};
    headers['Authorization'] = `Bearer ${getToken()}`;

    const res = await fetch(`${API_BASE}${path}`, { ...options, headers });

    if (res.status === 401) {
      clearSession();
      window.location.href = 'index.html';
      throw new Error('Sesi berakhir, silakan login kembali.');
    }
    return res;
  }

  function toast(message, type = 'success') {
    const el = document.createElement('div');
    el.className = `toast ${type}`;
    el.textContent = message;
    document.body.appendChild(el);
    requestAnimationFrame(() => el.classList.add('show'));
    setTimeout(() => {
      el.classList.remove('show');
      setTimeout(() => el.remove(), 250);
    }, 3200);
  }

  function formatBytes(bytes) {
    if (bytes === 0) return '0 B';
    const units = ['B', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(1024));
    return `${(bytes / Math.pow(1024, i)).toFixed(1)} ${units[i]}`;
  }

  /** Mencegah HTML/JS asing (nama file, nama instance, dsb) dieksekusi saat
   *  disisipkan lewat innerHTML — pertahanan dasar terhadap XSS. */
  function escapeHtml(str) {
    const div = document.createElement('div');
    div.textContent = String(str ?? '');
    return div.innerHTML;
  }

  /** Label aksi riwayat aktivitas dalam Bahasa Indonesia yang mudah dibaca. */
  const ACTION_LABELS = {
    login: 'Login', logout: 'Logout', register: 'Registrasi akun',
    deploy_instance: 'Deploy instance', start_instance: 'Start instance',
    stop_instance: 'Stop instance', reboot_instance: 'Reboot instance',
    terminate_instance: 'Terminate instance', upload_file: 'Unggah file',
    download_file: 'Unduh file', delete_file: 'Hapus file',
  };

  function renderActivityLog(logs, container, { showUser = false } = {}) {
    if (!logs || logs.length === 0) {
      container.innerHTML = `<div class="empty-state">Belum ada aktivitas tercatat.</div>`;
      return;
    }
    container.innerHTML = logs.map(log => `
      <div class="activity-item">
        <div class="activity-main">
          <span class="activity-action">${escapeHtml(ACTION_LABELS[log.action] || log.action)}</span>
          ${log.detail ? `<span class="activity-detail">${escapeHtml(log.detail)}</span>` : ''}
        </div>
        <div class="activity-meta">
          ${showUser ? `<div class="activity-user">${escapeHtml(log.username)}</div>` : ''}
          <div class="activity-time">${escapeHtml(log.created_at)}</div>
        </div>
      </div>
    `).join('');
  }

  /** Health-check koneksi backend, dipakai di setiap dashboard untuk
   *  menampilkan indikator status di topbar. */
  async function checkHealth(dotEl, labelEl) {
    try {
      const res = await fetch(`${API_BASE}/api/health`);
      if (res.ok) {
        dotEl.className = 'dot';
        labelEl.textContent = 'Backend terhubung';
      } else throw new Error();
    } catch {
      dotEl.className = 'dot offline';
      labelEl.textContent = 'Backend tidak terjangkau';
    }
  }

  async function logout() {
    try {
      await apiFetch('/api/logout', { method: 'POST' });
    } catch (e) {
      /* abaikan error saat logout */
    }
    clearSession();
    window.location.href = 'index.html';
  }

  return {
    API_BASE, setSession, getToken, getRole, getUsername, clearSession, guard,
    apiFetch, toast, formatBytes, escapeHtml, renderActivityLog, checkHealth, logout,
  };
})();
