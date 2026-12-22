const $ = id => document.getElementById(id), D = {u:[0,-1], d:[0,1], l:[-1,0], r:[1,0]};
let duo = null, S = null, user = null, cfg = null, done = {};

function mark() {
  for (const o of $('level').options) {
    const [kind, a] = o.value.split('|');
    const key = kind === 'custom' ? `custom:${a}` : kind === 'classic' ? `classic:${+a + 1}` : kind === 'gen' ? `${cfg.gen_keys[a]}:${+$('num').value}` : `daily:${cfg.today}`;
    o.dataset.label ||= o.text;
    o.text = o.dataset.label + (key in done ? ' ' + ('★'.repeat(done[key]) || '✓') : '');
  }
}

async function api(url, body) {
  const r = await fetch('/api/' + url, body && {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)});
  const j = await r.json().catch(() => ({error:'Máy chủ lỗi, thử lại'}));
  if (!r.ok) throw new Error(j.error);
  return j;
}
const say = t => $('info').textContent = t;
const add = (parent, tag, text) => parent.appendChild(Object.assign(document.createElement(tag), {textContent:text}));

function setUser(name, admin) {
  user = name; $('compare').disabled = !name; $('compare').title = name ? '' : 'Đăng nhập để so sánh thuật toán'; $('adminlink').hidden = !(name && admin); queueMicrotask(() => { setEditing(null); owned(); }); $('auth').hidden = $('forgot').hidden = !!name; $('newcode').hidden = true; $('me').hidden = !name; $('who').textContent = name || '';
}

// lưu ván đang dở trong trình duyệt; server vẫn giữ giờ bắt đầu và kiểm tra lại khi nộp
const SAVE = 'sokoban-van';
function keep() {
  if (S.duo || S.online || S.replay) return forget();
  try { localStorage.setItem(SAVE, JSON.stringify({user, lv:S.lv, path:S.path, moved:S.moved, sel:$('level').value, num:$('num').value})); } catch {}
}
function forget() { try { localStorage.removeItem(SAVE); } catch {} }

function load(lv) {
  S = {...lv, lv, walls:new Set(), targets:new Set(), boxes:new Set(), history:[], path:'', won:false, duo:!!duo, t0:Date.now()};
  lv.rows.forEach((row, y) => [...row].forEach((c, x) => {
    const k = x + ',' + y;
    if (c === '#') S.walls.add(k);
    if ('.*+'.includes(c)) S.targets.add(k);
    if ('$*'.includes(c)) S.boxes.add(k);
    if ('@+'.includes(c)) S.p = [x, y];
  }));
  $('title').textContent = lv.name;
  status(); draw();
}

function restore() {
  let v = null;
  try { v = JSON.parse(localStorage.getItem(SAVE)); } catch {}
  if (!v || v.user !== user) return false;
  $('level').value = v.sel; $('num').value = v.num;
  load(v.lv); S.moved = v.moved;
  S.quiet = true; [...v.path].forEach(m => move(m)); S.quiet = false;
  mark(); side();
  return true;
}

async function start() {
  leave();
  $('next').hidden = $('turn').hidden = true;
  duo = $('duo').checked ? {turn:1, res:[], names:[$('p1').value || 'Người 1', $('p2').value || 'Người 2']} : null;
  const [kind, a] = $('level').value.split('|');
  say('Đang dựng màn…');
  try {
    const lv = await api('start', {kind, duo:!!duo, arg: kind === 'gen' ? `${a}:${$('num').value}` : a});
    load(lv); keep(); side();
    if (lv.locked) say('Bạn đã dùng trợ giúp ở màn này nên ván này không lên bảng xếp hạng.');
  } catch (e) { say(e.message); }
}
const status = () => S.online ? say(onlineText()) : say(S.duo ? `Lượt của ${duo.names[duo.turn - 1]}: ${S.path.length} bước.${duo.turn === 2 ? ' Bản đồ đã xoay 180° để công bằng.' : ''}` : `${S.path.length} bước. ${S.par ? 'Mốc 3 sao: ' + Math.floor(S.par * 1.15) : ''}${user ? '' : ' Đăng nhập rồi chơi lại để lưu kết quả.'}`);

