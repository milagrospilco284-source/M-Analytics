let token = localStorage.getItem('m_analytics_token') || null;
let currentUser = null;
let clientesCache = [];

const viewNames = {
  'view-stats': 'Panel Gerencia',
  'view-predict': 'Evaluar Riesgo',
  'view-clientes': 'Base Clientes',
  'view-history': 'Historial',
  'view-users': 'Equipo y Roles',
};

function tagClass(estado) {
  if (estado === 'Fiel') return 'Fiel';
  if (estado === 'En duda') return 'duda';
  return 'baja';
}

function showToast(msg) {
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.classList.remove('hidden');
  clearTimeout(window.__toastTimer);
  window.__toastTimer = setTimeout(() => el.classList.add('hidden'), 3200);
}

function fillDemo(username, password) {
  showAuthTab('login');
  document.getElementById('login-username').value = username;
  document.getElementById('login-password').value = password;
}

function showAuthTab(tab) {
  const isLogin = tab === 'login';
  document.getElementById('tab-login').classList.toggle('active', isLogin);
  document.getElementById('tab-register').classList.toggle('active', !isLogin);
  document.getElementById('login-form').classList.toggle('hidden', !isLogin);
  document.getElementById('register-form').classList.toggle('hidden', isLogin);
  document.getElementById('auth-heading').textContent = isLogin ? 'Iniciar sesión' : 'Crear cuenta';
  document.getElementById('auth-sub').textContent = isLogin
    ? 'Ingresa tus credenciales para acceder al panel.'
    : 'Regístrate para evaluar el riesgo de tus clientes.';
  document.getElementById('auth-error').classList.add('hidden');
}

async function apiFetch(url, options = {}) {
  const headers = { 'Content-Type': 'application/json', ...(options.headers || {}) };
  if (token) headers['Authorization'] = `Bearer ${token}`;
  const res = await fetch(url, { ...options, headers });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || 'Error en la solicitud');
  return data;
}

async function handleLogin(e) {
  e.preventDefault();
  const errEl = document.getElementById('auth-error');
  errEl.classList.add('hidden');
  try {
    const data = await apiFetch('/login', {
      method: 'POST',
      body: JSON.stringify({
        username: document.getElementById('login-username').value.trim(),
        password: document.getElementById('login-password').value,
      }),
    });
    token = data.access_token;
    localStorage.setItem('m_analytics_token', token);
    currentUser = data.user;
    enterApp();
  } catch (err) {
    errEl.textContent = err.message;
    errEl.classList.remove('hidden');
  }
}

async function handleRegister(e) {
  e.preventDefault();
  const errEl = document.getElementById('auth-error');
  errEl.classList.add('hidden');
  try {
    await apiFetch('/register', {
      method: 'POST',
      body: JSON.stringify({
        full_name: document.getElementById('reg-fullname').value.trim(),
        username: document.getElementById('reg-username').value.trim(),
        password: document.getElementById('reg-password').value,
      }),
    });
    showToast('Cuenta creada. Ahora puedes iniciar sesión.');
    showAuthTab('login');
  } catch (err) {
    errEl.textContent = err.message;
    errEl.classList.remove('hidden');
  }
}

function logout() {
  token = null;
  currentUser = null;
  localStorage.removeItem('m_analytics_token');
  document.getElementById('app-screen').classList.add('hidden');
  document.getElementById('auth-screen').classList.remove('hidden');
}

