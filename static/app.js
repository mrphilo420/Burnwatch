
const LEVELS = { alert:{color:'#ff8a9a'}, clear:{color:'#22d3ee'}, referral:{color:'#22d3ee'} };
const STATE = { alpha:0.05, model:'gpt2', binoculars:false, fast:false, running:false, jobId:null,
  corpus:'realdet' };
const BENCH = { corpus:'ccnews', n:20 };
const $ = id => document.getElementById(id);
const MODEL_LABELS = {
  'gpt2':'gpt2', 'gpt2-medium':'gpt2-medium', 'gpt2-large':'gpt2-large',
  'Qwen/Qwen2.5-1.5B':'Qwen 1.5B', 'EleutherAI/pythia-1.4b':'Pythia 1.4B',
  'HuggingFaceTB/SmolLM2-1.7B':'SmolLM2 1.7B',
};


/* ── configurator lock: no chip clicks while any job is running ── */
let configLocks = 0;
let calibrationLocked = false;
function lockConfig(){ configLocks += 1; applyConfigLock(); }
function unlockConfig(){ configLocks = Math.max(0, configLocks - 1); applyConfigLock(); }
function applyConfigLock(){
  const locked = configLocks > 0;
  document.querySelectorAll('.chip-grid .chip').forEach(c=>{ c.disabled = locked; });
}
function lockWhileCalibrating(status){
  const notReady = status !== 'ready';
  if(notReady && !calibrationLocked){ calibrationLocked = true; lockConfig(); }
  if(!notReady && calibrationLocked){ calibrationLocked = false; unlockConfig(); }
  ['btn-detect','btn-detect-nav','btn-bench','btn-screen-file'].forEach(id=>{
    const el = document.getElementById(id);
    if(el) el.disabled = (configLocks > 0);
  });
}

/* ── tabs ── */
const TABS = ['screen', 'bench', 'history', 'how', 'faq'];
function showTab(name){
  if(!TABS.includes(name)) name = 'screen';
  TABS.forEach(t=>{
    $(`tab-${t}`).hidden = (t !== name);
    const btn = document.querySelector(`.tab[data-tab="${t}"]`);
    btn.classList.toggle('active', t === name);
    btn.setAttribute('aria-selected', t === name ? 'true' : 'false');
    btn.tabIndex = t === name ? 0 : -1;
  });
  history.replaceState(null, '', `#${name}`);
  const active = document.querySelector(`.tab[data-tab="${name}"]`);
  if(active && active.scrollIntoView){
    active.scrollIntoView({block:'nearest', inline:'center'});
  }
  if(window.scrollY > 0) window.scrollTo({top:0, behavior:'auto'});
  if(name === 'history') loadHistory();
}
function applyHash(){ showTab((location.hash || '#screen').replace('#','')); }
document.querySelectorAll('.tab').forEach(t=>{
  t.addEventListener('click', ()=>showTab(t.dataset.tab));
  t.addEventListener('keydown', e=>{
    const idx = TABS.indexOf(t.dataset.tab);
    if(idx < 0) return;
    let next = null;
    if(e.key === 'ArrowDown' || e.key === 'ArrowRight') next = (idx + 1) % TABS.length;
    if(e.key === 'ArrowUp' || e.key === 'ArrowLeft') next = (idx - 1 + TABS.length) % TABS.length;
    if(e.key === 'Home') next = 0;
    if(e.key === 'End') next = TABS.length - 1;
    if(next !== null){ e.preventDefault(); const btn=document.querySelector(`.tab[data-tab="${TABS[next]}"]`); btn.focus(); showTab(TABS[next]); }
  });
});
window.addEventListener('hashchange', applyHash);

/* ── history ── */
function historyTime(ts){
  if(!ts) return '—';
  const d = new Date(ts * 1000);
  return d.toLocaleString([], {month:'short', day:'numeric', hour:'2-digit', minute:'2-digit'});
}
function historyOutcome(summary){
  if(!summary) return '—';
  const parts = [];
  for(const key of ['A','S','B']){
    const row = summary[key];
    if(!row) continue;
    if(row.unprocessable) parts.push(`${key}: unprocessable`);
    else parts.push(`${key}: ${row.alert ? 'alert' : 'no alert'}`);
  }
  return parts.join(' · ') || '—';
}
async function loadHistory(){
  const body = $('history-body');
  if(!body) return;
  body.innerHTML = `<tr><td colspan="7">Loading…</td></tr>`;
  try{
    const [r, auditRes] = await Promise.all([
      fetch('/api/jobs?limit=50'),
      fetch('/api/audit?limit=50').catch(()=>null)
    ]);
    const data = await r.json();
    let timing = null;
    if(auditRes && auditRes.ok){
      try{ timing = (await auditRes.json()).timing; }catch(err){ timing = null; }
    }
    if(!r.ok){ body.innerHTML = `<tr><td colspan="7">${data.error || 'Could not load history.'}</td></tr>`; return; }
    if(!data.jobs.length){ body.innerHTML = `<tr><td colspan="7">No runs yet.</td></tr>`; return; }
    body.innerHTML = data.jobs.map(job=>{
      const s = job.summary || {};
      const status = job.status || '—';
      const canView = status === 'done' && ['screen','file'].includes(job.kind);
      return `<tr>
        <td>${historyTime(job.created)}</td>
        <td>${job.kind || '—'}</td>
        <td><b>${status}</b></td>
        <td>${s.model || '—'}${s.corpus ? ' · ' + s.corpus : ''}</td>
        <td>${job.alpha != null ? job.alpha : '—'}</td>
        <td>${historyOutcome(s)}</td>
        <td>${canView ? `<button class="btn-link" data-history-view="${job.id}">View</button>` : ''}</td>
      </tr>`;
    }).join('');
    const timingText = timing && timing.n
      ? ` Decision latency: p50 ${timing.p50_seconds}s · p95 ${timing.p95_seconds}s · max ${timing.max_seconds}s.`
      : '';
    $('history-note').textContent = `${data.jobs.length} recent run(s).${timingText} Document text is not stored in history.`;
  }catch(err){
    body.innerHTML = `<tr><td colspan="7">Could not load history.</td></tr>`;
  }
}
async function viewHistoryJob(id){
  const {data} = await window.JobClient.get(id);
  if(data.status !== 'done' || !data.result){
    $('history-note').textContent = data.error || `Run ${id} is not finished.`;
    return;
  }
  if(!data.result.A || !data.result.B){
    $('history-note').textContent = 'This run is a benchmark or model record; open the Benchmark tab to rerun it.';
    return;
  }
  data.result._noLocalText = true;
  render(data.result);
  showTab('screen');
  $('results').hidden = false;
  setTimeout(()=>{
    $('results').scrollIntoView({behavior:'smooth'});
    $('results').focus({preventScroll:true});
  }, 200);
}
document.addEventListener('click', e=>{
  const btn = e.target.closest('[data-history-view]');
  if(btn) viewHistoryJob(btn.dataset.historyView);
});
const historyRefresh = $('btn-history-refresh');
if(historyRefresh) historyRefresh.addEventListener('click', loadHistory);

/* ── status ── */
function applyStatus(s){
  const c = s.calibration;
  const calTxt = c.status === 'ready' ? `m=${c.m.toLocaleString('en-US')} ✓` : c.status;
  $('nav-cal').textContent = calTxt;
  $('subnav-chip').textContent = `${MODEL_LABELS[c.model] || c.model} · ${c.corpus} · ${s.device.toUpperCase()} · ${calTxt}`;
  $('foot-model').textContent = c.model;
  $('foot-device').textContent = s.device;
  if($('settings-status')){
    $('settings-status').textContent =
      `${MODEL_LABELS[c.model] || c.model} · ${c.corpus} · m=${c.m} · n_dev=${c.n_dev} · ${s.device.toUpperCase()}` +
      (c.diagnostics && c.diagnostics.max_share_top ? ` · bottleneck ${c.diagnostics.max_share_top.action}` : '');
  }
  $('foot-cal').textContent = c.status === 'ready' ? `m=${c.m.toLocaleString('en-US')} + ${c.n_dev} dev · ${c.corpus}` : c.status;
  $('bench-hint').textContent = `family: ${c.detectors.join(', ')} × budgets ${c.budgets.join('/')}`
    + (c.binoculars ? ' · contrasting-model detector on' : '')
    + (c.fastdetect ? ' · Fast-DetectGPT curvature on' : '');
  if(c.resolution) renderCounts(c.resolution, c.diagnostics);
  document.querySelectorAll('[data-flow-m]').forEach(el=>{ el.textContent = c.m.toLocaleString('en-US'); });
  document.querySelectorAll('[data-flow-k]').forEach(el=>{ el.textContent = String(c.n_actions); });
  STATE.model = c.model;
  STATE.corpus = c.corpus || STATE.corpus;
  STATE.binoculars = c.binoculars;
  STATE.fast = !!c.fastdetect;
  renderModelChips(c);
  updateModelHints(c);
}
let statusPollTimer = null;
function pollStatus(){
  fetch('/api/status').then(r=>r.json()).then(s=>{
    const c = s.calibration;
    lockWhileCalibrating(c.status);
    if(c.status === 'ready'){
      applyStatus(s);
      setProgress(100, c.detail || 'Calibration ready.');
      if(statusPollTimer){ clearInterval(statusPollTimer); statusPollTimer = null; }
      setTimeout(()=>{ progress.hidden = true; }, 2500);
      return;
    }
    setProgress(c.status === 'downloading' ? 20 : (c.status === 'scoring' ? 45 : 10),
                `Calibration: ${c.detail || c.status}…`, c.status === 'error');
  }).catch(()=>{});
}
fetch('/api/status').then(r=>r.json()).then(s=>{
  const c = s.calibration;
  applyStatus(s);
  lockWhileCalibrating(c.status);
  if(c.status === 'ready') return;
  setProgress(10, `Calibration: ${c.detail || c.status}…`);
  statusPollTimer = setInterval(pollStatus, 5000);
}).catch(()=>{});

/* ── model chips ── */
function renderModelChips(c){
  const grid = $('model-chips');
  grid.innerHTML = (c.models || []).map(m=>{
    const ready = c.models_ready && c.models_ready[m];
    const selected = m === c.model;
    return `<button class="chip${selected ? ' selected' : ''}" data-value="${m}">${MODEL_LABELS[m] || m}${ready ? ' · cached' : ''}</button>`;
  }).join('');
  syncChipState(grid);
  grid.querySelectorAll('.chip').forEach(chip=>{
    chip.addEventListener('click', ()=>{
      if(STATE.running || benchRunning) return;
      const model = chip.dataset.value;
      grid.querySelectorAll('.chip').forEach(x=>x.classList.remove('selected'));
      chip.classList.add('selected');
      invalidateResult();
      selectModel(model, STATE.binoculars, STATE.fast);
    });
  });
  const bino = document.querySelector('.chip-grid[data-group="bino"]');
  bino.querySelectorAll('.chip').forEach(chip=>{
    chip.classList.toggle('selected', (chip.dataset.value === '1') === !!c.binoculars);
  });
  const fast = document.querySelector('.chip-grid[data-group="fast"]');
  if(fast) fast.querySelectorAll('.chip').forEach(chip=>{
    chip.classList.toggle('selected', (chip.dataset.value === '1') === !!c.fastdetect);
  });
  applyConfigLock();
}
function updateModelHints(c){
  $('model-hint').textContent =
    `Frontier-model text separates better under stronger scorers or the contrasting detector. ` +
    `A model not yet cached builds its calibration on first use (~5–10 min at m = 4,000).`;
  const compatible = ['gpt2', 'gpt2-large'].includes(STATE.model);
  const fastCompatible = ['gpt2'].includes(STATE.model);
  $('bino-hint').textContent = (STATE.model === 'gpt2-medium')
    ? 'The contrasting detector needs observer ≠ performer; gpt2-medium is the performer, so it is unavailable for this model.'
    : (compatible
       ? 'Contrasts gpt2-medium (performer) against the scoring model (observer). Strongest signal for frontier-model text.'
       : 'The contrasting detector needs observer and performer to share a vocabulary; it is only available for gpt2 and gpt2-large.')
    + (fastCompatible ? '' : ' Fast-DetectGPT curvature likewise needs the gpt2 tokenizer; unavailable for this model.');
}
async function selectModel(model, bino, fast){
  const wantBino = bino !== undefined ? bino : STATE.binoculars;
  const wantFast = fast !== undefined ? fast : STATE.fast;
  if(model === STATE.model && wantBino === STATE.binoculars && wantFast === STATE.fast) return;
  if(STATE.running) return;
  setBusy(true); setProgress(3, `Switching scoring model to ${MODEL_LABELS[model] || model}…`);
  try{
    const res = await fetch('/api/model', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({ model, binoculars: wantBino, fastdetect: wantFast }),
    });
    const data = await res.json();
    if(!res.ok){ setProgress(0, (data.active_job ? data.error + ' · ' + data.active_job : data.error) || 'Switch failed.', true); setBusy(false); return; }
    if(data.job_id === 'noop'){ finishModelSwitch(data.result); return; }
    schedulePoll(()=>pollModel(data.job_id), 'model', 600);
  }catch(err){
    setProgress(0, 'Network error: is the server running?', true);
    setBusy(false);
  }
}
async function pollModel(jobId){
  const {data: j} = await window.JobClient.get(jobId);
  pollFailures.model = 0;
  if(j.status === 'done'){ finishModelSwitch(j.result); return false; }
  if(j.status === 'error' || !j.status){
    setProgress(0, `Model switch failed: ${j.error || 'job is no longer tracked (server restarted?)'}`, true);
    setBusy(false);
    fetch('/api/status').then(r=>r.json()).then(s=>{
      renderModelChips(s.calibration);
      updateModelHints(s.calibration);
    }).catch(()=>{});
    return false;
  }
  const pct = j.status === 'scoring' ? 45 : (j.status === 'loading' ? 15 : (j.status === 'downloading' ? 25 : 5));
  setProgress(pct, `${j.detail || j.status} · ${j.elapsed || 0}s`);
  return true;
}
function finishModelSwitch(res){
  STATE.model = res.model;
  STATE.binoculars = res.binoculars;
  STATE.fast = !!res.fastdetect;
  setProgress(100, `Model ready: ${res.model} · ${res.corpus} · m=${res.m} · ${res.binoculars ? 'contrasting detector on' : 'base detectors'}${res.fastdetect ? ' · Fast-DetectGPT on' : ''}`);
  setBusy(false);
  fetch('/api/status').then(r=>r.json()).then(s=>{
    renderModelChips(s.calibration);
    updateModelHints(s.calibration);
    renderCounts(s.calibration.resolution, s.calibration.diagnostics);
    $('bench-hint').textContent = `family: ${s.calibration.detectors.join(', ')} × budgets ${s.calibration.budgets.join('/')}`
      + (s.calibration.binoculars ? ' · contrasting-model detector on' : '')
      + (s.calibration.fastdetect ? ' · Fast-DetectGPT curvature on' : '');
  }).catch(()=>{});
  setTimeout(()=>{ progress.hidden = true; }, 4000);
}

/* ── resolution hint + counts table ── */
function resolutionHint(){
  fetch('/api/status').then(r=>r.json()).then(s=>{
    const c = s.calibration;
    const a = STATE.alpha;
    const nA = c.n_actions;
    // mirror conformal.max_equal_actions / default_a_weights
    const k = Math.max(0, Math.min(nA, Math.floor(a * (c.m + 1))));
    const w = k > 0 ? 1/k : 0;
    const mReqA = k > 0 ? (Math.ceil(1/(a*w)) - 1) : (Math.ceil(1/a) - 1);
    const mReqB = Math.ceil(1/a) - 1;
    let harmon = 0;
    for(let i = 1; i <= nA; i++) harmon += 1/i;
    const mReqS = Math.ceil(harmon/a) - 1;
    const aTxt = k > 0
      ? `A resolvable at α=${a} with ${k}/${nA} active actions (w=${k>0?(1/k).toFixed(4):'0'}), m ≥ ${mReqA} (${c.m >= mReqA ? 'yes' : 'no'})`
      : `A cannot reject at α=${a} with m=${c.m} (need m ≥ ${mReqA} even for one full-weight action)`;
    $('resolution-hint').textContent =
      `Calibration m=${c.m}. ${aTxt} · B for m ≥ ${mReqB} (${c.m >= mReqB ? 'yes' : 'no'}) ` +
      `· Simes at corrected level α/H_K (H_K=${harmon.toFixed(3)}) for m ≥ ${mReqS} (${c.m >= mReqS ? 'yes' : 'no'}).`;
  }).catch(()=>{});
}
function renderCounts(res, diagnostics){
  const rowPlan = (row) => {
    const k = row.a_n_active;
    if(k == null) return `${res.n_actions} equal`;
    if(k <= 0) return 'infeasible';
    return `${k} active (w=1/${k})`;
  };
  $('counts-body').innerHTML = res.rows.map(row=>{
    const hTxt = res.harmonic ? ` · H<sub>K</sub> = ${(+res.harmonic).toFixed(3)}` : '';
    return `<tr>
      <td><b>${row.alpha}</b></td>
      <td>m ≥ <b>${row.a_m_req.toLocaleString()}</b> · ${rowPlan(row)} ${row.a_ok ? '<span class="ok">✓ with current m</span>' : '<span class="no">✗ not with current m</span>'}</td>
      <td>m ≥ <b>${row.b_m_req.toLocaleString()}</b> ${row.b_ok ? '<span class="ok">✓ with current m</span>' : '<span class="no">✗ not with current m</span>'}</td>
      <td>m ≥ <b>${(row.simes_m_req ?? 0).toLocaleString()}</b>${hTxt} ${row.simes_ok ? '<span class="ok">✓ with current m</span>' : '<span class="no">✗ not with current m</span>'}</td>
    </tr>`;
  }).join('');
  $('counts-note').textContent =
    `Current configuration: ${res.n_actions} registered actions (K); Construction A concentrates α on the largest equal-weight active subset the rank grid can reject (route actions first), so Corollary A holds at the current m when shown feasible; B uses one path rank; Simes corrects α to α/H_K over all K ranks. m = ${res.m}. ` +
    `Full-family equal weights (1/${res.n_actions}) would need m ≥ ${Math.ceil(res.n_actions/0.05)-1} at α=0.05; Simes at α=0.05 needs m ≥ ${Math.ceil((res.harmonic || 1)/0.05)-1}. ` +
    `Reference counts from the manuscript: a zero-error audit needs N₀ ≥ 2,995 for the 0.001 target, a 10/α reference tail needs 1,000 development documents at α = 0.01, and the uniformity grid needs 18,445. ` +
    `Counts permit rejection on the rank grid; useful power may require more data.`;
  renderCountsDiag(diagnostics);
}
function renderCountsDiag(d){
  const el = $('counts-diag');
  if(!el) return;
  if(!d || !d.route){ el.textContent = ''; return; }
  const top = d.max_share_top;
  const bits = [];
  if(top) bits.push(`max share: ${top.action} supplies Mπ on ${(top.share*100).toFixed(0)}% of routes`);
  bits.push(`empty routes ${(100*(d.empty_route_rate ?? 0)).toFixed(1)}%`);
  bits.push(`per-action failure rate ${(100*(d.failure_rate ?? 0)).toFixed(1)}%`);
  el.textContent = `Calibration diagnostics — ${bits.join(' · ')}.`;
}

