const $ = id => document.getElementById(id);
const say = (t, bad) => { $('msg').textContent = t; $('msg').style.color = bad ? '#b3261e' : ''; };

async function api(url, body) {
  const r = await fetch('/api/' + url, body && {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)});
  const j = await r.json().catch(() => ({error:'Máy chủ lỗi, thử lại'}));
  if (!r.ok) throw new Error(j.error);
  return j;
}
// mọi nội dung do người dùng nhập đều đi qua textContent, không bao giờ qua innerHTML
function fill(table, rows) {
  const body = $(table).tBodies[0]; body.replaceChildren();
  rows.forEach(({cells, actions, cls}) => {
    const tr = body.insertRow(); if (cls) tr.className = cls;
    cells.forEach(c => {
      const td = tr.insertCell();
      if (c instanceof Node) td.append(c); else td.textContent = c ?? '';
    });
    if (actions) {
      const td = tr.insertCell();
      actions.forEach(([label, fn, danger]) => {
        const b = document.createElement('button');
        b.type = 'button'; b.textContent = label; if (danger) b.className = 'danger';
        b.onclick = async () => {
          b.disabled = true;
          try { await fn(); } catch (e) { say(e.message, true); }
          finally { b.disabled = false; }
        };
        td.append(b);
      });
    }
  });
  if (!rows.length) { const td = body.insertRow().insertCell(); td.colSpan = 9; td.textContent = 'Không có dữ liệu.'; }
}
const when = s => new Date(s * 1000).toLocaleString('vi-VN');
const tag = (text, bad) => Object.assign(document.createElement('span'), {className:'tag' + (bad ? ' bad' : ''), textContent:text});

async function users() {
  const list = await api('admin/users?q=' + encodeURIComponent($('uq').value));
  fill('users', list.map(u => ({
    cells:[u.name, new Date(u.created * 1000).toLocaleDateString('vi-VN'), u.wins, u.maps,
           u.admin ? tag('Quản trị') : u.banned ? tag('Đã khóa', true) : 'Bình thường'],
    actions: u.admin ? [] : [
      [u.banned ? 'Mở khóa' : 'Khóa', async () => {
        if (!u.banned && !confirm(`Khóa tài khoản "${u.name}"? Người này bị đăng xuất, không đăng nhập được và biến khỏi bảng xếp hạng.`)) return;
        await api(`admin/users/${u.id}/ban`, {banned:!u.banned});
        say(`Đã ${u.banned ? 'mở khóa' : 'khóa'} "${u.name}".`); await refresh();
      }, !u.banned],
      ['Xóa mọi ván', async () => {
        if (!confirm(`Xóa TẤT CẢ ván của "${u.name}"? Không hoàn lại được.`)) return;
        const r = await api(`admin/users/${u.id}/purge`, {});
        say(`Đã xóa ${r.deleted} ván của "${u.name}".`); await refresh();
      }, true]],
  })));
}
async function runs() {
  const q = new URLSearchParams({user:$('ru').value, key:$('rk').value, sort:$('rs').value});
  const list = await api('admin/runs?' + q);
  fill('runs', list.map(r => {
    const speed = r.moves / Math.max(r.seconds, 0.1);
    return {
      cls: speed > 6 ? 'sus' : '',
      cells:[r.name, r.level_key, r.moves, r.seconds, speed.toFixed(1), (r.assisted ? 'có trợ giúp, ' : '') + (r.fast ? 'quá nhanh, không xếp hạng, ' : '') + when(r.started)],
      actions:[['Xóa ván', async () => {
        if (!confirm(`Xóa ván ${r.moves} bước của "${r.name}" ở màn ${r.level_key}?`)) return;
        await api(`admin/runs/${r.id}/delete`, {}); say('Đã xóa ván.'); await refresh();
      }, true]],
    };
  }));
}
async function maps() {
  const list = await api('admin/maps');
  fill('maps', list.map(m => ({
    cells:['custom:' + m.id, m.name, m.author, m.wins, m.reports, m.hidden ? tag('Đang ẩn', true) : 'Đang hiện'],
    actions:[...(m.hidden || m.reports ? [[m.hidden ? 'Khôi phục' : 'Bỏ báo cáo', async () => {
      await api(`admin/maps/${m.id}/hide`, {hidden:false}); say('Map đang hiện, báo cáo đã được xóa.'); await refresh();
    }]] : []), ...(m.hidden ? [] : [['Ẩn', async () => {
      await api(`admin/maps/${m.id}/hide`, {hidden:true}); say('Đã ẩn map.'); await refresh();
    }]]), ['Xóa map', async () => {
      if (!confirm(`Xóa map "${m.name}" của ${m.author} cùng mọi ván trên map này?`)) return;
      await api(`admin/maps/${m.id}/delete`, {}); say('Đã xóa map.'); await refresh();
    }, true]],
  })));
}
async function audit() {
  fill('audit', (await api('admin/audit')).map(a => ({cells:[when(a.at), a.admin, a.action, a.detail]})));
}
const refresh = () => Promise.all([users(), runs(), maps(), audit()]).catch(e => say(e.message, true));

$('uform').onsubmit = e => { e.preventDefault(); users().catch(x => say(x.message, true)); };
$('rform').onsubmit = e => { e.preventDefault(); runs().catch(x => say(x.message, true)); };
refresh();