function enterApp() {
  document.getElementById('auth-screen').classList.add('hidden');
  document.getElementById('app-screen').classList.remove('hidden');

  const isAdmin = currentUser.role === 'admin';
  const displayName = currentUser.full_name || currentUser.username;
  document.getElementById('sidebar-name').textContent = displayName;
  document.getElementById('sidebar-username').textContent = '@' + currentUser.username;
  document.getElementById('sidebar-avatar').textContent = displayName.charAt(0).toUpperCase();

  const badge = document.getElementById('role-badge');
  badge.textContent = isAdmin ? 'Administrador' : 'Ejecutivo';
  badge.className = 'role-pill ' + (isAdmin ? 'admin' : 'user');

  document.querySelectorAll('.admin-only').forEach(el => {
    el.classList.toggle('hidden', !isAdmin);
  });

  document.getElementById('clientes-subtitle').textContent = isAdmin
    ? 'Administra (crea, edita o elimina) los clientes históricos utilizados por el modelo KNN.'
    : 'Vista de solo lectura de los clientes históricos utilizados por el modelo KNN.';

  document.getElementById('history-title').textContent = isAdmin
    ? 'Historial Global de Evaluaciones'
    : 'Mi Historial de Evaluaciones';
  document.getElementById('history-subtitle').textContent = isAdmin
    ? 'Auditoría completa de las predicciones realizadas por todo el equipo.'
    : 'Registro privado de las predicciones ejecutadas con tu cuenta.';

  if (isAdmin) {
    switchView('view-stats', document.querySelector('[data-view="view-stats"]'));
    loadStats();
    loadUsers();
  } else {
    switchView('view-predict', document.querySelector('[data-view="view-predict"]'));
  }

  loadClientes();
  loadHistory();
}

function switchView(viewId, btn) {
  document.querySelectorAll('.view').forEach(v => v.classList.add('hidden'));
  document.getElementById(viewId).classList.remove('hidden');
  document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
  if (btn) btn.classList.add('active');
  document.getElementById('topbar-view-name').textContent = viewNames[viewId] || 'M-Analytics';
}

async function handlePredict(e) {
  e.preventDefault();
  try {
    const data = await apiFetch('/churn/predecir', {
      method: 'POST',
      body: JSON.stringify({
        antiguedad_meses: parseFloat(document.getElementById('p-ant').value),
        tickets_soporte: parseFloat(document.getElementById('p-tkt').value),
        uso_mensual_hrs: parseFloat(document.getElementById('p-uso').value),
        pago_mensual: parseFloat(document.getElementById('p-pago').value),
        k: parseInt(document.getElementById('p-k').value, 10),
        metrica: document.getElementById('p-metrica').value,
      }),
    });
    document.getElementById('predict-empty').classList.add('hidden');
    document.getElementById('predict-result').classList.remove('hidden');

    const banner = document.getElementById('result-banner');
    banner.className = 'result-banner' + (data.prediccion === 'Riesgo de baja' ? ' risk' : data.prediccion === 'En duda' ? ' warn' : '');
    document.getElementById('res-meta-tag').textContent = `K=${data.k} · ${data.metrica}`;
    document.getElementById('res-clase').textContent = data.prediccion;
    document.getElementById('res-confianza').textContent = `${data.confianza}%`;
    document.getElementById('res-conf-bar').style.width = `${data.confianza}%`;
    document.getElementById('res-rec').textContent = data.recomendacion;
    document.getElementById('res-vecinos').innerHTML = data.vecinos.map(v => `
      <tr>
        <td><strong>${v.nombre_cliente}</strong></td>
        <td><span class="tag ${tagClass(v.estado)}">${v.estado}</span></td>
        <td class="num">${v.distancia}</td>
      </tr>
    `).join('');
    loadHistory();
    if (currentUser.role === 'admin') loadStats();
    showToast('Evaluación completada correctamente');
  } catch (err) {
    showToast(err.message);
  }
}

