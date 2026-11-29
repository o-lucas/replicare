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
// Arquivo recuperado de uma análise anterior. Alguns navegadores não aceitam
// atribuir `input.files`, então o envio usa este arquivo como fallback.
let pendingFile = null;

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function setHidden(id, hidden) {
  $(id).classList.toggle('hidden', hidden);
}

// Etapas reais emitidas por src/api/progress.py. O grafo só avança quando o
// backend confirma o marco; o pulso indica atividade entre eventos.
const PROGRESS_STAGES = ['recebido', 'territorio', 'amostra', 'leitura', 'sintese'];
const PROGRESS_COPY = {
  recebido: { titulo: 'Arte recebida', detalhe: 'Preparando o recorte do público…' },
  territorio: { titulo: 'Lendo o território', detalhe: 'Cruzando o recorte com as células do Censo 2022…' },
  amostra: { titulo: 'Montando a plateia', detalhe: 'Sorteando personas do Censo com o comportamento digital da TIC…' },
  leitura: { titulo: 'Lendo a arte com as personas', detalhe: 'Três barreiras de compra, duas rodadas cada.' },
  sintese: { titulo: 'Consolidando o diagnóstico', detalhe: 'Somando notas, confiança e objeções.' },
};
const INITIAL_PROGRESS = {
  etapa: 'recebido',
  indice: 1,
  total: PROGRESS_STAGES.length,
  estado: 'em_curso',
  chamadas_concluidas: 0,
  chamadas_total: 0,
  amostra: null,
};

const numberFormat = new Intl.NumberFormat('pt-BR');
const compactFormat = new Intl.NumberFormat('pt-BR', { notation: 'compact', maximumFractionDigits: 1 });
const percentFormat = new Intl.NumberFormat('pt-BR', { style: 'percent', maximumFractionDigits: 0 });

function stageIndex(stage) {
  const index = PROGRESS_STAGES.indexOf(stage);
  return index === -1 ? 0 : index;
}

function describeProgress(progress) {
  if (progress.estado === 'concluido') {
    return { titulo: 'Diagnóstico pronto', detalhe: 'Abrindo o relatório…' };
  }
  const base = PROGRESS_COPY[progress.etapa] || PROGRESS_COPY.recebido;
  const amostra = progress.amostra || {};
  if (progress.etapa === 'territorio' && amostra.populacao) {
    const populacao = compactFormat.format(amostra.populacao);
    const celulas = numberFormat.format(amostra.celulas || 0);
    return { titulo: base.titulo, detalhe: `${populacao} pessoas no Censo 2022 · ${celulas} células no recorte` };
  }
  if (progress.etapa === 'amostra' && amostra.personas) {
    const partes = [
      `${numberFormat.format(amostra.personas)} personas simuladas`,
      `${numberFormat.format(amostra.assentos || 0)} personas-vozes`,
    ];
    if (typeof amostra.cobertura === 'number') partes.push(`${percentFormat.format(amostra.cobertura)} de cobertura`);
    return { titulo: base.titulo, detalhe: partes.join(' · ') };
  }
  if (progress.etapa === 'leitura' && progress.chamadas_total) {
    const feitas = progress.chamadas_concluidas || 0;
    const detalhe = feitas
      ? `${feitas} de ${progress.chamadas_total} leituras concluídas`
      : `Iniciando ${progress.chamadas_total} leituras em paralelo…`;
    return { titulo: base.titulo, detalhe };
  }
  return base;
}

function progressFraction(progress, index, total) {
  if (progress.estado === 'concluido') return 1;
  let fraction = index / total;
  if (progress.etapa === 'leitura' && progress.chamadas_total) {
    const done = Math.min(progress.chamadas_concluidas || 0, progress.chamadas_total);
    fraction = (index + done / progress.chamadas_total) / total;
  }
  return Math.min(1, Math.max(0.06, fraction));
}

function renderProgress(progress) {
  const data = { ...INITIAL_PROGRESS, ...(progress || {}) };
  const index = stageIndex(data.etapa);
  const total = data.total || PROGRESS_STAGES.length;
  const finished = data.estado === 'concluido';

  const { titulo, detalhe } = describeProgress(data);
  const phase = $('overlay-phase');
  if (phase && phase.textContent !== titulo) {
    phase.textContent = titulo;
    phase.classList.remove('is-swapping');
    void phase.offsetWidth;
    phase.classList.add('is-swapping');
  }
  const detail = $('overlay-detail');
  if (detail) detail.textContent = detalhe;

  const graph = $('overlay-graph');
  if (graph) {
    graph.querySelectorAll('[data-stage]').forEach((group) => {
      const groupIndex = stageIndex(group.dataset.stage);
      const done = finished || groupIndex < index;
      group.classList.toggle('is-done', done);
      group.classList.toggle('is-active', !done && groupIndex === index);
    });
    graph.querySelectorAll('[data-edge]').forEach((edge) => {
      edge.classList.toggle('is-done', finished || Number(edge.dataset.edge) < index);
    });
    const feitas = Math.min(data.chamadas_concluidas || 0, data.chamadas_total || 0);
    graph.querySelectorAll('.pg-call').forEach((node) => {
      const order = Number(node.dataset.call);
      const done = finished || order <= feitas;
      node.classList.toggle('is-done', done);
      node.classList.toggle('is-active', !done && data.etapa === 'leitura' && order === feitas + 1);
    });
  }

  const percent = Math.round(progressFraction(data, index, total) * 100);
  const fill = $('overlay-bar-fill');
  if (fill) fill.style.width = `${percent}%`;
  const track = $('overlay-bar');
  if (track) track.setAttribute('aria-valuenow', String(percent));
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
  renderProgress(INITIAL_PROGRESS);
}

