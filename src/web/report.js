'use strict';

const ARCHETYPE_LABELS = {
  Metodico: 'Confiança e segurança',
  Competitivo: 'Valor e custo',
  Espontaneo: 'Clareza e atenção',
};

const UF_REGION_MAP = {
  AC: 'Norte', AP: 'Norte', AM: 'Norte', PA: 'Norte', RO: 'Norte', RR: 'Norte', TO: 'Norte',
  AL: 'Nordeste', BA: 'Nordeste', CE: 'Nordeste', MA: 'Nordeste', PB: 'Nordeste',
  PE: 'Nordeste', PI: 'Nordeste', RN: 'Nordeste', SE: 'Nordeste',
  DF: 'Centro-Oeste', GO: 'Centro-Oeste', MT: 'Centro-Oeste', MS: 'Centro-Oeste',
  ES: 'Sudeste', MG: 'Sudeste', RJ: 'Sudeste', SP: 'Sudeste',
  PR: 'Sul', RS: 'Sul', SC: 'Sul',
};

const RENDA_LABELS = {
  ate_1: 'Até 1 salário mínimo',
  '1_3': '1–3 salários mínimos',
  mais_3: '+3 salários mínimos',
};

const ESCOLARIDADE_LABELS = { Baixa: 'Baixa', Media: 'Média', Alta: 'Alta' };
const RENDA_DIST_LABELS = { ate_1: 'até 1 SM', '1_3': '1–3 SM', mais_3: '+3 SM' };
const SEXO_LABELS = { M: 'Masculino', F: 'Feminino' };

// Linguagem de balcão para o relatório do ME/MEI. O ID técnico continua
// sendo a chave; estes rótulos são só de apresentação.
const MEI_LABELS = {
  preco_percebido: 'O preço parece alto pelo que entrega',
  preco_ausente: 'Falta dizer quanto custa',
  frete: 'O frete encarece ou não está claro',
  prazo_entrega: 'Não dá para saber quando chega',
  parcelamento: 'Falta dizer se dá para parcelar',
  pix_desconto: 'O Pix não mostra vantagem',
  confianca_institucional: 'Falta sinal de que quem anuncia é confiável',
  identidade_legal: 'Falta mostrar quem está vendendo',
  garantia: 'Falta dizer se tem troca ou reembolso',
  prova_social: 'Falta mostrar clientes ou avaliações',
  atendimento: 'Falta dizer como falar com você',
  clareza_oferta: 'Não dá para entender de cara o que você vende',
  cta_ausente: 'Falta dizer onde comprar ou clicar',
  hierarquia_visual: 'Excesso de informação brigando por atenção',
  legibilidade_mobile: 'O texto some na tela do celular',
  adequacao_publico: 'A oferta não fala com o público escolhido',
};

const ACTIONS = {
  preco_percebido: 'Inclua o valor total e o que está incluído antes do clique.',
  preco_ausente: 'Inclua no rodapé: “A partir de R$ X — [condição]”.',
  frete: 'Inclua: “Frete grátis acima de R$ X” ou o valor do frete antes do clique.',
  prazo_entrega: 'Inclua: “Entrega em até X dias úteis”.',
  parcelamento: 'Inclua: “Em até Xx de R$ Y”.',
  pix_desconto: 'Inclua: “Pague no Pix e ganhe X%” — se a vantagem existir.',
  confianca_institucional: 'Adicione logo, avaliações e canal oficial de atendimento.',
  identidade_legal: 'Inclua no rodapé: “CNPJ/razão social: [dado]”.',
  garantia: 'Inclua: “Troca e reembolso conforme [regra]”.',
  prova_social: 'Adicione: “Mais de X clientes” ou um print de avaliação.',
  atendimento: 'Inclua: “Dúvidas? WhatsApp [número]”.',
  clareza_oferta: 'Troque o título por: “[produto/oferta] — [benefício principal]”.',
  cta_ausente: 'Adicione um botão ou selo: “Compre agora — link na bio”.',
  hierarquia_visual: 'Destaque primeiro “o que é · quando · onde”; reduza o que é secundário.',
  legibilidade_mobile: 'Aumente o corpo de data/local e teste a leitura no celular.',
  adequacao_publico: 'Ajuste a linguagem e a referência para o público escolhido.',
};

