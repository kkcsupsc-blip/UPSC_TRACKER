'use strict';
/* UPSC 2028 Tracker — frontend. All planning rules live on the server (engine.py). */

// ── Utilities ───────────────────────────────────────────────────────────────
const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const STREAM = { gs: 'GS Core', s2: 'Stream 2' };
const LANE = { rev: 'Revision', learn: 'Learning', ca: 'Current affairs', test: 'Sunday test', errlog: 'Error log', buffer: 'Spillover buffer',
  sweep: 'Note sweep', mock: 'Mock exam', csat: 'CSAT', review: 'Post-mortem', answers: 'Answer writing', essay: 'Essay', ethics: 'Ethics', interview: 'Interview prep', reserved: 'Reserved block', extra: 'Extra GS Core block', practice: 'Daily practice' };
const PAPER = { GS1: 'GS 1', GS2: 'GS 2', GS3: 'GS 3', GS4: 'GS 4', OPT1: 'Sociology I', OPT2: 'Sociology II', ESSAY: 'Essay', PRELIMS: 'Prelims', CSAT: 'CSAT', LANG: 'Language' };
const THEMES = [
  ['black-gold', 'Black & Gold', ['#0a0a0a', '#d4af37']], ['midnight-navy', 'Midnight Navy', ['#0f1117', '#6366f1']],
  ['arc-dark', 'Arc Dark', ['#1a1b26', '#7aa2f7']], ['solarized-dark', 'Solarized Dark', ['#002b36', '#268bd2']],
  ['crimson-noir', 'Crimson Noir', ['#0d0d0d', '#dc2626']], ['forest-green', 'Forest Green', ['#0a100e', '#22c55e']],
];

function fmtDate(iso, withYear = true) {
  if (!iso) return '—';
  const [y, m, d] = iso.split('-').map(Number);
  return `${d} ${MONTHS[m - 1]}${withYear ? ' ' + y : ''}`;
}
function localISO() { const n = new Date(); return `${n.getFullYear()}-${String(n.getMonth() + 1).padStart(2, '0')}-${String(n.getDate()).padStart(2, '0')}`; }
function fmtMins(minutes) {
  const m = Math.max(0, Math.round(minutes || 0));
  if (m < 60) return `${m}m`;
  return `${Math.floor(m / 60)}h${m % 60 ? ' ' + (m % 60) + 'm' : ''}`;
}
function milestoneWhen(m) { return m.approx ? (/^\d{4}-\d{2}-\d{2}$/.test(m.when) ? '~' + fmtDate(m.when) : esc(m.when)) : fmtDate(m.date); }
function caLine(ca) {
  if (!ca) return '';
  const subjects = (ca.gateSubjects || []).join(' + ') || 'the gate subjects';
  if (ca.state === 'locked') return `Current affairs starts after ${esc(subjects)} (projected ${fmtDate(ca.projectedUnlock)}; latest ${fmtDate(ca.capDate)}). Until then its time goes to learning.`;
  if (ca.state === 'catchup') return `Current affairs is open · ${ca.backlog.length} monthly magazine(s) to catch up on Saturdays.`;
  return 'Current affairs is open · UPSC Key daily, consolidation on Saturdays.';
}
function fmtHours(hours) { return fmtMins((hours || 0) * 60); }
function daysBetween(a, b) { return Math.round((Date.parse(b) - Date.parse(a)) / 86400000); }
function slackChip(days, label = '') {
  if (days === null || days === undefined) return `<span class="chip">not projected</span>`;
  const cls = days >= 7 ? 'good' : days >= 0 ? 'warn' : 'bad';
  return `<span class="chip ${cls}">${days >= 0 ? `${days}d slack` : `${-days}d late`}${label}</span>`;
}
function healthBar(h) {
  const total = (h.green || 0) + (h.amber || 0) + (h.red || 0);
  if (!total) return `<div class="health-bar" title="No learned topics yet"></div>`;
  const pct = n => `${(100 * n / total).toFixed(1)}%`;
  return `<div class="health-bar" title="${h.green} green · ${h.amber} amber · ${h.red} red"><span class="g" style="width:${pct(h.green)}"></span><span class="a" style="width:${pct(h.amber)}"></span><span class="r" style="width:${pct(h.red)}"></span></div>`;
}

async function api(url, method = 'GET', body = null) {
  const options = { method, headers: {} };
  if (body !== null) { options.headers['Content-Type'] = 'application/json'; options.body = JSON.stringify(body); }
  const response = await fetch(url, options);
  if (response.status === 401) { location.href = '/login'; throw new Error('Not logged in'); }
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(payload.error || `Request failed (${response.status})`);
  return payload;
}
async function act(promise, success) {
  try {
    const result = await promise;
    if (success) toast(typeof success === 'function' ? success(result) : success);
    return result;
  } catch (error) { toast(error.message, 'warning'); return null; }
}
function toast(message, type = 'success') {
  const node = document.createElement('div');
  node.className = `toast toast-${type}`;
  node.textContent = message;
  $('#toasts').appendChild(node);
  setTimeout(() => node.remove(), type === 'warning' ? 6000 : 3500);
}
function openModal(html, wide = false) {
  const box = $('#modal-box');
  box.className = `modal${wide ? ' wide' : ''}`;
  box.innerHTML = html;
  $('#modal').classList.add('show');
  // Focus the first empty field (a prefilled one like minutes would just get typed into).
  const fields = [...box.querySelectorAll('input:not([type=hidden]):not([type=checkbox]):not([type=radio]), textarea')];
  const first = fields.find(f => !f.value && f.offsetParent !== null && !f.hasAttribute('data-nofocus')) || box.querySelector('input:not([type=hidden]), select, textarea');
  if (first) setTimeout(() => first.focus(), 30);
}
function closeModal() { $('#modal').classList.remove('show'); $('#modal-box').innerHTML = ''; }
function formData(form) {
  const out = {};
  new FormData(form).forEach((value, key) => { out[key] = value; });
  $$('input[type=checkbox]', form).forEach(box => { if (box.name) out[box.name] = box.checked; });
  return out;
}

// ── Navigation & refresh ────────────────────────────────────────────────────
let currentPage = 'dashboard';
const RENDER = {};
function showPage(page) {
  currentPage = page;
  $$('.nav-item').forEach(b => b.classList.toggle('active', b.dataset.page === page));
  $$('.page').forEach(p => p.classList.toggle('active', p.id === `page-${page}`));
  try { localStorage.setItem('upsc-page', page); } catch (e) { /* storage may be blocked */ }
  refresh();
}
function refresh() { (RENDER[currentPage] || (() => {}))(); }
$$('.nav-item').forEach(btn => btn.addEventListener('click', () => showPage(btn.dataset.page)));
$('#modal').addEventListener('click', event => { if (event.target.id === 'modal') closeModal(); });
document.addEventListener('keydown', event => { if (event.key === 'Escape') closeModal(); });

// Revision timers: started when a revision dialog first opens for a topic; can be paused.
// Each timer is { start: ms while running / null while paused, acc: ms counted before the last pause }.
const revisionTimers = {};
try {
  const stored = JSON.parse(localStorage.getItem('upsc-rev-timers') || sessionStorage.getItem('upsc-rev-timers') || '{}');
  Object.entries(stored).forEach(([id, v]) => { revisionTimers[id] = typeof v === 'number' ? { start: v, acc: 0 } : v; });
} catch (e) { /* storage may be blocked */ }
function saveRevisionTimers() { try { localStorage.setItem('upsc-rev-timers', JSON.stringify(revisionTimers)); } catch (e) { /* ignore */ } }
function revisionElapsedMs(id) { const t = revisionTimers[id]; return t ? t.acc + (t.start ? Date.now() - t.start : 0) : 0; }
function revisionElapsedMinutes(id) { return revisionTimers[id] ? Math.max(1, Math.round(revisionElapsedMs(id) / 60000)) : 0; }
function revisionRunning(id) { return !!(revisionTimers[id] && revisionTimers[id].start); }
function ensureRevisionTimer(id) {
  const t = revisionTimers[id];
  // A running timer left for over 3 hours was forgotten: start again. Paused timers are kept.
  if (!t || (t.start && Date.now() - t.start > 3 * 3600000)) { revisionTimers[id] = { start: Date.now(), acc: 0 }; saveRevisionTimers(); }
}
function toggleRevisionTimer(id) {
  const t = revisionTimers[id];
  if (!t) revisionTimers[id] = { start: Date.now(), acc: 0 };
  else if (t.start) { t.acc += Date.now() - t.start; t.start = null; }
  else t.start = Date.now();
  saveRevisionTimers(); syncRevisionTimerButtons(id);
}
function clockText(ms) { const s = Math.max(0, ms / 1000); return `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`; }
function syncRevisionTimerButtons(id) {
  const running = revisionRunning(id);
  $$(`[data-action="rev-timer-toggle"][data-id="${CSS.escape(id)}"]`).forEach(b => { b.textContent = running ? 'Pause' : 'Resume'; });
  $$(`[data-rev-state="${CSS.escape(id)}"]`).forEach(n => { n.textContent = running ? 'running' : 'paused'; n.style.color = running ? '' : 'var(--yellow)'; });
  $$(`[data-rev-timer="${CSS.escape(id)}"]`).forEach(n => { n.textContent = clockText(revisionElapsedMs(id)); });
}

