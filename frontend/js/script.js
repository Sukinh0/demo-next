/* Next Destinos — protótipo (JavaScript puro, sem bibliotecas). */
'use strict';

/* ======================================================================
   Dados estáticos
   ====================================================================== */
const AIRPORTS = [
  { code: 'GRU', city: 'São Paulo', label: 'São Paulo — GRU (Guarulhos)' },
  { code: 'CGH', city: 'São Paulo', label: 'São Paulo — CGH (Congonhas)' },
  { code: 'VCP', city: 'Campinas', label: 'Campinas — VCP (Viracopos)' },
  { code: 'GIG', city: 'Rio de Janeiro', label: 'Rio de Janeiro — GIG (Galeão)' },
  { code: 'SDU', city: 'Rio de Janeiro', label: 'Rio de Janeiro — SDU (Santos Dumont)' },
  { code: 'BSB', city: 'Brasília', label: 'Brasília — BSB' },
  { code: 'CNF', city: 'Belo Horizonte', label: 'Belo Horizonte — CNF (Confins)' },
  { code: 'SSA', city: 'Salvador', label: 'Salvador — SSA' },
  { code: 'REC', city: 'Recife', label: 'Recife — REC' },
  { code: 'FOR', city: 'Fortaleza', label: 'Fortaleza — FOR' },
  { code: 'MCZ', city: 'Maceió', label: 'Maceió — MCZ' },
  { code: 'FLN', city: 'Florianópolis', label: 'Florianópolis — FLN' },
  { code: 'POA', city: 'Porto Alegre', label: 'Porto Alegre — POA' },
  { code: 'CWB', city: 'Curitiba', label: 'Curitiba — CWB' },
  { code: 'NAT', city: 'Natal', label: 'Natal — NAT' },
  { code: 'JPA', city: 'João Pessoa', label: 'João Pessoa — JPA' },
  { code: 'AJU', city: 'Aracaju', label: 'Aracaju — AJU' },
  { code: 'SLZ', city: 'São Luís', label: 'São Luís — SLZ' },
  { code: 'BEL', city: 'Belém', label: 'Belém — BEL' },
  { code: 'MAO', city: 'Manaus', label: 'Manaus — MAO' },
  { code: 'VIX', city: 'Vitória', label: 'Vitória — VIX' },
  { code: 'GYN', city: 'Goiânia', label: 'Goiânia — GYN' },
  { code: 'BPS', city: 'Porto Seguro', label: 'Porto Seguro — BPS' },
  { code: 'IGU', city: 'Foz do Iguaçu', label: 'Foz do Iguaçu — IGU' },
  { code: 'CGB', city: 'Cuiabá', label: 'Cuiabá — CGB' },
  { code: 'CGR', city: 'Campo Grande', label: 'Campo Grande — CGR' },
];
const AIRPORT = Object.fromEntries(AIRPORTS.map(a => [a.code, a]));

const FEATURED = [
  { city: 'Recife', code: 'REC', emoji: '🏖️', sub: 'Pernambuco', bg: 'linear-gradient(135deg,#0f6e7c,#f4b27a)' },
  { city: 'Salvador', code: 'SSA', emoji: '🥁', sub: 'Bahia', bg: 'linear-gradient(135deg,#13315c,#e07a5f)' },
  { city: 'Fortaleza', code: 'FOR', emoji: '🌅', sub: 'Ceará', bg: 'linear-gradient(135deg,#0b2545,#1f8a9a)' },
  { city: 'Florianópolis', code: 'FLN', emoji: '🌊', sub: 'Santa Catarina', bg: 'linear-gradient(135deg,#0a5560,#7bc8a4)' },
  { city: 'Rio de Janeiro', code: 'GIG', emoji: '⛰️', sub: 'Rio de Janeiro', bg: 'linear-gradient(135deg,#13315c,#f2a33a)' },
  { city: 'Maceió', code: 'MCZ', emoji: '🐠', sub: 'Alagoas', bg: 'linear-gradient(135deg,#0f6e7c,#8fd3e0)' },
];

const DISCLAIMER = 'Os valores apresentados são estimativas e estão sujeitos à disponibilidade e alteração. Consulte nossa equipe para confirmar a cotação.';
const REQUEST_TIMEOUT_MS = 120000;

/* ======================================================================
   Estado
   ====================================================================== */
const state = {
  mode: 'flights',
  demo: false,
  config: { whatsapp_number: null, demo_forced: false, demo_scenario: null, demo_queried_at: null },
  trip: null,         // { origin, destination, depart, return, roundtrip, adults, package }
  stay: null,         // { query, check_in, check_out, nights, adults }
  legs: { out: null, back: null },   // { status, data, error, filters }
  activeLeg: 'out',
  hotels: null,       // { status, list, page, totalPages, error, place, source }
  sel: { out: null, back: null, hotel: null },
  cache: {},          // detalhes de hotéis já carregados (somente sob demanda)
  modal: null,
};