const EVENT_LABELS = {
  preco_ausente: 'Preço e condições do ingresso',
  confianca_institucional: 'Confiança na organização',
  identidade_legal: 'Produtora e organização',
  garantia: 'Regras do ingresso',
  prova_social: 'Prova de público',
  atendimento: 'Contato da produção',
};

const EVENT_DESCRIPTIONS = {
  preco_ausente: 'Falta informar preço, meia-entrada, lote ou condição de compra.',
  confianca_institucional: 'Faltam sinais de organização, casa de shows ou tiqueteira oficial.',
  identidade_legal: 'Falta identificar a produtora, a casa de shows ou a tiqueteira.',
  garantia: 'Faltam regras de troca ou reembolso do ingresso.',
  prova_social: 'Faltam provas de público, edições anteriores ou artistas confirmados.',
  atendimento: 'Falta um canal claro da produção ou da tiqueteira.',
};

const EVENT_ACTIONS = {
  preco_ausente: 'Adicione um selo perto do rodapé: “Ingressos a partir de R$ X no Sympla — link na bio”.',
  confianca_institucional: 'Adicione a logo da produtora e da tiqueteira oficial (Sympla/Ingresse).',
  identidade_legal: 'Inclua no rodapé: “Realização: [produtora] · Vendas: Sympla/Ingresse”.',
  garantia: 'Inclua: “Consulte regras de meia-entrada e reembolso”.',
  prova_social: 'Adicione: “Mais de X pessoas confirmadas” ou print de edição anterior.',
  atendimento: 'Inclua: “Dúvidas? WhatsApp [número]”.',
  cta_ausente: 'Inclua no rodapé: “Garanta seu ingresso no Sympla — link na bio”.',
  clareza_oferta: 'Troque “ARTIST NAME” pelo nome do artista e adicione “Show ao vivo · [data] · [local]”.',
};

function isEventContext(text) {
  return /evento|show|música|musica|ingresso|festival|turnê|turne/i.test(text || '');
}

function actionFor(id, contexto) {
  if (isEventContext(contexto) && EVENT_ACTIONS[id]) return EVENT_ACTIONS[id];
  return ACTIONS[id];
}

const $ = (id) => document.getElementById(id);

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function pct(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '—';
  const n = Number(value);
  // Frequências e proporções são [0, 1]. O epsilon evita que
  // 1.0000000000000002 seja tratado como “já em %”.
  const p = n <= 1 + 1e-12 ? n * 100 : n;
  return `${p.toFixed(1)}%`;
}

function numberText(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '—';
  return new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 0 }).format(Number(value));
}

function confidenceText(confidence) {
  if (confidence === 'verde') {
    return 'A base está bem coberta e usa pouca aproximação. O resultado é mais confiável.';
  }
  if (confidence === 'vermelho') {
    return 'A base está fraca: a amostra é pequena ou depende de muitas aproximações. Use como pista inicial, não como conclusão.';
  }
  return 'A base cobre parte do público, mas ainda depende de aproximações. Use o resultado como direção, não como retrato exato.';
}

function renderConfidenceHelp(confidence) {
  const help = $('confidence-help');
  if (!help) return;
  help.replaceChildren();
  help.appendChild(el('strong', null, 'Confiança da base'));
  help.appendChild(el('p', null, confidenceText(confidence)));
  help.appendChild(el('p', 'confidence-help-note', 'Mede a qualidade dos dados usados, não a certeza da nota.'));
}