// Live stopwatch display for running timers.
setInterval(() => {
  $$('[data-rev-timer]').forEach(node => { node.textContent = clockText(revisionElapsedMs(node.dataset.revTimer)); });
  $$('[data-timer-start]').forEach(node => {
    const base = parseFloat(node.dataset.base || '0');
    const started = Date.parse(node.dataset.timerStart);
    const seconds = base * 3600 + (Date.now() - started) / 1000;
    const h = Math.floor(seconds / 3600), m = Math.floor(seconds % 3600 / 60), s = Math.floor(seconds % 60);
    node.textContent = `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
  });
}, 1000);

// ── Shared renderers ────────────────────────────────────────────────────────
function activeCard(topic) {
  const running = !!topic.timerStartedAt;
  const over = topic.hours > topic.guideHours * 1.5;
  return `<div class="card">
    <div class="spread"><span class="mode-tag stream-${topic.stream}">${STREAM[topic.stream]}</span><span class="muted small">${esc(topic.subjectName)}</span></div>
    <div class="item-title" style="margin:8px 0">${esc(topic.name)}${ieChip(topic.ieCount, topic.id)}</div>
    <div class="spread">
      <div>${running ? `<span class="timer" data-timer-start="${esc(topic.timerStartedAt)}" data-base="${topic.hours}">…</span>` : `<span class="timer">${fmtHours(topic.hours)}</span>`}
        <div class="muted small">guide ≈ ${fmtHours(topic.guideHours)}${over ? ' · <span style="color:var(--yellow)">going deep — still inside bounded sources?</span>' : ''}</div></div>
      <div class="row">
        ${running ? `<button class="btn btn-sm" data-action="pause" data-id="${esc(topic.id)}">Pause</button>` : `<button class="btn btn-sm btn-primary" data-action="start" data-id="${esc(topic.id)}">Resume</button>`}
        <button class="btn btn-sm btn-success" data-action="finish" data-id="${esc(topic.id)}">Finish</button>
        <button class="btn btn-sm" data-action="park" data-id="${esc(topic.id)}">Park</button>
      </div>
    </div></div>`;
}

// ── PYQ helpers ─────────────────────────────────────────────────────────────
const PYQ_CLASS = { high: 'pyq-high', medium: 'pyq-medium', low: 'pyq-low' };
function caScoreChip(card) {
  const ca = card && card.ca;
  if (!ca) return '';
  const share = ca.score / ca.outOf, cls = share >= 0.7 ? 'good' : share >= 0.4 ? 'warn' : 'bad';
  return ` <span class="chip ${cls}" style="padding:1px 7px" title="Advanced evaluator: current-affairs integration${ca.currency ? ` (examples ${ca.currency})` : ''}${ca.outdated ? `, ${ca.outdated} outdated` : ''}">CA ${ca.score}/${ca.outOf}</span>`;
}

function caChip(n, single = false) {
  if (!n) return '';
  return ` <span class="chip pyq-medium" style="padding:1px 7px" title="Current-affairs angle: built on a verified recent development">CA${single ? '' : ' ' + n}</span>`;
}

function ieChip(n, topicId = null) {
  if (!n) return '';
  const open = topicId ? ` role="button" tabindex="0" data-action="detail" data-id="${esc(topicId)}" style="padding:1px 8px;cursor:pointer"` : ' style="padding:1px 8px"';
  return ` <span class="chip"${open} title="UPSC Essentials articles suggested for this topic: open the topic to add or dismiss them">IE ${n}</span>`;
}
// A saved CA link: tick it read (opening the link ticks it too), with its UPSC Essentials series and what that is.
function caReadButton(n, compact = false) {
  const label = compact ? (n.read ? '☑' : '☐') : (n.read ? '☑ Read' : '☐ Read');
  return `<button class="btn btn-sm${n.read ? ' btn-success' : ''}"${compact ? ' style="flex-shrink:0;min-width:34px;font-size:15px;padding:2px 8px"' : ''} data-action="ca-read" data-id="${esc(n.id)}" data-read="${n.read ? 0 : 1}" data-compact="${compact ? 1 : 0}" title="${n.read ? 'Read on ' + esc(n.read) + '. Click to untick' : 'Tick when read'}">${label}</button>`;
}
// Update a read tick in place (works in the topic window too, which a page refresh doesn't redraw).
function markCaButton(el, read) {
  const compact = el.dataset.compact === '1';
  el.textContent = compact ? (read ? '☑' : '☐') : (read ? '☑ Read' : '☐ Read');
  el.classList.toggle('btn-success', read);
  el.dataset.read = read ? '0' : '1';
  const row = el.closest('[data-read-row]');
  if (row) { row.dataset.readRow = read ? '1' : '0'; row.style.opacity = read ? '.6' : ''; }
  const item = el.closest('#ca-list .item');
  if (item) item.dataset.read = read ? '1' : '0';
  const count = document.getElementById('ca-unread-count');
  if (count) count.textContent = document.querySelectorAll('[data-read-row="0"]').length;
}
function caLinkTitle(n) {
  return n.url ? `<a href="${esc(n.url)}" target="_blank" rel="noopener"${n.read ? '' : ` data-read-note="${esc(n.id)}"`}>${esc(n.text || n.url)}</a>` : esc(n.text);
}
function caSeriesChip(n) {
  return n.seriesLabel ? `<span class="chip" style="padding:0 7px" title="${esc(n.seriesHint || '')}">${esc(n.seriesLabel)}</span>` : '';
}
function inboxRow(i, { topicId = null } = {}) {
  const topics = i.topicNames.length ? i.topicNames.map(esc).join(', ') : '<span class="muted">no topic suggested</span>';
  const actions = i.state === 'pending'
    ? `${i.topicIds.length ? `<button class="btn btn-sm btn-primary" data-action="inbox-add" data-id="${esc(i.id)}"${topicId ? ` data-topic="${esc(topicId)}"` : ''}>Add</button>` : ''}
       <button class="btn btn-sm" data-action="inbox-edit" data-id="${esc(i.id)}" data-url="${esc(i.url)}" data-date="${esc(i.published)}" data-title="${esc(i.title)}" data-topics="${esc(i.topicIds.join(','))}">${i.topicIds.length ? 'Change topics' : 'Choose topics'}</button>
       <button class="btn btn-sm" data-action="inbox-dismiss" data-id="${esc(i.id)}">Dismiss</button>`
    : i.state === 'dismissed' ? `<span class="muted small">dismissed</span><button class="btn btn-sm" data-action="inbox-restore" data-id="${esc(i.id)}">Restore</button>`
      : '<span class="chip good" style="padding:1px 8px">added</span>';
  return `<div class="item" data-text="${esc((i.title + ' ' + i.seriesLabel + ' ' + i.topicNames.join(' ')).toLowerCase())}"><div class="item-main">
    <div class="item-title"><a href="${esc(i.url)}" target="_blank" rel="noopener">${esc(i.title)}</a></div>
    <div class="item-sub">${fmtDate(i.published, false)} · <span class="chip" style="padding:0 7px">${esc(i.seriesLabel)}</span>${topicId ? '' : ` · ${topics}`}</div></div>
    <div class="item-actions">${actions}</div></div>`;
}

function pyqChip(weight, total, title = 'How often UPSC asked this topic, 2016–2026') {
  if (!weight) return '';
  return ` <span class="chip ${PYQ_CLASS[weight]}" style="padding:1px 8px" title="${esc(title)}">PYQ ${esc(weight)}${total !== undefined ? ` · ${total}` : ''}</span>`;
}
function pyqQuestion(q, { full = false } = {}) {
  const head = `${q.year} ${q.exam === 'prelims' ? 'Prelims' : `Mains ${esc(q.paper || '')}`}${q.marks ? ` · ${q.marks} marks` : ''}${q.format && q.exam === 'prelims' ? ` · ${esc(q.format.replace(/-/g, ' '))}` : ''}`;
  const opts = full && q.options && q.options.some(Boolean) ? `<ol type="a" class="pyq-opts">${q.options.map(o => `<li>${esc(o)}</li>`).join('')}</ol>` : '';
  return `<div class="pyq-q"><div class="muted small">${head}</div><div class="small">${esc(q.text)}</div>${opts}</div>`;
}

function planItem(item, { showDue = false } = {}) {
  const sub = [item.subjectName, item.topicName && item.type !== 'learning' && item.type !== 'start' ? item.topicName : null].filter(Boolean).map(esc).join(' · ');
  const steps = (item.steps || []).length ? `<ul class="item-steps">${item.steps.map(s => `<li>${esc(s)}</li>`).join('')}</ul>` : '';
  const overdue = item.overdueDays > 0 ? ` · <span style="color:var(--red)">${item.overdueDays}d overdue</span>` : '';
  let actions = '';
  if (item.type === 'retrieval') {
    const timer = revisionTimers[item.topicId];
    actions = `${timer ? `<span class="rev-chip">⏱ <b data-rev-timer="${esc(item.topicId)}">${clockText(revisionElapsedMs(item.topicId))}</b></span>
      <button class="btn btn-sm" data-action="rev-timer-toggle" data-id="${esc(item.topicId)}">${timer.start ? 'Pause' : 'Resume'}</button>` : ''}
      <button class="btn btn-sm btn-primary" data-action="retrieval" data-id="${esc(item.topicId)}" data-minutes="${item.minutes}">${timer ? 'Record' : 'Do it'}</button>
      <button class="btn btn-sm" data-action="detail" data-id="${esc(item.topicId)}">Topic</button>`;
  } else if (item.type === 'repair') {
    actions = item.mainsCheck && item.topicId ? `<button class="btn btn-sm btn-primary" data-action="mains-check" data-id="${esc(item.topicId)}">Re-check</button>`
      : `<button class="btn btn-sm btn-success" data-action="repair-done" data-id="${esc(item.repairId)}">Done</button>`;
  } else if (item.type === 'consolidation') {
    actions = `<button class="btn btn-sm btn-primary" data-action="consolidation" data-key="${esc(item.key)}" data-title="${esc(item.title)}" data-minutes="${item.minutes}">Done</button>`;
  } else if (item.type === 'start') {
    actions = `<button class="btn btn-sm btn-primary" data-action="start" data-id="${esc(item.topicId)}">Start</button>`;
  } else if (item.type === 'learning' && item.topicId) {
    actions = `<button class="btn btn-sm" data-action="detail" data-id="${esc(item.topicId)}">Topic</button>`;
  }
  if (item.noteUrl) actions += `<a class="btn btn-sm" href="${esc(item.noteUrl)}" target="_blank" rel="noopener">Open note</a>`;
  return `<div class="item${item.overdueDays > 0 ? ' overdue' : ''}${item.answer ? ' answer' : ''}">
    <div class="item-main"><div class="item-title">${esc(item.title)}${item.answer ? ' <span class="chip warn" style="padding:1px 8px">✎ writing</span>' : ''}${item.caCount ? ` <span class="chip" style="padding:1px 8px" title="Current-affairs links on this topic">📰 ${item.caCount}</span>` : ''}${ieChip(item.ieCount, item.topicId)}${item.pyq ? pyqChip(item.pyq.weight, item.pyq.total) : ''}</div>
      <div class="item-sub">${sub}${showDue && item.due ? ` · due ${fmtDate(item.due, false)}` : ''}${overdue}</div>${steps}
      ${item.type === 'retrieval' && item.pyq && item.pyq.latest ? `<div class="pyq-line small" title="Answer this from memory as part of the revision">Last asked ${item.pyq.latest.year} ${item.pyq.latest.exam === 'prelims' ? 'Prelims' : `Mains ${esc(item.pyq.latest.paper || '')}`}: ${esc(item.pyq.latest.text)}${item.pyq.latest.text.length >= 220 ? '…' : ''}</div>` : ''}</div>
    <div class="item-actions"><span class="mins">${fmtMins(item.minutes)}</span>${actions}</div></div>`;
}

function lanesView(plan, { compact = false, only = null } = {}) {
  const order = (only || ['rev', 'learn', 'extra', 'practice', 'sweep', 'answers', 'mock', 'csat', 'review', 'test', 'errlog', 'essay', 'ethics', 'ca', 'buffer', 'interview', 'reserved']);
  const groups = {};
  (plan.items || []).forEach(item => { (groups[item.lane] = groups[item.lane] || []).push(item); });
  const planned = plan.lanesPlanned || plan.lanes || {};
  return order.filter(lane => groups[lane] || planned[lane]).map(lane => {
    const items = groups[lane] || [];
    const body = items.length ? items.map(i => planItem(i)).join('') : `<div class="muted small" style="padding:4px 2px 8px">${lane === 'rev' ? 'Nothing due — use it for any open repair or rest.' : 'Done for today.'}</div>`;
    return `<div class="lane"><div class="lane-head"><span class="lane-title">${LANE[lane] || lane}</span><span class="lane-mins">${fmtMins(planned[lane] || 0)} planned</span></div>${compact ? '' : body}</div>`;
  }).join('');
}

// ── Dashboard ───────────────────────────────────────────────────────────────
RENDER.dashboard = async () => {
  let d;
  try { d = await api('/api/dashboard'); } catch (e) { $('#dash-body').innerHTML = `<div class="card">${esc(e.message)}</div>`; return; }
  const kd = d.keyDates, c = d.countdown, plan = d.todayPlan, proj = d.projection;
  $('#sidebar-phase').textContent = `${d.phase.id} · ${d.phase.name}`;
  const retrievals = plan.items.filter(i => i.type === 'retrieval').length;
  const repairs = plan.items.filter(i => i.type === 'repair').length;
  const guard = Object.entries(plan.guard || {}).filter(([, v]) => v).map(([k]) => STREAM[k]);
  const startItems = plan.items.filter(i => i.type === 'start');
  const activeHtml = ['gs', 's2'].map(stream => {
    const topic = d.active.find(t => t.stream === stream);
    if (topic) return activeCard(topic);
    const next = startItems.find(i => i.stream === stream) || d.nextUp[stream];
    const isToday = plan.stream === stream;
    const paused = d.focus && d.focus.stream !== stream;
    return `<div class="card"><div class="spread"><span class="mode-tag stream-${stream}">${STREAM[stream]}</span><span class="muted small">${paused ? `paused until ${fmtDate(d.focus.until)} · only ${esc(d.focus.name)}` : isToday ? "today's learning stream" : stream === 'gs' ? 'next GS day' : 'next Stream 2 day'}</span></div>
      ${next ? `<div class="item-title" style="margin:8px 0">Next: ${esc(next.topicName)}</div><div class="spread"><span class="muted small">${esc(next.subjectName)}</span><button class="btn btn-sm${isToday ? ' btn-primary' : ''}" data-action="start" data-id="${esc(next.topicId)}">Start</button></div>`
      : `<div class="muted small" style="margin-top:8px">Queue empty — add the next subject on the Subjects page.</div>`}</div>`;
  }).join('');
  const gates = proj.gates.map(g => `<div class="card gate ${g.status}"><div class="muted small">${esc(g.name)} · ${fmtDate(g.date)}</div>
    <div class="spread" style="margin-top:6px"><span class="big">${g.projected ? fmtDate(g.projected, true) : '—'}</span>${slackChip(g.slackDays)}</div>
    <div class="muted small">projected from your ${proj.subjects.some(s => s.paceSource === 'actual') ? 'real pace' : 'budgets (real pace after 3 topics per subject)'}</div></div>`).join('');
  const ans = d.answers;
  const subjectsRows = proj.subjects.map(s => {
    const burn = s.burnPercent;
    return `<tr><td><span class="dot" style="background:${esc(s.color)}"></span> ${esc(s.name)}</td>
      <td>${s.learned}/${s.topics}</td>
      <td class="hide-sm">${burn === null ? '<span class="muted">—</span>' : `<span style="color:${burn > 110 ? 'var(--red)' : burn > 100 ? 'var(--yellow)' : 'var(--green)'}">${burn}%</span>`}</td>
      <td class="hide-sm">${fmtDate(s.targetDate, false)}</td><td>${s.projectedDate ? fmtDate(s.projectedDate, false) : '—'}</td>
      <td>${s.status === 'done' ? '<span class="chip good">done</span>' : slackChip(s.slackDays)}</td></tr>`;
  }).join('');
  // Blocks are laid out by CSS: one column on phones, two on tablets/laptops, three on wide monitors.
  const sync = d.sync || {};
  const syncHtml = sync.enabled ? (sync.problem
    ? `<div class="card" style="border-color:var(--orange);margin-bottom:12px"><b style="color:var(--orange)">Backup problem:</b> ${esc(sync.problem)}</div>`
    : `<div class="muted small" style="margin-bottom:8px">Backed up to GitHub${sync.lastPushAt ? ` · last ${esc(fmtDate(sync.lastPushAt.slice(0, 10)))} ${esc(sync.lastPushAt.slice(11, 16))}` : ''}${sync.pending ? ' · saving…' : ''}</div>`) : '';
  $('#dash-body').innerHTML = syncHtml + `<div class="dash">
    <div class="d-banner">
      <div class="phase-banner">
        <div class="spread"><h3>${esc(d.phase.id)} · ${esc(d.phase.name)}</h3><span class="mode-tag mode-${esc(plan.mode)}">${esc(plan.mode)} day</span></div>
        <div class="muted small">${fmtDate(d.today)} · ${fmtMins(plan.budget)} planned today${plan.loggedMinutes ? ` · ${fmtMins(plan.loggedMinutes)} logged` : ''}</div>
        <div class="chips">
          <span class="chip">Prelims <b>${c.prelims}d</b> · ${fmtDate(kd.prelims)}</span>
          <span class="chip">Hard Lock <b>${c.lock}d</b></span>
          <span class="chip">Learning cutoff <b>${c.cutoff}d</b></span>
          ${c.mainsGate >= 0 ? `<span class="chip">Mains-ready gate <b>${c.mainsGate}d</b></span>` : ''}
          <span class="chip">Mains <b>${c.mains}d</b></span>
          ${d.examDatesProvisional ? `<span class="chip warn">exam dates provisional — update in Settings when UPSC publishes</span>` : ''}
          ${proj.ca ? `<span class="chip${proj.ca.state === 'catchup' ? ' warn' : ''}" title="${caLine(proj.ca)}">CA: ${proj.ca.state === 'locked' ? `opens ~${fmtDate(proj.ca.projectedUnlock, false)}` : proj.ca.state === 'catchup' ? `${proj.ca.backlog.length} magazines to catch up` : 'open'}</span>` : ''}
        </div>
      </div>
      ${guard.length ? `<div class="guard-banner"><b>Recovery mode (${guard.join(', ')}):</b> revision is overdue, so new learning in that stream pauses until the backlog clears. This is part of the plan — not a failure.</div>` : ''}
    </div>
    <div class="dash-col a">
      <div class="d-active">${activeHtml}</div>
      <div class="d-today card"><div class="card-header"><span class="card-title">Today</span><button class="btn btn-sm" data-goto="today">Open Today →</button></div>
        <div class="kpis">
          <div class="kpi"><span class="big">${retrievals}</span><span class="muted small">retrievals</span></div>
          <div class="kpi"><span class="big">${repairs}</span><span class="muted small">repairs</span></div>
          <div class="kpi"><span class="big">${plan.backlogCount || 0}</span><span class="muted small">carried over</span></div>
        </div>
        <div style="margin-top:12px">${lanesView(plan, { compact: true })}</div></div>
    </div>
    <div class="dash-col b">
      <div class="d-subjects card"><div class="card-header"><span class="card-title">Subjects · pace vs target</span><button class="btn btn-sm" data-goto="roadmap">Roadmap →</button></div>
        <div class="table-wrap"><table class="topic-table"><thead><tr><th>Subject</th><th>Learned</th><th class="hide-sm">Budget burn</th><th class="hide-sm">Target</th><th>Projected</th><th></th></tr></thead><tbody>${subjectsRows}</tbody></table></div>
        <div class="muted small" style="margin-top:8px">Budget burn = hours used ÷ (topics learned × guide). Under 100% means you are inside the budget.</div></div>
      <div class="d-health card"><div class="card-header"><span class="card-title">Memory health</span><span class="muted small">${d.health.green} 🟢 · ${d.health.amber} 🟡 · ${d.health.red} 🔴</span></div>
        ${d.subjects.map(s => `<div class="spread" style="margin:6px 0"><span class="small">${esc(s.name)}</span>${healthBar(s.health)}</div>`).join('')}
        ${d.openRepairs ? `<div class="small" style="margin-top:8px">${d.openRepairs} open repair(s)</div>` : ''}</div>
    </div>
    <div class="dash-col c">
      <div class="d-gates">${gates}</div>
      <div class="d-answers card"><div class="card-header"><span class="card-title">Answers written</span><span class="muted small">${ans.total} total</span></div>
        <div class="kpis">${Object.entries(ans.answers).map(([p, n]) => `<div class="kpi"><span class="big">${n}</span><span class="muted small">${PAPER[p]}${ans.fullPapers[p] ? ` · ${ans.fullPapers[p]} full` : ''}</span></div>`).join('')}</div></div>
      <div class="d-milestones card"><div class="card-title" style="margin-bottom:10px">Coming up</div>
        ${d.milestones.map(m => `<div class="spread small" style="margin:6px 0"><span>${esc(m.name)}</span><span class="muted">${milestoneWhen(m)}</span></div>`).join('') || '<div class="muted small">—</div>'}</div>
      <div class="d-tests card"><div class="card-header"><span class="card-title">Recent tests</span><button class="btn btn-sm" data-goto="tests">Record →</button></div>
        ${d.recentTests.map(t => `<div class="spread small" style="margin:6px 0"><span>${fmtDate(t.date, false)} · ${esc(t.label)}</span><span>${t.score ?? '—'}${t.maxScore ? ' / ' + t.maxScore : ''}</span></div>`).join('') || '<div class="muted small">No tests yet.</div>'}</div>
    </div></div>`;
};

// ── Today ───────────────────────────────────────────────────────────────────
RENDER.today = async () => {
  let d;
  try { d = await api('/api/today'); } catch (e) { $('#today-body').innerHTML = esc(e.message); return; }
  const plan = d.plan;
  $('#today-sub').innerHTML = `${fmtDate(d.today)} · <span class="mode-tag mode-${esc(plan.mode)}">${esc(plan.mode)}</span> · ${esc(plan.phase?.name || '')}${plan.stream ? ` · learning day: <b>${STREAM[plan.stream]}</b>` : ''}`;
  $('#today-off-btn').textContent = plan.mode === 'off' ? 'Undo off day' : 'Mark today off';
  $('#today-off-btn').dataset.date = d.today;
  const guard = Object.entries(plan.guard || {}).filter(([, v]) => v).map(([k]) => STREAM[k]);
  const overdue = (plan.overdue || []).length ? `<div class="card"><div class="card-title" style="margin-bottom:8px">Waiting for a free slot</div>
    <div class="muted small" style="margin-bottom:8px">Today's revision time is full. These move to the next free slot (usually Saturday's 3-hour block) — or do one now if you have time. Catch-up order: R1 › R3 › R7 › repairs › R15 › R30 › maintenance.</div>
    ${plan.overdue.map(i => planItem(i, { showDue: true })).join('')}</div>` : '';
  const caCard = d.ca && d.ca.state !== 'open' && plan.mode !== 'off' ? `<div class="card"><div class="card-title" style="margin-bottom:6px">Current affairs</div>
    <div class="small">${caLine(d.ca)}</div>${d.ca.state === 'catchup' ? '<button class="btn btn-sm" style="margin-top:8px" data-goto="ca">Magazine checklist →</button>' : ''}</div>` : '';
  const extras = (d.extras || []).length && plan.mode !== 'off' ? `<div class="card"><div class="card-title" style="margin-bottom:8px">Optional</div>
    ${d.extras.map(x => `<div class="item"><div class="item-main"><div class="item-title">${esc(x.title)}</div><ul class="item-steps">${x.steps.map(s => `<li>${esc(s)}</li>`).join('')}</ul></div>
      <div class="item-actions"><span class="mins">${fmtMins(x.minutes)}</span><a class="btn btn-sm btn-primary" href="${esc(x.url)}" target="_blank" rel="noopener">Open quiz</a></div></div>`).join('')}</div>` : '';
  const doneList = (d.doneItems || []).filter(i => i.type !== 'done-log');
  const done = doneList.length ? `<div class="card"><div class="card-title" style="margin-bottom:8px">Done today</div>
    ${doneList.map(i => `<div class="small" style="margin:6px 0"><div class="spread"><span>${esc(i.title)}</span><span class="muted">${i.minutes ? fmtMins(i.minutes) : ''}</span></div>${i.detail ? `<div class="muted">${esc(i.detail)}</div>` : ''}</div>`).join('')}</div>` : '';
  const actives = d.active.length ? `<div class="grid-2">${d.active.map(activeCard).join('')}</div>` : '';
  const week = `<div class="card"><div class="card-title" style="margin-bottom:8px">Next 7 days</div><div class="grid-3">${d.week.map(w =>
    `<div class="small"><b>${fmtDate(w.date, false)}</b> <span class="mode-tag mode-${esc(w.mode)}">${esc(w.mode)}</span><div class="muted">${fmtMins(w.budget)} · ${w.items} task${w.items === 1 ? '' : 's'}</div></div>`).join('')}</div></div>`;
  const focus = ['rev', 'learn', 'extra', 'practice', 'sweep', 'answers', 'mock'];
  const rest = ['csat', 'review', 'test', 'reserved', 'errlog', 'essay', 'ethics', 'ca', 'buffer', 'interview'];
  $('#today-body').innerHTML = (plan.mode === 'off' ? `<div class="card">Declared off day. Nothing is scheduled and nothing turns red because of it.</div>` : '')
    + (guard.length ? `<div class="guard-banner"><b>Recovery mode (${guard.join(', ')}):</b> learning in that stream pauses and its time clears revision first.</div>` : '')
    + `<div class="today-layout"><div class="today-main">${actives}${lanesView(plan, { only: focus })}</div>
       <div class="today-side">${lanesView(plan, { only: rest })}${extras}${caCard}${overdue}${done}${week}</div></div>`;
};
$('#today-off-btn').addEventListener('click', async e => {
  await act(api('/api/offdays/toggle', 'POST', { date: e.currentTarget.dataset.date }), r => r.off ? 'Marked as off day — plan reflowed' : 'Off day removed');
  refresh();
});

// ── Subjects ────────────────────────────────────────────────────────────────
let subjectsCache = null;
const expanded = new Set(JSON.parse(localStorage.getItem('upsc-expanded') || '[]'));
RENDER.subjects = async () => {
  try { subjectsCache = await api('/api/subjects'); } catch (e) { $('#subjects-body').innerHTML = esc(e.message); return; }
  drawSubjects();
};
function topicMatches(t, query, filter, today) {
  if (query && !`${t.name} ${t.code || ''}`.toLowerCase().includes(query)) return false;
  switch (filter) {
    case 'learning': return t.status === 'learning' || t.status === 'parked';
    case 'due': return t.next && t.next.due <= today;
    case 'red': case 'amber': return t.health === filter;
    case 'not-started': return t.status === 'not-started';
    case 'learned': return t.status === 'learned';
    default: return true;
  }
}
function drawSubjects() {
  if (!subjectsCache) return;
  const query = $('#topic-search').value.trim().toLowerCase();
  const filter = $('#topic-filter').value;
  const today = subjectsCache.today;
  const html = ['gs', 's2'].map(stream => {
    const subjects = subjectsCache.subjects.filter(s => s.stream === stream);
    return `<div class="stream-col"><div class="stream-title"><span class="mode-tag stream-${stream}">${STREAM[stream]}</span><span class="muted small">${stream === 'gs' ? 'Mon · Tue · Thu · Sat' : 'Wed · Fri · Sun'}</span></div>` +
      subjects.map(s => {
        const topics = s.topics.filter(t => topicMatches(t, query, filter, today));
        if ((query || filter !== 'all') && !topics.length) return '';
        const open = expanded.has(s.id) || query || filter !== 'all';
        const used = s.topics.reduce((sum, t) => sum + t.hours, 0);
        const over = s.budgetHours && used > s.budgetHours;
        return `<div class="subject">
          <div class="subject-head" data-action="toggle-subject" data-id="${esc(s.id)}">
            <span class="subject-color" style="background:${esc(s.color)}"></span>
            <div><div class="item-title">${esc(s.name)}</div>
              <div class="subject-meta"><span>${s.learned}/${s.topics.length} learned</span>
                <span>${fmtHours(used)} of ${s.budgetHours}h budget</span><span>guide ≈ ${fmtHours(s.guideHours)}/topic</span>
                ${s.paper ? `<span>${PAPER[s.paper] || esc(s.paper)}</span>` : ''}${s.targetDate ? `<span>target ${fmtDate(s.targetDate, false)}</span>` : ''}
                ${s.mainsGate ? '' : '<span class="muted">outside Mains-ready gate</span>'}
                ${s.prelimsGrip !== null && s.prelimsGrip !== undefined ? `<span title="Average prelims grip (UPSC net score) of topics with practice" style="color:${s.prelimsGrip >= 50 ? 'var(--green)' : 'var(--yellow)'}">prelims grip ${s.prelimsGrip}%</span>` : ''}
                ${s.mainsAverage !== null && s.mainsAverage !== undefined ? `<span title="Average recent Mains marks" style="color:${s.mainsAverage >= 40 ? 'var(--green)' : 'var(--yellow)'}">mains ${s.mainsAverage}%</span>` : ''}
                ${s.mainsTopics ? `<span>Mains-ready ${s.mainsReady}/${s.mainsTopics}</span>` : ''}</div>
              <div class="bar${over ? ' over' : ''}" style="margin-top:6px;max-width:320px"><span style="width:${Math.min(100, s.budgetHours ? 100 * used / s.budgetHours : 0)}%"></span></div></div>
            <div>${healthBar(s.health)}</div>
          </div>
          ${open ? `<div class="subject-body">
            ${s.resources.length ? `<ul class="resources" style="padding:10px 14px 0">${s.resources.map(r => `<li><span class="tier">${esc(r.tier)}</span>${esc(r.title)}${r.scope ? ` <span class="muted small">— ${esc(r.scope)}</span>` : ''}</li>`).join('')}</ul>` : ''}
            <div class="table-wrap"><table class="topic-table"><thead><tr><th></th><th>Topic</th><th>Status</th><th class="hide-sm">Hours</th><th>Next</th><th></th></tr></thead><tbody>
            ${topics.map(t => topicRow(t, s, today)).join('')}</tbody></table></div>
            <div class="subject-tools">
              <button class="btn btn-sm" data-action="edit-subject" data-id="${esc(s.id)}">Edit</button>
              <button class="btn btn-sm" data-action="add-topics" data-id="${esc(s.id)}">+ Topics</button>
              <button class="btn btn-sm" data-action="move-subject" data-dir="up" data-id="${esc(s.id)}">↑ Earlier</button>
              <button class="btn btn-sm" data-action="move-subject" data-dir="down" data-id="${esc(s.id)}">↓ Later</button>
              <button class="btn btn-sm btn-danger" data-action="delete-subject" data-id="${esc(s.id)}">Delete</button>
            </div></div>` : ''}
        </div>`;
      }).join('') + '</div>';
  }).join('');
  $('#subjects-body').innerHTML = html ? `<div class="streams">${html}</div>` : '<div class="empty-state">No subjects yet.</div>';
}
function topicRow(t, s, today) {
  let next = '<span class="muted">—</span>';
  if (t.next) {
    const late = t.next.due < today;
    next = `<span${late ? ' style="color:var(--red)"' : ''}>${esc(t.next.stage)} · ${fmtDate(t.next.due, false)}</span>`;
  } else if (t.status === 'parked') next = `<span class="muted small">${esc(t.parkedReason || '')}</span>`;
  let action = '';
  if (t.status === 'not-started') action = `<button class="btn btn-sm" data-action="start" data-id="${esc(t.id)}">Start</button>`;
  else if (t.status === 'learning') action = t.timerRunning ? `<button class="btn btn-sm" data-action="pause" data-id="${esc(t.id)}">Pause</button>` : `<button class="btn btn-sm btn-primary" data-action="start" data-id="${esc(t.id)}">Resume</button>`;
  else if (t.status === 'parked') action = `<button class="btn btn-sm" data-action="start" data-id="${esc(t.id)}">Unpark</button>`;
  else if (t.next && t.next.due <= today) action = `<button class="btn btn-sm btn-primary" data-action="retrieval" data-id="${esc(t.id)}">${esc(t.next.stage)}</button>`;
  return `<tr><td><span class="dot ${t.health}"></span></td>
    <td><span class="topic-name" data-action="detail" data-id="${esc(t.id)}">${t.code ? `<span class="muted small">${esc(t.code)}</span> ` : ''}${esc(t.name)}</span>${t.examType !== 'both' ? ` <span class="muted small">(${esc(t.examType)})</span>` : ''}${t.pyqWeight === 'high' ? pyqChip('high') : ''}</td>
    <td><span class="status ${esc(t.status)}">${esc(t.status.replace('-', ' '))}</span>${t.grip && t.grip.prelims ? ` <span class="small" style="color:${BAND_COLOR[t.grip.prelims.band]}" title="Prelims grip">${t.grip.prelims.grip}%</span>` : ''}</td>
    <td class="hide-sm">${t.hours ? fmtHours(t.hours) : '—'}</td><td>${next}</td><td class="row-actions">${action}${t.status !== 'not-started' ? `<button class="btn btn-sm" data-action="log-practice" data-id="${esc(t.id)}" title="Log practice">+ Practice</button>` : ''}</td></tr>`;
}
$('#topic-search').addEventListener('input', drawSubjects);
$('#topic-filter').addEventListener('change', drawSubjects);

// ── Topic detail ────────────────────────────────────────────────────────────
// Related topics on the topic page: other subjects first, each with why it is linked.
function relatedSection(t) {
  const pill = r => `<span class="pill" title="${esc(r.why)}"><span class="dot-status ${esc(r.status || '')}"></span><span class="topic-name" data-action="open-topic" data-id="${esc(r.id)}">${esc(r.name)}</span>
    <button data-action="remove-related" data-id="${esc(t.id)}" data-other="${esc(r.id)}" aria-label="Remove link">×</button></span>`;
  const groups = {};
  t.related.forEach(r => { (groups[r.subjectName] = groups[r.subjectName] || []).push(r); });
  const cross = t.related.filter(r => r.crossSubject).length;
  return `<div class="card-title" style="margin:14px 0 6px">Related topics <span class="muted small">${cross} in other subjects · ${t.related.length - cross} in ${esc(t.subjectName)}</span></div>
    ${Object.entries(groups).map(([name, rows]) => `<div class="small muted" style="margin:6px 0 3px">${esc(name)}</div><div class="pill-list">${rows.map(pill).join('')}</div>`).join('') || '<div class="muted small">None yet.</div>'}
    <form class="row" data-form="add-related" data-id="${esc(t.id)}" style="margin-top:6px">${topicOptions()}<input class="form-input" name="topic" list="topic-list" placeholder="Link another topic" style="flex:3"><button class="btn btn-sm">Link</button></form>
    <div class="muted small" style="margin-top:4px">Hover a topic to see why it is linked. The <span class="topic-name" data-action="go-links">Topic Links</span> page shows the whole map.</div>`;
}
// What the 2028 architecture documents say about this topic: added syllabus points and corrected facts.
function syllabusSection(t) {
  const lines = (t.notes || '').split('\n').map(line => line.trim()).filter(Boolean);
  if (!lines.length) return '';
  return `<div class="card-title" style="margin:14px 0 6px">Syllabus notes</div>${lines.map(line => {
    const mark = line.match(/^(2028 (?:addition|correction)): (.*)$/);
    return `<div class="small" style="margin:4px 0">${mark ? `<b>${esc(mark[1])}:</b> ${esc(mark[2])}` : `<span class="muted">${esc(line)}</span>`}</div>`;
  }).join('')}`;
}
async function openTopic(id) {
  let t;
  try { [t] = await Promise.all([api(`/api/topics/${encodeURIComponent(id)}`), topicIndex.length ? null : loadTopicIndex()]); } catch (e) { toast(e.message, 'warning'); return; }
  const actions = [];
  if (t.status === 'not-started' || t.status === 'parked') actions.push(`<button class="btn btn-primary btn-sm" data-action="start" data-id="${esc(t.id)}">${t.status === 'parked' ? 'Unpark & resume' : 'Start learning'}</button>`);
  if (t.status === 'learning') {
    actions.push(t.timerRunning ? `<button class="btn btn-sm" data-action="pause" data-id="${esc(t.id)}">Pause</button>` : `<button class="btn btn-sm btn-primary" data-action="start" data-id="${esc(t.id)}">Resume timer</button>`);
    actions.push(`<button class="btn btn-sm btn-success" data-action="finish" data-id="${esc(t.id)}">Finish learning</button>`);
    actions.push(`<button class="btn btn-sm" data-action="log-hours" data-id="${esc(t.id)}">Log hours</button>`);
    actions.push(`<button class="btn btn-sm" data-action="park" data-id="${esc(t.id)}">Park</button>`);
  }
  if (t.status === 'learned') actions.push(`<button class="btn btn-primary btn-sm" data-action="retrieval" data-id="${esc(t.id)}" data-minutes="${t.nextMinutes || ''}">Record ${esc(t.next?.stage || 'retrieval')}</button>`);
  if (t.history.length) actions.push(`<button class="btn btn-sm" data-action="undo-retrieval" data-id="${esc(t.id)}">Undo last retrieval</button>`);
  const history = t.history.length ? `<div class="history-list">${t.history.slice().reverse().map(h => revisionCard(t, h)).join('')}</div>` : '<div class="muted small">No revisions yet.</div>';
  openModal(`<div class="modal-title">${esc(t.name)}</div>
    <div class="row small" style="margin-bottom:10px"><span class="mode-tag stream-${esc(t.subjectStream)}">${esc(t.subjectName)}</span>
      <span class="status ${esc(t.status)}">${esc(t.status)}</span><span class="dot ${esc(t.health)}"></span>
      <span class="muted">${esc(t.examType === 'both' ? 'Prelims + Mains' : t.examType)}</span>${t.layer ? `<span class="muted">${esc(t.layer)}</span>` : ''}</div>
    <div class="kpis" style="margin-bottom:12px">
      <div class="kpi"><span class="big">${fmtHours(t.hours)}</span><span class="muted small">learning · guide ${fmtHours(t.guideHours)}</span></div>
      <div class="kpi"><span class="big">${t.blurtPct ?? '—'}${t.blurtPct !== null && t.blurtPct !== undefined ? '%' : ''}</span><span class="muted small">blurt</span></div>
      <div class="kpi"><span class="big">${t.retrievals}</span><span class="muted small">retrievals · ${t.answers} answers</span></div>
    </div>
    ${t.next ? `<div class="card" style="padding:12px"><div class="spread"><b>Next: ${esc(t.task.label)}</b><span class="small">${fmtDate(t.next.due)} · ~${fmtMins(t.nextMinutes)}</span></div>
      <ul class="item-steps">${t.task.steps.map(s => `<li>${esc(s)}</li>`).join('')}</ul></div>` : ''}
    <div class="row" style="margin:10px 0">${actions.join('')}</div>
    ${syllabusSection(t)}
    ${practiceSection(t)}
    ${pyqSection(t)}
    ${relatedSection(t)}
    <div class="card-title" style="margin:14px 0 6px">Revision history</div>${history}
    <div class="card-title" style="margin:14px 0 6px">Learning log</div>
    ${t.logs.length ? `<div class="table-wrap"><table class="history"><tbody>${t.logs.map(l => `<tr><td>${fmtDate(l.date)}</td><td>${fmtHours(l.hours)}</td><td class="muted">${esc(l.source || '')}</td>
      <td><button class="btn btn-sm" data-action="delete-log" data-id="${esc(t.id)}" data-log="${esc(l.id)}" aria-label="Delete entry">×</button></td></tr>`).join('')}</tbody></table></div>` : '<div class="muted small">No learning time yet.</div>'}
    <div class="card-title" style="margin:14px 0 6px">Notes (OneNote page)</div>
    <div class="spread small"><span>${t.sheet.front ? '✓ Notes written' : '○ Notes not written yet'}${t.mainsRelevant ? (t.mainsReady ? ` · <span style="color:var(--green)">Mains-ready ✓ (${fmtDate(t.mainsReady)})</span>`
      : ` · Mains check ${t.mainsLast ? `${t.mainsLast.ticked.length}/${t.mainsCheckItems.length} on ${fmtDate(t.mainsLast.date, false)}` : 'pending'}`) : ''}</span>
      ${t.mainsRelevant && t.status === 'learned' ? `<button class="btn btn-sm${t.mainsReady ? '' : ' btn-primary'}" data-action="mains-check" data-id="${esc(t.id)}">${t.mainsReady ? 'Redo Mains check' : 'Do the Mains check'}</button>` : ''}</div>
    <form class="row" data-form="note-link" data-id="${esc(t.id)}" style="margin-top:6px">
      <input class="form-input" name="noteUrl" value="${esc(t.noteUrl || '')}" placeholder="OneNote page link (right-click the page → Copy link to page)" style="flex:3">
      <button class="btn btn-sm">Save link</button>${t.noteUrl ? `<a class="btn btn-sm btn-primary" href="${esc(t.noteUrl)}" target="_blank" rel="noopener">Open note</a>` : ''}</form>
    <div class="card-title" style="margin:14px 0 6px">Repairs</div>
    ${t.repairs.length ? t.repairs.map(r => `<div class="spread small" style="margin:4px 0;gap:10px"><span>${r.done ? '✓' : '○'} ${esc(r.category)} · ${esc(r.note)}</span>
      <span class="row" style="flex-shrink:0"><span class="muted">${r.done ? `done ${fmtDate(r.doneDate || r.due, false)}` : `due ${fmtDate(r.due, false)}`}</span>
      ${!r.done && isMainsRepair(r.note) ? `<button class="btn btn-sm btn-primary" data-action="mains-check" data-id="${esc(t.id)}">Re-check</button>` : ''}
      ${!r.done && !isMainsRepair(r.note) ? `<button class="btn btn-sm btn-success" data-action="repair-done" data-id="${esc(r.id)}" data-topic="${esc(t.id)}">Done</button>` : ''}</span></div>`).join('') : '<div class="muted small">None.</div>'}
    <button class="btn btn-sm" style="margin-top:6px" data-action="add-repair" data-id="${esc(t.id)}">+ Repair</button>
    <div class="card-title" style="margin:14px 0 6px">Current-affairs links</div>
    ${t.caNotes.length ? `<div class="muted small" style="margin-bottom:4px"><span id="ca-unread-count">${t.caNotes.filter(n => !n.read).length}</span> unread of ${t.caNotes.length}. Opening a link ticks it read. Not sure what a series is? Hover its label, or open Current Affairs → What are these?</div>`
      + t.caNotes.map(n => `<div class="small" data-read-row="${n.read ? 1 : 0}" style="display:flex;align-items:flex-start;gap:8px;margin:6px 0${n.read ? ';opacity:.6' : ''}">${caReadButton(n, true)}<span style="padding-top:3px">${fmtDate(n.date, false)} · ${caSeriesChip(n)} ${caLinkTitle(n)}</span></div>`).join('') : '<div class="muted small">None yet.</div>'}
    ${(t.inbox || []).length ? `<div class="small muted" style="margin:10px 0 4px">Suggested from UPSC Essentials (${t.inbox.length}). Add the useful ones, dismiss the rest.</div>${t.inbox.map(i => inboxRow(i, { topicId: t.id })).join('')}` : ''}
    <form class="row" data-form="topic-ca" data-id="${esc(t.id)}" style="margin-top:6px"><input class="form-input" name="url" placeholder="Paste news link (UPSC Key, article…)" style="flex:2"><input class="form-input" name="text" placeholder="What it adds (optional)" style="flex:2"><button class="btn btn-sm">+ CA link</button></form>
    <div class="card-title" style="margin:14px 0 6px">Links</div>
    <div class="pill-list">${t.links.map(l => `<span class="pill"><a href="${esc(l.url)}" target="_blank" rel="noopener">${esc(l.title || l.url)}</a><button data-action="remove-link" data-id="${esc(t.id)}" data-link="${esc(l.id)}" aria-label="Remove link">×</button></span>`).join('') || '<span class="muted small">None.</span>'}</div>
    <form class="row" data-form="add-link" data-id="${esc(t.id)}" style="margin-top:6px"><input class="form-input" name="url" placeholder="https://…" style="flex:2"><input class="form-input" name="title" placeholder="Title" style="flex:1"><button class="btn btn-sm">Add</button></form>
    <div class="card-title" style="margin:14px 0 6px">Prerequisites</div>
    <div class="small">${t.prerequisites.map(p => `${esc(p.name)} (${esc(p.status)})`).join(', ') || '<span class="muted">None.</span>'}</div>
    <div class="card-title" style="margin:14px 0 6px">Edit</div>
    <form data-form="edit-topic" data-id="${esc(t.id)}"><div class="form-grid">
      <div class="form-group"><label class="form-label">Name</label><input class="form-input" name="name" value="${esc(t.name)}"></div>
      <div class="form-group"><label class="form-label">Exam</label><select class="form-input" name="examType">
        ${['both', 'prelims', 'mains'].map(x => `<option value="${x}"${t.examType === x ? ' selected' : ''}>${x === 'both' ? 'Prelims + Mains' : x}</option>`).join('')}</select></div></div>
      <div class="row" style="margin-top:10px"><button class="btn btn-sm btn-primary">Save</button>
        <button type="button" class="btn btn-sm btn-danger" data-action="reset-topic" data-id="${esc(t.id)}">Reset progress</button>
        <button type="button" class="btn btn-sm btn-danger" data-action="delete-topic" data-id="${esc(t.id)}">Delete topic</button></div></form>
    <div class="modal-actions"><button class="btn" data-action="close">Close</button></div>`, true);
}

function pyqSection(t) {
  const p = t.pyq;
  if (!p) return '';
  const years = obj => Object.entries(obj).sort((a, b) => b[0] - a[0]).map(([y, n]) => `${y}${n > 1 ? ` ×${n}` : ''}`).join(', ');
  const pre = Object.values(p.prelims).reduce((a, b) => a + b, 0), mains = Object.values(p.mains).reduce((a, b) => a + b, 0);
  const list = [...p.latestPrelims, ...p.latestMains].sort((a, b) => b.year - a.year);
  return `<div class="card-title" style="margin:14px 0 6px">Previous-year questions${pyqChip(p.weight, p.total)}</div>
    ${p.total ? `<div class="small">${pre ? `Prelims ${pre}: ${years(p.prelims)}` : 'No Prelims question yet'}${mains ? ` · Mains ${mains}: ${years(p.mains)}` : ''}</div>
      <details style="margin-top:6px"><summary class="small">Show the ${list.length} question${list.length === 1 ? '' : 's'}</summary>${list.map(q => pyqQuestion(q, { full: true })).join('')}</details>`
      : '<div class="muted small">Not asked in 2016–2026 papers. Still revise it, but it gets fewer review questions.</div>'}`;
}

// ── Practice: prelims questions + Mains answers (revisions and "Log practice") ─
const BAND_COLOR = { strong: 'var(--green)', good: 'var(--teal)', shaky: 'var(--yellow)', developing: 'var(--yellow)', weak: 'var(--red)' };
const RUBRIC_FIELDS = [['demand', 'Demand', 4], ['structure', 'Structure', 2], ['content', 'Content', 5], ['examples', 'Examples & data', 3], ['analysis', 'Analysis', 3], ['conclusion', 'Conclusion', 2], ['presentation', 'Presentation', 1]];
const RUBRIC_KEYS_UI = RUBRIC_FIELDS.map(([key, label, points]) => ({ key, label, points }));
function practiceFields(t, suggest) {
  const showPrelims = suggest === 'prelims' || suggest === 'both';
  const showMains = t.mainsRelevant && (suggest === 'mains' || suggest === 'both');
  const prelims = `<details class="practice-block"${showPrelims ? ' open' : ''}><summary>Prelims questions (PYQs / MCQs)</summary>
      <div class="form-grid" style="margin-top:8px">
        <div class="form-group"><label class="form-label">Attempted</label><input class="form-input" name="pAttempted" type="number" min="0" max="500" inputmode="numeric"></div>
        <div class="form-group"><label class="form-label">Correct</label><input class="form-input" name="pCorrect" type="number" min="0" max="500" inputmode="numeric"></div>
        <div class="form-group"><label class="form-label">Wrong</label><input class="form-input" name="pWrong" type="number" min="0" max="500" inputmode="numeric"></div></div>
      <div class="small" data-prelims-result style="margin-top:6px"></div></details>`;
  const mains = t.mainsRelevant ? `<details class="practice-block"${showMains ? ' open' : ''}><summary>Mains answer</summary>
      <div class="form-group" style="margin-top:8px"><label class="form-label">Question</label><textarea class="form-input" name="mQuestion" rows="2" placeholder="Paste the question"></textarea></div>
      <div class="form-grid">
        <div class="form-group"><label class="form-label">Marks</label><input class="form-input" name="mMarks" type="number" min="0" max="250" step="0.5"></div>
        <div class="form-group"><label class="form-label">Out of</label><select class="form-input" name="mMax"><option>10</option><option>15</option><option>20</option><option>125</option><option>250</option></select></div></div>
      <div class="form-group"><label class="form-label">Your analysis</label><textarea class="form-input" name="mComment" rows="2" placeholder="What was good, what was missing"></textarea></div>
      <details class="rubric-entry"><summary class="small">Rubric scores (optional, from the evaluator's report)</summary><div class="form-grid rubric-grid" style="margin-top:6px">
        ${RUBRIC_FIELDS.map(([k, label, pts]) => `<div class="form-group"><label class="form-label">${label} <span class="muted">/${pts}</span></label><input class="form-input" name="r-${k}" type="number" min="0" max="${pts}" step="0.5"></div>`).join('')}</div></details>
      <div class="small" data-mains-result></div></details>` : '';
  return prelims + mains;
}
function practicePayload(f) {
  const payload = {};
  if (f.pAttempted !== '' || f.pCorrect !== '' || f.pWrong !== '') payload.prelims = { attempted: f.pAttempted, correct: f.pCorrect || 0, wrong: f.pWrong || 0 };
  if ((f.mQuestion || '').trim() || f.mMarks !== undefined && f.mMarks !== '') payload.mains = { question: f.mQuestion, marks: f.mMarks, maxMarks: f.mMax || 10, comment: f.mComment };
  if (payload.mains) {
    const rubric = {};
    RUBRIC_FIELDS.forEach(([k]) => { if (f['r-' + k] !== undefined && f['r-' + k] !== '') rubric[k] = f['r-' + k]; });
    if (Object.keys(rubric).length) payload.mains.card = { rubric, source: 'manual' };
  }
  return payload;
}
function prelimsNet(a, c, w) { return a > 0 ? Math.round(1000 * (2 * c - (2 / 3) * w) / (2 * a)) / 10 : 0; }
document.addEventListener('input', event => {
  const form = event.target.closest('form[data-form=retrieval], form[data-form=practice]');
  if (!form) return;
  const out = $('[data-prelims-result]', form);
  if (out) {
    const a = Number(form.elements.pAttempted.value), c = Number(form.elements.pCorrect.value || 0), w = Number(form.elements.pWrong.value || 0);
    if (!a) out.textContent = '';
    else if (c + w > a) out.innerHTML = '<span style="color:var(--red)">Correct + wrong can\'t be more than attempted</span>';
    else {
      const net = prelimsNet(a, c, w), band = net >= 70 ? 'strong' : net >= 50 ? 'good' : net >= 35 ? 'shaky' : 'weak';
      const acc = c + w ? Math.round(100 * c / (c + w)) : 0;
      out.innerHTML = `Accuracy <b>${acc}%</b> · UPSC net score <b>${net}%</b> (+2 / −⅔) · ${a - c - w} left blank · <b style="color:${BAND_COLOR[band]}">${band}</b>`;
    }
  }
  const mout = $('[data-mains-result]', form);
  if (mout && form.elements.mMarks) {
    const m = Number(form.elements.mMarks.value), max = Number(form.elements.mMax.value || 10);
    if (form.elements.mMarks.value === '') mout.textContent = '';
    else if (m > max) mout.innerHTML = '<span style="color:var(--red)">Marks can\'t be more than the maximum</span>';
    else {
      const pct = Math.round(100 * m / max), band = pct >= 50 ? 'strong' : pct >= 40 ? 'good' : pct >= 25 ? 'developing' : 'weak';
      mout.innerHTML = `${m} / ${max} = <b>${pct}%</b> · <b style="color:${BAND_COLOR[band]}">${band}</b> <span class="muted">(UPSC answers usually score 30–50%)</span>`;
    }
  }
});
document.addEventListener('change', event => {
  if (event.target.matches('select[name=mMax]')) event.target.dispatchEvent(new Event('input', { bubbles: true }));
});

async function openRetrieval(id, minutes) {
  // Start the timer, or restart a stale one (opened earlier and never finished).
  ensureRevisionTimer(id);
  let t;
  try { t = await api(`/api/topics/${encodeURIComponent(id)}`); } catch (e) { toast(e.message, 'warning'); return; }
  if (!t.next) { toast('This topic has nothing due', 'warning'); return; }
  openModal(`<div class="modal-title">${esc(t.task.label)}</div>
    <div class="muted small" style="margin-bottom:8px">${esc(t.subjectName)} · ${esc(t.name)} · due ${fmtDate(t.next.due)}</div>
    <ul class="item-steps" style="margin-bottom:12px">${t.task.steps.map(s => `<li>${esc(s)}</li>`).join('')}</ul>
    <form data-form="retrieval" data-id="${esc(t.id)}">
      <div class="card" style="padding:10px 14px;margin:0 0 12px">
        <div class="spread"><span>⏱ <b data-rev-timer="${esc(t.id)}">${clockText(revisionElapsedMs(t.id))}</b> <span class="muted small" data-rev-state="${esc(t.id)}"${revisionRunning(t.id) ? '' : ' style="color:var(--yellow)"'}>${revisionRunning(t.id) ? 'running' : 'paused'}</span></span>
          <span class="row"><button type="button" class="btn btn-sm" data-action="rev-timer-toggle" data-id="${esc(t.id)}">${revisionRunning(t.id) ? 'Pause' : 'Resume'}</button>
            <button type="button" class="btn btn-sm" data-action="rev-timer-reset" data-id="${esc(t.id)}" title="Start again from 0:00">Reset</button></span></div>
        <div class="muted small" style="margin-top:4px">Plan: about ${esc(minutes || t.nextMinutes || '?')} min. Do the revision now (open your note), then come back and save — the minutes come from this timer. Pause for a break; close this window anytime and the timer keeps its state.</div></div>
      <div class="form-group"><label class="form-label">Minutes (leave empty to use the timer)</label><input class="form-input" name="minutes" type="number" min="1" max="600" placeholder="from timer" data-nofocus></div>
      <div class="form-label" style="margin-bottom:6px">What you practised</div>
      ${practiceFields(t, t.task.practice)}
      <div class="muted small" style="margin:6px 0 4px">Your results set when this topic comes back. Nothing to record (e.g. just recalled your notes)? Save anyway — it keeps the normal gap.</div>
      ${t.task.mainsCheck ? `<div class="form-label" style="margin-top:14px">Mains check — have you made sure?</div>
        ${mainsCheckList(t)}
        <div class="muted small">All ticked → this topic is <b>Mains-ready ✓</b>. Anything unticked becomes a short task, and the check comes back at the next answer.</div>` : ''}
      <div class="modal-actions"><button type="button" class="btn" data-action="close">Cancel</button><button class="btn btn-primary">Save</button></div>
    </form>`);
}

function mainsCheckList(t) {
  const last = new Set(t.mainsLast?.ticked || []);
  return t.mainsCheckItems.map(item => `<label class="check"><input type="checkbox" name="mc-${esc(item.key)}"${last.has(item.key) ? ' checked' : ''}><span>${esc(item.label)}</span></label>`).join('')
    + (t.mainsLast ? `<div class="muted small">Ticks from your last check (${fmtDate(t.mainsLast.date, false)}) are kept — tick the rest once you've fixed them.</div>` : '');
}
const isMainsRepair = note => String(note || '').replace(/^Repair: /, '').startsWith('Complete the Mains part');
async function openMainsCheck(id) {
  let t;
  try { t = await api(`/api/topics/${encodeURIComponent(id)}`); } catch (e) { toast(e.message, 'warning'); return; }
  openModal(`<div class="modal-title">Mains check</div>
    <div class="muted small" style="margin-bottom:10px">${esc(t.subjectName)} · ${esc(t.name)} — do this whenever you've fixed your notes; no need to wait for the next answer.</div>
    <form data-form="mains-check" data-id="${esc(t.id)}">
      <div class="form-label">Have you made sure?</div>
      ${mainsCheckList(t)}
      <div class="muted small" style="margin-top:6px">All ticked → <b>Mains-ready ✓</b> and the open Mains task closes. Anything unticked stays as a task.</div>
      <div class="modal-actions"><button type="button" class="btn" data-action="close">Cancel</button><button class="btn btn-primary">Save check</button></div>
    </form>`);
}

async function openPractice(id) {
  let t;
  try { t = await api(`/api/topics/${encodeURIComponent(id)}`); } catch (e) { toast(e.message, 'warning'); return; }
  openModal(`<div class="modal-title">Log practice</div>
    <div class="muted small" style="margin-bottom:10px">${esc(t.subjectName)} · ${esc(t.name)} — any time you practise this topic (weekend PYQs, a test section, an answer). It updates your grip; it doesn't move the revision dates.</div>
    <form data-form="practice" data-id="${esc(t.id)}">
      <div class="form-grid"><div class="form-group"><label class="form-label">Date</label><input class="form-input" name="date" type="date" value="${localISO()}" data-nofocus></div>
        <div class="form-group"><label class="form-label">Minutes (optional)</label><input class="form-input" name="minutes" type="number" min="0" max="600" data-nofocus></div></div>
      ${practiceFields(t, t.mainsRelevant ? 'both' : 'prelims')}
      <div class="modal-actions"><button type="button" class="btn" data-action="close">Cancel</button><button class="btn btn-primary">Save</button></div>
    </form>`);
}

// One revision in the topic's history: when, how long, what you practised, and what it decided.
const OUTCOME_TEXT = { extended: 'Strong — gap extended', normal: 'Normal gap', shortened: 'Shaky — comes back sooner', reset: 'Weak — topic restarted', recovery: 'Recovery done' };
const OUTCOME_COLOR = { extended: 'var(--green)', normal: 'var(--teal)', shortened: 'var(--yellow)', reset: 'var(--red)', recovery: 'var(--teal)' };
function daysBetween(a, b) { return Math.round((new Date(b + 'T00:00:00') - new Date(a + 'T00:00:00')) / 86400000); }
function revisionCard(t, h) {
  const byId = Object.fromEntries((t.practiceEntries || []).map(e => [e.id, e]));
  const entries = (h.practiceIds || []).map(id => byId[id]).filter(Boolean);
  const diff = daysBetween(h.due, h.date);
  const timing = diff === 0 ? 'on the due day' : diff < 0 ? `${-diff} day${diff === -1 ? '' : 's'} early` : h.late ? `<span style="color:var(--yellow)">${h.late} day${h.late === 1 ? '' : 's'} late</span>` : 'on time (off days skipped)';
  const lines = entries.map(e => {
    if (e.kind === 'prelims') {
      const net = prelimsNet(e.attempted, e.correct, e.wrong), band = net >= 70 ? 'strong' : net >= 50 ? 'good' : net >= 35 ? 'shaky' : 'weak';
      const blank = e.attempted - e.correct - e.wrong;
      return `<div><b>Prelims</b> ${e.correct}/${e.attempted} correct · ${e.wrong} wrong${blank ? ` · ${blank} blank` : ''} · net ${net}% <span style="color:${BAND_COLOR[band]}">${band}</span></div>`;
    }
    const pct = Math.round(100 * e.marks / e.maxMarks), band = pct >= 50 ? 'strong' : pct >= 40 ? 'good' : pct >= 25 ? 'developing' : 'weak';
    return `<div><b>Mains</b> ${e.marks}/${e.maxMarks} = ${pct}% <span style="color:${BAND_COLOR[band]}">${band}</span>
      ${e.question ? `<div class="muted">Q: ${esc(e.question)}</div>` : ''}${e.comment ? `<div class="muted">Your analysis: ${esc(e.comment)}</div>` : ''}</div>`;
  });
  if (!entries.length) lines.push(`<div class="muted">${h.scoreType === 'done' ? 'Recalled your notes — nothing to record at this stage' : `Score ${h.score ?? '—'}%`}</div>`);
  if (Array.isArray(h.mainsCheck)) lines.push(`<div>Mains check: ${h.mainsCheck.length}/${(t.mainsCheckItems || []).length || 6} ticked${h.setMainsReady ? ' — <b style="color:var(--green)">Mains-ready ✓</b>' : ''}</div>`);
  if (h.note) lines.push(`<div class="muted">Note: ${esc(h.note)}</div>`);
  return `<div class="rev-card">
    <div class="spread"><span><b>${esc(h.stage)}</b> · done ${fmtDate(h.date, false)} <span class="muted">(due ${fmtDate(h.due, false)}, ${timing})</span></span>
      <span class="muted">${h.minutes ? `⏱ ${h.minutes} min` : ''}</span></div>
    <div class="rev-lines">${lines.join('')}</div>
    <div class="small" style="color:${OUTCOME_COLOR[h.outcome] || 'inherit'}">${esc(OUTCOME_TEXT[h.outcome] || h.outcome || '')}${h.nextStage ? ` → next <b>${esc(h.nextStage)}</b> on ${fmtDate(h.nextDue, false)}${h.gap ? ` (${h.gap}-day gap)` : ''}` : ''}</div>
  </div>`;
}

function practiceSection(t) {
  const p = t.grip?.prelims, m = t.grip?.mains;
  const bar = (value, color) => `<span class="trend-bar" title="${value}%"><span style="height:${Math.max(4, Math.min(100, value))}%;background:${color}"></span></span>`;
  const prelims = p ? `<div class="practice-card">
      <div class="spread"><b>Prelims grip</b><span class="chip" style="color:${BAND_COLOR[p.band]}">${p.grip}% · ${p.band}</span></div>
      <div class="small muted" style="margin:4px 0">${p.attempted} questions in ${p.sets} set(s) · ${p.correct} correct · ${p.wrong} wrong · ${p.skipped} blank · accuracy ${p.accuracy ?? '—'}%${p.target ? ` · target ${p.target} by this stage` : ''}</div>
      <div class="trend">${p.trend.map(x => bar(Math.max(0, x.net), BAND_COLOR[x.net >= 70 ? 'strong' : x.net >= 50 ? 'good' : x.net >= 35 ? 'shaky' : 'weak'])).join('')}</div>
      <ul class="item-steps">${p.advice.map(a => `<li>${esc(a)}</li>`).join('')}</ul></div>`
    : '<div class="muted small">No prelims questions logged yet.</div>';
  const mains = t.mainsRelevant ? (m ? `<div class="practice-card">
      <div class="spread"><b>Mains answers</b><span class="chip" style="color:${BAND_COLOR[m.band]}">${m.recent}% recent · ${m.band}</span></div>
      <div class="small muted" style="margin:4px 0">${m.answers} answer(s) · average ${m.average}%${m.change !== null ? ` · ${m.change >= 0 ? '+' : ''}${m.change} points since the first` : ''}</div>
      <div class="trend">${m.trend.map(x => bar(x.percent * 2, BAND_COLOR[x.percent >= 50 ? 'strong' : x.percent >= 40 ? 'good' : x.percent >= 25 ? 'developing' : 'weak'])).join('')}</div>
      <ul class="item-steps">${m.advice.map(a => `<li>${esc(a)}</li>`).join('')}</ul></div>`
    : '<div class="muted small">No Mains answers logged yet.</div>') : '';
  const entries = (t.practiceEntries || []).slice(0, 12).map(e => `<div class="spread small practice-entry">
      <span>${fmtDate(e.date, false)} · ${e.kind === 'prelims'
        ? `Prelims ${e.correct}/${e.attempted} correct, ${e.wrong} wrong (net ${prelimsNet(e.attempted, e.correct, e.wrong)}%)`
        : `Mains ${e.marks}/${e.maxMarks}${e.card?.band ? ` · ${esc(e.card.band)}` : ''}${e.question ? ` — ${esc(e.question.slice(0, 90))}${e.question.length > 90 ? '…' : ''}` : ''}${e.comment ? `<div class="muted">${esc(e.comment)}</div>` : ''}${rubricChips(e.card, RUBRIC_KEYS_UI)}${caScoreChip(e.card)}${e.card?.reportUrl ? `<a href="${esc(e.card.reportUrl)}" target="_blank" rel="noopener">Report ↗</a>` : ''}`}</span>
      <button class="btn btn-sm" data-action="delete-practice" data-id="${esc(t.id)}" data-entry="${esc(e.id)}" aria-label="Delete entry">×</button></div>`).join('');
  return `<div class="card-title" style="margin:14px 0 6px">Practice</div>
    <div class="grid-2" style="gap:10px">${prelims}${mains}</div>
    <button class="btn btn-sm btn-primary" style="margin-top:8px" data-action="log-practice" data-id="${esc(t.id)}">+ Log practice</button>
    ${entries ? `<div style="margin-top:10px">${entries}</div>` : ''}`;
}

// ── Roadmap ─────────────────────────────────────────────────────────────────
RENDER.roadmap = async () => {
  let r;
  try { r = await api('/api/roadmap'); } catch (e) { $('#roadmap-body').innerHTML = esc(e.message); return; }
  const kd = r.keyDates, p = r.projection;
  const start = kd.start, end = kd.mains, span = daysBetween(start, end);
  const colors = ['var(--blue)', 'var(--accent)', 'var(--teal)', 'var(--purple)', 'var(--pink)', 'var(--red)', 'var(--orange)'];
  const segs = r.phases.filter(ph => ph.from && ph.to).map((ph, i) => {
    const w = Math.max(0, daysBetween(ph.from, ph.to) + 1) / span * 100;
    return `<div class="seg" style="width:${w}%;background:${colors[i % colors.length]}" title="${esc(ph.name)}: ${fmtDate(ph.from)} → ${fmtDate(ph.to)}">${w > 7 ? esc(ph.name) : ''}</div>`;
  }).join('');
  const nowPct = Math.min(100, Math.max(0, daysBetween(start, r.today) / span * 100));
  const ans = r.answers;
  const gsFull = ['GS1', 'GS2', 'GS3', 'GS4'].reduce((n, k) => n + (ans.fullPapers[k] || 0), 0);
  const optFull = (ans.fullPapers.OPT1 || 0) + (ans.fullPapers.OPT2 || 0);
  const target = (have, need, label) => `<div class="spread small" style="margin:6px 0"><span>${label}</span><span class="chip ${have >= need ? 'good' : 'warn'}">${have} / ${need}</span></div>`;
  $('#roadmap-body').innerHTML = `
    <div class="card"><div class="card-title">Phases · ${fmtDate(start)} → ${fmtDate(end)}</div>
      <div class="timeline">${segs}<div class="now" style="left:${nowPct}%"></div></div>
      <div class="grid-3 small">${r.phases.map(ph => `<div><b>${esc(ph.id)} ${esc(ph.name)}</b><div class="muted">${ph.from ? fmtDate(ph.from, false) : '…'} → ${ph.to ? fmtDate(ph.to, false) : '…'}</div></div>`).join('')}</div></div>
    <div class="grid-2">${p.gates.map(g => `<div class="card gate ${g.status}"><div class="muted small">${esc(g.name)}</div><div class="big">${fmtDate(g.date)}</div>
      <div class="spread small" style="margin-top:6px"><span>Projected ${g.projected ? fmtDate(g.projected) : '—'}</span>${slackChip(g.slackDays)}</div></div>`).join('')}</div>
    <div class="road-grid"><div class="road-main">
    <div class="card"><div class="card-title" style="margin-bottom:8px">Subjects</div><div class="table-wrap"><table><thead><tr>
      <th>Subject</th><th>Stream</th><th>Learned</th><th>Budget</th><th>Used</th><th>Pace / topic</th><th>Target</th><th>Projected</th><th></th></tr></thead><tbody>
      ${p.subjects.map(s => `<tr><td><span class="dot" style="background:${esc(s.color)}"></span> ${esc(s.name)}${s.mainsGate ? '' : ' <span class="muted small">(after gate)</span>'}</td>
        <td><span class="mode-tag stream-${esc(s.stream)}">${STREAM[s.stream]}</span></td><td>${s.learned}/${s.topics}</td><td>${s.budgetHours ?? '—'}h</td>
        <td>${fmtHours(s.usedHours)}</td><td>${fmtHours(s.paceHours)} <span class="muted small">${s.paceSource === 'actual' ? 'real' : 'budget'}</span></td>
        <td>${fmtDate(s.targetDate, false)}</td><td>${s.projectedDate ? fmtDate(s.projectedDate, false) : '—'}</td>
        <td>${s.status === 'done' ? '<span class="chip good">done</span>' : slackChip(s.slackDays)}</td></tr>`).join('')}</tbody></table></div>
      <div class="muted small" style="margin-top:8px">Pace switches from budget guide to your real average after 3 learned topics in a subject. Subjects not yet in the tracker are not projected — add them and the dates update.</div></div>
    <div class="card"><div class="card-title" style="margin-bottom:8px">All milestones</div>
      ${r.milestones.map(m => `<div class="spread small" style="margin:6px 0;${m.date < r.today ? 'opacity:.5' : ''}"><span><b>${esc(m.name)}</b>${m.action ? ` <span class="muted">— ${esc(m.action)}</span>` : ''}</span><span>${milestoneWhen(m)}</span></div>`).join('')}
      <div class="muted small" style="margin-top:6px">Items marked ~ follow past-year patterns; confirm against the official UPSC calendar.</div></div>
    </div>
    <div class="road-side">
      <div class="card"><div class="card-title" style="margin-bottom:8px">Capacity</div>
        <div class="spread small" style="margin:6px 0"><span>Learning hours available until cutoff</span><b>${p.pool.availableHours}h</b></div>
        <div class="spread small" style="margin:6px 0"><span>Remaining subject budgets</span><b>${p.pool.remainingBudgetHours}h</b></div>
        <div class="small" style="margin-top:6px">${p.pool.fits ? '<span class="chip good">budgets fit</span>' : '<span class="chip bad">over-committed — trim budgets or add hours</span>'}</div>
        <div class="spread small" style="margin:10px 0 6px"><span>Revision load (avg / peak week)</span><b>${p.revision.avgWeekHours}h / ${p.revision.peakWeekHours}h</b></div>
        <div class="spread small"><span>Projected recovery-mode days (GS / S2)</span><b>${p.guardDays.gs} / ${p.guardDays.s2}</b></div></div>
      <div class="card"><div class="card-title" style="margin-bottom:8px">Mains-ready writing targets</div>
        ${target(gsFull, 6, 'Full GS papers')}${target(ans.fullPapers.ESSAY || 0, 6, 'Essays')}${target(optFull, 3, 'Full Sociology papers')}
        ${target(ans.total, 600, 'Timed answers (all)')}
        ${r.mainsReady ? target(r.mainsReady.ready, r.mainsReady.total, 'Topics Mains-ready ✓') : ''}</div>
    </div></div>`;
};

// ── Calendar ────────────────────────────────────────────────────────────────
let calYear, calMonth, calSelected = null;
RENDER.calendar = async () => {
  if (!calYear) { const now = new Date(); calYear = now.getFullYear(); calMonth = now.getMonth() + 1; }
  $('#cal-month').textContent = `${MONTHS[calMonth - 1]} ${calYear}`;
  let r;
  try { r = await api(`/api/calendar/${calYear}/${calMonth}`); } catch (e) { $('#cal-grid').innerHTML = esc(e.message); return; }
  const first = new Date(Date.UTC(calYear, calMonth - 1, 1)).getUTCDay();
  const lead = (first + 6) % 7;
  const cells = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].map(d => `<div class="cal-dow">${d}</div>`);
  for (let i = 0; i < lead; i++) cells.push('<div class="cal-cell blank"></div>');
  r.days.forEach(day => {
    const num = Number(day.date.slice(8));
    const marker = r.markers[day.date] ? `<span class="cal-marker">${esc(r.markers[day.date])}</span>` : '';
    let lines = '';
    if (day.past) lines = day.off ? '<div class="cal-line keep">off</div>' : `<div class="cal-line">${day.loggedMinutes ? fmtMins(day.loggedMinutes) + ' logged' : ''}</div><div class="cal-line">${day.count ? day.count + ' done' : ''}</div>`;
    else {
      const mode = day.mode && day.mode !== 'normal' ? `<span class="mode-tag mode-${esc(day.mode)}">${esc(day.mode)}</span>` : '';
      lines = `${mode}${day.done ? `<div class="cal-line keep" style="color:var(--green)">✓ ${day.done} done</div>` : ''}${day.retrievals ? `<div class="cal-line keep">${day.retrievals} retrieval${day.retrievals > 1 ? 's' : ''}</div>` : ''}
        ${(day.learning || []).map(n => `<div class="cal-line">▸ ${esc(n)}</div>`).join('')}${day.test ? `<div class="cal-line">✎ ${esc(day.test)}</div>` : ''}${day.reservedMinutes ? `<div class="cal-line">◇ ${esc(day.reservedLabel || 'Reserved')} ${fmtMins(day.reservedMinutes)}</div>` : ''}${day.guard ? '<div class="cal-line" style="color:var(--orange)">recovery</div>' : ''}`;
    }
    cells.push(`<div class="cal-cell${day.date === r.today ? ' today' : ''}${day.past ? ' past' : ''}${day.date === calSelected ? ' selected' : ''}" data-action="cal-day" data-date="${day.date}">
      <div class="cal-num"><span>${num}</span></div>${lines}${marker}</div>`);
  });
  $('#cal-grid').innerHTML = cells.join('');
  if (calSelected && calSelected.slice(0, 7) === `${calYear}-${String(calMonth).padStart(2, '0')}`) showCalDay(calSelected);
};
async function showCalDay(date) {
  calSelected = date;
  $$('.cal-cell').forEach(c => c.classList.toggle('selected', c.dataset.date === date));
  let d;
  try { d = await api(`/api/calendar/day/${date}`); } catch (e) { $('#cal-detail').innerHTML = esc(e.message); return; }
  const past = d.mode === 'past';
  const doneItem = i => `<div class="item done-item"><div class="item-main"><div class="item-title">${esc(i.title)}</div>
      <div class="item-sub">${esc(i.subjectName || '')}${i.detail ? ` · ${esc(i.detail)}` : ''}${i.score !== undefined && i.score !== null && i.type === 'done-test' ? ` · ${i.score}${i.maxScore ? ' / ' + i.maxScore : ''}` : ''}${i.timing ? ` · <span class="muted">${esc(i.timing)}</span>` : ''}</div></div>
      <div class="item-actions"><span class="mins">${i.minutes ? fmtMins(i.minutes) : ''}</span>${i.topicId ? `<button class="btn btn-sm" data-action="detail" data-id="${esc(i.topicId)}">Topic</button>` : ''}${i.type === 'done-consolidation' ? `<button class="btn btn-sm btn-danger" data-action="delete-consolidation" data-id="${esc(i.id)}">Delete</button>` : ''}</div></div>`;
  const items = (d.items || []).map(i => past ? doneItem(i) : planItem({ ...i, steps: [] })).join('');
  const doneHtml = !past && (d.done || []).length ? `<div class="form-label" style="margin:4px 0 6px">Done today</div>${d.done.map(doneItem).join('')}<div class="form-label" style="margin:12px 0 6px">Still to do</div>` : '';
  $('#cal-detail').innerHTML = `<div class="spread"><b>${fmtDate(date)}</b>${past ? '' : `<span class="mode-tag mode-${esc(d.mode)}">${esc(d.mode)}</span>`}</div>
    <div class="muted small" style="margin:4px 0 10px">${past ? `${fmtMins(d.loggedMinutes)} logged` : `${esc(d.phase?.name || '')} · ${fmtMins(d.budget)} planned · future days assume the work before them is done on time`}</div>
    ${doneHtml}${items || `<div class="muted small">${doneHtml ? 'Nothing left — well done.' : 'Nothing here.'}</div>`}
    ${!past || date === localISO() ? `<button class="btn btn-sm" style="margin-top:10px" data-action="toggle-off" data-date="${date}">${d.mode === 'off' ? 'Undo off day' : 'Mark as off day'}</button>` : ''}`;
}
$$('[data-cal]').forEach(btn => btn.addEventListener('click', () => {
  calMonth += Number(btn.dataset.cal);
  if (calMonth < 1) { calMonth = 12; calYear--; }
  if (calMonth > 12) { calMonth = 1; calYear++; }
  RENDER.calendar();
}));

// ── Tests & errors ──────────────────────────────────────────────────────────
let topicIndex = [];
async function loadTopicIndex() {
  const s = await api('/api/subjects');
  topicIndex = s.subjects.flatMap(sub => sub.topics.map(t => ({ id: t.id, label: `${sub.name} · ${t.name}` })));
  return topicIndex;
}
function topicOptions() { return `<datalist id="topic-list">${topicIndex.map(t => `<option value="${esc(t.label)}"></option>`).join('')}</datalist>`; }
function topicIdFromLabel(label) { const found = topicIndex.find(t => t.label === label.trim()); return found ? found.id : null; }
function errorRow() {
  return `<div class="err-row"><select class="form-input" data-err="category">${['concept', 'memory', 'misreading', 'structure'].map(c => `<option>${c}</option>`).join('')}</select>
    <input class="form-input" data-err="topic" list="topic-list" placeholder="Topic (optional)"><input class="form-input" data-err="note" placeholder="What went wrong">
    <button type="button" class="btn btn-sm" data-action="remove-err" aria-label="Remove">×</button></div>`;
}
RENDER.tests = async () => {
  let r;
  try { [r] = await Promise.all([api('/api/tests'), loadTopicIndex()]); } catch (e) { $('#tests-body').innerHTML = esc(e.message); return; }
  const open = r.repairs.filter(x => !x.done);
  const names = Object.fromEntries(topicIndex.map(t => [t.id, t.label]));
  $('#tests-body').innerHTML = `${topicOptions()}
    <div class="grid-2">
      <div class="card"><div class="card-title" style="margin-bottom:4px">Record a mock test</div>
        <div class="muted small" style="margin-bottom:10px">For full papers you sit outside the tracker: a Prelims or CSAT mock, a full GS paper or a sectional from a test series. List what you got wrong and each one becomes a 15-minute repair on that topic. Single Mains answers go to <b>Mains Answers › Import evaluation</b> instead.</div>
        <form data-form="test"><div class="form-grid">
          <div class="form-group"><label class="form-label">Type</label><select class="form-input" name="kind">${Object.entries(r.kinds).filter(([k]) => k !== 'answers').map(([k, v]) => `<option value="${k}">${esc(v.label)}</option>`).join('')}</select></div>
          <div class="form-group"><label class="form-label">Date</label><input class="form-input" name="date" type="date" value="${localISO()}"></div>
          <div class="form-group"><label class="form-label">Score</label><input class="form-input" name="score" type="number" step="0.01"></div>
          <div class="form-group"><label class="form-label">Out of</label><input class="form-input" name="maxScore" type="number" step="0.01"></div>
          <div class="form-group"><label class="form-label">Minutes</label><input class="form-input" name="minutes" type="number"></div>
          <div class="form-group"><label class="form-label">Answers written</label><input class="form-input" name="answers" type="number" placeholder="auto"></div>
          <div class="form-group"><label class="form-label">Paper (sectionals)</label><select class="form-input" name="paper"><option value="">auto</option>${['GS1', 'GS2', 'GS3', 'GS4', 'OPT1', 'OPT2', 'ESSAY'].map(p => `<option value="${p}">${PAPER[p]}</option>`).join('')}</select></div>
        </div>
        <div class="form-label" style="margin-top:12px">Mistakes → repairs</div><div data-err-list>${errorRow()}</div>
        <button type="button" class="btn btn-sm" data-action="add-err">+ Mistake</button>
        <div class="form-group" style="margin-top:10px"><label class="form-label">Notes</label><input class="form-input" name="notes"></div>
        <button class="btn btn-primary">Save test</button></form></div>
      <div class="stack">
        <div class="card"><div class="card-title" style="margin-bottom:8px">Answers per paper</div>
          <div class="kpis">${Object.entries(r.answers.answers).map(([p, n]) => `<div class="kpi"><span class="big">${n}</span><span class="muted small">${PAPER[p]}${r.answers.fullPapers[p] ? ` · ${r.answers.fullPapers[p]} full` : ''}</span></div>`).join('')}</div></div>
        <div class="card"><div class="card-header"><span class="card-title">Open repairs (${open.length})</span><button class="btn btn-sm" data-action="add-repair">+ Repair</button></div>
          ${open.map(x => `<div class="item"><div class="item-main"><div class="item-title">${esc(x.category)} · ${esc(x.note || '')}</div><div class="item-sub">${esc(names[x.topicId] || 'General')} · due ${fmtDate(x.due, false)}</div></div>
            <div class="item-actions">${isMainsRepair(x.note) && x.topicId ? `<button class="btn btn-sm btn-primary" data-action="mains-check" data-id="${esc(x.topicId)}">Re-check</button>` : `<button class="btn btn-sm btn-success" data-action="repair-done" data-id="${esc(x.id)}">Done</button>`}<button class="btn btn-sm" data-action="delete-repair" data-id="${esc(x.id)}">Delete</button></div></div>`).join('') || '<div class="muted small">No open repairs.</div>'}</div>
      </div>
    </div>
    <div class="card"><div class="card-title" style="margin-bottom:8px">History</div><div class="table-wrap"><table><thead><tr><th>Date</th><th>Type</th><th>Score</th><th>Minutes</th><th>Answers</th><th>Mistakes</th><th></th></tr></thead><tbody>
      ${r.tests.map(t => `<tr><td>${fmtDate(t.date, false)}</td><td>${esc(r.kinds[t.kind]?.label || t.kind)}${t.paper ? ` · ${PAPER[t.paper] || esc(t.paper)}` : ''}</td>
        <td>${t.score ?? '—'}${t.maxScore ? ' / ' + t.maxScore : ''}</td><td>${t.minutes || '—'}</td><td>${t.answers || '—'}</td><td>${(t.errors || []).length}</td>
        <td><button class="btn btn-sm btn-danger" data-action="delete-test" data-id="${esc(t.id)}">Delete</button></td></tr>`).join('') || '<tr><td colspan="7" class="muted">No tests yet.</td></tr>'}</tbody></table></div></div>`;
};

// ── Reviews ─────────────────────────────────────────────────────────────────
let reviewDate = null;
const BAND_CLASS = { weak: 'bad', shaky: 'warn', developing: 'warn', good: 'good', strong: 'good' };
RENDER.reviews = async () => {
  let r;
  try { r = await api('/api/reviews' + (reviewDate ? `?date=${reviewDate}` : '')); } catch (e) { $('#reviews-body').innerHTML = `<div class="card">${esc(e.message)}</div>`; return; }
  const s = r.snapshot;
  const options = [...(r.next ? [r.next] : []), ...r.past].map(x => `<option value="${x.date}"${x.date === s.date ? ' selected' : ''}>${fmtDate(x.date)} · ${esc(x.label)}${x.part === 'prelims' ? ' (Prelims)' : x.part === 'mains' ? ' (Mains)' : ''}${r.next && x.date === r.next.date ? ' — next' : ''}</option>`).join('');
  const papers = (r.papers || []).filter(p => p.date === s.date);
  // Weekly and bi-weekly papers come split by subject and topic (group: full / topic / cross); older entries have no group.
  const split = papers.some(p => p.group === 'topic' || p.group === 'cross');
  const link = (p, label, primary) => `<a class="btn btn-sm${primary ? ' btn-primary' : ''}" href="${esc(p.url)}" target="_blank" rel="noopener">${esc(label || p.title)}</a>`;
  const folderLink = (url, label) => url ? ` <a class="small" href="${esc(url)}" target="_blank" rel="noopener">${esc(label)}</a>` : '';
  const byTopic = {};
  papers.filter(p => p.group === 'topic').forEach(p => (p.topicIds || []).forEach(id => (byTopic[id] = byTopic[id] || []).push(p)));
  let paperLinks = '';
  if (split) {
    const subjects = {};
    papers.filter(p => p.group === 'topic').forEach(p => {
      const sub = subjects[p.subject || 'Other'] = subjects[p.subject || 'Other'] || {};
      (sub[p.topic || p.title] = sub[p.topic || p.title] || []).push(p);
    });
    const cross = papers.filter(p => p.group === 'cross');
    const full = papers.filter(p => p.group === 'full');
    const topicRow = (name, list) => `<div class="spread small" style="padding:4px 0;border-top:1px solid var(--bg4)"><span>${esc(name)}${folderLink(list[0].folderUrl, 'folder')}</span>
      <span class="row" style="gap:6px">${list.map(p => link(p, p.title.replace(/^Full /, ''))).join('')}</span></div>`;
    paperLinks = `<div style="margin-top:10px">
      ${full.length ? `<div class="row" style="gap:6px">${full.map(p => link(p, p.title, true)).join('')}${folderLink(r.dateFolderUrl, 'Open this review\'s folder')}</div>` : folderLink(r.dateFolderUrl, 'Open this review\'s folder')}
      ${Object.entries(subjects).map(([subject, topics]) => `<div style="margin-top:10px"><div class="item-title">${esc(subject)}</div>
        ${Object.entries(topics).map(([name, list]) => topicRow(name, list)).join('')}</div>`).join('')}
      ${cross.length ? `<div style="margin-top:10px"><div class="item-title">Cross-topic and cross-subject</div>${topicRow('Questions that link topics', cross)}</div>` : ''}</div>`;
  } else if (papers.length) {
    paperLinks = `<div class="row" style="margin-top:10px">${papers.map(p => link(p, p.title, true)).join('')}</div>`;
  }
  const head = `<div class="card"><div class="spread"><div><div class="card-title">${s.cycle ? esc(s.label) : 'No review on this day'}${s.part === 'prelims' ? ' · Prelims paper' : s.part === 'mains' ? ' · Mains paper' : ''}</div>
      <div class="muted small">${fmtDate(s.date)}${s.window ? ` · covers ${fmtDate(s.window.from, false)} – ${fmtDate(s.window.to, false)}` : ''}${s.preview ? ' · <span class="chip warn" style="padding:1px 8px">preview: activity so far</span>' : ''}</div></div>
      <select class="form-input" style="max-width:320px" data-review-pick>${options}</select></div>
    ${papers.length ? paperLinks
      : `<div class="muted small" style="margin-top:8px">${s.preview ? 'The question paper and answer key appear here at 6 AM on the review day.' : 'No paper linked for this review yet.'}${r.folderUrl ? ` <a href="${esc(r.folderUrl)}" target="_blank" rel="noopener">Open the reviews folder</a>` : ''}</div>`}</div>`;
  if (!s.cycle) { $('#reviews-body').innerHTML = head; return; }
  const sum = s.summary, q = s.questionPlan, t = q.time;
  const stages = Object.entries(sum.stagesReached).map(([k, v]) => `${esc(k)} ×${v}`).join(' · ') || '—';
  const kpis = `<div class="kpis">
      <div class="kpi"><span class="big">${sum.topicsTouched}</span><span class="muted small">topics touched</span></div>
      <div class="kpi"><span class="big">${sum.learned}</span><span class="muted small">finished learning</span></div>
      <div class="kpi"><span class="big">${sum.revisions}</span><span class="muted small">revisions done</span></div>
      <div class="kpi"><span class="big">${fmtHours(sum.learningHours)}</span><span class="muted small">learning logged</span></div>
      <div class="kpi"><span class="big">${sum.totalLearned}</span><span class="muted small">learned in total</span></div></div>
    <div class="muted small" style="margin-top:8px">Stages done: ${stages}${sum.weakTopics.length ? ` · <span style="color:var(--orange)">weak: ${sum.weakTopics.map(esc).join(', ')}</span>` : ''}</div>`;
  const row = c => {
    const a = c.activity || {};
    const did = [a.learnedOn ? `finished ${fmtDate(a.learnedOn, false)}` : '', a.learningMinutes ? `${fmtMins(a.learningMinutes)} learning` : '',
      ...(a.stages || []).map(x => `${esc(x.stage || '?')} ${fmtDate(x.date, false)}${x.prelims ? ` (${x.prelims.correct}/${x.prelims.attempted})` : ''}${x.mains ? ` (Mains ${x.mains.marks}/${x.mains.maxMarks})` : ''}${x.outcome === 'reset' ? ' ↺' : ''}`),
      a.mainsChecks ? 'Mains check' : '', a.extraPractice ? `${a.extraPractice} extra practice` : ''].filter(Boolean).join(' · ');
    return `<tr><td>${esc(c.name)}<div class="muted small">${esc(c.subjectName)}</div></td><td class="small">${did || '—'}</td>
      <td>${c.nextStage ? esc(c.nextStage) : '—'}${c.nextDue ? `<div class="muted small">due ${fmtDate(c.nextDue, false)}</div>` : ''}</td>
      <td>${c.prelimsBand ? `<span class="chip ${BAND_CLASS[c.prelimsBand] || ''}">${esc(c.prelimsBand)}</span>` : '—'}</td>
      <td>${c.mainsBand ? `<span class="chip ${BAND_CLASS[c.mainsBand] || ''}">${esc(c.mainsBand)}</span>` : '—'}${c.mainsReady ? ' ✓' : ''}</td>
      <td>${c.weak ? '<span class="chip bad">weak</span>' : ''}</td></tr>`;
  };
  const topics = `<div class="card"><div class="card-title" style="margin-bottom:8px">Topics touched</div><div class="table-wrap"><table><thead><tr><th>Topic</th><th>What you did</th><th>Next stage</th><th>Prelims</th><th>Mains</th><th></th></tr></thead>
    <tbody>${s.topics.map(row).join('') || '<tr><td colspan="6" class="muted">Nothing logged in this window yet.</td></tr>'}</tbody></table></div></div>`;
  const pre = q.prelims, mains = q.mains;
  const ca = q.ca;
  const caLine = ca ? `<div class="muted small" style="margin:-4px 0 8px">◐ ${esc(ca.label)}${ca.prelimsCount || ca.mainsCount ? `: ${ca.prelimsCount} of ${pre ? pre.total : 0} MCQs and ${ca.mainsCount} of ${mains ? mains.total : 0} Mains questions carry a current-affairs angle` : ''}</div>` : '';
  const plan = `<div class="card"><div class="card-title" style="margin-bottom:8px">Question plan</div>${caLine}
    ${pre ? `<div class="spread small"><span><b>${pre.total}</b> Prelims MCQs</span><span class="muted">${pre.crossTopic.count ? `${pre.crossTopic.count} cross-topic` : ''}</span></div>
      <ul class="item-steps">${pre.perTopic.map(x => `<li>${esc(x.topicName)}: ${x.count} <span class="muted">(${(x.formatSlots || x.formats).map(f => f.replace(/-/g, ' ')).join(', ')})</span>${x.pyqWeight === 'high' ? pyqChip('high') : ''}${caChip(x.caCount)}</li>`).join('')}
      ${pre.olderTopics.length ? `<li>Earlier topics: ${pre.olderTopics.reduce((n, x) => n + x.count, 0)} across ${pre.olderTopics.length}</li>` : ''}
      ${pre.crossTopic.pairs.map(x => `<li>Link: ${x.names.map(esc).join(' ↔ ')}</li>`).join('')}</ul>
      ${pre.strengthen && pre.strengthen.count ? `<div class="small" style="margin-top:6px"><b>+${pre.strengthen.count}</b> Strengthen MCQs on your weak spots: ${pre.strengthen.items.map(i => `${esc(i.topicName)} (${i.count} × ${esc(i.formatLabel.toLowerCase())})`).join(', ')}</div>` : ''}
      ${pre.formatMix ? `<div class="muted small" style="margin-top:4px">Formats: ${Object.entries(pre.formatMix).map(([f, n]) => `${esc(f.replace(/-/g, ' '))} ${n}`).join(' · ')}${pre.negativeStems ? ` · ${pre.negativeStems} NOT-stem` : ''}</div>` : ''}` : ''}
    ${mains ? `<div class="spread small" style="margin-top:8px"><span><b>${mains.total}</b> Mains questions</span><span class="muted">${mains.totalMarks} marks</span></div>
      <ul class="item-steps">${mains.items.map(x => `<li>${x.marks} marks · ${x.topicNames.map(esc).join(' ↔ ')}${x.directiveGroup ? ` <span class="muted">(${esc(x.directive || 'no directive')} · ${esc(x.directiveGroup)} · ${esc((x.frame || '').replace(/-/g, ' '))} · ${esc((x.lens || '').replace(/-/g, ' '))})</span>` : ''}${x.caIntegrated ? caChip(1, true) : ''}</li>`).join('')}</ul>` : ''}
    ${!pre && !mains ? '<div class="muted small">No questions yet: nothing learned in this window.</div>' : ''}
    <div class="kpis" style="margin-top:10px">
      <div class="kpi"><span class="big">${fmtMins(t.sitMinutes)}</span><span class="muted small">sit the paper</span></div>
      <div class="kpi"><span class="big">${fmtMins(t.analyseMinutes)}</span><span class="muted small">analyse</span></div>
      <div class="kpi"><span class="big">${fmtMins(t.fixNotesMinutes)}</span><span class="muted small">fix notes</span></div></div></div>`;
  const resultTopics = new Map();
  (pre ? [...pre.perTopic, ...pre.olderTopics] : []).forEach(x => resultTopics.set(x.topicId, x.topicName));
  (mains ? mains.items.filter(x => !x.crossTopic && x.topicIds.length === 1) : []).forEach(x => resultTopics.set(x.topicIds[0], x.topicNames[0]));
  const ids = [...resultTopics.keys()];
  const resultCell = (k, id) => `<td><input class="form-input" style="max-width:80px" name="${k}-${esc(id)}" type="number" min="0" max="500" step="${k === 'mm' ? '0.5' : '1'}" inputmode="decimal"></td>`;
  // With an answer key for this paper, Prelims is marked question by question on the Prelims page instead.
  const sheetMode = Boolean(r.prelimsKey || r.prelimsSheet);
  const sheetNote = !pre ? '' : r.prelimsSheet ? `<div class="small" style="margin-bottom:8px;color:var(--green)">Prelims marked on the answer sheet ✓ <a href="#" data-action="go-prelims-sheet" data-id="">See strengths and weaknesses</a></div>`
    : r.prelimsKey ? `<div class="row" style="margin-bottom:8px"><button class="btn btn-primary btn-sm" data-action="go-prelims-sheet" data-id="${esc(r.prelimsKey)}">Mark your Prelims answers</button><span class="muted small">Tap A–D per question; each topic's score is filled in for you.</span></div>` : '';
  const resultKeys = sheetMode ? ['mm'] : ['pa', 'pc', 'pw', 'mm'];
  const results = ids.length && q.mode !== 'pyq-warmup' && !s.preview ? `<div class="card"><div class="card-title" style="margin-bottom:4px">Log your results per topic</div>
    <div class="muted small" style="margin-bottom:8px">After checking the answer key, enter each topic's score. A topic with a revision due within 3 days gets it counted as that revision; the rest are saved as practice. Cross-topic questions and mistakes still go to Tests &amp; Errors.</div>
    ${sheetNote}
    <form data-form="review-results" data-date="${esc(s.date)}" data-label="${esc(s.label)}"><div class="table-wrap"><table><thead><tr><th>Topic</th>${sheetMode ? '' : '<th>Prelims attempted</th><th>Correct</th><th>Wrong</th>'}<th>Mains marks</th><th>Out of</th></tr></thead><tbody>
      ${ids.map(id => `<tr data-result-row="${esc(id)}"><td>${esc(resultTopics.get(id))}${(byTopic[id] || []).length ? `<div class="small">${byTopic[id].map(p => `<a href="${esc(p.url)}" target="_blank" rel="noopener">${esc(p.title.toLowerCase())}</a>`).join(' · ')}</div>` : ''}</td>${resultKeys.map(k => resultCell(k, id)).join('')}
        <td><select class="form-input" style="max-width:80px" name="mx-${esc(id)}"><option>10</option><option>15</option><option>20</option></select></td></tr>`).join('')}</tbody></table></div>
      <button class="btn btn-primary" style="margin-top:8px">Save results</button></form></div>` : '';
  $('#reviews-body').innerHTML = `${head}<div class="card">${kpis}</div><div class="grid-2">${topics}${plan}</div>${results}`;
  $('[data-review-pick]').addEventListener('change', e => { reviewDate = e.target.value; RENDER.reviews(); });
};

// ── Topic links: the eagle view ─────────────────────────────────────────────
let linksSubject = null, linksPair = null, linksQuery = '';
const LINK_SHORT = { economy: 'Economy', environment: 'Environment', geography: 'Geography', 'modern-history': 'Modern History', polity: 'Polity',
  'sociology-1': 'Sociology P1', 'sociology-2': 'Sociology P2', 'international-relations': 'IR', 'ancient-medieval-culture': 'Ancient & Culture',
  'science-technology': 'S&T', 'society-social-justice': 'Society & SJ', ethics: 'Ethics', 'internal-security': 'Security & DM', 'world-post-independence': 'World & Post-47' };
RENDER.links = async () => {
  let r;
  try { r = await api('/api/links'); } catch (e) { $('#links-body').innerHTML = `<div class="card">${esc(e.message)}</div>`; return; }
  const name = Object.fromEntries(r.subjects.map(s => [s.id, s.name]));
  const short = id => LINK_SHORT[id] || name[id] || id;
  const byId = Object.fromEntries(r.topics.map(t => [t.id, t]));
  const ids = r.subjects.map(s => s.id);
  const off = ids.flatMap(a => ids.filter(b => b !== a).map(b => r.matrix[a][b]));
  const max = Math.max(1, ...off);
  const cross = r.topics.reduce((n, t) => n + t.related.filter(o => byId[o].subjectId !== t.subjectId).length, 0) / 2;
  const cell = (a, b) => {
    const v = r.matrix[a][b];
    if (a === b) return `<td class="hm self" title="${esc(name[a])}: ${v} links inside the subject">${v}</td>`;
    if (!v) return '<td class="hm"></td>';
    const key = [a, b].sort().join('|');
    return `<td class="hm${linksPair === key ? ' open' : ''}" data-action="links-pair" data-id="${esc(key)}" style="cursor:pointer;background:rgba(212,175,55,${(0.15 + 0.85 * v / max).toFixed(2)})" title="${esc(name[a])} ↔ ${esc(name[b])}: ${v} links">${v}</td>`;
  };
  const grid = `<div class="table-wrap"><table class="pyq-map links-map"><thead><tr><th></th>${ids.map(id => `<th class="vert" title="${esc(name[id])}">${esc(short(id))}</th>`).join('')}</tr></thead><tbody>
    ${ids.map(a => `<tr><td><b>${esc(name[a])}</b></td>${ids.map(b => cell(a, b)).join('')}</tr>`).join('')}</tbody></table></div>`;
  const chip = t => `<span class="pill"><span class="dot-status ${esc(t.status || '')}"></span><span class="topic-name" data-action="open-topic" data-id="${esc(t.id)}">${esc(t.name)}</span><span class="muted">${esc(short(t.subjectId))}</span></span>`;
  let pairBox = '';
  if (linksPair) {
    const [a, b] = linksPair.split('|');
    const rows = r.topics.filter(t => t.subjectId === a).flatMap(t => t.related.filter(o => byId[o].subjectId === b).map(o => [t, byId[o]]));
    pairBox = `<div class="card"><div class="spread"><div class="card-title">${esc(name[a])} ↔ ${esc(name[b])} · ${rows.length} links</div><button class="btn btn-sm" data-action="links-pair" data-id="">Close</button></div>
      <div class="table-wrap"><table class="history"><tbody>${rows.map(([x, y]) => `<tr><td>${chip(x)}</td><td class="muted">↔</td><td>${chip(y)}</td></tr>`).join('')}</tbody></table></div></div>`;
  }
  const q = linksQuery.toLowerCase();
  const themes = r.themes.filter(th => (!linksSubject || th.subjects.includes(linksSubject))
    && (!q || th.name.toLowerCase().includes(q) || th.topics.some(t => t.name.toLowerCase().includes(q))));
  const learned = th => th.topics.filter(t => t.status === 'learned').length;
  const tabs = `<button class="btn btn-sm${!linksSubject ? ' btn-primary' : ''}" data-action="links-subject" data-id="">All subjects</button>` +
    r.subjects.map(s => `<button class="btn btn-sm${s.id === linksSubject ? ' btn-primary' : ''}" data-action="links-subject" data-id="${esc(s.id)}">${esc(s.name)}</button>`).join('');
  $('#links-body').innerHTML = `<div class="card"><div class="kpis">
      <div class="kpi"><span class="big">${r.topics.length}</span><span class="muted small">topics, all linked</span></div>
      <div class="kpi"><span class="big">${r.pairs}</span><span class="muted small">links in all</span></div>
      <div class="kpi"><span class="big">${cross}</span><span class="muted small">cross-subject links</span></div>
      <div class="kpi"><span class="big">${r.themes.length}</span><span class="muted small">themes that cut across subjects</span></div></div>
      <div class="muted small" style="margin-top:8px">Links come from three places: the Pre-requisites and Inter-dependencies rows of each topic architecture, topics tagged together on one UPSC question, and cross-subject themes built from what Prelims and Mains ask together. Open any topic to see its links and why.</div></div>
    <div class="card"><div class="card-title" style="margin-bottom:8px">Subject × subject</div>${grid}
      <div class="muted small" style="margin-top:8px">Each cell counts the links between two subjects. Darker cells are tighter bridges. Click a cell to list its topic pairs. The diagonal counts links inside one subject.</div></div>
    ${pairBox}
    <div class="card"><div class="card-title" style="margin-bottom:8px">Themes (${themes.length})</div>
      <div class="row" style="margin-bottom:8px;flex-wrap:wrap">${tabs}</div>
      <form class="row" data-form="links-search" style="margin-bottom:10px"><input class="form-input" name="q" value="${esc(linksQuery)}" placeholder="Find a theme or topic, e.g. monsoon, caste, cyber" style="flex:3"><button class="btn btn-sm btn-primary">Find</button>${linksQuery ? '<button type="button" class="btn btn-sm" data-action="links-clear">Clear</button>' : ''}</form>
      ${themes.map(th => `<div class="theme-card"><div class="spread"><b>${esc(th.name)}</b><span class="muted small">${learned(th)}/${th.topics.length} learned · ${th.subjects.map(s => esc(short(s))).join(' · ')}</span></div>
        <div class="pill-list" style="margin-top:6px">${th.topics.map(chip).join('')}</div></div>`).join('') || '<div class="muted small">No theme matches.</div>'}</div>`;
};

// ── PYQ map ─────────────────────────────────────────────────────────────────
let pyqSubject = null, pyqOpen = null, pyqQuery = '';
let pyqSort = (() => { try { return localStorage.getItem('upsc-pyq-sort') || 'weight'; } catch (e) { return 'weight'; } })();
// ── CA Trends ───────────────────────────────────────────────────────────────
const CA_LEVEL_COLOR = { static: 'var(--border, #444)', 'static-in-news': 'var(--yellow)', 'pure-ca': 'var(--red)' };
const CA_LEVEL_LABEL = { static: 'Static', 'static-in-news': 'Static in the news', 'pure-ca': 'Pure CA' };
let caExam = 'prelims';
RENDER.catrends = async () => {
  let r;
  try { r = await api('/api/pyq/ca'); } catch (e) { $('#catrends-body').innerHTML = `<div class="card">${esc(e.message)}</div>`; return; }
  const cov = r.coverage;
  const head = `<div class="card"><div class="kpis">
      <div class="kpi"><span class="big">${cov.tagged}</span><span class="muted small">of ${cov.questions} questions CA-tagged</span></div>
      ${['prelims', 'mains'].map(exam => { const rows = r.byYear[exam].filter(x => x.tagged); const t = rows.reduce((n, x) => n + x.tagged, 0), ca = rows.reduce((n, x) => n + x['static-in-news'] + x['pure-ca'], 0);
        return `<div class="kpi"><span class="big">${t ? Math.round(100 * ca / t) + '%' : '—'}</span><span class="muted small">${exam === 'prelims' ? 'Prelims' : 'Mains'} questions linked to news</span></div>`; }).join('')}</div>
    <div class="muted small" style="margin-top:8px">Three levels: <b>static</b> (no news trigger), <b>static in the news</b> (a static concept asked because of a recent event) and <b>pure CA</b> (you need to know the event itself).</div></div>`;
  if (!cov.tagged) {
    $('#catrends-body').innerHTML = head + '<div class="card muted small">No questions are CA-tagged yet. The charts fill in once the PYQ database is tagged.</div>';
    return;
  }
  const legend = `<div class="row small" style="gap:14px;margin-bottom:8px">${r.levels.map(l => `<span><span style="display:inline-block;width:10px;height:10px;border-radius:2px;background:${CA_LEVEL_COLOR[l]};margin-right:5px"></span>${CA_LEVEL_LABEL[l]}</span>`).join('')}</div>`;
  const examPick = `<div class="row small" style="margin-bottom:8px">${['prelims', 'mains'].map(x => `<button class="btn btn-sm${caExam === x ? ' btn-primary' : ''}" data-action="ca-exam" data-id="${x}">${x === 'prelims' ? 'Prelims' : 'Mains'}</button>`).join('')}</div>`;
  const bars = r.byYear[caExam].map(x => {
    const seg = l => x.tagged ? `<span title="${CA_LEVEL_LABEL[l]}: ${x[l]}" style="display:inline-block;height:14px;width:${(100 * x[l] / x.tagged).toFixed(1)}%;background:${CA_LEVEL_COLOR[l]}"></span>` : '';
    return `<div class="row small" style="gap:10px;margin:4px 0;align-items:center"><span style="width:40px">${x.year}</span>
      <span style="flex:1;display:flex;border-radius:3px;overflow:hidden;background:var(--bg-2, #222);min-height:14px">${r.levels.map(seg).join('')}</span>
      <span style="width:110px" class="muted">${x.tagged ? `${x.share}% news · ${x.tagged} tagged` : 'not tagged'}</span></div>`;
  }).join('');
  const heat = v => v === null || v === undefined ? '<td class="hm"></td>' : `<td class="hm" style="background:rgba(212,175,55,${(0.12 + 0.88 * v / 100).toFixed(2)})" title="${v}% linked to news">${Math.round(v)}</td>`;
  const subjects = `<div class="table-wrap"><table class="pyq-map"><thead><tr><th>Subject</th><th>All</th><th>Prelims</th><th>Mains</th>${r.years.map(y => `<th>${String(y).slice(2)}</th>`).join('')}</tr></thead><tbody>
    ${r.subjects.map(x => `<tr><td>${esc(x.name)}</td><td><b>${x.share ?? '—'}%</b></td><td>${x.prelimsShare ?? '—'}${x.prelimsShare !== null ? '%' : ''}</td><td>${x.mainsShare ?? '—'}${x.mainsShare !== null ? '%' : ''}</td>${r.years.map(y => heat(x.years[y])).join('')}</tr>`).join('')}</tbody></table></div>`;
  const types = [...new Set(Object.values(r.hookTypes).flatMap(Object.keys))];
  const typeMax = Math.max(1, ...Object.values(r.hookTypes).flatMap(Object.values));
  const typeTable = types.length ? `<div class="table-wrap"><table class="pyq-map"><thead><tr><th>Kind of news</th>${r.years.map(y => `<th>${String(y).slice(2)}</th>`).join('')}</tr></thead><tbody>
    ${types.map(t => `<tr><td>${esc(t)}</td>${r.years.map(y => { const v = r.hookTypes[y][t] || 0; return v ? `<td class="hm" style="background:rgba(212,175,55,${(0.18 + 0.82 * v / typeMax).toFixed(2)})">${v}</td>` : '<td class="hm"></td>'; }).join('')}</tr>`).join('')}</tbody></table></div>` : '<div class="muted small">No news hooks tagged yet.</div>';
  const lagRows = ['0', '1', '2', '3', '4', '5'];
  const lagTotal = ex => Math.max(1, lagRows.reduce((n, k) => n + (r.lag[ex][k] || 0), 0));
  const lag = ['prelims', 'mains'].map(ex => `<div style="flex:1;min-width:220px"><div class="form-label">${ex === 'prelims' ? 'Prelims' : 'Mains'}</div>${lagRows.map(k => { const v = r.lag[ex][k] || 0; const pct = Math.round(100 * v / lagTotal(ex));
    return `<div class="row small" style="gap:8px;margin:3px 0;align-items:center"><span style="width:92px">${k === '0' ? 'same year' : k === '5' ? '5+ years' : `${k} year${k === '1' ? '' : 's'} before`}</span><span style="flex:1;background:var(--bg-2, #222);border-radius:3px"><span style="display:block;height:10px;width:${pct}%;background:var(--yellow);border-radius:3px"></span></span><span class="muted" style="width:60px">${v} · ${pct}%</span></div>`; }).join('')}</div>`).join('');
  const topics = `<div class="table-wrap"><table><thead><tr><th>Topic</th><th>CA questions</th><th>Last 5 years</th><th>News share</th><th>Usual lag</th><th>Kinds of news</th><th>Latest hook</th><th>Your CA notes</th></tr></thead><tbody>
    ${r.topics.slice(0, 60).map(t => `<tr><td><span class="topic-name" data-action="detail" data-id="${esc(t.topicId)}">${esc(t.name)}</span><div class="muted small">${esc(t.subjectName)}</div></td>
      <td>${t.caQuestions} <span class="muted small">of ${t.tagged}</span></td><td>${t.recent}</td><td>${t.share}%</td><td>${t.medianLag === null ? '—' : t.medianLag === 0 ? 'same year' : `${t.medianLag} y`}</td>
      <td class="small">${t.types.map(esc).join(', ')}</td><td class="small">${t.latestHook.year}: ${esc(t.latestHook.hook || '')}</td>
      <td>${t.notes ? t.notes : '<span class="chip bad" style="padding:1px 8px">none</span>'}</td></tr>`).join('') || '<tr><td colspan="8" class="muted">No CA-linked topics yet.</td></tr>'}</tbody></table></div>`;
  $('#catrends-body').innerHTML = `${head}
    <div class="card"><div class="card-title" style="margin-bottom:8px">How much of each paper is linked to news</div>${examPick}${legend}${bars}</div>
    <div class="card"><div class="card-title" style="margin-bottom:4px">News share by subject and year</div><div class="muted small" style="margin-bottom:8px">Percent of each subject's tagged questions that are static in the news or pure CA. Darker: more news-driven.</div>${subjects}</div>
    <div class="grid-2"><div class="card"><div class="card-title" style="margin-bottom:8px">Kinds of news UPSC uses</div>${typeTable}</div>
      <div class="card"><div class="card-title" style="margin-bottom:4px">How old the news is</div><div class="muted small" style="margin-bottom:8px">Exam year minus the year of the news. This sets how far back your CA reading needs to go.</div><div class="row" style="gap:16px;flex-wrap:wrap;align-items:flex-start">${lag}</div></div></div>
    <div class="card"><div class="card-title" style="margin-bottom:4px">News-heavy topics and your coverage</div><div class="muted small" style="margin-bottom:8px">Sorted by CA questions in the last 5 years. "None" in the last column: a news-heavy topic with no CA notes from you yet.</div>${topics}</div>`;
};

RENDER.pyq = async () => {
  let r;
  try { r = await api('/api/pyq'); } catch (e) { $('#pyq-body').innerHTML = `<div class="card">${esc(e.message)}</div>`; return; }
  const tagged = r.map.filter(m => m.tagged);
  if (!pyqSubject || !r.map.some(m => m.subjectId === pyqSubject)) pyqSubject = (tagged[0] || r.map[0] || {}).subjectId;
  const m = r.map.find(x => x.subjectId === pyqSubject);
  const st = r.stats;
  const tabs = r.map.map(x => `<button class="btn btn-sm${x.subjectId === pyqSubject ? ' btn-primary' : ''}" data-action="pyq-subject" data-id="${esc(x.subjectId)}">${esc(x.name)}${x.tagged ? '' : ' ·'}</button>`).join('');
  let grid = '';
  if (m && m.tagged) {
    const max = Math.max(1, ...m.rows.flatMap(row => m.years.map(y => (row.prelims[y] || 0) + (row.mains[y] || 0))));
    const cell = (row, y) => {
      const p = row.prelims[y] || 0, n = row.mains[y] || 0, v = p + n;
      if (!v) return '<td class="hm"></td>';
      const a = 0.18 + 0.82 * v / max;
      return `<td class="hm" style="background:rgba(212,175,55,${a.toFixed(2)})" title="${y}: ${p} Prelims, ${n} Mains">${v}</td>`;
    };
    const rank = { high: 0, medium: 1, low: 2 };
    const rows = pyqSort === 'syllabus' ? m.rows.slice()
      : m.rows.slice().sort((a, b) => (rank[a.weight] - rank[b.weight]) || b.total - a.total || a.name.localeCompare(b.name));
    grid = `<div class="table-wrap"><table class="pyq-map"><thead><tr><th>Topic</th><th>Weight</th>${m.years.map(y => `<th>${String(y).slice(2)}</th>`).join('')}<th>All</th></tr></thead><tbody>
      ${rows.map(row => `<tr class="${row.topicId === pyqOpen ? 'open' : ''}"><td><span class="topic-name" data-action="pyq-topic" data-id="${esc(row.topicId)}">${esc(row.name)}</span></td>
        <td>${row.total ? pyqChip(row.weight) : '<span class="muted small">none</span>'}</td>${m.years.map(y => cell(row, y)).join('')}<td><b>${row.total}</b></td></tr>
        ${row.topicId === pyqOpen ? `<tr><td colspan="${m.years.length + 3}"><div id="pyq-open">Loading…</div></td></tr>` : ''}`).join('')}</tbody></table></div>
      ${m.untaggedCount ? `<div class="muted small" style="margin-top:6px">${m.untaggedCount} more ${esc(m.name)} question${m.untaggedCount === 1 ? '' : 's'} could not be read cleanly enough to tag.</div>` : ''}`;
  } else if (m) {
    grid = `<div class="muted small">${esc(m.name)} is not tagged yet. Its questions are in the database (search below) and get tagged when you reach the subject.</div>`;
  }
  const sortPick = m && m.tagged ? `<div class="row small" style="margin-bottom:8px"><span class="muted">Order:</span>
      <button class="btn btn-sm${pyqSort === 'weight' ? ' btn-primary' : ''}" data-action="pyq-sort" data-id="weight">By weight</button>
      <button class="btn btn-sm${pyqSort === 'syllabus' ? ' btn-primary' : ''}" data-action="pyq-sort" data-id="syllabus">Subject order</button></div>` : '';
  $('#pyq-body').innerHTML = `<div class="card"><div class="kpis">
      <div class="kpi"><span class="big">${st.questions}</span><span class="muted small">questions, ${st.years[0] || ''}–${st.years[st.years.length - 1] || ''}</span></div>
      <div class="kpi"><span class="big">${st.prelims}</span><span class="muted small">Prelims GS-I</span></div>
      <div class="kpi"><span class="big">${st.mains}</span><span class="muted small">Mains (GS, Essay, Sociology)</span></div>
      <div class="kpi"><span class="big">${st.tagged}</span><span class="muted small">tagged to your topics</span></div></div>
      <div class="muted small" style="margin-top:8px">${esc(r.source)}</div></div>
    <div class="card"><div class="row" style="margin-bottom:10px;flex-wrap:wrap">${tabs}</div>${sortPick}${grid}
      <div class="muted small" style="margin-top:8px">Darker cells: asked more that year. Weight: high = top quarter of the subject's topics (Mains counts 1.5×, the last 5 years count double). High-weight topics get 1.5× the questions in your review papers.</div></div>
    <div class="card"><div class="card-title" style="margin-bottom:8px">Search the PYQ database</div>
      <form class="row" data-form="pyq-search"><input class="form-input" name="q" value="${esc(pyqQuery)}" placeholder="Words in the question, e.g. money bill, repo rate, Durkheim" style="flex:3">
        <select class="form-input" name="exam" style="flex:1"><option value="">Prelims + Mains</option><option value="prelims">Prelims</option><option value="mains">Mains</option></select>
        <button class="btn btn-sm btn-primary">Search</button></form><div id="pyq-results"></div></div>`;
  if (pyqOpen) loadPyqTopic(pyqOpen);
};
async function loadPyqTopic(id) {
  let r;
  try { r = await api(`/api/pyq/search?topic=${encodeURIComponent(id)}`); } catch (e) { return; }
  const box = $('#pyq-open');
  if (box) box.innerHTML = r.questions.map(q => pyqQuestion(q, { full: true })).join('') || '<span class="muted small">No questions.</span>';
}

// ── Mains answers: streak, score cards, trend ───────────────────────────────
const SERIES_COLORS = ['#338ced', '#e76624', '#00a888', '#d28e05', '#e24d8b', '#0aac23', '#9887ef'];
const mainsBand = pct => pct >= 50 ? 'strong' : pct >= 40 ? 'good' : pct >= 25 ? 'developing' : 'weak';
const monthLabel = m => new Date(m + '-01T00:00:00').toLocaleDateString('en-IN', { month: 'short', year: '2-digit' });
let mainsEval = null;   // the evaluation.json being imported
let mainsPapers = {};   // paper → colour, fixed by first appearance so a paper keeps its colour
function paperColor(paper) {
  if (!(paper in mainsPapers)) mainsPapers[paper] = SERIES_COLORS[Object.keys(mainsPapers).length % SERIES_COLORS.length];
  return mainsPapers[paper];
}
function rubricChips(card, keys) {
  if (!card || !card.rubric) return '';
  return `<div class="rubric-chips">${keys.filter(k => card.rubric[k.key]).map(k => {
    const r = card.rubric[k.key], p = r.score / r.outOf;
    const cls = p >= 0.7 ? 'ok' : p >= 0.45 ? 'mid' : 'low';
    return `<span class="rchip ${cls}${card.weakest === k.key ? ' weakest' : ''}" title="${esc(k.label)}: ${r.score} of ${r.outOf}">${esc(k.label.split(' ')[0])} ${r.score}/${r.outOf}</span>`;
  }).join('')}</div>`;
}
function scoreCard(c, keys, opts = {}) {
  const band = mainsBand(c.percent);
  return `<div class="score-card">
    <div class="spread"><b>${opts.noTopic ? (opts.question ? 'Mains answer' : esc(c.question.slice(0, 80) || 'Mains answer')) : `<span class="topic-name" data-action="open-topic" data-id="${esc(c.topicId)}">${esc(c.topicName)}</span>`}</b>
      <span>${c.marks}/${c.maxMarks} · <b style="color:${BAND_COLOR[band]}">${Math.round(c.percent)}%</b></span></div>
    <div class="muted small">${fmtDate(c.date, false)} · ${esc(c.paperName || c.paper || '')}${c.card.band ? ` · ${esc(c.card.band)}` : ''}${c.card.wordsWritten ? ` · ${c.card.wordsWritten}${c.card.wordLimit ? `/${c.card.wordLimit}` : ''} words` : ''}</div>
    ${(!opts.noTopic || opts.question) && c.question ? `<div class="small" style="margin-top:4px">Q: ${esc(c.question.slice(0, 160))}${c.question.length > 160 ? '…' : ''}</div>` : ''}
    ${rubricChips(c.card, keys)}
    ${c.card.directiveAsked && c.card.directiveWritten ? `<div class="small">Directive: asked <b>${esc(c.card.directiveAsked)}</b>, answer read like <b style="color:${c.card.directiveAsked.toLowerCase().replace(/[^a-z]/g, '') === c.card.directiveWritten.toLowerCase().replace(/[^a-z]/g, '') ? 'var(--success, #2a7f62)' : 'var(--danger, #b83232)'}">${esc(c.card.directiveWritten)}</b></div>` : ''}
    ${c.card.weakest ? `<div class="small">Weakest: <b>${esc((keys.find(k => k.key === c.card.weakest) || {}).label || c.card.weakest)}</b>${c.card.fixes?.[0] ? ` — ${esc(c.card.fixes[0])}` : ''}</div>` : ''}
    ${c.card.gaps?.length ? `<ul class="item-steps">${c.card.gaps.slice(0, 3).map(g => `<li>${esc(g)}</li>`).join('')}</ul>` : c.comment ? `<div class="small muted">${esc(c.comment)}</div>` : ''}
    ${c.card.ca ? `<div class="small">Current affairs: ${caScoreChip(c.card)}${c.card.ca.verdict ? ` <span class="muted">${esc(c.card.ca.verdict)}</span>` : ''}</div>` : ''}
    ${c.card.reportUrl ? `<a class="small" href="${esc(c.card.reportUrl)}" target="_blank" rel="noopener">Open the report ↗</a>` : ''}
  </div>`;
}
function trendChart(series) {
  // Paper × week grid: each cell is that week's average score, shaded by how close it is to the topper range.
  const allWeeks = [...new Set(series.flatMap(s => s.points.map(p => p.week)))].sort();
  if (!allWeeks.length) return '<div class="muted small">The trend appears once you log Mains answers.</div>';
  const weeks = allWeeks.slice(-8);
  const order = ['GS1', 'GS2', 'GS3', 'GS4', 'OPT1', 'OPT2', 'ESSAY'];
  const rows = [...series].sort((a, b) => (order.indexOf(a.paper) + 99) % 99 - (order.indexOf(b.paper) + 99) % 99);
  const band = v => v >= 55 ? 'Topper range' : v >= 45 ? 'Good' : v >= 38 ? 'Average' : 'Below average';
  const shade = v => Math.max(0.08, Math.min(0.9, (v - 25) / 40));   // 25% → faint, 65% → full accent
  const head = `<tr><th class="tg-paper-h">Paper</th>${weeks.map(w => `<th>${fmtDate(w, false)}</th>`).join('')}<th>Latest</th><th>vs last week</th></tr>`;
  const body = rows.map(s => {
    const byWeek = Object.fromEntries(s.points.map(p => [p.week, p]));
    const cells = weeks.map(w => {
      const p = byWeek[w];
      if (!p) return '<td class="tg-empty">·</td>';
      return `<td><div class="tg-cell" style="--a:${shade(p.percent).toFixed(2)}" title="${esc(s.name)} · week of ${fmtDate(w, false)}: ${p.percent}% from ${p.answers} answer${p.answers === 1 ? '' : 's'} · ${band(p.percent)}"><b>${Math.round(p.percent)}%</b><span>${p.answers} ans</span></div></td>`;
    }).join('');
    const pts = s.points, last = pts[pts.length - 1], prev = pts[pts.length - 2];
    const diff = prev ? Math.round(last.percent - prev.percent) : null;
    const change = diff === null ? '<span class="muted">first week</span>'
      : diff === 0 ? '<span class="muted">no change</span>'
      : `<span class="${diff > 0 ? 'tg-up' : 'tg-down'}">${diff > 0 ? '▲' : '▼'} ${Math.abs(diff)} pts</span>`;
    return `<tr><th class="tg-paper">${esc(s.name)}</th>${cells}
      <td class="tg-latest"><b>${Math.round(last.percent)}%</b><span class="muted small">${band(last.percent)}</span></td><td>${change}</td></tr>`;
  }).join('');
  return `<div class="table-wrap"><table class="trend-grid">${head}${body}</table></div>
    <div class="muted small" style="margin-top:6px">Weekly average per paper; brighter gold = higher score (toppers ≈45–55%). Hover a cell for its answers.${allWeeks.length > weeks.length ? ' Showing the last 8 weeks.' : ''}</div>`;
}
function streakGrid(cal) {
  const first = new Date(cal[0].date + 'T00:00:00').getDay(), lead = (first + 6) % 7;   // Monday-first rows
  const cells = Array(lead).fill(null).concat(cal);
  const weeks = [];
  for (let i = 0; i < cells.length; i += 7) weeks.push(cells.slice(i, i + 7));
  const shade = n => n >= 3 ? 'a3' : n === 2 ? 'a2' : n === 1 ? 'a1' : 'a0';
  return `<div class="streak-grid" role="img" aria-label="Answers per day, last ${weeks.length} weeks">${weeks.map(w => `<div class="sg-col">${w.map(c => c
    ? `<span class="sg ${c.off && !c.answers ? 'off' : shade(c.answers)}" title="${fmtDate(c.date, false)}: ${c.answers} answer${c.answers === 1 ? '' : 's'}${c.off ? ' (off day)' : ''}"></span>`
    : '<span class="sg none"></span>').join('')}</div>`).join('')}</div>
    <div class="muted small sg-key">Less <span class="sg a0"></span><span class="sg a1"></span><span class="sg a2"></span><span class="sg a3"></span> More · <span class="sg off"></span> off day (doesn't break the streak)</div>`;
}
let mainsWeek = '';   // '' = all time, else the Monday of the week picked
function mainsTopicRow(t, keys) {
  const cards = t.cards || [];
  return `<details class="mains-topic"><summary><span class="mt-name"><span class="topic-name" data-action="open-topic" data-id="${esc(t.topicId)}">${esc(t.name)}</span></span>
      <span class="small">${t.answers} answer${t.answers === 1 ? '' : 's'}</span>
      <span><b style="color:${BAND_COLOR[mainsBand(t.average)]}">${Math.round(t.average)}%</b> <span class="muted small">avg</span></span>
      <span class="small">latest ${Math.round(t.latest)}%${t.change !== null ? ` <span class="muted">${t.change > 0 ? '▲' : t.change < 0 ? '▼' : '→'} ${Math.abs(Math.round(t.change))}</span>` : ''}</span>
      <span class="small muted">${esc(t.usualGapLabel ? `usual gap: ${t.usualGapLabel}` : '')}</span></summary>
    <div class="mt-cards">${cards.map(c => scoreCard(c, keys, { noTopic: true, question: true })).join('') || '<div class="muted small">No answers yet.</div>'}</div></details>`;
}
function mainsSubjects(r, keys) {
  const groups = r.subjects || [];
  if (!groups.length) return '<div class="muted small">Topics appear here once you log Mains answers.</div>';
  return groups.map(g => `<details class="mains-subject"${groups.length <= 3 ? ' open' : ''}><summary><b>${esc(g.subjectName)}</b>
      <span class="muted small">${esc(g.paper || '')} · ${g.topics.length} topic${g.topics.length === 1 ? '' : 's'} · ${g.answers} answer${g.answers === 1 ? '' : 's'}</span>
      <b style="color:${BAND_COLOR[mainsBand(g.average)]}">${Math.round(g.average)}%</b></summary>
    ${g.topics.map(t => mainsTopicRow(t, keys)).join('')}</details>`).join('');
}
function mainsWeekCard(r, keys) {
  const options = [`<option value="">All time</option>`].concat((r.weeks || []).map(w =>
    `<option value="${w.start}"${w.start === mainsWeek ? ' selected' : ''}>Week of ${fmtDate(w.start, false)} – ${fmtDate(w.end, false)} (${w.answers} answer${w.answers === 1 ? '' : 's'})</option>`)).join('');
  const pick = `<div class="spread"><div class="card-title">Week by week</div>
    <select class="form-input" style="max-width:340px" data-mains-week>${options}</select></div>`;
  const w = r.week;
  if (!w) return `<div class="card">${pick}<div class="muted small" style="margin-top:6px">Pick a week to see that week's answers, scores by paper, directive slips and every score card.</div></div>`;
  if (!w.answers) return `<div class="card">${pick}<div class="muted small" style="margin-top:6px">No answers in the week of ${fmtDate(w.start, false)}.</div></div>`;
  const d = w.directives;
  return `<div class="card">${pick}
    <div class="kpis" style="margin-top:8px">
      <div class="kpi"><span class="big">${w.answers}</span><span class="muted small">answers</span></div>
      <div class="kpi"><span class="big" style="color:${BAND_COLOR[mainsBand(w.average)]}">${Math.round(w.average)}%</span><span class="muted small">average</span></div>
      ${w.papers.map(p => `<div class="kpi"><span class="big">${Math.round(p.average)}%</span><span class="muted small">${esc(p.name)} · ${p.answers}</span></div>`).join('')}</div>
    ${d.checked ? `<div class="small" style="margin-top:8px">Directive followed in <b>${d.followed} of ${d.checked}</b>${d.slips.length ? `. Slips: ${d.slips.map(s => `<b>${esc(s.asked)}</b> written as <b>${esc(s.wrote)}</b> (${s.answers})`).join(', ')}` : ''}.</div>` : ''}
    ${w.weakest.length ? `<div class="small" style="margin-top:4px">Weakest lines this week: ${w.weakest.slice(0, 3).map(x => `<b>${esc(x.label)}</b> (${x.answers})`).join(', ')}</div>` : ''}
    <div class="mt-cards wk" style="margin-top:8px">${w.cards.map(c => scoreCard(c, keys)).join('')}</div></div>`;
}
RENDER.mains = async () => {
  let r;
  try { r = await api('/api/mains' + (mainsWeek ? `?week=${mainsWeek}` : '')); } catch (e) { $('#mains-body').innerHTML = `<div class="card">${esc(e.message)}</div>`; return; }
  const keys = r.rubricKeys, st = r.streak;
  const streakNote = st.today ? 'Today is done ✓' : st.current ? 'Write one today to keep it going' : 'Write one answer today to start a streak';
  const importCard = `<div class="card"><div class="spread"><div class="card-title">Add an evaluated answer</div>
      <button class="btn btn-sm btn-primary" data-action="mains-import">+ Import evaluation</button></div>
    <div class="muted small" style="margin-top:6px">Send your answers to the Mains evaluator, then paste the <b>tracker JSON</b> files it gives you here (all of a sitting at once is fine). The evaluator tags each answer's topic and report link, so you only confirm. Each score card counts toward the streak, the topic's Mains grip and its next revision. No report? Use <b>+ Log practice</b> on the topic and fill the rubric there.</div></div>`;
  if (!r.total) {
    $('#mains-body').innerHTML = `<div class="card"><div class="kpis"><div class="kpi"><span class="big">0</span><span class="muted small">day streak</span></div></div>
      <div class="muted small" style="margin-top:8px">${streakNote}.</div>${streakGrid(r.calendar)}</div>${importCard}`;
    return;
  }
  const delta = r.span ? `${Math.round(r.early)}% → ${Math.round(r.recent)}%` : '—';
  const months = r.months;
  const heat = months.length ? `<div class="table-wrap"><table class="rubric-heat"><thead><tr><th>Rubric line</th>${months.map(m => `<th>${monthLabel(m)}</th>`).join('')}</tr></thead><tbody>
      ${r.rubric.map(row => `<tr><td>${esc(row.label)} <span class="muted small">/${row.points}</span></td>${row.months.map(c => c.percent === null ? '<td class="hm"></td>'
        : `<td class="hm" style="background:rgba(51,140,237,${(0.12 + 0.75 * c.percent / 100).toFixed(2)})" title="${esc(row.label)}, ${monthLabel(c.month)}: average ${c.average} of ${row.points} (${Math.round(c.percent)}%)">${c.average}</td>`).join('')}</tr>`).join('')}</tbody></table></div>
      <div class="muted small" style="margin-top:6px">Average points per answer on each line of the evaluator's rubric. Stronger blue = closer to full marks.</div>
      ${r.directives?.checked ? `<div class="small" style="margin-top:8px">Directive followed in <b>${r.directives.followed} of ${r.directives.checked}</b> recent answers${r.directives.slips.length ? `. Usual slips: ${r.directives.slips.slice(0, 3).map(s => `<b>${esc(s.asked)}</b> written as <b>${esc(s.wrote)}</b> (${s.answers})`).join(', ')}` : ''}.</div>` : ''}
      ${r.weakest.length ? `<div class="small" style="margin-top:8px">Weakest line in your last ${Math.min(10, r.carded)} score cards: ${r.weakest.slice(0, 3).map(w => `<b>${esc(w.label)}</b> (${w.answers})`).join(', ')}</div>` : ''}`
    : '<div class="muted small">Rubric scores appear once you import an evaluation or fill the rubric when logging an answer.</div>';
  const topics = mainsSubjects(r, keys);
  $('#mains-body').innerHTML = `<div class="card"><div class="kpis">
      <div class="kpi"><span class="big">${st.current}</span><span class="muted small">day streak · best ${st.best}</span></div>
      <div class="kpi"><span class="big">${r.thisWeek}</span><span class="muted small">answers this week · ${r.last30} in 30 days</span></div>
      <div class="kpi"><span class="big">${r.total}</span><span class="muted small">answers · ${r.carded} with a score card</span></div>
      <div class="kpi"><span class="big">${delta}</span><span class="muted small">${r.span ? `first ${r.span} vs last ${r.span}` : 'more answers needed'} · toppers ≈ 45–55%</span></div></div>
      <div class="small" style="margin:8px 0 6px;color:${st.today ? 'var(--green)' : 'var(--yellow)'}">${streakNote}.</div>${streakGrid(r.calendar)}</div>
    ${importCard}
    ${mainsWeekCard(r, keys)}
    <div class="card"><div class="card-title" style="margin-bottom:8px">Score trend (weekly average)</div>${trendChart(r.series)}</div>
    <div class="grid-2"><div class="card"><div class="card-title" style="margin-bottom:8px">Rubric by month</div>${heat}</div>
      <div class="card"><div class="card-title" style="margin-bottom:8px">Latest score cards</div>${r.latest.slice(0, 4).map(c => scoreCard(c, keys)).join('')}</div></div>
    <div class="card"><div class="card-title" style="margin-bottom:4px">Topics by Mains score, subject-wise (weakest first)</div>
      <div class="muted small" style="margin-bottom:8px">Open a subject, then a topic, to see every score card on it with its report link.</div>${topics}</div>`;
  $('[data-mains-week]')?.addEventListener('change', e => { mainsWeek = e.target.value; RENDER.mains(); });
};
// Several evaluator JSONs pasted at once: a JSON array, or objects one after another.
function splitEvaluations(text) {
  const raw = String(text || '').trim();
  if (!raw) return [];
  try {
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed.map(x => JSON.stringify(x)) : [raw];
  } catch (e) { /* not one JSON value: split below */ }
  const out = [];
  let depth = 0, start = -1, quoted = false, escaped = false;
  for (let i = 0; i < raw.length; i++) {
    const ch = raw[i];
    if (quoted) { if (escaped) escaped = false; else if (ch === '\\') escaped = true; else if (ch === '"') quoted = false; continue; }
    if (ch === '"') quoted = true;
    else if (ch === '{') { if (depth === 0) start = i; depth++; }
    else if (ch === '}' && depth > 0 && --depth === 0) out.push(raw.slice(start, i + 1));
  }
  return out.length ? out : [raw];
}
const validISO = v => (/^\d{4}-\d{2}-\d{2}$/.test(String(v || '')) ? v : null);
const taggedTopic = r => Boolean(r.hints.topicId && r.suggestions[0] && r.suggestions[0].topicId === r.hints.topicId);
async function previewManyEvaluations(texts) {
  const items = [];
  for (const [i, text] of texts.entries()) {
    try {
      const r = await api('/api/mains/parse', 'POST', { evaluation: text });
      items.push({ text, r, reportUrl: r.entry.card.reportUrl || '', minutes: r.entry.maxMarks >= 15 ? 11 : 7 });
    } catch (e) { toast(`Answer ${i + 1}: ${e.message}`, 'warning'); return; }
  }
  mainsEval = items;
  const rows = items.map(({ r, reportUrl }, i) => {
    const e = r.entry, tagged = taggedTopic(r);
    return `<div class="score-card"><div class="spread"><b>${i + 1}. ${esc((e.question || 'Mains answer').slice(0, 110))}${(e.question || '').length > 110 ? '…' : ''}</b>
        <span>${e.marks}/${e.maxMarks}</span></div>
      <div class="form-grid" style="margin-top:6px"><div class="form-group"><label class="form-label">Topic${tagged ? ' <span class="muted small">(tagged by the evaluator)</span>' : ''}</label>
        <select class="form-input" name="topicId${i}">${tagged ? '' : '<option value="">Pick the topic…</option>'}${r.suggestions.map(t => `<option value="${esc(t.topicId)}">${esc(t.subjectName)} · ${esc(t.name)}</option>`).join('')}</select></div>
        <div class="form-group"><label class="form-label">Date written</label><input class="form-input" name="date${i}" type="date" value="${validISO(r.hints.date) || localISO()}"></div></div>
      <div class="muted small">${reportUrl ? 'Report link included ✓' : 'No report link in this JSON'}</div></div>`;
  }).join('');
  const allTagged = items.every(({ r }) => taggedTopic(r));
  $('#mains-preview').innerHTML = `<div class="card-title" style="margin:12px 0 6px">${items.length} evaluations${allTagged ? ' · all topics tagged by the evaluator' : ''}</div>
    <form data-form="mains-save-all">${rows}
      <div class="modal-actions"><button type="button" class="btn" data-action="close">Cancel</button><button class="btn btn-primary">Save all ${items.length} score cards</button></div></form>`;
}
async function openMainsImport() {
  mainsEval = null;
  openModal(`<div class="modal-title">Import an evaluation</div>
    <form data-form="mains-parse">
      <div class="form-group"><label class="form-label">Tracker JSON from the Mains evaluator <span class="muted small">(paste one, or all of this sitting's at once)</span></label>
        <textarea class="form-input mono" name="evaluation" rows="8" placeholder='{ "meta": { "paper": "GS Paper II", "topic": "...", ... }, "score": { "awarded": 6, ... }, "rubric": [ ... ] }'></textarea></div>
      <div class="modal-actions"><button type="button" class="btn" data-action="close">Cancel</button><button class="btn btn-primary">Read it</button></div>
    </form><div id="mains-preview"></div>`);
}

// ── Current affairs ─────────────────────────────────────────────────────────
let caTags = [];
let caShow = 'unread';
let inbox = { items: [], months: [] }, inboxMonth = '', inboxGroup = 'reading', inboxAll = false, pendingInboxEdit = null;
RENDER.ca = async () => {
  let r;
  try { [r, inbox] = await Promise.all([api('/api/ca'), api('/api/ca/inbox'), loadTopicIndex()]); } catch (e) { $('#ca-body').innerHTML = esc(e.message); return; }
  caTags = [];
  if (inboxMonth && !inbox.months.some(m => m.month === inboxMonth)) inboxMonth = '';
  inboxMonth = inboxMonth || (inbox.months[0] && inbox.months[0].month) || '';
  const st = r.status;
  const months = (st.state === 'locked' ? st.projectedMonths : st.allMonths) || [];
  const done = new Set(st.doneMonths || []);
  const monthLabel = m => `${MONTHS[Number(m.slice(5)) - 1]} ${m.slice(0, 4)}`;
  $('#ca-body').innerHTML = `${topicOptions()}
    <div class="grid-2">
      <div class="card"><div class="card-title" style="margin-bottom:6px">Status</div>
        <div class="small">${caLine(st)}</div>
        <div class="muted small" style="margin-top:8px">Daily: Indian Express <b>UPSC Key</b>. Monthly: <b>UPSC Essentials</b> magazine for the months before daily reading starts. Change the gate subjects or the latest start date in Settings.</div></div>
      <div class="card"><div class="card-title" style="margin-bottom:6px">Monthly magazines to cover</div>
        ${months.length ? `<div class="pill-list">${months.map(m => `<button type="button" class="btn btn-sm${done.has(m) ? ' btn-success' : ''}" data-action="ca-month" data-id="${m}">${done.has(m) ? '✓ ' : ''}${monthLabel(m)}</button>`).join('')}</div>
          <div class="muted small" style="margin-top:8px">${st.state === 'locked' ? 'These are read on Saturdays once current affairs opens (about ' + esc(st.magazineHours) + ' h each). You can tick any month early.' : 'Tick each month when finished.'}</div>` : '<div class="muted small">Nothing to catch up.</div>'}</div>
    </div>
    <div class="card"><div class="spread" style="flex-wrap:wrap;gap:8px;margin-bottom:6px"><div class="card-title">UPSC Essentials inbox</div>
      ${inbox.months.length ? `<div class="row"><select class="form-input" id="inbox-month" style="width:auto">${inbox.months.map(m => `<option value="${m.month}"${m.month === inboxMonth ? ' selected' : ''}>${monthLabel(m.month)} (${m.pending} to review)</option>`).join('')}</select>
        <select class="form-input" id="inbox-group" style="width:auto">${[['reading', 'Key, Nuggets, Specials'], ['practice', 'Quizzes and Mains practice'], ['weekly', 'Weekly quiz and Top 20'], ['all', 'Everything']].map(([v, l]) => `<option value="${v}"${v === inboxGroup ? ' selected' : ''}>${l}</option>`).join('')}</select>
        <label class="check"><input type="checkbox" id="inbox-all"${inboxAll ? ' checked' : ''}> Show added and dismissed</label></div>` : ''}</div>
      <div class="muted small" style="margin-bottom:8px">${inbox.months.length ? (inbox.autoAdd
        ? 'Collected every Sunday from Indian Express UPSC Essentials. Articles with suggested topics are added to those topics automatically, dated the day they were published, so there is nothing to do here. News no topic fitted goes to your CA links under Miscellaneous (search the list for it). Left below are only the quizzes, Top 20 and weekly quiz, to open when you want. Delete a CA link you don\'t want and it stays out.'
        : st.state === 'locked'
        ? 'Collected every Sunday from Indian Express UPSC Essentials, with suggested topics. Nothing to do yet: once current affairs opens, go through each month here alongside its magazine. Suggestions also show on the topic pages.'
        : 'Add the useful ones (they become CA links, dated the day they were published) and dismiss the rest. Suggestions also show on topic pages and on revision items (IE chip).')
        + (inbox.updatedAt ? ` Last collected ${fmtDate(inbox.updatedAt.slice(0, 10), false)}.` : '')
        : 'Empty so far. The Sunday run collects the week\'s UPSC Essentials articles here.'}</div>
      <div id="inbox-list"></div></div>
    <div class="card"><div class="card-title" style="margin-bottom:10px">Add to a topic</div><form data-form="ca"><input type="hidden" name="inboxId" value="">
      <div class="form-grid"><div class="form-group"><label class="form-label">Date</label><input class="form-input" type="date" name="date" value="${localISO()}"></div>
        <div class="form-group" style="grid-column:span 2"><label class="form-label">Topics</label><div class="row"><input class="form-input" id="ca-tag" list="topic-list" placeholder="Search a topic, then Add" style="flex:1"><button type="button" class="btn btn-sm" data-action="ca-tag">Add</button></div></div></div>
      <div class="pill-list" id="ca-tags" style="margin:8px 0"></div>
      <div class="form-group"><label class="form-label">Link</label><input class="form-input" name="url" placeholder="https://indianexpress.com/… (UPSC Key, article)"></div>
      <div class="form-group"><label class="form-label">Note (optional)</label><textarea class="form-input" name="text" rows="2" placeholder="Fact, data point, judgment — and why it matters for the topic"></textarea></div>
      <button class="btn btn-primary">Save</button></form></div>
    <div class="card"><details><summary class="card-title" style="cursor:pointer">What are these? (UPSC Key, Knowledge Nugget…)</summary>
      <div class="small" style="margin-top:8px">Indian Express has a UPSC section called <b>UPSC Essentials</b>. It publishes a few kinds of articles; the tracker collects their links every Sunday and files them under your topics:</div>
      ${(r.seriesGuide || []).map(g => `<div class="small" style="margin:6px 0"><b>${esc(g.label)}</b>: ${esc(g.hint)}</div>`).join('')}
      <div class="small muted" style="margin-top:8px">How to use them: open a link from the topic you are studying and read it; it is ticked read. You don't have to read everything: the UPSC Key daily once current affairs opens, Nuggets on topics you are learning, the rest when useful.</div></details></div>
    <div class="row" style="margin-bottom:10px;gap:8px"><input class="form-input" id="ca-filter" placeholder="Filter… (a topic, Nugget, miscellaneous)" style="max-width:320px">
      <select class="form-input" id="ca-show" style="width:auto"><option value="unread"${caShow === 'unread' ? ' selected' : ''}>Unread (${r.notes.filter(n => !n.read).length})</option><option value="all"${caShow === 'all' ? ' selected' : ''}>All (${r.notes.length})</option></select></div>
    <div id="ca-list">${r.notes.map(n => `<div class="item${caShow === 'unread' && n.read ? ' hidden' : ''}" data-read="${n.read ? 1 : 0}" data-text="${esc(((n.text || '') + ' ' + (n.url || '') + ' ' + (n.seriesLabel || '') + ' ' + n.topicNames.join(' ') + (n.topicIds.length ? '' : ' miscellaneous')).toLowerCase())}"><div class="item-main">
      <div class="item-title">${caLinkTitle(n)}</div>
      <div class="item-sub">${fmtDate(n.date)}${n.seriesLabel ? ' · ' + caSeriesChip(n) : ''}${n.topicNames.length ? ' · ' + n.topicNames.map(esc).join(', ') : ' · <span class="chip" style="padding:0 7px">Miscellaneous</span>'}</div></div>
      <div class="item-actions">${caReadButton(n)}<button class="btn btn-sm" data-action="delete-ca" data-id="${esc(n.id)}">Delete</button></div></div>`).join('') || '<div class="muted">Nothing saved yet.</div>'}</div>`;
  const filterCa = () => {
    const q = $('#ca-filter').value.toLowerCase();
    $$('#ca-list .item').forEach(n => n.classList.toggle('hidden', !n.dataset.text.includes(q) || (caShow === 'unread' && n.dataset.read === '1')));
  };
  $('#ca-filter').addEventListener('input', filterCa);
  $('#ca-show').addEventListener('change', e => { caShow = e.target.value; filterCa(); });
  drawInbox();
  if ($('#inbox-month')) {
    $('#inbox-month').addEventListener('change', e => { inboxMonth = e.target.value; drawInbox(); });
    $('#inbox-group').addEventListener('change', e => { inboxGroup = e.target.value; drawInbox(); });
    $('#inbox-all').addEventListener('change', e => { inboxAll = e.target.checked; drawInbox(); });
  }
  if (pendingInboxEdit) { const edit = pendingInboxEdit; pendingInboxEdit = null; fillCaForm(edit); }
};
function drawInbox() {
  if (!$('#inbox-list')) return;
  const rows = inbox.items.filter(i => i.published.startsWith(inboxMonth) && (inboxGroup === 'all' || i.group === inboxGroup) && (inboxAll || i.state === 'pending'));
  $('#inbox-list').innerHTML = rows.map(i => inboxRow(i)).join('') || (inbox.months.length ? '<div class="muted small">Nothing here.</div>' : '');
}
function fillCaForm(edit) {
  const form = $('form[data-form=ca]');
  if (!form) return;
  form.elements.url.value = edit.url;
  form.elements.date.value = edit.date;
  form.elements.text.value = edit.title;
  form.elements.inboxId.value = edit.id;
  caTags = (edit.topics || '').split(',').filter(Boolean);
  drawCaTags();
  form.scrollIntoView({ behavior: 'smooth', block: 'center' });
  toast('Choose the topics, then Save');
}
function drawCaTags() {
  $('#ca-tags').innerHTML = caTags.map(id => `<span class="pill">${esc(topicIndex.find(t => t.id === id)?.label || id)}<button type="button" data-action="ca-untag" data-id="${esc(id)}" aria-label="Remove tag">×</button></span>`).join('');
}

// ── Settings ────────────────────────────────────────────────────────────────
RENDER.settings = async () => {
  let r;
  try { r = await api('/api/settings'); } catch (e) { $('#settings-body').innerHTML = esc(e.message); return; }
  const s = r.settings, kd = r.keyDates;
  const theme = (() => { try { return localStorage.getItem('upsc-theme') || 'black-gold'; } catch (e) { return 'black-gold'; } })();
  $('#settings-body').innerHTML = `
    <div class="grid-2">
      <div class="card"><div class="card-title" style="margin-bottom:10px">Study hours</div>
        <form data-form="settings"><div class="form-grid">
          <div class="form-group"><label class="form-label">Weekday hours</label><input class="form-input" name="weekdayHours" type="number" step="0.25" min="0" max="16" value="${s.weekdayHours}"></div>
          <div class="form-group"><label class="form-label">Saturday / Sunday hours (each)</label><input class="form-input" name="weekendHours" type="number" step="0.25" min="0" max="16" value="${s.weekendHours}"></div>
          <div class="form-group"><label class="form-label">Sunday reserved hours</label><input class="form-input" name="sundayReservedHours" type="number" step="0.25" min="0" max="16" value="${s.sundayReservedHours ?? 1.5}"></div>
          <div class="form-group"><label class="form-label">Saturday reserved hours</label><input class="form-input" name="saturdayReservedHours" type="number" step="0.25" min="0" max="16" value="${s.saturdayReservedHours ?? 0}"></div>
          <div class="form-group"><label class="form-label">Extra GS Core hours (Wed &amp; Fri, each)</label><input class="form-input" name="extraGsHours" type="number" step="0.25" min="0" max="8" value="${s.extraGsHours ?? 0}"></div>
          <div class="form-group"><label class="form-label">Extra GS Core hours start on</label><input class="form-input" name="extraGsFrom" type="date" value="${esc(s.extraGsFrom || '')}"></div>
          <div class="form-group"><label class="form-label">Daily practice minutes</label><input class="form-input" name="dailyPracticeMinutes" type="number" step="5" min="0" max="120" value="${s.dailyPracticeMinutes ?? 0}"></div>
          <div class="form-group"><label class="form-label">Daily practice starts on</label><input class="form-input" name="dailyPracticeFrom" type="date" value="${esc(s.dailyPracticeFrom || '')}"></div>
          <div class="form-group"><label class="form-label">Study only this subject</label><select class="form-input" name="focusSubject"><option value="">Off, both streams run</option>${r.subjects.map(x => `<option value="${esc(x.id)}"${x.id === s.focusSubject ? ' selected' : ''}>${esc(x.name)}</option>`).join('')}</select></div>
          <div class="form-group"><label class="form-label">…until (last day)</label><input class="form-input" name="focusUntil" type="date" value="${esc(s.focusUntil || '')}"></div>
          <div class="form-group"><label class="form-label">Monthly review (last Sat) hours</label><input class="form-input" name="monthlyReviewHours" type="number" step="0.25" min="0" max="16" value="${s.monthlyReviewHours ?? 3}"></div>
          <div class="form-group"><label class="form-label">Quarterly review (last Sat) hours</label><input class="form-input" name="quarterlyReviewHours" type="number" step="0.25" min="0" max="16" value="${s.quarterlyReviewHours ?? 4}"></div>
          <div class="form-group"><label class="form-label">Reviews folder link (Google Drive)</label><input class="form-input" name="reviewsFolderUrl" type="url" placeholder="https://drive.google.com/..." value="${esc(s.reviewsFolderUrl || '')}"></div>
          <div class="form-group"><label class="form-label">Reset week every N weeks</label><input class="form-input" name="resetEvery" type="number" min="0" max="52" value="${s.resetEvery}"></div>
        </div><div class="muted small" style="margin:8px 0">Lanes split automatically: weekdays 12.5% revision · 69% learning · 19% current affairs; Saturday 50/37.5/12.5; Sunday: the reserved hours come out first and the tracker plans nothing in them; the rest goes to the weekly test, then error log, learning and buffer if hours remain (0 = no reserved block). Saturday reserved hours come out of learning first; on a monthly or quarterly review Saturday the larger of the two applies. Extra GS Core hours and daily practice come on top of these hours, from their start dates.</div>
        <button class="btn btn-primary btn-sm">Save hours</button></form></div>
      <div class="card"><div class="card-title" style="margin-bottom:10px">Exam dates</div>
        <form data-form="settings"><div class="form-grid">
          <div class="form-group"><label class="form-label">Prelims</label><input class="form-input" name="prelims" type="date" value="${esc(s.examDates.prelims)}"></div>
          <div class="form-group"><label class="form-label">Mains</label><input class="form-input" name="mains" type="date" value="${esc(s.examDates.mains)}"></div>
          <div class="form-group"><label class="form-label">Paper A language</label><input class="form-input" name="paperALanguage" value="${esc(s.paperALanguage || '')}" placeholder="e.g. Telugu"></div></div>
          <label class="check"><input type="checkbox" name="examDatesProvisional"${s.examDatesProvisional ? ' checked' : ''}> Dates are provisional (UPSC calendar not yet published)</label>
          <div class="muted small">Hard Lock ${fmtDate(kd.lock)} · learning cutoff ${fmtDate(kd.cutoff)}</div>
          <button class="btn btn-primary btn-sm" style="margin-top:10px">Save dates</button></form></div>
    </div>
    <div class="card"><div class="card-title" style="margin-bottom:10px">Current affairs</div>
      <form data-form="ca-settings">
        <div class="form-label">Start daily current affairs after these subjects are learned</div>
        <div class="row" style="margin-bottom:10px">${r.subjects.map(sub => `<label class="check"><input type="checkbox" name="gate-${esc(sub.id)}"${(s.caGateSubjects || []).includes(sub.id) ? ' checked' : ''}> ${esc(sub.name)}</label>`).join('')}</div>
        <div class="form-grid">
          <div class="form-group"><label class="form-label">…or by this date at the latest</label><input class="form-input" name="caCapDate" type="date" value="${esc(s.caCapDate || '')}"></div>
          <div class="form-group"><label class="form-label">Hours per monthly magazine</label><input class="form-input" name="caMagazineHours" type="number" step="0.5" min="0.5" max="12" value="${esc(s.caMagazineHours)}"></div>
        </div>
        <label class="check" style="margin-top:8px"><input type="checkbox" name="caAutoAdd"${s.caAutoAdd !== false ? ' checked' : ''}> Add UPSC Essentials articles to their suggested topics automatically (turn off to add or dismiss each one yourself)</label>
        <label class="check" style="margin-top:8px"><input type="checkbox" name="ieQuizzes"${s.ieQuizzes !== false ? ' checked' : ''}> Show the optional Indian Express quizzes on Today (Wednesday: Polity, Friday: Economy, once you have started that subject)</label>
        <div class="muted small" style="margin:8px 0">Until then, the weekday 45 min and Saturday's hour go to learning. After that: UPSC Key daily, and Saturdays catch up the skipped months.</div>
        <button class="btn btn-primary btn-sm">Save current affairs</button></form></div>
    <div class="card"><div class="card-title" style="margin-bottom:10px">Plan structure</div>
      <form data-form="settings"><div class="form-grid">
        <div class="form-group"><label class="form-label">Foundation starts</label><input class="form-input" name="startDate" type="date" value="${esc(s.startDate)}"></div>
        <div class="form-group"><label class="form-label">Phase 1 ends</label><input class="form-input" name="phase1End" type="date" value="${esc(s.phase1End)}"></div>
        <div class="form-group"><label class="form-label">Mains-ready gate</label><input class="form-input" name="mainsGateDate" type="date" value="${esc(s.mainsGateDate)}"></div>
        <div class="form-group"><label class="form-label">50:50 split from</label><input class="form-input" name="splitSwitchDate" type="date" value="${esc(s.splitSwitchDate)}"></div>
        <div class="form-group"><label class="form-label">Free days before Prelims</label><input class="form-input" name="lockDays" type="number" min="14" max="90" value="${s.lockDays}"></div>
        <div class="form-group"><label class="form-label">Cutoff before lock (days)</label><input class="form-input" name="cutoffDays" type="number" min="0" max="90" value="${s.cutoffDays}"></div>
        <div class="form-group"><label class="form-label">Backlog guard (days late)</label><input class="form-input" name="guardDays" type="number" min="1" max="30" value="${s.guardDays}"></div>
      </div><button class="btn btn-primary btn-sm" style="margin-top:10px">Save structure</button></form></div>
    <div class="grid-2">
      <div class="card"><div class="card-title" style="margin-bottom:10px">Notifications (ntfy)</div>
        <form data-form="ntfy"><label class="check"><input type="checkbox" name="enabled"${s.ntfy.enabled ? ' checked' : ''}> Enabled</label>
          <div class="form-grid"><div class="form-group"><label class="form-label">Topic</label><input class="form-input" name="topic" value="${esc(s.ntfy.topic)}"></div>
            <div class="form-group"><label class="form-label">Server</label><input class="form-input" name="server" value="${esc(s.ntfy.server)}"></div></div>
          <div class="row" style="margin-top:10px"><button class="btn btn-primary btn-sm">Save</button><button type="button" class="btn btn-sm" data-action="ntfy-test">Send test</button></div></form></div>
      <div class="card"><div class="card-title" style="margin-bottom:10px">Theme</div>
        <div class="row">${THEMES.map(([id, name, sw]) => `<button class="btn btn-sm${id === theme ? ' btn-primary' : ''}" data-action="theme" data-id="${id}"><span class="dot" style="background:${sw[1]}"></span> ${name}</button>`).join('')}</div></div>
    </div>
    <div class="card"><div class="card-title" style="margin-bottom:10px">Data</div>
      <div class="row"><a class="btn btn-sm" href="/api/export">Download backup</a>
        <label class="btn btn-sm">Import backup<input type="file" accept=".json" id="import-file" class="hidden"></label>
        <button class="btn btn-sm btn-danger" data-action="fresh-start">Fresh start (clear progress)</button></div>
      <div class="muted small" style="margin-top:8px">GitHub sync: ${r.githubSync ? 'on — progress survives redeploys' : 'off (local file only)'} · Login: ${r.loginConfigured ? 'configured from environment' : 'NOT configured'}</div></div>`;
  $('#import-file').addEventListener('change', async e => {
    const file = e.target.files[0];
    if (!file) return;
    try {
      const data = JSON.parse(await file.text());
      if (!confirm('Replace all tracker data with this backup?')) return;
      await act(api('/api/import', 'POST', data), 'Backup imported');
      refresh();
    } catch (err) { toast('Not a valid JSON backup', 'warning'); }
  });
};

// ── Uploads ─────────────────────────────────────────────────────────────────
RENDER.htmlpages = async () => {
  let files = [];
  try { files = await api('/api/uploads'); } catch (e) { toast(e.message, 'warning'); }
  $('#uploads-body').innerHTML = files.map(f => `<div class="item"><div class="item-main"><div class="item-title"><a href="${esc(f.url)}" target="_blank" rel="noopener">${esc(f.name)}</a></div>
    <div class="item-sub">${(f.size / 1024).toFixed(0)} KB · ${esc(f.uploaded)}</div></div><div class="item-actions"><button class="btn btn-sm btn-danger" data-action="delete-upload" data-id="${esc(f.name)}">Delete</button></div></div>`).join('') || '<div class="muted">No pages uploaded.</div>';
};
$('#upload-btn').addEventListener('click', async () => {
  const input = $('#upload-input');
  if (!input.files.length) { toast('Choose HTML files first', 'warning'); return; }
  const form = new FormData();
  [...input.files].forEach(f => form.append('files', f));
  const response = await fetch('/api/uploads', { method: 'POST', body: form });
  const result = await response.json().catch(() => ({}));
  if (response.ok) { toast(`Uploaded ${result.files.length} file(s)`); input.value = ''; refresh(); } else toast(result.error || 'Upload failed', 'warning');
});

// ── Guide (renders USER_GUIDE.md and docs/STRATEGY_2028.md) ────────────────
function slug(text) { return text.toLowerCase().replace(/<[^>]+>/g, '').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, ''); }
function mdInline(text) {
  return esc(text)
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>')
    .replace(/(^|[\s(])\*([^*\s][^*]*?)\*(?=[\s).,;:!?]|$)/g, '$1<i>$2</i>')
    .replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (m, label, url) => /^https?:\/\//.test(url)
      ? `<a href="${url}" target="_blank" rel="noopener">${label}</a>` : `<span class="doc-ref">${label}</span>`)
    .replace(/(^|[\s(])(https?:\/\/[^\s<)]+)/g, '$1<a href="$2" target="_blank" rel="noopener">$2</a>');
}
function mdRender(source) {
  const lines = source.replace(/\r/g, '').split('\n');
  const toc = [];
  let html = '', para = [], open = false, i = 0;
  const flush = () => { if (para.length) { html += `<p>${mdInline(para.join(' '))}</p>`; para = []; } };
  const section = id => { html += `${open ? '</section>' : ''}<section class="doc-sec" id="doc-${id}">`; open = true; };
  const isList = line => /^\s*([-*]|\d+\.)\s+/.test(line);
  while (i < lines.length) {
    const line = lines[i];
    if (/^```/.test(line)) {
      flush();
      const code = [];
      i++;
      while (i < lines.length && !/^```/.test(lines[i])) code.push(lines[i++]);
      i++;
      html += `<pre><code>${esc(code.join('\n'))}</code></pre>`;
      continue;
    }
    const heading = line.match(/^(#{1,4})\s+(.*)$/);
    if (heading) {
      flush();
      const level = heading[1].length, text = heading[2], id = slug(text);
      if (level <= 2) { section(id); if (level === 2) toc.push({ id, text }); }
      html += `<h${level} id="h-${id}">${mdInline(text)}</h${level}>`;
      i++;
      continue;
    }
    if (/^\s*---+\s*$/.test(line)) { flush(); html += '<hr>'; i++; continue; }
    if (/^\s*\|/.test(line) && i + 1 < lines.length && /^\s*\|[\s:|-]+\|\s*$/.test(lines[i + 1])) {
      flush();
      const cells = row => row.trim().replace(/^\||\|$/g, '').split('|').map(c => c.trim());
      const head = cells(line);
      i += 2;
      const rows = [];
      while (i < lines.length && /^\s*\|/.test(lines[i])) rows.push(cells(lines[i++]));
      html += `<div class="table-wrap"><table><thead><tr>${head.map(h => `<th>${mdInline(h)}</th>`).join('')}</tr></thead><tbody>${rows.map(r => `<tr>${r.map(c => `<td>${mdInline(c)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
      continue;
    }
    if (/^>\s?/.test(line)) {
      flush();
      const quote = [];
      while (i < lines.length && /^>\s?/.test(lines[i])) quote.push(lines[i++].replace(/^>\s?/, ''));
      html += `<blockquote>${mdInline(quote.join(' '))}</blockquote>`;
      continue;
    }
    if (isList(line)) {
      flush();
      const items = [];
      while (i < lines.length && (isList(lines[i]) || (/^\s{2,}\S/.test(lines[i]) && items.length))) {
        const m = lines[i].match(/^(\s*)([-*]|\d+\.)\s+(.*)$/);
        if (m) items.push({ indent: m[1].length, ordered: /\d/.test(m[2]), text: m[3] });
        else items[items.length - 1].text += ' ' + lines[i].trim();
        i++;
      }
      let out = '';
      const stack = [];
      items.forEach(item => {
        while (stack.length && item.indent < stack[stack.length - 1].indent) out += `</li></${stack.pop().tag}>`;
        const top = stack[stack.length - 1];
        if (!top || item.indent > top.indent) { const tag = item.ordered ? 'ol' : 'ul'; stack.push({ indent: item.indent, tag }); out += `<${tag}>`; }
        else out += '</li>';
        out += `<li>${mdInline(item.text)}`;
      });
      while (stack.length) out += `</li></${stack.pop().tag}>`;
      html += out;
      continue;
    }
    if (!line.trim()) { flush(); i++; continue; }
    para.push(line.trim());
    i++;
  }
  flush();
  if (open) html += '</section>';
  return { html, toc };
}
let docName = 'guide';
const docCache = {};
RENDER.help = async () => {
  let doc = docCache[docName];
  if (!doc) {
    try { doc = docCache[docName] = await api(`/api/docs/${docName}`); } catch (e) { $('#doc-body').innerHTML = esc(e.message); return; }
  }
  $('#doc-tabs').innerHTML = Object.entries(doc.documents).filter(([key]) => key !== 'cheatsheets').map(([key, title]) =>
    `<button type="button" class="btn btn-sm${key === docName ? ' active' : ''}" data-action="doc-tab" data-id="${key}">${esc(title)}</button>`).join('');
  const { html, toc } = mdRender(doc.markdown);
  $('#doc-body').innerHTML = html + '<div id="doc-empty" class="muted hidden">No section matches.</div>';
  $('#doc-toc').innerHTML = `<div class="card-title" style="margin-bottom:8px">Contents</div>` +
    toc.map(t => `<a href="#doc-${t.id}" data-action="doc-jump" data-id="${t.id}">${mdInline(t.text)}</a>`).join('');
  $('#doc-search').value = '';
};
// Cheat sheets: a static page (docs/CHEAT_SHEETS.md) with its own contents and search.
let cheatDoc = null;
RENDER.cheats = async () => {
  if (!cheatDoc) {
    try { cheatDoc = await api('/api/docs/cheatsheets'); } catch (e) { $('#cheat-body').innerHTML = esc(e.message); return; }
  }
  const { html, toc } = mdRender(cheatDoc.markdown);
  $('#cheat-body').innerHTML = html.replace(/id="doc-/g, 'id="cheat-') + '<div id="cheat-empty" class="muted hidden">No section matches.</div>';
  $('#cheat-toc').innerHTML = `<div class="card-title" style="margin-bottom:8px">Contents</div>` +
    toc.map(t => `<a href="#cheat-${t.id}" data-action="cheat-jump" data-id="${t.id}">${mdInline(t.text)}</a>`).join('');
  $('#cheat-search').value = '';
};
$('#cheat-search').addEventListener('input', event => {
  const q = event.target.value.trim().toLowerCase();
  let shown = 0;
  $$('#cheat-body .doc-sec').forEach(sec => {
    const hit = !q || sec.textContent.toLowerCase().includes(q);
    sec.classList.toggle('hidden', !hit);
    if (hit) shown++;
  });
  $$('#cheat-toc a').forEach(a => a.classList.toggle('hidden', !!q && !!$(`#cheat-${a.dataset.id}`)?.classList.contains('hidden')));
  const empty = $('#cheat-empty');
  if (empty) empty.classList.toggle('hidden', shown > 0);
});
$('#doc-search').addEventListener('input', event => {
  const q = event.target.value.trim().toLowerCase();
  let shown = 0;
  $$('#doc-body .doc-sec').forEach(sec => {
    const hit = !q || sec.textContent.toLowerCase().includes(q);
    sec.classList.toggle('hidden', !hit);
    if (hit) shown++;
  });
  $$('#doc-toc a').forEach(a => a.classList.toggle('hidden', !!q && !!$(`#doc-${a.dataset.id}`)?.classList.contains('hidden')));
  const empty = $('#doc-empty');
  if (empty) empty.classList.toggle('hidden', shown > 0);
});

// ── Action handlers ─────────────────────────────────────────────────────────
const ACTIONS = {
  close: () => closeModal(),
  'doc-tab': el => { docName = el.dataset.id; RENDER.help(); window.scrollTo(0, 0); },
  'cheat-jump': el => { const target = $(`#cheat-${el.dataset.id}`); if (target) target.scrollIntoView({ behavior: 'smooth', block: 'start' }); },
  'doc-jump': el => { const target = $(`#doc-${el.dataset.id}`); if (target) target.scrollIntoView({ behavior: 'smooth', block: 'start' }); },
  'toggle-subject': el => { expanded.has(el.dataset.id) ? expanded.delete(el.dataset.id) : expanded.add(el.dataset.id); try { localStorage.setItem('upsc-expanded', JSON.stringify([...expanded])); } catch (e) { /* ignore */ } drawSubjects(); },
  detail: el => openTopic(el.dataset.id),
  'mains-import': () => openMainsImport(),
  'open-topic': el => openTopic(el.dataset.id),
  'remove-related': async el => { if (await act(api(`/api/topics/${encodeURIComponent(el.dataset.id)}`, 'PUT', { removeRelated: el.dataset.other }), 'Link removed')) openTopic(el.dataset.id); },
  'go-links': () => { closeModal(); showPage('links'); },
  'links-subject': el => { linksSubject = el.dataset.id || null; linksPair = null; RENDER.links(); },
  'links-pair': el => { linksPair = el.dataset.id || null; RENDER.links(); },
  'links-clear': () => { linksQuery = ''; RENDER.links(); },
  'ca-exam': el => { caExam = el.dataset.id; RENDER.catrends(); },
  'pyq-subject': el => { pyqSubject = el.dataset.id; pyqOpen = null; RENDER.pyq(); },
  'pyq-sort': el => { pyqSort = el.dataset.id; try { localStorage.setItem('upsc-pyq-sort', pyqSort); } catch (e) { /* ignore */ } RENDER.pyq(); },
  'pyq-topic': el => { pyqOpen = pyqOpen === el.dataset.id ? null : el.dataset.id; RENDER.pyq(); },
  start: async el => { if (await act(api(`/api/topics/${encodeURIComponent(el.dataset.id)}/start`, 'POST'), 'Timer running')) { closeModal(); refresh(); } },
  pause: async el => {
    const r = await act(api(`/api/topics/${encodeURIComponent(el.dataset.id)}/pause`, 'POST'));
    if (!r) return;
    if (r.sessionHours > 5) toast(`Long session logged (${fmtHours(r.sessionHours)}). Forgot to pause? Fix it in the topic's Learning log.`, 'warning');
    else toast('Paused — time saved');
    closeModal(); refresh();
  },
  'delete-log': async el => { if (confirm('Delete this learning entry?') && await act(api(`/api/study-logs/${encodeURIComponent(el.dataset.log)}`, 'DELETE'), 'Entry deleted')) { openTopic(el.dataset.id); refresh(); } },
  finish: async el => {
    const t = await api(`/api/topics/${encodeURIComponent(el.dataset.id)}`).catch(e => { toast(e.message, 'warning'); });
    if (!t) return;
    openModal(`<div class="modal-title">Finish learning</div><div class="muted small" style="margin-bottom:10px">${esc(t.name)} · ${fmtHours(t.hours)} logged</div>
      <div class="small" style="margin-bottom:12px">Finish when you have read the topic and its <b>OneNote page is ready</b>. From tomorrow you revise from that page, not the book.</div>
      <form data-form="finish" data-id="${esc(t.id)}">
        <div class="form-group"><label class="form-label">Blurt %</label>
          <input class="form-input" name="blurtPct" type="number" min="0" max="100" required placeholder="e.g. 60">
          <div class="muted small" style="margin-top:4px">Before writing your notes, you closed the book and wrote what you remembered. Roughly what share of the key points did you get? 6 of 10 = 60.</div></div>
        <label class="check" style="margin-top:12px"><input type="checkbox" name="notesWritten"><span><b>My OneNote page for this topic is written</b> — after the blurt, in my own words, under clear headings (the headings become your recall prompts)</span></label>
        ${t.mainsRelevant ? '<div class="muted small">The Mains part of your notes grows later: at R1 (Mains PYQs), R7 (after your first answer, with the Mains check) and R15 (current affairs).</div>' : ''}
        <div class="form-group" style="margin-top:12px"><label class="form-label">Extra hours (optional)</label>
          <input class="form-input" name="hours" type="number" step="0.25" min="0">
          <div class="muted small" style="margin-top:4px">Only study done without the stopwatch running. Leave empty otherwise.</div></div>
        <div class="muted small">R1 (first revision) will be due tomorrow.</div>
        <div class="modal-actions"><button type="button" class="btn" data-action="close">Cancel</button><button class="btn btn-success">Finish</button></div></form>`);
  },
  park: el => openModal(`<div class="modal-title">Park topic</div><form data-form="park" data-id="${esc(el.dataset.id)}">
    <div class="form-group"><label class="form-label">Why? (shown on the dashboard)</label><input class="form-input" name="reason" required maxlength="300" placeholder="e.g. waiting for the book"></div>
    <div class="modal-actions"><button type="button" class="btn" data-action="close">Cancel</button><button class="btn btn-primary">Park</button></div></form>`),
  'log-hours': el => openModal(`<div class="modal-title">Log learning hours</div><form data-form="log" data-id="${esc(el.dataset.id)}"><div class="form-grid">
    <div class="form-group"><label class="form-label">Hours</label><input class="form-input" name="hours" type="number" step="0.25" min="0.05" max="16" required></div>
    <div class="form-group"><label class="form-label">Date</label><input class="form-input" name="date" type="date" value="${localISO()}"></div></div>
    <div class="muted small">Only for study not timed with the stopwatch.</div>
    <div class="modal-actions"><button type="button" class="btn" data-action="close">Cancel</button><button class="btn btn-primary">Log</button></div></form>`),
  retrieval: el => openRetrieval(el.dataset.id, el.dataset.minutes),
  'log-practice': el => openPractice(el.dataset.id),
  'mains-check': el => openMainsCheck(el.dataset.id),
  'rev-timer-toggle': el => toggleRevisionTimer(el.dataset.id),
  'rev-timer-reset': el => { if (confirm('Reset this revision timer to 0:00?')) { revisionTimers[el.dataset.id] = { start: Date.now(), acc: 0 }; saveRevisionTimers(); syncRevisionTimerButtons(el.dataset.id); } },
  'delete-practice': async el => { if (confirm('Delete this practice entry?') && await act(api(`/api/topics/${encodeURIComponent(el.dataset.id)}/practice/${encodeURIComponent(el.dataset.entry)}`, 'DELETE'), 'Entry deleted')) { openTopic(el.dataset.id); refresh(); } },
  'undo-retrieval': async el => { if (confirm('Undo the last retrieval for this topic?') && await act(api(`/api/topics/${encodeURIComponent(el.dataset.id)}/retrieval/last`, 'DELETE'), 'Undone')) { openTopic(el.dataset.id); refresh(); } },
  'reset-topic': async el => { if (confirm('Reset this topic to not started? Its logs, retrievals and repairs are removed.') && await act(api(`/api/topics/${encodeURIComponent(el.dataset.id)}/reset`, 'POST'), 'Topic reset')) { closeModal(); refresh(); } },
  'delete-topic': async el => { if (confirm('Delete this topic permanently?') && await act(api(`/api/topics/${encodeURIComponent(el.dataset.id)}`, 'DELETE'), 'Topic deleted')) { closeModal(); refresh(); } },
  'remove-link': async el => { if (await act(api(`/api/topics/${encodeURIComponent(el.dataset.id)}`, 'PUT', { removeLink: el.dataset.link }))) openTopic(el.dataset.id); },
  'repair-done': async el => { if (await act(api(`/api/repairs/${encodeURIComponent(el.dataset.id)}/done`, 'POST', {}), 'Repair done')) { if (el.dataset.topic) openTopic(el.dataset.topic); refresh(); } },
  'delete-repair': async el => { if (confirm('Delete this repair?') && await act(api(`/api/repairs/${encodeURIComponent(el.dataset.id)}`, 'DELETE'))) refresh(); },
  consolidation: el => {
    openModal(`<div class="modal-title">${esc(el.dataset.title)}</div>
      <div class="muted small" style="margin-bottom:8px">Record what you got (optional). A weak result adds a fix-it task for the subject.</div>
      <form data-form="consolidation" data-key="${esc(el.dataset.key)}">${practiceFields({ mainsRelevant: true }, 'both')}
      <div class="form-group" style="margin-top:8px"><label class="form-label">Minutes spent</label><input class="form-input" name="minutes" type="number" min="0" max="600" value="${esc(el.dataset.minutes || '')}"></div>
      <div class="modal-actions"><button type="button" class="btn" data-action="close">Cancel</button><button class="btn btn-primary">Mark done</button></div></form>`);
  },
  'add-repair': async el => {
    if (!topicIndex.length) await loadTopicIndex().catch(() => {});
    const preset = el.dataset.id ? topicIndex.find(t => t.id === el.dataset.id)?.label || '' : '';
    openModal(`<div class="modal-title">New repair</div>${topicOptions()}<form data-form="repair" data-return="${esc(el.dataset.id || '')}">
      <div class="form-group"><label class="form-label">Topic</label><input class="form-input" name="topic" list="topic-list" value="${esc(preset)}"></div>
      <div class="form-group"><label class="form-label">Category</label><select class="form-input" name="category">${['concept', 'memory', 'misreading', 'structure'].map(c => `<option>${c}</option>`).join('')}</select></div>
      <div class="form-group"><label class="form-label">What to fix</label><input class="form-input" name="note" maxlength="300"></div>
      <div class="modal-actions"><button type="button" class="btn" data-action="close">Cancel</button><button class="btn btn-primary">Create (due in 2 days)</button></div></form>`);
  },
  'add-err': () => $('[data-err-list]').insertAdjacentHTML('beforeend', errorRow()),
  'remove-err': el => el.closest('.err-row').remove(),
  'delete-consolidation': async el => { if (confirm('Delete this layer review / subject test? It will show as due again.') && await act(api(`/api/consolidations/${encodeURIComponent(el.dataset.id)}`, 'DELETE'), 'Deleted')) refresh(); },
  'delete-test': async el => { if (confirm('Delete this test and its repairs?') && await act(api(`/api/tests/${encodeURIComponent(el.dataset.id)}`, 'DELETE'), 'Deleted')) refresh(); },
  'ca-tag': () => { const id = topicIdFromLabel($('#ca-tag').value); if (!id) { toast('Pick a topic from the list', 'warning'); return; } if (!caTags.includes(id)) caTags.push(id); $('#ca-tag').value = ''; drawCaTags(); },
  'inbox-add': async el => {
    const body = el.dataset.topic ? { topicIds: [el.dataset.topic] } : {};
    if (await act(api(`/api/ca/inbox/${encodeURIComponent(el.dataset.id)}/add`, 'POST', body), 'Added as a CA link')) {
      if (el.dataset.topic) openTopic(el.dataset.topic);
      refresh();
    }
  },
  'inbox-dismiss': async el => {
    if (await act(api(`/api/ca/inbox/${encodeURIComponent(el.dataset.id)}/dismiss`, 'POST'), 'Dismissed')) {
      const topicId = el.closest('.modal-box, #modal-box') ? $('form[data-form=topic-ca]')?.dataset.id : null;
      if (topicId) openTopic(topicId);
      refresh();
    }
  },
  'inbox-restore': async el => { if (await act(api(`/api/ca/inbox/${encodeURIComponent(el.dataset.id)}/restore`, 'POST'), 'Back in the inbox')) refresh(); },
  'inbox-edit': el => {
    const edit = { id: el.dataset.id, url: el.dataset.url, date: el.dataset.date, title: el.dataset.title, topics: el.dataset.topics };
    if (currentPage === 'ca' && !$('#modal').classList.contains('show')) { fillCaForm(edit); return; }
    pendingInboxEdit = edit;
    closeModal();
    showPage('ca');
  },
  'ca-untag': el => { caTags = caTags.filter(id => id !== el.dataset.id); drawCaTags(); },
  'ca-month': async el => { if (await act(api(`/api/ca/months/${encodeURIComponent(el.dataset.id)}/toggle`, 'POST'), r => r.done ? 'Month ticked' : 'Month unticked')) refresh(); },
  'ca-read': async el => {
    const read = el.dataset.read === '1';
    if (!await act(api(`/api/ca/${encodeURIComponent(el.dataset.id)}/read`, 'POST', { read }), read ? 'Ticked read' : 'Marked unread')) return;
    markCaButton(el, read);
  },
  'delete-ca': async el => { if (await act(api(`/api/ca/${encodeURIComponent(el.dataset.id)}`, 'DELETE'))) refresh(); },
  'cal-day': el => showCalDay(el.dataset.date),
  'toggle-off': async el => { await act(api('/api/offdays/toggle', 'POST', { date: el.dataset.date }), r => r.off ? 'Off day — plan reflowed' : 'Off day removed'); RENDER.calendar(); },
  'move-subject': async el => { if (await act(api(`/api/subjects/${encodeURIComponent(el.dataset.id)}/move`, 'POST', { direction: el.dataset.dir }))) refresh(); },
  'delete-subject': async el => { if (prompt('Type DELETE to remove this subject and all its progress') === 'DELETE' && await act(api(`/api/subjects/${encodeURIComponent(el.dataset.id)}`, 'DELETE'), 'Subject deleted')) refresh(); },
  'add-topics': el => openModal(`<div class="modal-title">Add topics</div><form data-form="add-topics" data-id="${esc(el.dataset.id)}">
    <div class="form-group"><label class="form-label">One topic per line, in study order</label><textarea class="form-input" name="names" rows="8" required></textarea></div>
    <div class="form-group"><label class="form-label">Exam</label><select class="form-input" name="examType"><option value="both">Prelims + Mains</option><option value="prelims">Prelims only</option><option value="mains">Mains only</option></select></div>
    <div class="modal-actions"><button type="button" class="btn" data-action="close">Cancel</button><button class="btn btn-primary">Add</button></div></form>`),
  'add-subject': () => subjectForm(null),
  'edit-subject': el => subjectForm(subjectsCache.subjects.find(s => s.id === el.dataset.id)),
  theme: el => { document.documentElement.setAttribute('data-theme', el.dataset.id); try { localStorage.setItem('upsc-theme', el.dataset.id); } catch (e) { /* ignore */ } RENDER.settings(); },
  'ntfy-test': () => act(api('/api/ntfy/test', 'POST', {}), 'Test notification sent'),
  'fresh-start': async () => {
    const answer = prompt('This clears ALL progress (logs, retrievals, tests, notes) but keeps subjects and topics.\nDownload a backup first. Type FRESH START to confirm.');
    if (answer && await act(api('/api/fresh-start', 'POST', { confirm: answer }), 'Fresh start done')) refresh();
  },
  'delete-upload': async el => { if (confirm('Delete this page?') && await act(api(`/api/uploads/${encodeURIComponent(el.dataset.id)}`, 'DELETE'))) refresh(); },
};

function subjectForm(s) {
  const v = s || { name: '', stream: 'gs', budgetHours: '', paper: '', targetDate: '', mainsGate: true, color: '#d4af37', resources: [] };
  const resources = (v.resources || []).map(r => `${r.tier}: ${r.title}${r.scope ? ' — ' + r.scope : ''}`).join('\n');
  openModal(`<div class="modal-title">${s ? 'Edit subject' : 'Add subject'}</div><form data-form="subject" data-id="${esc(s ? s.id : '')}">
    <div class="form-grid">
      <div class="form-group"><label class="form-label">Name</label><input class="form-input" name="name" value="${esc(v.name)}" required></div>
      <div class="form-group"><label class="form-label">Stream</label><select class="form-input" name="stream"><option value="gs"${v.stream === 'gs' ? ' selected' : ''}>GS Core</option><option value="s2"${v.stream === 's2' ? ' selected' : ''}>Stream 2</option></select></div>
      <div class="form-group"><label class="form-label">Budget (hours)</label><input class="form-input" name="budgetHours" type="number" min="1" value="${esc(v.budgetHours)}" placeholder="topics × 3"></div>
      <div class="form-group"><label class="form-label">Mains paper</label><select class="form-input" name="paper"><option value="">—</option>${['GS1', 'GS2', 'GS3', 'GS4', 'OPT1', 'OPT2', 'ESSAY', 'PRELIMS', 'CSAT', 'LANG'].map(p => `<option value="${p}"${v.paper === p ? ' selected' : ''}>${PAPER[p]}</option>`).join('')}</select></div>
      <div class="form-group"><label class="form-label">Target first pass</label><input class="form-input" name="targetDate" type="date" value="${esc(v.targetDate || '')}"></div>
      <div class="form-group"><label class="form-label">Colour</label><input class="form-input" name="color" type="color" value="${esc(v.color || '#d4af37')}"></div>
    </div>
    <label class="check"><input type="checkbox" name="mainsGate"${v.mainsGate ? ' checked' : ''}> Must be done by the Mains-ready gate</label>
    <div class="form-group"><label class="form-label">Bounded sources (one per line — "tier: title — scope"; tiers foundation / spine / depth)</label><textarea class="form-input" name="resources" rows="3">${esc(resources)}</textarea></div>
    ${s ? '' : `<div class="form-group"><label class="form-label">Topics (one per line, in study order)</label><textarea class="form-input" name="topics" rows="6"></textarea></div>
      <div class="form-group"><label class="form-label">Exam</label><select class="form-input" name="examType"><option value="both">Prelims + Mains</option><option value="prelims">Prelims only</option><option value="mains">Mains only</option></select></div>`}
    <div class="modal-actions"><button type="button" class="btn" data-action="close">Cancel</button><button class="btn btn-primary">Save</button></div></form>`);
}

function parseResources(text) {
  return text.split('\n').map(line => line.trim()).filter(Boolean).map(line => {
    const match = line.match(/^(foundation|spine|depth)\s*:\s*(.*)$/i);
    const rest = match ? match[2] : line;
    const [title, ...scope] = rest.split(' — ');
    return { tier: match ? match[1].toLowerCase() : 'spine', title: title.trim(), scope: scope.join(' — ').trim() };
  });
}

const FORMS = {
  'add-related': async (form, f) => {
    const other = topicIdFromLabel(f.topic || '');
    if (!other) { toast('Pick a topic from the list', 'warning'); return; }
    if (await act(api(`/api/topics/${encodeURIComponent(form.dataset.id)}`, 'PUT', { addRelated: other }), 'Linked')) openTopic(form.dataset.id);
  },
  'links-search': (form, f) => { linksQuery = (f.q || '').trim(); RENDER.links(); },
  retrieval: async (form, f) => {
    const payload = { minutes: f.minutes || revisionElapsedMinutes(form.dataset.id), ...practicePayload(f) };
    if ($('[name^="mc-"]', form)) payload.mainsCheck = Object.keys(f).filter(k => k.startsWith('mc-') && f[k]).map(k => k.slice(3));
    const result = await act(api(`/api/topics/${encodeURIComponent(form.dataset.id)}/retrieval`, 'POST', payload));
    if (!result) return;
    const message = result.outcome === 'reset' ? `Weak result — this topic comes back in 3 days, and a fix-it task was added` :
      `${result.stage} saved. Next ${result.next.stage} on ${fmtDate(result.next.due)}${result.outcome === 'extended' ? ' — strong result, gap extended' : result.outcome === 'shortened' ? ' — shaky result, comes back sooner' : ''}`;
    toast(message, result.outcome === 'reset' ? 'warning' : 'success');
    delete revisionTimers[form.dataset.id]; saveRevisionTimers();
    if (result.mainsReady) toast('Mains-ready ✓ — this topic passed the Mains check');
    (result.repairs || []).filter(note => !note.startsWith('Score ')).forEach(note => toast(note, 'warning'));
    closeModal(); refresh();
  },
  consolidation: async (form, f) => {
    const payload = { key: form.dataset.key, minutes: f.minutes || 0, ...practicePayload(f) };
    if (payload.mains) delete payload.mains.card;
    const result = await act(api('/api/consolidations', 'POST', payload));
    if (!result) return;
    toast(result.repairCreated ? 'Saved. Weak result, so a fix-it task was added' : 'Saved', result.repairCreated ? 'warning' : 'success');
    closeModal(); refresh();
  },
  'review-results': async (form, f) => {
    const rows = $$('[data-result-row]', form).map(row => {
      const id = row.dataset.resultRow, v = k => f[`${k}-${id}`];
      const out = { topicId: id };
      if (v('pa') !== '' && v('pa') !== undefined) out.prelims = { attempted: v('pa'), correct: v('pc') || 0, wrong: v('pw') || 0 };
      if (v('mm') !== '' && v('mm') !== undefined) out.mains = { marks: v('mm'), maxMarks: v('mx') || 10, question: form.dataset.label };
      return out;
    }).filter(r => r.prelims || r.mains);
    if (!rows.length) { toast('Enter at least one topic result', 'warning'); return; }
    const result = await act(api('/api/reviews/results', 'POST', { date: form.dataset.date, label: form.dataset.label, results: rows }));
    if (!result) return;
    toast(`Saved ${result.results.length} topic(s) · ${result.counted} counted as their due revision`, 'success');
    result.results.flatMap(r => r.repairs || []).filter(note => !note.startsWith('Score ')).forEach(note => toast(note, 'warning'));
    refresh();
  },
  'mains-check': async (form, f) => {
    const ticked = $$('[name^="mc-"]', form).filter(b => b.checked).map(b => b.name.slice(3));
    const result = await act(api(`/api/topics/${encodeURIComponent(form.dataset.id)}/mains-check`, 'POST', { mainsCheck: ticked }));
    if (!result) return;
    toast(result.mainsReady ? 'Mains-ready ✓ — the Mains task is closed' : `Mains check ${result.ticked}/${result.total} — the rest stays as a task`, result.mainsReady ? 'success' : 'warning');
    closeModal(); refresh();
  },
  'mains-parse': async (form, f) => {
    const texts = splitEvaluations(f.evaluation);
    if (!texts.length) { toast('Paste the tracker JSON from the evaluator', 'warning'); return; }
    if (!topicIndex.length) { try { await loadTopicIndex(); } catch (e) { /* ignore */ } }
    if (texts.length > 1) return previewManyEvaluations(texts);
    let r;
    try { r = await api('/api/mains/parse', 'POST', { evaluation: texts[0] }); } catch (e) { toast(e.message, 'warning'); return; }
    mainsEval = texts[0];
    const e = r.entry, picks = r.suggestions, tagged = taggedTopic(r);
    const date = validISO(r.hints.date) || localISO();
    const preview = { ...e, percent: 100 * e.marks / e.maxMarks, paperName: e.card.paper || r.hints.paper || '', topicName: '', topicId: '', date, card: e.card };
    $('#mains-preview').innerHTML = `<div class="card-title" style="margin:12px 0 6px">Score card</div>${scoreCard(preview, r.rubricKeys, { noTopic: true })}
      <form data-form="mains-save" style="margin-top:10px">
        <div class="form-group"><label class="form-label">Topic${tagged ? ' <span class="muted small">(tagged by the evaluator)</span>' : r.hints.topic ? ` <span class="muted small">(evaluator said "${esc(r.hints.topic)}")</span>` : ''}</label>
          ${picks.length ? `<select class="form-input" name="topicId">${picks.map(t => `<option value="${esc(t.topicId)}">${esc(t.subjectName)} · ${esc(t.name)}</option>`).join('')}<option value="">Another topic…</option></select>` : '<input type="hidden" name="topicId" value="">'}
          <input class="form-input" name="topicLabel" list="topic-list" placeholder="${picks.length ? 'Or type another topic' : 'Type the topic'}" style="margin-top:6px">${topicOptions()}</div>
        <div class="form-grid"><div class="form-group"><label class="form-label">Date written</label><input class="form-input" name="date" type="date" value="${date}"></div>
          <div class="form-group"><label class="form-label">Minutes (optional)</label><input class="form-input" name="minutes" type="number" min="0" max="600"></div></div>
        <div class="form-group"><label class="form-label">Link to the PDF report${e.card.reportUrl ? ' <span class="muted small">(from the evaluator)</span>' : ' (optional)'}</label><input class="form-input" name="reportUrl" value="${esc(e.card.reportUrl || '')}" placeholder="https://drive.google.com/..."></div>
        <div class="modal-actions"><button type="button" class="btn" data-action="close">Cancel</button><button class="btn btn-primary">Save score card</button></div></form>`;
  },
  'mains-save': async (form, f) => {
    const typed = f.topicLabel ? topicIdFromLabel(f.topicLabel) : null;
    if (f.topicLabel && !typed) { toast('Pick a topic from the list', 'warning'); return; }
    const topicId = typed || f.topicId;
    if (!topicId) { toast('Pick the topic this answer belongs to', 'warning'); return; }
    const result = await act(api('/api/mains/import', 'POST', { evaluation: mainsEval, topicId, date: f.date, minutes: f.minutes || 0, reportUrl: f.reportUrl }));
    if (!result) return;
    toast(`Score card saved · ${result.streak.current}-day streak${result.practice.mains ? ` · topic Mains ${result.practice.mains.recent}% (${result.practice.mains.band})` : ''}`);
    (result.repairs || []).forEach(note => toast(note, 'warning'));
    closeModal(); refresh();
  },
  'mains-save-all': async (form, f) => {
    const items = mainsEval || [];
    const missing = items.findIndex((_, i) => !f[`topicId${i}`]);
    if (missing >= 0) { toast(`Pick the topic for answer ${missing + 1}`, 'warning'); return; }
    let saved = 0, last = null;
    for (let i = 0; i < items.length; i++) {
      const result = await act(api('/api/mains/import', 'POST', { evaluation: items[i].text, topicId: f[`topicId${i}`], date: f[`date${i}`] || localISO(),
        minutes: items[i].minutes, reportUrl: items[i].reportUrl }));
      if (!result) break;
      saved++; last = result;
      (result.repairs || []).forEach(note => toast(note, 'warning'));
    }
    if (saved) toast(`${saved} score card${saved === 1 ? '' : 's'} saved${last ? ` · ${last.streak.current}-day streak` : ''}`);
    if (saved === items.length) closeModal();
    refresh();
  },
  practice: async (form, f) => {
    const payload = { date: f.date, minutes: f.minutes || 0, ...practicePayload(f) };
    const result = await act(api(`/api/topics/${encodeURIComponent(form.dataset.id)}/practice`, 'POST', payload));
    if (!result) return;
    const p = result.practice.prelims, m = result.practice.mains;
    toast(['Practice saved', p ? `prelims grip ${p.grip}% (${p.band})` : '', m ? `mains ${m.recent}% (${m.band})` : ''].filter(Boolean).join(' · '));
    (result.repairs || []).forEach(note => toast(note, 'warning'));
    closeModal(); refresh();
  },
  finish: async (form, f) => {
    const result = await act(api(`/api/topics/${encodeURIComponent(form.dataset.id)}/finish`, 'POST', f), 'Learned — R1 due tomorrow');
    if (result) { closeModal(); refresh(); }
  },
  park: async (form, f) => { if (await act(api(`/api/topics/${encodeURIComponent(form.dataset.id)}/park`, 'POST', f), 'Parked')) { closeModal(); refresh(); } },
  log: async (form, f) => { if (await act(api(`/api/topics/${encodeURIComponent(form.dataset.id)}/log`, 'POST', f), 'Logged')) { closeModal(); refresh(); } },
  'pyq-search': async (form, f) => {
    pyqQuery = f.q || '';
    let r;
    try { r = await api(`/api/pyq/search?q=${encodeURIComponent(pyqQuery)}&exam=${encodeURIComponent(f.exam || '')}${pyqSubject ? `&subject=${encodeURIComponent(pyqSubject)}` : ''}`); } catch (e) { toast(e.message, 'warning'); return; }
    $('#pyq-results').innerHTML = `<div class="muted small" style="margin:8px 0">${r.total} found${r.total > r.questions.length ? `, showing the newest ${r.questions.length}` : ''}</div>` + r.questions.map(q => pyqQuestion(q, { full: true })).join('');
  },
  'edit-topic': async (form, f) => { if (await act(api(`/api/topics/${encodeURIComponent(form.dataset.id)}`, 'PUT', f), 'Saved')) { openTopic(form.dataset.id); refresh(); } },
  'add-link': async (form, f) => { if (await act(api(`/api/topics/${encodeURIComponent(form.dataset.id)}`, 'PUT', { link: f }), 'Link added')) openTopic(form.dataset.id); },
  repair: async (form, f) => {
    const topicId = f.topic ? topicIdFromLabel(f.topic) : null;
    if (f.topic && !topicId) { toast('Pick a topic from the list', 'warning'); return; }
    if (await act(api('/api/repairs', 'POST', { topicId, category: f.category, note: f.note }), 'Repair created')) { closeModal(); refresh(); }
  },
  test: async (form, f) => {
    const errors = $$('.err-row', form).map(row => ({ category: $('[data-err=category]', row).value, topicId: topicIdFromLabel($('[data-err=topic]', row).value), note: $('[data-err=note]', row).value.trim() }))
      .filter(e => e.note || e.topicId);
    const payload = { ...f, errors };
    if (payload.answers === '') delete payload.answers;
    const result = await act(api('/api/tests', 'POST', payload), r => `Test saved${r.repairs ? ` · ${r.repairs} repair(s) due in 2 days` : ''}`);
    if (result) refresh();
  },
  ca: async (form, f) => {
    if (!caTags.length && !confirm('Save without tagging a topic? It will not show up at revision time.')) return;
    if (await act(api('/api/ca', 'POST', { date: f.date, text: f.text, url: f.url, topicIds: caTags, inboxId: f.inboxId || null }), 'Saved')) refresh();
  },
  'note-link': async (form, f) => {
    if (await act(api(`/api/topics/${encodeURIComponent(form.dataset.id)}`, 'PUT', { noteUrl: f.noteUrl }), f.noteUrl ? 'Note linked' : 'Link removed')) { openTopic(form.dataset.id); refresh(); }
  },
  'topic-ca': async (form, f) => {
    if (await act(api('/api/ca', 'POST', { url: f.url, text: f.text, topicIds: [form.dataset.id] }), 'Linked to this topic')) { openTopic(form.dataset.id); refresh(); }
  },
  'ca-settings': async (form, f) => {
    const gate = Object.keys(f).filter(k => k.startsWith('gate-') && f[k]).map(k => k.slice(5));
    if (await act(api('/api/settings', 'PUT', { caGateSubjects: gate, caCapDate: f.caCapDate, caMagazineHours: f.caMagazineHours, ieQuizzes: !!f.ieQuizzes, caAutoAdd: !!f.caAutoAdd }), 'Saved — the plan reflowed')) refresh();
  },
  'add-topics': async (form, f) => { if (await act(api(`/api/subjects/${encodeURIComponent(form.dataset.id)}/topics`, 'POST', f), r => `${r.added} topic(s) added`)) { closeModal(); refresh(); } },
  subject: async (form, f) => {
    const payload = { name: f.name, stream: f.stream, paper: f.paper, targetDate: f.targetDate, mainsGate: f.mainsGate, color: f.color, resources: parseResources(f.resources || '') };
    if (f.budgetHours !== '') payload.budgetHours = f.budgetHours;
    let ok;
    if (form.dataset.id) ok = await act(api(`/api/subjects/${encodeURIComponent(form.dataset.id)}`, 'PUT', payload), 'Subject saved');
    else ok = await act(api('/api/subjects', 'POST', { ...payload, topics: f.topics, examType: f.examType }), 'Subject added');
    if (ok) { closeModal(); refresh(); }
  },
  settings: async (form, f) => {
    const payload = {};
    for (const key of ['weekdayHours', 'weekendHours', 'sundayReservedHours', 'saturdayReservedHours', 'extraGsHours', 'extraGsFrom', 'dailyPracticeMinutes', 'dailyPracticeFrom', 'focusSubject', 'focusUntil', 'monthlyReviewHours', 'quarterlyReviewHours', 'reviewsFolderUrl', 'resetEvery', 'lockDays', 'cutoffDays', 'guardDays', 'startDate', 'phase1End', 'mainsGateDate', 'splitSwitchDate', 'paperALanguage']) if (key in f) payload[key] = f[key];
    if ('prelims' in f) { payload.examDates = { prelims: f.prelims, mains: f.mains }; payload.examDatesProvisional = f.examDatesProvisional; }
    if (await act(api('/api/settings', 'PUT', payload), 'Saved — the plan reflowed')) refresh();
  },
  ntfy: async (form, f) => { if (await act(api('/api/settings', 'PUT', { ntfy: f }), 'Saved')) refresh(); },
};

// ── Prelims: answer sheets, strengths and weaknesses ───────────────────────
// Each review paper comes with an answer key (every MCQ tagged to its topic and format). Tap the letter you
// marked for each question; the tracker scores it, counts each topic's result and builds the analysis below.
let prelimsGrid = null;      // the open answer sheet: { keyId, raw, title, date, questions, marked }
let prelimsOpenTopic = null;
const LETTERS_UI = ['a', 'b', 'c', 'd'];
const netColor = v => v >= 70 ? 'var(--green)' : v >= 50 ? 'var(--teal)' : v >= 35 ? 'var(--yellow)' : 'var(--red)';
function netBar(v) {
  const w = Math.max(0, Math.min(100, v));
  return `<div class="net-bar" title="Net ${v}% (UPSC marking: +2 right, −⅔ wrong)"><span style="width:${w}%;background:${netColor(v)}"></span></div>`;
}
function dimTable(rows, head) {
  if (!rows.length) return '<div class="muted small">No questions yet.</div>';
  return `<div class="table-wrap"><table class="history"><thead><tr><th>${esc(head)}</th><th>Qs</th><th>✓</th><th>✗</th><th>–</th><th style="min-width:110px">Net</th></tr></thead><tbody>
    ${rows.map(r => `<tr><td>${esc(r.label)}</td><td>${r.questions}</td><td>${r.correct}</td><td>${r.wrong}</td><td>${r.skipped}</td>
      <td><div class="row" style="gap:6px;flex-wrap:nowrap"><b style="color:${netColor(r.weighted)};min-width:44px">${r.weighted}%</b>${netBar(r.weighted)}</div></td></tr>`).join('')}</tbody></table></div>`;
}
function saveGridDraft() { if (prelimsGrid) try { localStorage.setItem('upsc-sheet-' + (prelimsGrid.keyId || 'paste'), JSON.stringify(prelimsGrid.marked)); } catch (e) { /* ignore */ } }
function loadGridDraft(id) { try { return JSON.parse(localStorage.getItem('upsc-sheet-' + (id || 'paste')) || '{}'); } catch (e) { return {}; } }
function clearGridDraft(id) { try { localStorage.removeItem('upsc-sheet-' + (id || 'paste')); } catch (e) { /* ignore */ } }
function gridCard() {
  const g = prelimsGrid;
  const done = g.questions.filter(q => g.marked[q.n]).length;
  let lastTopic = '';
  const rows = g.questions.map(q => {
    const topic = q.crossTopic ? 'Cross-topic: ' + q.topicNames.join(' ↔ ') : (q.topicNames[0] || 'Untagged');
    const label = q.strengthen ? 'Strengthen · ' + topic : topic;
    const headRow = label !== lastTopic ? `<div class="sheet-topic">${esc(label)}</div>` : '';
    lastTopic = label;
    const pick = g.marked[q.n] || '';
    return `${headRow}<div class="sheet-row"><span class="sheet-n">${q.n}</span><span class="sheet-fmt muted small">${esc(q.formatLabel)}${q.ca ? ' · CA' : ''}</span>
      <span class="sheet-bubbles">${LETTERS_UI.map(l => `<button type="button" class="bubble${pick === l ? ' on' : ''}" data-action="sheet-mark" data-n="${q.n}" data-id="${l}" aria-label="Question ${q.n}: ${l}">${l.toUpperCase()}</button>`).join('')}
      <button type="button" class="bubble skip${!pick ? ' on' : ''}" data-action="sheet-mark" data-n="${q.n}" data-id="" aria-label="Question ${q.n}: left blank">–</button></span></div>`;
  }).join('');
  const unknown = [...new Set(g.questions.flatMap(q => q.unknownTopics || []))];
  return `<div class="card" id="answer-sheet"><div class="spread"><div><div class="card-title">Answer sheet · ${esc(g.title)}${g.date ? ` · ${fmtDate(g.date)}` : ''}</div>
      <div class="muted small">Tap the letter you marked on your paper. Leave a question on – if you left it blank. Your taps are kept on this device until you save.</div></div>
      <button class="btn btn-sm" data-action="sheet-close">Close</button></div>
    ${unknown.length ? `<div class="small" style="color:var(--orange);margin-top:6px">Not in your tracker: ${unknown.map(esc).join(', ')}. Those questions count in the totals only.</div>` : ''}
    <div class="sheet">${rows}</div>
    <div class="sheet-save"><span class="small"><b>${done}</b> of ${g.questions.length} marked · ${g.questions.length - done} blank</span>
      <button class="btn btn-primary" data-action="sheet-save">Check against the key and save</button></div></div>`;
}
RENDER.prelims = async () => {
  let r;
  try { r = await api('/api/prelims'); } catch (e) { $('#prelims-body').innerHTML = `<div class="card">${esc(e.message)}</div>`; return; }
  const waiting = r.keys.filter(k => !k.marked);
  const keyName = id => { const m = id.match(/^(\d{4}-\d{2}-\d{2})-?(.*)$/); return m ? `${fmtDate(m[1])}${m[2] ? ' · ' + m[2].replace(/-/g, ' ') : ''}` : id; };
  const markCard = `<div class="card"><div class="spread"><div class="card-title">Mark a paper</div>
      <button class="btn btn-sm" data-action="sheet-paste">Paste an answer key</button></div>
    ${waiting.length ? `<div class="row" style="gap:8px;flex-wrap:wrap;margin-top:8px">${waiting.map(k => `<button class="btn btn-primary" data-action="sheet-open" data-id="${esc(k.id)}">Mark ${esc(keyName(k.id))}</button>`).join('')}</div>`
      : `<div class="muted small" style="margin-top:6px">${r.keys.length ? 'Every paper with a key is marked. ' : ''}Each review paper's answer key arrives here with the PDFs on review morning. Sit the paper, then come back and tap your answers.</div>`}
    <div class="muted small" style="margin-top:8px">Every question in the key is already tagged to its topic and format by the paper itself, so the tracker files each answer on the right topic. A topic's own questions count as its Prelims result (a revision due within 3 days is counted, otherwise it is practice), the same as typing totals on the Reviews page. Cross-topic questions count only here.</div></div>`;
  const sheet = prelimsGrid ? gridCard() : '';
  if (!r.overall) {
    $('#prelims-body').innerHTML = `${sheet}${markCard}<div class="card muted small">Your strengths and weaknesses appear here after the first marked paper: by topic, by question format, by difficulty and current affairs, with the traps that caught you.</div>`;
    return;
  }
  const o = r.overall;
  const kpis = `<div class="card"><div class="kpis">
      <div class="kpi"><span class="big">${r.papers.length}</span><span class="muted small">papers marked</span></div>
      <div class="kpi"><span class="big">${o.questions}</span><span class="muted small">questions · ${o.skipped} blank</span></div>
      <div class="kpi"><span class="big" style="color:${netColor(o.weighted)}">${o.weighted}%</span><span class="muted small">net score (recent counts more) · cut-off ≈ 45–50%</span></div>
      <div class="kpi"><span class="big">${o.accuracy ?? '—'}${o.accuracy != null ? '%' : ''}</span><span class="muted small">right when you answered</span></div></div>
    ${r.habit ? `<div class="small" style="margin-top:8px;color:var(--yellow)">${esc(r.habit)}</div>` : ''}</div>`;
  const spotRow = (s, weak) => `<li><b>${esc(s.topicName)}</b> · ${esc(s.formatLabel)} <span style="color:${netColor(s.weighted)}">${s.weighted}%</span>
    <div class="muted small">${esc(s.subjectName)} · ${weak ? esc(s.why) : `${s.correct} of ${s.questions} right`}</div></li>`;
  const spots = `<div class="grid-2"><div class="card"><div class="card-title" style="margin-bottom:6px">Weak spots: topic × question type</div>
      ${r.weakSpots.length ? `<ul class="item-steps">${r.weakSpots.map(s => spotRow(s, true)).join('')}</ul>` : '<div class="muted small">No weak spot yet (a spot needs at least 2 questions under 50% net).</div>'}</div>
    <div class="card"><div class="card-title" style="margin-bottom:6px">Strengths</div>
      ${r.strongSpots.length ? `<ul class="item-steps">${r.strongSpots.map(s => spotRow(s, false)).join('')}</ul>` : '<div class="muted small">Strengths show at 70% net or more on at least 2 questions.</div>'}</div></div>`;
  const st = r.strengthen;
  const strengthen = `<div class="card"><div class="card-title" style="margin-bottom:4px">Extra questions in your next weekly paper</div>
    <div class="muted small" style="margin-bottom:6px">Each review paper adds a <b>Strengthen</b> section on your weakest topic × question type, from any topic you have learned. It shrinks as you fix them.</div>
    ${st.count ? `<ul class="item-steps">${st.items.map(i => `<li>${i.count} × ${esc(i.formatLabel)} on <b>${esc(i.topicName)}</b> <span class="muted small">(${esc(i.subjectName)})</span>${i.traps.length ? `<div class="muted small">Aimed at: ${i.traps.map(esc).join(' · ')}</div>` : ''}</li>`).join('')}</ul>`
      : '<div class="muted small">Nothing to strengthen right now.</div>'}</div>`;
  const dims = `<div class="grid-2"><div class="card"><div class="card-title" style="margin-bottom:6px">By question type</div>${dimTable(r.formats, 'Format')}</div>
    <div class="card"><div class="card-title" style="margin-bottom:6px">By difficulty, current affairs and stem</div>${dimTable(r.difficulty, 'Difficulty')}<div style="height:8px"></div>${dimTable(r.ca, 'Kind')}<div style="height:8px"></div>${dimTable(r.negative, 'Stem')}</div></div>`;
  const topicRow = t => {
    const open = prelimsOpenTopic === t.topicId;
    return `<tr data-action="prelims-topic" data-id="${esc(t.topicId)}" style="cursor:pointer"><td>${open ? '▾' : '▸'} ${esc(t.name)}</td><td>${t.questions}</td>
      <td><div class="row" style="gap:6px;flex-wrap:nowrap"><b style="color:${netColor(t.weighted)};min-width:44px">${t.weighted}%</b>${netBar(t.weighted)}</div></td>
      <td class="small">${t.weaknesses.map(w => `<span class="chip bad">${esc(w)}</span>`).join(' ')} ${t.strengths.map(w => `<span class="chip good">${esc(w)}</span>`).join(' ')}</td></tr>
      ${open ? `<tr><td colspan="4"><div class="grid-2">${dimTable(t.formats, 'Format')}<div>${dimTable(t.difficulty, 'Difficulty')}<div style="height:6px"></div>${dimTable(t.ca, 'Kind')}</div></div>
        ${t.habit ? `<div class="small" style="color:var(--yellow);margin-top:6px">${esc(t.habit)}</div>` : ''}
        ${t.traps.length ? `<div class="small" style="margin-top:6px"><b>Traps that caught you:</b> ${t.traps.map(esc).join(' · ')}</div>` : ''}
        <div style="margin-top:6px"><button class="btn btn-sm" data-action="open-topic" data-id="${esc(t.topicId)}">Open topic</button></div></td></tr>` : ''}`;
  };
  const bySubject = {};
  r.topics.forEach(t => (bySubject[t.subjectId] = bySubject[t.subjectId] || []).push(t));
  const topics = `<div class="card"><div class="card-title" style="margin-bottom:4px">Topic-wise, subject by subject (weakest first)</div>
    <div class="muted small" style="margin-bottom:8px">Tap a topic for its question types, difficulty, current affairs and the traps you fell for.</div>
    ${r.subjects.map(s => `<div style="margin-top:10px"><div class="spread"><div class="item-title">${esc(s.subjectName)}</div><span class="small" style="color:${netColor(s.weighted)}">${s.weighted}% net · ${s.questions} Qs</span></div>
      <div class="table-wrap"><table class="history"><thead><tr><th>Topic</th><th>Qs</th><th style="min-width:110px">Net</th><th>Weak / strong types</th></tr></thead>
      <tbody>${(bySubject[s.subjectId] || []).map(topicRow).join('')}</tbody></table></div></div>`).join('')}</div>`;
  const misses = r.misses.length ? `<div class="card"><div class="card-title" style="margin-bottom:6px">Recent wrong answers</div><ul class="item-steps">
    ${r.misses.map(m => `<li>Q${m.n} ${fmtDate(m.date, false)} · ${m.topicNames.map(esc).join(' ↔ ')} · ${esc(m.formatLabel)}: you marked <b>${esc(m.marked.toUpperCase())}</b>, answer <b>${esc(m.answer.toUpperCase())}</b>${m.trap ? `<div class="muted small">${esc(m.trap)}</div>` : ''}</li>`).join('')}</ul></div>` : '';
  const papers = `<div class="card"><div class="card-title" style="margin-bottom:6px">Marked papers</div><div class="table-wrap"><table class="history"><tbody>
    ${r.papers.map(p => `<tr><td>${fmtDate(p.date)}<div class="muted small">${esc(p.title || '')}</div></td><td>${p.marks} / ${p.outOf}</td><td style="color:${netColor(p.net)}">${p.net}%</td>
      <td class="small">${p.correct} ✓ · ${p.wrong} ✗ · ${p.skipped} –</td>
      <td><button class="btn btn-sm" data-action="sheet-view" data-id="${esc(p.id)}">Answers</button> <button class="btn btn-sm" data-action="sheet-delete" data-id="${esc(p.id)}">Remove</button></td></tr>`).join('')}</tbody></table></div></div>`;
  $('#prelims-body').innerHTML = waiting.length ? `${sheet}${markCard}${kpis}${spots}${strengthen}${dims}${topics}${misses}${papers}`
    : `${sheet}${kpis}${spots}${strengthen}${dims}${topics}${misses}${markCard}${papers}`;
};
async function openSheet(keyId) {
  const k = await act(api(`/api/prelims/keys/${encodeURIComponent(keyId)}`));
  if (!k) return;
  if (k.marked) { toast('This paper is already marked', 'warning'); return; }
  prelimsGrid = { keyId, title: k.title, date: k.date, questions: k.questions, marked: loadGridDraft(keyId) };
  await RENDER.prelims();
  $('#answer-sheet')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
}
function openPasteKey() {
  openModal(`<div class="modal-header"><div class="modal-title">Paste an answer key</div><button class="modal-close" data-action="close" aria-label="Close">×</button></div>
    <form data-form="sheet-paste"><div class="muted small" style="margin-bottom:6px">For a paper made in chat: paste its answer-key.json (or the whole paper.json). Every question must carry its topic ids.</div>
      <textarea class="form-input" name="key" rows="10" required placeholder='{"date": "2026-12-20", "questions": [{"n": 1, "topicIds": ["polity-1-1"], "format": "direct", "answer": "b"}]}'></textarea>
      <button class="btn btn-primary" style="margin-top:8px">Open the answer sheet</button></form>`);
}
async function viewSheet(id) {
  const s = await act(api(`/api/prelims/sheets/${encodeURIComponent(id)}`));
  if (!s) return;
  const mark = q => q.result === 'correct' ? '<span style="color:var(--green)">✓</span>' : q.result === 'wrong' ? '<span style="color:var(--red)">✗</span>' : '<span class="muted">–</span>';
  openModal(`<div class="modal-header"><div class="modal-title">${esc(s.title || 'Paper')} · ${fmtDate(s.date)}</div><button class="modal-close" data-action="close" aria-label="Close">×</button></div>
    <div class="table-wrap"><table class="history"><thead><tr><th>Q</th><th></th><th>You</th><th>Key</th><th>Topic · type</th></tr></thead><tbody>
    ${s.questions.map(q => `<tr><td>${q.n}</td><td>${mark(q)}</td><td>${esc((q.marked || '–').toUpperCase())}</td><td>${esc(q.answer.toUpperCase())}</td>
      <td class="small">${q.topicNames.map(esc).join(' ↔ ') || '—'} · ${esc(q.formatLabel)}${q.result === 'wrong' && q.trap ? `<div class="muted">${esc(q.trap)}</div>` : ''}</td></tr>`).join('')}</tbody></table></div>`, true);
}
Object.assign(ACTIONS, {
  'sheet-open': el => openSheet(el.dataset.id),
  'sheet-paste': () => openPasteKey(),
  'sheet-close': () => { prelimsGrid = null; RENDER.prelims(); },
  'sheet-mark': el => {
    if (!prelimsGrid) return;
    const n = el.dataset.n;
    if (el.dataset.id) prelimsGrid.marked[n] = el.dataset.id; else delete prelimsGrid.marked[n];
    saveGridDraft();
    el.parentElement.querySelectorAll('.bubble').forEach(b => b.classList.toggle('on', b.dataset.id === (prelimsGrid.marked[n] || '')));
    const done = prelimsGrid.questions.filter(q => prelimsGrid.marked[q.n]).length;
    const counter = $('#answer-sheet .sheet-save .small');
    if (counter) counter.innerHTML = `<b>${done}</b> of ${prelimsGrid.questions.length} marked · ${prelimsGrid.questions.length - done} blank`;
  },
  'sheet-save': async () => {
    const g = prelimsGrid;
    if (!g) return;
    const blank = g.questions.length - g.questions.filter(q => g.marked[q.n]).length;
    if (blank && !confirm(`${blank} question${blank === 1 ? '' : 's'} left blank. Save anyway?`)) return;
    const res = await act(api('/api/prelims/sheets', 'POST', { keyId: g.keyId || null, key: g.raw || null, date: g.date || null, marked: g.marked }));
    if (!res) return;
    clearGridDraft(g.keyId);
    prelimsGrid = null;
    toast(`${res.marks} of ${res.outOf} marks · ${res.correct} right, ${res.wrong} wrong, ${res.skipped} blank${res.counted ? ` · ${res.counted} revision${res.counted === 1 ? '' : 's'} counted` : ''}`);
    RENDER.prelims();
  },
  'sheet-view': el => viewSheet(el.dataset.id),
  'sheet-delete': async el => {
    if (!confirm('Remove this marked paper? Its results come off the topics too.')) return;
    const res = await act(api(`/api/prelims/sheets/${encodeURIComponent(el.dataset.id)}`, 'DELETE'));
    if (!res) return;
    toast(res.keptRevisions.length ? `Removed. A later revision exists on ${res.keptRevisions.join(', ')}, so that counted revision stays: undo it from the topic if needed.` : 'Removed', res.keptRevisions.length ? 'warning' : 'success');
    RENDER.prelims();
  },
  'prelims-topic': el => { prelimsOpenTopic = prelimsOpenTopic === el.dataset.id ? null : el.dataset.id; RENDER.prelims(); },
  'go-prelims-sheet': el => { showPage('prelims'); if (el.dataset.id) openSheet(el.dataset.id); },
});
FORMS['sheet-paste'] = async (form, f) => {
  const k = await act(api('/api/prelims/parse', 'POST', { key: f.key }));
  if (!k) return;
  closeModal();
  prelimsGrid = { keyId: null, raw: f.key, title: k.title, date: k.date, questions: k.questions, marked: {} };
  showPage('prelims');
};

document.addEventListener('click', event => {
  const goto = event.target.closest('[data-goto]');
  if (goto) { showPage(goto.dataset.goto); return; }
  const el = event.target.closest('[data-action]');
  if (!el || !ACTIONS[el.dataset.action]) return;
  if (el.tagName === 'A') return;
  event.preventDefault();
  event.stopPropagation();
  ACTIONS[el.dataset.action](el);
});
// Opening a CA link ticks it read (the article opens in a new tab; the button updates here).
document.addEventListener('click', event => {
  const link = event.target.closest('a[data-read-note]');
  if (!link) return;
  const id = link.dataset.readNote;
  delete link.dataset.readNote;
  api(`/api/ca/${encodeURIComponent(id)}/read`, 'POST', { read: true }).then(() => {
    const button = document.querySelector(`[data-action="ca-read"][data-id="${CSS.escape(id)}"]`);
    if (button) markCaButton(button, true);
  }).catch(() => {});
}, true);
document.addEventListener('submit', event => {
  const form = event.target.closest('form[data-form]');
  if (!form || !FORMS[form.dataset.form]) return;
  event.preventDefault();
  FORMS[form.dataset.form](form, formData(form));
});
document.addEventListener('keydown', event => {
  if (event.target.closest('input, textarea, select') || event.metaKey || event.ctrlKey || event.altKey) return;
  const pages = ['dashboard', 'today', 'subjects', 'roadmap', 'calendar', 'tests', 'ca', 'settings', 'htmlpages'];  // number keys; Mains is in the menu
  const index = Number(event.key) - 1;
  if (index >= 0 && index < pages.length) showPage(pages[index]);
});
document.addEventListener('visibilitychange', () => { if (!document.hidden && !$('#modal').classList.contains('show')) refresh(); });

let startPage = 'dashboard';
try { startPage = localStorage.getItem('upsc-page') || 'dashboard'; } catch (e) { /* ignore */ }
showPage(RENDER[startPage] ? startPage : 'dashboard');