/* ── audit calculator ── */
function computeAudit(){
  const n = parseInt($('audit-n').value, 10);
  if(!n || n < 1) { $('audit-out').textContent = 'Enter N₀ ≥ 1.'; return; }
  const u = 1 - Math.pow(0.05, 1/n);
  const ok = n >= 2995;
  $('audit-out').innerHTML =
    `U<sub>0.95</sub> = ${u.toFixed(4)}${ok ? ' · <span class="ok">meets the &lt; 0.001 target</span>' : ' · <span class="no">below the 2,995 requirement</span>'}`;
}
$('audit-go').addEventListener('click', computeAudit);
$('audit-n').addEventListener('keydown', e=>{ if(e.key === 'Enter') computeAudit(); });

/* Chips are toggle buttons; mirror .selected into aria-pressed. */
function syncChipState(root=document){
  root.querySelectorAll('.chip-grid .chip').forEach(c=>{
    c.setAttribute('aria-pressed', c.classList.contains('selected') ? 'true' : 'false');
  });
}
syncChipState();
new MutationObserver(()=>syncChipState()).observe(document.body,
  {subtree:true, childList:true, attributes:true, attributeFilter:['class']});

/* ── FAQ accordion ── */
document.querySelectorAll('.faq-q').forEach((q, i)=>{
  const a = q.nextElementSibling;
  if(a){
    if(!a.id) a.id = `faq-a-${i}`;
    q.setAttribute('aria-controls', a.id);
  }
  q.setAttribute('aria-expanded', q.parentElement.classList.contains('open') ? 'true' : 'false');
  q.addEventListener('click', ()=>{
    const open = q.parentElement.classList.toggle('open');
    q.setAttribute('aria-expanded', open ? 'true' : 'false');
  });
});

/* ── stale-result handling ── */
function invalidateResult(){
  if(!$('results') || $('results').hidden) return;
  $('results').hidden = true;
  $('marked-card').hidden = true;
  $('btn-marked').hidden = true;
  $('screen-verdict').hidden = true;
  $('result-source').hidden = true;
  $('progress').hidden = true;
  STATE.lastResult = null;
  $('btn-copy-result').hidden = true;
  $('btn-download-result').hidden = true;
}

/* ── word count ── */
const input = $('text-input');
function alphaWord(v){
  if(v <= 0.001) return 'strict';
  if(v <= 0.01) return 'strict';
  if(v <= 0.05) return 'balanced';
  return 'sensitive';
}
function updateQuickAlpha(){
  const el = $('quick-alpha');
  if(el) el.textContent = STATE.alpha;
  const q = document.querySelector('.quick-setting span');
  if(q) q.innerHTML = `False-alarm rate <b id="quick-alpha">${STATE.alpha}</b> · ${alphaWord(STATE.alpha)}`;
}
const alphaEdit = $('btn-alpha-edit');
if(alphaEdit) alphaEdit.addEventListener('click', ()=>{
  const target = document.querySelector('.chip-grid[data-group="alpha"] .chip.selected');
  if(target){
    target.scrollIntoView({behavior:'smooth', block:'center'});
    target.focus({preventScroll:true});
  }
});
updateQuickAlpha();
input.addEventListener('input', ()=>{
  invalidateResult();
  const w = input.value.trim().split(/\s+/).filter(Boolean).length;
  $('word-count').textContent = `${w} word${w===1?'':'s'} · ${input.value.length.toLocaleString()}/10,000 characters`;
});
const SAMPLE_TEXT = "The committee reviewed the proposal on Tuesday and asked for a short summary of the main risks. Most members agreed that the timeline was realistic, but several wanted more detail about the budget and the hiring plan. The chair said the group would revisit the document next month after the finance team had a chance to comment. No final decision was made, and the proposal remains open for revision.";
$('btn-sample-text').addEventListener('click', ()=>{
  if(STATE.running) return;
  input.value = SAMPLE_TEXT;
  input.dispatchEvent(new Event('input'));
  input.focus();
});
$('btn-clear-text').addEventListener('click', ()=>{
  if(STATE.running) return;
  input.value = '';
  input.dispatchEvent(new Event('input'));
  $('results').hidden = true;
  $('progress').hidden = true;
  input.focus();
});
document.addEventListener('keydown', e=>{
  if((e.metaKey || e.ctrlKey) && e.key === 'Enter' && !STATE.running){
    e.preventDefault();
    detect();
  }
});

/* ── α chips ── */
document.querySelectorAll('.chip-grid[data-group="alpha"]')[0]?.addEventListener('click', e=>{
  const chip = e.target.closest('.chip'); if(!chip) return;
  if(STATE.running || benchRunning) return;
  document.querySelectorAll('.chip-grid[data-group="alpha"] .chip').forEach(c=>c.classList.remove('selected'));
  chip.classList.add('selected');
  STATE.alpha = parseFloat(chip.dataset.value);
  updateQuickAlpha();
  invalidateResult();
  resolutionHint();
});

/* ── input tabs: paste vs upload ── */
const inputTabs = [...document.querySelectorAll('.input-tab')];
function selectInputTab(t){
  inputTabs.forEach(x=>{
    const on = x === t;
    x.classList.toggle('active', on);
    x.setAttribute('aria-selected', on ? 'true' : 'false');
    x.tabIndex = on ? 0 : -1;
  });
  const which = t.dataset.input;
  $('input-panel-text').hidden = (which !== 'text');
  $('input-panel-file').hidden = (which !== 'file');
}
inputTabs.forEach((t, i)=>{
  t.addEventListener('click', ()=>selectInputTab(t));
  t.addEventListener('keydown', e=>{
    let next = null;
    if(e.key === 'ArrowRight' || e.key === 'ArrowDown') next = (i + 1) % inputTabs.length;
    if(e.key === 'ArrowLeft' || e.key === 'ArrowUp') next = (i - 1 + inputTabs.length) % inputTabs.length;
    if(e.key === 'Home') next = 0;
    if(e.key === 'End') next = inputTabs.length - 1;
    if(next !== null){ e.preventDefault(); selectInputTab(inputTabs[next]); inputTabs[next].focus(); }
  });
});
selectInputTab(document.querySelector('.input-tab.active') || inputTabs[0]);

/* ── file upload ── */
const ALLOWED_EXT = ['.pdf', '.docx', '.txt', '.md'];
let pendingFile = null;
let fileJobRunning = false;

function setFileError(msg){
  $('file-progress').hidden = false;
  $('file-fill').style.width = '0%';
  $('file-fill').parentElement.setAttribute('aria-valuenow', '0');
  $('file-label').textContent = msg;
  $('file-label').classList.add('progress-error');
}
function clearFileError(){ $('file-label').classList.remove('progress-error'); }
function acceptFile(file){
  const name = file.name;
  const ext = '.' + (name.split('.').pop() || '').toLowerCase();
  if(!ALLOWED_EXT.includes(ext)){
    setFileError(`Unsupported file type '${ext}'. Accepted: ${ALLOWED_EXT.join(', ')}.`);
    return;
  }
  if(file.size > 20 * 1024 * 1024){ setFileError('File too large (max 20 MB).'); return; }
  if(file.size === 0){ setFileError('File is empty.'); return; }
  pendingFile = file;
  invalidateResult();
  const kb = file.size > 1024 * 1024 ? (file.size / (1024*1024)).toFixed(1) + ' MB' : Math.max(1, Math.round(file.size / 1024)) + ' KB';
  const chip = $('file-chip');
  chip.textContent = '';
  chip.append(document.createTextNode(name + ' '));
  const sizeEl = document.createElement('b');
  sizeEl.textContent = '· ' + kb;
  chip.append(sizeEl);
  $('upload-drop').hidden = true;
  $('upload-ready').hidden = false;
  clearFileError();
}
$('btn-browse').addEventListener('click', ()=>{ $('file-input').click(); });
$('file-input').addEventListener('change', e=>{ if(e.target.files[0]) acceptFile(e.target.files[0]); });
const dropZone = $('upload-drop');
['dragenter','dragover'].forEach(ev=>dropZone.addEventListener(ev, e=>{
  e.preventDefault(); dropZone.classList.add('dragover');
}));
['dragleave','drop'].forEach(ev=>dropZone.addEventListener(ev, e=>{
  e.preventDefault(); dropZone.classList.remove('dragover');
}));
dropZone.addEventListener('drop', e=>{ if(e.dataTransfer.files[0]) acceptFile(e.dataTransfer.files[0]); });
$('btn-file-clear').addEventListener('click', ()=>{
  pendingFile = null;
  invalidateResult();
  $('file-input').value = '';
  $('upload-ready').hidden = true;
  $('upload-drop').hidden = false;
  $('file-progress').hidden = true;
});

async function screenFile(){
  if(!pendingFile || fileJobRunning || STATE.running || benchRunning) return;
  fileJobRunning = true;
  lockConfig();
  $('btn-screen-file').disabled = true;
  $('btn-screen-file').textContent = 'Screening file…';
  $('file-progress').hidden = false;
  $('file-fill').style.width = '3%';
  $('file-fill').parentElement.setAttribute('aria-valuenow', '3');
  $('file-label').textContent = 'Uploading…';
  clearFileError();
  try{
    const fd = new FormData();
    fd.append('file', pendingFile);
    fd.append('alpha', STATE.alpha);
    fd.append('sampling', $('file-sampling').value);
    if($('file-seed').value.trim()) fd.append('sampling_seed', $('file-seed').value.trim());
    const res = await fetch('/api/upload', { method:'POST', body: fd });
    const data = await res.json();
    if(!res.ok){
      setFileError((data.active_job ? data.error + ' · ' + data.active_job : data.error) || 'Upload failed.');
      fileJobRunning = false; unlockConfig();
      $('btn-screen-file').disabled = false; $('btn-screen-file').textContent = 'Screen file';
      return;
    }
    STATE.jobId = data.job_id;
    schedulePoll(()=>pollFile(), 'file', 600);
  }catch(err){
    setFileError('Connection problem: check that the server is running, then try again.');
    fileJobRunning = false; unlockConfig();
    $('btn-screen-file').disabled = false; $('btn-screen-file').textContent = 'Screen file';
  }
}
function finishFile(){
  fileJobRunning = false; unlockConfig();
  $('btn-screen-file').disabled = false; $('btn-screen-file').textContent = 'Screen file';
  $('file-fill').style.width = '100%';
  $('file-fill').parentElement.setAttribute('aria-valuenow', '100');
  $('file-label').textContent = 'Done. Results below.';
  pendingFile = null;
  $('file-input').value = '';
}
async function pollFile(){
  const {data: j} = await window.JobClient.get(STATE.jobId);
  pollFailures.file = 0;
  if(j.status === 'done'){
    if(pendingFile && j.result.file){
      j.result.file.name = pendingFile.name.split(/[\\/]/).pop();
    }
    render(j.result);
    finishFile();
    resultsSec.hidden = false;
    setTimeout(()=>resultsSec.scrollIntoView({behavior:'smooth'}), 250);
    return false;
  }
  if(j.status === 'error' || !j.status){
    setFileError(`Screening failed: ${j.error || 'job is no longer tracked (server restarted?)'}`);
    finishFile();
    return false;
  }
  const pct = j.status === 'scoring' ? 60 : 15;
  $('file-fill').style.width = pct + '%';
  $('file-fill').parentElement.setAttribute('aria-valuenow', String(pct));
  $('file-label').textContent = `${j.detail || j.status} · ${j.elapsed || 0}s`;
  return true;
}
$('btn-screen-file').addEventListener('click', screenFile);

/* ── screen ── */
const progress = $('progress'), fill = $('progress-fill'), label = $('progress-label');
const resultsSec = $('results');
const STATUS_PCT = { queued:3, scoring:60, done:100 };

function setProgress(pct, text, isError){
  progress.hidden = false;
  fill.style.width = pct + '%';
  fill.parentElement.setAttribute('aria-valuenow', String(Math.round(pct)));
  label.textContent = text;
  label.classList.toggle('progress-error', !!isError);
}
function setBusy(b){
  STATE.running = b;
  $('btn-detect').disabled = b;
  $('btn-detect-nav').disabled = b;
  $('btn-bench').disabled = b;
  $('btn-screen-file').disabled = b;
  $('btn-detect').textContent = b ? 'Screening…' : 'Screen: A · Simes · B';
  $('btn-detect-nav').disabled = b;
  if(b) lockConfig(); else unlockConfig();
}

async function detect(){
  const text = input.value.trim();
  if(STATE.running || benchRunning || fileJobRunning) return;
  if(text.split(/\s+/).length < 32){
    setProgress(0, 'Please paste at least 32 words.', true); progress.hidden = false;
    return;
  }
  if(text.length > 10000){
    setProgress(0, 'Text is too long: maximum 10,000 characters.', true); progress.hidden = false;
    return;
  }
  setBusy(true); setProgress(3, 'Queued…');
  try{
    const res = await fetch('/api/detect', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({ text, construction: 'both', alpha: STATE.alpha }),
    });
    const data = await res.json();
    if(!res.ok){ setProgress(0, (data.active_job ? data.error + ' · ' + data.active_job : data.error) || 'Request failed.', true); setBusy(false); return; }
    STATE.jobId = data.job_id;
    schedulePoll(poll, 'screen', 600);
  }catch(err){
    setProgress(0, 'Network error: is the server running?', true);
  } finally { if(!STATE.jobId) setBusy(false); }
}

let pollFailures = { screen:0, model:0, bench:0 };
function schedulePoll(fn, key, ms){
  Promise.resolve().then(fn).then(cont=>{
    if(cont === false) return;               // terminal: stop polling
    setTimeout(()=>schedulePoll(fn, key, ms), ms);
  }).catch(err=>{
    pollFailures[key] += 1;
    if(pollFailures[key] <= 5){
      setTimeout(()=>schedulePoll(fn, key, ms), 2000);
    } else {
      const msg = 'Connection problem: check that the server is running, then try again.';
      if(key === 'screen'){ setProgress(0, msg, true); setBusy(false); STATE.jobId = null; }
      if(key === 'model'){ setProgress(0, msg, true); setBusy(false); }
      if(key === 'bench'){ benchLabel.textContent = msg; benchLabel.classList.add('progress-error'); resetBenchButton(); }
      if(key === 'file'){ setFileError(msg); finishFile(); }
      pollFailures[key] = 0;
    }
  });
}
async function poll(){
  const {data: j} = await window.JobClient.get(STATE.jobId);
  pollFailures.screen = 0;
  if(j.status === 'done'){
    render(j.result);
    setProgress(100, `Done in ${j.result.elapsed_seconds}s · ${j.result.m} calibration documents`);
    setTimeout(()=>{ progress.hidden = true; }, 3000);
    setBusy(false); STATE.jobId = null;
    resultsSec.hidden = false;
    setTimeout(()=>resultsSec.scrollIntoView({behavior:'smooth'}), 250);
    return false;
  }
  if(j.status === 'error' || !j.status){
    setProgress(0, `Screening failed: ${j.error || 'job is no longer tracked (server restarted?)'}`, true);
    setBusy(false); STATE.jobId = null;
    return false;
  }
  const note = j.elapsed > 20 ? ' · first run loads the model, ~10s' : '';
  setProgress(STATUS_PCT[j.status] || 5, `${j.detail || j.status} · ${j.elapsed || 0}s${note}`);
  return true;
}

/* ── benchmark ── */
const benchProg = $('bench-progress'), benchFill = $('bench-fill'), benchLabel = $('bench-label');
let benchRunning = false;