async function move(m, byAI) {
  if (!S || S.won || (S.ai && byAI !== true) || (room && !S.online)) return;
  const [dx, dy] = D[m], x = S.p[0] + dx, y = S.p[1] + dy, k = x + ',' + y;
  if (S.walls.has(k)) return;
  const next = (x + dx) + ',' + (y + dy), push = S.boxes.has(k), was = S.p;
  if (push && (S.walls.has(next) || S.boxes.has(next))) return;
  S.history.push([S.p, new Set(S.boxes)]);
  if (push) { S.boxes.delete(k); S.boxes.add(next); }
  S.p = [x, y]; S.path += m; status(); keep();
  S.anim = S.quiet ? null : {p:was, from:k, to:push ? next : null, t0:Date.now()};
  if (push && !S.quiet) beep(S.targets.has(next) ? [520, 780] : [150], S.targets.has(next) ? 'sine' : 'square');
  animate();
  if (S.run && !S.moved) { S.moved = true; api('moved', {run:S.run}).then(side).catch(e => say(e.message)); }
  if ([...S.boxes].every(b => S.targets.has(b))) {
    S.won = true; S.party = Date.now(); animate(); beep([523, 659, 784, 1047], 'triangle');
    if (S.online) return S.quiet ? undefined : tick();
    if (S.duo) return duoWin();
    if (S.replay) return say(`Hết replay: ${S.path.length} bước.`);
    const [kind, a] = $('level').value.split('|');
    $('next').hidden = !(kind === 'gen' ? +$('num').value < 999 : kind === 'classic' && +a + 1 < cfg.classic.length);
    if (!S.run) forget();
    if (!S.run) return say(`Xong sau ${S.path.length} bước. Kết quả chưa lưu vì bạn chưa đăng nhập lúc bắt đầu.`);
    try {
      const r = await api('finish', {run:S.run, moves:S.path});
      forget();
      say(`Đã lưu: ${r.moves} bước, ${r.seconds} giây, ${r.assisted ? 'có trợ giúp' : '★'.repeat(r.stars)}${r.fast ? '. Nhanh quá mức cho phép nên không lên bảng xếp hạng' : ''}`); side();
    } catch (e) { say(e.message); }
  }
}
function duoWin() {
  duo.res.push({name:duo.names[duo.turn - 1], moves:S.path.length, secs:Math.round((Date.now() - S.t0) / 100) / 10});
  const text = duo.res.map(r => `${r.name}: ${r.moves} bước, ${r.secs} giây`).join('. ');
  if (duo.turn === 1) { $('turn').hidden = false; return say(`${text}. Đổi người chơi.`); }
  const [a, b] = duo.res, diff = a.moves - b.moves || a.secs - b.secs;
  say(`${diff ? (diff < 0 ? a : b).name + ' thắng!' : 'Hòa!'} ${text}.`);
}
function undo() {
  if (!S || S.won || S.ai || !S.history.length) return;
  [S.p, S.boxes] = S.history.pop(); S.anim = null; S.path = S.path.slice(0, -1); status(); draw(); keep();
}

// âm thanh tạo bằng Web Audio nên không cần file
let audio = null, muted = false;
try { muted = localStorage.getItem('sokoban-tat-am') === '1'; } catch {}
function beep(notes, type = 'square') {
  if (muted || !window.AudioContext) return;
  audio ||= new AudioContext(); audio.resume();
  notes.forEach((hz, i) => {
    const o = audio.createOscillator(), v = audio.createGain(), t = audio.currentTime + i * .1;
    o.type = type; o.frequency.value = hz;
    v.gain.setValueAtTime(.08, t); v.gain.exponentialRampToValueAtTime(.001, t + .12);
    o.connect(v).connect(audio.destination); o.start(t); o.stop(t + .13);
  });
}
const calm = () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
let frame = 0;
function animate() {
  cancelAnimationFrame(frame); draw();
  const now = Date.now();
  if ((S.anim && now - S.anim.t0 < 110) || (S.party && now - S.party < 1800)) frame = requestAnimationFrame(animate);
}

