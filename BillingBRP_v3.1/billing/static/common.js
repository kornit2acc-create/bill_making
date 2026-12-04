// Shared helpers for every page: theme switch, icons, formatting, highlight, toast.
(function () { // apply the saved theme before the page paints (no white flash)
  const saved = localStorage.getItem('theme');
  const dark = saved ? saved === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
  document.documentElement.dataset.theme = dark ? 'dark' : 'light';
})();

// Every browser tab has its own id (gone when the tab is closed); the server uses it for logins and "own" records.
const TAB = sessionStorage.getItem('tab') || (() => {
  const t = Math.random().toString(36).slice(2) + Date.now().toString(36);
  sessionStorage.setItem('tab', t); return t;
})();
const _fetch = window.fetch;
window.fetch = (url, o = {}) => _fetch(url, {...o, headers: {...(o.headers || {}), 'X-Tab': TAB}});
const pdfUrl = f => encodeURI('/bills/' + f) + '?t=' + TAB;
const AUTH = fetch('/api/auth').then(r => r.json());   // {lock, user, perms, names, limited:{bills, entries}}

const $ = id => document.getElementById(id);
const fmt = n => (+n || 0).toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2});
const esc = s => String(s ?? '').replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/'/g, '&#39;').replace(/</g, '&lt;');
const MONTHS = ['มกราคม','กุมภาพันธ์','มีนาคม','เมษายน','พฤษภาคม','มิถุนายน','กรกฎาคม','สิงหาคม','กันยายน','ตุลาคม','พฤศจิกายน','ธันวาคม'];
const iso = d => d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
const thDate = s => { const [y, m, d] = s.split('-'); return `${+d} ${MONTHS[m - 1]} ${+y + 543}`; };

const ICONS = {
  receipt: '<path d="M6 2h12v20l-3-2-3 2-3-2-3 2z"/><path d="M9 7h6M9 11h6M9 15h4"/>',
  calendar: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
  palette: '<circle cx="13.5" cy="6.5" r="1.2"/><circle cx="17.5" cy="10.5" r="1.2"/><circle cx="8.5" cy="7.5" r="1.2"/><circle cx="6.5" cy="12.5" r="1.2"/><path d="M12 2a10 10 0 0 0 0 20c1.1 0 1.8-.9 1.8-1.8 0-.5-.2-.9-.5-1.2-.3-.3-.5-.7-.5-1.2 0-1 .8-1.8 1.8-1.8H16a6 6 0 0 0 6-6c0-4.4-4.5-8-10-8z"/>',
  moon: '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-6 8-6s8 2 8 6"/>',
  car: '<path d="M5 15l1.6-4.8A2 2 0 0 1 8.5 9h7a2 2 0 0 1 1.9 1.2L19 15"/><rect x="3" y="15" width="18" height="4" rx="1.5"/><path d="M6 19v2M18 19v2"/>',
  list: '<path d="M9 6h11M9 12h11M9 18h11"/><path d="M4 6h.01M4 12h.01M4 18h.01"/>',
  edit: '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/>',
  trash: '<path d="M3 6h18M8 6V4h8v2M6 6l1 15h10l1-15"/>',
  file: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  up: '<path d="M12 19V5M5 12l7-7 7 7"/>',
  down: '<path d="M12 5v14M19 12l-7 7-7-7"/>',
  wallet: '<rect x="2" y="6" width="20" height="14" rx="2"/><path d="M16 13h2M2 10h20"/>',
  chevron: '<path d="m6 9 6 6 6-6"/>',
  folder: '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
  check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.2 2"/>',
  lock: '<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
  unlock: '<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 7.5-2"/>',
  logout: '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9"/>',
  key: '<circle cx="8" cy="15" r="4"/><path d="m10.8 12.2 9.2-9.2M17 6l3 3M14 9l2 2"/>',
  users: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c0-3.5 3-5.5 6.5-5.5s6.5 2 6.5 5.5"/><path d="M16 4.5a3.5 3.5 0 0 1 0 7M18 14.8c2.2.6 3.5 2.4 3.5 5.2"/>',
  eyeoff: '<path d="M3 3l18 18M10.6 6.1A9.8 9.8 0 0 1 12 6c5 0 9 4.5 10 6-.5.8-1.6 2.2-3.2 3.5M6.6 6.6C4.4 8 2.8 10.1 2 12c1 1.5 5 6 10 6 1.6 0 3-.4 4.3-1"/><path d="M9.9 9.9a3 3 0 0 0 4.2 4.2"/>',
};
const ic = name => `<svg class="ic" viewBox="0 0 24 24" aria-hidden="true">${ICONS[name] || ''}</svg>`;