function initConfidenceHelp() {
  const badge = $('confidence');
  const help = $('confidence-help');
  if (!badge || !help) return;
  const show = () => {
    help.classList.remove('hidden');
    badge.setAttribute('aria-expanded', 'true');
  };
  const hide = () => {
    help.classList.add('hidden');
    badge.setAttribute('aria-expanded', 'false');
  };
  badge.addEventListener('mouseenter', show);
  badge.addEventListener('mouseleave', hide);
  badge.addEventListener('click', (event) => {
    event.stopPropagation();
    if (help.classList.contains('hidden')) show();
    else hide();
  });
  document.addEventListener('click', (event) => {
    if (!help.contains(event.target) && event.target !== badge) hide();
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') hide();
  });
}

function scoreText(value) {
  return value === null || value === undefined ? 'Sem nota' : `${Number(value).toFixed(1)}/10`;
}

function setHidden(id, hidden) {
  $(id).classList.toggle('hidden', hidden);
}

function ufLabel(uf) {
  if (!uf) return 'Brasil';
  const parts = uf.split(',').filter(Boolean);
  if (parts.length <= 3) return parts.join(', ');
  return `${parts.length} UFs`;
}

function ufRegionText(uf) {
  const parts = String(uf || '').split(',').filter(Boolean);
  if (!parts.length) return 'Brasil · todas as regiões';
  const regions = [...new Set(parts.map((code) => UF_REGION_MAP[code]).filter(Boolean))];
  return regions.length ? `${parts.join(', ')} · ${regions.join(', ')}` : parts.join(', ');
}

function renderInputs(data) {
  const box = $('input-list');
  if (!box) return;
  box.replaceChildren();
  const filtros = data.filtros || {};
  const rows = [
    ['UF/Regiões', ufRegionText(data.uf)],
    ['Idade', filtros.idade ? filtros.idade.replace('-', '–') : 'Todas'],
    ['Renda familiar', RENDA_LABELS[filtros.renda_sm] || 'Todas'],
    ['Escolaridade', ESCOLARIDADE_LABELS[filtros.escolaridade] || 'Todas'],
    ['Sexo', SEXO_LABELS[filtros.sexo] || 'Todos'],
    ['Texto do post', data.legenda || 'Não informado'],
    ['Contexto da oferta', data.contexto_oferta || 'Não informado'],
  ];
  for (const [label, value] of rows) {
    const row = el('div', 'input-row');
    row.appendChild(el('span', 'input-label', label));
    row.appendChild(el('span', 'input-value', value));
    box.appendChild(row);
  }
}

function renderDestaques(destaques) {
  const card = $('voice-card');
  const box = $('destaques');
  if (!card || !box) return;
  box.replaceChildren();
  const positiveItem = destaques && (destaques.positivo || (destaques.ponto_positivo ? destaques : null));
  const negativeItem = destaques && (destaques.negativo || (destaques.ponto_negativo ? destaques : null));
  const positive = positiveItem && String(positiveItem.ponto_positivo || '').trim();
  const negative = negativeItem && String(negativeItem.ponto_negativo || '').trim();
  if (!positive && !negative) {
    card.classList.remove('hidden');
    box.appendChild(el('p', 'muted', 'Comentários positivos e negativos não disponíveis para este resultado.'));
    return;
  }
  card.classList.remove('hidden');
  const items = [
    ['positive', '😄', 'O que funcionou', positive, positiveItem],
    ['negative', '🤔', 'O que travou', negative, negativeItem],
  ];
  for (const [kind, avatar, label, text, item] of items) {
    if (!text) continue;
    const row = el('div', `voice-row ${kind}`);
    const face = el('div', 'voice-avatar', avatar);
    face.setAttribute('aria-hidden', 'true');
    const bubble = el('div', 'voice-bubble');
    bubble.appendChild(el('span', 'voice-label', label));
    bubble.appendChild(el('p', 'voice-quote', `“${text}”`));
    bubble.appendChild(el('p', 'voice-meta', personaDescriptor(item)));
    row.appendChild(face);
    row.appendChild(bubble);
    box.appendChild(row);
  }
}

