'use strict';

const UF_REGIONS = [
  {
    id: 'Norte',
    label: 'Norte',
    ufs: [
      ['AC', 'Acre'], ['AP', 'Amapá'], ['AM', 'Amazonas'], ['PA', 'Pará'],
      ['RO', 'Rondônia'], ['RR', 'Roraima'], ['TO', 'Tocantins'],
    ],
  },
  {
    id: 'Nordeste',
    label: 'Nordeste',
    ufs: [
      ['AL', 'Alagoas'], ['BA', 'Bahia'], ['CE', 'Ceará'], ['MA', 'Maranhão'],
      ['PB', 'Paraíba'], ['PE', 'Pernambuco'], ['PI', 'Piauí'],
      ['RN', 'Rio Grande do Norte'], ['SE', 'Sergipe'],
    ],
  },
  {
    id: 'Centro-Oeste',
    label: 'Centro-Oeste',
    ufs: [
      ['DF', 'Distrito Federal'], ['GO', 'Goiás'], ['MT', 'Mato Grosso'], ['MS', 'Mato Grosso do Sul'],
    ],
  },
  {
    id: 'Sudeste',
    label: 'Sudeste',
    ufs: [
      ['ES', 'Espírito Santo'], ['MG', 'Minas Gerais'], ['RJ', 'Rio de Janeiro'], ['SP', 'São Paulo'],
    ],
  },
  {
    id: 'Sul',
    label: 'Sul',
    ufs: [
      ['PR', 'Paraná'], ['RS', 'Rio Grande do Sul'], ['SC', 'Santa Catarina'],
    ],
  },
];

const $ = (id) => document.getElementById(id);

const STEP_FILTERS = [
  {
    id: 'idade',
    label: 'Idade',
    steps: [
      { value: '', label: 'Todas' },
      { value: '18-29', label: '18–29' },
      { value: '30-44', label: '30–44' },
      { value: '45-59', label: '45–59' },
      { value: '60+', label: '60+' },
    ],
  },
  {
    id: 'renda_sm',
    label: 'Renda familiar',
    steps: [
      { value: '', label: 'Todas' },
      { value: 'ate_1', label: 'Até 1 sal. mín.', full: 'Até 1 salário mínimo' },
      { value: '1_3', label: '1–3 sal. mín.', full: '1–3 salários mínimos' },
      { value: 'mais_3', label: '+3 sal. mín.', full: '+3 salários mínimos' },
    ],
  },
  {
    id: 'escolaridade',
    label: 'Escolaridade',
    hint: ['Baixa: até fundamental', 'Média: ensino médio', 'Alta: superior ou mais'],
    steps: [
      { value: '', label: 'Todas' },
      { value: 'Baixa', label: 'Baixa' },
      { value: 'Media', label: 'Média' },
      { value: 'Alta', label: 'Alta' },
    ],
  },
  {
    id: 'sexo',
    label: 'Sexo',
    steps: [
      { value: '', label: 'Todos' },
      { value: 'M', label: 'Masculino' },
      { value: 'F', label: 'Feminino' },
    ],
  },
];
const STEP_CONFIGS = Object.fromEntries(STEP_FILTERS.map((config) => [config.id, config]));

let currentId = null;
let timer = null;
let pollAttempts = 0;

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function setHidden(id, hidden) {
  $(id).classList.toggle('hidden', hidden);
}

const OVERLAY_PHASES = [
  'Segmentando o público…',
  'Criando personas…',
  'Analisando o criativo…',
  'Consolidando as objeções…',
];
let phaseTimer = null;
let phaseIndex = 0;

function showPhase(index) {
  const box = $('overlay-phase');
  if (!box) return;
  box.textContent = OVERLAY_PHASES[index % OVERLAY_PHASES.length];
  box.classList.remove('is-swapping');
  void box.offsetWidth;
  box.classList.add('is-swapping');
}

function startPhases() {
  clearInterval(phaseTimer);
  phaseIndex = 0;
  showPhase(phaseIndex);
  phaseTimer = setInterval(() => {
    phaseIndex += 1;
    showPhase(phaseIndex);
  }, 2600);
}

function stopPhases() {
  clearInterval(phaseTimer);
  phaseTimer = null;
}

function openOverlay() {
  const overlay = $('overlay');
  overlay.classList.remove('hidden');
  document.body.classList.add('overlay-open');
  setHidden('overlay-loading', false);
  setHidden('overlay-error', true);
  void overlay.offsetWidth;
  overlay.classList.add('is-visible');
  const panel = overlay.querySelector('.overlay-panel');
  if (panel) panel.focus({ preventScroll: true });
  startPhases();
}