function draw() {
  const g = $('board').getContext('2d'), rows = S.rows;
  // chỉ lấy phần có sàn (kèm một lớp tường) để map luôn to và nằm giữa
  const floor = [];
  rows.forEach((r, y) => [...r].forEach((c, x) => { if (c !== '#') floor.push([x, y]); }));
  const xs = floor.map(f => f[0]), ys = floor.map(f => f[1]);
  const x0 = Math.min(...xs) - 1, y0 = Math.min(...ys) - 1;
  const w = Math.max(...xs) - x0 + 2, h = Math.max(...ys) - y0 + 2;
  const s = 1200 / Math.max(w, h), ox = (1200 - w * s) / 2, oy = (1200 - h * s) / 2;
  const at = (x, y) => [ox + (x - x0) * s, oy + (y - y0) * s];
  const rect = (x, y, color, pad = 0) => { g.fillStyle = color; g.fillRect(x + pad * s, y + pad * s, s * (1 - 2 * pad), s * (1 - 2 * pad)); };
  const dot = (x, y, r, color) => { g.fillStyle = color; g.beginPath(); g.arc(x, y, r * s, 0, 7); g.fill(); };
  g.clearRect(0, 0, 1200, 1200);
  for (let y = y0; y < y0 + h; y++) for (let x = x0; x < x0 + w; x++) {
    const [px, py] = at(x, y);
    if (!S.walls.has(x + ',' + y) && rows[y]?.[x] !== undefined) { rect(px, py, '#eadfc2'); rect(px, py, '#fffaf0', .03); continue; }
    const near = [-1, 0, 1].some(i => [-1, 0, 1].some(j => rows[y + j]?.[x + i] && rows[y + j][x + i] !== '#'));
    if (near) { rect(px, py, '#b8a4ed', .02); g.fillStyle = '#d3c6f7'; g.fillRect(px + s * .02, py + s * .02, s * .96, s * .14); }
  }
  const xy = k => at(...k.split(',').map(Number));
  const part = S.anim && !calm() ? Math.min(1, (Date.now() - S.anim.t0) / 110) : 1;
  const slide = (a, b) => [a[0] + (b[0] - a[0]) * part, a[1] + (b[1] - a[1]) * part];
  S.targets.forEach(k => { const [x, y] = xy(k); dot(x + s / 2, y + s / 2, .24, '#ff4d8b'); dot(x + s / 2, y + s / 2, .11, '#fffaf0'); });
  S.boxes.forEach(k => {
    const [x, y] = part < 1 && k === S.anim.to ? slide(xy(S.anim.from), xy(k)) : xy(k), ok = S.targets.has(k);
    rect(x, y, ok ? '#1f7a5c' : '#a8741c', .07); rect(x, y, ok ? '#6fd0ad' : '#f2c45a', .15);
    g.strokeStyle = ok ? '#1f7a5c' : '#a8741c'; g.lineWidth = s * .09; g.beginPath();
    g.moveTo(x + s * .18, y + s * .18); g.lineTo(x + s * .82, y + s * .82);
    g.moveTo(x + s * .82, y + s * .18); g.lineTo(x + s * .18, y + s * .82); g.stroke();
  });
  const [x, y] = part < 1 ? slide(at(...S.anim.p), at(...S.p)) : at(...S.p), cx = x + s / 2, cy = y + s / 2;
  dot(cx, cy + s * .1, .34, '#ff6b5a'); dot(cx, cy - s * .02, .2, '#f2c9a0');
  g.fillStyle = '#ff4d8b'; g.beginPath(); g.arc(cx, cy - s * .08, s * .23, Math.PI, 0); g.fill();
  g.fillRect(cx - s * .29, cy - s * .1, s * .58, s * .06);
  const age = S.party ? (Date.now() - S.party) / 1000 : 9;
  if (age < 1.8 && !calm()) for (let i = 0; i < 90; i++) {   // pháo giấy
    g.fillStyle = ['#ff4d8b', '#e8b94a', '#b8a4ed', '#6fd0ad', '#ffb084'][i % 5];
    g.fillRect((i * 137) % 1200 + Math.sin(age * 5 + i) * 30, (i * 71) % 500 - 500 + age * (500 + i % 7 * 90), 18, 10);
  }
}

function levelName(key) {
  const p = key.split(':');
  if (p[0] === 'classic') return `Cổ điển ${p[1]}`;
  if (p[0] === 'daily') return `Thử thách ${p[1].split('-').reverse().join('/')}`;
  if (p[0] === 'custom') return `Map tự tạo #${p[1]}`;
  return `Màn sinh ${p[3]} (${p[1]} thùng)`;
}

