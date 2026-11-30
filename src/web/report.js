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

const INCOME_LABELS = {
  ate_1: 'Até 1 salário mínimo',
  '1_3': '1–3 salários mínimos',
  mais_3: '+3 salários mínimos',
};

const EDUCATION_LABELS = { Baixa: 'Baixa', Media: 'Média', Alta: 'Alta' };
const INCOME_DIST_LABELS = { ate_1: 'até 1 SM', '1_3': '1–3 SM', mais_3: '+3 SM' };
const SEX_LABELS = { M: 'Masculino', F: 'Feminino' };

// Linguagem de balcão para o relatório do ME/MEI. O ID técnico continua
// sendo a chave; estes rótulos são só de apresentação.
const MEI_LABELS = {
  preco_percebido: 'O preço parece alto pelo que entrega',
  preco_ausente: 'Falta dizer quanto custa',
  frete: 'O frete encarece ou não está claro',
  prazo_entrega: 'Não dá para saber quando chega',
  parcelamento: 'Falta informar opções de parcelamento ou condições de pagamento',
  pix_desconto: 'O Pix não mostra vantagem',
  confianca_institucional: 'Falta sinal de que quem anuncia é confiável',
  identidade_legal: 'Falta mostrar quem está vendendo',
  garantia: 'Falta dizer se tem troca ou reembolso',
  prova_social: 'Falta mostrar prova ou sinal de demanda',
  atendimento: 'Falta dizer como falar com você',
  clareza_oferta: 'Não dá para entender de cara o que você vende',
  cta_ausente: 'Falta dizer onde comprar ou clicar',
  hierarquia_visual: 'Excesso de informação brigando por atenção',
  legibilidade_mobile: 'O texto some na tela do celular',
  adequacao_publico: 'A oferta não fala com o público escolhido',
};

const HEALTH_LABELS = {
  preco_ausente: 'Falta indicar como consultar as condições de avaliação',
  preco_percebido: 'O valor do procedimento não deve ser o foco',
  parcelamento: 'Faltam condições de pagamento permitidas',
};

const ACTIONS = {
  preco_percebido: 'Inclua o valor total e o que está incluído antes do clique.',
  preco_ausente: 'Inclua no rodapé: “A partir de R$ X — [condição]”.',
  frete: 'Inclua: “Frete grátis acima de R$ X” ou o valor do frete antes do clique.',
  prazo_entrega: 'Inclua: “Entrega em até X dias úteis”.',
  parcelamento: 'Deixe claro: “Em até Xx de R$ Y” ou “Pagamento à vista no Pix”.',
  pix_desconto: 'Inclua: “Pague no Pix e ganhe X%” — se a vantagem existir.',
  confianca_institucional: 'Adicione logo, selo de parceiro/local oficial e canal de atendimento.',
  identidade_legal: 'Inclua o @ do perfil oficial, um contato ou onde encontrar o produto.',
  garantia: 'Inclua: “Troca e reembolso conforme [regra]”.',
  prova_social: 'Adicione um selo de demanda: “Últimos ingressos”, “Edição limitada” ou “Vagas abertas”.',
  atendimento: 'Inclua: “Dúvidas? WhatsApp [número]”.',
  clareza_oferta: 'Troque o título por: “[produto/oferta] — [benefício principal]”.',
  cta_ausente: 'Adicione um botão ou selo: “Compre agora — link na bio”.',
  hierarquia_visual: 'Destaque primeiro “o que é · quando · onde”; reduza o que é secundário.',
  legibilidade_mobile: 'Aumente o corpo de data/local e teste a leitura no celular.',
  adequacao_publico: 'Ajuste a linguagem e a referência para o público escolhido.',
};