/* ======================================================================
   Utilitários
   ====================================================================== */
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const safeUrl = u => (/^https?:\/\//i.test(u || '') ? esc(u) : '');
const brl = v => (v == null ? '—' : v.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL', minimumFractionDigits: Number.isInteger(v) ? 0 : 2, maximumFractionDigits: 2 }));
const brl2 = v => (v == null ? '—' : v.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' }));
const plural = (n, s, p) => `${n} ${n === 1 ? s : p}`;
const pad = n => String(n).padStart(2, '0');
const fmtDur = m => `${Math.floor(m / 60)}h${pad(m % 60)}`;
const fmtTime = iso => iso.slice(11, 16);
const fmtDate = iso => (iso ? `${iso.slice(8, 10)}/${iso.slice(5, 7)}/${iso.slice(0, 4)}` : '');
const fmtDateTime = iso => {
  const d = new Date(iso); if (isNaN(d)) return '';
  const p = n => String(n).padStart(2, '0');
  return `${p(d.getDate())}/${p(d.getMonth() + 1)} às ${p(d.getHours())}:${p(d.getMinutes())}`;
};
const todayISO = () => { const d = new Date(); return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`; };
const addDays = (iso, n) => { const d = new Date(iso + 'T12:00:00'); d.setDate(d.getDate() + n); return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`; };
const nightsBetween = (a, b) => Math.round((new Date(b + 'T12:00:00') - new Date(a + 'T12:00:00')) / 86400000);
const cityOf = code => (AIRPORT[code] ? AIRPORT[code].city : code);
const airportShort = a => (a.name ? a.name.split('–')[0].replace('/', ' · ') : a.code);

function toast(msg) {
  const t = $('#toast');
  t.textContent = msg; t.hidden = false;
  clearTimeout(toast._t);
  toast._t = setTimeout(() => { t.hidden = true; }, 3200);
}

async function api(path, params) {
  const q = new URLSearchParams(params);
  if (state.demo) q.set('demo', 'true');
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), REQUEST_TIMEOUT_MS);
  let res;
  try {
    res = await fetch(`${path}?${q}`, { signal: ctl.signal });
  } catch (e) {
    const err = new Error(e.name === 'AbortError' ? 'A consulta demorou demais e foi interrompida.' : 'Não foi possível se comunicar com o servidor do protótipo.');
    err.code = e.name === 'AbortError' ? 'timeout' : 'network';
    throw err;
  } finally { clearTimeout(timer); }
  let data = null;
  try { data = await res.json(); } catch { /* sem corpo JSON */ }
  if (!res.ok || !data || data.ok === false) {
    const err = new Error(data?.error?.message || `Erro inesperado (HTTP ${res.status}).`);
    err.code = data?.error?.code || 'http_' + res.status;
    throw err;
  }
  return data;
}

const ERR_TITLES = {
  timeout: 'A consulta demorou demais',
  unavailable: 'Serviço indisponível',
  network: 'Servidor do protótipo inacessível',
  invalid_params: 'Parâmetros inválidos',
  no_demo_data: 'Sem dados de demonstração',
  upstream_error: 'Erro no serviço de consulta',
  upstream_rejected: 'Consulta recusada pelo serviço',
};

/* ======================================================================
   Inicialização
   ====================================================================== */
document.addEventListener('DOMContentLoaded', init);

async function init() {
  fillAirports();
  fillFeatured();
  const today = todayISO();
  ['f-depart', 'f-return', 'f-checkin', 'f-checkout'].forEach(id => { $('#' + id).min = today; });
  $('#f-origin').value = 'GRU';
  $('#f-dest').value = 'REC';
  $('#f-city').value = 'Recife';
  setDefaultDates();
  bindEvents();
  setMode('flights');

  try { Object.assign(state.config, await (await fetch('/api/config')).json()); } catch { /* segue sem config */ }
  if (state.config.demo_forced) { $('#chk-demo').checked = true; $('#chk-demo').disabled = true; toggleDemo(true, true); }
  refreshContact();
  checkHealth();
}

function setDefaultDates() {
  const start = addDays(todayISO(), 45);
  $('#f-depart').value = start; $('#f-return').value = addDays(start, 7);
  $('#f-checkin').value = start; $('#f-checkout').value = addDays(start, 7);
}

function fillAirports() {
  const opts = AIRPORTS.map(a => `<option value="${a.code}">${esc(a.label)}</option>`).join('');
  $('#f-origin').innerHTML = opts; $('#f-dest').innerHTML = opts;
  const cities = [...new Set(AIRPORTS.map(a => a.city))];
  $('#cities').innerHTML = cities.map(c => `<option value="${esc(c)}"></option>`).join('');
}

function fillFeatured() {
  $('#featured-grid').innerHTML = FEATURED.map(f =>
    `<button type="button" class="dest-card" data-action="dest" data-code="${f.code}" data-city="${esc(f.city)}" style="background:${f.bg}">
       <span class="emoji" aria-hidden="true">${f.emoji}</span><b>${esc(f.city)}</b><span>${esc(f.sub)}</span></button>`).join('');
}

async function checkHealth() {
  try {
    const h = await (await fetch('/api/health')).json();
    const down = [];
    if (!h.services.flights.up) down.push('passagens aéreas (porta 8001)');
    if (!h.services.hotels.up) down.push('hospedagens (porta 8002)');
    const box = $('#health-banner');
    if (down.length && !state.demo) {
      box.innerHTML = `Serviço de ${esc(down.join(' e '))} não está respondendo. Verifique se foi iniciado ou use o modo demonstração. <button class="link-btn" type="button" data-action="enable-demo">Ativar modo demonstração</button>`;
      box.hidden = false;
    } else box.hidden = true;
  } catch { /* backend inacessível: erros aparecem nas pesquisas */ }
}

/* ======================================================================
   Eventos
   ====================================================================== */
function bindEvents() {
  $('#search-form').addEventListener('submit', onSubmit);
  $$('.tab').forEach(t => t.addEventListener('click', () => setMode(t.dataset.mode)));
  $$('.nav-btn').forEach(b => b.addEventListener('click', () => { setMode(b.dataset.nav); $('#pesquisa').scrollIntoView(); }));
  $$('input[name=triptype]').forEach(r => r.addEventListener('change', syncFields));
  $('#chk-demo').addEventListener('change', e => toggleDemo(e.target.checked, true));
  $('#btn-demo-fill').addEventListener('click', fillDemoScenario);
  $('#btn-contact').addEventListener('click', () => contactAgency());
  $('#btn-summary-open').addEventListener('click', () => openSummary(true));
  $('#btn-summary-close').addEventListener('click', () => openSummary(false));
  $('#scrim').addEventListener('click', () => openSummary(false));
  $('#modal-close').addEventListener('click', closeModal);
  $('#hotel-modal').addEventListener('mousedown', e => { if (e.target.id === 'hotel-modal') closeModal(); });
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') { if (!$('#hotel-modal').hidden) closeModal(); else openSummary(false); }
  });
  document.addEventListener('click', onAction);
  document.addEventListener('change', onFilterChange);
  // fotografias indisponíveis -> substituto visual
  document.addEventListener('error', e => {
    const img = e.target;
    if (img.tagName === 'IMG' && img.classList.contains('ph')) {
      const box = document.createElement('div');
      box.className = 'photo-fallback';
      box.innerHTML = '<span>🏨</span>Foto indisponível';
      img.replaceWith(box);
    }
  }, true);
  // datas coerentes
  $('#f-depart').addEventListener('change', () => { const d = $('#f-depart').value; if (d && $('#f-return').value && $('#f-return').value < d) $('#f-return').value = d; $('#f-return').min = d || todayISO(); });
  $('#f-checkin').addEventListener('change', () => { const d = $('#f-checkin').value; if (d && ($('#f-checkout').value <= d)) $('#f-checkout').value = addDays(d, 1); $('#f-checkout').min = d || todayISO(); });
  $('#f-dest').addEventListener('change', () => { if (state.mode === 'package') $('#f-city').value = cityOf($('#f-dest').value); });
}

function setMode(mode) {
  state.mode = mode;
  $$('.tab').forEach(t => t.setAttribute('aria-selected', String(t.dataset.mode === mode)));
  $$('.nav-btn').forEach(b => b.classList.toggle('active', b.dataset.nav === mode));
  if (mode === 'package' && !$('#f-city').value) $('#f-city').value = cityOf($('#f-dest').value);
  syncFields();
}

function syncFields() {
  const mode = state.mode;
  const oneway = $('input[name=triptype]:checked').value === 'oneway';
  $$('.field').forEach(f => { f.hidden = !f.dataset.for.split(' ').includes(mode); });
  $('#grp-triptype').hidden = mode !== 'flights';
  $('#fld-return').hidden = $('#fld-return').hidden || (mode === 'flights' && oneway);
  $('#lbl-city').textContent = mode === 'package' ? 'Cidade da hospedagem' : 'Cidade ou nome do hotel';
  $('#form-error').hidden = true;
}

function onAction(e) {
  const el = e.target.closest('[data-action]');
  if (!el) return;
  const a = el.dataset.action;
  switch (a) {
    case 'select-flight': toggleFlight(el.dataset.leg, el.dataset.id); break;
    case 'leg-tab': state.activeLeg = el.dataset.leg; renderFlights(); break;
    case 'retry-flight': runFlightLeg(el.dataset.leg); break;
    case 'retry-hotels': runHotels(1); break;
    case 'more-hotels': runHotels(state.hotels.page + 1, true); break;
    case 'select-hotel': toggleHotel(el.dataset.id); break;
    case 'details': openModal(el.dataset.id); break;
    case 'modal-select': toggleHotel(el.dataset.id); closeModal(); break;
    case 'gal': galleryGo(el.dataset.dir); break;
    case 'gal-thumb': galleryShow(+el.dataset.i); break;
    case 'remove': removeSel(el.dataset.what); break;
    case 'change': changeSel(el.dataset.what); break;
    case 'whatsapp': sendWhatsApp(); break;
    case 'copy': copyQuote(); break;
    case 'dest': pickDestination(el.dataset.code, el.dataset.city); break;
    case 'enable-demo': $('#chk-demo').checked = true; toggleDemo(true, true); break;
  }
}

function onFilterChange(e) {
  const t = e.target;
  if (!t.dataset || !t.dataset.filter) return;
  const leg = state.legs[state.activeLeg];
  if (!leg) return;
  if (t.dataset.filter === 'direct') leg.filters.direct = t.checked; else leg.filters[t.dataset.filter] = t.value;
  renderFlightList();
}

/* ======================================================================
   Modo demonstração
   ====================================================================== */
function toggleDemo(on, reset) {
  state.demo = on;
  $('#demo-banner').hidden = !on;
  if (on) {
    $('#health-banner').hidden = true;
    const d = state.config.demo_queried_at;
    $('#demo-banner-date').textContent = d ? `· consulta original em ${fmtDate(d)}` : '';
    if (reset) fillDemoScenario();
  } else checkHealth();
  if (reset) resetAll();
}