function closeOverlay(onClosed) {
  const overlay = $('overlay');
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

function currentArtwork() {
  const input = $('imagem');
  return (input && input.files && input.files[0]) || pendingFile;
}

function updateSummary() {
  const file = currentArtwork();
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
  renderPreview(currentArtwork());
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
    if (input.files && input.files[0]) pendingFile = null;
    renderPreview(input.files && input.files[0] ? input.files[0] : pendingFile);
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

function repeatFormState(simulation) {
  const filtros = (simulation && simulation.filtros) || {};
  const sliders = {};
  for (const config of STEP_FILTERS) {
    const wanted = filtros[config.id] || '';
    const index = config.steps.findIndex((step) => step.value === wanted);
    sliders[config.id] = index >= 0 ? index : 0;
  }
  const raw = String((simulation && simulation.uf) || '');
  const ufs = raw
    ? raw.split(',').map((code) => code.trim().toUpperCase()).filter(Boolean)
    : [];
  const imagem = (simulation && simulation.imagem) || {};
  return {
    legenda: (simulation && simulation.legenda) || '',
    contexto: (simulation && simulation.contexto_oferta) || '',
    sliders,
    ufs,
    imageUrl: imagem.url || '',
    mime: imagem.mime || '',
    criadaEm: (simulation && simulation.criada_em) || '',
  };
}

const REPEAT_EXTENSIONS = { 'image/png': 'png', 'image/webp': 'webp', 'image/gif': 'gif' };

async function loadRepeatImage(state) {
  if (!state.imageUrl) return false;
  const response = await fetch(state.imageUrl, { cache: 'no-store' });
  if (!response.ok) return false;
  const blob = await response.blob();
  const mime = state.mime || blob.type || 'image/jpeg';
  const name = `arte-repetida.${REPEAT_EXTENSIONS[mime] || 'jpg'}`;
  pendingFile = typeof File === 'function' ? new File([blob], name, { type: mime }) : blob;
  renderPreview(pendingFile);
  return true;
}

function showRepeatNotice(message) {
  const box = $('repeat-notice');
  if (!box) return;
  box.textContent = message;
  box.classList.toggle('hidden', !message);
}

function repeatDate(iso) {
  if (!iso) return '';
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return '';
  return ` de ${date.toLocaleDateString('pt-BR')}`;
}

async function restoreRepeat() {
  const params = new URLSearchParams(window.location.search);
  const id = params.get('repetir');
  if (!id) return;
  try {
    const response = await fetch(`/api/v1/simulacoes/${encodeURIComponent(id)}`, { cache: 'no-store' });
    if (!response.ok) throw new Error(await parseError(response));
    const simulation = await response.json();
    const state = repeatFormState(simulation);

    $('legenda').value = state.legenda;
    $('contexto_oferta').value = state.contexto;
    for (const [filterId, index] of Object.entries(state.sliders)) {
      const input = $(filterId);
      if (!input) continue;
      input.value = String(index);
      input.dispatchEvent(new Event('input'));
    }

    // Lista vazia de UF significa "Brasil": marca todas.
    const wanted = new Set(state.ufs);
    const all = state.ufs.length === 0;
    document.querySelectorAll('#uf-selector .uf-state input').forEach((input) => {
      const target = all || wanted.has(input.value);
      if (input.checked !== target) {
        input.checked = target;
        input.dispatchEvent(new Event('change'));
      }
    });

    const hasImage = await loadRepeatImage(state);
    updateSummary();
    showRepeatNotice(
      hasImage
        ? `Repetindo a análise${repeatDate(state.criadaEm)} com a mesma arte e os mesmos filtros. A leitura é uma nova amostra: o resultado pode variar.`
        : `Repetindo a análise${repeatDate(state.criadaEm)} com os mesmos filtros. A arte original não está mais disponível: envie a imagem de novo.`
    );
  } catch (error) {
    showRepeatNotice(
      `Não foi possível recuperar a análise anterior (${error.message}). Preencha os campos e envie de novo.`
    );
  } finally {
    history.replaceState({}, '', window.location.pathname);
  }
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
  const file = currentArtwork();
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
      if (data.progresso) renderProgress(data.progresso);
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
  restoreRepeat();
}

document.addEventListener('DOMContentLoaded', init);