const HEALTH_ACTIONS = {
  preco_ausente:
    'Inclua: “Consulte condições de avaliação” ou as formas de pagamento permitidas; não divulgue valor fixo de procedimento.',
  preco_percebido:
    'Não destaque o valor do procedimento; use “Consulte condições de avaliação”.',
  parcelamento:
    'Informe apenas as formas de pagamento permitidas pela clínica, sem valor fixo de procedimento.',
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
  preco_ausente: 'Destaque o valor perto da data: “1º Lote: R$ [valor]” ou “Meia-entrada disponível”.',
  confianca_institucional: 'Adicione a logo da produtora e da tiqueteira oficial (Sympla/Ingresse).',
  identidade_legal: 'Inclua no rodapé: “Realização: [produtora] · Vendas: Sympla/Ingresse”.',
  garantia: 'Inclua: “Consulte regras de meia-entrada e reembolso”.',
  prova_social: 'Adicione um selo de demanda: “Últimos ingressos” ou “Mais de X pessoas confirmadas”.',
  atendimento: 'Inclua: “Dúvidas? WhatsApp [número]”.',
  cta_ausente: 'Inclua no rodapé: “Garanta seu ingresso no Sympla — link na bio”.',
  clareza_oferta: 'Troque “ARTIST NAME” pelo nome do artista e adicione “Show ao vivo · [data] · [local]”.',
};

const LAUNCH_ACTIONS = {
  preco_ausente:
    'Destaque o volume (ml), o tamanho ou o benefício principal perto das embalagens; se a marca não define o valor de venda, não invente.',
};

function isHealthContext(text) {
  return /cl[ií]nica|consult[oó]rio|odont|dentista|implante|ortodont|periodont|dermatolog|fisioterap|psic[oó]log|nutricion|m[eé]dic[oa]|cirurgia|procedimento|harmoniza(?:ção|cao)|est[eé]tica m[eé]dica|\b(?:cro|crm|cfo|cfm)\b|sa[uú]de/i.test(
    text || ''
  );
}

function isEventContext(text) {
  return /evento|show|música|musica|ingresso|festival|turnê|turne/i.test(text || '');
}

function isLaunchContext(text) {
  return /lançamento|novidade|nova embalagem|novas embalagens|nova fórmula|nova formula|chegando|em breve|nova fase|de cara nova|novo produto|relançamento/i.test(
    text || ''
  );
}