// highlight q inside text, ignoring spaces/dashes/dots (so "กม6529" also marks "กม 6529")
function hl(text, q) {
  text = String(text ?? '');
  q = String(q || '').replace(/[\s\-.]/g, '');
  if (!q) return esc(text);
  const re = new RegExp([...q].map(ch => ch.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('[\\s\\-.]*'), 'i');
  const m = text.match(re);
  if (!m) return esc(text);
  return esc(text.slice(0, m.index)) + '<mark>' + esc(m[0]) + '</mark>' + esc(text.slice(m.index + m[0].length));
}

let toastTimer;
function toast(msg, type = 'ok') {
  const t = $('toast'); t.textContent = msg; t.className = 'show ' + type;
  clearTimeout(toastTimer); toastTimer = setTimeout(() => t.className = type, 3500);
}

addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('[data-ic]').forEach(el => el.outerHTML = ic(el.dataset.ic));
  const b = $('themeBtn'), root = document.documentElement;
  const paint = () => b.innerHTML = root.dataset.theme === 'dark' ? ic('sun') + '<span>โหมดสว่าง</span>' : ic('moon') + '<span>โหมดมืด</span>';
  b.onclick = () => { root.dataset.theme = root.dataset.theme === 'dark' ? 'light' : 'dark'; localStorage.setItem('theme', root.dataset.theme); paint(); };
  paint();
  AUTH.then(authUI);
});