async function loadClientes() {
  try {
    clientesCache = await apiFetch('/clientes');
    const isAdmin = currentUser.role === 'admin';
    document.getElementById('clientes-body').innerHTML = clientesCache.map(c => `
      <tr>
        <td>#${c.id}</td>
        <td><strong>${c.nombre_cliente}</strong></td>
        <td>${c.antiguedad_meses} meses</td>
        <td>${c.tickets_soporte}</td>
        <td>${c.uso_mensual_hrs} h</td>
        <td>$${c.pago_mensual}</td>
        <td><span class="tag ${tagClass(c.estado)}">${c.estado}</span></td>
        ${isAdmin ? `<td class="num">
          <button class="btn ghost sm" onclick="openClienteModal(${c.id})">Editar</button>
          <button class="btn danger" onclick="deleteCliente(${c.id})">Eliminar</button>
        </td>` : ''}
      </tr>
    `).join('');
  } catch (err) {
    showToast(err.message);
  }
}

function openClienteModal(id = null) {
  document.getElementById('cli-id').value = id || '';
  document.getElementById('cli-modal-title').textContent = id ? 'Editar cliente histórico' : 'Nuevo cliente histórico';
  if (id) {
    const c = clientesCache.find(x => x.id === id);
    if (c) {
      document.getElementById('cli-nombre').value = c.nombre_cliente;
      document.getElementById('cli-ant').value = c.antiguedad_meses;
      document.getElementById('cli-tkt').value = c.tickets_soporte;
      document.getElementById('cli-uso').value = c.uso_mensual_hrs;
      document.getElementById('cli-pago').value = c.pago_mensual;
      document.getElementById('cli-estado').value = c.estado;
    }
  } else {
    document.getElementById('cli-nombre').value = '';
    document.getElementById('cli-ant').value = 12;
    document.getElementById('cli-tkt').value = 2;
    document.getElementById('cli-uso').value = 50;
    document.getElementById('cli-pago').value = 250;
    document.getElementById('cli-estado').value = 'En duda';
  }
  document.getElementById('cliente-modal').classList.remove('hidden');
}

function closeModal(id) {
  document.getElementById(id).classList.add('hidden');
}

async function saveCliente(e) {
  e.preventDefault();
  const id = document.getElementById('cli-id').value;
  const payload = {
    nombre_cliente: document.getElementById('cli-nombre').value.trim(),
    antiguedad_meses: parseFloat(document.getElementById('cli-ant').value),
    tickets_soporte: parseFloat(document.getElementById('cli-tkt').value),
    uso_mensual_hrs: parseFloat(document.getElementById('cli-uso').value),
    pago_mensual: parseFloat(document.getElementById('cli-pago').value),
    estado: document.getElementById('cli-estado').value,
  };
  try {
    await apiFetch(id ? `/clientes/${id}` : '/clientes', {
      method: id ? 'PUT' : 'POST',
      body: JSON.stringify(payload),
    });
    closeModal('cliente-modal');
    loadClientes();
    if (currentUser.role === 'admin') loadStats();
    showToast(id ? 'Cliente actualizado' : 'Cliente agregado a la base');
  } catch (err) {
    showToast(err.message);
  }
}

async function deleteCliente(id) {
  if (!confirm('¿Eliminar este cliente de la base histórica?')) return;
  try {
    await apiFetch(`/clientes/${id}`, { method: 'DELETE' });
    loadClientes();
    if (currentUser.role === 'admin') loadStats();
    showToast('Cliente eliminado');
  } catch (err) {
    showToast(err.message);
  }
}

async function loadHistory() {
  try {
    const items = await apiFetch('/analisis');
    document.getElementById('history-body').innerHTML = items.length ? items.map(a => `
      <tr>
        <td>#${a.id}</td>
        <td>@${a.username}</td>
        <td>${a.antiguedad_meses}m · ${a.tickets_soporte} tkt · ${a.uso_mensual_hrs}h · $${a.pago_mensual}</td>
        <td>K=${a.k} (${a.metrica})</td>
        <td><span class="tag ${tagClass(a.prediccion)}">${a.prediccion}</span></td>
        <td><strong>${a.confianza}%</strong></td>
        <td class="num"><button class="btn danger" onclick="deleteHistory(${a.id})">Eliminar</button></td>
      </tr>
    `).join('') : '<tr><td colspan="7" style="text-align:center;color:#64748b;padding:28px;">Sin evaluaciones registradas aún.</td></tr>';
  } catch (err) {
    showToast(err.message);
  }
}