function renderImage(data) {
  const card = $('report-art-card');
  const image = $('report-image');
  if (!card || !image) return;
  const url = (data.imagem || {}).url;
  if (!url) {
    card.classList.add('hidden');
    return;
  }
  card.classList.remove('hidden');
  image.src = url;
  image.alt = 'Arte analisada';
  image.onerror = () => card.classList.add('hidden');
}

function personaDescriptor(destaques) {
  if (destaques && destaques.assinatura) return destaques.assinatura;
  const age = Number(destaques && destaques.idade);
  const sexo = destaques && destaques.sexo === 'F'
    ? 'Mulher'
    : (destaques && destaques.sexo === 'M' ? 'Homem' : '');
  const renda = destaques && RENDA_DIST_LABELS[destaques.renda_sm]
    ? RENDA_DIST_LABELS[destaques.renda_sm]
    : '';
  const parts = [];
  if (sexo) parts.push(sexo);
  if (Number.isFinite(age)) parts.push(`${age} anos`);
  if (renda) parts.push(renda);
  return parts.length ? parts.join(' · ') : 'Persona';
}

function objectionDescription(item, contexto) {
  if (isEventContext(contexto) && EVENT_DESCRIPTIONS[item.objection_id]) {
    return EVENT_DESCRIPTIONS[item.objection_id];
  }
  return item.descricao;
}

function labelFor(id, contexto) {
  if (MEI_LABELS[id]) return MEI_LABELS[id];
  if (isEventContext(contexto) && EVENT_LABELS[id]) return EVENT_LABELS[id];
  return id;
}

function renderTop3(items, contexto) {
  const box = $('top3');
  box.replaceChildren();
  if (!items.length) {
    box.appendChild(el('p', 'muted', 'Nenhuma objeção priorizada nesta leitura.'));
    return;
  }
  items.forEach((item, index) => {
    const card = el('div', 'objection');
    const top = el('div', 'objection-top');
    const frequencia = Number(item.frequencia) || 0;
    const conditional = frequencia > 0 ? Number(item.severidade || 0) / frequencia : 0;
    const severity = conditional >= 2.5 ? 'alta' : (conditional >= 1.5 ? 'media' : 'baixa');
    const severityLabel = severity === 'alta' ? 'Alta' : (severity === 'media' ? 'Média' : 'Baixa');
    const title = item.titulo || labelFor(item.objection_id, contexto);
    top.appendChild(el('strong', null, `${index + 1}. ${title}`));
    top.appendChild(el('span', `severity ${severity}`, `${severityLabel} gravidade · Citado por ${pct(frequencia)}`));
    card.appendChild(top);

    const visualProblem = String(
      item.visual_problem
      || (item.evidencia && item.evidencia.texto)
      || objectionDescription(item, contexto)
      || ''
    ).trim();
    if (visualProblem) {
      const line = el('p', 'fix-line fix-problem');
      line.appendChild(el('strong', null, 'Na sua arte: '));
      line.appendChild(document.createTextNode(visualProblem));
      card.appendChild(line);
    }

    const canvaInstruction = String(
      item.canva_instruction || actionFor(item.objection_id, contexto) || ''
    ).trim();
    if (canvaInstruction) {
      const line = el('p', 'fix-line fix-canva');
      line.appendChild(el('strong', null, 'No Canva: '));
      line.appendChild(document.createTextNode(canvaInstruction));
      card.appendChild(line);
    }
    box.appendChild(card);
  });
}