function fillDemoScenario() {
  const sc = state.config.demo_scenario;
  if (!sc) return;
  const [ida, volta] = sc.flights;
  $('#f-origin').value = ida.origin; $('#f-dest').value = ida.destination;
  $('#f-depart').value = ida.date; $('#f-return').value = volta.date;
  $('#f-checkin').value = sc.hotels.check_in; $('#f-checkout').value = sc.hotels.check_out;
  $('#f-city').value = sc.hotels.query; $('#f-adults').value = sc.adults;
  $$('input[name=triptype]')[0].checked = true;
  syncFields();
  toast('Cenário de demonstração carregado. Clique em Pesquisar.');
}

function resetAll() {
  state.trip = null; state.stay = null; state.legs = { out: null, back: null };
  state.hotels = null; state.sel = { out: null, back: null, hotel: null }; state.cache = {};
  renderAll();
}

/* ======================================================================
   Pesquisa
   ====================================================================== */
function formError(msg) { const e = $('#form-error'); e.textContent = msg; e.hidden = !msg; return !msg; }

function readForm() {
  const mode = state.mode;
  const adults = parseInt($('#f-adults').value, 10);
  const today = todayISO();
  if (!(adults >= 1 && adults <= 8)) return formError('Informe de 1 a 8 adultos.') && null;
  if (mode === 'hotels') {
    const query = $('#f-city').value.trim();
    const ci = $('#f-checkin').value, co = $('#f-checkout').value;
    if (!query) return formError('Informe a cidade ou o nome do hotel.') && null;
    if (!ci || !co) return formError('Informe as datas de check-in e check-out.') && null;
    if (ci < today) return formError('O check-in não pode estar no passado.') && null;
    if (co <= ci) return formError('O check-out deve ser posterior ao check-in.') && null;
    if (nightsBetween(ci, co) > 30) return formError('A hospedagem pode ter no máximo 30 diárias.') && null;
    return { mode, query, ci, co, adults };
  }
  const origin = $('#f-origin').value, destination = $('#f-dest').value;
  const depart = $('#f-depart').value;
  const roundtrip = mode === 'package' || $('input[name=triptype]:checked').value === 'roundtrip';
  const ret = roundtrip ? $('#f-return').value : null;
  if (origin === destination) return formError('Origem e destino não podem ser o mesmo aeroporto.') && null;
  if (!depart) return formError('Informe a data de ida.') && null;
  if (depart < today) return formError('A data de ida não pode estar no passado.') && null;
  if (roundtrip && !ret) return formError('Informe a data de volta.') && null;
  if (roundtrip && ret < depart) return formError('A data de volta não pode ser anterior à ida.') && null;
  if (mode === 'package') {
    const query = $('#f-city').value.trim();
    if (!query) return formError('Informe a cidade da hospedagem.') && null;
    if (ret <= depart) return formError('Para pacotes, a volta deve ser pelo menos um dia depois da ida (check-out).') && null;
    if (nightsBetween(depart, ret) > 30) return formError('A hospedagem pode ter no máximo 30 diárias.') && null;
    return { mode, origin, destination, depart, ret, roundtrip, adults, query };
  }
  return { mode, origin, destination, depart, ret, roundtrip, adults };
}

async function onSubmit(e) {
  e.preventDefault();
  formError('');
  const f = readForm();
  if (!f) return;
  $('#resultados').hidden = false;

  if (f.mode === 'flights' || f.mode === 'package') {
    state.trip = { origin: f.origin, destination: f.destination, depart: f.depart, return: f.ret, roundtrip: f.roundtrip, adults: f.adults, package: f.mode === 'package' };
    state.sel.out = null; state.sel.back = null; state.activeLeg = 'out';
    state.legs = { out: newLeg(), back: f.roundtrip ? newLeg() : null };
  }
  if (f.mode === 'hotels' || f.mode === 'package') {
    state.stay = f.mode === 'hotels'
      ? { query: f.query, check_in: f.ci, check_out: f.co, adults: f.adults }
      : { query: f.query, check_in: f.depart, check_out: f.ret, adults: f.adults };
    state.stay.nights = nightsBetween(state.stay.check_in, state.stay.check_out);
    state.sel.hotel = null; state.cache = {};
  }
  if (f.mode === 'flights') { /* mantém a pesquisa de hotel anterior, se houver */ }
  renderAll();
  $('#resultados').scrollIntoView({ behavior: 'smooth', block: 'start' });

  const jobs = [];
  if (f.mode !== 'hotels') { jobs.push(runFlightLeg('out')); if (f.roundtrip) jobs.push(runFlightLeg('back')); }
  if (f.mode !== 'flights') jobs.push(runHotels(1));
  await Promise.allSettled(jobs);   // uma falha não interrompe as demais consultas
}

const newLeg = () => ({ status: 'loading', data: null, error: null, filters: { sort: 'price', direct: false, airline: '' } });

async function runFlightLeg(leg) {
  const t = state.trip;
  const [o, d, date] = leg === 'out' ? [t.origin, t.destination, t.depart] : [t.destination, t.origin, t.return];
  const prevFilters = state.legs[leg]?.filters;
  const L = state.legs[leg] = newLeg();
  if (prevFilters) L.filters = prevFilters;
  renderFlights();
  const myTrip = t;
  try {
    const data = await api('/api/flights', { origin: o, destination: d, date, adults: t.adults, currency: 'BRL' });
    if (state.trip !== myTrip) return;     // pesquisa substituída enquanto carregava
    L.status = 'ok'; L.data = data;
  } catch (err) {
    if (state.trip !== myTrip) return;
    L.status = 'error'; L.error = err;
  }
  renderFlights(); renderSummary();
}

async function runHotels(page, append = false) {
  const s = state.stay;
  const prev = state.hotels;
  if (!append) state.hotels = { status: 'loading', list: [], page: 1, totalPages: 1, error: null };
  else { prev.loadingMore = true; }
  renderHotels();
  const mine = s;
  try {
    const data = await api('/api/hotels', { query: s.query, check_in: s.check_in, check_out: s.check_out, adults: s.adults, currency: 'BRL', page });
    if (state.stay !== mine) return;
    const h = state.hotels;
    h.status = 'ok'; h.loadingMore = false; h.page = page; h.totalPages = data.total_pages || 1;
    h.place = data.place; h.source = data.source; h.queriedAt = data.queried_at; h.totalFound = data.total_found;
    h.list = append ? h.list.concat(data.hotels.filter(x => !h.list.some(y => y.id === x.id))) : data.hotels;
  } catch (err) {
    if (state.stay !== mine) return;
    if (append) { state.hotels.loadingMore = false; toast(err.message); }
    else { state.hotels.status = 'error'; state.hotels.error = err; }
  }
  renderHotels(); renderSummary();
}

function pickDestination(code, city) {
  if (state.mode === 'hotels') $('#f-city').value = city;
  else { $('#f-dest').value = code; if (state.mode === 'package') $('#f-city').value = city; }
  $('#pesquisa').scrollIntoView({ behavior: 'smooth' });
  toast(`Destino: ${city}`);
}

/* ======================================================================
   Renderização — voos
   ====================================================================== */
function renderAll() {
  const any = state.trip || state.stay;
  $('#resultados').hidden = !any;
  renderFlights(); renderHotels(); renderSummary();
}

function demoNotice(src) {
  return src === 'demo' ? `<div class="notice demo">MODO DEMONSTRAÇÃO — Dados previamente consultados${state.config.demo_queried_at ? ' (consulta original em ' + fmtDate(state.config.demo_queried_at) + ')' : ''}</div>` : '';
}

function errorBox(err, retryAttr, what) {
  const title = ERR_TITLES[err.code] || 'Não foi possível concluir a consulta';
  const retry = err.code === 'invalid_params' || err.code === 'no_demo_data' ? '' : `<button type="button" class="btn btn-outline btn-sm" ${retryAttr}>Tentar novamente</button>`;
  return `<div class="state-box err" role="alert"><div class="ico">⚠️</div><h3>${esc(title)}</h3><p>${esc(err.message)}</p><p class="muted">${esc(what)}</p>${retry}</div>`;
}