async function deleteHistory(id) {
  try {
    await apiFetch(`/analisis/${id}`, { method: 'DELETE' });
    loadHistory();
    if (currentUser.role === 'admin') loadStats();
    showToast('Evaluación eliminada');
  } catch (err) {
    showToast(err.message);
  }
}

async function loadStats() {
  try {
    const s = await apiFetch('/admin/stats');
    document.getElementById('kpi-users').textContent = s.total_usuarios;
    document.getElementById('kpi-clientes').textContent = s.total_clientes_base;
    document.getElementById('kpi-analisis').textContent = s.total_analisis;
    document.getElementById('kpi-pago').textContent = '$' + s.pago_promedio;
    renderBars('chart-clientes', s.distribucion_clientes);
    renderBars('chart-predicciones', s.distribucion_predicciones);
  } catch (err) {
    showToast(err.message);
  }
}

function renderBars(elId, dist) {
  const el = document.getElementById(elId);
  const entries = Object.entries(dist || {});
  if (!entries.length) {
    el.innerHTML = '<p style="color:#64748b;font-size:13px">Sin datos registrados aún.</p>';
    return;
  }
  const total = entries.reduce((sum, [, v]) => sum + v, 0) || 1;
  el.innerHTML = entries.map(([label, val]) => {
    const pct = Math.round((val / total) * 100);
    return `
      <div class="bar-row">
        <div class="bar-label"><span>${label}</span><span><strong>${val}</strong> (${pct}%)</span></div>
        <div class="bar-track"><div class="bar-fill ${tagClass(label)}" style="width:${pct}%"></div></div>
      </div>
    `;
  }).join('');
}

async function loadUsers() {
  try {
    const users = await apiFetch('/usuarios');
    document.getElementById('users-body').innerHTML = users.map(u => `
      <tr>
        <td>#${u.id}</td>
        <td><strong>@${u.username}</strong></td>
        <td>${u.full_name}</td>
        <td><span class="badge-role ${u.role}">${u.role === 'admin' ? 'Administrador' : 'Ejecutivo'}</span></td>
        <td class="num">${u.id === currentUser.id ? '<small style="color:#64748b">Tu cuenta</small>' : `<button class="btn danger" onclick="deleteUser(${u.id})">Eliminar</button>`}</td>
      </tr>
    `).join('');
  } catch (err) {
    showToast(err.message);
  }
}

function openUserModal() {
  document.getElementById('u-fullname').value = '';
  document.getElementById('u-username').value = '';
  document.getElementById('u-password').value = '';
  document.getElementById('u-role').value = 'user';
  document.getElementById('user-modal').classList.remove('hidden');
}

async function saveUser(e) {
  e.preventDefault();
  try {
    await apiFetch('/usuarios', {
      method: 'POST',
      body: JSON.stringify({
        full_name: document.getElementById('u-fullname').value.trim(),
        username: document.getElementById('u-username').value.trim(),
        password: document.getElementById('u-password').value,
        role: document.getElementById('u-role').value,
      }),
    });
    closeModal('user-modal');
    loadUsers();
    loadStats();
    showToast('Miembro creado correctamente');
  } catch (err) {
    showToast(err.message);
  }
}

async function deleteUser(id) {
  if (!confirm('¿Eliminar este miembro del equipo?')) return;
  try {
    await apiFetch(`/usuarios/${id}`, { method: 'DELETE' });
    loadUsers();
    loadStats();
    showToast('Miembro eliminado');
  } catch (err) {
    showToast(err.message);
  }
}

if (token) {
  apiFetch('/me')
    .then(user => { currentUser = user; enterApp(); })
    .catch(() => logout());
}