async function side() {
  try {
    const top = await api('board/' + encodeURIComponent(S.key));
    $('top').replaceChildren(); $('stats').replaceChildren(); $('history').replaceChildren();
    top.forEach(e => add($('top'), 'li', `${e.name}: ${e.moves} bước, ${e.seconds} giây`));
    if (!top.length) add($('top'), 'p', 'Chưa ai qua màn này.');
    done = user ? await api('progress') : {}; mark();
    if (!user) { add($('history'), 'li', 'Đăng nhập để xem.'); return add($('stats'), 'dt', 'Đăng nhập để xem.'); }
    const t = await api('stats');
    [['Chuỗi ngày thử thách',t.streak],['Chuỗi dài nhất',t.best_streak],['Ván đã chơi',t.played],['Ván thắng',t.wins],['Màn đã qua',t.levels],['Bước (ván thắng)',t.moves],['Lần đẩy thùng',t.pushes],['Phút (ván thắng)',Math.round(t.seconds/60)]]
      .forEach(([a, b]) => { add($('stats'), 'dt', a); add($('stats'), 'dd', b); });
    t.badges.forEach(b => { const n = add($('stats'), 'dt', (b.got ? '🏅 ' : '🔒 ') + b.name); n.title = b.desc;
      add($('stats'), 'dd', b.got ? 'Đã đạt' : b.desc.match(/\(([^)]+)\)/)?.[1] || 'Chưa').title = b.desc; });
    const runs = await api('history');
    $('history').replaceChildren();
    runs.forEach(r => add($('history'), 'li', `${new Date(r.started*1000).toLocaleDateString('vi-VN')}, ${levelName(r.level_key)}: ${r.moves} bước, ${r.seconds} giây, ${r.assisted ? 'có trợ giúp' : r.stars + ' sao'}${r.fast ? ', quá nhanh, không xếp hạng' : ''}`));
    if (!runs.length) add($('history'), 'li', 'Chưa có ván thắng nào.');
  } catch (e) { say(e.message); }
}

$('auth').onsubmit = async e => {
  e.preventDefault();
  try { const r = await api(e.submitter?.value || 'login', {name:$('name').value, password:$('pw').value}); setUser(r.user, r.admin); showCode(r.code); $('pw').value = ''; await loadMaps(); start(); }
  catch (x) { say(x.message); }
};
const showCode = c => { if (c) { $('code').textContent = c; $('newcode').hidden = false; } };
$('saved').onclick = () => { $('newcode').hidden = true; $('code').textContent = ''; };
$('getcode').onsubmit = async e => {
  e.preventDefault();
  try { showCode((await api('recovery', {password:$('codepw').value})).code); $('codepw').value = ''; }
  catch (x) { say(x.message); }
};
$('recover').onsubmit = async e => {
  e.preventDefault();
  try {
    const r = await api('recover', {name:$('rname').value, code:$('rcode').value, new:$('rnew').value});
    $('recover').reset(); $('forgot').open = false; showCode(r.code); say('Đã đổi mật khẩu. Đăng nhập bằng mật khẩu mới.');
  } catch (x) { say(x.message); }
};
$('logout').onclick = async () => { await api('logout', {}); forget(); setUser(null); await loadMaps(); start(); };
$('play').onclick = $('reset').onclick = e => { e.target.blur(); start(); };
$('change').onsubmit = async e => {
  e.preventDefault();
  try {
    const r = await api('password', {old:$('old').value, new:$('new').value});
    showCode(r.code);
    e.target.reset(); e.target.closest('details').open = false; say('Đã đổi mật khẩu.');
  } catch (x) { say(x.message); }
};
$('undo').onclick = undo;
// vuốt trên bàn chơi: kéo qua 24px là đi một ô, giữ tay kéo tiếp để đi nhiều ô
let swipe = null;
$('frame').onpointerdown = e => {
  if (e.pointerType === 'mouse') return;
  swipe = {x:e.clientX, y:e.clientY}; $('frame').setPointerCapture(e.pointerId);
};
$('frame').onpointermove = e => {
  if (!swipe) return;
  const dx = e.clientX - swipe.x, dy = e.clientY - swipe.y;
  if (Math.max(Math.abs(dx), Math.abs(dy)) < 24) return;
  move(Math.abs(dx) > Math.abs(dy) ? (dx > 0 ? 'r' : 'l') : (dy > 0 ? 'd' : 'u'));
  swipe = {x:e.clientX, y:e.clientY};
};
$('frame').onpointerup = $('frame').onpointercancel = () => swipe = null;
const label = () => $('mute').textContent = `Âm thanh: ${muted ? 'tắt' : 'bật'}`;
$('mute').onclick = e => { e.target.blur(); muted = !muted; try { localStorage.setItem('sokoban-tat-am', muted ? '1' : '0'); } catch {} label(); };
label();
// người 2 chơi cùng màn nhưng xoay 180°, để không nhìn lại được lời giải của người 1 (số bước tối ưu vẫn y hệt)
const turn180 = rows => { const w = Math.max(...rows.map(r => r.length)); return rows.map(r => r.padEnd(w, '#')).reverse().map(r => [...r].reverse().join('')); };
$('turn').onclick = e => { e.target.blur(); e.target.hidden = true; duo.turn = 2; load({...S.lv, rows: turn180(S.lv.rows)}); };