function renderFlights() {
  const sec = $('#sec-flights');
  const t = state.trip;
  if (!t) { sec.hidden = true; sec.innerHTML = ''; return; }
  sec.hidden = false;
  const legs = t.roundtrip ? ['out', 'back'] : ['out'];
  const route = `${cityOf(t.origin)} (${t.origin}) → ${cityOf(t.destination)} (${t.destination})`;
  const dates = t.roundtrip ? `${fmtDate(t.depart)} a ${fmtDate(t.return)}` : fmtDate(t.depart);
  const anyDemo = legs.some(l => state.legs[l]?.data?.source === 'demo');
  let html = `<div class="results-section"><div class="section-title"><h2>Passagens disponíveis</h2><span class="sub">${esc(route)} · ${dates} · ${plural(t.adults, 'adulto', 'adultos')}</span></div>`;
  if (anyDemo) html += demoNotice('demo');
  const cached = legs.map(l => state.legs[l]?.data).filter(x => x && (x.source === 'cache' || x.source === 'cache_stale'));
  if (cached.length) {
    const when = fmtDateTime(cached.map(x => x.queried_at).sort()[0]);
    const stale = cached.some(x => x.source === 'cache_stale');
    html += `<div class="notice">Valores de referência consultados em <strong>${when}</strong>${stale ? ' (a consulta em tempo real está indisponível no momento)' : ''}. Disponibilidade e preço final são confirmados pela nossa equipe.</div>`;
  }
  if (t.roundtrip) html += `<div class="notice">O preço de ida e volta é a <strong>soma de duas pesquisas independentes</strong> (ida e volta), e não necessariamente uma tarifa oficial de ida e volta.</div>`;
  html += `<div class="notice warn">* Preços estimados. A fonte de passagens não informa a moeda: o valor foi solicitado em reais (BRL), mas isso não pode ser confirmado.${t.adults > 1 ? ' Para ' + t.adults + ' adultos, o valor de cada voo já é o total do grupo (nos testes, cresce na proporção do número de passageiros); por isso não é multiplicado.' : ''}</div>`;
  if (t.roundtrip) {
    html += `<div class="leg-tabs" role="tablist">` + legs.map(l => {
      const lab = l === 'out' ? `Ida · ${t.origin} → ${t.destination}` : `Volta · ${t.destination} → ${t.origin}`;
      const dot = state.sel[l] ? '<span class="dot" title="Voo selecionado"></span>' : '';
      return `<button type="button" role="tab" class="leg-tab" data-action="leg-tab" data-leg="${l}" aria-selected="${state.activeLeg === l}">${lab}${dot}</button>`;
    }).join('') + `</div>`;
  }
  html += `<div id="flight-panel"></div></div>`;
  sec.innerHTML = html;
  renderFlightPanel();
}

function renderFlightPanel() {
  const L = state.legs[state.activeLeg];
  const panel = $('#flight-panel');
  if (!panel || !L) return;
  const leg = state.activeLeg;
  if (L.status === 'loading') {
    panel.innerHTML = `<div class="loading-line"><span class="spinner"></span>Consultando passagens… isso pode levar alguns segundos.</div><div class="flight-list">${'<div class="skeleton sk-flight"></div>'.repeat(3)}</div>`;
    return;
  }
  if (L.status === 'error') {
    panel.innerHTML = errorBox(L.error, `data-action="retry-flight" data-leg="${leg}"`, state.hotels && state.hotels.status === 'ok' ? 'As hospedagens abaixo continuam disponíveis.' : 'Os demais resultados não foram afetados.');
    return;
  }
  const flights = L.data.flights;
  if (!flights.length) {
    panel.innerHTML = `<div class="state-box"><div class="ico">🔎</div><h3>Nenhum voo encontrado</h3><p>Não há passagens para esta data e rota. Tente outra data ou aeroporto.</p></div>`;
    return;
  }
  const airlines = [...new Set(flights.flatMap(f => f.airlines))].sort();
  const F = L.filters;
  panel.innerHTML = `
    <div class="filters">
      <label>Ordenar
        <select data-filter="sort"><option value="price"${F.sort === 'price' ? ' selected' : ''}>Menor preço</option><option value="duration"${F.sort === 'duration' ? ' selected' : ''}>Menor duração</option></select>
      </label>
      <label><input type="checkbox" data-filter="direct"${F.direct ? ' checked' : ''}> Somente voos diretos</label>
      <label>Companhia
        <select data-filter="airline"><option value="">Todas</option>${airlines.map(a => `<option${F.airline === a ? ' selected' : ''}>${esc(a)}</option>`).join('')}</select>
      </label>
      <span class="count" id="flight-count"></span>
    </div>
    <div class="flight-list" id="flight-list"></div>`;
  renderFlightList();
}

function renderFlightList() {
  const L = state.legs[state.activeLeg];
  const box = $('#flight-list');
  if (!L || !box || L.status !== 'ok') return;
  const leg = state.activeLeg, F = L.filters;
  const all = L.data.flights;
  const prices = all.map(f => f.price).filter(p => p != null);
  const minPrice = prices.length ? Math.min(...prices) : null;
  const minDur = Math.min(...all.map(f => f.duration_minutes));
  let list = all.filter(f => (!F.direct || f.stops === 0) && (!F.airline || f.airlines.includes(F.airline)));
  list = [...list].sort(F.sort === 'duration'
    ? (a, b) => a.duration_minutes - b.duration_minutes || (a.price ?? 1e12) - (b.price ?? 1e12)
    : (a, b) => (a.price ?? 1e12) - (b.price ?? 1e12) || a.duration_minutes - b.duration_minutes);
  $('#flight-count').textContent = `${plural(list.length, 'voo', 'voos')} de ${all.length}`;
  if (!list.length) { box.innerHTML = `<div class="state-box"><div class="ico">🧭</div><h3>Nenhum voo com esses filtros</h3><p>Remova algum filtro para ver mais opções.</p></div>`; return; }
  box.innerHTML = list.map((f, i) => flightCard(f, leg, minPrice, minDur, i)).join('');
}

function flightCard(f, leg, minPrice, minDur, i) {
  const selected = state.sel[leg] && state.sel[leg].id === f.id;
  const cheap = f.price != null && f.price === minPrice;
  const fast = f.duration_minutes === minDur;
  const stops = f.stops === 0 ? '<div class="stops direct">Direto</div>' : `<div class="stops">${plural(f.stops, 'conexão', 'conexões')}</div>`;
  const conn = f.layovers.length ? `<span>🔁 Conexões: ${f.layovers.map(l => `${esc(l.airport)} (${fmtDur(l.minutes)})`).join(', ')}</span>` : '';
  return `<article class="flight-card${cheap ? ' cheapest' : ''}${selected ? ' selected' : ''}" style="animation-delay:${Math.min(i, 8) * 40}ms">
    <div>
      <div class="flight-top"><span class="airline">${esc(f.airline)}</span>
        ${cheap ? '<span class="badge">Menor preço</span>' : ''}${fast ? '<span class="badge soft">Mais rápido</span>' : ''}${selected ? '<span class="badge sel">Selecionado</span>' : ''}</div>
      <div class="flight-route">
        <div class="fp"><div class="fp-time">${fmtTime(f.departure)}</div><div class="fp-code">${esc(f.origin.code)}</div><div class="fp-name" title="${esc(f.origin.name)}">${esc(airportShort(f.origin))}</div></div>
        <div class="timeline"><div title="${f.duration_estimated ? 'Duração estimada (fuso não confirmado)' : 'Duração total, incluindo conexões'}">${f.duration_estimated ? '~' : ''}${fmtDur(f.duration_minutes)}</div><div class="bar"></div>${stops}</div>
        <div class="fp end"><div class="fp-time">${fmtTime(f.arrival)}${f.arrival_day_offset > 0 ? `<sup>+${f.arrival_day_offset}</sup>` : ''}</div><div class="fp-code">${esc(f.destination.code)}</div><div class="fp-name" title="${esc(f.destination.name)}">${esc(airportShort(f.destination))}</div></div>
      </div>
      <div class="flight-meta"><span>🛩️ ${esc(f.aircraft.join(' · ') || 'Aeronave não informada')}</span>${conn}${f.carbon_kg != null ? `<span>🌱 ${f.carbon_kg} kg CO₂${f.carbon_typical_kg ? ' (típico na rota: ' + f.carbon_typical_kg + ' kg)' : ''}</span>` : ''}</div>
    </div>
    <div class="flight-side">
      <div class="price">${f.price != null ? brl(f.price) : '—'}<small>${f.price != null ? 'preço estimado*' : 'preço indisponível'}</small></div>
      <button type="button" class="btn ${selected ? 'btn-outline' : 'btn-primary'} btn-sm" data-action="select-flight" data-leg="${leg}" data-id="${f.id}">${selected ? 'Remover seleção' : 'Selecionar voo'}</button>
    </div>
  </article>`;
}