function closeOverlay(onClosed) {
  const overlay = $('overlay');
  stopPhases();
  overlay.classList.remove('is-visible');
  document.body.classList.remove('overlay-open');
  window.setTimeout(() => {
    overlay.classList.add('hidden');
    setHidden('overlay-loading', false);
    setHidden('overlay-error', true);
    if (typeof onClosed === 'function') onClosed();
  }, 220);
}

function showError(message) {
  const overlay = $('overlay');
  if (overlay.classList.contains('hidden')) openOverlay();
  stopPhases();
  setHidden('overlay-loading', true);
  setHidden('overlay-error', false);
  $('overlay-error-text').textContent = message;
  const back = $('overlay-back');
  if (back) back.focus({ preventScroll: true });
}

function setBusy(busy) {
  $('submit').disabled = busy;
  $('submit').textContent = busy ? 'Analisando…' : 'Analisar arte';
}

function buildSliderField(config) {
  const container = document.querySelector(`.slider-field[data-filter="${config.id}"]`);
  if (!container) return;
  const max = config.steps.length - 1;
  const input = document.createElement('input');
  input.type = 'range';
  input.id = config.id;
  input.name = config.id;
  input.min = 0;
  input.max = max;
  input.step = 1;
  input.value = 0;
  input.setAttribute('aria-label', config.label);

  const output = el('output', 'slider-value', config.steps[0].label);
  output.htmlFor = config.id;

  const head = el('div', 'slider-head');
  const label = el('label', null, config.label);
  label.htmlFor = config.id;
  head.appendChild(label);
  head.appendChild(output);

  const ticks = el('div', 'slider-ticks');
  config.steps.forEach((step, index) => {
    const tick = el('button', 'slider-tick', step.label);
    tick.type = 'button';
    tick.dataset.index = index;
    tick.addEventListener('click', () => {
      input.value = index;
      input.dispatchEvent(new Event('input'));
    });
    ticks.appendChild(tick);
  });

  const sync = () => {
    const index = Number(input.value);
    const step = config.steps[index];
    output.textContent = step.full || step.label;
    input.style.setProperty('--fill', `${max === 0 ? 0 : (index / max) * 100}%`);
    [...ticks.children].forEach((tick, i) => tick.classList.toggle('active', i === index));
  };
  input.addEventListener('input', sync);

  container.appendChild(head);
  container.appendChild(input);
  container.appendChild(ticks);
  if (config.hint) {
    const hint = el('ul', 'slider-hint');
    (Array.isArray(config.hint) ? config.hint : [config.hint]).forEach((text) => {
      hint.appendChild(el('li', null, text));
    });
    container.appendChild(hint);
  }
  sync();
}

function initStepFilters() {
  STEP_FILTERS.forEach(buildSliderField);
}

function selectedUfs() {
  return [...document.querySelectorAll('#uf-selector .uf-state input:checked')]
    .map((input) => input.value);
}

