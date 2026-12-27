// Pháo giấy khi giải xong, tia sáng khi chạm, và nút bật/tắt chế độ loè loẹt.
(() => {
  const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const root = document.documentElement;
  let on = !calm;
  try { on = on && localStorage.getItem('party') !== '0'; } catch {}
  const cv = Object.assign(document.createElement('canvas'), { id: 'fx' });
  const btn = Object.assign(document.createElement('button'), { id: 'partyBtn', type: 'button' });
  document.body.append(cv, btn);
  const g = cv.getContext('2d');
  let bits = [], running = false;
  const show = () => { root.classList.toggle('party', on); btn.textContent = on ? '🎉 Tắt hiệu ứng' : '✨ Bật hiệu ứng'; };
  btn.onclick = () => { on = !on; if (!on) bits = []; try { localStorage.setItem('party', on ? '1' : '0'); } catch {} show(); };
  const burst = (x, y, n, power) => {
    for (let i = 0; i < n; i++) {
      const a = Math.random() * 6.283, v = Math.random() * power;
      bits.push({ x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v - power / 2, life: 40 + Math.random() * 50, hue: Math.random() * 360, s: 4 + Math.random() * 6 });
    }
    if (!running) { running = true; requestAnimationFrame(tick); }
  };
  const tick = () => {
    if (cv.width !== innerWidth || cv.height !== innerHeight) { cv.width = innerWidth; cv.height = innerHeight; }
    g.clearRect(0, 0, cv.width, cv.height);
    bits = bits.filter((b) => b.life-- > 0);
    for (const b of bits) {
      b.x += b.vx; b.y += b.vy; b.vy += 0.25; b.vx *= 0.98;
      g.fillStyle = `hsl(${b.hue} 95% 55%)`;
      g.fillRect(b.x, b.y, b.s, b.s * 0.6);
    }
    running = bits.length > 0;
    if (running) requestAnimationFrame(tick);
  };
  addEventListener('pointerdown', (e) => { if (on && e.target !== btn) burst(e.clientX, e.clientY, 14, 5); });
  let last = '';
  new MutationObserver(() => {
    const text = document.querySelector('.msg.ok')?.textContent || '';
    if (on && text && text !== last) [0.2, 0.5, 0.8].forEach((f, i) => setTimeout(() => burst(innerWidth * f, innerHeight * 0.4, 90, 12), i * 180));
    last = text;
  }).observe(document.body, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ['class'] });
  show();
})();