function toggleFlight(leg, id) {
  if (state.sel[leg] && state.sel[leg].id === id) { state.sel[leg] = null; }
  else {
    const f = state.legs[leg].data.flights.find(x => x.id === id);
    if (!f) return;
    state.sel[leg] = { ...f, leg, source: state.legs[leg].data.source };
    if (state.trip.roundtrip && leg === 'out' && !state.sel.back && state.legs.back) toast('Voo de ida selecionado. Escolha agora o voo de volta.');
  }
  renderFlights(); renderSummary();
}

/* ======================================================================
   Renderização — hotéis
   ====================================================================== */
function renderHotels() {
  const sec = $('#sec-hotels');
  const s = state.stay, H = state.hotels;
  if (!s || !H) { sec.hidden = true; sec.innerHTML = ''; return; }
  sec.hidden = false;
  let html = `<div class="results-section" id="hotels-top"><div class="section-title"><h2>Hospedagens disponíveis</h2>
    <span class="sub">${esc(H.place || s.query)} · ${fmtDate(s.check_in)} a ${fmtDate(s.check_out)} (${plural(s.nights, 'diária', 'diárias')}) · ${plural(s.adults, 'adulto', 'adultos')}</span></div>`;
  if (H.status === 'ok' && H.source === 'demo') html += demoNotice('demo');
  if (H.status === 'loading') {
    html += `<div class="loading-line"><span class="spinner"></span>Consultando hospedagens…</div><div class="hotel-grid">${'<div class="skeleton sk-hotel"></div>'.repeat(3)}</div>`;
  } else if (H.status === 'error') {
    html += errorBox(H.error, 'data-action="retry-hotels"', state.legs.out && state.legs.out.status === 'ok' ? 'As passagens acima continuam disponíveis.' : 'Os demais resultados não foram afetados.');
  } else if (!H.list.length) {
    html += `<div class="state-box"><div class="ico">🔎</div><h3>Nenhuma hospedagem encontrada</h3><p>Tente outra cidade, outro nome ou outras datas.</p></div>`;
  } else {
    html += `<div class="notice">Valores por <strong>quarto</strong> para ${plural(s.adults, 'adulto', 'adultos')} em ${plural(s.nights, 'diária', 'diárias')}. A diária e o total são exibidos separadamente; o total já considera todo o período.</div>`;
    html += `<div class="hotel-grid">${H.list.map((h, i) => hotelCard(h, i)).join('')}</div>`;
    if (H.page < H.totalPages) html += `<div class="load-more"><button type="button" class="btn btn-outline" data-action="more-hotels"${H.loadingMore ? ' disabled' : ''}>${H.loadingMore ? 'Carregando…' : 'Carregar mais hospedagens'}</button></div>`;
  }
  sec.innerHTML = html + '</div>';
}

function photoImg(url, alt) {
  return url ? `<img class="ph" src="${safeUrl(url)}" alt="${esc(alt)}" loading="lazy" referrerpolicy="no-referrer">`
    : `<div class="photo-fallback"><span>🏨</span>Foto indisponível</div>`;
}

function starsHtml(n) { return n ? `<span class="stars" title="${n} estrelas" aria-label="${n} estrelas">${'★'.repeat(n)}</span>` : ''; }

function hotelCard(h, i) {
  const selected = state.sel.hotel && state.sel.hotel.id === h.id;
  const p = h.price;
  const am = h.amenities.slice(0, 4).map(a => `<span class="chip">${esc(a)}</span>`).join('');
  const price = p && p.total != null
    ? `<div class="nightly">${brl(p.nightly)}<small>por diária</small></div><div class="total">${brl(p.total)}<small>total · ${plural(p.nights, 'diária', 'diárias')}</small></div>`
    : `<div class="nightly" style="font-size:1rem">Preço indisponível<small>para este período</small></div>`;
  return `<article class="hotel-card${selected ? ' selected' : ''}" style="animation-delay:${Math.min(i, 9) * 35}ms">
    <div class="hotel-photo">${photoImg(h.thumbnail, h.name)}<span class="badge soft">${esc(h.type)}</span>${selected ? '<span class="badge sel">Selecionado</span>' : ''}</div>
    <div class="hotel-body">
      <div class="hotel-name">${esc(h.name)}</div>
      ${h.location ? `<div class="hotel-loc">📍 ${esc(h.location)}</div>` : ''}
      <div class="hotel-meta">${starsHtml(h.stars)}${h.rating != null ? `<span class="rating">${h.rating.toFixed(1).replace('.', ',')}</span>` : ''}${h.reviews_count ? `<span class="muted">${h.reviews_count.toLocaleString('pt-BR')} avaliações</span>` : ''}</div>
      ${am ? `<div class="chips">${am}</div>` : ''}
      <div class="hotel-price">${price}</div>
      <div class="hotel-actions">
        <button type="button" class="btn btn-outline btn-sm" data-action="details" data-id="${esc(h.id)}">Ver detalhes</button>
        <button type="button" class="btn ${selected ? 'btn-ghost' : 'btn-primary'} btn-sm" data-action="select-hotel" data-id="${esc(h.id)}">${selected ? 'Remover' : 'Selecionar hotel'}</button>
      </div>
    </div></article>`;
}

function toggleHotel(id) {
  if (state.sel.hotel && state.sel.hotel.id === id) { state.sel.hotel = null; }
  else {
    const h = state.hotels.list.find(x => x.id === id);
    if (!h) return;
    state.sel.hotel = { ...h, stay: { ...state.stay }, source: state.hotels.source };
  }
  renderHotels(); renderSummary();
}

/* ======================================================================
   Modal de detalhes (carregado somente sob demanda)
   ====================================================================== */
let lastFocus = null;

function stayParams() {
  const s = state.stay;
  return { check_in: s.check_in, check_out: s.check_out, adults: s.adults, currency: 'BRL' };
}

function openModal(id) {
  const h = state.hotels.list.find(x => x.id === id);
  if (!h) return;
  lastFocus = document.activeElement;
  const m = $('#hotel-modal');
  state.modal = { id, hotel: h, images: (h.images && h.images.length ? h.images : (h.thumbnail ? [h.thumbnail] : [])), idx: 0 };
  $('#modal-body').innerHTML = modalShell(h);
  m.hidden = false; document.body.style.overflow = 'hidden';
  renderGallery();
  $('#modal-close').focus();
  loadModalSections(h);
}

function closeModal() {
  $('#hotel-modal').hidden = true; document.body.style.overflow = ''; state.modal = null;
  if (lastFocus) lastFocus.focus();
}