async function runBenchmark(){
  if(benchRunning || STATE.running || fileJobRunning) return;
  benchRunning = true;
  lockConfig();
  $('btn-bench').disabled = true;
  $('btn-bench').textContent = 'Benchmarking…';
  benchProg.hidden = false; benchFill.style.width = '3%';
  benchLabel.classList.remove('progress-error');
  benchLabel.textContent = 'Queued…';
  try{
    const res = await fetch('/api/benchmark', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({ corpus: BENCH.corpus, n: BENCH.n }),
    });
    const data = await res.json();
    if(!res.ok){ benchLabel.textContent = (data.active_job ? data.error + ' · ' + data.active_job : data.error) || 'Request failed.'; benchLabel.classList.add('progress-error'); resetBenchButton(); return; }
    schedulePoll(()=>pollBenchmark(data.job_id), 'bench', 600);
  }catch(err){
    benchLabel.textContent = 'Network error: is the server running?';
    benchLabel.classList.add('progress-error');
    resetBenchButton();
  }
}
function resetBenchButton(){
  benchRunning = false;
  unlockConfig();
  $('btn-bench').disabled = false;
  $('btn-bench').textContent = 'Run benchmark';
}
async function pollBenchmark(jobId){
  const {data: j} = await window.JobClient.get(jobId);
  pollFailures.bench = 0;
  if(j.status === 'done'){
    renderBenchmark(j.result);
    benchFill.style.width = '100%';
    benchFill.parentElement.setAttribute('aria-valuenow', '100');
    benchLabel.textContent = `Done in ${j.result.elapsed_seconds}s · ${j.result.n} docs per class`;
    resetBenchButton();
    return false;
  }
  if(j.status === 'error' || !j.status){
    benchLabel.textContent = `Benchmark failed: ${j.error || 'job is no longer tracked (server restarted?)'}`;
    benchLabel.classList.add('progress-error');
    resetBenchButton();
    return false;
  }
  const pct = j.status === 'scoring' ? 70 : (j.status === 'downloading' ? 20 : 5);
  benchFill.style.width = pct + '%';
  benchFill.parentElement.setAttribute('aria-valuenow', String(pct));
  benchLabel.textContent = `${j.detail || j.status} · ${j.elapsed || 0}s`;
  return true;
}
function renderBenchmark(res){
  $('bench-table').hidden = false;
  $('bench-body').innerHTML = res.rows.map(row=>{
    const flagHtml = humanRateFlags(row, res.matched).map(f =>
      `<span title="${f.title.replace(/"/g, '&quot;')}"> ${f.text}</span>`).join('');
    const costCell = `<b>${row.mean_tokens_inspected}</b> (${row.mean_savings_pct}%, ${row.mean_actions} acts)`;
    const fut = (row.construction === 'B' && row.futility_human != null)
      ? ` · futility: human ${(row.futility_human_rate*100).toFixed(0)}%, AI ${(row.futility_ai_rate*100).toFixed(0)}%`
      : '';
    return `<tr>
      <td><b>${row.construction}</b></td>
      <td><b>${row.alpha}</b></td>
      <td><b>${(row.human_rate*100).toFixed(1)}%</b> (${row.human_alerts}/${row.n})${flagHtml}</td>
      <td><b>${(row.ai_rate*100).toFixed(1)}%</b> (${row.ai_alerts}/${row.n})</td>
      <td>${costCell} · vs ${row.construction === 'B' ? 'full 1,024-token route' : 'full budget'}${fut}</td>
      <td>${row.n}</td>
    </tr>`;
  }).join('');
  $('bench-note').textContent = interpretBenchmark(res);
  renderBenchmarkVerdict(res);
  renderBenchmarkInterpretation(res);
  const v = $('bench-verdict');
  (v.hidden ? $('bench-note') : v).scrollIntoView({behavior:'smooth'});
}