function buildUfSelector() {
  const root = $('uf-selector');
  if (!root) return;
  const stateInputs = [];
  const stateByUf = new Map();
  const stateNames = new Map();

  const box = el('div', 'uf-box');
  const boxHead = el('div', 'uf-box-head');
  boxHead.appendChild(el('span', 'uf-box-title', 'Região e UF'));
  boxHead.appendChild(el('span', 'uf-box-hint', 'Marque todas as regiões ou escolha estados específicos'));
  box.appendChild(boxHead);

  const layout = el('div', 'uf-layout');
  const map = el('div', 'uf-map');
  map.setAttribute('aria-hidden', 'true');
  const controls = el('div', 'uf-controls');
  layout.appendChild(map);
  layout.appendChild(controls);
  box.appendChild(layout);

  const allLabel = el('label', 'uf-all');
  const allCheckbox = document.createElement('input');
  allCheckbox.type = 'checkbox';
  allCheckbox.id = 'uf-todas';
  allLabel.appendChild(allCheckbox);
  allLabel.appendChild(el('span', null, 'Todas as regiões'));
  controls.appendChild(allLabel);

  const regionsBox = el('div', 'uf-regions');
  controls.appendChild(regionsBox);

  const syncAll = () => {
    const checked = stateInputs.filter((input) => input.checked).length;
    allCheckbox.checked = checked > 0 && checked === stateInputs.length;
    allCheckbox.indeterminate = checked > 0 && checked < stateInputs.length;
  };

  const syncMap = () => {
    map.querySelectorAll('.uf-map-state').forEach((path) => {
      const input = stateByUf.get(path.dataset.uf);
      path.classList.toggle('is-selected', Boolean(input && input.checked));
    });
  };

  for (const region of UF_REGIONS) {
    const regionBox = el('div', 'uf-region');
    const head = el('label', 'uf-region-head');
    const regionCheckbox = document.createElement('input');
    regionCheckbox.type = 'checkbox';
    regionCheckbox.id = `uf-region-${region.id}`;
    head.appendChild(regionCheckbox);
    head.appendChild(el('span', null, region.label));
    head.appendChild(el('span', 'uf-count', `${region.ufs.length} UFs`));

    const stateGrid = el('div', 'uf-state-grid');
    const regionInputs = [];
    for (const [code, name] of region.ufs) {
      const stateLabel = el('label', 'uf-state');
      const stateCheckbox = document.createElement('input');
      stateCheckbox.type = 'checkbox';
      stateCheckbox.value = code;
      stateLabel.appendChild(stateCheckbox);
      stateLabel.appendChild(el('span', null, name));
      stateGrid.appendChild(stateLabel);
      stateInputs.push(stateCheckbox);
      regionInputs.push(stateCheckbox);
      stateByUf.set(code, stateCheckbox);
      stateNames.set(code, name);
    }

    const syncRegion = () => {
      const checked = regionInputs.filter((input) => input.checked).length;
      regionCheckbox.checked = checked > 0 && checked === regionInputs.length;
      regionCheckbox.indeterminate = checked > 0 && checked < regionInputs.length;
    };

    regionInputs.forEach((input) => input.addEventListener('change', () => {
      syncRegion();
      syncAll();
      syncMap();
    }));
    regionCheckbox.addEventListener('change', () => {
      const target = regionCheckbox.checked;
      regionInputs.forEach((input) => { input.checked = target; });
      syncRegion();
      syncAll();
      syncMap();
    });

    regionBox.appendChild(head);
    regionBox.appendChild(stateGrid);
    regionsBox.appendChild(regionBox);
  }

  allCheckbox.addEventListener('change', () => {
    const target = allCheckbox.checked;
    stateInputs.forEach((input) => { input.checked = target; });
    regionsBox.querySelectorAll('.uf-region').forEach((regionBox) => {
      const regionCheckbox = regionBox.querySelector('.uf-region-head input');
      if (regionCheckbox) {
        regionCheckbox.checked = target;
        regionCheckbox.indeterminate = false;
      }
    });
    syncAll();
    syncMap();
  });

  if (typeof BR_STATES !== 'undefined') {
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('viewBox', '0 0 198500 194000');
    svg.setAttribute('class', 'uf-map-svg');
    for (const code of Object.keys(BR_STATES)) {
      const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
      path.setAttribute('d', BR_STATES[code]);
      path.setAttribute('class', 'uf-map-state');
      path.dataset.uf = code;
      const title = document.createElementNS('http://www.w3.org/2000/svg', 'title');
      title.textContent = stateNames.get(code) || code;
      path.appendChild(title);
      path.addEventListener('click', () => {
        const input = stateByUf.get(code);
        if (input) input.click();
      });
      svg.appendChild(path);
    }
    map.appendChild(svg);
    syncMap();
  }

  root.appendChild(box);
}

function initUfSelector() {
  buildUfSelector();
}

function currentStepValue(id) {
  const config = STEP_CONFIGS[id];
  if (!config) return '';
  const step = config.steps[Number($(id).value)];
  return step.full || step.label;
}

function summaryRegionsData() {
  const selected = selectedUfs();
  if (!selected.length) return [];
  const allUfs = UF_REGIONS.flatMap((region) => region.ufs.map(([code]) => code));
  if (selected.length === allUfs.length) return [{ label: 'Todas as regiões', regionId: null }];
  const items = [];
  for (const region of UF_REGIONS) {
    const codes = region.ufs.map(([code]) => code);
    const count = codes.filter((code) => selected.includes(code)).length;
    if (count === codes.length) items.push({ label: region.label, regionId: region.id });
    else if (count > 0) items.push({ label: `${region.label} (parcial)`, regionId: region.id });
  }
  return items;
}

let tooltipEl = null;

function ensureTooltip() {
  if (!tooltipEl) {
    tooltipEl = el('div', 'tooltip hidden');
    tooltipEl.setAttribute('role', 'tooltip');
    document.body.appendChild(tooltipEl);
  }
  return tooltipEl;
}