function modalShell(h) {
  const sel = state.sel.hotel && state.sel.hotel.id === h.id;
  return `<div class="modal-content">
    <div class="gallery" id="gallery"></div>
    <div class="modal-pad">
      <h2 id="modal-title">${esc(h.name)}</h2>
      <div class="hotel-meta">${starsHtml(h.stars)}${h.rating != null ? `<span class="rating">${h.rating.toFixed(1).replace('.', ',')}</span>` : ''}${h.reviews_count ? `<span class="muted">${h.reviews_count.toLocaleString('pt-BR')} avaliações</span>` : ''}<span class="chip">${esc(h.type)}</span></div>
      <div class="hotel-loc" id="m-loc">${h.location ? '📍 ' + esc(h.location) : ''}</div>
      <div class="m-grid">
        <div>
          <div class="m-sec" id="m-desc"><h3>Sobre a hospedagem</h3><div class="mini-state"><span class="spinner"></span> Carregando…</div></div>
          <div class="m-sec" id="m-am"><h3>Comodidades</h3>${h.amenities.length ? `<div class="chips">${h.amenities.map(a => `<span class="chip">${esc(a)}</span>`).join('')}</div>` : '<div class="mini-state">Comodidades não informadas pela fonte.</div>'}</div>
          <div class="m-sec" id="m-near"></div>
        </div>
        <div>
          <div class="m-sec" id="m-info"><h3>Informações</h3><div class="mini-state"><span class="spinner"></span> Carregando…</div></div>
          <div class="m-sec" id="m-rev"></div>
        </div>
      </div>
      <div class="m-sec" id="m-prices"><h3>Preços por fornecedor</h3><div class="mini-state"><span class="spinner"></span> Consultando fornecedores…</div></div>
    </div>
    <div class="modal-foot">
      <button type="button" class="btn btn-ghost" onclick="closeModal()">Fechar</button>
      <button type="button" class="btn ${sel ? 'btn-outline' : 'btn-primary'}" data-action="modal-select" data-id="${esc(h.id)}">${sel ? 'Remover seleção' : 'Selecionar hotel'}</button>
    </div></div>`;
}

async function loadModalSections(h) {
  const key = `${h.id}|${state.stay.check_in}|${state.stay.check_out}|${state.stay.adults}|${state.demo}`;
  const cache = state.cache[key] || (state.cache[key] = {});
  const guard = fn => async () => { if (!state.modal || state.modal.id !== h.id) return; await fn(); };
  const reqs = [
    guard(async () => {
      try {
        cache.details = cache.details || await api('/api/hotels/details', { hotel: h.id, ...stayParams() });
        if (state.modal?.id === h.id) fillDetails(cache.details.hotel, h);
      } catch (e) { sectionError('#m-desc', 'Sobre a hospedagem', e); sectionError('#m-info', 'Informações', e); }
    }),
    guard(async () => {
      try {
        cache.prices = cache.prices || await api('/api/hotels/prices', { hotel: h.id, ...stayParams() });
        if (state.modal?.id === h.id) fillPrices(cache.prices, h);
      } catch (e) { sectionError('#m-prices', 'Preços por fornecedor', e); }
    }),
    guard(async () => {
      try {
        cache.photos = cache.photos || await api('/api/hotels/photos', { hotel: h.id });
        if (state.modal?.id === h.id && cache.photos.photos.length > state.modal.images.length) {
          state.modal.images = cache.photos.photos.map(p => p.url); state.modal.idx = 0; renderGallery();
        }
      } catch (e) { /* mantém as fotos já exibidas na pesquisa */ }
    }),
  ];
  await Promise.allSettled(reqs.map(r => r()));
}

function sectionError(sel, title, e) {
  const box = $(sel);
  if (box) box.innerHTML = `<h3>${esc(title)}</h3><div class="mini-state err">⚠️ ${esc(e.message)}</div>`;
}

function fillDetails(d, h) {
  const paras = (d.description || []).map(p => `<p>${esc(p)}</p>`).join('');
  $('#m-desc').innerHTML = `<h3>Sobre a hospedagem</h3>${paras || '<div class="mini-state">Descrição não informada pela fonte.</div>'}${d.neighborhood_description ? `<p class="muted">${esc(d.neighborhood)}: ${esc(d.neighborhood_description)}</p>` : ''}`;
  if (d.amenities && d.amenities.length) $('#m-am').innerHTML = `<h3>Comodidades</h3><div class="chips">${d.amenities.map(a => `<span class="chip">${esc(a)}</span>`).join('')}</div>`;
  if (d.address) $('#m-loc').innerHTML = '📍 ' + esc(d.address);
  const rows = [];
  if (d.check_in_time) rows.push(['Check-in', d.check_in_time]);
  if (d.check_out_time) rows.push(['Check-out', d.check_out_time]);
  if (d.phone) rows.push(['Telefone', esc(d.phone)]);
  if (d.website && safeUrl(d.website)) rows.push(['Site', `<a href="${safeUrl(d.website)}" target="_blank" rel="noopener noreferrer">${esc(d.website.replace(/^https?:\/\//, '').replace(/\/$/, ''))}</a>`]);
  if (d.maps_link && safeUrl(d.maps_link)) rows.push(['Mapa', `<a href="${safeUrl(d.maps_link)}" target="_blank" rel="noopener noreferrer">Abrir no Google Maps</a>`]);
  $('#m-info').innerHTML = `<h3>Informações</h3>${rows.length ? `<dl class="kv">${rows.map(r => `<dt>${r[0]}</dt><dd>${r[0] === 'Check-in' || r[0] === 'Check-out' ? esc(r[1]) : r[1]}</dd>`).join('')}</dl>` : '<div class="mini-state">Sem informações adicionais.</div>'}`;
  // avaliações
  let rev = '';
  if (d.rating_histogram && d.rating_histogram.length) {
    const max = Math.max(...d.rating_histogram.map(r => r.count || 0), 1);
    rev += `<div class="hist">${d.rating_histogram.map(r => `<div class="hist-row"><span>${r.stars}★</span><div class="hist-bar"><i style="width:${Math.round((r.count / max) * 100)}%"></i></div><span>${(r.count || 0).toLocaleString('pt-BR')}</span></div>`).join('')}</div>`;
  }
  if (d.source_ratings && d.source_ratings.length) rev += `<p class="muted" style="margin-top:10px">${d.source_ratings.map(s => `${esc(s.name)}: <strong>${String(s.rating).replace('.', ',')}</strong>/${s.max || 5} (${(s.reviews_count || 0).toLocaleString('pt-BR')})`).join(' · ')}</p>`;
  if (d.review_topics && d.review_topics.length) rev += `<div class="chips" style="margin-top:8px">${d.review_topics.filter(t => t.mentions).slice(0, 6).map(t => `<span class="chip" title="${t.positive || 0} positivas, ${t.negative || 0} negativas">${esc(t.name)} (${t.mentions})</span>`).join('')}</div>`;
  $('#m-rev').innerHTML = `<h3>Avaliações</h3>${rev || '<div class="mini-state">Sem avaliações detalhadas.</div>'}`;
  if (d.nearby && d.nearby.length) $('#m-near').innerHTML = `<h3>Nos arredores</h3><ul style="margin:0;padding-left:18px;font-size:.9rem;color:#33475a">${d.nearby.slice(0, 7).map(n => `<li>${esc(n.name)}${n.time ? ` <span class="muted">— ${esc(n.time)} ${esc(n.mode || '')}</span>` : ''}</li>`).join('')}</ul>`;
  if (d.images && d.images.length > state.modal.images.length) { state.modal.images = d.images; renderGallery(); }
}