function closestStep(steps){
  let best = null;
  for(const s of steps){
    if(typeof s.p !== 'number' || Number.isNaN(s.p)) continue;
    if(best === null || s.p < best.p) best = s;
  }
  return best;
}
function interpretScreen(res, suf){
  const isA = suf === 'A', isB = suf === 'B', isS = suf === 'S';
  if(res.unprocessable){
    return `Unprocessable: ${res.gate_reason || 'document failed the validity gate'} — no conformal evidence was computed, so neither an alert nor a clear result may be issued. Refer to human review.`;
  }
  const steps = res.steps || [];
  const total = isS
    ? (res.n_actions ?? steps.length)
    : (isA ? (res.n_active ?? res.n_actions ?? steps.length) : (res.route_length || steps.length));
  if(res.alert){
    const hit = steps.find(s => s.alert);
    if(isA && hit) return `Alert: ${hit.detector}@${hit.budget}, p ${fmt(hit.p)} vs bound ${hit.threshold.toFixed(4)}. Stopped after ${steps.length} of ${total} actions.`;
    if(isB && hit) return `Alert at step ${hit.t} of ${total}: p ${fmt(hit.p)} vs bound ${res.alpha.toFixed(2)}. Read ${res.tokens_inspected} of ${res.tokens_full} tokens.`;
    if(isS && hit) return `Simes alert at rank k = ${hit.t} of ${total}: p ${fmt(hit.p)} vs corrected bound ${hit.threshold.toFixed(4)} (α/H_K = ${(res.level || 0).toFixed(5)}). Every rank was evaluated.`;
  }
  const best = closestStep(steps);
  const where = best ? `${best.detector}@${best.budget}, p ${fmt(best.p)}` : 'no scored actions';
  const bound = isB
    ? res.alpha.toFixed(2)
    : (best ? best.threshold.toFixed(4) : res.alpha.toFixed(2));
  if(isS) return `No Simes crossing in ${steps.length} of ${total} ranks. Closest: ${where} vs bound ${bound}.`;
  if(isA) return `No crossing in ${steps.length} of ${total} actions. Closest: ${where} vs bound ${bound}.`;
  const fut = res.stopped_futility ? ' Futility rule stopped the route early.' : '';
  const att = res.attested_at != null
    ? ` Complete maximum attained at step ${res.attested_at}${res.attested_executed ? '' : ' (beyond the executed prefix)'}; complete Mπ = ${fmt(res.complete_max)}.`
    : '';
  return `No crossing in ${steps.length} of ${total} steps. Closest: ${where} vs bound ${bound}. Read ${res.tokens_inspected} of ${res.tokens_full} tokens.${fut}${att}`;
}
function alphaExceeds(n, k, alpha){
  const exp = n * alpha;
  const sd = Math.sqrt(Math.max(n * alpha * (1 - alpha), 1e-12));
  return k > exp + 2 * sd;
}
function interpretBenchmark(res){
  const lines = [];
  lines.push(`Corpus: ${res.corpus} (calibration: ${res.calibration_corpus || 'unknown'}).`);
  if(res.matched === false){
    lines.push(`Cross-domain run: human rates estimate α + shift, not α. Rerun with matching corpora for a validity check.`);
  }
  lines.push(['ccnews','cnn','pubmed','binoc-all'].includes(res.corpus)
    ? 'Binoculars corpus, falcon-7b generations.'
    : ['raid','detectrl','realdet'].includes(res.corpus)
      ? 'Deck-recommended corpus (RAID, DetectRL-X, or RealDet).'
      : 'Candidate corpus loaded from the registry; treat a mismatched-calibration run as a domain probe.');
  for(const row of res.rows){
    const over = res.matched === false ? false : alphaExceeds(row.n, row.human_alerts, row.alpha);
    const sep = row.ai_rate - row.human_rate;
    const sepWord = sep >= 0.2 ? 'clear separation' : (sep >= 0.05 ? 'weak separation' : 'no separation');
    const boundWord = res.matched === false ? ', descriptive only' : (over ? ', above the bound' : ', inside the bound');
    lines.push(`${row.construction} α=${row.alpha}: humans ${row.human_alerts}/${row.n}${boundWord}; AI ${row.ai_alerts}/${row.n} flagged, ${sepWord}.`);
  }
  if(res.paired && res.paired.length){
    lines.push(res.paired.map(p=>{
      const diff = p.power_diff ?? p.power_diff_A_minus_B;
      const lower = p.power_diff_lower_95;
      const ratio = p.cost_ratio_right_over_left ?? p.cost_ratio_B_over_A;
      const label = p.comparison || 'A_minus_B';
      return `α=${p.alpha} ${label}: paired power diff ${(diff*100).toFixed(1)}pts ` +
             `(95% lower bound ${(lower*100).toFixed(1)}pts), cost ratio ${(ratio*100).toFixed(0)}%.`;
    }).join('  '));
  }
  lines.push('Study bar: ≥20% cheaper at the same α, paired power lower bound above −0.02.');
  return lines.join(' ');
}
/* ── verdict cards: plain-language decision aids ── */
function vTick(kind, html){
  const icon = kind === 'ok' ? '✓' : kind === 'warn' ? '!' : kind === 'bad' ? '×' : 'i';
  return `<li class="vt-${kind}"><span class="verdict-tick ${kind}">${icon}</span><span>${html}</span></li>`;
}
function closestApproach(panel){
  const steps = panel.steps || [];
  let best = null;
  for(const s of steps){
    if(typeof s.p !== 'number' || Number.isNaN(s.p)) continue;
    const thr = s.threshold || panel.alpha;
    if(!(thr > 0)) continue;
    const ratio = s.p / thr;
    if(best === null || ratio < best.ratio) best = {step: s, ratio};
  }
  return best;
}
function humanRateFlags(row, matched){
  const flags = [];
  if(row.resolution_ok === false){
    flags.push({text: `· cannot reject at this α (needs m ≥ ${row.m_required})`,
      title: 'Calibration too small for a non-empty rejection region at this α.'});
  }
  if(matched === false) return flags;
  const hr = row.human_rate, al = row.alpha, diff = hr - al;
  const over = alphaExceeds(row.n, row.human_alerts, al);
  const farAbove = Math.abs(diff) >= 0.12 || (hr >= 2 * al && diff >= 0.03);
  const farBelow = hr < al && (Math.abs(diff) >= 0.12 || hr <= al * 0.5);
  if(over){
    flags.push({text: '· above bound',
      title: 'Human alert rate exceeds the binomial bound under nominal α.'});
  } else if(farBelow){
    flags.push({text: '· far below nominal α',
      title: 'Human alert rate sits far below nominal α.'});
  } else if(farAbove){
    flags.push({text: '· far from nominal α',
      title: 'Human alert rate differs from nominal α substantially.'});
  }
  return flags;
}
function renderScreenVerdict(res){
  const A = res.A, B = res.B, S = res.S;
  const card = $('screen-verdict');
  if(!A || !B){ card.hidden = true; return; }

  // Validity gate: scoring never ran, so no path may alert or acquit.
  const un = [A, S, B].filter(p => p && p.unprocessable);
  if(un.length){
    $('sv-badge').textContent = 'needs human review';
    $('sv-badge').className = 'verdict-badge referral';
    $('sv-lead').textContent = `Unprocessable at α = ${res.alpha}: the document never reached the validity gate.`;
    $('sv-list').innerHTML = [
      vTick('info', `<b>${esc(un[0].gate_reason || 'Failed the validity gate')}.</b>`),
      vTick('info', 'A, Simes, and B all return the explicit unprocessable outcome — no score, no rank, so neither <b>flag</b> nor <b>no alert</b> may be issued.'),
      vTick('info', 'The gate is deterministic and pre-scoring: it never consumes α and never triggers on a scored document.'),
    ].join('');
    $('sv-action').innerHTML = '<span class="va-label">What to do</span>Read or revise the document yourself; the tool only scores text that reaches the word minimum.';
    card.hidden = false;
    return;
  }
  const aAlert = !!A.alert, bAlert = !!B.alert, sAlert = S ? !!S.alert : null;
  const aOk = !!A.resolution_ok, bOk = !!B.resolution_ok;
  const ticks = [];
  let badge, cls, lead, action;
  if(aAlert && bAlert){
    badge = 'flag for review'; cls = 'bad';
    lead = `Flag for review: the text is statistically unusual relative to the human reference at α = ${res.alpha}.`;
    ticks.push(vTick('warn', '<b>A and B agree</b> — an action crossed its bound on both inspection paths.'));
    action = 'Flag the document for human review. An alert is a statistical departure from the human reference, not proof of AI authorship.';
  } else if(!aAlert && !bAlert){
    if(aOk && bOk){
      badge = 'no alert'; cls = 'good';
      lead = `No flag at α = ${res.alpha}: the text is not unusual enough to alert.`;
      ticks.push(vTick('ok', '<b>A and B agree</b> — no action crossed its bound.'));
      ticks.push(vTick('ok', `Both are <b>resolvable</b> at m = ${A.m}${A.n_active != null && A.n_active < A.n_actions ? ` (A: ${A.n_active} active actions, w = ${A.w})` : ''} (A needs ≥ ${A.m_required}, B needs ≥ ${B.m_required}).`));
      action = 'No flag at this α. Non-rejection does not certify human authorship — it means insufficient evidence to alert.';
    } else {
      if(!aOk){ badge = 'no alert (A structural)'; }
      if(!bOk){ badge = badge || 'no alert (B structural)'; }
      if(!aOk && !bOk) badge = 'no alert (structural)';
      cls = 'mixed';
      lead = `No flag, but ${!aOk && !bOk ? 'neither construction' : (!aOk ? 'Construction A' : 'Construction B')} cannot reject at this α with m = ${A.m}; read this as unresolved, not as evidence of human authorship.`;
      if(!aOk) ticks.push(vTick('warn', `A cannot reject at this α (needs m ≥ ${A.m_required}${A.n_active != null ? `, active w = ${A.w}` : ''}); clear under A is <b>structurally unresolvable</b>.`));
      else ticks.push(vTick('ok', `A is resolvable${A.n_active != null ? ` with ${A.n_active} active action${A.n_active === 1 ? '' : 's'} (w = ${A.w})` : ''} (needs m ≥ ${A.m_required}).`));
      if(!bOk) ticks.push(vTick('warn', `B needs m ≥ <b>${B.m_required}</b> at α = ${B.alpha}; clear under B is <b>structurally unresolvable</b>.`));
      else ticks.push(vTick('ok', `B is resolvable (needs m ≥ ${B.m_required}).`));
      const need = Math.max(aOk ? 0 : A.m_required, bOk ? 0 : B.m_required);
      const who = !aOk && !bOk ? 'A and B' : (!aOk ? 'A' : 'B');
      action = `Rebuild the calibration with m ≥ ${need} before treating a clear result under ${who} as meaningful at this α.`;
    }
  } else {
    badge = 'mixed signal'; cls = 'mixed';
    lead = (aAlert ? 'Construction A alerts; Construction B does not.' : 'Construction B alerts; Construction A does not.')
      + (S ? (sAlert ? ' Simes alerts.' : ' Simes clears.') : '');
    ticks.push(vTick('warn', '<b>A and B disagree</b> — the two decision rules read the document differently.'));
    if(!aOk) ticks.push(vTick('warn', `A cannot reject at this α (needs m ≥ ${A.m_required}, m = ${A.m}).`));
    if(!bOk) ticks.push(vTick('warn', `B cannot reject at this α (needs m ≥ ${B.m_required}, m = ${B.m}).`));
    action = aAlert
      ? 'Soft signal: prefer human review over a hard call — A’s registered family can fire where the complete path does not.'
      : 'Soft signal: prefer human review over a hard call — B’s path rank alerted where A’s per-action bounds did not.';
  }
  for(const [name, panel, alert] of [['A', A, aAlert], ['B', B, bAlert]]){
    if(alert) continue;
    const best = closestApproach(panel);
    if(!best) continue;
    const near = best.ratio <= 3;
    const where = `${best.step.detector}@${best.step.budget}, p ${fmt(best.step.p)} / bound ${(+best.step.threshold).toFixed(4)}`;
    ticks.push(near
      ? vTick('warn', `Closest on <b>${name}</b>: ${where} — ratio ${best.ratio.toFixed(1)}× (≤3×, a near miss).`)
      : vTick('info', `Closest on <b>${name}</b>: ${where} — ratio ${best.ratio.toFixed(1)}×.`));
  }
  if(B.stopped_futility && !B.alert){
    ticks.push(vTick('info', 'B stopped early on the <b>futility rule</b> — route halted before full length, no crossing.'));
  }
  if(B.attested_at != null){
    ticks.push(vTick('info', `B attestation <b>τ* = ${B.attested_at}</b>: the executed prefix first reached the complete M<sub>π</sub> there${B.attested_executed ? '' : ' (beyond the executed prefix, a diagnostic only)'}${B.complete_max != null ? ` · M<sub>π</sub> = ${fmt(B.complete_max)}` : ''}.`));
  }
  if(S){
    const sOk = !!S.resolution_ok;
    if(sAlert){
      const hit = (S.steps || []).find(s => s.alert);
      ticks.push(vTick('ok', `<b>Simes alerts</b> at rank k = ${hit ? hit.t : '?'}: p ${hit ? fmt(hit.p) : '?'} ≤ ${(hit ? hit.threshold : 0).toFixed(4)} (α/H<sub>K</sub> = ${(S.level || 0).toFixed(5)}, m ≥ ${S.m_required}).`));
    } else if(sOk){
      ticks.push(vTick('info', `<b>Simes clears</b> — all ${S.n_evaluated ?? (S.steps || []).length} ranks evaluated at level ${(S.level || 0).toFixed(5)}; resolvable (needs m ≥ ${S.m_required}).`));
    } else {
      ticks.push(vTick('warn', `<b>Simes cannot reject</b> at this α with m = ${S.m} (needs m ≥ ${S.m_required} after the H<sub>K</sub> correction) — clear under Simes is structurally unresolvable.`));
    }
    const anyAB = aAlert || bAlert;
    if(sAlert && !anyAB){
      ticks.push(vTick('warn', '<b>Simes alerts where A and B do not</b> — the ranked family reads the same score table differently; treat as a soft signal for review.'));
    } else if(!sAlert && anyAB){
      ticks.push(vTick('warn', '<b>Simes clears while A or B alerts</b> — the ranked family did not cross; treat the disagreement as a soft signal for review.'));
    } else {
      ticks.push(vTick('ok', '<b>Simes agrees with the A/B read</b> on this document.'));
    }
  }
  const sl = res.slop;
  if(sl && sl.total > 0 && sl.density_per_100 >= 3){
    ticks.push(vTick('warn', `Style markers: ${sl.total} hit(s), <b>${sl.density_per_100} per 100 words</b> — surface signal that strengthens a review case.`));
  } else if(sl && sl.total > 0){
    ticks.push(vTick('info', `Style markers: ${sl.total} hit(s), ${sl.density_per_100} per 100 words — use alongside the p-values, not alone.`));
  }
  if(res.sampling && res.sampling.mode === 'random_window'){
    ticks.push(vTick('warn', '<b>Random-window view</b> is exploratory: calibration is prefix-based, so nominal α does not apply to this window.'));
  }
  if(res.file && res.file.truncated){
    ticks.push(vTick('warn', `Document truncated to the 10,000-character cap (${res.file.n_words} of ${res.file.original_words} words scored).`));
  }
  $('sv-badge').textContent = badge;
  $('sv-badge').className = 'verdict-badge ' + cls;
  $('sv-lead').textContent = lead;
  $('sv-list').innerHTML = ticks.join('');
  $('sv-action').innerHTML = '<span class="va-label">What to do</span>' + action;
  card.hidden = false;
}
function renderBenchmarkVerdict(res){
  const ticks = [];
  const rows = res.rows || [];
  const paired = res.paired || [];
  const crossDomain = res.matched === false;
  let worst = 0;
  const push = (kind, html) => {
    ticks.push(vTick(kind, html));
    if(kind === 'bad') worst = 2;
    else if(kind === 'warn' && worst < 1) worst = 1;
  };

  if(crossDomain){
    push('warn', `<b>Cross-domain run</b>: calibration on ${esc(String(res.calibration_corpus || 'unknown'))}, eval on ${esc(String(res.corpus))}. Human rates estimate α + distribution shift, not α — not a validity check.`);
  } else {
    push('ok', `Matched corpora (calibration and eval both ${esc(String(res.corpus))}): human rates check validity against nominal α.`);
  }

  const unres = rows.filter(r => r.resolution_ok === false);
  if(unres.length){
    const byC = {};
    for(const r of rows){
      const s = byC[r.construction] || (byC[r.construction] = {ok: 0, bad: 0, alphas: [], mreq: null});
      if(r.resolution_ok) s.ok++;
      else { s.bad++; s.alphas.push(r.alpha); if(s.mreq == null || r.m_required > s.mreq) s.mreq = r.m_required; }
    }
    for(const c of Object.keys(byC).sort()){
      const s = byC[c];
      if(!s.bad) continue;
      if(s.ok === 0){
        push('bad', `<b>Construction ${c}</b> is structurally unresolvable at every α on this run (m = ${res.m}, needs m ≥ ${s.mreq} there). Raise calibration size so a positive-weight subset can reject.`);
      } else {
        push('warn', `Construction ${c} cannot reject at α = ${s.alphas.join(', ')} with m = ${res.m} (needs m ≥ ${s.mreq} there).`);
      }
    }
  } else {
    push('ok', `All rows resolvable: m = ${res.m} ≥ required for every construction × α on this run.`);
  }

  if(!crossDomain && rows.length){
    const over = rows.filter(r => alphaExceeds(r.n, r.human_alerts, r.alpha));
    const far = rows.filter(r => !alphaExceeds(r.n, r.human_alerts, r.alpha) && (
      Math.abs(r.human_rate - r.alpha) >= 0.12 ||
      (r.human_rate >= 2 * r.alpha && r.human_rate - r.alpha >= 0.03)));
    if(over.length){
      for(const r of over.slice(0, 2)){
        push('bad', `<b>${r.construction} α=${r.alpha}</b>: human alert rate ${(r.human_rate * 100).toFixed(1)}% (${r.human_alerts}/${r.n}) is <b>above the bound</b> — control violated beyond sampling noise.`);
      }
      if(over.length > 2) push('bad', `${over.length - 2} more rows are above the bound; see the table.`);
    } else if(far.length){
      for(const r of far.slice(0, 2)){
        push('warn', `<b>${r.construction} α=${r.alpha}</b>: human alert rate ${(r.human_rate * 100).toFixed(1)}% (${r.human_alerts}/${r.n}) is <b>far from nominal α=${r.alpha}</b>.`);
      }
      if(far.length > 2) push('warn', `${far.length - 2} more rows are far from nominal α; see the table.`);
    } else {
      const maxRow = rows.reduce((a, b) => b.human_rate > a.human_rate ? b : a);
      push('ok', `Human alert rates stay inside the sampling bound on all ${rows.length} matched rows (max ${(maxRow.human_rate * 100).toFixed(1)}% at ${maxRow.construction} α=${maxRow.alpha}).`);
      const conservative = rows.filter(r => r.alpha > 0 && r.human_rate <= r.alpha * 0.5).length;
      if(conservative) push('info', `${conservative} of ${rows.length} rows sit at or below half of α (conservative, not a violation).`);
    }
  }

  const resolvable = rows.filter(r => r.resolution_ok !== false);
  if(resolvable.length){
    const bRows = resolvable.filter(r => r.construction === 'B');
    const pool = bRows.length ? bRows : resolvable;
    const near05 = pool.reduce((best, r) => Math.abs(r.alpha - 0.05) < Math.abs(best.alpha - 0.05) ? r : best);
    const sep = near05.ai_rate - near05.human_rate;
    const where = `${near05.construction} α=${near05.alpha}: AI ${(near05.ai_rate * 100).toFixed(0)}% vs human ${(near05.human_rate * 100).toFixed(0)}% → ${(sep * 100).toFixed(1)}pts`;
    if(crossDomain){
      if(sep >= 0.2) push('info', `Descriptive separation on the primary row: ${where}. Calibration and eval corpora differ, so this is a stress signal, not a validity check.`);
      else if(sep >= 0.05) push('warn', `Weak descriptive separation on the primary row: ${where}.`);
      else push('warn', `No usable separation on the primary row: ${where}.`);
    } else if(sep >= 0.2) push('ok', `Primary separation holds (${where}).`);
    else if(sep >= 0.05) push('warn', `Weak primary separation (${where}).`);
    else push('bad', `No usable primary separation (${where}).`);
  }

  if(res.n){
    push('info', `n = ${res.n} docs per class → rates move in ${(100 / res.n).toFixed(1)}-point steps; small n makes α proximity coarse.`);
  }

  const primary = paired.filter(p => p.comparison === 'B_minus_fixed' || p.power_diff_B_minus_fixed != null);
  const secondary = paired.filter(p => p.comparison === 'A_minus_B' || p.power_diff_A_minus_B != null);
  const primaryPass = [], primaryFail = [], secondaryFail = [];
  if(primary.length){
    const parts = [];
    for(const p of primary.slice().sort((a, b) => a.alpha - b.alpha)){
      const diff = p.power_diff_B_minus_fixed ?? p.power_diff;
      const lower = p.power_diff_lower_95;
      const ratio = p.cost_ratio_B_over_fixed ?? p.cost_ratio_right_over_left;
      if(ratio == null || lower == null) continue;
      const costOk = ratio <= 0.8, powOk = lower > -0.02;
      const pass = costOk && powOk;
      (pass ? primaryPass : primaryFail).push(p.alpha);
      const why = [];
      if(!costOk) why.push(`cost ${(ratio * 100).toFixed(2)}% > 80%`);
      if(!powOk) why.push(`power LB ${(lower * 100).toFixed(1)}pts ≤ −2pts`);
      parts.push(`α=${p.alpha}: ${(ratio * 100).toFixed(2)}% of fixed cost, power LB ${(lower * 100).toFixed(1)}pts → ${pass ? 'pass' : `fail (${why.join('; ')})`}`);
    }
    if(parts.length){
      if(crossDomain) push('info', `Primary B-vs-fixed (descriptive; calibration differs): ${parts.join('; ')}.`);
      else if(primaryFail.length === parts.length) push('bad', `Primary B-vs-fixed fails at every α: ${parts.join('; ')}.`);
      else if(primaryFail.length) push('warn', `Primary B-vs-fixed passes at α=${primaryPass.join(', ')} and fails at α=${primaryFail.join(', ')}: ${parts.join('; ')}.`);
      else push('ok', `Primary B-vs-fixed passes at every α: ${parts.join('; ')}.`);
    }
  }
  if(secondary.length){
    const parts = [];
    for(const p of secondary.slice().sort((a, b) => a.alpha - b.alpha)){
      const diff = p.power_diff_A_minus_B ?? p.power_diff;
      const lower = p.power_diff_lower_95;
      const ratio = p.cost_ratio_B_over_A ?? p.cost_ratio_right_over_left;
      if(ratio == null || lower == null) continue;
      const se = (diff - lower) / 1.644854;
      const lowerBminusA = -(diff + 1.644854 * se);
      const costOk = ratio <= 0.8, powOk = lowerBminusA > -0.02;
      const pass = costOk && powOk;
      if(!pass) secondaryFail.push(p.alpha);
      const why = [];
      if(!costOk) why.push(`cost ${(ratio * 100).toFixed(2)}% > 80%`);
      if(!powOk) why.push(`B−A power LB ${(lowerBminusA * 100).toFixed(1)}pts ≤ −2pts`);
      parts.push(`α=${p.alpha}: ${(ratio * 100).toFixed(2)}% of A cost, B−A power LB ${(lowerBminusA * 100).toFixed(1)}pts${pass ? '' : ` → fail (${why.join('; ')})`}`);
    }
    if(parts.length){
      if(crossDomain) push('info', `Secondary B-vs-A (descriptive; calibration differs): ${parts.join('; ')}.`);
      else if(secondaryFail.length === parts.length) push('warn', `Secondary B-vs-A does not clear at any α: ${parts.join('; ')}.`);
      else if(secondaryFail.length) push('warn', `Secondary B-vs-A fails at α=${secondaryFail.join(', ')}: ${parts.join('; ')}.`);
      else push('ok', `Secondary B-vs-A clears at every α: ${parts.join('; ')}.`);
    }
  }
  if(!primary.length && !secondary.length){
    push('info', 'No paired efficiency comparison was produced for this run.');
  }

  let lead;
  if(crossDomain){
    lead = 'Cross-domain stress run: human rates and efficiency readings are descriptive, not matched-calibration validity checks.';
  } else if(worst === 2){
    lead = 'Validity or structure failed — fix the items below before reading power numbers.';
  } else if(primaryFail.length && primaryPass.length){
    lead = `Primary B-vs-fixed passes at α=${primaryPass.join(', ')} but fails at α=${primaryFail.join(', ')} — read the per-α rows, not one aggregate.`;
  } else if(primaryFail.length){
    lead = 'The primary B-vs-fixed criterion does not pass at this configuration — fix the flagged items before reading power numbers.';
  } else if(secondaryFail.length && primaryPass.length){
    lead = `Primary B-vs-fixed passes at α=${primaryPass.join(', ')}, but the secondary B-vs-A efficiency check fails at α=${secondaryFail.join(', ')}.`;
  } else if(worst === 1){
    lead = 'Some checks need attention — read the items below with the table.';
  } else {
    lead = 'Checks pass: human rates stay near α, the primary separation holds, and B-vs-fixed clears where paired rows are available.';
  }

  let action;
  if(crossDomain){
    action = 'Treat this as a domain-sensitivity probe. For a validity check, calibrate on this corpus and rerun; do not read human rates as α.';
  } else if(worst === 2){
    action = 'Rerun with matching calibration/eval corpora and/or a larger m before treating AI rates as power at this configuration.';
  } else if(primaryFail.length && primaryPass.length){
    action = 'Read the table by α: the primary criterion passes at some α and fails at others. Do not average a passing and a failing α into one number.';
  } else if(primaryFail.length){
    action = 'The primary B-vs-fixed criterion fails here; use the table to see whether cost or paired power is the binding limb, then rerun after fixing that configuration.';
  } else if(secondaryFail.length && primaryPass.length){
    action = 'Primary criterion passes. Report the B-vs-A secondary shortfall as a cost caveat, not as a validity problem.';
  } else if(worst === 1){
    action = 'Treat aggregate rates as directional only: note which checks are flagged before drawing conclusions about detection quality.';
  } else {
    action = 'Safe to read AI alert rates as empirical power for this corpus, and B’s cost vs A as a matched-error comparison.';
  }

  const badge = crossDomain ? 'cross-domain' : (worst === 2 ? 'issues found' : worst === 1 ? 'mixed' : 'checks pass');
  const cls = crossDomain ? 'mixed' : (worst === 2 ? 'bad' : worst === 1 ? 'mixed' : 'good');
  $('bv-badge').textContent = badge;
  $('bv-badge').className = 'verdict-badge ' + cls;
  $('bv-lead').textContent = lead;
  $('bv-list').innerHTML = ticks.join('');
  $('bv-action').innerHTML = '<span class="va-label">What to do</span>' + action;
  $('bench-verdict').hidden = false;
}
/* ── render ── */
function fmt(x){
  if(x === null || x === undefined || Number.isNaN(x)) return 'n/a';
  const a = Math.abs(x);
  if(a >= 1000) return x.toFixed(0);
  if(a >= 100) return x.toFixed(1);
  if(a >= 10) return x.toFixed(2);
  return x.toFixed(3);
}
function renderPanel(res, suf){
  const isA = suf === 'A', isB = suf === 'B', isS = suf === 'S';
  const v = res.verdict, lv = LEVELS[v.level];
  $(`label-${suf}`).textContent = v.label;
  $(`dot-${suf}`).style.background = lv.color;
  $(`note-${suf}`).textContent = v.note;
  const bad = !!res.unprocessable;
  $(`badge-${suf}`).textContent = bad ? 'unprocessable' : (res.alert ? 'alert' : 'no alert');
  $(`badge-${suf}`).className = 'badge ' + (bad ? 'badge-warn' : (res.alert ? 'badge-alert' : 'badge-clear'));

  $(`meta-${suf}`).innerHTML =
    `<span class="meta-chip">α <b>${res.alpha}</b></span>` +
    (isS && res.level != null
      ? `<span class="meta-chip">level α/H<sub>K</sub> <b>${(+res.level).toFixed(5)}</b> · H<sub>K</sub> <b>${(res.harmonic || 0).toFixed(3)}</b></span>`
      : '') +
    `<span class="meta-chip">m <b>${res.m}</b></span>` +
    `<span class="meta-chip">m required for rejection <b>${res.m_required}</b> · ${res.resolution_ok ? 'resolvable' : 'not resolvable'}</span>` +
    `<span class="meta-chip">tokens inspected <b>${res.tokens_inspected}</b> of ${res.tokens_full}${bad ? ' · not scored' : ` · ${res.tokens_saved_pct}% saved`}</span>` +
    `<span class="meta-chip">actions executed <b>${res.actions_executed}</b></span>` +
    (isA ? `<span class="meta-chip">active <b>${res.n_active ?? res.steps.length}</b>/${res.n_actions} · w = ${res.w != null ? res.w.toFixed(4) : ('1/' + res.steps.length)}</span>` : '') +
    (isS ? `<span class="meta-chip">ranks evaluated <b>${res.n_evaluated ?? res.steps.length}</b>/${res.n_actions} · exhaustive</span>` : '') +
    (isB && res.attested_at != null
      ? `<span class="meta-chip">attested at step <b>${res.attested_at}</b>${res.attested_executed ? '' : ' (beyond executed prefix)'}</span>`
      : '') +
    (!isS && res.stopped_futility ? `<span class="meta-chip">futility stop <b>yes</b></span>` : '') +
    (bad ? `<span class="meta-chip">gate <b>${esc(res.gate_reason || 'validity gate')}</b></span>` : '');

  const firstHit = res.steps.findIndex(s => s.alert);
  const rows = res.steps.map((s, idx)=>{
    let extra;
    if(isB){
      extra = `<td>${fmt(s.partial_max)}</td>`;
    } else {
      extra = '';
    }
    const bound = (isA || isS) ? s.threshold.toFixed(4) : res.alpha.toFixed(2);
    // Simes decides at the first crossing (k*); later ranks are informational.
    const decisive = isS ? (idx === firstHit) : s.alert;
    const badge = s.alert
      ? (isS && !decisive
          ? '<span class="badge badge-step-ok">beyond k*</span>'
          : '<span class="badge badge-step-alert">alert</span>')
      : (isB && s.attested)
        ? '<span class="badge badge-warn">attested</span>'
        : (isB && s.t === res.steps[res.steps.length-1].t && res.stopped_futility)
          ? '<span class="badge badge-warn">futility stop</span>'
          : '<span class="badge badge-step-ok">ok</span>';
    return `<tr class="${decisive ? 'hit' : ''}">
      <td><b>${s.t}</b></td>
      <td>${s.detector}</td>
      <td>${s.budget}</td>
      <td>${fmt(s.score)}</td>
      ${extra}
      <td><b>${fmt(s.p)}</b><span class="cell-sub">≤ ${bound}</span></td>
      <td>${badge}</td>
    </tr>`;
  }).join('');
  $(`body-${suf}`).innerHTML = rows;

  const saved = res.tokens_saved_pct || 0;
  const insp = res.tokens_inspected || 0;
  const full = res.tokens_full || 1;
  const num = $(`savings-num-${suf}`);
  if (bad) {
    num.textContent = 'n/a';
    num.className = 'savings-num off';
    $(`savings-fill-${suf}`).style.width = '0%';
    $(`savings-sub-${suf}`).textContent = 'Not scored: document failed the validity gate.';
  } else {
    num.textContent = saved + '%';
    num.className = 'savings-num ' + ((isA || isS) ? 'off' : (saved > 0 ? 'on' : 'off'));
    $(`savings-fill-${suf}`).style.width = Math.max(0, Math.min(100, saved)) + '%';
    $(`savings-sub-${suf}`).textContent = isA
      ? `Inspected ${insp} of ${full} tokens (full-budget baseline for the savings comparison).`
      : isS
        ? `Simes ranks every registered action on one score table: ${insp} of ${full} tokens, ${res.n_evaluated ?? res.steps.length}/${res.n_actions} actions — no early exit by design.`
        : `Inspected ${insp} of ${full} tokens${saved > 0 ? `, ${saved}% fewer than the full route` : ''}.`;
  }

  $(`foot-${suf}`).textContent = interpretScreen(res, suf);
}
const MARK_COLORS = { opener:'#f59e0b', filler:'#22d3ee', jargon:'#af52de',
  structure:'#f43f5e', meta:'#5856d6', passive:'#8e8e93', phrase:'#22d3ee', emdash:'#d6a800',
  trigger:'#ff9f0a', rare_phrase:'#bf5af2', register:'#64d2ff', formal:'#8e8e93',
  hedge:'#ffd60a', discourse:'#5e5ce6', determiner:'#32ade6', artifact:'#ff453a',
  typography:'#ff9f0a', cluster:'#ff9f0a' };