function hideTooltip() {
  if (tooltipEl) tooltipEl.classList.add('hidden');
}

function showRegionTooltip(regionId, anchor) {
  const region = UF_REGIONS.find((r) => r.id === regionId);
  if (!region) return;
  const selected = new Set(selectedUfs());
  const names = region.ufs
    .filter(([code]) => selected.has(code))
    .map(([, name]) => name);
  if (!names.length) return;
  const tip = ensureTooltip();
  tip.replaceChildren();
  tip.appendChild(el('strong', null, region.label));
  const list = el('ul');
  names.forEach((name) => list.appendChild(el('li', null, name)));
  tip.appendChild(list);
  tip.classList.remove('hidden');
  const rect = anchor.getBoundingClientRect();
  tip.style.right = `${Math.max(8, window.innerWidth - rect.right)}px`;
  tip.style.top = `${rect.bottom + 8}px`;
}

function renderSummaryRegions() {
  const box = $('sum-regioes');
  box.replaceChildren();
  const items = summaryRegionsData();
  if (!items.length) {
    box.textContent = 'Nenhuma região';
    box.classList.add('muted');
    return;
  }
  box.classList.remove('muted');
  hideTooltip();
  for (const item of items) {
    if (!item.regionId) {
      box.appendChild(el('span', null, item.label));
      continue;
    }
    const chip = el('button', 'summary-region', item.label);
    chip.type = 'button';
    chip.addEventListener('mouseenter', () => showRegionTooltip(item.regionId, chip));
    chip.addEventListener('mouseleave', hideTooltip);
    chip.addEventListener('focus', () => showRegionTooltip(item.regionId, chip));
    chip.addEventListener('blur', hideTooltip);
    box.appendChild(chip);
  }
}

function updateSummary() {
  const file = $('imagem').files[0];
  const art = $('sum-arte');
  art.textContent = file ? '✓ Selecionada' : '✗ Nenhuma';
  art.classList.toggle('ok', Boolean(file));
  art.classList.toggle('muted', !file);

  const text = $('legenda').value.trim();
  $('sum-texto').textContent = text
    ? `${text.slice(0, 40)}${text.length > 40 ? '…' : ''}`
    : '—';

  const offerContext = $('contexto_oferta').value.trim();
  $('sum-contexto').textContent = offerContext
    ? `${offerContext.slice(0, 40)}${offerContext.length > 40 ? '…' : ''}`
    : '—';

  $('sum-idade').textContent = currentStepValue('idade');
  $('sum-renda').textContent = currentStepValue('renda_sm');
  $('sum-escolaridade').textContent = currentStepValue('escolaridade');
  $('sum-sexo').textContent = currentStepValue('sexo');
  renderSummaryRegions();
}

let previewUrl = null;

function renderPreview(file) {
  const preview = $('preview');
  const name = $('file-name');
  if (previewUrl) {
    URL.revokeObjectURL(previewUrl);
    previewUrl = null;
  }
  if (!file) {
    if (name) name.textContent = '';
    if (preview) {
      preview.classList.add('hidden');
      preview.removeAttribute('src');
    }
    return;
  }
  try {
    previewUrl = URL.createObjectURL(file);
    preview.src = previewUrl;
    preview.classList.remove('hidden');
    name.textContent = `${file.name || 'arte selecionada'} · ${(file.size / 1024 / 1024).toFixed(1)} MiB`;
  } catch (_) {
    const input = $('imagem');
    if (input) input.value = '';
    preview.classList.add('hidden');
    preview.removeAttribute('src');
    name.textContent = '';
  }
}

function syncFileSelection() {
  const input = $('imagem');
  const file = input && input.files && input.files[0];
  renderPreview(file || null);
  updateSummary();
}

function initPreview() {
  const input = $('imagem');
  const drop = $('drop');

  // Alguns navegadores (ex.: Firefox) mantêm o arquivo no file input ao
  // recarregar. Re-renderizamos a prévia para a UI refletir esse arquivo.
  renderPreview(input.files && input.files[0] ? input.files[0] : null);
  window.addEventListener('load', syncFileSelection);
  window.addEventListener('pageshow', () => {
    syncFileSelection();
    window.setTimeout(syncFileSelection, 150);
  });

  input.addEventListener('change', () => {
    renderPreview(input.files && input.files[0] ? input.files[0] : null);
  });
  ['dragenter', 'dragover'].forEach((name) => drop.addEventListener(name, (event) => {
    event.preventDefault();
    drop.classList.add('dragover');
  }));
  ['dragleave', 'drop'].forEach((name) => drop.addEventListener(name, () => drop.classList.remove('dragover')));
  drop.addEventListener('drop', (event) => {
    event.preventDefault();
    if (event.dataTransfer.files.length) {
      input.files = event.dataTransfer.files;
      input.dispatchEvent(new Event('change'));
    }
  });
}