function fillPrices(p, h) {
  const s = state.stay;
  const hp = h.price;
  let html = '<h3>Preços por fornecedor</h3>';
  if (hp && hp.total != null) {
    const parts = [];
    if (hp.base != null) parts.push(`diárias ${brl2(hp.base)}`);
    if (hp.taxes) parts.push(`impostos ${brl2(hp.taxes)}`);
    if (hp.fees) parts.push(`taxas ${brl2(hp.fees)}`);
    html += `<p><strong>Valor desta pesquisa</strong> (${fmtDate(s.check_in)} a ${fmtDate(s.check_out)}, ${plural(s.nights, 'diária', 'diárias')}, ${plural(s.adults, 'adulto', 'adultos')}): <strong>${brl2(hp.total)}</strong>${parts.length ? ` <span class="muted">(${parts.join(' + ')})</span>` : ''}.</p>`;
    if (!parts.length || (hp.taxes == null && hp.fees == null)) html += '<p class="muted">Taxas e impostos não detalhados pela fonte.</p>';
  }
  if (!p.dates_match && p.offers_window && p.offers_window.check_in) {
    const w = p.offers_window;
    html += `<div class="notice warn">As tarifas por fornecedor abaixo foram retornadas pela fonte para <strong>${fmtDate(w.check_in)} a ${fmtDate(w.check_out)}${w.nights ? ' (' + plural(w.nights, 'diária', 'diárias') + ')' : ''}</strong>, e não para o período pesquisado. Use-as apenas para comparar fornecedores; a estimativa da viagem usa o valor da pesquisa.</div>`;
  }
  if (!p.offers.length) html += '<div class="mini-state">Nenhum fornecedor retornou tarifa.</div>';
  else {
    html += `<table class="table"><thead><tr><th>Fornecedor</th><th class="num">Diária</th><th class="num">Total</th></tr></thead><tbody>${p.offers.map((o, i) => `<tr class="${i === 0 ? 'best' : ''}"><td>${esc(o.vendor)}${o.official ? ' <span class="badge soft">site oficial</span>' : ''}${i === 0 ? ' <span class="badge">menor valor</span>' : ''}</td><td class="num">${brl2(o.nightly)}</td><td class="num">${brl2(o.total)}</td></tr>`).join('')}</tbody></table>`;
  }
  $('#m-prices').innerHTML = html;
}

function renderGallery() {
  const g = $('#gallery'), M = state.modal;
  if (!g || !M) return;
  if (!M.images.length) { g.innerHTML = `<div class="gallery-main"><div class="photo-fallback"><span>🏨</span>Fotografias indisponíveis</div></div>`; return; }
  g.innerHTML = `<div class="gallery-main"><img class="ph" src="${safeUrl(M.images[M.idx])}" alt="Foto ${M.idx + 1} de ${esc(M.hotel.name)}" referrerpolicy="no-referrer">
    ${M.images.length > 1 ? `<button class="gallery-nav prev" data-action="gal" data-dir="-1" aria-label="Foto anterior">‹</button><button class="gallery-nav next" data-action="gal" data-dir="1" aria-label="Próxima foto">›</button>` : ''}
    <span class="gallery-count">${M.idx + 1} / ${M.images.length}</span></div>
    ${M.images.length > 1 ? `<div class="gallery-thumbs">${M.images.slice(0, 40).map((u, i) => `<button type="button" class="${i === M.idx ? 'on' : ''}" data-action="gal-thumb" data-i="${i}" aria-label="Ver foto ${i + 1}"><img class="ph" src="${safeUrl(u.replace(/=w\d+-h\d+-n-k-no$/, '=w168-h112-n-k-no'))}" alt="" loading="lazy" referrerpolicy="no-referrer"></button>`).join('')}</div>` : ''}`;
}
function galleryShow(i) { const M = state.modal; if (!M) return; M.idx = (i + M.images.length) % M.images.length; renderGallery(); }
function galleryGo(dir) { galleryShow(state.modal.idx + parseInt(dir, 10)); }

/* ======================================================================
   Resumo da viagem
   ====================================================================== */
function computeSummary() {
  const t = state.trip, s = state.stay, sel = state.sel;
  const flights = [sel.out, sel.back].filter(Boolean);
  const flightsTotal = flights.length ? flights.reduce((a, f) => a + (f.price || 0), 0) : null;
  const hotelTotal = sel.hotel && sel.hotel.price ? sel.hotel.price.total : null;
  const parts = [flightsTotal, hotelTotal].filter(v => v != null);
  const total = parts.length ? parts.reduce((a, b) => a + b, 0) : null;
  const missing = [];
  if (t && !sel.out) missing.push('voo de ida');
  if (t && t.roundtrip && !sel.back) missing.push('voo de volta');
  if (s && !sel.hotel) missing.push('hotel');
  const adults = t ? t.adults : (s ? s.adults : 1);
  const period = t ? { from: t.depart, to: t.roundtrip ? t.return : null } : (s ? { from: s.check_in, to: s.check_out } : null);
  return { t, s, sel, flights, flightsTotal, hotelTotal, total, missing, adults, period };
}

function selFlightHtml(f, label, what) {
  if (!f) return `<div class="sum-block"><div class="sum-label">${label}</div><div class="sum-none">Nenhum voo selecionado</div></div>`;
  return `<div class="sum-block"><div class="sum-label">${label}</div>
    <div class="sum-main">${esc(f.airline)} · ${esc(f.origin.code)} ${fmtTime(f.departure)} → ${esc(f.destination.code)} ${fmtTime(f.arrival)}${f.arrival_day_offset ? ' (+' + f.arrival_day_offset + ')' : ''}</div>
    <div class="sum-sub">${fmtDate(f.departure.slice(0, 10))} · ${f.duration_estimated ? '~' : ''}${fmtDur(f.duration_minutes)} · ${f.stops === 0 ? 'direto' : plural(f.stops, 'conexão', 'conexões')}</div>
    <div class="sum-row"><span class="sum-sub">Preço estimado*</span><strong>${f.price != null ? brl(f.price) : 'indisponível'}</strong></div>
    <div class="sum-actions"><button type="button" class="btn btn-outline" data-action="change" data-what="${what}">Alterar</button><button type="button" class="btn btn-ghost" data-action="remove" data-what="${what}">Remover</button></div></div>`;
}