function actionFor(id, context) {
  if (isHealthContext(context) && HEALTH_ACTIONS[id]) return HEALTH_ACTIONS[id];
  if (isEventContext(context) && EVENT_ACTIONS[id]) return EVENT_ACTIONS[id];
  if (isLaunchContext(context) && LAUNCH_ACTIONS[id]) return LAUNCH_ACTIONS[id];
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

// O número nunca aparece. O status do pilar é derivado do atrito medido e da
// nota interna: Crítico > Atenção > Forte.
// O badge olha a barreira: F_o é a fatia das personas **daquela** barreira.
// Crítico exige as duas coisas — atrito forte e nota baixa — para não pintar
// tudo de vermelho quando a nota ainda está no meio da escala.
const F_ATRITO_ALTO = 0.35;
const F_ATRITO_ELEGIVEL = 0.15;
const SEVERIDADE_ALTA = 2.5;
const PILLAR_STATUS = {
  critico: { label: 'Crítico', className: 'status-critico' },
  atencao: { label: 'Atenção', className: 'status-atencao' },
  forte: { label: 'Forte', className: 'status-forte' },
};
const PILLAR_NAMES = {
  Metodico: 'Confiança e segurança',
  Competitivo: 'Valor e custo',
  Espontaneo: 'Clareza e atenção',
};

function pillarMaxFrequency(info) {
  return ((info && info.top3) || []).reduce(
    (max, item) => Math.max(max, Number(item.frequencia) || 0),
    0
  );
}

function conditionalSeverity(item) {
  const frequency = Number(item && item.frequencia) || 0;
  if (frequency <= 0) return 0;
  // `severidade` chega diluída pelo lote; a média entre quem citou é sev/F.
  return (Number(item.severidade) || 0) / frequency;
}

function pillarMaxSeverity(info) {
  return ((info && info.top3) || []).reduce(
    (max, item) => Math.max(max, conditionalSeverity(item)),
    0
  );
}

function pillarStatus(info) {
  const note = info && info.nota;
  if (note === null || note === undefined || Number.isNaN(Number(note))) return null;
  const value = Number(note);
  const maxFrequency = pillarMaxFrequency(info);
  const strong = maxFrequency >= F_ATRITO_ALTO || pillarMaxSeverity(info) >= SEVERIDADE_ALTA;
  if (strong && value < 5.0) return 'critico';
  if (maxFrequency >= F_ATRITO_ELEGIVEL || value < 7.0) return 'atencao';
  return 'forte';
}

function pillarBadge(status) {
  if (!status) return el('span', 'pillar-badge status-vazio', 'Sem leitura');
  const info = PILLAR_STATUS[status];
  return el('span', `pillar-badge ${info.className}`, info.label);
}

function principalObjection(info) {
  return ((info && info.top3) || []).reduce(
    (best, item) => (!best || Number(item.frequencia) > Number(best.frequencia) ? item : best),
    null
  );
}

function pillarConsensusText(info, agg) {
  const principal = principalObjection(info);
  if (!principal) return 'Sem travas relevantes neste pilar';
  // O passo pode ser o cartão fundido de canal: aí a trava entra em merged_from.
  const inPlan = ((agg && agg.top3_geral) || []).find(
    (item) =>
      item.objection_id === principal.objection_id ||
      (item.merged_from || []).includes(principal.objection_id)
  );
  if (inPlan) {
    const share = Number(inPlan.frequencia) || 0;
    const profiles = Math.max(1, Math.round(share * 12));
    return `Principal trava citada por ${pct(share)} do lote (cerca de ${profiles} de 12 perfis)`;
  }
  const share = Number(principal.frequencia) || 0;
  if (share < F_ATRITO_ELEGIVEL) return 'Sem travas relevantes neste pilar';
  // A trava não entrou no Plano (eixo sem consenso): o número é da barreira.
  return `Principal trava citada por ${pct(share)} desta barreira`;
}

function planHeadline(steps, retido) {
  if (retido) return 'Leitura não concluída';
  if (!steps) return 'Pronta para rodar · nenhum gargalo crítico';
  if (steps === 1) return '1 ajuste prioritário identificado';
  return `${steps} ajustes prioritários identificados`;
}

function listNames(names) {
  if (names.length <= 1) return names.join('');
  return `${names.slice(0, -1).join(', ')} e ${names[names.length - 1]}`;
}

function planSummary(map, steps, retido) {
  if (retido) return 'O recorte não permitiu concluir a leitura; veja os detalhes abaixo.';
  const entries = Object.entries(map || {});
  const criticos = entries.filter(([, info]) => pillarStatus(info) === 'critico').map(([key]) => PILLAR_NAMES[key] || key);
  const atencao = entries.filter(([, info]) => pillarStatus(info) === 'atencao').map(([key]) => PILLAR_NAMES[key] || key);
  if (criticos.length && criticos.length === entries.length) {
    return 'Os três pilares concentram atrito; o plano abaixo prioriza o que corrigir primeiro.';
  }
  if (criticos.length) {
    return `${listNames(criticos)} concentra${criticos.length > 1 ? 'm' : ''} o atrito mais forte; os demais pilares aparecem abaixo.`;
  }
  if (atencao.length || steps) {
    return 'A peça tem boa base, mas apresenta atritos específicos nos pilares marcados abaixo.';
  }
  return 'Nenhum atrito relevante nas 12 personas analisadas.';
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
  const filters = data.filtros || {};
  const rows = [
    ['UF/Regiões', ufRegionText(data.uf)],
    ['Idade', filters.idade ? filters.idade.replace('-', '–') : 'Todas'],
    ['Renda familiar', INCOME_LABELS[filters.renda_sm] || 'Todas'],
    ['Escolaridade', EDUCATION_LABELS[filters.escolaridade] || 'Todas'],
    ['Sexo', SEX_LABELS[filters.sexo] || 'Todos'],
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

function renderHighlights(highlights) {
  const card = $('voice-card');
  const box = $('destaques');
  if (!card || !box) return;
  box.replaceChildren();
  const positiveItem = highlights && (highlights.positivo || (highlights.ponto_positivo ? highlights : null));
  const negativeItem = highlights && (highlights.negativo || (highlights.ponto_negativo ? highlights : null));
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

function personaDescriptor(highlight) {
  if (highlight && highlight.assinatura) return highlight.assinatura;
  const age = Number(highlight && highlight.idade);
  const sex = highlight && highlight.sexo === 'F'
    ? 'Mulher'
    : (highlight && highlight.sexo === 'M' ? 'Homem' : '');
  const income = highlight && INCOME_DIST_LABELS[highlight.renda_sm]
    ? INCOME_DIST_LABELS[highlight.renda_sm]
    : '';
  const parts = [];
  if (sex) parts.push(sex);
  if (Number.isFinite(age)) parts.push(`${age} anos`);
  if (income) parts.push(income);
  return parts.length ? parts.join(' · ') : 'Persona';
}

function objectionDescription(item, context) {
  if (isEventContext(context) && EVENT_DESCRIPTIONS[item.objection_id]) {
    return EVENT_DESCRIPTIONS[item.objection_id];
  }
  return item.descricao;
}

function labelFor(id, context) {
  if (isHealthContext(context) && HEALTH_LABELS[id]) return HEALTH_LABELS[id];
  return MEI_LABELS[id] || id;
}

function itemTitle(item, context) {
  if (item.family === 'channel_identity') return item.titulo || labelFor(item.objection_id, context);
  if (isHealthContext(context) && HEALTH_LABELS[item.objection_id]) return HEALTH_LABELS[item.objection_id];
  return item.titulo || labelFor(item.objection_id, context);
}

function renderTopThree(items, context) {
  const box = $('top3');
  box.replaceChildren();
  if (!items.length) {
    box.appendChild(el('p', 'muted', 'Nenhuma objeção priorizada nesta leitura.'));
    return;
  }
  items.forEach((item, index) => {
    const card = el('article', 'fix-step');
    card.appendChild(el('div', 'fix-step-index', String(index + 1)));

    const frequency = Number(item.frequencia) || 0;
    const conditional = conditionalSeverity(item);
    const severity = conditional >= 2.5 ? 'alta' : (conditional >= 1.5 ? 'media' : 'baixa');
    const severityLabel = severity === 'alta' ? 'Alta' : (severity === 'media' ? 'Média' : 'Baixa');
    const title = itemTitle(item, context);
    const main = el('div', 'fix-step-main');
    main.appendChild(el('h4', 'fix-step-title', title));
    main.appendChild(el('span', `severity ${severity}`, `${severityLabel} gravidade · Citado por ${pct(frequency)} do lote`));
    if (item.sinal_fraco) {
      main.appendChild(
        el('span', 'signal-weak', 'Sinal fraco: apareceu numa leitura só. Confirme antes de mexer.')
      );
    }

    const visualProblem = String(
      item.visual_problem
      || (item.evidencia && item.evidencia.texto)
      || objectionDescription(item, context)
      || ''
    ).trim();
    if (visualProblem) {
      const line = el('p', 'fix-line fix-problem');
      line.appendChild(el('strong', null, 'Na sua imagem: '));
      line.appendChild(document.createTextNode(visualProblem));
      main.appendChild(line);
    }
    card.appendChild(main);

    const adjustment = String(
      item.adjustment_instruction || actionFor(item.objection_id, context) || ''
    ).trim();
    const action = el('div', 'fix-step-action');
    if (adjustment) {
      const line = el('p', 'fix-line fix-resolution');
      line.appendChild(el('strong', null, 'Como melhorar: '));
      line.appendChild(document.createTextNode(adjustment));
      action.appendChild(line);
    }
    card.appendChild(action);
    box.appendChild(card);
  });
}

function renderPillarScores(agg, result) {
  const box = $('score-pillars');
  if (!box) return;
  box.replaceChildren();
  const labels = { Metodico: 'Confiança', Competitivo: 'Valor', Espontaneo: 'Clareza' };
  for (const [key, info] of Object.entries((agg && agg.por_arquetipo) || {})) {
    const row = el('div', 'score-pillar');
    const head = el('div', 'score-pillar-head');
    head.appendChild(el('span', 'score-pillar-label', labels[key] || ARCHETYPE_LABELS[key] || key));
    head.appendChild(pillarBadge(pillarStatus(info)));
    row.appendChild(head);
    row.appendChild(el('span', 'pillar-consensus', pillarConsensusText(info, agg)));
    box.appendChild(row);
  }
  if (!box.children.length) {
    box.appendChild(el('p', 'muted', 'Sem leitura por pilar.'));
  }
}

// O LLM às vezes devolve sugestão no campo de elogio ("Mostre...", "Inclua...").
// Não é ponto forte: a coluna mostra o fallback em vez de instrução disfarçada.
const SUGGESTION_START = /^(?:mostre|mostra|inclua|inclui|adicione|adiciona|coloque|coloca|use|usa|aumente|aumenta|troque|troca|destaque|deixa(?!-se)|deixe|evite|evita|remova|remove|escreva|escreve|explique|explica|informe|informa|cite|cita|repita|repete|aproxime|aproxima|reduza|reduz|organize|organiza|separe|separa|posicione|posiciona|garanta|garante|crie|cria|prepare|prepara|publique|publica|divulgue|divulga|valorize|valoriza|reforce|reforça|traga|traz|aponte|aponta|indique|indica)(?!-se)\b/i;

function isSuggestion(text) {
  return SUGGESTION_START.test(String(text || '').trim());
}

function renderCriteriaTable(map, positives, highlights, context) {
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
  const fallback = highlights && (highlights.positivo || (highlights.ponto_positivo ? highlights : null));

  for (const [key, info] of entries) {
    const row = el('tr');
    row.appendChild(el('td', 'criterio-nome', ARCHETYPE_LABELS[key] || key));

    const statusCell = el('td', 'criterio-status');
    statusCell.dataset.label = 'Status';
    statusCell.appendChild(pillarBadge(pillarStatus(info)));
    row.appendChild(statusCell);

    const badCell = el('td');
    badCell.dataset.label = 'O que trava';
    const topItems = (info && info.top3) || [];
    if (topItems.length) {
      const list = el('ul', 'barreira-lista');
      for (const item of topItems) {
        list.appendChild(el('li', null, itemTitle(item, context)));
      }
      badCell.appendChild(list);
    } else {
      badCell.appendChild(el('p', 'sem-destaque', 'Nenhuma objeção registrada nesta barreira.'));
    }
    row.appendChild(badCell);

    const goodCell = el('td');
    goodCell.dataset.label = 'O que já chamou atenção';
    let positive = positives && positives[key];
    if (!positive && fallback && fallback.arquetipo === key) {
      positive = { ...fallback, texto: fallback.ponto_positivo };
    }
    if (positive && positive.texto && !isSuggestion(positive.texto)) {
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
    ['Renda', distribution.renda_sm, INCOME_DIST_LABELS, ['ate_1', '1_3', 'mais_3']],
    ['Escolaridade', distribution.escolaridade, EDUCATION_LABELS, ['Baixa', 'Media', 'Alta']],
    ['Sexo', distribution.sexo, SEX_LABELS, ['F', 'M']],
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
  if (agg.score_std_global !== null && agg.score_std_global !== undefined) {
    box.appendChild(
      el(
        'p',
        null,
        `Dispersão das notas (σ): ${Number(agg.score_std_global).toFixed(2)} · ${agg.score_std_label || '—'}.`
      )
    );
  }
  if (agg.low_variance_warning) {
    box.appendChild(
      el('p', null, 'Alerta técnico: baixa variância entre perfis com filtros abertos; possível regressão à média.')
    );
  }
  for (const [key, info] of Object.entries(agg.por_arquetipo || {})) {
    const e = info.estabilidade || {};
    let text;
    if (e.status === 'uma_rodada') {
      text = 'apenas uma rodada válida';
    } else if (e.status === 'sem_rodada') {
      text = 'nenhuma rodada válida';
    } else {
      const verdict = e.passa === true ? 'estável' : (e.passa === false ? 'instável' : '—');
      text = `Relevantes ${pct(e.overlap_relevantes ?? e.overlap_top3)} · ${verdict}`;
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
  // `entrega` é a decisão do motor: normal, com_ressalva ou retido.
  const delivery = agg.entrega || (agg.publicavel === false || gate5.status === 'fail' ? 'com_ressalva' : 'normal');
  const notPublicable = delivery !== 'normal';
  const notes = [];
  if (result.status === 'lote_insuficiente') {
    notes.push('Recorte insuficiente para 12 personas: não há nota final.');
  } else if (result.status === 'parcial') {
    notes.push('Resultado parcial: uma ou mais leituras falharam.');
  }
  const caveats = Array.isArray(agg.ressalvas) ? agg.ressalvas : [];
  for (const caveat of caveats) {
    const barrier = ARCHETYPE_LABELS[caveat.barreira] || caveat.barreira;
    notes.push(`${barrier}: ${caveat.texto}`);
  }
  if (notPublicable && !caveats.length) {
    const filters = data.filtros || {};
    const openFilters = [];
    if (!filters.idade) openFilters.push('idade');
    if (!filters.renda_sm) openFilters.push('renda');
    if (!filters.escolaridade) openFilters.push('escolaridade');
    if (!filters.sexo) openFilters.push('sexo');
    const openText = openFilters.length
      ? `${openFilters.length === 1 ? 'o filtro' : 'os filtros'} de ${openFilters.join(', ')} ${openFilters.length === 1 ? 'ficou' : 'ficaram'} em “Todas”`
      : null;
    notes.push(
      openText
        ? `💡 Dica para uma leitura mais precisa: como ${openText}, as opiniões variaram bastante. Experimente fechar o filtro principal do seu cliente.`
        : '💡 Dica para uma leitura mais precisa: as opiniões variaram bastante entre as rodadas. Use o resultado como direção e tente especificar melhor o público ou o contexto da oferta.'
    );
  }
  const gateNote = $('gate-note');
  if (gateNote) {
    gateNote.replaceChildren();
    for (const note of notes) gateNote.appendChild(el('p', null, note));
    gateNote.classList.toggle('hidden', !notes.length);
  }
  renderInputs(data);
  renderImage(data);
  renderHighlights(agg.destaques);
  const steps = (agg.top3_geral || []).length;
  const retido = agg.entrega === 'retido';
  $('score').textContent = planHeadline(steps, retido);
  const reading = $('score-reading');
  if (reading) {
    reading.textContent = planSummary(agg.por_arquetipo || {}, steps, retido);
    reading.classList.toggle('hidden', !reading.textContent);
  }
  renderPillarScores(agg, result);

  const offerContext = [data.contexto_oferta, data.legenda].filter(Boolean).join(' ');
  renderTopThree(agg.top3_geral || [], offerContext);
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

function initRepeat() {
  const button = $('repeat');
  if (!button) return;
  // No snapshot estático não existe API para buscar a arte: o botão seria um link morto.
  if (document.body && document.body.dataset.modo === 'snapshot') {
    button.classList.add('hidden');
    return;
  }
  button.addEventListener('click', () => {
    const id = simulationId();
    if (!id) return;
    window.location.assign(`/simulate?repetir=${encodeURIComponent(id)}`);
  });
}

function init() {
  checkDemo();
  initRepeat();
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
