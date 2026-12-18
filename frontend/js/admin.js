'use strict';
const $ = s => document.querySelector(s);
let KEY = '';
try { KEY = sessionStorage.getItem('admkey') || ''; } catch (e) {}

async function call(method, url, body) {
  const r = await fetch(url, { method, headers: { 'Content-Type': 'application/json', 'X-Admin-Key': KEY }, body: body ? JSON.stringify(body) : undefined });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error((j.error && j.error.message) || ('Erro ' + r.status));
  return j;
}
const when = iso => { const d = new Date(iso); if (isNaN(d)) return '—'; return d.toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' }); };

function rowHtml(r) {
  const tr = document.createElement('tr');
  tr.innerHTML = '<td><input class="iata o" maxlength="3"></td><td><input class="iata d" maxlength="3"></td>' +
    '<td><input class="num n" type="number" min="1" max="8"></td><td><input class="b" type="checkbox"></td>' +
    '<td><button type="button" class="del">Remover</button></td>';
  tr.querySelector('.o').value = r.origin || ''; tr.querySelector('.d').value = r.destination || '';
  tr.querySelector('.n').value = r.adults || 1; tr.querySelector('.b').checked = !!r.both_ways;
  tr.querySelector('.del').onclick = () => tr.remove();
  $('#rows').appendChild(tr);
}
function collect() {
  return [...document.querySelectorAll('#rows tr')].map(tr => ({
    origin: tr.querySelector('.o').value.trim().toUpperCase(), destination: tr.querySelector('.d').value.trim().toUpperCase(),
    adults: +tr.querySelector('.n').value || 1, both_ways: tr.querySelector('.b').checked
  })).filter(r => r.origin || r.destination);
}
function show(cfg) {
  const s = cfg.settings;
  $('#freq').value = String(s.frequency_days); $('#hour').value = String(s.hour); $('#window').value = s.window_days;
  $('#rows').innerHTML = ''; (cfg.routes.length ? cfg.routes : [{}]).forEach(rowHtml);
  const st = cfg.status || {}, c = cfg.cache || {};
  const lines = [];
  lines.push(st.last_run_at ? `Última atualização: ${when(st.last_run_at)} · ${st.ok ?? 0} consultas com sucesso, ${st.failed ?? 0} sem resultado.` : 'O coletor ainda não registrou nenhuma atualização.');
  if (st.running) lines.push(`Em andamento: ${st.done ?? 0} de ${st.total ?? '?'}.`);
  if (st.message) lines.push(st.message);
  lines.push(`Valores guardados: ${c.entries || 0}${c.newest ? ' (mais recente em ' + when(c.newest) + ')' : ''}.`);
  $('#status').innerHTML = lines.map(l => '<div></div>').join('');
  [...$('#status').children].forEach((el, i) => el.textContent = lines[i]);
}
async function load() {
  const cfg = await call('GET', '/api/admin/config');
  $('#login').hidden = true; $('#app').hidden = false; show(cfg);
}
function msg(t, ok) { const m = $('#msg'); m.textContent = t; m.className = ok ? 'ok' : 'err'; }

for (let h = 0; h < 24; h++) $('#hour').add(new Option(String(h).padStart(2, '0') + ':00', h));
$('#add').onclick = () => rowHtml({});
$('#enter').onclick = async () => {
  KEY = $('#pw').value;
  try { await load(); try { sessionStorage.setItem('admkey', KEY); } catch (e) {} } catch (e) { $('#loginmsg').textContent = e.message; }
};
$('#pw').addEventListener('keydown', e => { if (e.key === 'Enter') $('#enter').click(); });
$('#save').onclick = async () => {
  try {
    const cfg = await call('PUT', '/api/admin/config', { settings: { frequency_days: +$('#freq').value, hour: +$('#hour').value, window_days: +$('#window').value }, routes: collect() });
    show(cfg); msg('Salvo. O coletor aplica na próxima verificação.', true);
  } catch (e) { msg(e.message, false); }
};
$('#run').onclick = async () => {
  try { await call('POST', '/api/admin/run-now'); msg('Atualização solicitada. O coletor inicia em até 1 minuto.', true); } catch (e) { msg(e.message, false); }
};
if (KEY) load().catch(() => {});