function renderSummary() {
  const S = computeSummary();
  const body = $('#summary-body');
  const has = S.t || S.s;
  $('#summary-bar').hidden = !has;
  document.body.classList.toggle('has-bar', !!has);
  $('#bar-total').textContent = S.total != null ? brl2(S.total) : '—';
  if (!has) { body.innerHTML = ''; return; }
  const isDemo = [S.sel.out, S.sel.back, S.sel.hotel].some(x => x && x.source === 'demo');
  let html = '';
  if (isDemo) html += `<div class="notice demo">MODO DEMONSTRAÇÃO — Dados previamente consultados</div>`;

  // Origem e destino / período / passageiros
  const route = S.t ? `${cityOf(S.t.origin)} (${S.t.origin}) → ${cityOf(S.t.destination)} (${S.t.destination})`
    : `Destino: ${esc(state.hotels?.place || S.s.query)}`;
  html += `<div class="sum-block"><div class="sum-label">Origem e destino</div><div class="sum-main">${esc(route)}</div>
    <div class="sum-row" style="margin-top:6px"><span class="sum-sub">Período da viagem</span><span>${S.period.to ? `${fmtDate(S.period.from)} a ${fmtDate(S.period.to)}` : fmtDate(S.period.from)}</span></div>
    <div class="sum-row"><span class="sum-sub">Passageiros</span><span>${plural(S.adults, 'adulto', 'adultos')}</span></div></div>`;

  if (S.t) {
    html += selFlightHtml(S.sel.out, 'Voo de ida', 'out');
    if (S.t.roundtrip) html += selFlightHtml(S.sel.back, 'Voo de volta', 'back');
  }
  if (S.s) {
    const h = S.sel.hotel;
    if (!h) html += `<div class="sum-block"><div class="sum-label">Hotel</div><div class="sum-none">Nenhum hotel selecionado</div></div>`;
    else {
      const p = h.price, st = h.stay;
      html += `<div class="sum-block"><div class="sum-label">Hotel</div><div class="sum-main">${esc(h.name)}${h.stars ? ' · ' + h.stars + '★' : ''}</div>
        <div class="sum-sub">${esc(h.location || '')}</div>
        <div class="sum-row"><span class="sum-sub">Diárias</span><span>${plural(st.nights, 'diária', 'diárias')} (${fmtDate(st.check_in)} a ${fmtDate(st.check_out)})</span></div>
        ${p && p.nightly != null ? `<div class="sum-row"><span class="sum-sub">Valor da diária</span><span>${brl2(p.nightly)}</span></div>` : ''}
        <div class="sum-row"><span class="sum-sub">Total da hospedagem</span><strong>${p && p.total != null ? brl2(p.total) : 'indisponível'}</strong></div>
        <div class="sum-actions"><button type="button" class="btn btn-outline" data-action="change" data-what="hotel">Alterar</button><button type="button" class="btn btn-ghost" data-action="remove" data-what="hotel">Remover</button></div></div>`;
    }
  }

  // Valores
  html += `<div class="sum-block"><div class="sum-label">Valores</div>
    <div class="sum-row"><span>Passagens</span><strong>${S.flightsTotal != null ? brl2(S.flightsTotal) : '—'}</strong></div>
    <div class="sum-row"><span>Hospedagem</span><strong>${S.hotelTotal != null ? brl2(S.hotelTotal) : '—'}</strong></div></div>`;
  html += `<div class="sum-total"><div class="lbl">${S.missing.length && S.total != null ? 'Total estimado (parcial)' : 'Valor total estimado'}</div><div class="val">${S.total != null ? brl2(S.total) : '—'}</div></div>`;

  const notes = [];
  if (S.missing.length && S.total != null) notes.push(`Estimativa parcial: ainda falta selecionar ${S.missing.join(', ')}.`);
  if (S.flights.length) notes.push('Passagens: moeda BRL solicitada à fonte, que não a confirma no retorno; valores somados como retornados.');
  if (S.flights.length && S.t.adults > 1) notes.push(`Passagens: o valor de cada voo já é o total para os ${S.t.adults} passageiros; não foi multiplicado.`);
  if (S.flights.length === 2) notes.push('Ida e volta somam duas pesquisas independentes; não é necessariamente uma tarifa oficial de ida e volta.');
  if (S.sel.hotel) notes.push(`Hospedagem: valor do quarto para ${plural(S.sel.hotel.stay.adults, 'adulto', 'adultos')} no período, como retornado pela fonte; não foi multiplicado.`);
  if (S.t && S.s && S.sel.hotel && (S.sel.hotel.stay.check_in !== S.t.depart || (S.t.roundtrip && S.sel.hotel.stay.check_out !== S.t.return))) notes.push('Atenção: as datas da hospedagem diferem das datas dos voos.');
  if (S.t && S.s && S.t.adults !== S.s.adults) notes.push('Atenção: a quantidade de adultos difere entre voos e hospedagem.');
  html += `<div class="sum-disclaimer">${esc(DISCLAIMER)}</div>`;
  if (notes.length) html += `<ul class="sum-notes">${notes.map(n => `<li>${esc(n)}</li>`).join('')}</ul>`;

  const hasNumber = !!state.config.whatsapp_number;
  const canQuote = S.total != null || S.flights.length || S.sel.hotel;
  html += `<div class="sum-cta">
    ${hasNumber ? `<button type="button" class="btn btn-wa btn-block" data-action="whatsapp"${canQuote ? '' : ' disabled'}>Solicitar cotação pelo WhatsApp</button>` : ''}
    <button type="button" class="btn ${hasNumber ? 'btn-outline' : 'btn-primary'} btn-block" data-action="copy"${canQuote ? '' : ' disabled'}>Copiar cotação</button>
  </div>`;
  if (!hasNumber) html += `<p class="sum-hint">O número oficial de WhatsApp da agência ainda não foi configurado (variável WHATSAPP_NUMBER). Copie a cotação e envie à equipe.</p>`;
  else if (!canQuote) html += `<p class="sum-hint">Selecione ao menos uma opção para solicitar a cotação.</p>`;
  body.innerHTML = html;
}

function removeSel(what) {
  state.sel[what] = null;
  renderFlights(); renderHotels(); renderSummary();
}

function changeSel(what) {
  openSummary(false);
  if (what === 'hotel') $('#sec-hotels').scrollIntoView({ behavior: 'smooth' });
  else { state.activeLeg = what; renderFlights(); $('#sec-flights').scrollIntoView({ behavior: 'smooth' }); }
}

function openSummary(open) {
  $('#summary').classList.toggle('open', open);
  $('#scrim').hidden = !open;
}

/* ======================================================================
   Cotação / WhatsApp
   ====================================================================== */
function flightLine(f) {
  const day = fmtDate(f.departure.slice(0, 10));
  const arrNext = f.arrival_day_offset ? ` (+${f.arrival_day_offset} dia)` : '';
  const stops = f.stops === 0 ? 'direto' : plural(f.stops, 'conexão', 'conexões') + ' (' + f.layovers.map(l => l.airport).join(', ') + ')';
  return `${f.airline} — ${day}, ${f.origin.code} ${fmtTime(f.departure)} → ${f.destination.code} ${fmtTime(f.arrival)}${arrNext}, ${stops}, ${f.duration_estimated ? '~' : ''}${fmtDur(f.duration_minutes)} — ${f.price != null ? brl2(f.price) : 'preço indisponível'} (estimado)`;
}

function buildQuote() {
  const S = computeSummary();
  const L = ['Olá, equipe Next Destinos!', '', 'Gostaria de solicitar uma cotação para a seguinte viagem:', ''];
  if (S.t) L.push(`Origem: ${cityOf(S.t.origin)}`, `Destino: ${cityOf(S.t.destination)}`);
  else L.push(`Destino: ${state.hotels?.place || S.s.query}`);
  L.push(`Período: ${S.period.to ? fmtDate(S.period.from) + ' a ' + fmtDate(S.period.to) : fmtDate(S.period.from)}`);
  L.push(`Passageiros: ${plural(S.adults, 'adulto', 'adultos')}`, '');
  if (S.t) {
    L.push(`Voo de ida: ${S.sel.out ? flightLine(S.sel.out) : 'ainda não selecionado'}`);
    if (S.t.roundtrip) L.push(`Voo de volta: ${S.sel.back ? flightLine(S.sel.back) : 'ainda não selecionado'}`);
  }
  if (S.s) {
    const h = S.sel.hotel;
    if (h) {
      const p = h.price;
      L.push(`Hospedagem: ${h.name}${h.stars ? ' (' + h.stars + ' estrelas)' : ''} — ${plural(h.stay.nights, 'diária', 'diárias')} (${fmtDate(h.stay.check_in)} a ${fmtDate(h.stay.check_out)}), quarto para ${plural(h.stay.adults, 'adulto', 'adultos')}${p && p.total != null ? ` — diária ${brl2(p.nightly)}, total ${brl2(p.total)}` : ' — preço indisponível'}`);
    } else L.push('Hospedagem: ainda não selecionada');
  }
  L.push('', `Valor total estimado: ${S.total != null ? brl2(S.total) : 'a confirmar'}${S.missing.length ? ' (parcial: falta ' + S.missing.join(', ') + ')' : ''}`);
  if (S.flights.length && S.t.roundtrip && S.flights.length === 2) L.push('(Ida e volta correspondem a duas pesquisas independentes de passagens.)');
  L.push('', 'Gostaria de confirmar a disponibilidade e os valores.');
  if (state.demo) L.push('', '[Mensagem gerada em MODO DEMONSTRAÇÃO — dados previamente consultados]');
  return L.join('\n');
}

function sendWhatsApp() {
  const n = state.config.whatsapp_number;
  if (!n) return copyQuote();
  window.open(`https://wa.me/${n}?text=${encodeURIComponent(buildQuote())}`, '_blank', 'noopener');
}

async function copyQuote() {
  const text = buildQuote();
  try { await navigator.clipboard.writeText(text); }
  catch {
    const ta = document.createElement('textarea');
    ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0';
    document.body.appendChild(ta); ta.select();
    try { document.execCommand('copy'); } catch { /* ignora */ }
    ta.remove();
  }
  toast('Cotação copiada. Cole na conversa com a equipe.');
}

function refreshContact() {
  $('#btn-contact').title = state.config.whatsapp_number ? 'Falar com a equipe pelo WhatsApp' : 'Número de WhatsApp ainda não configurado';
}

function contactAgency() {
  const n = state.config.whatsapp_number;
  if (!n) { toast('O número oficial de WhatsApp ainda não foi configurado neste protótipo.'); return; }
  window.open(`https://wa.me/${n}?text=${encodeURIComponent('Olá, equipe Next Destinos! Gostaria de mais informações sobre viagens.')}`, '_blank', 'noopener');
}

window.closeModal = closeModal;