for (let i = 0; i < 100; i++) {
  const b = add($('editor'), 'button', '');
  b.type = 'button'; b.dataset.c = '-'; b.setAttribute('aria-label', `Hàng ${(i / 10 | 0) + 1}, cột ${i % 10 + 1}: -`);
  b.onclick = () => {
    let c = $('tool').value;
    if (c === '@') {
      $('editor').querySelectorAll('[data-c="@"],[data-c="+"]').forEach(o => o.dataset.c = o.dataset.c === '+' ? '.' : '-');
      if ('.+*'.includes(b.dataset.c)) c = '+';
    }
    b.dataset.c = c; b.setAttribute('aria-label', b.getAttribute('aria-label').slice(0, -1) + c);
  };
}
let maps = [], editing = null;
const picked = () => maps.find(m => `custom|${m.id}` === $('level').value && m.author === user);
const others = () => user && maps.find(m => `custom|${m.id}` === $('level').value && m.author !== user);
const owned = () => { $('mine').hidden = !picked(); $('report').hidden = !others(); };
$('report').onclick = async () => {
  const m = others();
  if (!m || !confirm(`Báo cáo map "${m.name}" là spam hoặc nội dung xấu? Map sẽ biến khỏi danh sách của bạn.`)) return;
  try {
    await api(`maps/${m.id}/report`, {});
    forget(); await loadMaps(); $('level').selectedIndex = 0; mark(); owned(); start();
    say('Đã báo cáo map. Cảm ơn bạn.');
  } catch (e) { say(e.message); }
};
function setEditing(id) {
  editing = id; $('newmap').hidden = id === null;
  $('savemap').textContent = id === null ? 'Kiểm tra và lưu map' : 'Lưu thay đổi';
}
function setCell(b, c) { b.dataset.c = c; b.setAttribute('aria-label', b.getAttribute('aria-label').slice(0, -1) + c); }
$('level').onchange = owned;
$('newmap').onclick = () => { setEditing(null); [...$('editor').children].forEach(b => setCell(b, '-')); $('mapname').value = ''; };
$('editmap').onclick = async () => {
  const id = picked()?.id;
  try {
    const m = await api(`maps/${id}`);
    [...$('editor').children].forEach((b, i) => setCell(b, m.rows[i / 10 | 0]?.[i % 10] || '-'));
    $('mapname').value = m.name; setEditing(id);
    $('mapmsg').textContent = 'Đổi bản đồ rồi lưu sẽ xóa bảng xếp hạng cũ của map này.';
  } catch (e) { $('mapmsg').textContent = e.message; }
};
$('delmap').onclick = async () => {
  const m = picked();
  if (!m || !confirm(`Xóa map "${m.name}" cùng bảng xếp hạng của nó?`)) return;
  try {
    await api(`maps/${m.id}/delete`, {});
    if (editing === m.id) $('newmap').click();
    forget(); await loadMaps(); $('level').selectedIndex = 0; mark(); owned(); start();
    $('mapmsg').textContent = 'Đã xóa map.';
  } catch (e) { $('mapmsg').textContent = e.message; }
};
async function loadMaps() {
  const list = maps = await api('maps'), chosen = $('level').value;
  [...$('level').options].filter(o => o.value.startsWith('custom|')).forEach(o => o.remove());
  list.forEach(m => $('level').add(new Option(`Map của ${m.author}: ${m.name}${m.hidden ? ' (đang bị ẩn)' : ''}`, `custom|${m.id}`)));
  if (list.some(m => `custom|${m.id}` === chosen)) $('level').value = chosen;
}
$('savemap').onclick = async () => {
  const cells = [...$('editor').children].map(b => b.dataset.c).join('');
  $('mapmsg').textContent = 'Đang kiểm tra lời giải…';
  try {
    const r = await api('maps', {id:editing, name:$('mapname').value, rows:cells.match(/.{10}/g)});
    await loadMaps(); $('level').value = `custom|${r.id}`; mark(); owned(); start(); setEditing(null);
    $('mapmsg').textContent = 'Đã lưu map.';
  } catch (e) { $('mapmsg').textContent = e.message; }
};
$('num').onchange = mark;
$('next').onclick = e => {
  e.target.blur();
  if ($('level').value.startsWith('gen|')) $('num').value = +$('num').value + 1;
  else $('level').selectedIndex++;
  mark(); start();
};
async function help(all) {
  const game = S;
  if (!game || game.won || game.ai || game.busy) return;
  if (game.duo || game.online) return say('Đấu đôi không dùng trợ giúp.');
  if (!game.run) return say('Đăng nhập rồi bấm Chơi lại để dùng gợi ý.');
  game.busy = true; say('AI đang tính…');
  try {
    const path = game.path, r = await api('hint', {run:game.run, moves:path});
    if (game !== S || path !== game.path) return;
    if (!all) return say(`Gợi ý: đi ${{u:'lên ↑', d:'xuống ↓', l:'sang trái ←', r:'sang phải →'}[r.moves[0]]}. Ván này không lên bảng xếp hạng.`);
    game.ai = true;
    for (const m of r.moves) {
      if (game !== S || game.won) break;
      move(m, true);
      await new Promise(done => setTimeout(done, 120));
    }
  } catch (e) { say(e.message); }
  finally { game.busy = game.ai = false; }
}
// báo cho server biết mình đang chơi (tab mở), để thời gian ván không tính lúc bỏ đi
setInterval(() => { if (user && S && S.run && !S.won && !S.replay && !document.hidden) api('beat', {run:S.run}).catch(() => {}); }, 10000);
$('hint').onclick = () => help(false);
$('solve').onclick = e => { e.target.blur(); help(true); };
document.querySelectorAll('[data-m]').forEach(b => b.onclick = () => move(b.dataset.m));
addEventListener('keydown', e => {
  if (e.target.matches('input,select') || e.ctrlKey || e.metaKey) return;
  const k = e.key.toLowerCase(), m = {arrowup:'u',w:'u',arrowdown:'d',s:'d',arrowleft:'l',a:'l',arrowright:'r',d:'r'}[k];
  if (m) { e.preventDefault(); move(m); } else if (k === 'z') undo(); else if (k === 'r') start(); else if (k === 'h') help(false);
});