function renderReadyToUse(agg) {
  const box = $('ready-copy');
  const body = $('ready-copy-body');
  if (!box || !body) return;
  const ready = agg.ready_to_use_copy || {};
  const top = (agg.top3_geral || [])[0] || {};
  const badgeTexts = [];
  const rawBadges = Array.isArray(ready.art_badge_texts)
    ? ready.art_badge_texts
    : [ready.art_badge_text];
  for (const value of rawBadges) {
    const text = String(value || '').trim();
    if (text && !badgeTexts.includes(text)) badgeTexts.push(text);
  }
  if (!badgeTexts.length && top.suggested_art_text) {
    badgeTexts.push(String(top.suggested_art_text).trim());
  }
  const caption = String(ready.post_caption || '').trim();
  body.replaceChildren();
  if (!badgeTexts.length && !caption) {
    box.classList.add('hidden');
    return;
  }
  box.classList.remove('hidden');

  const copyButton = (text, label) => {
    const button = el('button', 'copy-btn', label);
    button.type = 'button';
    button.addEventListener('click', async (event) => {
      event.preventDefault();
      try {
        await copyText(text);
        flashCopyButton(button, 'Copiado! ✓', 'is-copied');
      } catch (_) {
        flashCopyButton(button, 'Falha ao copiar', 'is-failed');
      }
    });
    return button;
  };

  const addBlock = (title, text, buttonLabel, kind) => {
    const block = el('div', `ready-copy-block ${kind}`);
    block.appendChild(el('span', 'ready-copy-label', title));
    block.appendChild(el('p', 'ready-copy-text', text));
    block.appendChild(copyButton(text, buttonLabel));
    body.appendChild(block);
  };

  if (badgeTexts.length) {
    const block = el('div', 'ready-copy-block badge');
    block.appendChild(el('span', 'ready-copy-label', 'Sugestão de texto para colar na imagem'));
    const pills = el('div', 'ready-copy-pills');
    for (const text of badgeTexts.slice(0, 2)) {
      const pill = el('div', 'ready-copy-pill');
      pill.appendChild(el('span', 'ready-copy-pill-text', text));
      pill.appendChild(copyButton(text, 'Copiar'));
      pills.appendChild(pill);
    }
    block.appendChild(pills);
    body.appendChild(block);
  }
  if (caption) addBlock('Sugestão de legenda para o post', caption, 'Copiar legenda', 'caption');
}

function renderCriteriaTable(map, positivos, destaques, contexto) {
  const body = $('criterios-body');
  if (!body) return;
  body.replaceChildren();
  const entries = Object.entries(map || {});
  if (!entries.length) {
    const row = el('tr');
    const cell = el('td', 'sem-destaque', 'Sem leitura por barreira.');
    cell.colSpan = 4;
    row.appendChild(cell);
    body.appendChild(row);
    return;
  }
  const missing = {
    Metodico: 'Nenhum destaque de confiança, garantia ou atendimento identificado na arte.',
    Competitivo: 'Nenhum destaque de preço ou condição comercial identificado na arte.',
    Espontaneo: 'Nenhum destaque de clareza ou atenção identificado na arte.',
  };
  const fallback = destaques && (destaques.positivo || (destaques.ponto_positivo ? destaques : null));

  for (const [key, info] of entries) {
    const row = el('tr');
    row.appendChild(el('td', 'criterio-nome', ARCHETYPE_LABELS[key] || key));

    const nota = info && info.nota;
    const noteCell = el('td', 'criterio-nota');
    noteCell.dataset.label = 'Nota';
    if (nota === null || nota === undefined || Number.isNaN(Number(nota))) {
      noteCell.textContent = 'Sem nota';
    } else {
      const value = Number(nota);
      noteCell.classList.add(value >= 7 ? 'nota-alta' : (value >= 5 ? 'nota-media' : 'nota-baixa'));
      noteCell.appendChild(document.createTextNode(value.toFixed(1)));
      noteCell.appendChild(el('span', null, '/10'));
    }
    row.appendChild(noteCell);

    const badCell = el('td');
    badCell.dataset.label = 'O que trava';
    const top3 = (info && info.top3) || [];
    if (top3.length) {
      const list = el('ul', 'barreira-lista');
      for (const item of top3) {
        list.appendChild(el('li', null, item.titulo || labelFor(item.objection_id, contexto)));
      }
      badCell.appendChild(list);
    } else {
      badCell.appendChild(el('p', 'sem-destaque', 'Nenhuma objeção registrada nesta barreira.'));
    }
    row.appendChild(badCell);

    const goodCell = el('td');
    goodCell.dataset.label = 'O que já chamou atenção';
    let positive = positivos && positivos[key];
    if (!positive && fallback && fallback.arquetipo === key) {
      positive = { ...fallback, texto: fallback.ponto_positivo };
    }
    if (positive && positive.texto) {
      goodCell.appendChild(el('p', 'citacao-forte', `“${positive.texto}”`));
      goodCell.appendChild(el('span', 'citacao-autor', personaDescriptor(positive)));
    } else {
      goodCell.appendChild(el('p', 'sem-destaque', missing[key] || 'Nenhum ponto forte identificado nesta barreira.'));
    }
    row.appendChild(goodCell);
    body.appendChild(row);
  }
}

