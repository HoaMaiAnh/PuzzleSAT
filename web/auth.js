// Dùng chung cho login.html và register.html
const form = document.querySelector('form'), box = document.getElementById('err'), btn = form.querySelector('button');
const reg = document.body.dataset.mode === 'register';
document.getElementById('show').onchange = (e) => form.querySelectorAll('.pw').forEach((i) => { i.type = e.target.checked ? 'text' : 'password'; });
form.onsubmit = async (e) => {
  e.preventDefault();
  const name = form.elements.name.value.trim(), password = form.elements.password.value;
  const fail = (m) => { box.textContent = m; box.hidden = false; btn.disabled = false; };
  box.hidden = true;
  if (!/^\w{3,20}$/.test(name)) return fail('Tên đăng nhập cần 3–20 ký tự: chữ không dấu, số hoặc _.');
  if (password.length < 8) return fail('Mật khẩu cần ít nhất 8 ký tự.');
  if (reg && password !== form.elements.password2.value) return fail('Hai mật khẩu chưa giống nhau.');
  btn.disabled = true;
  try {
    const r = await fetch(reg ? '/api/register' : '/api/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name, password }) });
    const d = await r.json().catch(() => ({}));
    if (!r.ok) return fail(typeof d.detail === 'string' ? d.detail : `Máy chủ báo lỗi (mã ${r.status}).`);
    localStorage.setItem('token', d.token); localStorage.setItem('user', d.name); localStorage.setItem('player', d.name);
    sessionStorage.setItem('toast', `✅ ${reg ? 'Đăng ký' : 'Đăng nhập'} thành công. Chào ${d.name}!`);
    location.href = './';
  } catch { fail('Không kết nối được máy chủ.'); }
};