api('config').then(async c => {
  cfg = c;
  const o = (v, t) => $('level').add(new Option(t, v));
  c.classic.forEach((n, i) => o(`classic|${i}`, `Cổ điển ${i+1}: ${n}`));
  c.diffs.forEach(d => o(`gen|${d}`, `Sinh tự động: ${d}`));
  o('daily|', 'Thử thách hôm nay');
  setUser(c.user, c.admin); await loadMaps().catch(e => say(e.message));
  const code = user && savedRoom();
  if (!code) { if (!restore()) start(); return; }
  await start(); watch(code);
});

// so sánh thuật toán giải trên màn đang chọn
const pick = () => { const [kind, a] = $('level').value.split('|'); return {kind, arg: kind === 'gen' ? `${a}:${$('num').value}` : a}; };
$('compare').onclick = async e => {
  const out = $('cmp'); out.replaceChildren(); add(out, 'p', 'Đang chạy 4 thuật toán, chờ vài giây…'); e.target.disabled = true;
  try {
    const rows = await api('compare', pick()); out.replaceChildren();
    const most = Math.max(1, ...rows.map(r => r.expanded));
    rows.forEach(r => {
      add(out, 'dt', `${r.algo}: ${r.solved ? r.moves + ' bước' : 'thất bại (' + ({timeout:'hết giờ', limit:'quá giới hạn nút', notfound:'không có lời giải'}[r.status] || r.status) + ')'}, ${r.seconds}s`);
      const dd = add(out, 'dd', `${r.expanded} nút mở `); const b = add(dd, 'progress', ''); b.max = most; b.value = r.expanded;
    });
  } catch (x) { out.replaceChildren(); add(out, 'p', x.message); }
  finally { e.target.disabled = false; }
};
// xem lại ván xếp hạng 1 của màn đang chơi
$('replay').onclick = async () => {
  if (user && !confirm('Xem lời giải của người khác thì các ván sau ở màn này không lên bảng xếp hạng. Tiếp tục?')) return;
  try {
    const r = await api('replay/' + encodeURIComponent(S.key));
    const mine = {...r, key:S.key}; load(mine); S.replay = S.ai = true; S.key = mine.key; $('next').hidden = true;
    const game = S; say(`Replay người đứng đầu: ${r.moves.length} bước.`);
    for (const m of r.moves) { if (game !== S) break; move(m, true); await new Promise(d => setTimeout(d, 150)); }
    if (game === S) game.ai = false;
  } catch (e) { say(e.message); }
};