// ---------- login / lock / limited-data banner ----------
function authUI(a) {
  const box = $('authBox');
  const lockChip = a.lock ? `<span class="lockchip on" title="ระบบล็อกเปิดอยู่">${ic('lock')}<span>ล็อกอยู่</span></span>`
                          : `<span class="lockchip" title="ไม่ได้ล็อก ทุกคนเห็นข้อมูลทั้งหมด">${ic('unlock')}<span>ไม่ล็อก</span></span>`;
  if (!a.user) {
    box.innerHTML = lockChip + `<button class="btn btn-primary" id="inBtn" type="button">${ic('key')}<span>เข้าสู่ระบบ</span></button>`;
    $('inBtn').onclick = loginDlg;
  } else {
    const admin = a.perms.includes('users'), canLock = a.perms.includes('lock');
    if (admin) $('usersTab').hidden = false;   // only people allowed to manage users see the "users" tab
    box.innerHTML = lockChip + `<div class="umenu"><button class="btn btn-ghost" id="uBtn" type="button">${ic('user')}<span>${esc(a.user)}</span>${ic('chevron')}</button>
      <div class="umenu-list" id="uList" hidden>
        <button type="button" id="mPw">${ic('key')} เปลี่ยนรหัสผ่านของฉัน</button>
        ${canLock ? `<button type="button" id="mLock">${ic(a.lock ? 'unlock' : 'lock')} ${a.lock ? 'ปิดระบบล็อก (ทุกคนเห็นทั้งหมด)' : 'เปิดระบบล็อก'}</button>` : ''}
        <button type="button" id="mOut" class="danger">${ic('logout')} ออกจากระบบ</button></div></div>`;
    $('uBtn').onclick = e => { e.stopPropagation(); $('uList').hidden = !$('uList').hidden; };
    document.addEventListener('click', () => $('uList').hidden = true);
    $('mPw').onclick = pwDlg;
    $('mOut').onclick = () => authPost('/api/auth/logout', {});
    if (canLock) $('mLock').onclick = () => (a.lock ? confirm('ปิดระบบล็อก? ทุกคนจะเห็นข้อมูลทั้งหมดโดยไม่ต้องใส่รหัส') : true)
                                        && authPost('/api/auth/lock', {on: !a.lock});
  }
  if (a.limited.bills || a.limited.entries) {          // make it impossible to miss that the data is partial
    document.body.classList.add('limited');
    const what = [
      a.limited.history ? 'ใบเสร็จ: เห็นเฉพาะใบที่สร้างในแท็บนี้'
        : a.limited.bills && 'ประวัติการซ่อม: เห็นทั้งหมด แต่ไม่แสดงจำนวนเงิน (หน้า ค้นหา)',
      a.limited.bills && !a.limited.history && 'ยอดเงินใบเสร็จ / PDF: เห็นเฉพาะใบที่สร้างในแท็บนี้',
      a.limited.entries && 'บัญชีรายรับ-รายจ่าย: เห็นเฉพาะรายการที่บันทึกในแท็บนี้'].filter(Boolean);
    const b = document.createElement('div'); b.className = 'limitbar';
    b.innerHTML = `${ic('eyeoff')}<div><b>${a.user ? esc(a.user) + ' — ' : ''}กำลังแสดงข้อมูลเพียงบางส่วน</b>
      <ul>${what.map(w => `<li>${w}</li>`).join('')}</ul>
      <small>สร้างใบเสร็จและบันทึกรายการได้ตามปกติ · ปิดแท็บแล้วจะมองไม่เห็นอีก (ข้อมูลยังถูกบันทึกไว้)</small></div>
      ${a.user ? '' : `<button class="btn btn-primary" type="button" onclick="loginDlg()">${ic('key')} เข้าสู่ระบบเพื่อดูทั้งหมด</button>`}`;
    document.querySelector('.page').prepend(b);
  }
}
async function authPost(url, body) {
  const r = await fetch(url, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
  const j = await r.json();
  if (!r.ok) return j.error || 'ผิดพลาด';
  location.reload();
}
// small modal: fields = [[id, label, type]], ok(values) -> error text or nothing
function dlg(title, fields, ok) {
  let d = $('dlg');
  if (!d) { d = document.createElement('dialog'); d.id = 'dlg'; d.className = 'dlg'; document.body.append(d); }
  d.innerHTML = `<form><h2>${ic('key')} ${title}</h2>` +
    fields.map(([id, label, type]) => `<label class="field">${label}<input id="${id}" type="${type || 'password'}" autocomplete="off"></label>`).join('') +
    `<div class="err" id="dErr"></div><div class="dlg-actions"><button class="btn btn-primary">ตกลง</button>
     <button class="btn btn-ghost" type="button" id="dCancel">ยกเลิก</button></div></form>`;
  d.querySelector('form').onsubmit = async e => {
    e.preventDefault();
    const v = Object.fromEntries(fields.map(([id]) => [id, $(id).value]));
    const err = await ok(v);
    if (err) { $('dErr').textContent = err; } else d.close();
  };
  $('dCancel').onclick = () => d.close();
  d.showModal(); $(fields[0][0]).focus();
}
const loginDlg = () => dlg('เข้าสู่ระบบ', [['dName', 'ชื่อผู้ใช้', 'text'], ['dPw', 'รหัสผ่าน']],
  v => authPost('/api/auth/login', {name: v.dName, pw: v.dPw}));
const pwDlg = () => dlg('เปลี่ยนรหัสผ่านของฉัน', [['dOld', 'รหัสผ่านเดิม'], ['dNew', 'รหัสผ่านใหม่ (อย่างน้อย 4 ตัว)'], ['dNew2', 'ใส่รหัสผ่านใหม่อีกครั้ง']],
  async v => {
    if (v.dNew !== v.dNew2) return 'รหัสผ่านใหม่ทั้งสองช่องไม่ตรงกัน';
    const r = await fetch('/api/auth/password', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({old: v.dOld, new: v.dNew})});
    if (!r.ok) return (await r.json()).error;
    toast('เปลี่ยนรหัสผ่านแล้ว', 'ok');
  });