const MARK_LABELS = { opener:'throat-clearing opener', filler:'filler / emphasis crutch', jargon:'business jargon',
  structure:'formulaic structure', meta:'meta-commentary', passive:'passive construction', phrase:'AI phrasing', emdash:'em dash',
  trigger:'Turnitout AI trigger', rare_phrase:'thesaurus phrase', register:'rare synonym', formal:'formal register',
  hedge:'injected hedge', discourse:'rotated discourse marker', determiner:'determiner swap', artifact:'Unicode artifact',
  typography:'unusual space', cluster:'evidence cluster' };

function esc(s){ return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;'); }

function renderMarked(res){
  const sl = res.slop;
  const show = res.text && sl && sl.spans && sl.spans.length > 0;
  $('btn-marked').hidden = !show;
  if(!show){ $('marked-card').hidden = true; return; }

  // legend: categories actually present
  const cats = [...new Set(sl.spans.map(s=>s.category))];
  $('marked-legend').innerHTML = cats.map(c=>
    `<span><span class="marked-dot" style="background:${MARK_COLORS[c] || '#22d3ee'}"></span>${MARK_LABELS[c] || c}</span>`
  ).join('');

  // spans sorted; drop overlaps (keep first), build highlighted HTML
  const spans = [...sl.spans].sort((a,b)=>a.start-b.start || b.end-a.end);
  const kept = [];
  let lastEnd = -1;
  for(const sp of spans){
    if(sp.start < lastEnd) continue;
    kept.push(sp);
    lastEnd = Math.max(lastEnd, sp.end);
  }
  let out = '';
  let pos = 0;
  for(const sp of kept){
    out += esc(res.text.slice(pos, sp.start));
    out += `<mark class="mark-${sp.category}" title="${esc(sp.name)} (${MARK_LABELS[sp.category] || sp.category})">` +
           esc(res.text.slice(sp.start, sp.end)) + '</mark>';
    pos = sp.end;
  }
  out += esc(res.text.slice(pos));
  $('marked-body').innerHTML = out;
  $('marked-card').hidden = true;
  $('btn-marked').textContent = 'Show style markers';
}

$('btn-marked').addEventListener('click', ()=>{
  const card = $('marked-card');
  card.hidden = !card.hidden;
  $('btn-marked').textContent = card.hidden ? 'Show style markers' : 'Hide style markers';
  if(!card.hidden) card.scrollIntoView({behavior:'smooth'});
});
$('btn-marked-close').addEventListener('click', ()=>{
  $('marked-card').hidden = true;
  $('btn-marked').textContent = 'Show style markers';
});
$('btn-copy-result').addEventListener('click', copyResultSummary);
$('btn-download-result').addEventListener('click', downloadResultJson);

/* ── interpretation textbox: writing-style tabs ── */
const INTERP_STYLES = {
  apa:     {note:'APA 7th ed. — author–date in-text citation, sentence case, hedged evidential claims.'},
  mla:     {note:'MLA 9th ed. — author–page in-text citation, present-tense analytical voice, works-cited entry.'},
  chicago: {note:'Chicago 17th ed., notes & bibliography — numbered note plus a bibliography entry.'},
  ieee:    {note:'IEEE — bracketed numeric citation, terse passive voice, numbered reference list.'}
};

function interpNum(x, style){
  if(x == null || isNaN(+x)) return '—';
  const s = (+x).toFixed(3);
  return style === 'apa' ? s.replace(/^0\./, '.') : s;
}
function interpAlpha(x, style){
  const s = String(x);
  return style === 'apa' ? s.replace(/^0\./, '.') : s;
}
function interpClosest(steps){
  if(!steps || !steps.length) return null;
  return steps.slice().sort((a, b)=>(a.p / (a.threshold || 1)) - (b.p / (b.threshold || 1)))[0];
}

function interpFacts(res, style){
  const N = x => interpNum(x, style);
  const ALPHA = interpAlpha(res.alpha, style);
  const words = res.file ? res.file.n_words
    : (res.text ? res.text.trim().split(/\s+/).filter(Boolean).length : 0);
  const meta = {
    words, alpha: ALPHA, m: res.m,
    model: MODEL_LABELS[STATE.model] || STATE.model,
    corpus: STATE.corpus || 'realdet',
    docName: res.file ? res.file.name : null
  };
  const a = res.A || {}, s = res.S || {}, b = res.B || {};
  if(a.unprocessable) return {un:true, meta, words};
  const aHit = a.steps ? (a.steps.find(x=>x.alert) || null) : null;
  const aNear = aHit || interpClosest(a.steps);
  const sHit = s.steps ? (s.steps.find(x=>x.alert) || null) : null;
  const sNear = sHit || interpClosest(s.steps);
  const bHit = b.steps ? (b.steps.find(x=>x.alert) || null) : null;
  const bNear = bHit || interpClosest(b.steps);
  const K = s.n_actions || a.n_actions || 'K';
  const aCore = a.alert
    ? `flagged the document at ${aNear.detector}@${aNear.budget}, p = ${N(aNear.p)}, below its adjusted bound ${N(aNear.threshold)}`
    : `did not flag the document (closest p = ${N(aNear && aNear.p)} against bound ${N(aNear && aNear.threshold)})`;
  const sCore = s.alert
    ? `rejected at ordered rank k = ${sHit.t} of K = ${K}, p = ${N(sHit.p)} against the corrected bound ${N(sHit.threshold)} (level \u03b1/H_K = ${N(s.level)})`
    : `rejected none of the ${K} ordered ranks (closest p = ${N(sNear && sNear.p)} against ${N(sNear && sNear.threshold)})`;
  const bCore = b.alert
    ? `flagged at route step ${bHit.t} of ${b.route_length || 5}, p = ${N(bHit.p)} against \u03b1 = ${ALPHA}`
      + (b.attested_at != null ? `, with the complete-path maximum attested at step ${b.attested_at}${b.attested_executed ? '' : ' (beyond the executed prefix)'}` : '')
    : `did not flag the route (closest p = ${N(bNear && bNear.p)} against \u03b1 = ${ALPHA})`
      + (b.stopped_futility ? ', and the futility rule stopped the route early' : '');
  const aSent = `Construction A ${aCore}`;
  const sSent = `the Simes ranked test ${sCore}`;
  const bSent = `Construction B ${bCore}`;
  const results = `${aSent}; ${sSent}; and ${bSent}`;
  let overall;
  if(a.alert && s.alert && b.alert){
    overall = 'the three inspection paths agree: the document departs from the human reference distribution at the nominal false-alert level, so it is flagged for review';
  } else if(!a.alert && !s.alert && !b.alert){
    overall = (s.resolution_ok === false)
      ? `no path crossed its bound and this calibration set is too small to resolve a rejection (m = ${meta.m} against m required ${s.m_required ?? '—'}), so the honest output is "not yet resolvable" rather than a finding`
      : 'no path crossed its bound, so at this calibration size the procedure reports insufficient evidence — a non-alert is not a positive finding of human authorship';
  } else {
    overall = 'the paths disagree, so the output is a soft signal that warrants human review rather than a hard call';
  }
  return {un:false, meta, aSent, sSent, bSent, results, overall, words,
    resolvable: s.resolution_ok !== false, mRequired: s.m_required};
}

function buildInterpretation(res, style){
  const F = interpFacts(res, style), m = F.meta;
  const src = m.docName ? `the file ${m.docName}` : 'the pasted document';
  const srcCap = src.charAt(0).toUpperCase() + src.slice(1);
  const doc = m.docName ? `"${m.docName}"` : 'the submitted document';
  if(F.un){
    return {
      apa: `Result. The submitted document did not clear the validity gate (${m.words} words; the procedure requires at least 32 words, so no conformal p-value was computed (Burnwatch, 2026)). The interface therefore reports an unprocessable outcome and routes the item to human review instead of an alert or a clear finding. Interpretation. The absence of evidence here reflects document length, not authorship; nothing about the author's use of AI can be inferred from this run. Reference. Burnwatch (2026). Project Burnwatch: Adaptive conformal screening of AI-generated text [Computer software]. Cite in text as (Burnwatch, 2026).`,
      mla: `Result. Because ${doc} falls below the validity gate of 32 words, the Burnwatch conformal procedure (Burnwatch 1) computes no p-value, and the screen returns an unprocessable outcome rather than an alert or a clear finding. Interpretation. The screen shows that the text is too short to test, not that anything about its authorship has been established. Works cited. Burnwatch. Project Burnwatch: Adaptive Conformal Screening of AI-Generated Text. 2026. Cite in text as (Burnwatch 1).`,
      chicago: `The submitted document (${m.words} words) falls below the 32-word validity gate required by the Burnwatch conformal screening procedure, so no conformal evidence was computed and the run returns an unprocessable outcome for human review rather than a finding.[1] Interpretation: the run is silent on authorship, because document length, not text quality, blocked the test. 1. Project Burnwatch, Adaptive Conformal Screening of AI-Generated Text (2026), validity gate of 32 words. Bibliography: Burnwatch. Project Burnwatch: Adaptive Conformal Screening of AI-Generated Text. 2026.`,
      ieee: `[1] The document (${m.words} words) was screened using the Burnwatch conformal procedure [1]. The run returned an unprocessable outcome because the validity gate of 32 words was not met; consequently, no p-value was produced and the item was routed to human review. The result neither confirms nor denies AI authorship. [1] Project Burnwatch: Adaptive Conformal Screening of AI-Generated Text, 2026.`
    }[style];
  }
  const results = F.results;
  const caution = 'Because the guarantee is marginal and level-conditional, an alert marks a statistical departure from the human reference distribution rather than proof of AI authorship, and a non-alert records insufficient evidence rather than confirmation of human authorship';
  return {
    apa: `Method. ${srcCap} was screened with the Project Burnwatch conformal procedure (Burnwatch, 2026) at \u03b1 = ${m.alpha}, using a calibration set of m = ${m.m} human reference documents (scoring model: ${m.model}; reference corpus: ${m.corpus}). Results. ${results}. Interpretation. Overall, ${F.overall}. ${caution}.${F.resolvable ? '' : ` The result is not resolvable at this calibration size; ${F.mRequired} documents would be required.`} Reference. Burnwatch (2026). Project Burnwatch: Adaptive conformal screening of AI-generated text [Computer software]. Cite in text as (Burnwatch, 2026).`,
    mla: `Method and result. Running the Burnwatch conformal screening procedure (Burnwatch 1) on ${src} at \u03b1 = ${m.alpha} with a calibration set of ${m.m} documents (${m.model} scoring model, ${m.corpus} reference corpus), the analysis shows that ${results}. Interpretation. In short, ${F.overall}. ${caution}.${F.resolvable ? '' : ` The question is also unresolvable at this calibration size: ${F.mRequired} documents would be required.`} Works cited. Burnwatch. Project Burnwatch: Adaptive Conformal Screening of AI-Generated Text. 2026. Cite in text as (Burnwatch 1).`,
    chicago: `${srcCap} was screened with the Burnwatch conformal procedure at \u03b1 = ${m.alpha} against ${m.m} calibration documents, with ${m.model} as the scoring model and ${m.corpus} as the reference corpus.[1] The procedure reports that ${results}. Taken together, ${F.overall}. ${caution}. 1. Project Burnwatch, Adaptive Conformal Screening of AI-Generated Text (2026), run parameters: \u03b1 = ${m.alpha}, m = ${m.m} (${m.words} words, ${m.model} on ${m.corpus}). Bibliography: Burnwatch. Project Burnwatch: Adaptive Conformal Screening of AI-Generated Text. 2026.`,
    ieee: `[1] The document (${m.words} words) was screened with the Burnwatch conformal screening procedure [1] using \u03b1 = ${m.alpha} and a calibration set of m = ${m.m} documents, with ${m.model} as the scoring model and ${m.corpus} as the reference corpus. ${results}. The paths jointly indicate that ${F.overall}. The result is reported as a flag for review; it is not, by itself, evidence of AI authorship, and a non-alert is not evidence of human authorship. [1] Project Burnwatch: Adaptive Conformal Screening of AI-Generated Text, 2026.`
  }[style];
}

function buildBenchInterpretation(res, style){
  const rows = res.rows || [];
  const cells = rows.map(r=>{
    const sep = r.ai_rate - r.human_rate;
    return {
      c: r.construction, a: interpAlpha(r.alpha, style), n: r.n,
      h: r.human_alerts, ai: r.ai_alerts,
      // point differences are not proportions: never strip the leading zero
      sep: (sep * 100).toFixed(1), unres: r.resolution_ok === false, mreq: r.m_required,
      over: alphaExceeds(r.n, r.human_alerts, r.alpha)
    };
  });
  const results = cells.map(c=>{
    const bits = [`Construction ${c.c} at \u03b1 = ${c.a} flagged ${c.h} of ${c.n} human documents and ${c.ai} of ${c.n} AI documents`];
    bits.push(c.unres
      ? `, unresolvable at m = ${res.m} (needs m \u2265 ${c.mreq})`
      : (parseFloat(c.sep) < 0
          ? `, ${Math.abs(parseFloat(c.sep)).toFixed(1)} points below the human rate`
          : `, ${c.sep} points of separation`));
    if(c.over) bits.push(', above the sampling bound for human documents');
    return bits.join('');
  }).join('; ');
  const overCells = cells.filter(c=>c.over);
  const overall = overCells.length
    ? `human alert rates exceeded the sampling bound in ${overCells.length} of ${cells.length} cells, so this run does not validate the nominal \u03b1 budget`
    : `human alert rates stayed inside the sampling bound in all ${cells.length} cells, so the AI rates may be read as empirical power for this corpus`;
  const cross = res.matched === false
    ? `Because calibration ran on ${res.calibration_corpus} while evaluation ran on ${res.corpus}, the human rates estimate \u03b1 plus distribution shift rather than \u03b1 alone; rerun with matching corpora for a validity check`
    : `Because calibration and evaluation both draw on ${res.corpus}, the human rates are a direct validity check against nominal \u03b1`;
  const bRow = rows.find(r=>r.construction === 'B');
  const cost = bRow && bRow.mean_savings_pct != null
    ? ` Construction B inspected ${bRow.mean_tokens_inspected} tokens per document on average, ${bRow.mean_savings_pct}% below the full route.`
    : '';
  const alphas = [...new Set(rows.map(r=>interpAlpha(r.alpha, style)))].join(', ');
  const consts = [...new Set(rows.map(r=>r.construction))].join(' and ');
  const m = {
    corpus: res.corpus, cal: res.calibration_corpus || 'unknown', n: res.n, m: res.m,
    alphas, consts, results, overall, cross, cost
  };
  const caveat = 'These figures are operating characteristics on this corpus and scoring model: they say how often the procedure flags documents in aggregate, not the probability that any particular document was written with AI, and a non-alert is never a certification of human authorship';
  return {
    apa: `Method. A benchmark run screened ${m.n} human-written and ${m.n} AI-written documents from the ${m.corpus} corpus (calibration corpus: ${m.cal}, m = ${m.m}) with Constructions ${m.consts} at \u03b1 = ${m.alphas} (Burnwatch, 2026). Results. ${m.results}. Overall, ${m.overall}.${m.cost} Interpretation. ${m.cross}. ${caveat}. Reference. Burnwatch (2026). Project Burnwatch: Adaptive conformal screening of AI-generated text [Computer software]. Cite in text as (Burnwatch, 2026).`,
    mla: `Method and result. The benchmark screens ${m.n} human documents against ${m.n} AI documents drawn from the ${m.corpus} corpus (calibrated on ${m.cal}, m = ${m.m}) and reports Constructions ${m.consts} at \u03b1 = ${m.alphas} (Burnwatch 1). The run shows that ${m.results}. In short, ${m.overall}.${m.cost} Interpretation. ${m.cross}. ${caveat}. Works cited. Burnwatch. Project Burnwatch: Adaptive Conformal Screening of AI-Generated Text. 2026. Cite in text as (Burnwatch 1).`,
    chicago: `A benchmark run compared ${m.n} human-written with ${m.n} AI-written documents from the ${m.corpus} corpus, calibrated on ${m.cal} at m = ${m.m}, under Constructions ${m.consts} at \u03b1 = ${m.alphas}; the benchmark screens the registered family and the complete path.[1] The procedure reports that ${m.results}. Taken together, ${m.overall}.${m.cost} Interpretation. ${m.cross}. ${caveat}. 1. Project Burnwatch, Adaptive Conformal Screening of AI-Generated Text (2026), benchmark on ${m.corpus}, m = ${m.m}. Bibliography: Burnwatch. Project Burnwatch: Adaptive Conformal Screening of AI-Generated Text. 2026.`,
    ieee: `[1] A benchmark of ${m.n} human-written and ${m.n} AI-written documents drawn from the ${m.corpus} corpus was run with the Burnwatch conformal screening procedure [1], calibrated on ${m.cal} with m = ${m.m}, using Constructions ${m.consts} at \u03b1 = ${m.alphas}. ${m.results}. Across the run, ${m.overall}.${m.cost} ${m.cross}. The reported rates are aggregate operating characteristics and are not, individually, evidence about any single document or author. [1] Project Burnwatch: Adaptive Conformal Screening of AI-Generated Text, 2026.`
  }[style];
}

/* ── interpretation cards: one registry, any number of instances ── */
const INTERP = {};
function fillInterpret(inst){
  if(inst.note) inst.note.textContent = INTERP_STYLES[inst.style].note;
  if(!inst.last) return;
  const cached = inst.cache[inst.style];
  inst.box.value = (cached != null) ? cached : inst.build(inst.last, inst.style);
}
function setInterpretation(key, res){
  const inst = INTERP[key];
  if(!inst) return;
  inst.last = res;
  Object.keys(inst.cache).forEach(k=>delete inst.cache[k]);
  fillInterpret(inst);
  inst.card.hidden = false;
}
function renderInterpretation(res){ setInterpretation('screen', res); }
function renderBenchmarkInterpretation(res){ setInterpretation('bench', res); }

document.querySelectorAll('[data-interp]').forEach(card=>{
  const inst = {
    key: card.dataset.interp,
    card,
    style: 'apa',
    cache: {},
    last: null,
    build: card.dataset.interp === 'bench' ? buildBenchInterpretation : buildInterpretation,
    box: card.querySelector('.interpret-box'),
    note: card.querySelector('.interpret-note'),
    tabs: [...card.querySelectorAll('.itab')],
    reset: card.querySelector('.btn-interpret-reset'),
    copy: card.querySelector('.btn-interpret-copy')
  };
  INTERP[inst.key] = inst;
  inst.tabs.forEach(btn=>{
    btn.setAttribute('aria-pressed', btn.classList.contains('active') ? 'true' : 'false');
    btn.addEventListener('click', ()=>{
      inst.cache[inst.style] = inst.box.value;
      inst.style = btn.dataset.style;
      inst.tabs.forEach(b=>{
        b.classList.toggle('active', b === btn);
        b.setAttribute('aria-pressed', b === btn ? 'true' : 'false');
      });
      fillInterpret(inst);
    });
  });
  inst.box.addEventListener('input', ()=>{ inst.cache[inst.style] = inst.box.value; });
  inst.reset.addEventListener('click', ()=>{ delete inst.cache[inst.style]; fillInterpret(inst); });
  inst.copy.addEventListener('click', async ()=>{
    try{
      await navigator.clipboard.writeText(inst.box.value);
    }catch(e){
      inst.box.select();
      document.execCommand('copy');
      window.getSelection().removeAllRanges();
    }
    inst.copy.textContent = 'Copied';
    if($('copy-live')) $('copy-live').textContent = 'Interpretation copied to the clipboard.';
    setTimeout(()=>{ inst.copy.textContent = 'Copy'; }, 1400);
  });
  fillInterpret(inst);   // style note shows even before a run
});

function resultSummaryText(res){
  const lines = [`Burnwatch result · ${new Date().toLocaleString()} · α=${res.alpha} · m=${res.m}`];
  for(const key of ['A','S','B']){
    const panel = res[key];
    if(!panel) continue;
    const verdict = panel.verdict ? panel.verdict.label : (panel.alert ? 'Alert' : 'No alert');
    lines.push(`${key}: ${verdict}`);
  }
  if(res.model) lines.push(`Model: ${res.model} · corpus: ${res.corpus || '—'}`);
  if(res.fingerprint) lines.push(`Calibration: ${res.fingerprint}`);
  lines.push('A flag is for review, not proof of authorship; a quiet result does not prove human authorship.');
  return lines.join('\n');
}
async function copyResultSummary(){
  const res = STATE.lastResult;
  if(!res) return;
  const text = resultSummaryText(res);
  try{
    await navigator.clipboard.writeText(text);
    $('btn-copy-result').lastChild.textContent = ' Copied';
    if($('copy-live')) $('copy-live').textContent = 'Result summary copied to the clipboard.';
    setTimeout(()=>{ $('btn-copy-result').lastChild.textContent = ' Copy summary'; }, 1400);
  }catch(err){ window.prompt('Copy summary:', text); }
}
function downloadResultJson(){
  const res = STATE.lastResult;
  if(!res) return;
  const payload = {
    exported_at: new Date().toISOString(),
    summary: resultSummaryText(res),
    disclaimer: 'A flag is for review, not proof of authorship; a quiet result does not prove human authorship.',
    ...res,
  };
  const blob = new Blob([JSON.stringify(payload, null, 2)], {type:'application/json'});
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  const stamp = new Date().toISOString().replace(/[:.]/g, '-');
  a.href = url;
  a.download = `burnwatch-${stamp}.json`;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(()=>URL.revokeObjectURL(url), 1000);
}
function render(res){
  STATE.lastResult = res;
  $('btn-copy-result').hidden = false;
  $('btn-download-result').hidden = false;
  if($('panel-S')) $('panel-S').hidden = !res.S;
  renderPanel(res.A, 'A');
  renderPanel(res.B, 'B');
  if(res.S) renderPanel(res.S, 'S');
  renderSlop(res.slop);
  // The API no longer returns document text. For paste, the client already
  // has it; uploads simply omit the highlight view.
  const localText = res._noLocalText ? '' : (res.text || ($('text-input') ? $('text-input').value.trim() : ''));
  const localRes = {...res, text: localText};
  renderMarked(localRes);
  renderScreenVerdict(localRes);
  renderInterpretation(localRes);
  const src = res.file;
  $('result-source').hidden = !src;
  if(src){
    $('result-source').textContent =
      `Source: ${src.name || 'uploaded document'} · ${src.n_words} words scored` + (src.original_words && src.original_words !== src.n_words ? ` of ${src.original_words}` : '')
      + (src.truncated ? ' · truncated to the 10,000-character cap' : '')
      + (res.sampling && res.sampling.mode === 'random_window'
        ? ` · random window from word ${res.sampling.start_word + 1} (seed ${res.sampling.seed}) · exploratory`
        : ' · first scored prefix')
      + ' · scored at α ' + res.alpha;
  }
}
function renderSlop(sl){
  if(!sl) return;
  $('slop-report').hidden = false;
  const layer = sl.turnitout || null;
  const layerHard = layer ? (layer.hard_total || 0) : 0;
  const layerSoft = layer ? (layer.soft_total || 0) : 0;
  const baseTotal = sl.total || 0;
  const total = (sl.combined_total != null ? sl.combined_total : baseTotal + layerHard);
  const density = (sl.combined_density_per_100 != null ? sl.combined_density_per_100 : sl.density_per_100);
  const softBits = (sl.soft_hits && sl.soft_total > 0)
    ? Object.entries(sl.soft_hits).sort((a,b)=>b[1]-a[1]).slice(0, 3).map(([n,c])=>`${n} ×${c}`).join(', ')
    : '';
  const softNote = softBits
    ? ` Weak signals present (${softBits}), common in human writing too, counted separately.`
    : '';
  const layerNote = layerHard > 0
    ? ` The Turnitout layer adds ${layerHard} high-confidence fingerprint${layerHard === 1 ? '' : 's'}.`
    : '';
  if(total > 0){
    const hot = density >= 3;
    const parts = [];
    if(baseTotal) parts.push(`${baseTotal} stop-slop marker${baseTotal === 1 ? '' : 's'}`);
    if(layerHard) parts.push(`${layerHard} Turnitout fingerprint${layerHard === 1 ? '' : 's'}`);
    $('slop-badge').textContent = `${parts.join(' + ')} · ${density} per 100 words`;
    $('slop-badge').className = 'badge ' + (hot ? 'badge-alert' : 'badge-warn');
    $('slop-line').textContent =
      'The text carries predictable AI phrasing or humanizer fingerprints. This is surface evidence: '
      + (hot ? 'the density is high enough to strengthen the alert case on its own.' : 'use it alongside the conformal p-values, not alone.')
      + layerNote + softNote;
    const top = Object.entries(sl.hits || {}).sort((a,b)=>b[1]-a[1]).slice(0, 10);
    $('slop-chips').innerHTML = top.map(([rawName, count])=>{
      const name = rawName.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
      const exText = sl.examples[rawName];
      const ex = exText ? ` title="${String(exText).replace(/&/g,'&amp;').replace(/"/g,'&quot;')}"` : '';
      return `<span class="meta-chip"${ex}>${name} <b>×${count}</b></span>`;
    }).join('');
  } else {
    const hasSoft = (sl.soft_total || 0) > 0 || layerSoft > 0;
    $('slop-badge').textContent = hasSoft ? 'no hard markers' : 'clean';
    $('slop-badge').className = 'badge ' + (hasSoft ? 'badge-warn' : 'badge-clear');
    $('slop-line').textContent =
      'No stop-slop style markers detected: the text avoids predictable AI phrasing, or its style falls outside the lexicon. Frontier-model prose often does; the statistical detectors carry that case.'
      + (layerSoft > 0 ? ` The Turnitout layer reports ${layerSoft} weak signal${layerSoft === 1 ? '' : 's'}.` : '')
      + softNote;
    $('slop-chips').innerHTML = '';
  }
  renderTurnitoutLayer(layer);
}

function ensureTurnitoutLayer(){
  let wrap = $('turnitout-layer');
  if(wrap) return wrap;
  // A server that started before the template changed still serves the old
  // cached HTML. Build the card on the client so the new panel does not
  // break result rendering in that case.
  const report = $('slop-report');
  if(!report) return null;
  wrap = document.createElement('div');
  wrap.className = 'slop-layer';
  wrap.id = 'turnitout-layer';
  wrap.hidden = true;
  wrap.innerHTML =
    '<div class="panel-head">'
    + '<h3 class="tagline">Evasion layer: Turnitout fingerprints</h3>'
    + '<span class="badge" id="turnitout-badge">…</span>'
    + '</div>'
    + '<p class="slop-desc" id="turnitout-line" hidden></p>'
    + '<div class="results-meta slop-chips" id="turnitout-chips"></div>';
  report.appendChild(wrap);
  return wrap;
}

function renderTurnitoutLayer(t){
  const wrap = ensureTurnitoutLayer();
  if(!wrap) return;
  if(!t || !t.total){
    wrap.hidden = true;
    return;
  }
  const badge = $('turnitout-badge');
  const line = $('turnitout-line');
  const chips = $('turnitout-chips');
  if(!badge || !line || !chips){
    wrap.hidden = true;
    return;
  }
  wrap.hidden = false;
  const cls = t.risk === 'high' ? 'badge-alert' : t.risk === 'moderate' ? 'badge-warn' : 'badge-clear';
  badge.textContent = `${t.score}/100 · ${t.risk} · ${t.classification}`;
  badge.className = 'badge ' + cls;
  const bits = [t.summary];
  const m = t.metrics || {};
  if(m.evasion_hits) bits.push(`${m.evasion_hits} evasion signal${m.evasion_hits === 1 ? '' : 's'}`);
  if(m.sentence_length && m.sentence_length.cv != null) bits.push(`sentence-length CV ${m.sentence_length.cv}`);
  if(m.compression && m.compression.available) bits.push(`zlib ratio ${m.compression.zlib_ratio}`);
  if(t.spans_truncated) bits.push(`${t.spans_truncated} extra highlight${t.spans_truncated === 1 ? '' : 's'} not shown`);
  line.textContent = bits.join(' · ')
    + ' Heuristic layer evidence: it flags humanizer fingerprints, not authorship.';
  const top = (t.signals || []).slice(0, 10);
  chips.innerHTML = top.map(s=>{
    const why = [s.why || '', s.names ? `cluster: ${s.names.join(', ')}` : ''].filter(Boolean).join(' ');
    const ex = why ? ` title="${esc(String(why))}"` : '';
    return `<span class="meta-chip"${ex}>${esc(String(s.name))} <b>×${s.count}</b></span>`;
  }).join('');
}

/* ── benchmark chips ── */
document.querySelectorAll('.chip-grid[data-group="bench-corpus"]')[0]?.addEventListener('click', e=>{
  const chip = e.target.closest('.chip'); if(!chip) return;
  if(STATE.running || benchRunning) return;
  document.querySelectorAll('.chip-grid[data-group="bench-corpus"] .chip').forEach(c=>c.classList.remove('selected'));
  chip.classList.add('selected'); BENCH.corpus = chip.dataset.value;
});
document.querySelectorAll('.chip-grid[data-group="bench-n"]')[0]?.addEventListener('click', e=>{
  const chip = e.target.closest('.chip'); if(!chip) return;
  if(STATE.running || benchRunning) return;
  document.querySelectorAll('.chip-grid[data-group="bench-n"] .chip').forEach(c=>c.classList.remove('selected'));
  chip.classList.add('selected'); BENCH.n = parseInt(chip.dataset.value, 10);
});

document.querySelector('.chip-grid[data-group="bino"]').addEventListener('click', e=>{
  const chip = e.target.closest('.chip'); if(!chip) return;
  if(STATE.running || benchRunning) return;
  const want = chip.dataset.value === '1';
  if(want === STATE.binoculars) return;
  const compatible = ['gpt2', 'gpt2-large'].includes(STATE.model);
  if(want && (!compatible || STATE.model === 'gpt2-medium')){
    $('bino-hint').textContent = 'The contrasting detector is unavailable for this scoring model. Use gpt2 or gpt2-large.';
    $('bino-hint').style.color = 'var(--red)';
    setTimeout(()=>{ $('bino-hint').style.color = ''; updateModelHints(); }, 3500);
    return;
  }
  document.querySelectorAll('.chip-grid[data-group="bino"] .chip').forEach(x=>x.classList.remove('selected'));
  chip.classList.add('selected');
  invalidateResult();
  selectModel(STATE.model, want, STATE.fast);
});
document.querySelector('.chip-grid[data-group="fast"]').addEventListener('click', e=>{
  const chip = e.target.closest('.chip'); if(!chip) return;
  if(STATE.running || benchRunning) return;
  const want = chip.dataset.value === '1';
  if(want === STATE.fast) return;
  if(want && STATE.model !== 'gpt2'){
    $('bino-hint').textContent = 'Fast-DetectGPT curvature needs the gpt2 reference/scoring pair. Use gpt2.';
    $('bino-hint').style.color = 'var(--red)';
    setTimeout(()=>{ $('bino-hint').style.color = ''; updateModelHints(); }, 3500);
    return;
  }
  document.querySelectorAll('.chip-grid[data-group="fast"] .chip').forEach(x=>x.classList.remove('selected'));
  chip.classList.add('selected');
  invalidateResult();
  selectModel(STATE.model, STATE.binoculars, want);
});
$('btn-detect').addEventListener('click', detect);
$('btn-detect-nav').addEventListener('click', ()=>{
  showTab('screen');
  setTimeout(()=>{ input.scrollIntoView({behavior:'smooth', block:'center'}); input.focus({preventScroll:true}); }, 50);
});
$('btn-bench').addEventListener('click', runBenchmark);

/* ── help mode: hotspots with process + math ───────────── */
const HELP_ITEMS_RESEARCH = [
  { sel:'#text-input', title:'The document input',
    process:'Paste text or upload a file (PDF, DOCX, TXT, MD). One scoring pass reads the document in prefixes under the selected generative model.',
    math:'S_a(X) = score over the first min(b_k, L) tokens; larger = more suspicious.' },
  { sel:'#model-chips', title:'The scoring engine',
    process:'Choose the generative model that produces the per-token likelihood scores. First use of a model builds its own calibration.',
    math:'per-token LL = log P(t_i | t_<i) under the causal LM.' },
  { sel:'.chip-grid[data-group="bino"]', title:'Detector family',
    process:'The contrasting-model detector pairs a performer against the observer, and the Fast-DetectGPT toggle adds conditional-curvature scores. Independent toggles; each rebuilds that configuration’s calibration.',
    math:'bino_t = log p_perf + CE(observer ‖ performer); fast_d = Σ(LL − μ_ref)/√Σσ²_ref (upstream analytic).' },
  { sel:'.chip-grid[data-group="alpha"]', title:'False-alert budget α',
    process:'α is the accepted risk of flagging a human-written document. Stricter α needs more calibration documents.',
    math:'P(any alert | null) ≤ α. A sizes its active subset from ⌊α(m+1)⌋; B uses one α on the path rank; Simes corrects α to α/H_K over all K ranks.' },
  { sel:'#btn-detect', title:'The screen action',
    process:'Runs A, Simes, and B on the same scoring pass: one forward pass, three decision rules. Documents below the validity gate short-circuit to unprocessable.',
    math:'One precomputed prefix score table feeds Construction A, the Simes ranking, and Construction B.' },
  { sel:'#table-A', title:'Construction A: registered family',
    process:'Every registered action carries its own error share. Default shares are resolution-aware: only the active equal-weight subset that can reject at the current m receives weight (route actions first). Any executed action crossing its bound alerts; the union bound protects the whole family.',
    math:'p_a = (1 + #{H_i ≥ S_a(X)}) / (m+1);  alert if p_a ≤ α·w_a;  k = ⌊α(m+1)⌋ active actions, w = 1/k.' },
  { sel:'#table-B', title:'Construction B: complete path',
    process:'The frozen route is calibrated on its complete maxima; deployment follows a prefix and stops at the first crossing. The panel also reports the attestation step τ* where the prefix first attains the complete maximum.',
    math:'M_π(X) = max_t g_a(S_a(X));  alert if p_t^path ≤ α;  partial max ≤ complete max;  τ* = min{t : running max = M_π}.' },
  { sel:'#table-S', title:'Simes rule: the ranked family',
    process:'Every registered action is scored, the p-values are sorted, and the first ordered rank crossing the corrected bound alerts. Exhaustive: no early exit, so no token savings — and no score-dependent selection.',
    math:'reject at min k : p_(k) ≤ α·k/(K·H_K);  H_K = Σ 1/i;  m ≥ ⌈H_K/α⌉ − 1.' },
  { sel:'#savings-num-B', title:'Token savings',
    process:'How much inspection Construction B avoided by stopping early instead of reading the full budget.',
    math:'saved% = (1 − inspected/full) × 100.' },
  { sel:'#slop-report', title:'Style markers',
    process:'Predictable AI phrasing from the stop-slop lexicon, plus the Turnitout evasion layer: rare-register substitutions, injected hedges, rotated discourse markers, structural rewrites, and Unicode artifacts. A surface signal, never proof on its own.',
    math:'The base slop hard patterns and the Turnitout high-confidence stream are registered actions; the layer’s soft signals are reported separately and never scored.' },
  { sel:'#interpret-card', title:'Interpretation',
    process:'A paste-ready read of the current run. Tabs switch the citation system (APA 7, MLA 9, Chicago, IEEE); the wording keeps each style\u2019s voice and in-text form. The box is editable per tab, and a fresh run regenerates all four drafts.',
    math:'The text quotes the live \u03b1, m, p-values, thresholds, and \u03b1/H_K level exactly as the panels report them.' },
  { sel:'#bench-interpret-card', title:'Benchmark interpretation',
    process:'The same four writing styles, written up for a benchmark run: per-cell human and AI alert rates, separation, the validity reading, and B\u2019s token savings. Editable per tab; a new run regenerates the drafts.',
    math:'Per cell: human alerts/n vs nominal \u03b1 (sampling bound via alphaExceeds), AI alerts/n, separation = AI rate \u2212 human rate.' },
  { sel:'#screen-verdict', title:'Result verdict',
    process:'Plain-language read of all three paths: agreement, whether each can reject at this m, the B attestation step, futility stops, and how close the run came to its bounds. A document below the validity gate shows a referral instead.',
    math:'Resolvable iff m ≥ ⌈1/(α·w)⌉−1 (A), m ≥ ⌈1/α⌉−1 (B), or m ≥ ⌈H_K/α⌉−1 (Simes); closest approach = min p/threshold (warn if ≤3×).' },
  { sel:'#benchmark', title:'Benchmark',
    process:'Aggregate alert rates over paired human/AI documents from the Binoculars, deck-recommended, or registered candidate corpora. It scores corpus documents from disk — the Screen text box is not involved, so no paste is required.',
    math:'Human rate ≈ α under the null (exchangeable docs); AI rate = empirical power. A run is matched only when the calibration corpus equals the evaluation corpus.' },
  { sel:'#bench-verdict', title:'Benchmark verdict',
    process:'Aggregate checks: corpus match, structural resolution, human rates vs α, primary B separation, and the primary B-vs-fixed efficiency criterion; the B-vs-A comparison is secondary. Cross-domain runs are labeled descriptive, not validity checks.',
    math:'Matched human rate ≈ α; separation = AI − human; primary: B vs fixed ll@1024 (cost ≤ 0.8, power LB > −0.02); secondary: cost_B/cost_A ≤ 0.8 with B−A power lower bound > −0.02.' },
  { sel:'#counts-table', title:'Calibration counts',
    process:'How many calibration documents a rejection requires on the rank grid, for A, B, and Simes, plus the zero-error audit and reference-set sizes. Construction A sizes its active equal-weight subset so the requirement holds at the current m when feasible. Useful power may need more.',
    math:'A: k = ⌊α(m+1)⌋ active, m ≥ ⌈1/(α/k)⌉ − 1 · B: m ≥ ⌈1/α⌉ − 1 · Simes: m ≥ ⌈H_K/α⌉ − 1 · audit N₀ ≥ 59/299/2,995 · reference 10/α · uniformity 18,445.' },
  { sel:'#audit-n', title:'Independent audit',
    process:'Fixed-sample audit of the deployment false-alert rate with zero observed errors.',
    math:'U = 1 − γ^(1/N₀); at γ=0.05, N₀ ≥ 2,995 gives U < 0.001.' },
];
const HELP_ITEMS_PLAIN = [
  { sel:'#text-input', title:'The document',
    process:'Paste or upload the text you want checked. The tool reads it in small chunks, starting from the beginning.',
    math:'' },
  { sel:'#model-chips', title:'The scoring model',
    process:'This is the language model that judges how predictable the writing is. The default works for most documents.',
    math:'' },
  { sel:'.chip-grid[data-group="bino"]', title:'Extra checks',
    process:'Optional checks: one compares two models, the other looks at how surprising the wording is. Leave them off unless you need them.',
    math:'' },
  { sel:'.chip-grid[data-group="alpha"]', title:'How strict to be',
    process:'A smaller number is stricter. At 0.05, about 5 in 100 normal human documents may be flagged by mistake.',
    math:'' },
  { sel:'#btn-detect', title:'Run the screen',
    process:'Runs three checks at once: a fast budgeted check, a step-by-step check, and an exhaustive ranking.',
    math:'' },
  { sel:'#table-A', title:'Check A: fast budgeted check',
    process:'A quick check with a shared error budget. It stops as soon as one signal is strong enough, so it can miss weaker signals.',
    math:'' },
  { sel:'#table-B', title:'Check B: step-by-step check',
    process:'Reads a little more at each step and stops early when the result is clear. This is usually the cheapest check.',
    math:'' },
  { sel:'#table-S', title:'Simes: exhaustive check',
    process:'Scores every signal, ranks them, and alerts only if the strongest ones clear a corrected bar. It reads the whole document, so it saves nothing.',
    math:'' },
  { sel:'#savings-num-B', title:'How much was skipped',
    process:'How much of the document Check B did not need to read because it stopped early.',
    math:'' },
  { sel:'#slop-report', title:'Style hints',
    process:'Common AI-ish phrases and writing habits. This is a hint, not proof.',
    math:'' },
  { sel:'#interpret-card', title:'Write-up',
    process:'A ready-to-edit summary of this run.',
    math:'' },
  { sel:'#bench-interpret-card', title:'Benchmark write-up',
    process:'A ready-to-edit summary of this benchmark run.',
    math:'' },
  { sel:'#screen-verdict', title:'What the result means',
    process:'A plain-language summary of what the three checks found and what to do next.',
    math:'' },
  { sel:'#benchmark', title:'Benchmark',
    process:'Runs the checks on known human and AI documents to see how often each is flagged.',
    math:'' },
  { sel:'#bench-verdict', title:'Benchmark summary',
    process:'A summary of whether the benchmark behaved as expected.',
    math:'' },
  { sel:'#counts-table', title:'Calibration size',
    process:'How many human documents are needed before a result can be trusted. More data means more reliable decisions.',
    math:'' },
  { sel:'#audit-n', title:'Independent audit',
    process:'A check of how often the tool would flag human writing by mistake.',
    math:'' },
];
let helpOn = localStorage.getItem('conformal-help') === '1';
let cleanOn = localStorage.getItem('burnwatch-clean') !== '0';
let researchOn = localStorage.getItem('burnwatch-research') === '1';
const helpHots = [];
let helpRefreshTimer = null;
let helpTipIndex = -1;

function currentHelpItems(){ return researchOn ? HELP_ITEMS_RESEARCH : HELP_ITEMS_PLAIN; }

function applyResearchMode(){
  document.body.classList.toggle('research-mode', researchOn);
  document.querySelectorAll('#tab-how .how-section, #tab-faq .faq-item').forEach(el=>{
    el.classList.add('research-only');
  });
}

function applyCleanMode(){
  document.body.classList.toggle('clean-ui', cleanOn);
  const adv = $('advanced-controls');
  if(adv && cleanOn) adv.open = false;
  if(adv && !cleanOn) adv.open = true;
}
function applyHelpMode(){
  document.querySelectorAll('.help-hot').forEach(h=>h.remove());
  helpHots.length = 0;
  if(!helpOn){ $('help-tip').hidden = true; return; }
  currentHelpItems().forEach((item, idx)=>{
    const el = document.createElement('div');
    el.className = 'help-hot';
    el.textContent = '?';
    el.setAttribute('role', 'button');
    el.tabIndex = 0;
    el.setAttribute('aria-label', `Help: ${item.title}`);
    el.setAttribute('aria-haspopup', 'dialog');
    el.setAttribute('aria-expanded', 'false');
    el.dataset.idx = String(idx);
    el.addEventListener('click', ev=>{ ev.stopPropagation(); showHelpTip(idx, el.getBoundingClientRect()); });
    el.addEventListener('keydown', ev=>{
      if(ev.key === 'Enter' || ev.key === ' '){
        ev.preventDefault();
        showHelpTip(idx, el.getBoundingClientRect());
      }
    });
    document.body.appendChild(el);
    helpHots.push({el, item});
  });
  positionHotspots();
  if(!helpRefreshTimer) helpRefreshTimer = setInterval(positionHotspots, 1500);
}
function positionHotspots(){
  if(!helpOn) return;
  helpHots.forEach(({el, item})=>{
    const target = document.querySelector(item.sel);
    if(!target || target.getClientRects().length === 0 ||
       target.closest('[hidden]') || target.closest('details:not([open])') ||
       getComputedStyle(target).display === 'none'){
      el.style.display = 'none'; return;
    }
    const r = target.getBoundingClientRect();
    if(r.width === 0 || r.height === 0 ||
       r.bottom < 0 || r.top > window.innerHeight ||
       r.right < 0 || r.left > window.innerWidth){
      el.style.display = 'none';
      return;
    }
    el.style.display = 'flex';
    // Prefer the gutter just to the right of the target; fall back to the left
    // gutter. This keeps the marker off the control it describes.
    let left = r.right + 6;
    if(left + 24 > window.innerWidth - 8) left = r.left - 28;
    left = Math.max(8, Math.min(left, window.innerWidth - 28));
    const top = Math.max(52, Math.min(r.top + Math.min(14, r.height / 2), window.innerHeight - 28));
    el.style.left = left + 'px';
    el.style.top = top + 'px';
  });
  if(helpTipIndex >= 0){
    const idx = helpTipIndex;
    const hot = document.querySelector(`.help-hot[data-idx="${idx}"]`);
    if(!hot || hot.style.display === 'none'){ closeHelpTip(); return; }
    positionHelpTip(hot.getBoundingClientRect());
  }
}
function showHelpTip(idx, rect){
  helpTipIndex = idx;
  helpReturnFocus = document.activeElement;
  const hot = document.querySelector(`.help-hot[data-idx="${idx}"]`);
  if(hot) hot.setAttribute('aria-expanded', 'true');
  const item = currentHelpItems()[idx];
  $('help-tip-title').textContent = item.title;
  $('help-tip-process').textContent = item.process;
  $('help-tip-math').textContent = item.math || '';
  $('help-tip-math').hidden = !item.math;
  $('help-tip').hidden = false;
  positionHelpTip(rect);
  $('help-tip-close').focus();
}
function positionHelpTip(hotRect){
  const tip = $('help-tip');
  const w = tip.offsetWidth, h = tip.offsetHeight;
  let left = hotRect.right + 10;
  if(left + w > window.innerWidth - 8) left = hotRect.left - w - 10;
  left = Math.max(8, Math.min(left, window.innerWidth - w - 8));
  let top = hotRect.top;
  const maxTop = Math.max(8, window.innerHeight - h - 8);
  top = Math.max(8, Math.min(top, maxTop));
  tip.style.left = left + 'px';
  tip.style.top = top + 'px';
}
function closeHelpTip(restoreFocus = false){
  const idx = helpTipIndex;
  helpTipIndex = -1;
  $('help-tip').hidden = true;
  const hot = idx >= 0 ? document.querySelector(`.help-hot[data-idx="${idx}"]`) : null;
  if(hot) hot.setAttribute('aria-expanded', 'false');
  if(restoreFocus){
    if(hot) hot.focus();
    else if(helpReturnFocus && helpReturnFocus.focus) helpReturnFocus.focus();
  }
}
let helpReturnFocus = null;
$('help-tip-close').addEventListener('click', ()=>closeHelpTip(true));
document.addEventListener('click', e=>{
  if(helpTipIndex >= 0 && !e.target.closest('.help-hot') && !e.target.closest('#help-tip')){
    closeHelpTip();
  }
});
window.addEventListener('scroll', ()=>{ if(helpOn) positionHotspots(); }, {passive:true});
window.addEventListener('resize', ()=>{ if(helpOn) positionHotspots(); });

/* Keep anchor/result scrolling clear of the live sticky-nav height. */
function syncNavHeight(){
  const nav = document.querySelector('.app-sidebar');
  if(nav) document.documentElement.style.setProperty('--nav-h', nav.offsetHeight + 'px');
}
syncNavHeight();
window.addEventListener('resize', syncNavHeight);
window.addEventListener('load', syncNavHeight);

/* Collapse the long evidence tables on phones; keep them open on larger screens. */
if(window.matchMedia('(max-width:640px)').matches){
  document.querySelectorAll('.panel-steps').forEach(d=>{ d.open = false; });
}

/* ── settings ── */
let settingsReturnFocus = null;
function openSettings(){
  settingsReturnFocus = document.activeElement;
  $('settings-modal').hidden = false;
  document.body.classList.add('modal-open');
  $('settings-close').focus();
}
function closeSettings(){
  $('settings-modal').hidden = true;
  document.body.classList.remove('modal-open');
  if(settingsReturnFocus && settingsReturnFocus.focus) settingsReturnFocus.focus();
}
$('btn-settings').addEventListener('click', openSettings);
$('settings-close').addEventListener('click', closeSettings);
$('settings-modal').addEventListener('click', e=>{ if(e.target === $('settings-modal')) closeSettings(); });
$('settings-modal').addEventListener('keydown', e=>{
  if(e.key === 'Escape'){ e.preventDefault(); closeSettings(); return; }
  if(e.key !== 'Tab') return;
  const focusable = [...$('settings-modal').querySelectorAll('button, input, select, textarea, [href], [tabindex]:not([tabindex="-1"])')]
    .filter(el=>!el.disabled && el.offsetParent !== null);
  if(!focusable.length) return;
  const first = focusable[0], last = focusable[focusable.length-1];
  if(e.shiftKey && document.activeElement === first){ e.preventDefault(); last.focus(); }
  else if(!e.shiftKey && document.activeElement === last){ e.preventDefault(); first.focus(); }
});
$('help-toggle').addEventListener('change', e=>{
  helpOn = e.target.checked;
  localStorage.setItem('conformal-help', helpOn ? '1' : '0');
  applyHelpMode();
});
$('clean-toggle').addEventListener('change', e=>{
  cleanOn = e.target.checked;
  localStorage.setItem('burnwatch-clean', cleanOn ? '1' : '0');
  applyCleanMode();
});
$('research-toggle').addEventListener('change', e=>{
  researchOn = e.target.checked;
  localStorage.setItem('burnwatch-research', researchOn ? '1' : '0');
  applyResearchMode();
});

$('help-toggle').checked = helpOn;
$('clean-toggle').checked = cleanOn;
$('research-toggle').checked = researchOn;
applyResearchMode();
applyCleanMode();
applyHelpMode();

/* ── guided tour ───────────────────────────────────────── */
const TOUR_STEPS = [
  { tab:'screen', target:'#text-input',
    title:'Where the document goes',
    body:'Paste at least 32 words of plain text. One scoring pass reads prefixes of the document under the chosen model, no preparation needed.' },
  { tab:'screen', target:'#model-chips',
    title:'Choose the scoring engine',
    body:'Likelihood scores come from a GPT-2-class model. Frontier-model text (Gemini, ChatGPT) separates better with a stronger model, or with the contrasting detector, next. First use of a model builds its calibration (5–10 minutes at m = 4,000); cached models are marked.' },
  { tab:'screen', target:'.chip-grid[data-group="bino"]',
    title:'Choose the detector family',
    body:'Base detectors read likelihood, rank, and log-rank. The two toggles add the contrasting model (performer vs observer) and Fast-DetectGPT curvature. Both constructions work with any enabled combination.' },
  { tab:'screen', target:'.chip-grid[data-group="alpha"]',
    title:'Set the false-alert budget',
    body:'α is the risk you accept of flagging human-written text: P(any alert under the null) ≤ α. A stricter α needs more calibration documents: the note below the chips tells you whether your m is enough.' },
  { tab:'screen', target:'#btn-detect',
    title:'Your turn: run a screening',
    body:'Click “Screen: A · Simes · B”. Three verdict panels will appear below, and we will walk you through them. (Prefer to skip? Press Next.)',
    checkpoint:'#btn-detect' },
  { tab:'screen', target:'#results',
    title:'Two constructions, one document',
    body:'Left: Construction A: the registered family, every action carrying its own share of α. Right: Construction B: the route with early stopping. Look at B’s chips: tokens inspected and % saved: the cost you avoided. Below the panels, the style-marker card lists stop-slop and Turnitout layer hits (a surface signal, not proof).',
    waitVisible:true,
    fallbackBody:'The three verdict panels appear here after a run; if you skipped the hands-on step, press Back and click “Screen: A · Simes · B”. Look for B’s tokens-inspected chips (the savings) and the style-marker card beneath the panels.' },
  { tab:'bench', target:'#benchmark',
    title:'Verify it yourself',
    body:'The benchmark runs both constructions over paired human/AI documents: Binoculars corpora, or the deck-recommended RAID, DetectRL-X, and RealDet. Human alert rates should sit near α (control), AI rates show power. The study pass/fail criterion is B vs fixed ll@1024 (≥20% cost, paired power LB > −0.02); the panel also shows the secondary B-vs-A efficiency check.' },
  { target:'.tab-bar',
    title:'Where to go deeper',
    body:'Benchmark runs the paired human/AI evaluation on the corpus. Method holds the calibration-counts table and the audit calculator. FAQ answers the practical questions, including why some AI text is not flagged. You are ready to screen.',
    last:true },
];
let tourIndex = -1;
let tourActive = false;
const tourPop = $('tour-popup');

function showTourStep(i){
  if(i >= TOUR_STEPS.length){ endTour(); return; }
  if(i < 0) i = 0;
  tourIndex = i;
  const step = TOUR_STEPS[i];
  if(step.tab) showTab(step.tab);
  const el = step.target ? document.querySelector(step.target) : null;
  const visible = el && el.offsetParent !== null;
  $('tour-title').textContent = step.title;
  $('tour-body').textContent = (step.fallbackBody && !visible) ? step.fallbackBody : step.body;
  $('tour-progress').textContent = `Step ${i + 1} of ${TOUR_STEPS.length}`;
  $('tour-next').textContent = step.last ? 'Finish' : 'Next';
  $('tour-prev').hidden = (i === 0);
  armCheckpoint(step);
  positionTourStep(step);
  $('tour-next').focus();
  if(step.waitVisible && step.target){
    const targetEl = document.querySelector(step.target);
    if(targetEl && targetEl.offsetParent === null){
      let tries = 0;
      const iv = setInterval(()=>{
        tries += 1;
        const e = document.querySelector(step.target);
        if((e && e.offsetParent !== null) || tries > 60){
          clearInterval(iv);
          if(tourActive && tourIndex === i) positionTourStep(step);
        }
      }, 250);
    }
  }
}
function positionTourStep(step){
  const el = step.target ? document.querySelector(step.target) : null;
  const visible = el && el.offsetParent !== null;
  if(!visible){
    $('tour-spot').hidden = true;
    tourPop.hidden = false;
    const w = tourPop.offsetWidth, h = tourPop.offsetHeight;
    tourPop.style.left = Math.max(12, (window.innerWidth - w) / 2) + 'px';
    tourPop.style.top = Math.max(12, (window.innerHeight - h) / 2) + 'px';
    return;
  }
  el.scrollIntoView({behavior:'smooth', block:'center'});
  const r = el.getBoundingClientRect();
  const spot = $('tour-spot');
  spot.hidden = false;
  spot.style.left = (r.left - 3) + 'px';
  spot.style.top = (r.top - 3) + 'px';
  spot.style.width = (r.width + 6) + 'px';
  spot.style.height = (r.height + 6) + 'px';
  tourPop.hidden = false;
  const w = tourPop.offsetWidth, h = tourPop.offsetHeight;
  let top;
  if(r.bottom + h + 16 < window.innerHeight) top = r.bottom + 16;
  else if(r.top - h - 16 > 0) top = r.top - h - 16;
  else top = Math.max(12, (window.innerHeight - h) / 2);
  const left = Math.min(Math.max(12, r.left + r.width / 2 - w / 2), window.innerWidth - w - 12);
  tourPop.style.left = left + 'px';
  tourPop.style.top = top + 'px';
}
function armCheckpoint(step){
  disarmCheckpoint();
  if(!step.checkpoint) return;
  const btn = document.querySelector(step.checkpoint);
  if(!btn) return;
  const idx = tourIndex;
  step._cb = ()=>{ if(tourActive && tourIndex === idx) showTourStep(idx + 1); };
  btn.addEventListener('click', step._cb);
}
function disarmCheckpoint(){
  TOUR_STEPS.forEach(s=>{ if(s._cb){ const b = s.checkpoint && document.querySelector(s.checkpoint); b && b.removeEventListener('click', s._cb); delete s._cb; } });
}
function openTour(){
  $('tour-consent').hidden = false;
  $('tour-start').focus();
}
function startTour(){
  $('tour-consent').hidden = true;
  tourActive = true;
  showTab('screen');              // spotlights target the Screen tab
  showTourStep(0);
}
function focusTourReturn(){
  const ret = $('btn-tour');
  if(ret && ret.offsetParent !== null) ret.focus();
  else if($('btn-settings')) $('btn-settings').focus();
}
function endTour(){
  tourActive = false;
  tourPop.hidden = true;
  $('tour-spot').hidden = true;
  disarmCheckpoint();
  focusTourReturn();
}
function trapFocusIn(container, e){
  if(e.key !== 'Tab') return;
  const focusable = [...container.querySelectorAll('button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])')]
    .filter(el=>!el.disabled && el.offsetParent !== null);
  if(!focusable.length) return;
  const first = focusable[0], last = focusable[focusable.length - 1];
  if(e.shiftKey && document.activeElement === first){ e.preventDefault(); last.focus(); }
  else if(!e.shiftKey && document.activeElement === last){ e.preventDefault(); first.focus(); }
}
['tour-consent','tour-popup'].forEach(id=>{
  const el = $(id);
  if(el) el.addEventListener('keydown', e=>trapFocusIn(el, e));
});
$('btn-tour').addEventListener('click', openTour);
$('tour-later').addEventListener('click', ()=>{ $('tour-consent').hidden = true; focusTourReturn(); });
$('tour-start').addEventListener('click', startTour);
$('tour-skip').addEventListener('click', endTour);
$('tour-next').addEventListener('click', ()=>{ if(tourActive) showTourStep(tourIndex + 1); });
$('tour-prev').addEventListener('click', ()=>{ if(tourActive) showTourStep(tourIndex - 1); });
document.addEventListener('keydown', e=>{
  if(e.key === 'Escape'){
    if(!$('tour-consent').hidden){ $('tour-consent').hidden = true; focusTourReturn(); }
    else if(tourActive) endTour();
    else if(helpTipIndex >= 0) closeHelpTip(true);
  }
});
let tourRaf = null;
window.addEventListener('scroll', ()=>{
  if(!tourActive) return;
  if(tourRaf) return;
  tourRaf = requestAnimationFrame(()=>{ tourRaf = null; if(tourActive) positionTourStep(TOUR_STEPS[tourIndex]); });
}, {passive:true});
window.addEventListener('resize', ()=>{
  if(tourActive) positionTourStep(TOUR_STEPS[tourIndex]);
});

/* ── limit simulations ──────────────────────────────────── */
const NSV = 'http://www.w3.org/2000/svg';
function se(tag, attrs){ const el = document.createElementNS(NSV, tag); for(const k in attrs) el.setAttribute(k, attrs[k]); return el; }
function gaussCdf(x){ const s = x < 0 ? -1 : 1; const z = Math.abs(x)/Math.SQRT2;
  const t = 1/(1+0.3275911*z);
  return 0.5*(1 + s*(1-((((1.061405429*t-1.453152027)*t+1.421413741)*t-0.284496736)*t+0.254829592)*t*Math.exp(-z*z))); }
function gaussPdf(x){ return Math.exp(-x*x/2)/Math.sqrt(2*Math.PI); }
function randn(){ let u=0,v=0; while(u===0) u=Math.random(); while(v===0) v=Math.random();
  return Math.sqrt(-2*Math.log(u))*Math.cos(2*Math.PI*v); }
function rankP(cal, x){ let lo=0, hi=cal.length;
  while(lo<hi){ const mid=(lo+hi)>>1; if(cal[mid] >= x) hi=mid; else lo=mid+1; }
  return (1 + cal.length - lo) / (cal.length + 1); }

function plotFrame(id, w, h, pad, xDom, yDom){
  const svg = document.getElementById(id);
  svg.innerHTML = '';
  svg.setAttribute('viewBox', `0 0 ${w} ${h}`);
  const sX = v => pad + (v - xDom[0]) / (xDom[1] - xDom[0]) * (w - 2*pad);
  const sY = v => h - pad - (v - yDom[0]) / (yDom[1] - yDom[0]) * (h - 2*pad);
  svg.append(se('line', {x1:pad, y1:h-pad, x2:w-pad, y2:h-pad, stroke:'#c7c7cc', 'stroke-width':1}));
  svg.append(se('line', {x1:pad, y1:pad, x2:pad, y2:h-pad, stroke:'#c7c7cc', 'stroke-width':1}));
  const ticks = (v, label, isX) => {
    const t = se('text', {x: isX ? sX(v) : pad-6, y: isX ? h-pad+13 : sY(v)+3,
      'font-size':9, fill:'#a1a1aa', 'text-anchor': isX ? 'middle' : 'end'});
    t.textContent = label; svg.append(t);
  };
  [xDom[0], (xDom[0]+xDom[1])/2, xDom[1]].forEach(v=>ticks(v, String(Number(v.toFixed(2))), true));
  [yDom[0], (yDom[0]+yDom[1])/2, yDom[1]].forEach(v=>ticks(v, String(Number(v.toFixed(2))), false));
  return {svg, sX, sY};
}
function drawLine(f, pts, color, width, dash){
  const d = pts.map((p,i)=> (i?'L':'M') + f.sX(p[0]).toFixed(1) + ' ' + f.sY(p[1]).toFixed(1)).join(' ');
  f.svg.append(se('path', {d, fill:'none', stroke:color, 'stroke-width':width||2, 'stroke-dasharray':dash||''}));
}
function drawHLine(f, y, color, dash){
  f.svg.append(se('line', {x1:f.sX(0), y1:f.sY(y), x2:f.sX(1), y2:f.sY(y), stroke:color,
    'stroke-width':1.5, 'stroke-dasharray':dash||'5 4'}));
}
function drawMarker(f, x, y, color){
  f.svg.append(se('circle', {cx:f.sX(x), cy:f.sY(y), r:5, fill:color, stroke:'#fff', 'stroke-width':1.5}));
}
function drawBars(f, bars){
  const bw = 46;
  bars.forEach((b,i)=>{
    const x = 60 + i*110;
    const yTop = f.sY(b.value), yBase = f.sY(0);
    f.svg.append(se('rect', {x, y:yTop, width:bw, height:Math.max(1,yBase-yTop), rx:4, fill:b.color, opacity:0.85}));
    const t = se('text', {x:x+bw/2, y:f.sY(0)+16, 'font-size':10, fill:'#1d1d1f', 'text-anchor':'middle', 'font-weight':600});
    t.textContent = b.label; f.svg.append(t);
  });
}

// fixed calibration used by all simulations (m = 4,000, standard normal)
const SIM_CAL = Array.from({length: 4000}, () => randn()).sort((a,b)=>a-b);
const SIM_ALPHA = 0.05;

// 1 · distribution shift
(function(){
  const grid = Array.from({length: 41}, (_,i)=> i*0.05);
  const tv = d => Math.min(1, 2*gaussCdf(d/2)-1);
  const fpr = d => {
    let hits = 0; const n = 1500;
    for(let i=0;i<n;i++){ if(rankP(SIM_CAL, randn()+d) <= SIM_ALPHA) hits++; }
    return hits/n;
  };
  const fprCurve = grid.map(d=>[d, fpr(d)]);
  const boundCurve = grid.map(d=>[d, Math.min(1, SIM_ALPHA + tv(d))]);
  function render(){
    const d = parseFloat(document.getElementById('ds-delta').value);
    const f = plotFrame('ds-plot', 420, 210, 34, [0, 2], [0, 1]);
    drawLine(f, boundCurve, '#f59e0b', 2, '5 4');
    drawLine(f, fprCurve, '#22d3ee', 2);
    drawHLine(f, SIM_ALPHA, '#86868b');
    const est = fprCurve[Math.round(d/0.05)][1], bnd = Math.min(1, SIM_ALPHA + tv(d));
    drawMarker(f, d, est, '#22d3ee'); drawMarker(f, d, bnd, '#f59e0b');
    document.getElementById('ds-out').textContent = `δ=${d.toFixed(2)}`;
    document.getElementById('ds-note').textContent =
      `Simulated FPR at shift ${d.toFixed(2)}: ${(est*100).toFixed(1)}% (blue), bound α + TV: ${(bnd*100).toFixed(1)}% (amber). At δ=0 the FPR sits at α.`;
  }
  document.getElementById('ds-delta').addEventListener('input', render);
  render();
})();

// 2 · subgroups
(function(){
  function fprB(d){
    let hits = 0; const n = 800;
    for(let i=0;i<n;i++){ if(rankP(SIM_CAL, randn()+d) <= SIM_ALPHA) hits++; }
    return hits/n;
  }
  function render(){
    const d = parseFloat(document.getElementById('sg-delta').value);
    const pi = parseFloat(document.getElementById('sg-pi').value);
    const fb = fprB(d);
    const pooled = pi*fb + (1-pi)*SIM_ALPHA;
    const f = plotFrame('sg-plot', 420, 210, 34, [0, 1], [0, 1]);
    drawHLine(f, SIM_ALPHA, '#86868b');
    drawBars(f, [{label:'pooled', value:pooled, color:'#22d3ee'}, {label:'subgroup B', value:fb, color:'#f43f5e'}]);
    document.getElementById('sg-out').textContent = `π=${pi.toFixed(2)}`;
    document.getElementById('sg-note').textContent =
      `Subgroup B FPR ${(fb*100).toFixed(1)}% vs pooled ${(pooled*100).toFixed(1)}% vs α ${(SIM_ALPHA*100).toFixed(0)}% (gray line). Pooled control holds; subgroup B is unprotected.`;
  }
  document.getElementById('sg-delta').addEventListener('input', render);
  document.getElementById('sg-pi').addEventListener('input', render);
  render();
})();

// 3 · repeated deployment
(function(){
  function render(){
    const k = parseInt(document.getElementById('rd-k').value, 10);
    const a = parseFloat(document.getElementById('rd-alpha').value);
    const curve = Array.from({length: 50}, (_,i)=> [i+1, 1-Math.pow(1-a, i+1)]);
    const naive = Array.from({length: 50}, (_,i)=> [i+1, Math.min(1, a*(i+1))]);
    const f = plotFrame('rd-plot', 420, 210, 34, [1, 50], [0, 1]);
    drawLine(f, naive, '#f59e0b', 2, '5 4');
    drawLine(f, curve, '#22d3ee', 2);
    const fwer = 1-Math.pow(1-a, k);
    drawMarker(f, k, fwer, '#22d3ee');
    document.getElementById('rd-out').textContent = `K=${k}`;
    document.getElementById('rd-note').textContent =
      `K=${k} independent documents at α=${a.toFixed(3)}: P(any false alert) = ${(fwer*100).toFixed(1)}% (blue). The naive α·K bound (amber) caps at 1.`;
  }
  document.getElementById('rd-k').addEventListener('input', render);
  document.getElementById('rd-alpha').addEventListener('input', render);
  render();
})();

// 4 · interpretation
(function(){
  const XMIN = -2.5, XMAX = 3;
  function curves(mu, pi){
    const xs = [], ps = [], posts = [];
    for(let i=0;i<=60;i++){
      const x = XMIN + (XMAX-XMIN)*i/60;
      const p = rankP(SIM_CAL, x);
      const f1 = gaussPdf(x-mu), f0 = gaussPdf(x);
      const post = pi*f1 / (pi*f1 + (1-pi)*f0);
      xs.push(x); ps.push(p); posts.push(post);
    }
    return {xs, ps, posts};
  }
  function render(){
    const x = parseFloat(document.getElementById('ip-x').value);
    const pi = parseFloat(document.getElementById('ip-pi').value);
    const mu = parseFloat(document.getElementById('ip-mu').value);
    const {xs, ps, posts} = curves(mu, pi);
    const f = plotFrame('ip-plot', 420, 210, 34, [XMIN, XMAX], [0, 1]);
    drawLine(f, ps.map((p,i)=>[xs[i], p]), '#22d3ee', 2);
    drawLine(f, posts.map((p,i)=>[xs[i], p]), '#f43f5e', 2);
    drawHLine(f, SIM_ALPHA, '#86868b');
    const p = rankP(SIM_CAL, x);
    const f1 = gaussPdf(x-mu), f0 = gaussPdf(x);
    const post = pi*f1 / (pi*f1 + (1-pi)*f0);
    drawMarker(f, x, p, '#22d3ee'); drawMarker(f, x, post, '#f43f5e');
    document.getElementById('ip-out').textContent = `x=${x.toFixed(2)}`;
    document.getElementById('ip-note').textContent =
      `x=${x.toFixed(2)}: conformal p = ${(p*100).toFixed(1)}% (blue), posterior P(AI|x) = ${(post*100).toFixed(1)}% (red) under π=${pi.toFixed(2)}, μ=${mu.toFixed(1)}. A small p is not a posterior.`;
  }
  document.getElementById('ip-x').addEventListener('input', render);
  document.getElementById('ip-pi').addEventListener('input', render);
  document.getElementById('ip-mu').addEventListener('input', render);
  render();
})();

/* ── How it Works entrance choreography ── */
const motionGroups = [
  ['#tab-how .steps > .step', [0, .08, .16]],
  ['#tab-how .route', [0]],
  ['#tab-how .route-step', [0, .06, .12, .18]],
  ['#tab-how .route-arrow', [0, .06, .12]],
  ['#tab-how .const-card', [0, .12]],
  ['#tab-how .how-table', [0]],
  ['#tab-how .calc-row', [0]],
  ['#tab-how .limits', [0]],
  ['#tab-bench .param-group', [0, .06, .12]],
];
motionGroups.forEach(([selector, delays])=>{
  document.querySelectorAll(selector).forEach((el, index)=>{
    el.classList.add('anim-rise');
    el.style.animationDelay = `${delays[index % delays.length]}s`;
  });
});

const motionItems = document.querySelectorAll('.anim-rise');
if('IntersectionObserver' in window){
  const motionObserver = new IntersectionObserver(entries=>{
    entries.forEach(entry=>{
      if(!entry.isIntersecting) return;
      const el = entry.target;
      el.classList.add('visible');
      el.addEventListener('animationend', ()=>el.classList.add('done'), {once:true});
      motionObserver.unobserve(el);
    });
  }, {threshold:.12, rootMargin:'0px 0px -8% 0px'});
  motionItems.forEach(el=>motionObserver.observe(el));
}else{
  motionItems.forEach(el=>el.classList.add('done'));
}

applyHash();
resolutionHint();