function distributionText(distribution, labels, total, order) {
  const keys = [
    ...order.filter((key) => Object.prototype.hasOwnProperty.call(distribution || {}, key)),
    ...Object.keys(distribution || {}).filter((key) => !order.includes(key)),
  ];
  return keys
    .map((key) => `${labels[key] || key} ${pct(total ? distribution[key] / total : 0)}`)
    .join(' · ');
}

function renderConsidered(expansion) {
  const digitalBox = $('digital-attributes');
  const demoBox = $('demographic-attributes');
  if (!digitalBox || !demoBox) return;
  digitalBox.replaceChildren();
  demoBox.replaceChildren();
  const digital = expansion && expansion.digital;
  const tips = (expansion && expansion.digital_tips) || {};
  const cards = Object.fromEntries(
    ((expansion && expansion.digital_cards) || []).map((card) => [card.key, card])
  );
  if (!digital) {
    digitalBox.appendChild(el('p', 'muted', 'Atributos digitais não disponíveis para este resultado.'));
    return;
  }
  const digitalItems = [
    ['Já comprou online', 'comprou_online'],
    ['Usou Pix', 'usou_pix'],
    ['Só celular', 'exclusivo_celular'],
  ];
  const intervals = expansion.digital_interval || {};
  for (const [label, key] of digitalItems) {
    const item = el('div', 'attribute');
    item.appendChild(el('strong', null, pct(digital[key])));
    item.appendChild(el('span', null, label));
    const interval = intervals[key];
    if (interval) {
      item.appendChild(el('span', 'attribute-range', `Faixa provável: ${pct(interval.low)}–${pct(interval.high)}`));
    }
    const tip = (cards[key] && cards[key].action_tip) || tips[key];
    if (tip) item.appendChild(el('span', 'attribute-tip', `💡 ${tip}`));
    digitalBox.appendChild(item);
  }
  const total = expansion.n || 0;
  const distribution = expansion.distribuicao || {};
  const rows = [
    ['Idade', distribution.idade, { '18-29': '18–29', '30-44': '30–44', '45-59': '45–59', '60+': '60+' }, ['18-29', '30-44', '45-59', '60+']],
    ['Renda', distribution.renda_sm, RENDA_DIST_LABELS, ['ate_1', '1_3', 'mais_3']],
    ['Escolaridade', distribution.escolaridade, ESCOLARIDADE_LABELS, ['Baixa', 'Media', 'Alta']],
    ['Sexo', distribution.sexo, SEXO_LABELS, ['F', 'M']],
  ];
  for (const [label, values, labels, order] of rows) {
    if (!values) continue;
    const row = el('div', 'demographic-row');
    row.appendChild(el('span', 'demographic-label', label));
    row.appendChild(el('span', 'demographic-value', distributionText(values, labels, total, order)));
    demoBox.appendChild(row);
  }
}