// ---------- Thai date field: dd/mm/yyyy in Buddhist years, with a Thai calendar ----------
// Every <input type="date"> is upgraded automatically. The original input stays (hidden) and keeps the
// ISO value (2026-12-01), so page code that reads/sets .value or listens for 'change' keeps working.
const TH_DOW = ['อา', 'จ', 'อ', 'พ', 'พฤ', 'ศ', 'ส'];
const pad2 = n => String(n).padStart(2, '0');
const isoToThai = v => { const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(v || ''); return m ? `${m[3]}/${m[2]}/${+m[1] + 543}` : ''; };
function thaiToIso(s) {   // "1/12/2569", "01/12/69", "1-12-2026" -> "2026-12-01" (or '' if not a real date)
  const m = /^\s*(\d{1,2})\s*[\/\-. ]\s*(\d{1,2})\s*[\/\-. ]\s*(\d{2}|\d{4})\s*$/.exec(s || '');
  if (!m) return '';
  let y = +m[3];
  if (y < 100) y += 2500;          // 69 -> 2569
  if (y > 2400) y -= 543;          // Buddhist year -> Christian year
  const d = new Date(y, m[2] - 1, +m[1]);
  return d.getMonth() === m[2] - 1 && d.getDate() === +m[1] ? iso(d) : '';
}
function thaiDateField(inp) {
  if (inp.dataset.thai) return;
  inp.dataset.thai = '1';
  const raw = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value');
  const box = document.createElement('span'); box.className = 'tdate';
  box.innerHTML = `<input class="tdate-text" inputmode="numeric" autocomplete="off" placeholder="วว/ดด/ปปปป">
    <button type="button" class="tdate-btn" title="เลือกจากปฏิทิน" tabindex="-1">${ic('calendar')}</button>`;
  inp.after(box); inp.hidden = true;
  const txt = box.querySelector('.tdate-text');
  const paint = () => { txt.value = isoToThai(raw.get.call(inp)); txt.classList.remove('bad'); };
  Object.defineProperty(inp, 'value', {get: () => raw.get.call(inp), set: v => { raw.set.call(inp, v); paint(); }});
  const set = v => { if (v === raw.get.call(inp)) return paint(); inp.value = v; inp.dispatchEvent(new Event('change', {bubbles: true})); };
  txt.addEventListener('change', () => { const v = thaiToIso(txt.value); if (v) set(v); else { txt.classList.add('bad'); toast('วันที่ไม่ถูกต้อง — พิมพ์แบบ วว/ดด/ปปปป เช่น 01/12/2569', 'err'); } });
  txt.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); txt.dispatchEvent(new Event('change')); } });
  box.querySelector('.tdate-btn').onclick = () => openThaiCal(box, raw.get.call(inp), set);
  txt.addEventListener('click', () => openThaiCal(box, raw.get.call(inp), set));
  paint();
}
function openThaiCal(box, value, onPick) {
  document.querySelectorAll('.tcal').forEach(c => c.remove());
  const today = iso(new Date());
  let view = new Date((value || today) + 'T00:00'); view.setDate(1);
  const cal = document.createElement('div'); cal.className = 'tcal';
  const draw = () => {
    const y = view.getFullYear(), m = view.getMonth(), first = view.getDay(), n = new Date(y, m + 1, 0).getDate();
    let h = `<div class="tcal-h"><button type="button" data-step="-1" title="เดือนก่อน">‹</button><b>${MONTHS[m]} ${y + 543}</b>
      <button type="button" data-step="1" title="เดือนถัดไป">›</button></div><div class="tcal-g">` +
      TH_DOW.map((d, i) => `<span class="dow ${i ? '' : 'sun'}">${d}</span>`).join('') + '<span></span>'.repeat(first);
    for (let d = 1; d <= n; d++) {
      const k = `${y}-${pad2(m + 1)}-${pad2(d)}`;
      h += `<button type="button" data-day="${k}" class="${k === value ? 'on' : ''} ${k === today ? 'today' : ''}">${d}</button>`;
    }
    cal.innerHTML = h + `</div><div class="tcal-f"><button type="button" data-day="${today}">วันนี้</button></div>`;
  };
  cal.addEventListener('click', e => {
    e.stopPropagation();
    const b = e.target.closest('button'); if (!b) return;
    if (b.dataset.step) { view.setMonth(view.getMonth() + +b.dataset.step); return draw(); }
    if (b.dataset.day) { onPick(b.dataset.day); cal.remove(); }
  });
  draw(); box.append(cal);
  setTimeout(() => {   // close when clicking elsewhere or pressing Escape
    const close = e => { if ((e.type === 'keydown' && e.key === 'Escape') || (e.type === 'mousedown' && !box.contains(e.target))) {
      cal.remove(); document.removeEventListener('mousedown', close); document.removeEventListener('keydown', close); } };
    document.addEventListener('mousedown', close); document.addEventListener('keydown', close);
  });
}
const upgradeDates = root => root.querySelectorAll?.('input[type=date]:not([data-thai])').forEach(thaiDateField);
addEventListener('DOMContentLoaded', () => {
  upgradeDates(document);
  new MutationObserver(ms => ms.forEach(m => m.addedNodes.forEach(n => n.nodeType === 1 && (n.matches('input[type=date]') ? thaiDateField(n) : upgradeDates(n)))))
    .observe(document.body, {childList: true, subtree: true});
});