async function checkDemo() {
  try {
    const response = await fetch('/health', { cache: 'no-store' });
    const health = await response.json();
    if (health.llm_provider === 'fake') setHidden('demo-banner', false);
  } catch (_) {
    // O formulário ainda pode funcionar; o erro real aparece no envio.
  }
}

function formPayload() {
  const file = $('imagem').files[0];
  if (!file) throw new Error('Selecione uma imagem.');
  const ufs = selectedUfs();
  if (!ufs.length) throw new Error('Selecione ao menos uma região ou UF.');
  const allUfs = UF_REGIONS.flatMap((region) => region.ufs.map(([code]) => code));
  const uf = ufs.length === allUfs.length ? '' : ufs.join(',');
  if (file.size > 10 * 1024 * 1024) throw new Error('A imagem deve ter no máximo 10 MiB.');
  if (!['image/jpeg', 'image/png', 'image/webp', 'image/gif'].includes(file.type)) {
    throw new Error('Envie JPEG, PNG, WebP ou GIF.');
  }
  const data = new FormData();
  data.append('imagem', file);
  data.append('uf', uf);
  const caption = $('legenda').value.trim();
  if (caption) data.append('legenda', caption);
  const offerContext = $('contexto_oferta').value.trim();
  if (offerContext) data.append('contexto_oferta', offerContext);
  for (const id of ['idade', 'renda_sm', 'escolaridade', 'sexo']) {
    const value = STEP_CONFIGS[id].steps[Number($(id).value)].value;
    if (value) data.append(id, value);
  }
  return data;
}

async function parseError(response) {
  try {
    const body = await response.json();
    if (typeof body.detail === 'string') return body.detail;
    if (Array.isArray(body.detail)) return body.detail.map((item) => item.msg).join('; ');
  } catch (_) { /* fallback */ }
  return `Falha HTTP ${response.status}.`;
}

async function submit(event) {
  event.preventDefault();
  $('form-error').classList.add('hidden');
  let payload;
  try {
    payload = formPayload();
  } catch (error) {
    $('form-error').textContent = error.message;
    $('form-error').classList.remove('hidden');
    return;
  }

  clearTimeout(timer);
  currentId = null;
  pollAttempts = 0;
  setBusy(true);
  openOverlay();

  try {
    const response = await fetch('/api/v1/simulacoes', { method: 'POST', body: payload });
    if (!response.ok) throw new Error(await parseError(response));
    const created = await response.json();
    currentId = created.simulacao_id;
    schedulePoll(0);
  } catch (error) {
    setBusy(false);
    showError(error.message);
  }
}

function schedulePoll(delay) {
  clearTimeout(timer);
  timer = setTimeout(poll, delay);
}

async function poll() {
  if (!currentId) return;
  pollAttempts += 1;
  if (pollAttempts > 150) {
    setBusy(false);
    showError('A simulação demorou mais de 5 minutos. Tente novamente ou reduza o escopo.');
    return;
  }
  try {
    const response = await fetch(`/api/v1/simulacoes/${encodeURIComponent(currentId)}`, { cache: 'no-store' });
    if (!response.ok) throw new Error(await parseError(response));
    const data = await response.json();
    if (data.status === 'processando') {
      schedulePoll(2000);
      return;
    }
    setBusy(false);
    if (data.status === 'erro') {
      showError(data.erro || 'A simulação terminou com erro.');
      return;
    }
    if (!data.resultado) {
      showError('A simulação terminou sem resultado.');
      return;
    }
    window.location.assign(`/relatorio/${encodeURIComponent(currentId)}`);
  } catch (error) {
    setBusy(false);
    showError(error.message);
  }
}

function init() {
  initUfSelector();
  initStepFilters();
  initPreview();
  const back = $('overlay-back');
  if (back) back.addEventListener('click', () => closeOverlay(() => setBusy(false)));
  $('form').addEventListener('input', updateSummary);
  $('form').addEventListener('change', updateSummary);
  updateSummary();
  checkDemo();
  $('form').addEventListener('submit', submit);
}

document.addEventListener('DOMContentLoaded', init);