function renderSample(meta, selection, agg, expansion) {
  const box = $('sample');
  box.replaceChildren();
  const uf = meta.uf_demografica || 'UF';
  const regiao = meta.regiao_digital && meta.regiao_digital !== 'Todas'
    ? meta.regiao_digital
    : 'Brasil';
  const values = [
    [numberText(meta.populacao_censo_18mais), `pessoas 18+ no Censo (${uf})`],
    [numberText(meta.tic_registros_elegiveis), `registros TIC elegíveis (${regiao})`],
    [String(agg.m_eff ?? selection.m_eff ?? '—'), 'personas-vozes'],
    [pct(meta.fallback_pop_rate), 'população em fallback'],
  ];
  for (const [value, label] of values) {
    const item = el('div');
    item.appendChild(el('strong', null, value));
    item.appendChild(el('span', null, label));
    box.appendChild(item);
  }
}

function renderTechnical(meta, agg) {
  const box = $('technical-summary');
  if (!box) return;
  box.replaceChildren();
  const coverage = pct(agg.llm_coverage_mass);
  const fallback = pct(meta.fallback_pop_rate);
  box.appendChild(el('p', null, `Cobertura da amostra no lote: ${coverage}. População em fallback: ${fallback}.`));
  for (const [key, info] of Object.entries(agg.por_arquetipo || {})) {
    const e = info.estabilidade || {};
    let text;
    if (e.status === 'uma_rodada') {
      text = 'apenas uma rodada válida';
    } else if (e.status === 'sem_rodada') {
      text = 'nenhuma rodada válida';
    } else {
      const verdict = e.passa === true ? 'estável' : (e.passa === false ? 'instável' : '—');
      text = `Δ ${Number(e.delta_nota).toFixed(1)} · Top-3 ${pct(e.overlap_top3)} · ${verdict}`;
    }
    box.appendChild(el('p', null, `${ARCHETYPE_LABELS[key] || key}: ${text}.`));
  }
}

function render(data) {
  const result = data.resultado;
  if (!result) {
    showError('A simulação terminou sem resultado.');
    return;
  }
  setHidden('report-loading', true);
  setHidden('report-error', true);
  setHidden('report', false);

  const meta = result.amostra_metadata || {};
  const agg = result.agregacao || {};
  const selection = result.selecao || {};
  const expansion = result.expansao || {};
  const confidence = String(meta.confianca_global || 'amarelo').toLowerCase();
  const confidenceLabels = { verde: 'Confiança verde', amarelo: 'Confiança amarela', vermelho: 'Confiança vermelha' };
  const badge = $('confidence');
  badge.className = `badge ${confidence}`;
  badge.textContent = confidenceLabels[confidence] || `Confiança ${confidence}`;
  renderConfidenceHelp(confidence);
  $('confidence-help').classList.add('hidden');
  badge.setAttribute('aria-expanded', 'false');

  const gate5 = agg.gate_5 || {};
  const legacyUnstable = Object.values(agg.por_arquetipo || {}).some((info) => {
    const e = info && info.estabilidade;
    return e && typeof e.delta_nota === 'number' && e.delta_nota > 1.0;
  });
  const notPublicable = agg.publicavel === false || gate5.status === 'fail' || legacyUnstable;
  const notes = [];
  if (result.status === 'lote_insuficiente') {
    notes.push('Recorte insuficiente para 12 personas: não há nota final.');
  } else if (result.status === 'parcial') {
    notes.push('Resultado parcial: uma ou mais leituras falharam.');
  }
  if (notPublicable) {
    notes.push('Atenção: as opiniões das personas oscilaram bastante entre as rodadas. Use o resultado como direção e considere especificar melhor o público ou o contexto da oferta.');
  }
  const gateNote = $('gate-note');
  if (gateNote) {
    gateNote.textContent = notes.join(' ');
    gateNote.classList.toggle('hidden', !notes.length);
  }
  $('report-sub').textContent = `${ufLabel(data.uf)} · ${meta.fonte_demografica || 'Censo'} + ${meta.fonte_digital || 'TIC'}`;
  renderInputs(data);
  renderImage(data);
  renderDestaques(agg.destaques);
  $('score').textContent = scoreText(agg.nota_final);
  $('readers').textContent = numberText(expansion.n);

  renderTop3(agg.top3_geral || [], data.contexto_oferta);
  renderReadyToUse(agg);
  renderCriteriaTable(
    agg.por_arquetipo || {},
    agg.positivos || {},
    agg.destaques,
    data.contexto_oferta
  );
  renderSample(meta, selection, agg, expansion);
  renderConsidered(expansion);
  renderTechnical(meta, agg);

  $('json').textContent = JSON.stringify(result, null, 2);
  document.title = `Replicare — leitura (${ufLabel(data.uf)})`;
}