// ---------- where the data lives: notice in the footer of every page ----------
async function backupDlg() {
  const b = await (await fetch('/api/backup')).json();
  let d = $('bkDlg');
  if (!d) { d = document.createElement('dialog'); d.id = 'bkDlg'; d.className = 'dlg wide'; document.body.append(d); }
  d.innerHTML = `<h2>${ic('folder')} ข้อมูลของร้านเก็บอยู่ที่ไหน</h2>
    <p>ข้อมูลทุกอย่างอยู่ในโฟลเดอร์ชื่อ <b>backup</b> ที่นี่:</p>
    <div class="bk-path" id="bkPath">${esc(b.path)}</div>
    <div class="dlg-actions bk-actions">
      <button class="btn btn-ghost" type="button" id="bkCopy">คัดลอกที่อยู่โฟลเดอร์</button>
      <button class="btn btn-primary" type="button" id="bkOpen">${ic('folder')} เปิดโฟลเดอร์</button>
    </div>
    <div class="bk-help">
      <h3>ในโฟลเดอร์นี้มีอะไร</h3>
      <p>ใบเสร็จ PDF ทุกใบ · ข้อมูลบัญชีรายรับ-รายจ่าย · รายชื่อผู้ใช้ · ใบเสร็จที่ลบแล้ว (โฟลเดอร์ <b>trash</b>)</p>
      <h3>สำรองข้อมูล</h3>
      <p>คัดลอกโฟลเดอร์ <b>backup</b> ทั้งโฟลเดอร์ไปไว้ที่ USB หรือ Google Drive เป็นประจำ</p>
      <h3>ถ้าเกิดปัญหา (เครื่องเสีย / โปรแกรมเปิดไม่ได้ / ย้ายเครื่อง)</h3>
      <ol><li>ติดตั้งโปรแกรมใหม่ด้วย <b>install.bat</b></li>
          <li>เอาโฟลเดอร์ <b>backup</b> ที่สำรองไว้ ไปวางไว้ในโฟลเดอร์ <b>billing</b> ของโปรแกรม (วางทับของเดิม)</li>
          <li>เปิดโปรแกรมใหม่ ข้อมูลทั้งหมดจะกลับมา</li></ol>
      <p class="muted">การติดตั้งเวอร์ชันใหม่ด้วย install.bat จะไม่ลบข้อมูล และเก็บสำเนาข้อมูลเดิมไว้ให้อีกชุด</p>
    </div>
    <div class="dlg-actions"><button class="btn btn-ghost" type="button" id="bkClose">ปิด</button></div>`;
  $('bkClose').onclick = () => d.close();
  $('bkCopy').onclick = async () => {
    try { await navigator.clipboard.writeText(b.path); toast('คัดลอกที่อยู่โฟลเดอร์แล้ว', 'ok'); }
    catch { const r = document.createRange(); r.selectNodeContents($('bkPath')); getSelection().removeAllRanges(); getSelection().addRange(r); toast('เลือกข้อความไว้แล้ว กด Ctrl+C เพื่อคัดลอก', 'ok'); }
  };
  $('bkOpen').onclick = async () => {
    const r = await fetch('/api/backup/open', {method: 'POST'});
    toast(r.ok ? 'เปิดโฟลเดอร์แล้ว' : (await r.json()).error, r.ok ? 'ok' : 'err');
  };
  d.showModal();
}
addEventListener('DOMContentLoaded', () => { const b = $('dataBtn'); if (b) b.onclick = backupDlg; });

// ---------- payment status of income (bills and other income): paid = green, not paid yet = grey ----------
// key is "bill:<bill no>" or "entry:<ledger id>". canEdit -> the pill is a button that flips the status.
function payPill(paid, key, canEdit) {
  const label = paid ? 'ชำระแล้ว' : 'ยังไม่ชำระ', cls = 'pay ' + (paid ? 'is-paid' : 'is-unpaid');
  const body = ic(paid ? 'check' : 'clock') + label;
  if (!canEdit) return `<span class="${cls}">${body}</span>`;
  return `<button type="button" class="${cls}" data-pay="${esc(key)}" data-paid="${paid ? 1 : 0}"
    title="กดเพื่อเปลี่ยนเป็น “${paid ? 'ยังไม่ชำระ' : 'ชำระแล้ว'}”">${body}</button>`;
}
document.addEventListener('click', async e => {
  const b = e.target.closest('[data-pay]'); if (!b || b.disabled) return;
  e.preventDefault();
  const key = b.dataset.pay, i = key.indexOf(':'), kind = key.slice(0, i), id = key.slice(i + 1), paid = b.dataset.paid !== '1';
  const url = kind === 'bill' ? `/api/bill/${encodeURIComponent(id)}/paid` : `/api/acc/entry/${encodeURIComponent(id)}/paid`;
  b.disabled = true;
  const r = await fetch(url, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({paid})});
  if (!r.ok) { b.disabled = false; toast((await r.json().catch(() => ({}))).error || 'เปลี่ยนสถานะไม่ได้', 'err'); return; }
  toast(paid ? 'บันทึกว่า ชำระแล้ว' : 'บันทึกว่า ยังไม่ชำระ', 'ok');
  document.dispatchEvent(new CustomEvent('paid-changed', {detail: {key, paid}}));   // the page refreshes its lists
});