// ---------- đấu online: hỏi máy chủ mỗi giây, máy chủ tự kiểm tra từng bước ----------
let room = null;
const DUEL = 'sokoban-phong';
function forgetRoom() { try { localStorage.removeItem(DUEL); } catch {} }
function savedRoom() { try { const v = JSON.parse(localStorage.getItem(DUEL)); return v && v.user === user ? v.code : null; } catch { return null; } }
function leave() { forgetRoom(); if (room) clearInterval(room.timer); room = null; $('roommsg').textContent = ''; }
function onlineText() {
  const j = room.last;
  return `${S.path.length} bước, ${j.mine.on}/${j.total} thùng vào đích. ${j.opp}: ${j.theirs.moves} bước, ${j.theirs.on}/${j.total} thùng vào đích.`;
}
async function tick() {
  const r = room;
  if (!r) return;
  try {
    const j = await api(`duel/${r.code}`, {moves: S && S.online && S.online === r.code ? S.path : null});
    if (room !== r) return;
    r.last = j;
    const msg = t => { $('roommsg').textContent = t; say(t); };
    if (j.status === 'waiting') return msg(`Phòng ${j.code}: đang chờ người thứ hai. Gửi mã này cho bạn của bạn.`);
    if (j.status === 'countdown') return msg(`${j.opp} đã vào phòng ${j.code}. Bắt đầu sau ${Math.ceil(j.wait)} giây.`);
    if (!S || S.online !== r.code) {
      duo = null; load({rows:j.rows, name:j.name, par:j.par}); S.online = r.code; $('next').hidden = true; keep();
      S.quiet = true;   // vào lại sau khi tải trang: đi lại các bước máy chủ đã lưu
      for (const m of j.path) { if (j.status === 'done') S.won = false; move(m); }
      S.quiet = false;
    }
    $('roommsg').textContent = `Phòng ${j.code}: ${j.me} gặp ${j.opp}.`;
    if (j.status === 'done') {
      clearInterval(r.timer); room = null; forgetRoom(); S.won = true; animate();
      return say(j.winner === 'me' ? `Bạn thắng! ${j.mine.moves} bước.` : `${j.opp} đã xong trước (${j.theirs.moves} bước). Bạn thua.`);
    }
    status();
  } catch (e) { say(e.message); }
}
function watch(code) {
  leave();
  room = {code, last:null, timer:setInterval(tick, 1000)};
  try { localStorage.setItem(DUEL, JSON.stringify({user, code})); } catch {}
  tick();
}
$('mkroom').onclick = async () => {
  if (!user) return say('Đăng nhập để đấu online.');
  const [kind, a] = $('level').value.split('|');
  try { watch((await api('duel/create', {kind, arg: kind === 'gen' ? `${a}:${$('num').value}` : a})).code); }
  catch (e) { say(e.message); }
};
$('joinroom').onclick = async () => {
  if (!user) return say('Đăng nhập để đấu online.');
  try { watch((await api('duel/join', {code:$('roomcode').value})).code); }
  catch (e) { say(e.message); }
};