function showError(message) {
  setHidden('report-loading', true);
  setHidden('report', true);
  setHidden('report-error', false);
  $('report-error-detail').textContent = message;
}

function simulationId() {
  const match = window.location.pathname.match(/\/relatorio\/([^/]+)\/?$/);
  if (match) return decodeURIComponent(match[1]);
  return new URLSearchParams(window.location.search).get('id');
}

async function parseError(response) {
  try {
    const body = await response.json();
    if (typeof body.detail === 'string') return body.detail;
    if (Array.isArray(body.detail)) return body.detail.map((item) => item.msg).join('; ');
  } catch (_) { /* fallback */ }
  return `Falha HTTP ${response.status}.`;
}

async function load(id) {
  try {
    const response = await fetch(`/api/v1/simulacoes/${encodeURIComponent(id)}`, { cache: 'no-store' });
    if (!response.ok) throw new Error(await parseError(response));
    const data = await response.json();
    if (data.status === 'processando') {
      $('report-loading-detail').textContent = 'A análise ainda está em andamento. Atualizando…';
      window.setTimeout(() => load(id), 2000);
      return;
    }
    if (data.status === 'erro') {
      showError(data.erro || 'A simulação terminou com erro.');
      return;
    }
    render(data);
  } catch (error) {
    showError(error.message);
  }
}

async function checkDemo() {
  try {
    const response = await fetch('/health', { cache: 'no-store' });
    const health = await response.json();
    if (health.llm_provider === 'fake') setHidden('demo-banner', false);
  } catch (_) {
    // O relatório ainda pode carregar; o erro real aparece no fetch principal.
  }
}

async function copyText(text) {
  if (navigator.clipboard && window.isSecureContext) {
    await navigator.clipboard.writeText(text);
    return;
  }
  const area = document.createElement('textarea');
  area.value = text;
  area.setAttribute('readonly', '');
  area.style.position = 'fixed';
  area.style.top = '-1000px';
  area.style.opacity = '0';
  document.body.appendChild(area);
  area.select();
  let ok = false;
  try {
    ok = document.execCommand('copy');
  } finally {
    document.body.removeChild(area);
  }
  if (!ok) throw new Error('Não foi possível copiar.');
}

function flashCopyButton(button, label, className) {
  const original = button.dataset.label || button.textContent;
  button.dataset.label = original;
  button.textContent = label;
  button.classList.remove('is-copied', 'is-failed');
  button.classList.add(className);
  window.clearTimeout(Number(button.dataset.timer || 0));
  const timer = window.setTimeout(() => {
    button.textContent = original;
    button.classList.remove('is-copied', 'is-failed');
  }, 2000);
  button.dataset.timer = String(timer);
}

function initCopyJson() {
  const button = $('copy-json');
  if (!button) return;
  button.addEventListener('click', async (event) => {
    // O botão fica dentro do <summary>: não deixa o clique abrir/fechar o bloco.
    event.preventDefault();
    event.stopPropagation();
    const text = $('json').textContent || '';
    if (!text) {
      flashCopyButton(button, 'Nada para copiar', 'is-failed');
      return;
    }
    try {
      await copyText(text);
      flashCopyButton(button, 'Copiado! ✓', 'is-copied');
    } catch (_) {
      flashCopyButton(button, 'Falha ao copiar', 'is-failed');
    }
  });
}

function init() {
  checkDemo();
  initCopyJson();
  initConfidenceHelp();
  const id = simulationId();
  if (!id) {
    showError('Simulação não informada.');
    return;
  }
  load(id);
}

document.addEventListener('DOMContentLoaded', init);