// ---------- momentary colour picker (เปลี่ยนสี): try page colours live, separately for light and dark mode. A reload resets it ----------
addEventListener('DOMContentLoaded', () => {
  const btn = $('pickBtn'); if (!btn) return;
  btn.innerHTML = ic('palette') + '<span>เปลี่ยนสี</span>';
  const root = document.documentElement, css = document.createElement('style'); document.head.append(css);
  const MODES = {
    light: {name: 'โหมดสว่าง', def: '#d4d2bf', presets: ['#d4d2bf', '#f2e8c2', '#e9dcae', '#f4efe0', '#e6efe3', '#e3ebf3', '#ffffff', '#f2f5f9'],
      vars: c => `--bg:${c};--surface:color-mix(in srgb,${c} 35%,#fff);--surface2:color-mix(in srgb,${c} 60%,#fff);--border:color-mix(in srgb,${c} 78%,#6b5d2a)`},
    dark: {name: 'โหมดมืด', def: '#222b36', presets: ['#222b36', '#1a1d23', '#14181f', '#1e2a26', '#2a2433', '#2b2b2b', '#000000', '#2e2a22'],
      vars: c => `--bg:${c};--surface:color-mix(in srgb,${c} 94%,#fff);--surface2:color-mix(in srgb,${c} 91%,#fff);--border:color-mix(in srgb,${c} 78%,#fff)`},
  };
  const chosen = {light: null, dark: null};              // null = the built-in colour
  const mode = () => root.dataset.theme === 'dark' ? 'dark' : 'light';
  const shown = () => chosen[mode()] || MODES[mode()].def;
  const paint = () => {
    css.textContent = Object.entries(chosen).filter(([, c]) => c).map(([m, c]) =>
      `:root${m === 'dark' ? '[data-theme=dark]' : ':not([data-theme=dark])'}{${MODES[m].vars(c)}}`).join('');
  };
  const pop = document.createElement('div'); pop.className = 'pick-pop'; pop.hidden = true;
  btn.parentElement.append(pop);
  const sync = () => {                                   // rebuild for the current mode (also after switching light / dark)
    const m = MODES[mode()];
    pop.innerHTML = `<b>เปลี่ยนสีพื้นหลัง · ${m.name}</b>
      <div class="pk-row"><input type="color" id="pkIn" value="${shown()}"><input id="pkHex" value="${shown()}" maxlength="7" spellcheck="false" aria-label="รหัสสี"></div>
      <div class="pk-sw">${m.presets.map(c => `<button type="button" data-c="${c}" style="background:${c}" title="${c}"></button>`).join('')}</div>
      <div class="pk-act"><button type="button" class="btn btn-ghost btn-sm" id="pkReset">ค่าเดิม</button></div>
      <small class="muted">เปลี่ยนแค่ชั่วคราว รีเฟรชหน้าแล้วกลับเป็นค่าเดิม · โหมดสว่างและโหมดมืดตั้งสีแยกกัน · บอกรหัสสีที่ชอบได้เลย</small>`;
    const set = c => { chosen[mode()] = c.toLowerCase(); paint(); $('pkHex').value = $('pkIn').value = chosen[mode()]; };
    $('pkIn').oninput = e => set(e.target.value);
    $('pkHex').oninput = e => { let v = e.target.value.trim(); if (v[0] !== '#') v = '#' + v; if (/^#[0-9a-f]{6}$/i.test(v)) set(v); };
    pop.querySelectorAll('[data-c]').forEach(b => b.onclick = () => set(b.dataset.c));
    $('pkReset').onclick = () => { chosen[mode()] = null; paint(); $('pkHex').value = $('pkIn').value = m.def; };
  };
  sync();
  new MutationObserver(sync).observe(root, {attributes: true, attributeFilter: ['data-theme']});
  btn.onclick = () => { pop.hidden = !pop.hidden; };
  document.addEventListener('mousedown', e => { if (!pop.hidden && !pop.contains(e.target) && !btn.contains(e.target)) pop.hidden = true; });
  document.addEventListener('keydown', e => { if (e.key === 'Escape') pop.hidden = true; });
});
