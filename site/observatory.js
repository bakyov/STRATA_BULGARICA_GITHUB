'use strict';
/* STRATA · публичен интерфейс (наблюдение на международноправната практика).
   Показва само съдържанието от data/observatory.json. Раздели без данни не се показват. */
(() => {
const $ = id => document.getElementById(id);
const E = x => String(x ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const LAB = !!$('observatoryData') && location.protocol === 'file:';
const ar = x => Array.isArray(x) ? x : [];
const obj = x => x && typeof x === 'object' ? x : {};
const norm = x => String(x ?? '').toLocaleLowerCase('bg').normalize('NFD').replace(/\p{Diacritic}/gu, '');
const safe = x => { try { const u = new URL(x); return ['https:', 'http:'].includes(u.protocol) ? u.href : ''; } catch { return ''; } };
const MONTHS = ['януари','февруари','март','април','май','юни','юли','август','септември','октомври','ноември','декември'];
const fmt = d => { if (!d) return ''; let m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(d); if (m) return `${+m[3]} ${MONTHS[+m[2]-1]} ${m[1]} г.`; m = /^(\d{4})-(\d{2})$/.exec(d); if (m) return `${MONTHS[+m[2]-1]} ${m[1]} г.`; return /^\d{4}$/.test(d) ? `${d} г.` : E(d); };
const year = d => d ? String(d).slice(0, 4) : '';

const ACTION = {ratification:'Ратификация', accession:'Присъединяване', succession:'Правоприемство', formal_confirmation:'Официално потвърждение', signature_only:'Само подпис'};
const SHORT = {ratification:'Р', accession:'П', succession:'Пр', formal_confirmation:'ОП', signature_only:'Подп.'};
const PARTY = new Set(['ratification','accession','succession','formal_confirmation']);
const ACT = {withdrawal_reservation:'Оттегляне на резерва', withdrawal_declaration:'Оттегляне на декларация', article_41_declaration:'Декларация по чл. 41', notification_no_intention:'Уведомление, че държавата няма намерение да стане страна', article_287_declaration:'Декларация по чл. 287', icj_declaration:'Декларация по чл. 36, ал. 2 от Статута на Международния съд', icj_declaration_modified:'Изменение на декларацията по чл. 36, ал. 2'};
const VOTE = {Y:'За', N:'Против', A:'Въздържал се', X:'Не е гласувал'};
const ICON = {
 forecast:'<path d="M3 19V5 M3 19h18 M6 15l5-5 4 2"/><path d="m15 12 6-7" stroke-dasharray="2 2"/><path d="M17 5h4v4"/>',
 scenarios:'<path d="M5 12h5m0 0 6-7m-6 7 6 7"/><circle cx="4" cy="12" r="2"/><circle cx="18" cy="4" r="2"/><circle cx="18" cy="20" r="2"/>',
 overview:'<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
 institution:'<path d="m3 8 9-5 9 5M3 9h18M5 19h14M3 22h18M6 9v10m6-10v10m6-10v10"/>', network:'<circle cx="12" cy="12" r="3"/><circle cx="5" cy="5" r="2"/><circle cx="19" cy="5" r="2"/><circle cx="5" cy="19" r="2"/><circle cx="19" cy="19" r="2"/><path d="m7 7 3 3m4 4 3 3m0-10-3 3m-4 4-3 3"/>', flag:'<path d="M5 22V3h14l-2 5 2 5H5"/>', globe:'<circle cx="12" cy="12" r="9"/><ellipse cx="12" cy="12" rx="4" ry="9"/><path d="M3 12h18"/>',
 scale:'<path d="M12 3v17m-6 1h12M4 7h16M7 7l-4 8h8Zm10 0-4 8h8Z"/>', doc:'<path d="M6 3h9l4 4v14H6Z M14 3v5h5 M9 13h7 M9 17h7"/>',
 brief:'<path d="M4 4h16v13H9l-5 4Z M8 8h8m-8 4h6"/>', radar:'<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><path d="m12 12 8-8"/>', clock:'<circle cx="12" cy="12" r="9"/><path d="M12 6v6l4 2"/>', alert:'<path d="M12 3 2 20h20Z M12 10v4 M12 17v.5"/>', info:'<circle cx="12" cy="12" r="9"/><path d="M12 11v6 M12 7v.5"/>'};
const icon = k => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICON[k] || ICON.info}</svg>`;
const NAV = [['overview','Начало','overview'],['zones','Международна среда','globe'],['briefs','Анализи и политики','brief'],['risk','Рискове','radar'],['intel','Ранно предупреждение','alert'],['horizon','Прогнози','forecast'],['decide','Сценарии','scenarios'],['treaties','Международно право','scale'],['topics','Теми и въпроси','flag'],['documents','Документи','doc'],['resources','Инструменти и ресурси','overview'],['about','За проекта','info']];

let D, page = 'overview', ent = 'BGR', briefId = null, monId = null, areaF = 'all', toolTab = 'decisions', decId = null, weights = null, events = new Set(), navId = null, checks = new Set(), docQ = '', docEnt = 'ALL', history = [], returnFocus = null;

const scope = () => obj(D.scope);
const entities = () => obj(scope().entities);
const countryRecord = k => ar(D?.world_coverage?.profiles).find(p=>p.iso3===k);
const name = k => entities()[k]?.short || countryRecord(k)?.country || k;
const fullName = k => entities()[k]?.name || geoEntities()[k]?.name || ar(D.world_coverage?.profiles).find(p=>p.iso3===k)?.country || k;
const T = () => obj(D.treaties);
const instruments = () => ar(T().instruments);
const inst = id => instruments().find(i => i.id === id) || (T().icj_instrument?.id === id ? T().icj_instrument : null);
const obsFor = (i, k) => ar(T().observations).find(o => o.instrument === i && o.iso3 === k);
const actsFor = k => ar(T().actions).filter(a => a.iso3 === k);
const briefs = () => ar(D.briefs);
const docs = () => ar(D.documents);
const gates = () => ar(D.release?.gates);
const eligible = (i, k) => k !== 'EUR' || !!i.eu_open;

const btn = (attrs, text, cls = '') => `<button ${attrs} class="${cls}">${E(text)}</button>`;
const link = (attrs, text, cls = '') => btn(attrs, text, (cls + ' public-link').trim());
const ext = (url, text) => safe(url) ? `<a href="${E(safe(url))}" target="_blank" rel="noopener noreferrer">${E(text)} ↗</a>` : E(text);
const title = (tag, h, sub) => `<div class="public-heading"><div class="eyebrow">${E(tag)}</div><h1>${E(h)}</h1>${sub ? `<p>${E(sub)}</p>` : ''}</div>`;
const empty = t => `<div class="empty">${E(t)}</div>`;
const status = b => b.reviewed ? `<span class="label ok">Прегледано от ${E(b.reviewed_by)} · ${fmt(b.reviewed_on)}</span>` : '<span class="label neutral">Анализ · изготвен с помощта на изкуствен интелект</span>';

function successionNote(k, o) {
  const d = o?.date || o?.signature;
  return ar(T().succession_notes).find(n => n.iso3 === k && d && d < n.before)?.text || '';
}

function assessmentDates(m) {
  if (!m?.updated) return '';
  const rating = m.likelihood != null && m.rating_asof && m.rating_asof !== m.updated
    ? ' · Числова оценка към ' + fmt(m.rating_asof) : '';
  return 'Актуализирано към ' + fmt(m.updated) + rating;
}
function statusStrip() {
  const a = obj(D.analysis);
  return `<div class="obs-prov" role="note">STRATA BULGARICA AI · Последна актуализация на оценка към ${fmt(compactDates().slice(-1)[0] || a.asof || D.asof)}. ${link('data-go="about"', 'Методика')}</div>`;
}

/* ---------- Анализ: общи елементи ---------- */
const A = () => obj(D.analysis);
const allMons = () => ar(A().risk_register).length ? ar(A().risk_register) : ar(A().monitors);
const mons = () => {
 if(LAB)return ar(A().monitors);
 const ts=ar(D.strategic_topics?.topics);
 if(!ts.length)return allMons();
 return allMons().map(m=>{const linked=ts.filter(t=>ar(t.monitors).includes(m.id));return linked.length?{...m,group_ids:[...new Set(linked.map(t=>t.group))],directions:[...new Set(linked.flatMap(t=>t.directions))]}:null;}).filter(Boolean);
};
// Full registered portfolio with public thematic metadata where available.
const portfolioRows=()=>{const mapped=new Map(mons().map(m=>[m.id,m]));return LAB?mons():allMons().map(m=>mapped.get(m.id)||m);};
const scoredMons=()=>portfolioRows().filter(m=>Number.isInteger(m.band)&&Number.isInteger(m.impact));
const mon = id => mons().find(m => m.id === id)||allMons().find(m=>m.id===id);
const TREND = {up: ['↗', 'нараства'], flat: ['→', 'без промяна'], down: ['↘', 'намалява']};
const IND = {observed: ['●', 'Установено'], partial: ['◐', 'Частично установено'], not_observed: ['○', 'Не е установено'], unknown: ['?', 'Няма достатъчно данни']};
const indicatorState = state => `<span class="indicator-state ${E(state)}">${E(IND[state]?.[1] || 'Няма оценка')}</span>`;
const lterm = l => ar(A().scales?.likelihood).find(x => x.level === l)?.term || '';
const lrange = l => ar(A().scales?.likelihood).find(x => x.level === l)?.range || '';
const lchip = l => `<span class="obs-lk l${l}">Вероятност: ${E(lterm(l))} (${E(lrange(l))})</span>`;
const ichip = (n, t) => `<span class="obs-im i${n}">въздействие: ${E(t)}</span>`;
const tchip = t => `<span class="obs-tr ${E(t)}">${E(TREND[t]?.[0] || '')} ${E(TREND[t]?.[1] || '')}</span>`;
const lkScale = l => `<span class="obs-scale" aria-label="${E(lterm(l))}">${[1,2,3,4,5,6,7].map(i => `<i class="${i <= l ? 'on' : ''}"></i>`).join('')}</span>`;

const assessmentValue = (label, value, note = '') => `<div><dt>${E(label)}</dt><dd>${E(value || 'Не е посочено')}</dd>${note ? `<dd class="assessment-note">${E(note)}</dd>` : ''}</div>`;
function reviewActivity(m) {
  const review=m.last_evidence_review;
  if(!review?.date)return '';
  const result=review.outcome==='revised'?'ново доказателство е включено':'без основание за промяна от последния разгледан материал';
  return '<p class="assessment-date">Последен автоматичен преглед на доказателство: '+fmt(review.date)+' · '+E(result)+'.</p>';
}
function assessmentContext(m, detailed = false) {
  const scale = ar(A().scales?.impact).find(x => x.level === m.impact);
  const confidenceNote = obj(A().scales?.confidence)[m.confidence];
  return `<div class="assessment-context"><p class="assessment-question"><strong>Какво се оценява?</strong> ${E(m.question || 'Не е формулиран конкретен въпрос.')}</p><p class="assessment-date">Период на прогнозата: ${E(m.forecast?.event_end?fmt(m.forecast.event_end):m.horizon || 'не е посочен')} · Съдържателна оценка към ${fmt(m.updated)}${m.rating_asof&&m.rating_asof!==m.updated?' · Числова оценка към '+fmt(m.rating_asof):''}</p>${reviewActivity(m)}<dl class="assessment-grid">${assessmentValue('Вероятност за посоченото развитие', lterm(m.likelihood), m.likelihood_range || lrange(m.likelihood))}${assessmentValue('Въздействие върху България', m.impact_term, detailed ? scale?.text : '')}${assessmentValue('Изменение на риска', TREND[m.trend]?.[1])}${assessmentValue('Увереност в оценката', m.confidence, detailed ? confidenceNote : '')}</dl></div>`;
}
const BAND = {1: 1, 2: 1, 3: 2, 4: 3, 5: 4, 6: 5, 7: 5};
const matrixLevel = (b, i) => b*i >= 15 ? ['h','Висок'] : b*i >= 8 ? ['m','Среден'] : ['l','Нисък'];
const matrixBands = ['', 'Под 20 %', '20–45 %', '45–55 %', '55–80 %', '80 % и повече'];
function matrix(highlight, over, selection) {
  const all = selection || mons(); const pending=all.filter(m=>!Number.isInteger(m.band)||!Number.isInteger(m.impact));
  const ms = all.filter(m=>Number.isInteger(m.band)&&Number.isInteger(m.impact)).map(m => over?.[m.id] ? {...m, band: BAND[over[m.id].l], impact: over[m.id].i, impact_term:ar(A().scales?.impact).find(x=>x.level===over[m.id].i)?.term, likelihood:over[m.id].l, likelihood_range:lrange(over[m.id].l), moved: over[m.id].changed} : m);
  const cell = (b, im) => ms.filter(m => m.band === b && m.impact === im);
  const L = ['', 'Най-ниска', 'Малко вероятно', 'Равни шансове', 'Вероятно', 'Най-висока'];
  const I = ['', 'Незначително', 'Ограничено', 'Умерено', 'Значително', 'Тежко'];
  const numbered = ms.map((m,i)=>({...m,number:i+1}));
  const numberOf = m=>numbered.find(x=>x.id===m.id)?.number;
  let rows = '';
  for (let b = 5; b >= 1; b--) {
    rows += `<div class="mx-y"><strong>${E(L[b])}</strong><small>${matrixBands[b]}</small></div>` + [1,2,3,4,5].map(im => {
      const [color,label]=matrixLevel(b,im), here=cell(b,im);
      return `<div class="mx-c s${color}" aria-label="${E(L[b])}, ${E(I[im])}, ${label.toLowerCase()} риск">${here.map(m => `<button type="button" class="mx-dot ${highlight===m.id?'on':''} ${m.moved?'moved':''}" data-mon="${E(m.id)}" aria-label="${E(m.title)}. ${label} риск. Отвори оценката" title="${E(m.title)}"><span class="mx-number">${numberOf(m)}</span><span class="mx-name">${E(m.short||m.title)}</span></button>`).join('')}</div>`;
    }).join('');
  }
  const index=numbered.slice().sort((x,y)=>(y.band*y.impact)-(x.band*x.impact)).map(m=>{
    const [color,label]=matrixLevel(m.band,m.impact);
    return `<button type="button" class="mx-index-item" data-mon="${E(m.id)}"><span class="mx-index-number s${color}">${m.number}</span><span><strong>${E(m.title)}</strong><small>Вероятност: ${E(m.likelihood_range||lrange(m.likelihood))||'не е посочена'} · Въздействие: ${E(m.impact_term||'не е посочено')}${m.assessment_status==='expert_provisional'?' · Предварителна експертна оценка':''}</small><small>${assessmentDates(m)}</small></span><span class="mx-index-level">${label} риск</span></button>`;
  }).join('');
  return `<div class="mx-refined" role="group" aria-label="Матрица на риска"><p class="mx-intro">Сравнение на прогнозните развития по вероятност и тежест на последиците за България. <strong>${all.length} наблюдавани риска · ${ms.length} с количествена оценка · ${pending.length} за оценяване.</strong></p><div class="mx-axis-title">Вероятност за развитие</div><div class="mx-scroll" role="region" aria-label="Графична матрица на риска" tabindex="0"><div class="mx-grid">${rows}<div></div>${[1,2,3,4,5].map(i=>`<div class="mx-x">${I[i]}</div>`).join('')}</div></div><div class="mx-xlab">Въздействие върху България</div><p class="mx-mobile-hint">Номерата съответстват на оценките под матрицата. При нужда плъзнете графиката наляво или надясно.</p><div class="mx-legend" aria-label="Легенда"><div><i class="sl"></i><span><strong>Нисък риск</strong><small>Индекс от 1 до 7.</small></span></div><div><i class="sm"></i><span><strong>Среден риск</strong><small>Индекс от 8 до 14.</small></span></div><div><i class="sh"></i><span><strong>Висок риск</strong><small>Индекс от 15 до 25.</small></span></div></div><p class="mx-method-note">Цветът обозначава категорията на относителния риск, а не самата вероятност. Седемте степени на вероятност са групирани в пет реда. Увереността се оценява отделно. ${link('data-go="about"','Методика')}</p><details class="mx-index" open><summary>Рискове в матрицата (${ms.length})</summary><div>${index||empty('Няма оценки за избраното направление.')}</div></details>${pending.length?`<section class="matrix-pending"><h3>Рискове с неопределена вероятност (${pending.length})</h3><p>Вероятността е неопределена; показано е условното въздействие.</p><div class="matrix-pending-grid">${pending.map(m=>`<button data-mon="${E(m.id)}"><strong>${E(m.title)}</strong><small>${E(m.area)} · Въздействие: ${E(m.impact_term)}</small><small>${assessmentDates(m)}</small></button>`).join('')}</div></section>`:''}</div>`;
}

function monCard(m, big = false) {
  return `<article class="obs-mon ${big ? 'big' : ''}"><div class="obs-mon-top"><span class="eyebrow">${E(m.area)}</span>${m.stale ? '<span class="label draft">изисква актуализация</span>' : ''}</div><h3>${E(m.title)}</h3>${assessmentContext(m)}<p class="assessment-judgment"><strong>Ключов извод:</strong> ${E(m.judgment)}</p>${m.implications ? `<p class="assessment-implications"><strong>Значение за България:</strong> ${E(m.implications)}</p>` : ''}${link(`data-mon="${E(m.id)}"`, 'Пълен анализ →', big ? 'primary' : '')}</article>`;
}

/* ---------- Оперативна картина ---------- */
const renderNav = [
 ['overview','Начало','',53.6,1.8,5.2,7.3],['briefs','Анализи','',60.6,1.8,6.6,7.3],['decide','Сценарии','',68.4,1.8,7.4,7.3],['resources','Ресурси','',77.0,1.8,6.6,7.3],['about','За проекта','',85.0,1.8,7.6,7.3],['resources','Търсене','',94.0,1.8,4.0,7.3]
];
const renderTools = [
 ['risk','Наблюдение на рисковете','Ключови заплахи и тенденции',60.1,15.2,32.8,8.9,'radar'],
 ['intel','Ранно предупреждение','Сигнали за нарастващ риск',60.1,25.1,32.8,8.9,'alert'],
 ['decide','Сценарии и възможни действия','Прогнози, условия и последици',60.1,34.9,32.8,8.9,'clock'],
 ['treaties','Международно право','Правни основания, практика и последици',60.1,44.7,32.8,8.9,'scale'],
 ['briefs','Стратегическа картина','Обобщен анализ и изводи за България',60.1,54.4,32.8,8.9,'brief']
];
const renderBottom = [
 ['keyfindings','Ключови изводи','Тенденции, зависимости и последици',3.6,78.8,30.3,12.0,'radar'],
 ['developments','Последни развития','Актуални събития със значение за България и региона',35.7,78.8,30.0,12.0,'brief'],
 ['riskmatrix','Матрица на риска','Оценка на основните рискове и тяхното въздействие',67.5,78.8,29.3,12.0,'overview']
];
let approvedArtReady = false;
function approvedButton(a, cls) {
 const [route,label,desc,x,y,w,h,ico] = a;
 return `<button type="button" class="approved-action ${cls}" data-go="${E(route)}" ${label==='Търсене'?'data-search-focus="1"':''} style="--x:${x}%;--y:${y}%;--w:${w}%;--h:${h}%"><span class="approved-symbol" aria-hidden="true">${ico?icon(ico):''}</span><span class="approved-copy"><strong>${E(label)}</strong>${desc?`<small>${E(desc)}</small>`:''}</span><span class="approved-arrow" aria-hidden="true">›</span></button>`;
}
function dashboardMap() { return "<svg viewBox=\"0 0 600 324\" role=\"img\" aria-label=\"Географска карта на Европа. България е подчертана в златисто.\"><defs><linearGradient id=\"sea\" x2=\"1\" y2=\"1\"><stop stop-color=\"#6b9dc5\"/><stop offset=\"1\" stop-color=\"#164e7d\"/></linearGradient><linearGradient id=\"land\" x2=\"0.8\" y2=\"1\"><stop stop-color=\"#e4edf5\"/><stop offset=\"1\" stop-color=\"#8facc6\"/></linearGradient><linearGradient id=\"bgGold\" x2=\"0\" y2=\"1\"><stop stop-color=\"#f6d573\"/><stop offset=\"1\" stop-color=\"#bf8007\"/></linearGradient></defs><rect width=\"600\" height=\"324\" fill=\"url(#sea)\"/><g fill=\"url(#land)\" stroke=\"#f4f8fc\" stroke-width=\"1\" stroke-linejoin=\"round\">\n<path d=\"M597,184 587,197 600,223 598,238 575,222 520,211 487,189 502,177 497,172 511,167 502,167 503,161 517,157 521,137 474,125 470,118 462,117 464,111 458,104 438,107 433,95 447,92 428,74 429,65 402,58 393,42 397,38 394,27 411,12 401,6 409,0 600,0Z M347,80 317,79 333,70 348,74Z\"/>\n<path d=\"M245,0 230,26 224,18 190,35 177,29 171,0Z M230,26 245,0 295,0 308,11 299,25 288,27 279,59 267,58 261,67 249,68Z M409,0 349,14 333,3Z\"/>\n<path d=\"M163,133 201,144 195,161 180,171 180,177 188,180 194,208 185,214 151,215 150,222 138,224 101,211 106,204 108,180 90,161 75,157 74,148 104,148 101,135 110,140 133,130 136,121 145,118Z M214,216 216,226 212,235 205,225Z\"/>\n<path d=\"M402,58 429,65 428,74 447,92 433,95 438,107 429,107 426,116 373,109 355,113 355,85 375,81 385,65Z\"/>\n<path d=\"M429,107 458,104 464,111 462,117 470,118 474,125 521,137 517,157 470,177 470,183 437,172 427,173 416,188 407,188 402,186 409,175 420,175 407,155 395,150 369,159 347,157 341,151 348,144 345,138 359,127 355,113 373,109 426,116Z\"/>\n<path d=\"M352,81 358,100 352,102 360,124 345,138 348,144 336,138 318,141 296,128 282,127 270,119 261,96 261,87 296,74Z M289,159 283,159 280,172 266,175 242,167 230,171 215,167 219,161 249,162 249,153 256,145 263,149 273,144 290,149Z M346,154 330,176 305,183 282,170 290,155 299,159 328,149Z\"/>\n<path d=\"M389,152 411,158 420,175 409,175 402,186 401,170Z M401,181 416,192 408,193 406,208 392,202 376,208 349,206 347,197 336,195 322,178 351,155 369,159 386,153 401,170Z\"/>\n<path d=\"M386,70 375,81 355,85 347,80 348,74 333,70 331,60 369,56Z M398,45 402,58 385,65 369,56 331,60 336,43 345,39 353,48 361,48 363,38 372,36Z M400,18 393,42 363,38 364,31 354,29 353,22Z\"/>\n<path d=\"M264,93 261,96 270,119 242,129 256,145 249,153 249,162 195,161 201,144 182,138 180,110 188,105 191,88 201,90 208,84 205,72 219,72 229,84 245,78Z\"/>\n<path d=\"M382,312 367,313 355,309 357,304Z M330,242 386,233 381,242 357,244 364,251 346,249 360,280 351,277 354,283 348,284 352,295 345,295 337,290 322,257Z\"/>\n<path d=\"M568,286 548,283 515,291 487,290 481,302 478,297 482,292 467,290 460,297 426,292 417,298 396,292 383,274 388,264 382,258 393,247 408,246 412,237 431,239 455,228 472,228 503,241 546,233 568,255 561,259Z M391,226 410,236 384,250 381,242 386,233 381,230Z\"/>\n<path d=\"M330,245 322,257 314,249 313,226 317,220 325,225Z M289,175 308,181 314,189 310,194 280,189 278,194 305,222 280,210 269,191 257,190Z M205,158 224,174 193,183 180,177 187,161Z\"/>\n<path d=\"M182,122 177,138 163,133 145,118 170,114Z M191,94 186,110 180,110 182,122 170,114 153,116 167,95 181,90Z M33,226 53,229 56,235 45,256 50,275 41,290 31,290 32,273 25,267Z M45,283 50,275 45,256 56,235 37,225 30,229 26,216 40,207 101,211 123,221 150,222 150,229 141,237 128,240 117,260 121,267 99,292 76,292 66,301Z\"/>\n<path d=\"M60,94 52,105 34,112 20,110 28,98 23,85 44,70 44,83 58,86Z M188,180 242,167 258,174 259,185 243,187 246,203 271,229 279,228 279,234 304,248 303,254 289,247 284,254 292,259 291,265 281,276 277,277 281,264 274,251 232,224 222,205 209,200 194,208 195,202 190,201Z M275,273 271,293 244,281 246,274Z M212,237 218,246 217,262 208,265 202,241Z\"/>\n<path d=\"M219,72 201,66 201,54 226,39 223,49 229,54 216,66Z M247,65 241,74 229,63 244,59Z M89,91 91,84 84,77 69,71 73,66 70,63 64,68 59,51 70,28 90,28 79,41 100,40 89,60 99,61 125,97 137,99 131,110 134,117 126,123 62,130 86,115 67,108 78,104 72,98 74,90Z\"/>\n<path d=\"M521,209 575,222 586,238 536,234 535,220Z M258,174 282,170 286,174 273,187 257,186Z M346,143 339,152 328,149 299,159 289,150 313,137 336,138Z M263,119 296,128 309,138 290,149 273,144 263,149 245,137 242,129Z M306,220 278,194 280,189 314,194 315,209Z M349,228 350,236 337,241 330,242 325,234 334,226Z M308,181 322,178 336,195 347,197 344,204 350,213 345,222 336,225 338,220 328,213 323,218 312,210 316,204Z M323,217 314,229 305,222 312,210Z M327,230 321,221 326,213 338,220Z\"/>\n<path d=\"M103,324 98,310 135,293 204,289 201,316 195,324Z M195,323 201,316 204,289 215,284 222,285 222,291 230,287 223,324Z M98,310 103,324 49,324 61,303Z\"/>\n</g><path d=\"M344,204 376,208 392,202 406,208 397,221 400,228 391,226 372,237 350,236 344,224 350,213Z\" fill=\"url(#bgGold)\" stroke=\"#fff5c4\" stroke-width=\"2.5\"/><g font-family=\"system-ui,sans-serif\" font-weight=\"700\" font-size=\"12\" fill=\"#16304f\"><text x=\"390\" y=\"139\">УКРАЙНА</text><text x=\"515\" y=\"89\">РУСИЯ</text><text x=\"460\" y=\"278\">ТУРЦИЯ</text><text x=\"215\" y=\"116\">ЕС</text><text x=\"446\" y=\"205\" fill=\"#eaf4ff\">ЧЕРНО МОРЕ</text><text x=\"375\" y=\"224\" fill=\"#302404\" text-anchor=\"middle\" font-size=\"12\">БЪЛГАРИЯ</text></g></svg>"; }
/* Public observation scope: topic registry, geographic coverage and evidence indexes remain distinct. */
let P = new URLSearchParams(location.search);
const hrefTopic = id => 'index.html?view=topic&topic='+encodeURIComponent(id);
const hrefZone = g => 'index.html?view=zones&zone='+encodeURIComponent(g);
const hrefDirection = id => 'index.html?view=topics&direction='+encodeURIComponent(id);
const scopeCfg = () => obj(D.strategic_topics);
const geoEntities = () => obj(D.public_scope?.entities);
const countryDirectory=()=>({...Object.fromEntries(ar(D.world_coverage?.profiles).map(p=>[p.iso3,{name:p.country}])),...geoEntities(),...Object.fromEntries(Object.entries(entities()).map(([k,e])=>[k,{...geoEntities()[k],name:e.name,short:e.short}]))});
const countryKey=value=>{const dir=countryDirectory(),v=norm(value||'');return Object.keys(dir).find(k=>norm(k)===v)||Object.keys(dir).find(k=>norm(dir[k].name)===v||norm(dir[k].short||'')===v&&v)||null;};
const countryHref=k=>'index.html?view=zones&country='+encodeURIComponent(k);
const geoGroups = () => [...new Set(Object.values(geoEntities()).map(e=>e.group).filter(Boolean))];
const archiveCounts = () => ar(D.catalogue_index?.shards).reduce((a,s)=>(a[s.entity]=(a[s.entity]||0)+s.count,a),{});
// The research queue retains every synthesis. Public links must resolve in the reading catalogue.
const publicMassEntries = index => ar(index?.entries).filter(e=>e.mass_type!=='synthesis'||e.editorial_public===true);
const analysisEntries = () => [...ar(D.analysis_index?.entries),...(LAB?ar(D.mass_index?.entries):publicMassEntries(D.mass_index))];
const topicMatches = (t,e) => contextualAnalysis?contextualAnalysis.topicIds(e,[t]).includes(t.id):ar(e.topics).includes(t.id)||ar(t.terms).some(k=>norm(e.title).includes(norm(k)));
const arrowLink = (url, label, cls='') => '<a class="context-link '+cls+'" href="'+E(url)+'">'+E(label)+' <span aria-hidden="true">→</span></a>';
const topicLinks = t => arrowLink('analyses.html?topic='+encodeURIComponent(t.id),'Анализи по темата')+arrowLink('catalogue.html?topic='+encodeURIComponent(t.id),'Документи');

const thematicData=()=>obj(D.thematic_assessments);
const thematicCases=()=>ar(thematicData().cases).flatMap(c=>{const t=ar(scopeCfg().topics).find(t=>t.id===c.id&&ar(t.monitors).includes('nat-'+c.id));return t?[{...c,group:t.group}]:[];});
const thematicCase=id=>thematicCases().find(c=>c.id===id);
const thematicGroup=g=>ar(scopeCfg().groups).find(x=>x.id===g)?.title||g;
function thematicSources(ids){return '<ul class="thematic-sources">'+ar(ids).map(id=>{const s=thematicData().sources?.[id];return s?'<li>'+ext(s.url,s.name)+' <small>'+E(s.period)+'</small></li>':'';}).join('')+'</ul>';}
function thematicFacts(c){return '<div class="thematic-facts"><h4>Установена основа</h4>'+ar(c.facts).map(f=>'<p>'+E(f.text)+'</p>'+thematicSources(f.source_ids)).join('')+'</div>';}
function thematicDetail(c){
 if(!c)return '';
 return '<section class="panel thematic-detail" id="thematic-'+E(c.id)+'"><span class="scope-meta">Структурна оценка · към '+fmt(c.asof)+'</span><h2>'+E(c.risk)+'</h2>'+thematicFacts(c)+'<h3>Аналитичен извод</h3><p>'+E(c.analysis)+'</p><h3>Значение за България</h3><p>'+E(c.implications)+'</p><h3>Условна прогноза · '+E(c.horizon)+'</h3><p>'+E(c.forecast)+'</p><p class="thematic-state">Вероятност и въздействие: не са количествено оценени.</p><h3>Сценарии</h3>'+thematicScenarios(c)+'<h3>Индикатори и условия за актуализация</h3>'+thematicIndicators(c)+'<h3>Възможни действия и необходима проверка</h3><p>'+E(c.response)+'</p></section>';
}
function thematicScenarios(c){return '<div class="thematic-scenario-grid">'+ar(c.scenarios).map(s=>'<article class="thematic-scenario '+E(s.type)+'"><span class="scope-meta">'+E(({adverse:'Неблагоприятен',continuity:'Продължение / междинен',improvement:'Благоприятен'})[s.type]||'Условен')+'</span><h4>'+E(s.title)+'</h4><p>'+E(s.condition)+'</p></article>').join('')+'</div>';}
function thematicIndicators(c){return '<ul class="thematic-indicators">'+ar(c.indicators).map(i=>'<li><span>'+E(i.text)+'</span><small>За следваща проверка</small></li>').join('')+'</ul>';}
function thematicModule(kind){
 const cases=thematicCases();if(!cases.length)return '<p class="muted">Тематичните оценки временно не са достъпни.</p>';
 const groups=ar(scopeCfg().groups), selected=P.get('group'), direction=P.get('direction'), visible=cases.filter(c=>(!selected||c.group===selected)&&(!direction||ar(c.directions).includes(direction)));
 const route=({risk:'risk',warning:'intel',forecast:'horizon',scenario:'decide',analysis:'briefs'})[kind]||'risk';
 const label=({risk:'Структурни рискове по области',warning:'Индикатори за ранно предупреждение по теми',forecast:'Условни прогнози по теми',scenario:'Сценарии за националното развитие',analysis:'Тематични аналитични оценки'})[kind];
 const desc=({risk:'Рискови механизми и последици по всички предмети на наблюдение. Отделно от количествената матрица.',warning:'Какви измерими промени да се следят. Индикаторите не означават, че съответното развитие вече е установено.',forecast:'Условни очаквания с хоризонт и основание за последваща проверка; без измислена вероятност.',scenario:'Алтернативни развития, а не подредени по вероятност предсказания.',analysis:'Изводи по първични източници, последици и мерки за следващия аналитичен цикъл.'})[kind];
 const body=c=>{if(kind==='risk')return '<p>'+E(c.analysis)+'</p><p class="scope-meaning"><strong>Последици</strong> '+E(c.implications)+'</p><p class="thematic-state">Вероятност и въздействие: не са количествено оценени.</p>';if(kind==='warning')return thematicIndicators(c);if(kind==='forecast')return '<p class="thematic-horizon">'+E(c.horizon)+'</p><p>'+E(c.forecast)+'</p><p class="thematic-state">Условна прогноза · без оценена вероятност</p>';if(kind==='scenario')return thematicScenarios(c);return '<p>'+E(c.analysis)+'</p><p class="scope-meaning"><strong>Значение за България</strong> '+E(c.implications)+'</p>';};
 return '<section class="scope-block thematic-module" id="thematic-module"><div class="scope-section-heading"><div><h2>'+E(label)+'</h2><p>'+E(desc)+'</p></div><span class="scope-meta">'+visible.length+' от '+cases.length+' теми</span></div><div class="scope-direction-list">'+arrowLink('index.html?view='+route+'#thematic-module','Всички области')+groups.map(g=>'<a '+(selected===g.id?'aria-current="page"':'')+' href="index.html?view='+route+'&group='+encodeURIComponent(g.id)+'#thematic-module">'+E(g.title)+'</a>').join('')+'</div><details class="thematic-direction-filter"><summary>Филтър по аналитично направление'+(direction?' · '+E(obj(scopeCfg().directions)[direction]||direction):'')+'</summary><div class="scope-direction-list">'+Object.entries(obj(scopeCfg().directions)).map(([id,t])=>'<a '+(direction===id?'aria-current="page"':'')+' href="index.html?view='+route+'&direction='+encodeURIComponent(id)+(selected?'&group='+encodeURIComponent(selected):'')+'#thematic-module">'+E(t)+'</a>').join('')+'</div></details>'+groups.filter(g=>visible.some(c=>c.group===g.id)).map(g=>'<section class="thematic-group"><h3>'+E(g.title)+'</h3><div class="thematic-grid '+(kind==='scenario'?'thematic-wide':'')+'">'+visible.filter(c=>c.group===g.id).map(c=>'<article class="thematic-card"><span class="scope-meta">'+E(c.title)+'</span><h4>'+arrowLink(hrefTopic(c.id)+'#thematic-'+encodeURIComponent(c.id),c.risk)+'</h4>'+body(c)+'<details class="thematic-evidence"><summary>Основание и източници</summary>'+thematicFacts(c)+'</details><div class="scope-links">'+arrowLink(hrefTopic(c.id)+'#thematic-'+encodeURIComponent(c.id),'Пълна тематична оценка')+arrowLink('catalogue.html?topic='+encodeURIComponent(c.id),'Документи')+'</div></article>').join('')+'</div></section>').join('')+'</section>';
}

function analyticalSelection(){
 const group=P.get('group'),direction=P.get('direction'),risk=P.get('risk'),focus=P.get('focus'),all=portfolioRows(),base=risk?all:focus==='priority'?priorityRisks():focus==='external-current'?frontCurrentRisks():focus==='external'?frontRisks():all;
 return base.filter(m=>(!group||ar(m.group_ids).includes(group))&&(!direction||ar(m.directions).includes(direction))&&(!risk||m.id===risk));
}
function analyticalFilters(route){
 const g=P.get('group'),d=P.get('direction'),groups=ar(scopeCfg().groups);
 return '<div class="analytical-filters"><div class="scope-direction-list">'+'<a '+((P.get('focus')==='all'||(!P.get('focus')&&!g&&!d&&!P.get('risk')))?'aria-current="page"':'')+' href="index.html?view='+route+'&focus=all">Всички рискове ('+portfolioRows().length+')</a>'+'<a '+(P.get('focus')==='priority'?'aria-current="page"':'')+' href="index.html?view='+route+'&focus=priority">' + priorityRisks().length + ' приоритетни риска</a><a '+(P.get('focus')==='external'?'aria-current="page"':'')+' href="index.html?view='+route+'&focus=external">Европейски и международни въпроси</a><a '+(P.get('focus')==='external-current'?'aria-current="page"':'')+' href="index.html?view='+route+'&focus=external-current">Оценки от последните 30 дни</a>'+groups.map(x=>'<a '+(g===x.id?'aria-current="page"':'')+' href="index.html?view='+route+'&group='+encodeURIComponent(x.id)+(d?'&direction='+encodeURIComponent(d):'')+'">'+E(x.title)+'</a>').join('')+'</div><details><summary>Аналитично направление'+(d?' · '+E(obj(scopeCfg().directions)[d]||d):'')+'</summary><div class="scope-direction-list">'+Object.entries(obj(scopeCfg().directions)).map(([k,v])=>'<a '+(d===k?'aria-current="page"':'')+' href="index.html?view='+route+'&direction='+encodeURIComponent(k)+(g?'&group='+encodeURIComponent(g):'')+'">'+E(v)+'</a>').join('')+'</div></details></div>';
}
function forecastDetail(m){
 const f=m.forecast;if(!f)return '';
 return '<div class="native-forecast"><h3>Проверима прогноза</h3><p class="assessment-date">Оценка на риска към '+fmt(m.updated)+'</p><p><strong>'+E(f.question)+'</strong></p><dl class="assessment-grid"><div><dt>Период на събитието до</dt><dd>'+fmt(f.event_end)+'</dd></div><div><dt>Срок за установяване</dt><dd>'+fmt(f.resolve_by)+'</dd></div><div><dt>Вероятност</dt><dd>'+E(f.likelihood==null?'Неоценена':lterm(f.likelihood)+' · експертен диапазон '+(f.probability_band||lrange(f.likelihood)))+'</dd></div><div><dt>Статус</dt><dd>'+E(({resolved:'Установен резултат',overdue:'Просрочена проверка',awaiting_evidence:'Очаква доказателства',open:'Отворена'})[f.resolution_status]||'Отворена')+'</dd></div></dl><p><strong>Критерий за проверка:</strong> '+E(f.criteria)+'</p><p><strong>Основание:</strong> '+E(f.rationale)+'</p>'+(f.registered_at?'<p>Регистрирана: '+fmt(f.registered_at)+'</p>':'')+(f.resolution?'<p><strong>Резултат: </strong>'+E(f.outcome===1?'Събитието е настъпило':'Събитието не е настъпило')+' · '+E(f.resolution.reason)+'</p>':'')+(Array.isArray(f.brier_interval)?'<p>Интервал на оценката по Brier: '+E(f.brier_interval.join(' – '))+'</p>':'')+ext(f.resolution_source,f.resolution_source_title)+'</div>';
}
function scenarioProbability(sc){return sc.likelihood==null?'Условен сценарий':(lterm(sc.likelihood)+' · '+lrange(sc.likelihood));}

function scopeRisk(m) {
 return '<article class="scope-risk" data-risk-id="'+E(m.id)+'"><div class="scope-meta">'+E(m.area)+' · '+E(m.horizon)+' · '+assessmentDates(m)+'</div><h3><button data-mon="'+E(m.id)+'">'+E(m.title)+'</button></h3><p class="assessment-question">'+E(m.question)+'</p><dl class="assessment-grid scope-assessment"><div><dt>Вероятност за посоченото развитие</dt><dd>'+E(lrange(m.likelihood)||lterm(m.likelihood)||'Неоценена')+'</dd></div><div><dt>Въздействие върху България</dt><dd>'+E(m.impact_term||'Не е посочено')+'</dd></div></dl>'+(m.kind==='national'?'<p class="scope-meta">'+E(m.assessment_status==='expert_provisional'?'Предварителна експертна оценка':'Вероятност: изисква данни')+' · '+E(m.assessment_basis)+'</p>':'')+'<p class="scope-meaning"><strong>Ключов извод</strong> '+E(m.judgment||'')+'</p><p class="scope-meaning"><strong>Значение за България</strong> '+E(m.implications||'')+'</p>'+link('data-mon="'+E(m.id)+'"','Пълна оценка →')+'</article>';
}
function scopeTools() {
 return '<div class="scope-tool-list">'+[
 ['risk','Оценки на риска','Какво може да се случи и какви биха били последиците?','radar'],
 ['intel','Ранно предупреждение','Кои сигнали могат да променят оценките?','alert'],
 ['horizon','Прогнози','Какви развития и срокове предстоят?','clock'],
 ['decide','Сценарии','Какви алтернативни развития са възможни?','overview'],
 ['treaties','Международно право','Кои договори и правни основания са относими?','scale'],
 ['documents','Документи','Къде е доказателствената основа?','doc']
 ].map(([k,t,d,i])=>'<button class="scope-tool" data-go="'+k+'"><span class="scope-tool-icon">'+icon(i)+'</span><span><strong>'+E(t)+'</strong><small>'+E(d)+'</small></span><span aria-hidden="true">→</span></button>').join('')+'</div>';
}
function domainList() {
 const cfg=scopeCfg(),topics=ar(cfg.topics);
 return '<div class="scope-domain-list">'+ar(cfg.groups).map((g,i)=>'<a class="scope-domain" href="index.html?view=topics&group='+encodeURIComponent(g.id)+'"><span class="scope-domain-icon">'+icon(['flag','scale','overview','globe','globe','radar'][i]||'overview')+'</span><span><strong>'+E(g.title)+'</strong><small>'+topics.filter(t=>t.group===g.id).length+' теми</small></span><span aria-hidden="true">→</span></a>').join('')+'</div>';
}
/* Analytical visual language: all values derived from the unified register. */
const VCOL={high:'#b45b50',medium:'#c19a42',low:'#658d7c',unknown:'#b8c5d2',navy:'#204d78',blue:'#6e96ba',light:'#dce6ef'};
const visualCount=(xs,p)=>xs.filter(p).length;
const riskCategory=m=>m.score==null?'unknown':m.score>=15?'high':m.score>=8?'medium':'low';
const visualLink=(route,txt)=>arrowLink('index.html?view='+route,txt);
const compactDates=()=>[...new Set(mons().map(m=>m.updated).filter(Boolean))].sort();
function donut(parts,total,center,sub){
 let at=0;const circles=parts.filter(p=>p.n>0).map(p=>{const len=total?100*p.n/total:0;const r='<circle cx="65" cy="65" r="52" pathLength="100" fill="none" stroke="'+p.color+'" stroke-width="15" stroke-dasharray="'+len+' '+(100-len)+'" stroke-dashoffset="'+(-at)+'" transform="rotate(-90 65 65)"/>';at+=len;return r;}).join('');
 return '<div class="viz-donut"><svg viewBox="0 0 130 130" role="img" aria-label="'+E(parts.map(p=>p.label+': '+p.n).join('; '))+'"><circle cx="65" cy="65" r="52" fill="none" stroke="#e5edf4" stroke-width="15"/>'+circles+'<text x="65" y="64" text-anchor="middle" class="viz-big">'+E(center)+'</text><text x="65" y="80" text-anchor="middle" class="viz-tiny">'+E(sub)+'</text></svg><div class="viz-legend">'+parts.map(p=>'<div><i style="--vc:'+p.color+'"></i><span>'+E(p.label)+'</span><strong>'+p.n+'</strong></div>').join('')+'</div></div>';
}
function riskParts(rows){return [['high','Висок'],['medium','Среден'],['low','Нисък'],['unknown','Неоценена вероятност']].map(([k,label])=>({label,n:visualCount(rows,m=>riskCategory(m)===k),color:VCOL[k]}));}
function warningParts(rows){return [4,3,2,1,null].map((l,i)=>({label:l==null?'Неоценено':WL(l),n:visualCount(rows,m=>warnLevel(m)===l),color:[VCOL.high,'#cd8d45',VCOL.medium,VCOL.low,VCOL.unknown][i]}));}
function indicatorParts(rows){const inds=rows.flatMap(m=>ar(m.indicators));return [['observed','Установени',VCOL.navy],['partial','Частично установени',VCOL.blue],['not_observed','Не са установени',VCOL.light],['unknown','Без достатъчно данни',VCOL.unknown]].map(([k,label,color])=>({label,n:visualCount(inds,i=>i.status===k),color}));}
function forecastRows(rows){const seen=new Set();return rows.filter(m=>m.forecast&&!seen.has(m.forecast.id)&&(seen.add(m.forecast.id),true));}
function forecastParts(rows){const fs=forecastRows(rows);return [{label:'С оценена вероятност',n:visualCount(fs,m=>m.forecast.likelihood!=null),color:VCOL.navy},{label:'За оценяване',n:visualCount(fs,m=>m.forecast.likelihood==null),color:VCOL.unknown}];}
function barRows(parts,max){return '<div class="viz-bars">'+parts.map(p=>'<div class="viz-bar-row"><span>'+E(p.label)+'</span><div class="viz-bar-track"><i style="width:'+(max?100*p.n/max:0)+'%;--vc:'+p.color+'"></i></div><strong>'+p.n+'</strong></div>').join('')+'</div>';}
function gauge(rows){const selected=rows.filter(m=>warnLevel(m)!=null).sort((a,b)=>warnLevel(b)-warnLevel(a)||(b.score||0)-(a.score||0)),lead=selected[0],n=lead?warnLevel(lead):null;
 const colors=[VCOL.low,VCOL.medium,'#cd8d45',VCOL.high];
 const arc=colors.map((c,i)=>'<path d="M22 104 A78 78 0 0 1 178 104" pathLength="100" fill="none" stroke="'+c+'" stroke-width="13" stroke-dasharray="23 77" stroke-dashoffset="'+(-i*25)+'" opacity="'+(n===i+1?1:.35)+'"/>').join('');
 const a=n==null?null:Math.PI*(1-(n-.5)/4),x=a==null?100:100+58*Math.cos(a),y=a==null?104:104-58*Math.sin(a);
 return '<div class="viz-gauge"><svg viewBox="0 0 200 120" role="img" aria-label="'+E(n==null?'Няма оценено ниво':'Най-високо оценено ниво '+n+' от 4')+'">'+arc+(n==null?'':'<path d="M100 104 L'+x+' '+y+'" stroke="#193b5b" stroke-width="3.5" stroke-linecap="round"/><circle cx="100" cy="104" r="5" fill="#193b5b"/>')+'<text x="100" y="70" text-anchor="middle" class="viz-big">'+(n==null?'—':n+'/4')+'</text></svg><strong>'+E(WL(n))+'</strong>'+(lead?'<button class="viz-inline-link" data-mon="'+E(lead.id)+'">'+E(lead.title)+'</button>':'')+'<small>Максимум сред оценените рискове.'+(lead?.warning?.basis==='baseline_only'?' Изходно ниво, не установен сигнал.':'')+'</small></div>';
}
function areaBars(rows,route){const groups=ar(scopeCfg().groups),max=Math.max(1,...groups.map(g=>visualCount(rows,m=>ar(m.group_ids).includes(g.id))));return '<div class="viz-area-list">'+groups.map(g=>{const ms=rows.filter(m=>ar(m.group_ids).includes(g.id)),p=riskParts(ms);return '<a href="index.html?view='+route+'&group='+encodeURIComponent(g.id)+'"><span class="viz-area-label">'+E(g.title)+'</span><span class="viz-stack" aria-hidden="true">'+p.map(x=>'<i style="width:'+100*x.n/max+'%;background:'+x.color+'"></i>').join('')+'</span><strong>'+ms.length+'</strong><span class="viz-chevron" aria-hidden="true">›</span></a>';}).join('')+'</div><div class="viz-key">'+riskParts(rows).map(p=>'<span><i style="--vc:'+p.color+'"></i>'+E(p.label)+'</span>').join('')+'</div><small class="viz-note">Един риск може да се отнася до няколко области.</small>';}
function forecastBars(rows){const fs=forecastRows(rows),ys=[...new Set(fs.map(m=>String(m.forecast.event_end).slice(0,4)))].sort();return barRows(ys.map(y=>({label:'До '+y+' г.',n:visualCount(fs,m=>m.forecast.event_end.startsWith(y)),color:VCOL.navy})),Math.max(1,...ys.map(y=>visualCount(fs,m=>m.forecast.event_end.startsWith(y)))));}
function scenarioParts(rows){const sc=rows.flatMap(m=>ar(m.scenarios));return [{label:'Условни сценарии',n:visualCount(sc,s=>s.likelihood==null),color:VCOL.unknown},{label:'С оценена вероятност',n:visualCount(sc,s=>s.likelihood!=null),color:VCOL.navy}];}
function vizPanel(title,body,foot=''){return '<section class="panel viz-panel"><h2>'+E(title)+'</h2>'+body+(foot?'<div class="viz-footer">'+foot+'</div>':'')+'</section>';}

/* Editorial instruments – no synthetic measurements or progress counters. */
const PCT_BANDS={1:[0,5],2:[5,20],3:[20,45],4:[45,55],5:[55,80],6:[80,95],7:[95,100]};
function intervalTrack(l){
 const r=PCT_BANDS[l];if(!r)return '';
 return '<div class="instrument-range" role="img" aria-label="'+E(lrange(l))+'"><span style="left:'+r[0]+'%;width:'+(r[1]-r[0])+'%"></span><i style="left:25%"></i><i style="left:50%"></i><i style="left:75%"></i></div>';
}
const rangeAxis=()=>'<div class="instrument-range-axis"><span>0%</span><span>25%</span><span>50%</span><span>75%</span><span>100%</span></div>';
function impactDots(n){return '<span class="instrument-impact" role="img" aria-label="Въздействие '+E(n)+'/5">'+[1,2,3,4,5].map(i=>'<i class="'+(i<=n?'on':'')+'"></i>').join('')+'</span>';}
function spectrum(rows,limit=8){
 const chosen=rows.filter(m=>PCT_BANDS[m.likelihood]&&Number.isInteger(m.impact)).slice().sort((a,b)=>(b.score||0)-(a.score||0)||String(a.id).localeCompare(String(b.id))).slice(0,limit);
 if(!chosen.length)return '';
 return '<div class="instrument-spectrum">'+rangeAxis()+chosen.map(m=>'<a class="instrument-spectrum-row" href="index.html?view=monitor&id='+encodeURIComponent(m.id)+'"><div class="instrument-spectrum-label"><strong>'+E(m.short||m.title)+'</strong><span>'+E(lterm(m.likelihood))+'</span></div>'+intervalTrack(m.likelihood)+'<div class="instrument-spectrum-foot"><span>Въздействие: '+E(m.impact_term)+'</span>'+impactDots(m.impact)+(m.assessment_status==='expert_provisional'?'<small>Предварителна оценка</small>':'')+'</div></a>').join('')+'</div><p class="instrument-note">Експертни категории на вероятност, а не статистически доверителни интервали или измерени индивидуални проценти.</p>';
}
function directionBoard(rows,limit=6){
 const known=rows.filter(m=>TREND[m.trend]).slice().sort((a,b)=>(b.score||0)-(a.score||0)).slice(0,limit);
 return known.length?'<div class="instrument-directions">'+known.map(m=>'<a href="index.html?view=monitor&id='+encodeURIComponent(m.id)+'" class="instrument-direction '+E(m.trend)+'"><span class="instrument-arrow" aria-hidden="true">'+E(TREND[m.trend][0])+'</span><span><strong>'+E(m.short||m.title)+'</strong><small>Рискът '+E(TREND[m.trend][1])+' · '+fmt(m.updated)+'</small></span><span aria-hidden="true">›</span></a>').join('')+'</div><p class="instrument-note">Тенденция според последната оценка.</p>':'';
}
function scenarioTree(m,compact=false){
 const sc=ar(m?.scenarios);if(!sc.length)return '';
 const tags={adverse:'Неблагоприятен',continuity:'Междинен',improvement:'Благоприятен'};
 return '<div class="instrument-tree"><div class="instrument-tree-root"><span>Развитие</span><strong>'+E(m.short||m.title)+'</strong></div><div class="instrument-tree-branches" style="--branches:'+Math.min(3,sc.length)+'">'+sc.map(s=>'<article class="instrument-branch '+E(s.type||'')+'"><div class="instrument-branch-top"><span>'+E(tags[s.type]||'Алтернативен сценарий')+'</span><strong>'+E(s.name)+'</strong></div>'+(s.likelihood!=null?intervalTrack(s.likelihood)+'<small>'+E(lrange(s.likelihood))+'</small>':'<small>Условен сценарий</small>')+(compact?arrowLink('index.html?view=decide&risk='+encodeURIComponent(m.id)+'&focus=all','Сценарий и условия'):'<details><summary>Условия и последици</summary><p>'+E(s.text)+'</p>'+(s.trigger&&s.trigger!==s.text?'<p>'+E(s.trigger)+'</p>':'')+'</details>')+'</article>').join('')+'</div></div><p class="instrument-note">Разклоненията не са дялове от една обща вероятност.</p>';
}
function deadlineRail(rows,limit=6){
 const ids=new Set(rows.map(m=>m.id)),today=frontDay(),events=ar(A().calendar).filter(t=>ids.has(t.monitor)&&dayDistance(t.date,today)>=0).slice().sort((a,b)=>a.date.localeCompare(b.date)).slice(0,limit);
 return events.length?'<div class="instrument-deadlines">'+events.map(t=>'<a href="index.html?view=monitor&id='+encodeURIComponent(t.monitor)+'"><span class="instrument-deadline-date"><strong>'+fmt(t.date)+'</strong><small>'+ (dayDistance(t.date,today)===0?'Днес':'След '+dayDistance(t.date,today)+' дни')+'</small></span><span>'+E(t.text)+'</span></a>').join('')+'</div>':'';
}
function empiricalScale(){
 const n=D.catalogue_index?.unique_urls;if(!Number.isInteger(n)||n<=0)return '';
 const fmtN=x=>x.toLocaleString('bg-BG'),e=Math.max(2,Math.ceil(Math.log10(n))),ticks=Array.from({length:e+1},(_,i)=>10**i),pos=100*Math.log10(n)/e;
 return '<a class="instrument-corpus" href="catalogue.html"><div><span class="instrument-kicker">Анализирани източници</span><strong>'+fmtN(n)+'</strong></div><div class="instrument-corpus-plot"><div class="instrument-corpus-track"><i style="width:'+pos+'%"></i><b style="left:'+pos+'%"></b></div><div class="instrument-corpus-ticks">'+ticks.map(t=>'<span>'+fmtN(t)+'</span>').join('')+'</div><small>Мащаб на документалната база · логаритмична скала</small></div><span class="instrument-corpus-link">Към източниците ›</span></a>';
}
function indicatorFlow(m){
 const known=ar(m.indicators).filter(i=>i.status==='observed'||i.status==='partial');
 return known.length?'<div class="instrument-flow"><div class="instrument-kicker">Установени индикатори</div><div class="instrument-flow-items">'+known.map(i=>'<div><span class="instrument-signal '+E(i.status)+'"></span><strong>'+E(i.text)+'</strong><small>'+E(i.status==='partial'?'Частично установен':'Установен')+' · '+E(DIRT[i.direction]||'Наблюдение')+'</small></div>').join('')+'</div><div class="instrument-flow-result"><strong>'+E(WL(warnLevel(m)))+'</strong><small>'+E(m.warning?.basis==='baseline_only'?'Изходно ниво от оценката, не автоматичен резултат от тези индикатори.':'Текуща оценка; вижте основанията и условията за промяна.')+'</small></div></div>':'';
}
function votingAffinity(k){
 const valid=new Set(['Y','N','A']),comp=ar(D.votes?.pilot).filter(b=>valid.has(b.votes?.BGR)&&valid.has(b.votes?.[k]));if(k==='BGR'||!comp.length)return '';
 const same=comp.filter(b=>b.votes.BGR===b.votes[k]).length;
 return vizPanel('Съвпадение на гласуванията с България',donut([{label:'Еднакъв вот',n:same,color:VCOL.navy},{label:'Различен вот',n:comp.length-same,color:VCOL.medium}],comp.length,Math.round(100*same/comp.length)+'%','съвпадение')+'<p class="instrument-note">'+same+' от '+comp.length+' съпоставими гласувания в подбраната извадка на Общото събрание на ООН. Период: '+fmt(comp.map(b=>b.date).sort()[0])+' – '+fmt(comp.map(b=>b.date).sort().slice(-1)[0])+'. Не е общ индекс на политическа близост.</p><details><summary>Резолюции</summary>'+comp.map(b=>'<p>'+ext(b.url,b.symbol+' · '+b.title)+' · '+E(b.votes.BGR===b.votes[k]?'Еднакъв вот':'Различен вот')+'</p>').join('')+'</details>');
}
function treatyCircle(k){
 const c=obj(D.party_counts)[k];if(!c||!c.of)return '';
 return vizPanel('Договорно участие · '+name(k),donut([{label:'Страна',n:c.party,color:VCOL.navy},{label:'Само подпис',n:c.signed_only,color:VCOL.medium},{label:'Без депозитарно действие',n:Math.max(0,c.of-c.party-c.signed_only),color:VCOL.light}],c.of,c.party+'/'+c.of,'договора')+'<p class="instrument-note">Подбрани многостранни договори, не всички договори на субекта.</p>',visualLink('treaties','Договорна практика'));
}
function votingComparison(){
 const valid=new Set(['Y','N','A']),ballots=ar(D.votes?.pilot),keys=Object.keys(entities()).filter(k=>k!=='BGR'&&k!=='EUR'),data=keys.map(k=>{const c=ballots.filter(b=>valid.has(b.votes?.BGR)&&valid.has(b.votes?.[k]));return {k,n:c.length,s:c.filter(b=>b.votes.BGR===b.votes[k]).length};}).filter(x=>x.n).sort((a,b)=>b.s/b.n-a.s/a.n);
 if(!data.length)return '';
 return vizPanel('Съпоставка на гласуванията в ООН','<div class="instrument-vote-list">'+data.map(x=>'<a href="index.html?view=entity&id='+encodeURIComponent(x.k)+'"><strong>'+E(name(x.k))+'</strong><div><i style="width:'+100*x.s/x.n+'%"></i></div><span>'+x.s+'/'+x.n+'</span></a>').join('')+'</div><p class="instrument-note">Еднакъв вот / съпоставими гласувания в подбрана извадка. Не измерва общо политическо сближаване.</p>');
}

function visualOverview(kind,rows){
 const sp=spectrum(rows),dir=directionBoard(rows),due=deadlineRail(rows),lead=rows.filter(m=>ar(m.scenarios).length).slice().sort((a,b)=>(b.score||0)-(a.score||0))[0];
 const panel=(name,body,foot='')=>body?vizPanel(name,body,foot):'';
 if(kind==='risk')return '<div class="viz-overview instrument-grid risk-editorial-overview">'+panel('Водещи рискове',spectrum(rows,8))+panel('Тенденции',directionBoard(rows,8))+'</div>'+externalSection(rows,'briefs');
 if(kind==='intel')return '<div class="viz-overview instrument-grid">'+(rows.some(m=>warnLevel(m)!=null)?vizPanel('Предупредително ниво',gauge(rows)):'')+panel('Разпределение на предупредителните нива',barRows(warningParts(rows),rows.length))+panel('Посока на риска',dir)+panel('Следващи събития и срокове',due)+'</div>';
 if(kind==='horizon')return '<div class="viz-overview instrument-grid">'+panel('Обхват на прогнозите',barRows(forecastParts(rows),forecastRows(rows).length))+panel('Вероятностни диапазони',sp)+panel('Ключови срокове',due)+'</div>'+externalSection(rows,'horizon');
 if(kind==='decide')return '<div class="viz-overview instrument-grid">'+panel('Обхват на сценариите',barRows(scenarioParts(rows),rows.reduce((n,m)=>n+ar(m.scenarios).length,0)))+panel('Разклонения на водещото развитие',lead?scenarioTree(lead):'')+panel('Рискове и въздействие',sp)+'</div>';
 return externalSection(rows,'briefs');
}
function probabilityScale(m){const n=m.likelihood;return '<div class="viz-scale '+(n==null?'unrated':'')+'" aria-label="'+E(n==null?'Вероятност не е оценена':lterm(n))+'"><span>Вероятност</span><div>'+[1,2,3,4,5,6,7].map(i=>'<i class="'+(n!=null&&i<=n?'filled':'')+'"></i>').join('')+'</div><strong>'+E(n==null?'Неоценена':lterm(n))+'</strong></div><div class="viz-scale impact"><span>Въздействие</span><div>'+[1,2,3,4,5].map(i=>'<i class="'+(m.impact!=null&&i<=m.impact?'filled':'')+'"></i>').join('')+'</div><strong>'+E(m.impact_term||'Неоценено')+'</strong></div>'+(m.assessment_status==='expert_provisional'?'<small class="viz-note">Предварителна експертна оценка</small>':'');}
function compactRisk(m){return '<article class="viz-risk-row" data-risk-id="'+E(m.id)+'"><div><span class="scope-meta">'+E(m.area)+' · '+E(m.horizon)+' · '+assessmentDates(m)+'</span><h3><button data-mon="'+E(m.id)+'">'+E(m.title)+'</button></h3>'+probabilityScale(m)+'</div><details><summary>Аналитичен извод и последици</summary><p>'+E(m.question)+'</p><p>'+E(m.judgment)+'</p><p>'+E(m.implications)+'</p></details>'+link('data-mon="'+E(m.id)+'"','Пълна оценка →')+'</article>';}

function miniMatrix(rows,focus=P.get('focus')||''){
 const valid=rows.filter(m=>Number.isInteger(m.band)&&Number.isInteger(m.impact)),pending=rows.length-valid.length;
 return '<div class="viz-mini-matrix"><div></div>'+[1,2,3,4,5].map(i=>'<small>'+i+'</small>').join('')+[5,4,3,2,1].map(b=>'<small>'+b+'</small>'+[1,2,3,4,5].map(i=>{const n=valid.filter(m=>m.band===b&&m.impact===i).length,c=matrixLevel(b,i)[0];return '<a class="vm-'+c+'" href="index.html?view=riskmatrix&band='+b+'&impact='+i+(focus?'&focus='+encodeURIComponent(focus):'')+'" aria-label="Вероятност '+b+' от 5, въздействие '+i+' от 5: '+n+' риска" title="Вероятност '+b+' · въздействие '+i+'">'+(n||'·')+'</a>';}).join('')).join('')+'</div><div class="viz-matrix-caption">Редове: вероятност · колони: въздействие</div><div class="viz-key"><span><i style="--vc:'+VCOL.low+'"></i>Нисък</span><span><i style="--vc:'+VCOL.medium+'"></i>Среден</span><span><i style="--vc:'+VCOL.high+'"></i>Висок</span></div>';
}
function activityChart(){
 const events=ar(A().timeline).filter(t=>/^\d{4}-\d{2}/.test(t.date||'')),latest=events.map(t=>t.date.slice(0,7)).sort().slice(-1)[0];
 if(!latest)return '<p class="muted">Няма датирани записи.</p>';
 const [y,m]=latest.split('-').map(Number), months=Array.from({length:12},(_,i)=>{const a=y*12+m-1-11+i;return Math.floor(a/12)+'-'+String(a%12+1).padStart(2,'0');});
 const values=months.map(k=>events.filter(t=>t.date.startsWith(k)).length),max=Math.max(1,...values),points=values.map((n,i)=>[26+i*250/11,94-n*74/max]);
 return '<svg class="viz-activity" viewBox="0 0 292 122" role="img" aria-label="'+E(months.map((m,i)=>m+': '+values[i]).join('; '))+'">'+[0,.5,1].map(f=>'<line x1="25" y1="'+(94-f*74)+'" x2="280" y2="'+(94-f*74)+'" stroke="#dce6ef"/><text x="20" y="'+(98-f*74)+'" text-anchor="end">'+Math.round(max*f)+'</text>').join('')+'<polyline points="'+points.map(p=>p.join(',')).join(' ')+'" fill="none" stroke="#bc8b24" stroke-width="2.5" stroke-linejoin="round"/>'+points.map(([x,y],i)=>'<circle cx="'+x+'" cy="'+y+'" r="2.8" fill="#fff" stroke="#bc8b24" stroke-width="1.6"><title>'+months[i]+': '+values[i]+'</title></circle>'+(i%2===0||i===11?'<text x="'+x+'" y="111" text-anchor="middle">'+months[i].slice(5)+'</text>':'')).join('')+'</svg><small class="viz-note">Записи по месеци, '+months[0]+' – '+latest+'. Не измерва промяна на риска.</small>';
}
function warningList(rows){const r=rows.filter(m=>warnLevel(m)!=null).sort((a,b)=>warnLevel(b)-warnLevel(a)||(b.score||0)-(a.score||0)).slice(0,4);return '<div class="viz-warning-list">'+r.map(m=>'<button data-mon="'+E(m.id)+'"><i style="--vc:'+([VCOL.low,VCOL.medium,'#cd8d45',VCOL.high][warnLevel(m)-1])+'"></i><span><strong>'+E(m.short||m.title)+'</strong><small>'+E(WL(warnLevel(m)))+(m.warning?.basis==='baseline_only'?' · изходно ниво':'')+'</small></span><b>'+warnLevel(m)+'/4</b></button>').join('')+'</div>';}
function scenarioPreview(rows,focus=P.get('focus')||''){const m=rows.filter(x=>ar(x.scenarios).length).sort((a,b)=>(warnLevel(b)??-1)-(warnLevel(a)??-1)||(b.score||0)-(a.score||0))[0];if(!m)return '<p>Няма сценарии.</p>';return '<button class="viz-inline-link" data-mon="'+E(m.id)+'">'+E(m.title)+'</button><div class="viz-scenario-preview">'+ar(m.scenarios).slice(0,3).map(s=>'<a href="index.html?view=decide&risk='+encodeURIComponent(m.id)+(focus?'&focus='+encodeURIComponent(focus):'')+'"><strong>'+E(s.name)+'</strong><small>'+E(s.likelihood==null?'Условен':lterm(s.likelihood))+'</small></a>').join('')+'</div><small class="viz-note">Сценарии за един конкретен риск.</small>';}

function nationalAnalyticalPicture(){
 const rows=mons(),groups=ar(scopeCfg().groups),total=rows.length,scored=rows.filter(m=>m.score!=null).length;
 return '<section class="scope-block national-picture"><div class="scope-section-heading"><div><h2>Стратегическа картина по области</h2><p>Общ регистър на рисковете, прогнозите и сценариите.</p></div>'+link('data-go="risk"','Матрица на риска')+'</div><div class="national-picture-grid">'+groups.map(g=>{const ms=rows.filter(m=>ar(m.group_ids).includes(g.id)),valid=ms.filter(m=>m.score!=null).sort((a,b)=>b.score-a.score),top=valid[0];return '<article class="national-picture-card"><h3>'+E(g.title)+'</h3>'+(top?'<div class="national-picture-lead"><small>Най-висок индекс сред оценените в областта</small><button data-mon="'+E(top.id)+'">'+E(top.title)+'</button><p>'+E(top.likelihood_term)+' · '+E(top.impact_term)+' въздействие</p>'+(top.assessment_status==='expert_provisional'?'<small>Предварителна експертна оценка</small>':'')+'</div>':'<p class="muted">Вероятността все още не е оценена.</p>')+'<div class="scope-links">'+arrowLink('index.html?view=risk&group='+encodeURIComponent(g.id),'Рискове')+arrowLink('index.html?view=intel&group='+encodeURIComponent(g.id),'Сигнали')+arrowLink('index.html?view=horizon&group='+encodeURIComponent(g.id),'Прогнози')+arrowLink('index.html?view=decide&group='+encodeURIComponent(g.id),'Сценарии')+'</div></article>'}).join('')+'</div><p class="scope-meta">Рисковете могат да засягат повече от една стратегическа област.</p></section>';
}

const externalMetrics=()=>ar(D.external_indicators?.metrics).filter(m=>ar(m.topics).some(id=>ar(scopeCfg().topics).some(t=>t.id===id)));
function externalSource(m){return '<div class="external-source">'+ar(m.source_ids).map(id=>{const s=D.external_indicators?.sources?.[id];return s?ext(s.url,s.name):'';}).join(' · ')+'</div>';}
const metricNum=n=>Number(n).toLocaleString('bg-BG',{maximumFractionDigits:2});
function externalChart(m){
 const vals=ar(m.values),max=m.max||Math.max(1,...vals.flatMap(v=>v.slice(1))),unit=m.unit;
 if(m.type==='vote')return donut(vals.map(([label,n],i)=>({label,n,color:[VCOL.navy,VCOL.high,VCOL.medium][i]})),vals.reduce((s,v)=>s+v[1],0),27,'държави');
 if(m.type==='bars')return '<div class="external-bars">'+vals.map(([label,n],i)=>'<div><span>'+E(label)+'</span><span class="external-track"><i style="width:'+100*n/max+'%;background:'+(i===0?VCOL.navy:VCOL.blue)+'"></i></span><strong>'+metricNum(n)+'</strong></div>').join('')+'</div><small class="viz-note">'+E(unit)+'</small>';
 if(m.type==='pairs')return '<div class="external-pairs">'+vals.map(([label,x,y])=>'<div><span>'+E(label)+'</span><div><i style="width:'+100*x/max+'%;background:'+VCOL.navy+'"></i><b>'+metricNum(x)+'</b></div><div><i style="width:'+100*y/max+'%;background:'+VCOL.medium+'"></i><b>'+metricNum(y)+'</b></div></div>').join('')+'</div><div class="viz-key"><span><i style="--vc:'+VCOL.navy+'"></i>Износ</span><span><i style="--vc:'+VCOL.medium+'"></i>Внос</span><span>'+E(unit)+'</span></div>';
 const nums=vals.map(x=>x[1]),min=m.id==='demography'?6.40:0,top=m.id==='demography'?6.46:Math.max(...nums)*1.25,points=vals.map(([k,n],i)=>[34+i*232/Math.max(1,vals.length-1),84-(n-min)/(top-min)*62]);
 return '<svg class="external-line" viewBox="0 0 300 110" role="img" aria-label="'+E(vals.map(v=>v[0]+': '+metricNum(v[1])+' '+unit).join('; '))+'">'+[0,.5,1].map(f=>'<line x1="30" x2="274" y1="'+(84-f*62)+'" y2="'+(84-f*62)+'" stroke="#dce6ef"/><text x="26" y="'+(87-f*62)+'" text-anchor="end">'+metricNum(min+(top-min)*f)+'</text>').join('')+'<polyline fill="none" stroke="#b48b32" stroke-width="2.4" '+(m.forecast?'stroke-dasharray="5 3"':'')+' points="'+points.map(p=>p.join(',')).join(' ')+'"/>'+points.map(([x,y],i)=>'<circle cx="'+x+'" cy="'+y+'" r="3" fill="#fff" stroke="#b48b32" stroke-width="1.8"/><text x="'+x+'" y="'+(y-7)+'" text-anchor="middle" class="external-point">'+metricNum(nums[i])+'</text><text x="'+x+'" y="101" text-anchor="middle">'+E(vals[i][0])+'</text>').join('')+'</svg><small class="viz-note">'+E(unit)+(m.forecast?' · прогнозни стойности':'')+'</small>';
}
function externalCard(m,route=true){return vizPanel(m.title,'<span class="external-period">'+E(m.period)+'</span><div class="external-value">'+E(m.headline)+'</div>'+externalChart(m)+'<p class="external-context">'+E(m.context)+'</p>'+(m.note?'<small class="viz-note">'+E(m.note)+'</small>':'')+externalSource(m),route?arrowLink(hrefTopic(m.topics[0]),'Аналитичен контекст'):'');}
function externalSection(rows,kind){
 const ids=new Set(rows.flatMap(m=>ar(m.topic_ids))),g=P.get('group'),selected=externalMetrics().filter(m=>(!g||ar(scopeCfg().topics).some(t=>t.group===g&&ar(m.topics).includes(t.id)))&&m.topics.some(id=>ids.has(id))&&(kind!=='horizon'||m.forecast));
 if(!selected.length)return '';
 return '<div class="external-grid">'+selected.map(m=>externalCard(m)).join('')+'</div>';
}
function actualRisks(rows){return '<div class="actual-risk-list">'+ar(scopeCfg().groups).map(g=>{const m=rows.filter(m=>ar(m.group_ids).includes(g.id)&&m.score!=null).sort((a,b)=>b.score-a.score)[0];return m?'<a href="index.html?view=monitor&id='+encodeURIComponent(m.id)+'"><span class="scope-meta">'+E(g.title)+'</span><strong>'+E(m.short||m.title)+'</strong><div class="actual-risk-meter"><i style="width:'+100*m.score/25+'%;background:'+VCOL[riskCategory(m)]+'"></i></div><small>'+E(matrixLevel(m.band,m.impact)[1])+' относителен риск</small></a>':'';}).join('')+'</div>';}

// First layer: European and international affairs with direct significance for Bulgaria.
const FRONT_CROSS_BORDER=new Set(['ukraine-talks','black-sea','energy','north-macedonia','fiscal','bg-orientation','migration','eu-us-trade','nat-energy','nat-obligations','nat-defense','nat-eu','nat-global','nat-regional','nat-multilateral']);
function frontRisks(){const groups=new Set(ar(scopeCfg().groups).map(g=>g.id));return mons().filter(m=>ar(m.group_ids).some(g=>groups.has(g))||(!groups.size&&FRONT_CROSS_BORDER.has(m.id)));}
// Prioritize dated developments rather than internal update timestamps.
const frontDay=()=>new Date().toISOString().slice(0,10);
function frontCurrentRisks(today=frontDay()){return portfolioRows().filter(m=>dayDistance(today,m.updated)>=0&&dayDistance(today,m.updated)<=30);}
function dayDistance(a,b){if(!/^\d{4}-\d{2}-\d{2}$/.test(a||'')||!/^\d{4}-\d{2}-\d{2}$/.test(b||''))return Infinity;const x=Date.parse(a+'T00:00:00Z'),y=Date.parse(b+'T00:00:00Z');return Number.isFinite(x)&&Number.isFinite(y)?(x-y)/86400000:Infinity;}
function priorityDevelopments(today=frontDay()){
 const events=ar(A().timeline).filter(t=>t.text&&/^https:\/\//.test(t.source?.url||'')&&dayDistance(today,t.date)>=0&&dayDistance(today,t.date)<=30);
 const deadlines=ar(A().calendar).filter(t=>t.text&&dayDistance(t.date,today)>=0&&dayDistance(t.date,today)<=30);
 return frontRisks().map(m=>{
  const event=events.filter(t=>t.monitor===m.id).sort((a,b)=>b.date.localeCompare(a.date))[0],deadline=deadlines.filter(t=>t.monitor===m.id).sort((a,b)=>a.date.localeCompare(b.date))[0];
  const age=event?dayDistance(today,event.date):Infinity,reviewAge=dayDistance(today,m.updated),assessmentCurrent=reviewAge>=0&&reviewAge<=30,level=assessmentCurrent?warnLevel(m):null;
  const eligible=(event&&((age<=14&&(level>=3||m.impact>=3))||(age<=30&&level>=4)))||(deadline&&m.impact>=2);
  return {m,event,deadline,age,level,assessmentCurrent,eligible};
 }).filter(x=>x.eligible).sort((a,b)=>(b.level??0)-(a.level??0)||Number(!!b.deadline)-Number(!!a.deadline)||a.age-b.age||(b.m.impact||0)-(a.m.impact||0)||a.m.id.localeCompare(b.m.id)).slice(0,4);
}
// Editorial national-priority portfolio, reviewed separately from the numerical risk ranking.
const NATIONAL_PRIORITY_IDS=["black-sea","ukraine-talks","fiscal","energy","nat-defense","nat-eu","nat-rule-of-law","nat-cyber-info","nat-demography","north-macedonia","nat-hybrid-attacks"];
const priorityRisks=()=>{const ids=ar(A().risk_model?.priority_ids);const selected=ids.length?ids:NATIONAL_PRIORITY_IDS;const byId=new Map(allMons().map(m=>[m.id,m]));return selected.map(id=>byId.get(id)).filter(Boolean);};
const frontLink=(route,label,focus='external')=>arrowLink('index.html?view='+route+'&focus='+focus,label);
function frontForecast(rows,focus=P.get('focus')||'external'){
 const selected=rows.filter(m=>m.likelihood!=null&&m.question&&dayDistance(frontDay(),m.updated)>=0&&dayDistance(frontDay(),m.updated)<=30).sort((a,b)=>(b.score||0)-(a.score||0)||a.id.localeCompare(b.id)).slice(0,2);
 return selected.length?'<div class="front-forecast-list">'+selected.map(m=>'<a href="index.html?view=horizon&focus='+encodeURIComponent(focus)+'&risk='+encodeURIComponent(m.id)+'"><strong>'+E(m.short||m.title)+'</strong><span>'+E(m.question)+'</span>'+probabilityScale(m)+'<small>'+E(m.horizon)+' · оценка от '+fmt(m.updated)+'</small></a>').join('')+'</div>':'';
}
function currentDevelopment(x){
 const m=x.m,t=x.event,d=x.deadline;
 return '<article class="front-development" data-risk-id="'+E(m.id)+'"><button class="viz-inline-link" data-mon="'+E(m.id)+'">'+E(m.title)+'</button>'+(t?'<small>'+fmt(t.date)+' · '+ext(t.source.url,t.source.title||'Източник')+'</small><p>'+E(t.text)+'</p>':'')+(d?'<div class="front-deadline"><time>'+fmt(d.date)+'</time><span>'+E(d.text)+'</span></div>':'')+'<details><summary>Значение за България</summary><p>'+E(m.implications||'')+'</p></details></article>';
}
function frontRiskTable(rows){
 const valid=rows.filter(m=>PCT_BANDS[m.likelihood]&&Number.isInteger(m.impact)).slice().sort((a,b)=>(b.score||0)-(a.score||0)).slice(0,5);
 return valid.length?'<div class="tablewrap"><table class="obs-table"><thead><tr><th>Риск</th><th>Вероятност</th><th>Въздействие</th></tr></thead><tbody>'+valid.map(m=>'<tr><td>'+link('data-mon="'+E(m.id)+'"',m.short||m.title)+'</td><td>'+E(lrange(m.likelihood))+intervalTrack(m.likelihood)+'</td><td>'+impactDots(m.impact)+'</td></tr>').join('')+'</tbody></table></div>':'';
}
function premiumMetrics(){
 const ci=obj(D.catalogue_index), analyses=analysisEntries().filter(e=>e.availability==='analysis'), rows=mons(), signals=rows.flatMap(m=>ar(m.indicators)).filter(i=>i.status==='observed');
 const metrics=[[ci.unique_urls,'Уникални адреси на материали','catalogue.html'],[Object.keys(obj(ci.entities)).length,'Държави и организации','index.html?view=zones'],[new Set(analyses.map(e=>e.id)).size,'Аналитични разработки','analyses.html'],[rows.length,'Наблюдавани рискове','index.html?view=risk'],[rows.filter(m=>m.forecast).length,'Проверими прогнози','index.html?view=horizon'],[signals.length,'Установени индикатори','index.html?view=intel']];
 return '<div class="premium-metrics">'+metrics.filter(([n])=>Number.isFinite(n)&&n>0).map(([n,l,u],i)=>'<a href="'+E(u)+'"><span class="premium-metric-index">0'+(i+1)+'</span><strong>'+n.toLocaleString('bg-BG')+'</strong><small>'+E(l)+'</small></a>').join('')+'</div>';
}
function premiumCorpus(){
 const ci=obj(D.catalogue_index),n=ci.unique_urls;if(!Number.isInteger(n)||n<=0)return '';
 const max=Math.pow(10,Math.max(1,Math.ceil(Math.log10(n)))),steps=[1,10,100,1000,10000,100000,1000000].filter(v=>v<max),end=70+Math.log10(n)/Math.log10(max)*420;
 const ticks=steps.map(v=>{const x=70+Math.log10(v)/Math.log10(max)*420;return '<g><path d="M'+x+' 200 l30 -20" stroke="#9bc5b7" opacity=".5"/><text x="'+x+'" y="222" fill="#d2e3db" font-size="11" text-anchor="middle">'+v.toLocaleString('bg-BG')+'</text></g>';}).join('');
 return '<a class="premium-corpus" href="catalogue.html"><div><span class="premium-eyebrow">Натрупване на знание</span><h2>Анализирани източници</h2><strong>'+n.toLocaleString('bg-BG')+'</strong><small>Към документалния архив →</small></div><svg viewBox="0 0 550 240" role="img" aria-label="Пространствена логаритмична скала на текущия обем, не исторически растеж"><defs><linearGradient id="pribbon" x1="0" x2="1" y1="1" y2="0"><stop stop-color="#426e65"/><stop offset="1" stop-color="#e9ce8d"/></linearGradient></defs><path d="M40 200 L490 200 530 170 80 170Z" fill="#ffffff0b" stroke="#8cbaad55"/>'+ticks+'<path d="M70 188 L'+end+' 55 l26 -18 L96 170Z" fill="#d8ad6755"/><path d="M70 188 L'+end+' 55 L'+end+' 78 L70 200Z" fill="url(#pribbon)"/><circle cx="'+end+'" cy="55" r="6" fill="#fff3cd"/><path d="M'+end+' 65 V200" stroke="#d8ad67" stroke-dasharray="4 5"/><text x="275" y="238" text-anchor="middle" fill="#d2e3db" font-size="10">Логаритмична скала на обема · не времеви ред</text></svg></a>';
}
function premiumSignals(){
 const list=ar(A().timeline).filter(t=>t.text&&t.date&&(t.source?.url||'').startsWith('https://')&&dayDistance(frontDay(),t.date)>=0).slice().sort((a,b)=>b.date.localeCompare(a.date)).slice(0,5);
 return list.length?'<div class="premium-signals">'+list.map(t=>'<article><time>'+fmt(t.date)+'</time><p>'+E(t.text)+'</p>'+ext(t.source.url,t.source.title||'Източник')+'</article>').join('')+'</div>':'';
}

/* Editorial home. All figures remain sourced from the existing assessment model. */
function frontEditionMap(){
 let map=dashboardMap().replace('aria-label="Географска карта на Европа. България е подчертана в златисто."','aria-label="Карта на Европа: държавите от ЕС са в по-светъл нюанс, златистите държавни сигнатури означават еврозоната, България е в златисто."').replace('role="img"','role="group"').replace('#6b9dc5','#17384e').replace('#164e7d','#091e31').replace('#e4edf5','#608398').replace('#8facc6','#284d66').replace('#f6d573','#e7c77f').replace('#bf8007','#a57b35').replace('stroke="#f4f8fc" stroke-width="1"','stroke="#d3e2e8" stroke-opacity=".78" stroke-width=".8"');
 // The base illustration combines disconnected country polygons in several paths.
 // Split only that land layer; retain every original border and Bulgaria's gold highlight.
 const euPolygons=new Set(['M230,26','M409,0','M163,133','M214,216','M352,81','M289,159','M346,154','M401,181','M386,70','M398,45','M400,18','M264,93','M382,312','M330,242','M182,122','M191,94','M33,226','M45,283','M60,94','M188,180','M275,273','M212,237','M219,72','M247,65','M258,174','M346,143','M263,119','M289,175']);
 map=map.replace('</defs>','<linearGradient id="euLand" x2="0.8" y2="1"><stop stop-color="#6c8b9b"/><stop offset="1" stop-color="#365b70"/></linearGradient></defs>');
 map=map.replace(/(<g fill="url\(#land\)"[^>]*>)([\s\S]*?)(<\/g>)/,(_,open,land,close)=>open+land.replace(/<path d="([^"]+)"\/>/g,(_path,d)=>d.split(/\s+(?=M)/).map(p=>'<path d="'+p+'"'+(euPolygons.has(p.split(' ')[0])?' fill="url(#euLand)"':'')+'/>').join(''))+close);
 // Replace inherited text colours with explicit ones for consistent linked SVG labels.
 map=map.replace(/<g font-family="system-ui,sans-serif"[^>]*>[\s\S]*?<\/g>(?=<\/svg>)/,'<text x="446" y="205" fill="#eaf4ff" font-family="Georgia,serif" font-size="12" font-weight="700">ЧЕРНО МОРЕ</text>');
 const countries=[
  ['UA','UKR','Украйна',405,139,false],['RU','RUS','Русия',530,89,false],
  ['TR','TUR','Турция',477,278,false],['BG','BGR','България',375,224,true],
  ['PL','POL','Полша',310,110,false],['RO','ROU','Румъния',367,185,false],
  ['HU','HUN','Унгария',310,169,false],['RS','SRB','Сърбия',329,202,false],
  ['GR','GRC','Гърция',346,260,true],['DE','DEU','Германия',220,139,true],
  ['FR','FRA','Франция',139,183,true],['IT','ITA','Италия',241,219,true],
  ['MD','MDA','Молдова',399,168,false],['ES','ESP','Испания',88,256,true],
  ['PT','PRT','Португалия',40,260,true]
 ];
 const pins=countries.map(([label,id,name,x,y,euro])=>{
  const color=id==='BGR'?'#302404':euro?'#f5cf77':'#f1f3f4';
  return '<a href="index.html?view=entity&id='+id+'" aria-label="'+E(name+(euro?' · еврозона':''))+'"><title>'+E(name+(euro?' · Еврозона':''))+'</title><text x="'+x+'" y="'+y+'" text-anchor="middle" style="fill:'+color+'!important" font-family="Georgia,serif" font-weight="700" font-size="12">' +label+'</text></a>';
 }).join('');
 return map.replace('</svg>',pins+'</svg>');
}
function frontEditionWarning(rows){
 const sorted=rows.filter(m=>Number.isInteger(warnLevel(m))).sort((a,b)=>warnLevel(b)-warnLevel(a)||(b.score||0)-(a.score||0)),lead=sorted[0],n=lead?warnLevel(lead):null;
 const trend=lead&&TREND[lead.trend],basis=lead?.warning?.basis==='baseline_only'?'Изходна оценка':'Най-високо ниво';
 const scale='<div class="sf-signal-steps" aria-label="'+E(n==null?'Няма оценка':'Ниво '+n+' от 4')+'">'+[1,2,3,4].map(i=>'<span class="sf-signal-step sf-step-'+i+(n===i?' is-current':'')+'" title="'+E(WL(i))+'"></span>').join('')+'</div>';
 return '<section class="sf-card sf-warning sf-signal"><div class="sf-signal-header"><h2>Ранно предупреждение</h2><a href="index.html?view=intel&focus=all" aria-label="Всички наблюдавани развития">↗</a></div>'+
 '<div class="sf-signal-main"><div class="sf-signal-value sf-signal-value-'+(n||0)+'"><strong>'+E(n==null?'—':n)+'</strong><span>/ 4</span><small>'+E(basis)+'</small></div><div class="sf-signal-content"><strong class="sf-signal-label">'+E(n==null?'Няма актуална оценка':WL(n))+'</strong>'+(lead?'<button class="sf-signal-risk" data-mon="'+E(lead.id)+'">'+E(lead.title)+'</button>':'')+scale+'</div></div>'+
 '<p class="sf-portfolio-meta"><strong>'+rows.length+'</strong> наблюдавани развития · '+sorted.length+' с предупредително ниво</p><div class="sf-warning-distribution">'+warningParts(rows).filter(p=>p.n).map(p=>'<span><i style="background:'+E(p.color)+'"></i>'+p.n+' '+E(p.label)+'</span>').join('')+'</div>'+(lead?'<div class="sf-signal-footer"><span class="sf-signal-trend '+E(lead.trend||'')+'">'+(trend?E(trend[0]+' '+trend[1]):'')+'</span><time>'+fmt(lead.updated)+'</time><a href="index.html?view=intel&focus=all">Към оценките →</a></div>':'')+'</section>';
}
function frontEditionForecast(rows){
 const fs=forecastRows(rows),rated=fs.filter(m=>PCT_BANDS[m.forecast.likelihood]),seen=new Set(),examples=fs.slice().sort((a,b)=>Number(b.forecast.likelihood!=null)-Number(a.forecast.likelihood!=null)||(b.score||0)-(a.score||0)).filter(m=>{const key=m.area||m.id;if(seen.has(key))return false;seen.add(key);return true;}).slice(0,3);
 const sc=rows.reduce((n,m)=>n+ar(m.scenarios).length,0);
 return '<section class="sf-card sf-forecast"><div class="sf-card-title"><h2>Прогностичен хоризонт</h2><p class="sf-caption">Вероятни развития и стратегически последици</p></div><p class="sf-portfolio-meta"><strong>'+fs.length+'</strong> прогнозни въпроса · '+rated.length+' с оценена вероятност</p><div class="sf-portfolio-list">'+examples.map(m=>'<a href="index.html?view=monitor&id='+encodeURIComponent(m.id)+'"><strong>'+E(m.short||m.title)+'</strong><small>'+E(m.forecast.likelihood==null?'За оценяване':lrange(m.forecast.likelihood))+' · '+E(m.horizon||'')+'</small></a>').join('')+'</div><div class="sf-card-link">'+frontLink('horizon','Всички прогнози ('+fs.length+')','all')+' · '+frontLink('decide','Сценарии ('+sc+')','all')+'</div></section>';
}
/* Illustrative editorial vignettes, not photographs of reported events. */
function frontEditionArt(title,excerpt=''){
 const t=norm(title+' '+excerpt),kind=/черно море|черномор|black sea|морск|maritime/.test(t)?'sea':/украйн|ukrain|войн|war|руси|russia/.test(t)?'ukraine':/газ|gas|energ|енерг|2026\/261/.test(t)?'energy':/европ|europe|\bес\b|\beu\b|македони/.test(t)?'eu':'world';
 if(kind!=='world')return '<div class="sf-story-art sf-editorial-image sf-art-'+kind+'" role="img" aria-label="Тематична илюстрация, не документална снимка"></div>';
 const motifs={ukraine:'<path d="M0 83 105 53 187 90 300 44V140H0Z" fill="#263f50"/><path d="M55 111V25" stroke="#c1d0d5" stroke-width="3"/><path d="M57 27Q94 15 137 29V51Q100 36 57 49Z" fill="#417eaf"/><path d="M57 49Q100 36 137 51V73Q98 58 57 72Z" fill="#d8b653"/>',energy:'<g fill="none" stroke="#bd9b59" stroke-width="11"><path d="M-20 128 111 68H300"/><path d="M0 145 137 85H300"/></g><circle cx="195" cy="49" r="27" fill="#b7c8ce" stroke="#b48b49" stroke-width="4"/><path d="M195 49 209 35" stroke="#18354b" stroke-width="3"/>',sea:'<path d="M0 83Q75 75 150 83T300 83V140H0Z" fill="#2b5b72"/><path d="M36 94 252 94 223 111H63Z" fill="#172f40"/><path d="M105 75H205V94H105Z M146 46H173V75H146Z" fill="#a5b8bf"/><path d="M159 26V50" stroke="#d0d6d7" stroke-width="2"/><path d="M0 123Q75 109 150 123T300 123" fill="none" stroke="#87abbc"/>',eu:'<path d="M187 0 300 0V140H187Z" fill="#5a798b"/><g stroke="#c5d1d6" stroke-opacity=".5"><path d="M200 0V140M225 0V140M250 0V140M275 0V140M187 28H300M187 56H300M187 84H300M187 112H300"/></g><path d="M32 120V21" stroke="#cfdae0" stroke-width="3"/><path d="M35 23Q100 4 175 24V91Q100 72 35 91Z" fill="#164a8a"/>'+Array.from({length:12},(_,i)=>'<circle cx="'+(106+23*Math.sin(i*Math.PI/6))+'" cy="'+(55-23*Math.cos(i*Math.PI/6))+'" r="2.8" fill="#f2ce65"/>').join(''),world:'<circle cx="150" cy="70" r="53" fill="#2d526a" stroke="#9db8c6"/><ellipse cx="150" cy="70" rx="26" ry="53" fill="none" stroke="#9db8c6"/><path d="M97 70H203M105 43H195M105 97H195M150 17V123" fill="none" stroke="#9db8c6"/><path d="M10 122 90 96 151 107 225 55 300 24" fill="none" stroke="#d5b66b" stroke-width="2"/>'};
 return '<div class="sf-story-art"><svg viewBox="0 0 300 140" preserveAspectRatio="xMidYMid slice" role="img" aria-label="Тематична илюстрация"><rect width="300" height="140" fill="#26465d"/><path d="M0 0H300V140H0Z" fill="#638193" opacity=".22"/>'+motifs[kind]+'</svg></div>';
}
function frontEditionHeadline(title){
 const t=norm(title);
 if(t.includes('конституционния съд')&&t.includes('съвета за мира'))return 'Международните договори и Уставът на Съвета за мира';
 if(t.includes('северна македония')&&t.includes('позиция'))return 'България и Северна Македония: устойчивост на позицията за членство в ЕС';
 if(t.includes('регламент')&&t.includes('2026/261'))return 'Руският природен газ: правни и стратегически последици за България';
 return title;
}
function frontEditionRow(n,title,excerpt,meta,href,monId){
 const headline=frontEditionHeadline(title),clean=String(excerpt||'').replace(/^(?:Установено|Ключов извод|Основен извод|Заключение)\s*[.:–-]\s*/i,'').replace(/\s+/g,' ').trim();
 const target=href?'href="'+E(href)+'"':'data-mon="'+E(monId)+'"';
 const tag=href?'a':'button';
 return '<article class="sf-story '+(n===1?'sf-story-lead':'sf-story-secondary')+'">'+'<div class="sf-story-copy"><div class="sf-story-text"><small>'+E(meta)+'</small><h3><'+tag+' '+target+' title="'+E(title)+'">'+E(headline)+'</'+tag+'></h3><p class="sf-story-excerpt">'+E(clean)+'</p><'+tag+' class="sf-story-more" '+target+'>Прочети повече →</'+tag+'></div></div></article>';
}
function frontEditionDevelopments(today=frontDay()){
 const map=new Map(frontRisks().filter(m=>m.id!=='fiscal').map(m=>[m.id,m])),used=new Set();
 const events=ar(A().timeline).filter(t=>map.has(t.monitor)&&t.text&&/^https:\/\//.test(t.source?.url||'')&&dayDistance(today,t.date)>=0&&dayDistance(today,t.date)<=30)
 .sort((a,b)=>String(b.date).localeCompare(String(a.date))||(map.get(b.monitor).impact||0)-(map.get(a.monitor).impact||0));
 const out=[];
 for(const event of events){if(used.has(event.monitor))continue;used.add(event.monitor);const m=map.get(event.monitor);
 out.push({title:m.title,excerpt:event.text,meta:'Развитие · '+fmt(event.date),id:m.id,href:'index.html?view=monitor&id='+encodeURIComponent(m.id)});
 if(out.length===3)break;}
 return out;
}
function frontEditionCorpus(){
 const links=[['doc','Документи','catalogue.html'],['brief','Анализи','analyses.html'],['forecast','Прогнози','index.html?view=horizon']];
 const n=D.catalogue_index?.unique_urls;
 const valid=Number.isInteger(n)&&n>0;
 const exponent=valid?Math.max(4,Math.ceil(Math.log10(n))):4;
 const pos=valid?Math.log10(n)/exponent:0;
 const x=28+pos*332,y=128-pos*91;
 const ticks=Array.from({length:exponent+1},(_,i)=>{const a=28+i/exponent*332,b=128-i/exponent*91;return '<path d="M'+a+' '+b+' l24 15" stroke="#88acbd" stroke-opacity=".45"/><text x="'+(a+20)+'" y="'+(b+29)+'" text-anchor="middle" fill="#c8dce4" font-size="9">'+(10**i).toLocaleString('bg-BG')+'</text>';}).join('');
 const plot=valid?'<a href="catalogue.html" class="sf-flight" style="display:block;text-decoration:none;color:inherit;margin:5px 0 0" aria-label="Анализирани източници: '+n.toLocaleString('bg-BG')+'"><div style="display:flex;align-items:baseline;gap:10px;flex-wrap:wrap"><strong style="font:600 clamp(28px,3vw,44px)/1.1 Georgia,serif;color:#fff4d5;font-variant-numeric:tabular-nums">'+n.toLocaleString('bg-BG')+'</strong></div><svg viewBox="0 0 400 170" role="img" aria-label="Пространствена логаритмична скала на текущия обем, не исторически растеж" style="width:100%;height:auto;max-height:142px;display:block"><defs><linearGradient id="sf-flight-g" x1="0%" y1="100%" x2="100%" y2="0%"><stop stop-color="#527e96"/><stop offset="1" stop-color="#ffe2a0"/></linearGradient><radialGradient id="sf-flight-h"><stop stop-color="#ffe5a7" stop-opacity=".85"/><stop offset="1" stop-color="#ffe5a7" stop-opacity="0"/></radialGradient></defs><path d="M28 128 L360 37 L384 52 L52 143Z" fill="#abc7d1" fill-opacity=".08" stroke="#8db0c0" stroke-opacity=".35"/>'+ticks+'<path d="M28 128 L'+x+' '+y+' L'+(x+16)+' '+(y+10)+' L44 138Z" fill="url(#sf-flight-g)" opacity=".8"/><path d="M28 128 L'+x+' '+y+'" stroke="#f4d28a" stroke-width="2.4" stroke-linecap="round"/><circle cx="'+x+'" cy="'+y+'" r="20" fill="url(#sf-flight-h)"/><circle cx="'+x+'" cy="'+y+'" r="4" fill="#fff5d5"/><path d="M'+x+' '+(y-5)+' l0 -14" stroke="#ffe0a0" stroke-opacity=".65"/><text x="200" y="165" text-anchor="middle" fill="#b8cbd5" font-size="9">Мащаб на документалната база · логаритмична скала</text></svg></a>':'';
 return '<section class="sf-card sf-corpus"><div class="sf-corpus-heading">'+icon('doc')+'<div><h2>Анализирани източници</h2></div></div>'+plot+'<div class="sf-corpus-links" style="padding-top:8px;margin-top:3px">'+links.map(([i,label,url])=>'<a href="'+url+'">'+icon(i)+'<strong>'+label+'</strong></a>').join('')+'</div></section>';
}
function frontRiskInstrument(rows){
 const parts=riskParts(rows),scored=rows.filter(m=>Number.isInteger(m.band)&&Number.isInteger(m.impact)),highest=scored.filter(m=>Number.isFinite(m.score)).slice().sort((a,b)=>b.score-a.score||a.id.localeCompare(b.id))[0];
 const cells=Array.from({length:25},(_,i)=>{const band=5-Math.floor(i/5),impact=i%5+1,score=band*impact,n=scored.filter(m=>m.band===band&&m.impact===impact).length;
 return '<a class="sf-matrix-cell sf-matrix-'+(score>=15?'high':score>=8?'medium':'low')+(n?' has-risk':'')+'" href="index.html?view=riskmatrix&focus=all&band='+band+'&impact='+impact+'" aria-label="Вероятност '+band+', въздействие '+impact+': '+n+' оценки">'+(n||'')+'</a>';}).join('');
 return '<section class="sf-card sf-risk-instrument"><div class="sf-signal-header"><h2>Наблюдение на рисковете</h2><a href="index.html?view=risk&focus=all" aria-label="Всички наблюдавани рискове">↗</a></div><div class="sf-risk-body"><div class="sf-mini-matrix"><span class="sf-matrix-y">Вероятност ↑</span><div class="sf-matrix-grid" aria-label="Матрица на риска">'+cells+'</div><span class="sf-matrix-x">Въздействие →</span></div><div class="sf-risk-counts">'+parts.map(p=>'<div><i style="background:'+E(p.color)+'"></i><strong>'+p.n+'</strong><span>'+E(p.label)+'</span></div>').join('')+'</div></div><p class="sf-portfolio-meta"><strong>'+rows.length+'</strong> наблюдавани · '+scored.length+' в количествената матрица</p><p class="sf-risk-caption">'+(highest?'Най-висок индекс: <button data-mon="'+E(highest.id)+'">'+E(highest.short||highest.title)+'</button> · '+highest.score+'/25':'Няма актуална количествена оценка.')+'</p><div class="sf-card-link">'+frontLink('riskmatrix','Цялата матрица ('+rows.length+')','all')+'</div></section>';
}
function frontArchitecture(){
 const items=[
  ['radar','Рискове',portfolioRows().length+' наблюдавани риска','index.html?view=risk'],
  ['alert','Ранно предупреждение',portfolioRows().length+' наблюдавани развития','index.html?view=intel'],
  ['forecast','Прогнози',forecastRows(portfolioRows()).length+' прогнозни въпроса','index.html?view=horizon'],
  ['scenarios','Сценарии',portfolioRows().reduce((n,m)=>n+ar(m.scenarios).length,0)+' възможни развития','index.html?view=decide'],
  ['globe','Международна среда','Държави и региони','index.html?view=zones'],
  ['institution','България в институциите','ЕС, ЕЦБ, ООН, НАТО','participation.html#institutions'],
  ['scale','Международно право','Договори и практика','index.html?view=treaties'],
  ['brief','Анализи','Стратегически изводи','analyses.html']
 ];
 return '<nav class="sf-architecture" aria-label="Основни области на наблюдение">'+items.map(([i,title,detail,url])=>'<a class="sf-area-link" href="'+E(url)+'">'+icon(i)+'<span><strong>'+E(title)+'</strong><small>'+E(detail)+'</small></span><b aria-hidden="true">→</b></a>').join('')+'</nav>';
}
function overview(){
 const current=frontCurrentRisks(),portfolio=portfolioRows();
 const fallback=current.filter(m=>m.judgment).sort((a,b)=>(b.score??-1)-(a.score??-1)||String(b.updated).localeCompare(String(a.updated))).slice(0,3).map(m=>({title:m.title,excerpt:m.judgment,meta:'Оценка · '+fmt(m.updated),id:m.id}));
 return '<div class="strategic-front"><div class="sf-grid">'+frontArchitecture()+'<section class="sf-control"><div class="sf-control-head"><div><h1>Стратегическа картина</h1><p>България в европейската и международната среда</p></div><a href="index.html?view=decide">'+icon('scenarios')+' Сценарии →</a></div><div class="sf-control-grid">'+frontEditionWarning(current)+frontRiskInstrument(portfolio)+frontEditionForecast(portfolio)+'</div><p class="sf-control-note">'+portfolio.length+' наблюдавани риска · '+forecastRows(portfolio).length+' отделни прогнозни въпроса · '+portfolio.reduce((n,m)=>n+ar(m.scenarios).length,0)+' сценария. Ранното предупреждение обхваща оценките от последните 30 дни.</p></section><section class="sf-map"><div class="sf-map-copy"><h2>Международна среда</h2><p>Географски контекст на стратегическите оценки</p></div><div class="sf-map-svg">'+frontEditionMap()+'</div><a class="sf-map-focus" href="index.html?view=zones">Регионален фокус →</a></section>'+
 frontEditionCorpus()+'<section class="sf-stories"><div class="sf-story-heading"><h2>Ключови аналитични изводи</h2>'+arrowLink('analyses.html','Всички анализи')+'</div><div id="home-analytical-findings" class="sf-finding-host"><div class="sf-fallback">'+fallback.map((m,i)=>frontEditionRow(i+1,m.title,m.excerpt,m.meta,m.href||'',m.id)).join('')+'</div></div></section></div>'+
 '<nav class="sf-bottom" aria-label="Аналитични приоритети"><a href="index.html?view=zones">'+icon('globe')+'Международна среда и сигурност <span>→</span></a><a href="index.html?view=treaties">'+icon('scale')+'Международно право и практика <span>→</span></a><a href="participation.html#institutions">'+icon('flag')+'България в международните институции <span>→</span></a></nav><nav class="sf-mobile-nav" aria-label="Бърза навигация"><button data-go="overview" aria-current="page">'+icon('overview')+'Начало</button><a href="analyses.html">'+icon('brief')+'Анализи</a><a href="participation.html#institutions">'+icon('institution')+'Участие</a><a href="catalogue.html">'+icon('doc')+'База данни</a></nav></div>';
}

function topicsPage() {
 const cfg=scopeCfg(),group=P.get('group'),direction=P.get('direction'),all=ar(cfg.topics), filtered=all.filter(t=>(!group||t.group===group)&&(!direction||ar(t.directions).includes(direction)));
 const filterName=ar(cfg.groups).find(g=>g.id===group)?.title||obj(cfg.directions)[direction]||'Всички области';
 return title('','Предмети на наблюдение','Международната среда, участието на България, програми, право и стратегическа перспектива.')+ '<section class="panel"><h2>Международни програми и партньорства</h2><p>Научни, образователни, технологични и граждански инициативи с българско участие.</p>'+arrowLink('participation.html','Международни програми и инициативи')+' · '+arrowLink('participation.html#institutions','Институционален атлас')+'</section>'+
 '<div class="scope-filter"><strong>'+E(filterName)+'</strong><span>'+filtered.length+' от '+all.length+' теми</span>'+arrowLink('index.html?view=topics','Всички теми')+'</div>'+
 '<div class="scope-direction-list">'+Object.entries(obj(cfg.directions)).map(([id,t])=>'<a '+(id===direction?'aria-current="page"':'')+' href="'+E(hrefDirection(id))+'">'+E(t)+'</a>').join('')+'</div>'+
 ar(cfg.groups).filter(g=>filtered.some(t=>t.group===g.id)).map(g=>'<section class="scope-block"><div class="scope-section-heading"><h2>'+E(g.title)+'</h2></div><div class="scope-topic-grid">'+filtered.filter(t=>t.group===g.id).map(t=>'<article class="scope-topic"><h3>'+arrowLink(hrefTopic(t.id),t.title)+'</h3><p>'+E(t.question)+'</p><div class="scope-topic-tags">'+ar(t.directions).map(id=>'<a href="'+E(hrefDirection(id))+'">'+E(obj(cfg.directions)[id]||id)+'</a>').join('')+'</div><div class="scope-links">'+topicLinks(t)+'</div></article>').join('')+'</div></section>').join('')+(!filtered.length?empty('Няма налична конфигурация за избрания обхват.'): '');
}
function topicPage() {
 const cfg=scopeCfg(),t=ar(cfg.topics).find(x=>x.id===P.get('topic'));
 if(!t)return topicsPage();
 const matches=analysisEntries().filter(e=>topicMatches(t,e)), published=matches.filter(e=>e.availability==='analysis'), bibliography=matches.filter(e=>e.availability!=='analysis');
 return title(ar(cfg.groups).find(g=>g.id===t.group)?.title||'',t.title,t.scope)+
 '<section class="panel scope-question-panel"><h2>Основен аналитичен въпрос</h2><p>'+E(t.question)+'</p><div class="scope-topic-tags">'+ar(t.directions).map(id=>'<a href="'+E(hrefDirection(id))+'">'+E(obj(cfg.directions)[id]||id)+'</a>').join('')+'</div></section>'+
 (externalMetrics().some(m=>m.topics.includes(t.id))?'<div class="external-grid">'+externalMetrics().filter(m=>m.topics.includes(t.id)).map(m=>externalCard(m,false)).join('')+'</div>':'')+ (ar(t.monitors).includes('nat-'+t.id)&&mon('nat-'+t.id)?'<section class="panel"><h2>Аналитична оценка</h2>'+(spectrum([mon('nat-'+t.id)])||probabilityScale(mon('nat-'+t.id)))+scopeRisk(mon('nat-'+t.id))+forecastDetail(mon('nat-'+t.id))+'</section>':thematicDetail(thematicCase(t.id)))+
 '<section class="panel" id="topic-analysis-fallback"><h2>Налични анализи</h2><p class="muted">Тематичният подбор е по класификация на документите и по ключови думи. Пълният архив е достъпен чрез връзката по-долу.</p>'+published.slice(0,12).map(e=>'<div class="scope-evidence-row">'+arrowLink('analyses.html?id='+encodeURIComponent(e.id),e.title)+'<small>'+fmt(e.date)+'</small></div>').join('')+(!published.length?'<p>Няма намерен публикуван тематичен анализ в този индекс.</p>':'')+'<div class="scope-links">'+topicLinks(t)+'</div></section>'+
 (ar(t.monitors).some(id=>mon(id))?'<section class="scope-block"><div class="scope-section-heading"><h2>Свързани оценки на риска</h2></div><div class="scope-topic-grid">'+ar(t.monitors).map(id=>mon(id)).filter(Boolean).map(scopeRisk).join('')+'</div></section>':'')+
 '<section class="panel"><h2>Източници за наблюдение</h2><ul class="scope-source-list">'+ar(t.source_ids).filter(id=>cfg.sources?.[id]).map(id=>'<li>'+ext(cfg.sources[id].url,cfg.sources[id].name)+'</li>').join('')+'</ul></section>'+arrowLink('index.html?view=topics&group='+encodeURIComponent(t.group),'Назад към областта');
}
function countryProfile(k){
 const e=countryDirectory()[k],p=ar(D.world_coverage?.profiles).find(x=>x.iso3===k),related=mons().filter(m=>ar(m.entities).includes(k));
 const links=[arrowLink('catalogue.html?entity='+encodeURIComponent(k),'Документална база'),arrowLink('analyses.html?entity='+encodeURIComponent(k),'Свързани анализи')];
 if(geoEntities()[k])links.push(arrowLink('live.html?entity='+encodeURIComponent(k),'Текущо наблюдение'));
 if(entities()[k])links.push(arrowLink('index.html?view=entity&id='+encodeURIComponent(k),'Международноправен профил'));
 if(k==='BGR')links.push(arrowLink('participation.html','Международно участие'));
 const metrics=archiveCounts()[k],indicators=Object.keys(obj(p?.indicators)).length;
 const stats=(Number.isInteger(metrics)&&metrics>0?'<div><strong>'+metrics.toLocaleString('bg-BG')+'</strong><span>индексирани материала</span></div>':'')+(related.length?'<div><strong>'+related.length+'</strong><span>свързани оценки</span></div>':'')+(indicators?'<div><strong>'+indicators+'</strong><span>серии от показатели</span></div>':'');
 return title('Държави и организации',e.name,'Стратегически профил · '+k)+
 '<div class="scope-links country-back">'+arrowLink('index.html?view=zones','Всички държави и организации')+'</div>'+
 '<section class="panel country-profile"><h2>Профил на наблюдението</h2><p>'+E(e.group?'Приоритетна зона: '+e.group:'Световен регистър')+'</p>'+
 (stats?'<div class="country-stats">'+stats+'</div>':'<p class="muted">Наличните източници са достъпни чрез връзките по-долу. Все още няма достатъчно структурирани показатели за самостоятелна количествена оценка.</p>')+
 '<div class="scope-links">'+links.join('')+'</div></section>'+
 (related.length?'<section class="scope-block"><div class="scope-section-heading"><h2>Свързани рискове</h2></div><div class="scope-topic-grid">'+related.map(scopeRisk).join('')+'</div></section>':'')+
 (ar(p?.sources).some(s=>s&&typeof s==='object'&&s.url)?'<section class="panel"><h2>Източници за профила</h2>'+ar(p.sources).filter(s=>s&&typeof s==='object'&&s.url).map(s=>'<p>'+ext(s.url,s.title||s.name||s.url)+'</p>').join('')+'</section>':'');
}
function zonesPage() {
 const requested=P.get('country'),key=countryKey(requested);
 if(requested&&key)return countryProfile(key);

 const ge=geoEntities(),groups=geoGroups(),zone=P.get('zone'),region=P.get('region'),counts=archiveCounts(),profiles=ar(D.world_coverage?.profiles),analysis=analysisEntries(),regions=ar(D.public_scope?.regions),countries=Object.fromEntries(profiles.map(p=>[p.iso3,{name:p.country}]));
 const entityRow=(k,e)=>'<article class="scope-country" data-country-id="'+E(k)+'" data-country-search="'+E(norm(e.name+' '+k))+'"><div><a class="country-name" href="'+E(countryHref(k))+'">'+E(e.name)+'</a></div><div class="scope-links">'+(entities()[k]?'<button class="context-link" data-entity="'+E(k)+'">Правен профил →</button>':'')+(ge[k]?arrowLink('live.html?entity='+encodeURIComponent(k),'Наблюдение'):'')+arrowLink('catalogue.html?entity='+encodeURIComponent(k),'Документи')+arrowLink('analyses.html?entity='+encodeURIComponent(k),'Анализи')+'</div></article>';
 const cards=(entries)=>'<div class="scope-country-list">'+entries.sort((a,b)=>a[1].name.localeCompare(b[1].name,'bg')).map(([k,e])=>entityRow(k,e)).join('')+'</div>';
 const zoneNav='<div class="scope-region-directory">'+groups.map(g=>'<a href="'+E(hrefZone(g))+'" '+(g===zone?'aria-current="page"':'')+'><strong>'+E(g)+'</strong><span aria-hidden="true">→</span></a>').join('')+'</div>';
 const regionNav='<div class="scope-region-directory">'+regions.map(r=>'<a href="index.html?view=zones&region='+encodeURIComponent(r.id)+'" '+(r.id===region?'aria-current="page"':'')+'><strong>'+E(r.title)+'</strong><span aria-hidden="true">→</span></a>').join('')+'</div>';
 const chosen=regions.find(r=>r.id===region);
 const selection=zone?'<section class="scope-block"><div class="scope-section-heading"><h2>'+E(zone)+'</h2></div>'+cards(Object.entries(ge).filter(([k,e])=>e.group===zone))+'</section>':chosen?'<section class="scope-block"><div class="scope-section-heading"><h2>'+E(chosen.title)+'</h2></div>'+cards(ar(chosen.members).filter(k=>countries[k]).map(k=>[k,ge[k]||countries[k]]))+'</section>':'<section class="scope-block"><div class="scope-section-heading"><h2>Профили по приоритетни зони</h2></div>'+groups.map(g=>'<details class="panel scope-world"><summary>'+E(g)+'</summary>'+cards(Object.entries(ge).filter(([k,e])=>e.group===g))+'</details>').join('')+'</section><section class="scope-block"><div class="scope-section-heading"><h2>Световен регистър</h2></div>'+regions.map(r=>'<details class="panel scope-world"><summary>'+E(r.title)+'</summary>'+cards(ar(r.members).filter(k=>countries[k]).map(k=>[k,ge[k]||countries[k]]))+'</details>').join('')+'</section>';
 return title('','Международна среда','Държави и организации по приоритетни зони и световни региони.')+(!zone&&!region?votingComparison()+(externalMetrics().some(m=>m.groups.includes('international'))?'<div class="external-grid">'+externalMetrics().filter(m=>m.groups.includes('international')).map(m=>externalCard(m)).join('')+'</div>':''):'')+
 '<div class="scope-filter"><strong>Обхват</strong>'+arrowLink('index.html?view=zones','Всички зони')+'</div><p class="muted">Изберете регион, държава или международна организация.</p>'+
 '<section class="panel scope-region-panel"><h2>Приоритетни зони и организации</h2>'+zoneNav+'</section><section class="panel scope-region-panel"><h2>Световни региони</h2>'+regionNav+'</section>'+
 '<label class="scope-search">Търсене на държава или организация <input id="scopeCountrySearch" type="search" value="'+E(P.get('country')||'')+'" placeholder="Например България, Китай, Грузия"></label><p class="muted" id="countrySearchStatus" aria-live="polite" hidden></p>'+selection;
}
function keyfindingsPage() { return title('','Ключови изводи','Конкретни оценки за очаквани развития и значението им за България.')+statusStrip()+visualOverview('briefs',mons())+'<div class="viz-risk-list">'+(mons().map(compactRisk).join('')||empty('Няма публикувани оценки.'))+'</div>'; }
function developmentsPage() {
 const activeIds=new Set(mons().map(m=>m.id)),tl=ar(A().timeline).filter(t=>activeIds.has(t.monitor));
 return `${title('','Последни развития','Събития със значение за България и региона.')}${statusStrip()}<section class="panel"><ol class="obs-feed">${tl.map(t=>`<li><span>${fmt(t.date)}</span><div><button class="quiet obs-feed-mon" data-mon="${E(t.monitor)}">${E(mon(t.monitor)?.short || t.monitor_title)}</button><p>${E(t.text)}</p></div></li>`).join('')}</ol>${tl.length?'':empty('Няма публикувани развития.')}</section>`;
}
function riskmatrixPage() {
 const rows=analyticalSelection(),b=Number(P.get('band')),i=Number(P.get('impact')),selected=b>=1&&b<=5&&i>=1&&i<=5,filtered=selected?rows.filter(m=>m.band===b&&m.impact===i):rows;
 return title('','Матрица на риска','Вероятност за конкретно развитие и въздействие върху България.')+statusStrip()+analyticalFilters('riskmatrix')+visualOverview('risk',rows)+(selected?'<div class="scope-filter"><strong>Избрана клетка: вероятност '+b+'/5 · въздействие '+i+'/5</strong><span>'+filtered.length+' риска</span>'+(P.get('focus')?frontLink('riskmatrix','Цялата матрица за избрания обхват',P.get('focus')):visualLink('riskmatrix','Цялата матрица'))+'</div>':'')+'<section class="panel">'+matrix(null,null,filtered)+'</section>'+visualLink('risk','Всички оценки');
}
function resourceTile(route,heading,description,ico) { return `<button class="editorial-resource" data-go="${route}"><span class="editorial-resource-icon">${icon(ico)}</span><span><strong>${E(heading)}</strong><small>${E(description)}</small></span><span aria-hidden="true">›</span></button>`; }
function resourcesPage() {
 return `${title('','Ресурси','Официални източници, международноправна практика и информация за държавите.')}${!LAB?empiricalScale():''}<div class="editorial-resources">${resourceTile('treaties','Международно право','Договори, участие на държавите и международноправна практика.','scale')}${resourceTile('zones','Държави и организации','Профили, позиции и свързани документи.','globe')}${resourceTile('documents','Официални документи','Документи, научни изследвания и библиографски сведения.','doc')}<a class="editorial-resource" href="live.html"><span class="editorial-resource-icon">${icon('radar')}</span><span><strong>Текущо наблюдение</strong><small>Последни открити публикации и документи.</small></span><span aria-hidden="true">›</span></a></div>`;
}

function fallbackOverview() {
 return `${title('','Светът през перспективата на България','')}<p role="status">Художествената панорама временно не може да се зареди. Аналитичните инструменти са достъпни.</p><div class="approved-fallback-tools">${renderTools.concat(renderBottom).map(a=>approvedButton(a,'approved-tool')).join('')}</div>`;
}

/* ---------- Риск монитор ---------- */
function riskPage() {
  const rows = analyticalSelection();
  return `${title('Наблюдение', 'Наблюдение на рисковете', 'Пълният регистър на наблюдаваните рискове за България, Европа и международната среда. Приоритетните оценки остават отделен филтър.')}${statusStrip()}
  
  ${analyticalFilters('risk')}${visualOverview('risk',rows)}
  <section class="panel risk-matrix-panel"><h2>Матрица на риска</h2>${matrix(null,null,rows)}</section>
  <details class="panel risk-table-detail"><summary>Оценки по рискове</summary><div class="tablewrap"><table class="obs-table obs-risk"><thead><tr><th>Риск</th><th>Вероятност</th><th>Въздействие</th><th>Тенденция</th><th>Увереност</th></tr></thead><tbody>${rows.map(m => `<tr><th scope="row"><button class="quiet obs-inst" data-mon="${E(m.id)}">${E(m.title)}</button><small>${E(m.area)} · ${E(m.horizon)}</small><p class="assessment-table-question">${E(m.question)}</p></th><td>${E(lterm(m.likelihood)||'Неоценена')}<small>${E(m.likelihood_range || lrange(m.likelihood))}</small></td><td>${E(m.impact_term)}</td><td>${E(TREND[m.trend]?.[1] || "Не е посочена")}</td><td>${E(m.confidence)}</td></tr>`).join('')}</tbody></table></div></details>
  <section class="scope-block"><div class="scope-section-heading"><div><h2>Аналитични оценки</h2><p>Въпрос, извод и последици за България по всяко наблюдавано развитие.</p></div></div><div class="viz-risk-list">${rows.map(compactRisk).join('')}</div></section>`;
}

function analystPackagePanel(m){
  const rows=ar(m.analyst_package_context);
  if(!rows.length)return '';
  return '<section class="panel"><h2>Аналитичен контекст за проверка</h2>'+
    '<p class="muted">Тематично свързани записи от аналитичните пакети. Не са самостоятелни доказателства, установени индикатори или основание за промяна на вероятността.</p>'+
    '<details><summary>'+rows.length+' записа за проверка</summary><ul class="obs-sig">'+
    rows.map(x=>'<li><span>'+fmt(x.date)+'</span><div><strong>'+E(x.title)+'</strong><small>'+
      E(x.record_type==='claim'?'Аналитично твърдение':'Анализ')+' · '+E(x.package)+'</small>'+
      (x.source_url?' '+ext(x.source_url,'Към първоначалния източник'):'')+
      '</div></li>').join('')+'</ul></details></section>';
}
function monitorPage(id) {
  const m = mon(id); if (!m) return empty('Мониторът не е намерен.');
  const src = sid => m.sources.find(x => x.id === sid);
  return `${title(m.area + ' · ' + m.horizon, m.title, m.question)}${statusStrip()}${!LAB?'<div class="viz-overview instrument-grid">'+(spectrum([m])?vizPanel('Профил на риска',spectrum([m])):'')+(directionBoard([m])?vizPanel('Посока на риска',directionBoard([m])):'')+'</div>'+externalSection([m],'briefs'):''}<div class="scope-detail-nav">${[['detail-assessment','Оценка'],['detail-evidence','Факти и индикатори'],['detail-scenarios','Сценарии'],['detail-effects','Последици и право'],['detail-sources','Източници']].map(([id,t])=>btn('data-jump="'+id+'"',t)).join('')}</div>
  <section class="panel public-feature obs-judgment" id="detail-assessment">${probabilityScale(m)}<div class="eyebrow">Ключов извод</div><p class="obs-judg">${E(m.judgment)}</p>
   ${assessmentContext(m,true)}${m.kind==='national'?'<p class="scope-meta">'+E(m.assessment_basis)+'</p><p class="scope-meta">Въздействие при настъпване: '+E(m.impact_basis)+'</p>'+forecastDetail(m):''}
   <div class="obs-chips obs-mon-actions">${m.warning ? wchip(warnLevel(m)) : ''}${btn(`data-print="${E(m.id)}"`, 'Аналитична оценка за печат')}${link(`data-go="intel" data-wselgo="${E(m.id)}"`, 'Индикатори и предупреждение →')}</div></section>
  <div class="public-hero obs-hero2" id="detail-evidence">
   <section class="panel"><h2>Установени факти и събития</h2><ol class="obs-feed">${ar(m.facts).slice().sort((a, b) => String(b.date).localeCompare(String(a.date))).map(f => `<li><span>${fmt(f.date)}</span><div><p>${E(f.text)}</p><small>${gchip(f.grade)} ${(f.sources || [f.source]).map(id => ext(src(id)?.url, src(id)?.title || 'Източник')).join(' · ')}</small></div></li>`).join('')}</ol></section>
   <section class="panel"><h2>Индикатори</h2><ul class="obs-ind">${ar(m.indicators).map((i, n) => `<li class="${E(indStatus(m, n))}"><div><strong>${E(i.text)}</strong><div class="indicator-meta">${indicatorState(indStatus(m,n))}<small>${E(DIRT[i.direction] || '')}</small></div>${i.note ? `<p class="indicator-note">${E(i.note)}</p>` : ''}</div></li>`).join('')}</ul>
    <h3>Определящи фактори</h3><ul>${ar(m.drivers).map(t => `<li>${E(t)}</li>`).join('')}</ul></section>
  </div>
  <section class="panel" id="detail-scenarios"><h2>Сценарии</h2>${!LAB?scenarioTree(m):''}<details class="instrument-detail"><summary>Подробни сценарии</summary><div class="obs-scen">${ar(m.scenarios).map(sc => `<article><div class="obs-scen-h"><strong>${E(sc.name)}</strong><span class="assessment-scenario">${sc.likelihood==null?'Условен сценарий':`Вероятност: ${E(scenarioProbability(sc))}`}</span></div><p>${E(sc.text)}</p></article>`).join('')}</div></details></section>
  <div class="public-hero public-country-data" id="detail-effects">
   <section class="panel"><h2>Последици за Република България</h2><p>${E(m.implications)}</p>${ar(m.options).length ? `<h3>Възможни действия</h3><ul>${m.options.map(t => `<li>${E(t)}</li>`).join('')}</ul>` : ''}</section>
   <section class="panel"><h2>Международноправно измерение</h2><p>${E(m.law?.text)}</p><ul class="obs-provisions">${ar(m.law?.provisions).map(t => `<li>${E(t)}</li>`).join('')}</ul></section>
  ${recsHtml(m)}
  </div>
  ${LAB && WS.reports.some(r => r.monitor === m.id) ? `<section class="panel"><h2>Собствени наблюдения</h2><p class="muted">Пазят се само в този браузър.</p><ol class="obs-feed">${WS.reports.filter(r => r.monitor === m.id).map(r => reportItem(r, false)).join('')}</ol></section>` : ''}
  <section class="panel"><h2>Последни публикации</h2><p class="muted">Публикации, относими към развитието. Те не установяват сами по себе си промяна в оценката.</p>${ar(m.signals).length ? `<ul class="obs-sig">${m.signals.map(g => `<li><span>${fmt(g.date)}</span>${ext(g.url, g.title)}</li>`).join('')}</ul>` : empty('Няма публикувани относими материали.')}</section>
  ${ar(m.entities).length ? `<div class="row public-row">${m.entities.map(k => link(`data-entity="${E(k)}"`, name(k) + ' →')).join('')}</div>` : ''}
  ${analystPackagePanel(m)}
  <section class="panel" id="detail-sources"><h2>Източници</h2><ul class="obs-srcs">${ar(m.sources).map(x => `<li>${gchip(x.grade)} ${ext(x.url, x.title)} <span>${E(x.grade_label || '')}</span></li>`).join('')}</ul></section>`;
}


/* ---------- Разузнавателен модул: предупреждение, хипотези, донесения ---------- */
const IN = () => obj(D.intel);
const WS_KEY = 'strataWorkspaceV1';
let WS = {v: 1, indicators: {}, reports: [], ach: {}}, wsOk = true, wsMsg = '', wsAsk = false, intelTab = 'warn', warnSel = null, achId = null;
function wsLoad() { try { const x = JSON.parse(localStorage.getItem(WS_KEY) || 'null'); if (x && x.v === 1) WS = {v: 1, indicators: obj(x.indicators), reports: ar(x.reports), ach: obj(x.ach)}; } catch { wsOk = false; } }
function wsSave() { try { localStorage.setItem(WS_KEY, JSON.stringify(WS)); wsOk = true; } catch { wsOk = false; } }
const RL = c => ar(IN().reliability).find(x => x.code === c)?.term || '';
const CR = c => ar(IN().credibility).find(x => x.code === c)?.term || '';
const gchip = g => g ? `<span class="obs-grade g${E(g[0])}" title="${E('Надеждност: ' + RL(g[0]) + '; достоверност: ' + CR(g.slice(1)))}">${E(g)}</span>` : '';
const WL = l => ar(IN().warning_levels).find(x => x.level === l)?.term || 'Нивото не е оценено';
const wchip = l => `<span class="obs-wl w${l}">${E(WL(l))}</span>`;
const fmtN = n => n.toFixed(1).replace('.', ',');
const today = () => { const d = new Date(); return new Date(d - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10); };
const relOpts = s => ar(IN().reliability).map(x => `<option value="${x.code}" ${x.code === s ? 'selected' : ''}>${x.code}: ${E(x.term)}</option>`).join('');
const credOpts = s => ar(IN().credibility).map(x => `<option value="${x.code}" ${x.code === s ? 'selected' : ''}>${x.code}: ${E(x.term)}</option>`).join('');
const EFF = {up: '↑ повишава риска', down: '↓ понижава риска', none: 'без ясно значение'};
const DIRT = {up: 'При установяване повишава риска', down: 'При установяване понижава риска', watch: 'За проследяване'};
const indStatus = (m, i) => (LAB && WS.indicators[m.id + ':' + i]) || m.indicators[i].status;
function warnLevel(m, over = {}) {
  if(m.kind==='national')return m.warning?.level??null;
  const v = {observed: 1, partial: .5, not_observed: 0}, up = [], down = [];
  m.indicators.forEach((x, i) => { const s = v[over[i] ?? indStatus(m, i)]; if (x.direction === 'up') up.push(s); else if (x.direction === 'down') down.push(s); });
  const avg = a => a.length ? a.reduce((p, q) => p + q, 0) / a.length : 0, sc = m.band * m.impact;
  let l = sc >= 12 ? 3 : sc >= 6 ? 2 : 1; if (avg(up) >= .5) l++; if (avg(down) >= .75) l--; return Math.max(1, Math.min(4, l));
}
function triggers(m) { if(m.kind==='national')return []; const now = warnLevel(m); return m.indicators.map((x, i) => ({x, i, l: warnLevel(m, {[i]: 'observed'})})).filter(t => indStatus(m, t.i) !== 'observed' && t.l !== now); }
function nationalLevel() { return scoredMons().map(m => ({m, l: warnLevel(m)})).sort((a, b) => b.l - a.l || b.m.score - a.m.score)[0]; }
function warnBanner(compact) {
  const n = nationalLevel(); if (!n || !IN().warning_levels) return '';
  return `<section class="panel obs-national w${n.l} ${compact ? 'compact' : ''}"><div><div class="eyebrow">Ниво на предупреждение за Република България</div><h2 class="obs-h2">${E(WL(n.l))}</h2><p>Определя се от най-високото ниво сред наблюдаваните рискове: <button class="quiet obs-inst" data-mon="${E(n.m.id)}">${E(n.m.title)}</button>.</p></div><div class="obs-wscale">${[1, 2, 3, 4].map(l => `<span class="w${l} ${l === n.l ? 'on' : ''}">${E(WL(l))}</span>`).join('')}${compact ? link('data-go="intel"', 'Ранно предупреждение →') : ''}</div></section>`;
}
function intelPage() {
  if (!LAB) {
 const n=nationalLevel(),rows=analyticalSelection().map(m=>({m,l:warnLevel(m)})).sort((a,b)=>(b.l??-1)-(a.l??-1)||(b.m.score||0)-(a.m.score||0)),sel=rows.find(x=>x.m.id===warnSel)?.m||rows[0]?.m;
 return title('','Ранно предупреждение','Наблюдавани сигнали, условия за промяна и значение за България.')+statusStrip()+
 '<div class="scope-module-note"><strong>Как да се използва?</strong><p>Изберете развитие, за да видите кои индикатори са установени и какво би променило предупреждението. Нивата се отнасят до отделните рискове.</p>'+btn('data-print="bulletin"','Бюлетин за печат')+'</div>'+
 analyticalFilters('intel')+visualOverview('intel',rows.map(x=>x.m))+'<div class="scope-warning-workspace"><section class="panel scope-warning-list"><h2>Наблюдавани развития</h2>'+rows.map(({m,l})=>'<button class="scope-warning-choice '+(sel?.id===m.id?'selected':'')+'" data-wsel="'+E(m.id)+'" aria-pressed="'+(sel?.id===m.id)+'"><span class="scope-warning-rail w'+l+'"></span><span><strong>'+E(m.title)+'</strong><small>'+E(m.horizon)+' · '+assessmentDates(m)+' · '+E(WL(l))+(m.warning?.basis==='baseline_only'?' · изходно ниво':'')+'</small></span><span aria-hidden="true">→</span></button>').join('')+'</section><div class="scope-warning-detail">'+(sel?'<section class="panel"><span class="scope-meta">'+E(sel.area)+'</span><h2>'+E(sel.title)+'</h2><p class="scope-question">'+E(sel.question)+'</p><p class="scope-meaning"><strong>Значение за България</strong> '+E(sel.implications)+'</p>'+reviewActivity(sel)+'<h3>Какво би променило предупреждението?</h3>'+(sel.kind==='national'?'<p>'+E(sel.warning?'Изходно ниво от експертната оценка; няма проверени посочни тригери.':'Нивото остава неопределено до проверка на вероятността и индикаторите.')+'</p>':triggers(sel).map(t=>'<p class="scope-trigger">'+E(t.x.text)+' → '+E(WL(t.l))+'</p>').join('')||'<p>Няма отделен индикатор, който самостоятелно да промени нивото при текущите оценки.</p>')+'</section>'+indEditor(sel):empty('Няма оценки.'))+'</div></div>'+
 '<details class="panel scope-disclosure"><summary>Конкуриращи се хипотези и доказателства</summary>'+publicHypotheses()+'</details>';
 }
  const tabs = [['warn', 'Предупреждения'], ['ach', 'Конкуриращи се хипотези'], ['reports', 'Собствени наблюдения']];
  const body = intelTab === 'ach' ? achView() : intelTab === 'reports' ? reportsView() : warnView();
  return `${title('Разузнавателен анализ', 'Ранно предупреждение', 'Индикатори и нива на предупреждение, анализ на конкуриращи се хипотези и собствени донесения на аналитика. Работи и без връзка с интернет; данните на аналитика не напускат компютъра.')}${statusStrip()}
  <div class="obs-toolbar"><div class="obs-areas">${tabs.map(([k, t]) => btn(`data-intel="${k}"`, t, intelTab === k ? 'active' : '')).join('')}</div><details class="editorial-utilities"><summary>Допълнителни действия</summary><div class="obs-tools-r">${btn('data-print="bulletin"', 'Бюлетин за печат')}${btn('data-wsexport="1"', 'Изтегляне на наблюдения')}<label class="obs-file">Зареждане на наблюдения<input type="file" accept="application/json,.json" id="wsImport"></label></div></details></div>
  ${wsMsg ? `<p class="obs-note-box">${E(wsMsg)}</p>` : ''}${wsOk ? '' : '<p class="obs-note-box">Браузърът не позволява локален запис. Промените важат до затваряне на страницата; използвайте „Изнасяне“.</p>'}${body}`;
}
function warnView() {
  const n = nationalLevel(), sel = mon(warnSel) || n?.m;
  const rows = mons().map(m => ({m, l: warnLevel(m)})).sort((a, b) => b.l - a.l || b.m.score - a.m.score);
  return `${warnBanner(false)}<section class="panel"><div class="tablewrap"><table class="obs-table obs-warn"><thead><tr><th>Риск</th><th>Ниво</th><th>Индикатори</th><th>Условия за промяна</th></tr></thead><tbody>${rows.map(({m, l}) => { const tr = triggers(m), own = LAB ? WS.reports.filter(r => r.monitor === m.id).length : 0;
    return `<tr class="${sel?.id === m.id ? 'sel' : ''}"><th scope="row"><button class="quiet obs-inst" data-wsel="${E(m.id)}">${E(m.title)}</button><small>Вероятност: ${E(m.likelihood_term)} · въздействие върху България: ${E(m.impact_term)}${own ? ` · собствени донесения: ${own}` : ''}</small></th><td>${wchip(l)}${LAB && l !== m.warning?.level ? '<small>локално променено</small>' : ''}</td><td><div class="indicator-summary">${['observed','partial','not_observed'].map(k=>`<div>${indicatorState(k)} <strong>${m.indicators.filter((x,i)=>indStatus(m,i)===k).length}</strong></div>`).join('')}</div></td><td>${tr.length ? `Установяването на „${E(tr[0].x.text)}“ би ${tr[0].l > l ? 'повишило' : 'понижило'} нивото до „${E(WL(tr[0].l))}“.` : '<span class="muted">Промяна в отделен индикатор не е достатъчна, за да се измени нивото.</span>'}</td></tr>`; }).join('')}</tbody></table></div><p class="obs-provenance">${E(IN().warning_rule)}</p></section>${sel ? indEditor(sel) : ''}`;
}
function indEditor(m) {
  if (!LAB) return `<section class="panel" id="indEditor"><div class="heading"><h2>Индикатори: ${E(m.title)}</h2>${link(`data-mon="${E(m.id)}"`, 'Пълна оценка →')}</div>${indicatorFlow(m)}<ul class="obs-ind">${m.indicators.map(x=>`<li><div><strong>${E(x.text)}</strong><div class="indicator-meta">${indicatorState(x.status)}<small>${E(DIRT[x.direction] || '')}</small></div>${x.note?`<p class="indicator-note">${E(x.note)}</p>`:''}</div></li>`).join('')}</ul></section>`;
  const local = Object.keys(WS.indicators).some(k => k.startsWith(m.id + ':'));
  return `<section class="panel" id="indEditor"><div class="heading"><div><h2>Индикатори: ${E(m.title)}</h2><p class="muted">Отбележете ново наблюдение. Нивото се преизчислява веднага; промените се пазят само в този браузър.</p></div><div class="obs-tools-r">${btn(`data-print="${E(m.id)}"`, 'Аналитична оценка за печат')}${link(`data-mon="${E(m.id)}"`, 'Към оценката →')}</div></div>
  <ul class="obs-indedit">${m.indicators.map((x, i) => { const k = m.id + ':' + i, cur = indStatus(m, i); return `<li><div><strong>${E(x.text)}</strong><small>${E(DIRT[x.direction] || '')}${x.note ? ' · ' + E(x.note) : ''}</small></div><select data-ind="${E(k)}" aria-label="Състояние на индикатора">${Object.entries(IND).map(([s, [g, t]]) => `<option value="${s}" ${s === cur ? 'selected' : ''}>${t}</option>`).join('')}</select>${WS.indicators[k] ? '<span class="label neutral">локално</span>' : '<span></span>'}</li>`; }).join('')}</ul>${local ? btn(`data-indreset="${E(m.id)}"`, 'Върни изходните състояния') : ''}</section>`;
}
const RT = {N: ['0', 'неутрално'], C: ['+', 'съвместимо'], CC: ['++', 'силно съвместимо'], I: ['−', 'несъвместимо'], II: ['−−', 'силно несъвместимо']};
const RV = {CC: 2, C: 1, N: 0, I: -1, II: -2}, RW = {A: 1, B: 1, C: .8, D: .5, E: .3, F: .5};
function publicHypotheses() {
  return ar(IN().ach).map(c=>`<section class="panel"><div class="eyebrow">Конкуриращи се хипотези</div><h2>${E(c.title)}</h2><p>${E(c.question)}</p><p>${E(achConclusion(c))}</p><ul>${ar(c.hypotheses).map(h=>`<li>${E(h.text)}</li>`).join('')}</ul>${ar(c.discriminators).length?'<h3>Условия за разграничаване на хипотезите</h3><ul>'+c.discriminators.map(t=>'<li>'+E(t)+'</li>').join('')+'</ul>':''}</section>`).join('');
}
function achCases() { const base = ar(IN().ach); return [...base.map(c => WS.ach[c.id] || c), ...Object.values(WS.ach).filter(c => c.local)]; }
function achCase() { const cs = achCases(); return cs.find(c => c.id === achId) || cs[0]; }
function achEdit(c) { if (!WS.ach[c.id]) WS.ach[c.id] = JSON.parse(JSON.stringify(c)); return WS.ach[c.id]; }
const diagnostic = (c, e) => new Set(c.hypotheses.map(h => e.ratings[h.id] || 'N')).size > 1;
function achScores(c) { return Object.fromEntries(c.hypotheses.map(h => [h.id, c.evidence.reduce((a, e) => { const r = RV[e.ratings[h.id] || 'N']; return a + (r < 0 && diagnostic(c, e) ? -r * (RW[(e.grade || 'F')[0]] ?? .5) : 0); }, 0)])); }
function achConclusion(c) {
  const hs = c.hypotheses; if (hs.length < 2 || !c.evidence.length) return 'Добавете поне две хипотези и доказателства.';
  const sc = achScores(c), lab = h => 'H' + (hs.indexOf(h) + 1), s = hs.slice().sort((a, b) => sc[a.id] - sc[b.id]), best = s[0], worst = s.at(-1), ties = hs.filter(h => sc[h.id] === sc[best.id]);
  if (ties.length === hs.length) return 'Наличните доказателства не разграничават хипотезите. Нужни са доказателства, съвместими с една хипотеза и несъвместими с друга.';
  return `${ties.length > 1 ? `Наличните доказателства не разграничават ${ties.map(lab).join(' и ')} (по ${fmtN(sc[best.id])} претеглени несъвместимости).` : `Въз основа на наличните доказателства ${lab(best)} се отчита като най-добре подкрепена (${fmtN(sc[best.id])} претеглени несъвместимости).`} ${lab(worst)} се отчита като най-малко вероятна (${fmtN(sc[worst.id])}).`;
}
function achView() {
  const c = achCase(); if (!c) return empty('Няма въведен анализ.');
  const hs = c.hypotheses, sc = achScores(c), best = Math.min(...hs.map(h => sc[h.id])), nondiag = c.evidence.filter(e => !diagnostic(c, e)).length;
  return `<div class="obs-areas">${achCases().map(x => btn(`data-ach="${E(x.id)}"`, x.title, x.id === c.id ? 'active' : '')).join('')}${btn('data-achnew="1"', '+ Нов анализ')}</div>
  <section class="panel public-feature obs-judgment"><div class="eyebrow">Анализ на конкуриращи се хипотези</div>${c.local ? `<form class="obs-form obs-inline" data-form="achtitle"><input name="title" value="${E(c.title)}" aria-label="Заглавие"><input name="question" value="${E(c.question || '')}" placeholder="Аналитичен въпрос" aria-label="Въпрос"><button type="submit">Запази</button></form>` : `<h2 class="obs-h2">${E(c.title)}</h2><p>${E(c.question || '')}</p>`}
   <p class="obs-note-box"><strong>${E(achConclusion(c))}</strong>${nondiag ? ` ${nondiag === 1 ? 'Едно доказателство не е диагностично' : nondiag + ' доказателства не са диагностични'} (еднакво съвместимо с всички хипотези) и не влияе на резултата.` : ''}</p></section>
  <section class="panel"><p class="muted">Щракнете върху клетка, за да смените оценката: 0 неутрално, + съвместимо, ++ силно съвместимо, − несъвместимо, −− силно несъвместимо. Решаващи са несъвместимостите, претеглени с надеждността на източника.</p>
  <div class="tablewrap"><table class="obs-table obs-ach"><thead><tr><th>Доказателство</th>${hs.map((h, i) => `<th>H${i + 1}<small>${E(h.text)}</small>${h.local ? `<button class="quiet" data-hypdel="${E(h.id)}" aria-label="Премахни хипотезата">×</button>` : ''}</th>`).join('')}</tr></thead>
  <tbody>${c.evidence.map(e => `<tr class="${diagnostic(c, e) ? '' : 'nondiag'}"><th scope="row">${gchip(e.grade)} ${E(e.text)}<small>${e.date ? fmt(e.date) + ' · ' : ''}${e.url ? ext(e.url, e.source) : E(e.source || '')}${e.local ? ` · <button class="quiet" data-achdel="${E(e.id)}">Премахни</button>` : ''}</small></th>${hs.map(h => { const r = e.ratings[h.id] || 'N'; return `<td><button class="obs-r r${r}" data-rate="${E(e.id)}|${E(h.id)}" title="${E(RT[r][1])}" aria-label="${E(RT[r][1])}">${RT[r][0]}</button></td>`; }).join('')}</tr>`).join('')}</tbody>
  <tfoot><tr><th>Претеглени несъвместимости</th>${hs.map(h => `<td class="${sc[h.id] === best ? 'best' : ''}">${fmtN(sc[h.id])}</td>`).join('')}</tr></tfoot></table></div>
  <div class="public-hero obs-hero2"><form class="obs-form" data-form="achev"><h3>Ново доказателство</h3><textarea name="text" required rows="2" placeholder="Факт или донесение"></textarea><input name="source" placeholder="Източник"><div class="obs-form-row"><select name="rel" aria-label="Надеждност">${relOpts('B')}</select><select name="cred" aria-label="Достоверност">${credOpts('2')}</select></div><button type="submit">Добави доказателство</button></form>
  <form class="obs-form" data-form="achhyp"><h3>Нова хипотеза</h3><textarea name="text" required rows="2" placeholder="Алтернативно обяснение или развитие"></textarea><button type="submit">Добави хипотеза</button></form></div>
  ${ar(c.discriminators).length ? `<h3>Какво би разграничило хипотезите</h3><ul>${c.discriminators.map(t => `<li>${E(t)}</li>`).join('')}</ul>` : ''}
  <div class="row">${WS.ach[c.id] && !c.local ? btn(`data-achreset="${E(c.id)}"`, 'Върни изходния анализ') : ''}${c.local ? btn(`data-achremove="${E(c.id)}"`, 'Изтрий анализа') : ''}</div><p class="obs-provenance">${E(c.provenance || 'Собствен анализ на аналитика; пази се само в този браузър.')}</p></section>`;
}
const reportItem = (r, del) => `<li><span>${fmt(r.date)}</span><div><p>${gchip(r.grade)} ${E(r.text)}</p><small>${E(mon(r.monitor)?.short || r.monitor)} · ${E(r.source || 'без посочен източник')} · ${E(EFF[r.effect] || '')}${del ? ` · <button class="quiet" data-repdel="${E(r.id)}">Изтрий</button>` : ''}</small></div></li>`;
function reportsView() {
  const rs = WS.reports.slice().sort((a, b) => String(b.date).localeCompare(String(a.date))), ni = Object.keys(WS.indicators).length;
  return `<div class="public-hero obs-hero2"><form class="panel obs-form" data-form="report"><h2>Ново донесение</h2>
   <div class="obs-form-row"><label>Дата<input type="date" name="date" required value="${today()}"></label><label>Монитор<select name="monitor">${mons().map(m => `<option value="${E(m.id)}" ${m.id === warnSel ? 'selected' : ''}>${E(m.short)}</option>`).join('')}</select></label></div>
   <label>Съдържание<textarea name="text" rows="4" required></textarea></label><label>Източник<input name="source" placeholder="Вид и обозначение на източника"></label>
   <div class="obs-form-row"><label>Надеждност<select name="rel">${relOpts('B')}</select></label><label>Достоверност<select name="cred">${credOpts('2')}</select></label></div>
   <label>Значение за риска<select name="effect"><option value="up">повишава риска</option><option value="none" selected>без ясно значение</option><option value="down">понижава риска</option></select></label><button type="submit">Запиши донесението</button></form>
  <section class="panel"><h2>Сигурност на данните</h2><p>Донесенията, промените на индикаторите и собствените анализи на конкуриращи се хипотези се записват само в този браузър на този компютър. STRATA не изпраща данни и работи без връзка с интернет, включително в изолирана мрежа.</p><p class="muted">За архив и пренос към друго работно място използвайте „Изнасяне“ (файл JSON) и „Внасяне“. Отпечатаната оценка с донесения носи маркировка, която аналитикът определя.</p>
   <p>Донесения: <strong>${rs.length}</strong> · локални промени на индикатори: <strong>${ni}</strong> · собствени анализи: <strong>${Object.keys(WS.ach).length}</strong></p>${rs.length || ni || Object.keys(WS.ach).length ? (wsAsk ? btn('data-wsclear="2"', 'Потвърдете изчистването', 'danger') : btn('data-wsclear="1"', 'Изчисти работното място')) : ''}</section></div>
  <section class="panel"><h2>Донесения</h2>${rs.length ? `<ol class="obs-feed">${rs.map(r => reportItem(r, true)).join('')}</ol>` : empty('Няма записани донесения.')}</section>`;
}
const MARK = own => own ? 'СЪДЪРЖА СОБСТВЕНИ ДОНЕСЕНИЯ · МАРКИРОВКАТА СЕ ОПРЕДЕЛЯ ОТ АНАЛИТИКА' : 'НЕКЛАСИФИЦИРАНА ИНФОРМАЦИЯ · ОТКРИТИ ИЗТОЧНИЦИ';
function productHTML(m) {
  const own = LAB ? WS.reports.filter(r => r.monitor === m.id) : [], l = warnLevel(m), no = `STRATA-${m.id.toUpperCase()}-${today().replaceAll('-', '')}`;
  return `<div class="pr-mark">${MARK(own.length)}</div><div class="pr-head"><span>STRATA BULGARICA · аналитична оценка</span><span>№ ${E(no)} · ${fmt(today())}</span></div>
  <h1>${E(m.title)}</h1><p class="pr-q">${E(m.question)}</p><h2>Основен извод</h2><p class="pr-bluf">${E(m.judgment)}</p>
  <table class="pr-kv"><tr><th>Вероятност</th><td>${E(m.likelihood_term)} ${m.likelihood_range?'('+E(m.likelihood_range)+')':''}</td><th>Въздействие</th><td>${E(m.impact_term)}</td></tr><tr><th>Увереност в оценката</th><td>${E(m.confidence)}</td><th>Ниво на предупреждение</th><td>${E(WL(l))}</td></tr><tr><th>Хоризонт</th><td>${E(m.horizon)}</td><th>Оценка към</th><td>${fmt(m.updated)}</td></tr></table>
  <h2>Ключови факти</h2><ol>${ar(m.facts).slice().sort((a, b) => String(b.date).localeCompare(String(a.date))).map(f => `<li>${fmt(f.date)} [${E(f.grade)}] ${E(f.text)}</li>`).join('')}</ol>
  ${own.length ? `<h2>Собствени наблюдения</h2><ol>${own.map(r => `<li>${fmt(r.date)} [${E(r.grade)}] ${E(r.text)} (${E(r.source || 'без посочен източник')}; ${E(EFF[r.effect])})</li>`).join('')}</ol>` : ''}
  <h2>Индикатори</h2><ul>${m.indicators.map((x, i) => `<li>${E(x.text)}: ${E(IND[indStatus(m, i)]?.[1]||'Няма оценка')} (${E(DIRT[x.direction] || '')})</li>`).join('')}</ul>
  <h2>Сценарии</h2><ul>${ar(m.scenarios).map(s => `<li><strong>${E(s.name)}</strong> (${E(lterm(s.likelihood))}). ${E(s.text)}</li>`).join('')}</ul>
  <h2>Последици за Република България</h2><p>${E(m.implications)}</p>${ar(m.options).length ? `<h3>Възможни действия</h3><ul>${m.options.map(t => `<li>${E(t)}</li>`).join('')}</ul>` : ''}
  <h2>Международноправно измерение</h2><p>${E(m.law?.text)}</p><ul>${ar(m.law?.provisions).map(t => `<li>${E(t)}</li>`).join('')}</ul>${recsHtml(m, true)}
  <h2>Източници</h2><ol class="pr-src">${ar(m.sources).map(s => `<li>[${E(s.grade)}] ${E(s.title)} · ${E(s.url)}</li>`).join('')}</ol>
  <p class="pr-note">Оценка на източниците: надеждност от A до F, достоверност от 1 до 6. ${E(A().provenance)}</p><div class="pr-mark">${MARK(own.length)}</div>`;
}
function bulletinHTML() {
  const n = nationalLevel(), rows = mons().map(m => ({m, l: warnLevel(m)})).sort((a, b) => b.l - a.l || b.m.score - a.m.score), own = LAB ? WS.reports.length : 0;
  return `<div class="pr-mark">${MARK(own)}</div><div class="pr-head"><span>STRATA BULGARICA · бюлетин за ранно предупреждение</span><span>${fmt(today())}</span></div>
  <h1>Най-високо ниво сред оценените рискове: ${E(WL(n.l))}</h1><p class="pr-q">Определящ риск: ${E(n.m.title)}.</p>
  <table class="pr-tab"><thead><tr><th>Риск</th><th>Ниво</th><th>Вероятност</th><th>Въздействие</th><th>Тенденция</th></tr></thead><tbody>${rows.map(({m, l}) => `<tr><td>${E(m.title)}</td><td>${E(WL(l))}</td><td>${E(m.likelihood_term)}</td><td>${E(m.impact_term)}</td><td>${E(TREND[m.trend]?.[1] || '')}</td></tr>`).join('')}</tbody></table>
  <h2>Основни изводи</h2>${rows.map(({m}) => `<h3>${E(m.title)}</h3><p>${E(m.judgment)}</p>`).join('')}
  <h2>Предстоящи събития и срокове</h2><ul>${ar(A().calendar).map(c => `<li>${fmt(c.date)}: ${E(c.text)}</li>`).join('')}</ul>
  <p class="pr-note">${E(IN().warning_rule)} ${E(A().provenance)}</p><div class="pr-mark">${MARK(own)}</div>`;
}
function printDoc(html) {
  let a = $('printArea'); if (!a) { a = document.createElement('div'); a.id = 'printArea'; document.body.append(a); }
  a.innerHTML = html; document.body.classList.add('printing');
  const done = () => { document.body.classList.remove('printing'); window.removeEventListener('afterprint', done); }; window.addEventListener('afterprint', done);
  setTimeout(() => window.print(), 30);
}
function wsExport() {
  const blob = new Blob([JSON.stringify({...WS, exported: new Date().toISOString(), app: 'STRATA'}, null, 1)], {type: 'application/json'});
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = `STRATA_rabotno_myasto_${today()}.json`; document.body.append(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 500);
}
function wsImport(file) {
  const r = new FileReader();
  r.onload = () => { try { const x = JSON.parse(r.result); if (x.v !== 1 || !Array.isArray(x.reports) || typeof x.indicators !== 'object') throw 0;
    const ids = new Set(WS.reports.map(q => q.id)); WS.reports.push(...x.reports.filter(q => q && q.id && !ids.has(q.id))); Object.assign(WS.indicators, obj(x.indicators)); Object.assign(WS.ach, obj(x.ach)); wsSave(); wsMsg = `Внесени: ${x.reports.length} донесения, ${Object.keys(obj(x.indicators)).length} промени на индикатори, ${Object.keys(obj(x.ach)).length} анализа.`; }
    catch { wsMsg = 'Файлът не е изнесено работно място на STRATA BULGARICA.'; } render(); };
  r.readAsText(file);
}
function intelClick(d) {
  const y = window.scrollY, keep = () => { render(); window.scrollTo(0, y); };
  if (d.intel) { intelTab = d.intel; wsMsg = ''; render(); }
  else if (d.wsel) { warnSel = d.wsel; if(publicNavigation()&&page==='intel'){P.set('selection',warnSel);savePublicRoute('replaceState');}render(); if(window.innerWidth<900)$('indEditor')?.scrollIntoView({block: 'start'}); }
  else if (d.print) printDoc(d.print === 'bulletin' ? bulletinHTML() : productHTML(mon(d.print)));
  else if (d.wsexport) wsExport();
  else if (d.indreset) { Object.keys(WS.indicators).filter(k => k.startsWith(d.indreset + ':')).forEach(k => delete WS.indicators[k]); wsSave(); keep(); }
  else if (d.ach) { achId = d.ach; render(); }
  else if (d.achnew) { const id = 'own-' + Date.now(); WS.ach[id] = {id, local: true, title: 'Собствен анализ от ' + fmt(today()), question: '', hypotheses: [{id: 'h1', text: 'Първа хипотеза', local: true}, {id: 'h2', text: 'Втора хипотеза', local: true}], evidence: [], discriminators: []}; achId = id; wsSave(); render(); }
  else if (d.rate) { const [eid, hid] = d.rate.split('|'), c = achEdit(achCase()), e = c.evidence.find(x => x.id === eid), order = ['N', 'C', 'CC', 'I', 'II']; e.ratings[hid] = order[(order.indexOf(e.ratings[hid] || 'N') + 1) % order.length]; wsSave(); keep(); }
  else if (d.achdel) { const c = achEdit(achCase()); c.evidence = c.evidence.filter(x => x.id !== d.achdel); wsSave(); keep(); }
  else if (d.hypdel) { const c = achEdit(achCase()); c.hypotheses = c.hypotheses.filter(x => x.id !== d.hypdel); wsSave(); keep(); }
  else if (d.achreset) { delete WS.ach[d.achreset]; wsSave(); keep(); }
  else if (d.achremove) { delete WS.ach[d.achremove]; achId = null; wsSave(); render(); }
  else if (d.repdel) { WS.reports = WS.reports.filter(r => r.id !== d.repdel); wsSave(); keep(); }
  else if (d.wsclear === '1') { wsAsk = true; keep(); }
  else if (d.wsclear === '2') { WS = {v: 1, indicators: {}, reports: [], ach: {}}; wsAsk = false; wsSave(); wsMsg = 'Работното място е изчистено.'; keep(); }
  else return false;
  return true;
}
function intelSubmit(f) {
  const x = Object.fromEntries(new FormData(f)), y = window.scrollY, uid = p => p + Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
  if (f.dataset.form === 'report') { WS.reports.push({id: uid('r'), date: x.date, monitor: x.monitor, text: x.text.trim(), source: x.source.trim(), grade: x.rel + x.cred, effect: x.effect}); warnSel = x.monitor; wsMsg = 'Донесението е записано в този браузър.'; }
  else if (f.dataset.form === 'achev') { const c = achEdit(achCase()); c.evidence.push({id: uid('e'), local: true, text: x.text.trim(), source: x.source.trim(), date: today(), grade: x.rel + x.cred, ratings: {}}); }
  else if (f.dataset.form === 'achhyp') { const c = achEdit(achCase()); c.hypotheses.push({id: uid('h'), local: true, text: x.text.trim()}); }
  else if (f.dataset.form === 'achtitle') { const c = achEdit(achCase()); c.title = x.title.trim() || c.title; c.question = x.question.trim(); }
  else return false;
  wsSave(); render(); window.scrollTo(0, y); return true;
}

/* ---------- Решения и сценарии ---------- */
const TL = () => obj(D.tools);
const crit = () => ar(TL().criteria);
function lead(d, w) { const tot = Object.values(w).reduce((a, b) => a + b, 0) || 1;
  return d.options.map(o => ({o, v: crit().reduce((a, c) => a + o.scores[c.id] * w[c.id], 0) / tot})).sort((a, b) => b.v - a.v || a.o.id.localeCompare(b.o.id)); }
function decidePage() {
  if (!LAB) return title('','Сценарии','Алтернативни развития по конкретни въпроси и възможни действия за България.')+statusStrip()+'<div class="scope-module-note"><strong>Сценарии, а не сигурни предвиждания</strong><p>Съпоставете вероятността, условията и последиците от алтернативните развития за всеки отделен въпрос.</p></div>'+analyticalFilters('decide')+visualOverview('decide',analyticalSelection())+scenarioWorkspace()+'<details class="panel scope-disclosure"><summary>Допълнителни варианти за действие</summary>'+publicScenarioOptions()+'</details>';
  const tabs = [['decisions', 'Решения за България'], ['whatif', 'Проверка на сценарии'], ['horizon', 'Хоризонт']];
  const body = toolTab === 'whatif' ? whatifView() : toolTab === 'horizon' ? horizonView() : decisionView();
  return `${title('Инструменти за анализ', 'Сценарии и възможни действия', 'Структурирана оценка на вариантите за решение, проверка „какво ако“ и хоризонт на развитията.')}${statusStrip()}
  <div class="obs-areas">${tabs.map(([k, t]) => btn(`data-tool="${k}"`, t, toolTab === k ? 'active' : '')).join('')}</div>${body}`;
}
function publicScenarioOptions() {
 return ar(TL().decisions).map(d=>`<section class="panel"><div class="eyebrow">Възможни действия</div><h2>${E(d.title)}</h2><p>${E(d.context)}</p><div class="obs-scen">${ar(d.options).map(o=>`<article><h3>${E(o.name)}</h3><p>${E(o.rationale)}</p></article>`).join('')}</div><p>${ar(d.monitors).map(id=>link(`data-mon="${E(id)}"`,mon(id)?.title||id)).join(' ')}</p></section>`).join('');
}
function decisionResult(d) {
  const r = lead(d, weights), top = r[0];
  const flips = crit().map(c => { const alt = [0, 1, 2, 3, 4, 5].map(w => ({w, t: lead(d, {...weights, [c.id]: w})[0].o})).filter(x => x.t.id !== top.o.id); return alt.length ? `При тегло ${alt.map(a => a.w).join(', ')} на „${c.name}“ води „${alt[0].t.name}“.` : ''; }).filter(Boolean);
  return `<h2>Подреждане на вариантите</h2>${r.map((x, i) => `<div class="obs-opt ${i ? '' : 'lead'}"><div class="obs-opt-h"><strong>${E(x.o.name)}</strong><span>${x.v.toFixed(2)}</span></div><span class="obs-optbar"><i style="width:${Math.round(x.v / 5 * 100)}%"></i></span></div>`).join('')}
   <p class="obs-note-box"><strong>При зададените тегла води: ${E(top.o.name)}.</strong> ${flips.length ? 'Чувствителност: ' + E(flips.join(' ')) : 'Водещият вариант остава същият при промяна на всеки отделен критерий от 0 до 5.'}</p>`;
}
function decisionView() {
  const ds = ar(TL().decisions); const d = ds.find(x => x.id === decId) || ds[0]; if (!d) return empty('Няма въведени решения.');
  if (!weights) weights = Object.fromEntries(crit().map(c => [c.id, c.weight]));
  return `<div class="obs-areas">${ds.map(x => btn(`data-dec="${E(x.id)}"`, x.short || x.title, x.id === d.id ? 'active' : '')).join('')}</div>
  <section class="panel public-feature obs-judgment"><div class="eyebrow">Решение</div><h2 class="obs-h2">${E(d.title)}</h2><p>${E(d.context)}</p><div class="obs-chips">${ar(d.monitors).map(id => link(`data-mon="${E(id)}"`, (mon(id)?.short || id) + ' →')).join('')}</div></section>
  <div class="public-hero obs-hero2">
   <section class="panel"><h2>Тегла на критериите</h2><p class="muted">Задайте колко важен е всеки критерий (от 0 до 5). Подреждането се преизчислява веднага.</p>${crit().map(c => `<label class="obs-w"><span>${E(c.name)}</span><input type="range" min="0" max="5" step="1" value="${weights[c.id]}" data-weight="${E(c.id)}"><b>${weights[c.id]}</b></label>`).join('')}${btn('data-wreset="1"', 'Начални тегла')}</section>
   <section class="panel" id="decResult">${decisionResult(d)}</section>
  </div>
  <section class="panel"><h2>Оценка по критерии</h2><div class="tablewrap"><table class="obs-table obs-dec"><thead><tr><th>Вариант</th>${crit().map(c => `<th>${E(c.name)}</th>`).join('')}</tr></thead><tbody>${d.options.map(o => `<tr><th scope="row">${E(o.name)}<small>${E(o.rationale)}</small></th>${crit().map(c => `<td><span class="obs-sc s${o.scores[c.id]}">${o.scores[c.id]}</span></td>`).join('')}</tr>`).join('')}</tbody></table></div><p class="obs-provenance">${E(TL().provenance)}</p></section>`;
}
function whatifView() {
  const rules = ar(TL().whatif), base = Object.fromEntries(mons().map(m => [m.id, {l: m.likelihood, i: m.impact, why: []}]));
  const st = JSON.parse(JSON.stringify(base));
  rules.filter(r => events.has(r.id)).forEach(r => r.effects.forEach(e => { const x = st[e.monitor]; if (!x) return; if (e.set) x.l = e.set; x.l = Math.max(1, Math.min(7, x.l + (e.likelihood || 0))); x.i = Math.max(1, Math.min(5, x.i + (e.impact || 0))); x.why.push(`${r.name}: ${e.why}`); }));
  Object.keys(st).forEach(k => st[k].changed = st[k].l !== base[k].l || st[k].i !== base[k].i);
  const changed = mons().filter(m => st[m.id].changed);
  return `<div class="public-hero obs-hero2"><section class="panel"><h2>Събития</h2><p class="muted">Изберете едно или повече развития. Правилата за въздействие са прозрачни и са описани до всяка промяна.</p>${rules.map(r => `<label class="obs-ev"><input type="checkbox" data-event="${E(r.id)}" ${events.has(r.id) ? 'checked' : ''}> <span>${E(r.name)}</span></label>`).join('')}${events.size ? btn('data-evreset="1"', 'Изчисти') : ''}</section>
  <section class="panel"><h2>Матрица след събитията</h2>${matrix(null, st)}<p class="muted">Отбелязаните монитори са с променена позиция.</p></section></div>
  <section class="panel"><h2>Промени</h2>${changed.length ? `<div class="tablewrap"><table class="obs-table"><thead><tr><th>Риск</th><th>Вероятност</th><th>Въздействие</th><th>Основание</th></tr></thead><tbody>${changed.map(m => { const a = base[m.id], b = st[m.id]; return `<tr><th scope="row"><button class="quiet obs-inst" data-mon="${E(m.id)}">${E(m.title)}</button></th><td>${lchip(a.l)} → ${lchip(b.l)}</td><td>${E(m.impact_term)}${b.i !== a.i ? ' → ' + E(ar(A().scales?.impact).find(x => x.level === b.i)?.term) : ''}</td><td>${b.why.map(w => `<p>${E(w)}</p>`).join('')}</td></tr>`; }).join('')}</tbody></table></div>
  <h3>Засегнати международноправни основания</h3><ul class="obs-provisions">${[...new Set(changed.flatMap(m => ar(m.law?.provisions)))].map(t => `<li>${E(t)}</li>`).join('')}</ul>` : empty('Изберете събитие, за да видите промените.')}<p class="obs-provenance">${E(TL().provenance)}</p></section>`;
}
function horizonView() { return horizonPage().replace(/^[\s\S]*?<section class="panel"><h2>Предстоящи събития и срокове/, '<section class="panel"><h2>Предстоящи събития и срокове'); }

/* ---------- Приложимо международно право ---------- */
function navigator() {
  const ns = ar(TL().navigator); const n = ns.find(x => x.id === navId) || ns[0]; if (!n) return '';
  return `<section class="panel obs-nav"><div class="eyebrow">Приложимо международно право</div><h2 class="obs-h2">Кои международноправни норми се прилагат в конкретната ситуация?</h2>
  <div class="obs-areas">${ns.map(x => btn(`data-nav="${E(x.id)}"`, x.title, x.id === n.id ? 'active' : '')).join('')}</div>
  <div class="public-hero obs-hero2"><div><h3>Приложими източници</h3><ul class="obs-srcs">${ar(n.sources).map(x => `<li><strong>${E(x.name)}</strong><span>${E(x.provisions)}</span></li>`).join('')}</ul>
   ${ar(n.bg_status).length ? `<h3>Позиция на Република България</h3><ul class="obs-srcs">${n.bg_status.map(x => `<li><strong>${E(x.instrument || 'Участие')}</strong><span>${E(x.text)}${x.date ? ' · ' + fmt(x.date) : ''} ${ext(x.url, 'източник')}</span></li>`).join('')}</ul>` : ''}</div>
   <div><h3>Въпроси за проверка</h3><ul class="obs-check">${ar(n.checklist).map((q, i) => { const k = n.id + ':' + i; return LAB ? `<li><label><input type="checkbox" data-check="${E(k)}" ${checks.has(k) ? 'checked' : ''}> <span>${E(q)}</span></label></li>` : `<li>${E(q)}</li>`; }).join('')}</ul>
   <h3>Компетентни органи и международни юрисдикции</h3><p>${ar(n.forums).map(E).join(' · ')}</p>
   <div class="obs-chips">${ar(n.monitors).map(id => link(`data-mon="${E(id)}"`, 'Риск: ' + (mon(id)?.short || id) + ' →')).join('')}</div></div></div></section>`;
}

/* ---------- Сценарии и хоризонт ---------- */
function scenarioWorkspace() {
 const selected=analyticalSelection();
 return '<div class="scope-scenarios">'+selected.map(m=>'<section class="panel scope-scenario-case" data-risk-id="'+E(m.id)+'"><span class="scope-meta">'+E(m.area)+' · '+E(m.horizon)+' · '+assessmentDates(m)+'</span><h2>'+E(m.title)+'</h2><p class="scope-question">'+E(m.question)+'</p><div class="scenario-risk-context"><span>Вероятност за рисковия въпрос: <strong>'+E(m.likelihood_term||'Неоценена')+'</strong></span><span>Въздействие при настъпване: <strong>'+E(m.impact_term||'Неоценено')+'</strong></span></div>'+scenarioTree(m)+(m.forecast?'<details class="scenario-forecast-context"><summary>Условия, доказателства и свързана прогноза</summary>'+forecastDetail(m)+'<h3>Индикатори за проверка</h3><ul>'+ar(m.indicators).map(i=>'<li>'+E(i.text)+' · '+E(i.status==='observed'?'Установено':'За проверка')+'</li>').join('')+'</ul></details>':'')+'<details class="viz-branch-detail"><summary>Последици за България</summary><p>'+E(m.implications)+'</p></details>'+link('data-mon="'+E(m.id)+'"','Пълна оценка и доказателства →')+'</section>').join('')+'</div>';
}
function horizonPage() {
 if(LAB)return legacyHorizonPage();
 const cal=ar(A().calendar).filter(t=>analyticalSelection().some(m=>m.id===t.monitor)).filter(t=>(P.get('focus')==='priority'?priorityRisks().some(m=>m.id===t.monitor)&&dayDistance(t.date,frontDay())>=0&&dayDistance(t.date,frontDay())<=30:P.get('focus')!=='external'||frontRisks().some(m=>m.id===t.monitor))).slice().sort((a,b)=>String(a.date).localeCompare(String(b.date))),selected=analyticalSelection(),seen=new Set(),distinct=selected.filter(m=>{if(!m.forecast)return true;if(seen.has(m.forecast.id))return false;seen.add(m.forecast.id);return true;}),groups=[...new Set(distinct.map(m=>m.horizon))];
 const linked=m=>ar(m.forecast?.risk_ids).filter(id=>id!==m.id).map(id=>link('data-mon="'+E(id)+'"',mon(id)?.title||id)).join('');
 return title('','Прогнози','Времеви хоризонти на наличните оценки и събития, които могат да променят очакванията.')+statusStrip()+
 '<div class="scope-module-note"><strong>Времеви хоризонт и основание</strong><p>Всяка оценка се отнася до определено развитие. Прогнозният период не е дата на изготвяне на оценката. Общ прогнозен въпрос за няколко риска се представя веднъж.</p></div>'+
 '<section class="panel"><h2>Предстоящи събития и срокове</h2><div class="scope-timeline">'+(cal.map(t=>'<article><time>'+fmt(t.date)+'</time><div><button data-mon="'+E(t.monitor)+'">'+E(mon(t.monitor)?.title||'Развитие')+'</button><p>'+E(t.text)+'</p></div></article>').join('')||'<p>Няма публикувани предстоящи събития.</p>')+'</div></section>'+
 analyticalFilters('horizon')+visualOverview('horizon',selected)+groups.map(g=>'<section class="scope-block"><div class="scope-section-heading"><h2>Хоризонт: '+E(g||'не е посочен')+'</h2></div><div class="scope-topic-grid">'+distinct.filter(m=>m.horizon===g).map(m=>m.forecast?'<article class="scope-risk" data-risk-id="'+E(m.id)+'"><h3><button data-mon="'+E(m.id)+'">'+E(m.title)+'</button></h3>'+probabilityScale(m)+'<details class="viz-forecast-detail"><summary>Прогнозен въпрос и критерий за проверка</summary>'+forecastDetail(m)+'</details>'+(linked(m)?'<div class="scope-links"><span class="scope-meta">Свързани рискови контексти:</span>'+linked(m)+'</div>':'')+'</article>':scopeRisk(m)).join('')+'</div></section>').join('')+link('data-go="decide"','Сравни алтернативните сценарии →');
}
function legacyHorizonPage() {
  const watch = mons().flatMap(m => ar(m.indicators).filter(i => i.status !== 'observed').map(i => ({...i, m})));
  return `${title('Прогнозиране', 'Сценарии и прогнози', 'Възможни развития, предстоящи събития и условия за промяна на оценките.')}${statusStrip()}
  <section class="panel"><h2>Предстоящи събития и срокове</h2><ol class="obs-feed cal">${ar(A().calendar).map(c => `<li><span>${fmt(c.date)}</span><div><button class="quiet obs-feed-mon" data-mon="${E(c.monitor)}">${E(mon(c.monitor)?.short || '')}</button><p>${E(c.text)}</p></div></li>`).join('')}</ol></section>
  ${mons().map(m => `<section class="panel"><div class="heading"><div><div class="eyebrow">${E(m.area)} · ${E(m.horizon)}</div><h2>${E(m.title)}</h2></div>${link(`data-mon="${E(m.id)}"`, 'Към оценката →')}</div><div class="obs-scen">${ar(m.scenarios).map(sc => `<article><div class="obs-scen-h"><strong>${E(sc.name)}</strong><span class="assessment-scenario">${sc.likelihood==null?'Условен сценарий':`Вероятност: ${E(scenarioProbability(sc))}`}</span></div><p>${E(sc.text)}</p></article>`).join('')}</div></section>`).join('')}
  <section class="panel"><h2>Условия за промяна на прогнозата</h2><p class="muted">Индикатори, за които все още няма достатъчно потвърждение.</p><ul class="obs-ind">${watch.map(i => `<li class="${E(i.status)}"><div><strong>${E(i.text)}</strong><div class="indicator-meta">${indicatorState(i.status)}<button class="quiet obs-feed-mon" data-mon="${E(i.m.id)}">${E(i.m.short)}</button></div>${i.note?`<p class="indicator-note">${E(i.note)}</p>`:''}</div></li>`).join('')}</ul></section>`;
}

const storyCard = b => `<article class="public-story"><h3>${E(b.title)}</h3><p class="assessment-date">Към ${fmt(b.asof)} · ${status(b)}</p><p>${E(b.fact?.text)}</p>${b.significance ? `<p><strong>Значение за България:</strong> ${E(b.significance)}</p>` : ""}${link(`data-brief="${E(b.id)}"`, 'Прочети справката →')}</article>`;

/* ---------- Държави ---------- */
function entitiesPage() {
  const pc = obj(D.party_counts);
  return `${title('Обхват', 'Държави и Европейски съюз', 'Дванадесет субекта с договорна таблица: Република България, съседните държави, постоянните членове на Съвета за сигурност на ООН и Европейският съюз.')}${statusStrip()}
  ${ar(scope().groups).map(g => `<section class="public-section"><h2>${E(g.name)}</h2><div class="public-actions">${ar(g.members).map(k => { const c = pc[k] || {}; return `<button class="public-action" data-entity="${E(k)}">${icon(k === 'EUR' ? 'scale' : 'flag')}<strong>${E(fullName(k))}</strong><small>Страна по ${c.party ?? 0} от ${c.of ?? 0} договора в извадката</small><span aria-hidden="true">→</span></button>`; }).join('')}</div></section>`).join('')}
${registrySection()}`;
}

function apiTable(R) {
  const list = ar(R.apis);
  if (!list.length) return '';
  const AS = {ok: ['ok', 'отговаря'], needs_key: ['neutral', 'чака ключ'], no_probe: ['neutral', 'няма проба'], blocked: ['draft', 'достъпът е отказан'], robots: ['draft', 'забранено'], unreachable: ['draft', 'не отговаря'], unexpected: ['draft', 'неочакван отговор'], error: ['draft', 'грешка']};
  const ac = obj(R.apis_auth);
  const row = a => { const h = a.health, s = h ? AS[h.state] || ['neutral', h.state] : ['neutral', 'Няма данни за достъпността'];
    return `<tr><th scope="row">${ext(a.docs, a.name)}<small>${E(a.used_for)}</small>${a.note ? `<small class="muted">${E(a.note)}</small>` : ''}</th><td>${E(ac[a.auth] || a.auth)}</td><td><code>${E(a.base)}</code></td><td><span class="label ${s[0]}">${E(s[1])}${h && h.checked ? ' · ' + fmt(h.checked.slice(0, 10)) : ''}</span>${a.verified ? `<span class="label ok">адресът е потвърден ${fmt(a.verified)}</span>` : '<span class="label neutral">адресът не е потвърден</span>'}</td></tr>`; };
  return `<details class="obs-details"><summary>Програмни интерфейси: ${list.length}</summary><p class="muted">${E(R.apis_note)}</p><div class="tablewrap"><table class="obs-table"><thead><tr><th>Интерфейс</th><th>Достъп</th><th>Основен адрес</th><th>Състояние</th></tr></thead><tbody>${list.map(row).join('')}</tbody></table></div></details>`;
}

function registrySection() {
  const R = obj(D.actors), list = ar(R.actors);
  if (!list.length) return '';
  const tot = obj(R.totals), groups = [...new Set(list.map(a => a.group))];
  const pill = a => ar(obj(R.pillars)[a.kind]);
  const WN = {moved: 'адресът е пренасочен', slow: 'бавен отговор', cert_invalid: 'невалиден сертификат', cert_expiring: 'сертификатът изтича скоро', empty_feed: 'празна емисия', stale_feed: 'емисията е остаряла', future_dates: 'материали с бъдеща дата'};
  const HS = {ok: ['ok', 'отговаря'], blocked: ['draft', 'достъпът е отказан'], robots: ['draft', 'забранено от robots.txt'], unreachable: ['draft', 'не отговаря'], error: ['draft', 'грешка при проверка']};
  const stat = s => { const h = s.health; if (h) { const [c, l] = HS[h.state] || ['neutral', h.state]; return `<span class="label ${c}">${E(l)}${h.state === 'ok' && h.feed ? ', има емисия' : ''} · ${fmt(h.checked)}</span>${ar(h.warn).map(w => `<span class="label draft">${E(WN[w] || w)}</span>`).join('')}${h.changed ? `<span class="label neutral">страницата е променена ${fmt(h.changed)}</span>` : ''}`; }
    return `<span class="label ${s.status === 'configured' ? 'ok' : 'neutral'}">${E(obj(R.statuses)[s.status] || s.status)}</span>`; };
  const items = a => ar(a.latest).length ? `<h4 class="obs-sec">Последни материали</h4><ul class="obs-latest">${ar(a.latest).map(i => `<li><span>${fmt(i.date)}</span><div>${ext(i.url, i.title)}${i.excerpt ? `<small>${E(i.excerpt)}</small>` : ''}<small>${E(i.source)}${ar(i.topics).length ? ' · ' + ar(i.topics).map(m => E(mon(m)?.short || m)).join(', ') : ''}</small></div></li>`).join('')}</ul>` : '';
  const card = a => { const have = Object.values(obj(a.coverage)).filter(n => n > 0).length;
    return `<details class="obs-actor"><summary><strong>${E(a.name)}</strong><span class="label neutral">Степен ${E(a.tier)}</span></summary>
    <div class="tablewrap"><table class="obs-table"><thead><tr><th>Стълб</th><th>Източници</th></tr></thead><tbody>${pill(a).map(([id, lab]) => { const src = ar(a.sources).filter(s => s.pillar === id);
      return `<tr><th scope="row">${E(lab)}</th><td>${src.length ? src.map(s => `<div class="obs-src">${ext(s.url, s.name)} ${stat(s)}</div>`).join('') : '<span class="muted">няма определен източник</span>'}</td></tr>`; }).join('')}</tbody></table></div>${items(a)}${a.note ? `<p class="muted">${E(a.note)}</p>` : ''}</details>`; };
  return `<section class="public-section"><div class="eyebrow">Разширен обхват на наблюдение</div><h2>Регистър на наблюдаваните субекти</h2>
  <p class="muted">Официални и специализирани източници по държави и организации.${R.generated ? ' Обновено към ' + fmt(R.generated.slice(0,10)) : ''}</p>
  ${groups.map(g => `<h3 class="obs-sec">${E(g)}</h3><div class="obs-actors">${list.filter(a => a.group === g).map(card).join('')}</div>`).join('')}</section>`;
}

function entityPage(k) {
  const isBG = k === 'BGR', isEU = k === 'EUR';
  const profile=countryRecord(k);
  if(!profile&&!entities()[k]&&!geoEntities()[k])return empty('Държавният профил не е намерен.');
  const list = instruments().filter(i => eligible(i, k)&&(entities()[k]||obsFor(i.id,k)));
  const rows = list.map(i => { const o = obsFor(i.id, k), b = obsFor(i.id, 'BGR');
    const cell = o ? `${o.signature ? `<small>Подпис: ${fmt(o.signature)}</small>` : ''}${o.action !== 'signature_only' ? `<strong>${E(ACTION[o.action] || o.action)}</strong> · ${fmt(o.date)}` : '<strong>Само подпис</strong>'}` : '<span class="muted">Няма депозитарно действие</span>';
    const extra = actsFor(k).filter(a => a.instrument === i.id).map(a => `<small class="obs-note">${E(ACT[a.kind] || a.kind)} · ${fmt(a.date)}</small>`).join('');
    return `<tr><th scope="row"><button class="quiet obs-inst" data-cell="${E(i.id)}|${E(k)}">${E(i.title)}</button><small>${E(i.ref)}</small></th><td>${cell}${extra}${successionNote(k, o) ? '<small class="obs-note">виж бележката за правоприемството</small>' : ''}</td>${!isBG && !isEU ? `<td>${b ? `${E(SHORT[b.action] || '')} ${E(year(b.date || b.signature))}` : '—'}</td>` : ''}</tr>`; }).join('');
  const acts = actsFor(k);
  const notes = ar(T().succession_notes).filter(n => n.iso3 === k);
  const ballots = ar(D.votes?.pilot).filter(b => b.votes[k]);
  const doc = obj(D.doctrine)[k];
  const rel = briefs().filter(b => ar(b.scope).includes(k));
  const dd = docs().filter(d => ar(d.scope).includes(k));
  const ideal = idealChart(k);
  const groups = ar(scope().groups).filter(g => ar(g.members).includes(k)).map(g => g.name).join(' · ');
  const related = mons().filter(m => ar(m.entities).includes(k));
  return `${title(isBG ? 'Национален профил' : groups, fullName(k), isEU ? 'Участие на Европейския съюз в многостранните международни договори, открити за регионални организации за икономическа интеграция.' : 'Свързани рискове, участие в многостранните международни договори, депозитарни действия, гласувания и официални документи.')}${statusStrip()}
  ${!LAB?(treatyCircle(k)||votingAffinity(k)?'<div class="viz-overview instrument-grid">'+treatyCircle(k)+votingAffinity(k)+'</div>':''):''}
  <section class="panel"><h2>Държавно досие</h2><div class="scope-links">${arrowLink('analyses.html?entity='+encodeURIComponent(k),'Всички анализи')}${arrowLink('catalogue.html?entity='+encodeURIComponent(k),'Официални документи')}${geoEntities()[k]?arrowLink('live.html?entity='+encodeURIComponent(k),'Наблюдение'):''}${k==='BGR'?arrowLink('participation.html','Международно участие'):''}${arrowLink('index.html?view=zones','Всички държави')}</div>${profile&&ar(profile.sources).length?'<h3>Източници за наблюдение</h3><ul>'+ar(profile.sources).map(x=>'<li>'+ext(x.url,x.title)+'</li>').join('')+'</ul>':''}${!related.length&&!rel.length&&!dd.length?'<p class="muted">В този профил все още няма свързани оценки или документи от основната аналитична извадка. Проверете пълния архив чрез връзките по-горе.</p>':''}</section>
  ${related.length ? `<section class="public-section"><h2 class="obs-sec">Свързани рискове</h2><div class="obs-top">${related.map(m => LAB?monCard(m):compactRisk(m)).join('')}</div></section>` : ''}
  <section class="panel"><div class="heading"><div><h2>Участие в многостранните международни договори</h2><p class="muted">Подбрана извадка от ${list.length} договора, депозирани при Генералния секретар на Организацията на обединените нации. Проверено към ${fmt(T().checked)}</p></div>${link('data-go="treaties"', 'Таблица за всички субекти →')}</div>
   ${!list.length?'<p class="muted">Няма налични проверени записи за договорно участие в тази извадка.</p>':''}<div class="tablewrap"><table class="obs-table"><thead><tr><th>Международен договор</th><th>${E(name(k))}</th>${!isBG && !isEU ? '<th>България</th>' : ''}</tr></thead><tbody>${rows}</tbody></table></div>
   ${notes.length ? `<details class="obs-details"><summary>Бележки за правоприемството</summary>${notes.map(n => `<p>${E(n.text)}</p>`).join('')}</details>` : ''}</section>
  ${acts.length ? `<section class="panel"><h2>Резерви, декларации и уведомления</h2><p class="muted">Избрани депозитарни действия; не изчерпателен списък.</p>${acts.map(a => `<div class="obs-act"><div><strong>${E(ACT[a.kind] || a.kind)}</strong><small>${E(inst(a.instrument)?.title || a.instrument)}</small><p>${E(a.description)}</p></div><div class="obs-act-side">${fmt(a.date)}<br>${ext(a.source, 'Депозитар')}</div></div>`).join('')}</section>` : ''}
  ${ballots.length ? `<section class="panel"><h2>Гласувания в Общото събрание на ООН</h2><p class="muted">Пилотна извадка от три резолюции (март и април 2022 г.); не измерва обща външнополитическа ориентация.</p><div class="tablewrap"><table class="obs-table"><thead><tr><th>Резолюция</th><th>Дата</th><th>${E(name(k))}</th>${!isBG ? '<th>България</th>' : ''}<th>Общ резултат (за · против · въздържали се)</th></tr></thead><tbody>${ballots.map(b => `<tr><th scope="row">${ext(b.url, b.symbol)}<small>${E(b.title)}</small></th><td>${fmt(b.date)}</td><td><span class="vote-chip ${E(b.votes[k])}">${E(VOTE[b.votes[k]] || '—')}</span></td>${!isBG ? `<td><span class="vote-chip ${E(b.votes.BGR)}">${E(VOTE[b.votes.BGR] || '—')}</span></td>` : ''}<td>${E(b.global_totals.Y)} · ${E(b.global_totals.N)} · ${E(b.global_totals.A)}</td></tr>`).join('')}</tbody></table></div></section>` : ''}
  ${ideal}
  ${doc ? doctrineBlock(k, doc) : ''}
  ${$('observatoryData') ? '' : `<p><a href="analyses.html?entity=${encodeURIComponent(k)}">Тематични анализи за този субект →</a></p>`}${rel.length ? `<section class="public-section"><h2>Аналитични справки</h2><div class="public-stories">${rel.map(storyCard).join('')}</div></section>` : ''}
  ${dd.length ? `<section class="public-section"><div class="heading"><h2>Официални документи</h2>${dd.length > 6 ? link(`data-docs-for="${E(k)}"`, `Всички ${dd.length} документа →`) : ''}</div><div class="obs-docs">${dd.slice(0, 6).map(docCard).join('')}</div></section>` : ''}`;
}

function doctrineBlock(k, d) {
  return `<section class="panel"><h2>Стратегически документи и действия във времето</h2><p class="muted">Кодирани документи до ${fmt(d.coded_to) || 'неизвестна дата'}. Датата на акта не установява автора на политиката или причинна връзка.</p>
  <ol class="obs-timeline">${ar(d.observations).map(o => { const doc = docs().find(x => x.id === o.doc); return `<li><span class="obs-tl-date">${fmt(o.date)}</span><div><strong>${E(o.axis)}</strong>: ${E(o.position)}${doc ? `<br>${ext(doc.url, doc.title)}` : ''}</div></li>`; }).join('')}</ol>
  ${d.finding ? `<p><strong>Работно наблюдение:</strong> ${E(d.finding)}</p>` : ''}${d.gap ? `<p class="muted">${E(d.gap)}</p>` : ''}</section>`;
}

function idealChart(k) {
  const ip = D.votes?.idealpoints; const s = obj(ip?.series);
  if (!ip || !ar(s[k]).length) return '';
  const keys = [...new Set([k, 'BGR'])].filter(x => ar(s[x]).length);
  const all = keys.flatMap(x => s[x]); const xs = all.map(p => p.year), ys = all.map(p => p.value);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
  const W = 720, H = 260, P = 40, sx = v => P + (W - 2 * P) * (v - x0) / Math.max(1, x1 - x0), sy = v => H - P - (H - 2 * P) * (v - y0) / Math.max(1e-9, y1 - y0);
  const line = (x, cls) => `<polyline class="${cls}" fill="none" points="${s[x].map(p => `${sx(p.year).toFixed(1)},${sy(p.value).toFixed(1)}`).join(' ')}"/>`;
  return `<section class="panel"><h2>Позиция в гласуванията на Общото събрание (идеални точки)</h2><p class="muted">Оценки по метода на Bailey, Strezhnev и Voeten (2017); източник: ${E(ip.source || '')}. По-високата стойност отразява по-голяма близост до позициите на Съединените американски щати и западноевропейските държави по водещото измерение на гласуванията в съответната сесия.</p>
  <svg class="obs-chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Идеални точки по години"><line x1="${P}" y1="${H - P}" x2="${W - P}" y2="${H - P}" class="axis"/><text x="${P}" y="${H - 12}">${x0}</text><text x="${W - P}" y="${H - 12}" text-anchor="end">${x1}</text><text x="6" y="${sy(y1) + 4}">${y1.toFixed(1)}</text><text x="6" y="${sy(y0) + 4}">${y0.toFixed(1)}</text>${keys.map((x, i) => line(x, i ? 'l2' : 'l1')).join('')}</svg>
  <div class="obs-legend">${keys.map((x, i) => `<span><i class="${i ? 'k-l2' : 'k-l1'}"></i>${E(name(x))}</span>`).join('')}</div></section>`;
}

/* ---------- Международни договори ---------- */
function treatiesPage() {
  const ents = Object.keys(entities());
  const head = `<tr><th>Международен договор</th>${ents.map(k => `<th scope="col"><button class="quiet" data-entity="${E(k)}">${E(name(k))}</button></th>`).join('')}</tr>`;
  const body = instruments().filter(i=>LAB||!i.auto).map(i => `<tr><th scope="row"><button class="quiet obs-inst" data-inst="${E(i.id)}">${E(i.title)}</button><small>${E(i.ref)} · ${E(i.area || '')}</small>${i.auto ? '<span class="label draft">автоматично извлечен, непрегледан</span>' : ''}</th>${ents.map(k => { if (!eligible(i, k)) return '<td class="na" title="Не е открит за участие на ЕС">·</td>'; const o = obsFor(i.id, k); if (!o) return `<td><button class="cell none" data-cell="${E(i.id)}|${E(k)}" aria-label="${E(name(k))}: няма действие">—</button></td>`; const party = PARTY.has(o.action);
    return `<td><button class="cell ${party ? 'party' : 'sign'}" data-cell="${E(i.id)}|${E(k)}" aria-label="${E(name(k))}: ${E(ACTION[o.action])}">${E(SHORT[o.action])} ${E(year(o.date || o.signature))}${actsFor(k).some(a => a.instrument === i.id) ? '<sup>*</sup>' : ''}</button></td>`; }).join('')}</tr>`).join('');
  const pc = obj(D.party_counts), nInst = instruments().filter(i => !i.auto).length;
  const bars = Object.keys(entities()).filter(k => k !== 'EUR').map(k => { const c = pc[k] || {party: 0, of: nInst, signed_only: 0}; const w = c.of ? Math.round(100 * c.party / c.of) : 0; const ws = c.of ? Math.round(100 * c.signed_only / c.of) : 0;
    return `<button class="obs-bar-row" data-entity="${E(k)}"><span class="obs-bar-name">${E(name(k))}</span><span class="obs-bar" aria-hidden="true"><i style="width:${w}%"></i><b style="width:${ws}%"></b></span><span class="obs-bar-val">${c.party} от ${c.of}${c.signed_only ? ` · ${c.signed_only} само с подпис` : ''}</span></button>`; }).join('');
  return `${title('Международноправно измерение', 'Международно право', 'Международноправните основания на рисковете и договорната практика на Република България и нейната среда.')}${statusStrip()}
  ${navigator()}
  ${!LAB?'<div class="viz-overview instrument-grid">'+treatyCircle('BGR')+votingComparison()+'</div>':''}
  <section class="panel"><h2>Международноправни измерения на рисковете</h2><div class="obs-lawlist">${mons().filter(m=>LAB||ar(m.law?.provisions).length||ar(m.law?.recommendations).length).map(m => `<article><button class="quiet obs-inst" data-mon="${E(m.id)}">${E(m.title)}</button><p>${E(m.law?.text)}</p><ul class="obs-provisions">${ar(m.law?.provisions).map(t => `<li>${E(t)}</li>`).join('')}</ul></article>`).join('')}</div></section>
  <section class="panel"><div class="eyebrow">Участие в ${nInst} основни многостранни международни договора</div><h2 class="obs-h2">Страна по договора</h2><div class="obs-bars">${bars}</div><div class="obs-legend"><span><i class="k-party"></i>страна</span><span><i class="k-sign"></i>само подпис</span></div></section>
  <section class="panel"><div class="tablewrap"><table class="obs-matrix"><thead>${head}</thead><tbody>${body}</tbody></table></div>
  <div class="obs-legend"><span><i class="k-party"></i>Р ратификация · П присъединяване · Пр правоприемство · ОП официално потвърждение</span><span><i class="k-sign"></i>Подп. само подпис</span><span>— няма депозитарно действие</span><span>· не е открит за ЕС</span><span><sup>*</sup> има резерва, декларация или уведомление</span></div>
  <p class="muted">Годината е на депозитарното действие. Щракнете върху клетка за датите, източника и бележките.</p></section>
  <section class="panel"><h2>Как да се чете таблицата</h2>${ar(T().limits).map(t => `<p>${E(t)}</p>`).join('')}<p class="muted">${E(T().method)}</p></section>`;
}

function cellDrawer(i, k) {
  const ins = inst(i), o = obsFor(i, k), acts = actsFor(k).filter(a => a.instrument === i), note = successionNote(k, o);
  drawer(`${name(k)} · ${ins?.title || i}`, `<p class="muted">${E(ins?.ref)} · сключен на ${fmt(ins?.concluded)}; в сила в международен план от ${fmt(ins?.global_entry_into_force)}</p>
  ${o ? `<dl class="obs-dl">${o.signature ? `<dt>Подпис</dt><dd>${fmt(o.signature)}</dd>` : ''}${o.action !== 'signature_only' ? `<dt>${E(ACTION[o.action])}</dt><dd>${fmt(o.date)}</dd>` : '<dt>Статус</dt><dd>Само подпис, без последваща ратификация</dd>'}<dt>Произход на записа</dt><dd>${o.method === 'extracted_mtdsg_pdf' ? 'Официална справка на депозитаря' : 'Сведения от регистъра на депозитаря'}; проверен към ${fmt(o.checked || T().checked) || 'неизвестна дата'}</dd>${o.author_review ? `<dt>Авторски преглед</dt><dd>${E(o.author_review)}</dd>` : ''}</dl>` : '<p>В регистъра на депозитаря няма действие на този субект по този международен договор.</p>'}
  ${note ? `<p class="obs-note-box">${E(note)}</p>` : ''}
  ${acts.map(a => `<div class="obs-act"><div><strong>${E(ACT[a.kind] || a.kind)}</strong><p>${E(a.description)}</p></div><div class="obs-act-side">${fmt(a.date)}</div></div>`).join('')}
  <p>${ext(o?.source || ins?.url, 'Официална справка на депозитаря')}</p>`);
}

function instDrawer(i) {
  const ins = inst(i); if (!ins) return;
  const ents = Object.keys(entities()).filter(k => eligible(ins, k));
  drawer(ins.title, `<p class="muted">${E(ins.ref)} · ${E(ins.area || '')}</p><p>Сключен на ${fmt(ins.concluded)}; в сила в международен план от ${fmt(ins.global_entry_into_force)}</p>${ins.title_check ? '<p class="obs-note-box">Наименованието на български следва да се свери с обнародвания текст в „Държавен вестник“.</p>' : ''}
  <table class="obs-table"><tbody>${ents.map(k => { const o = obsFor(i, k); return `<tr><th scope="row">${E(name(k))}</th><td>${o ? `${E(ACTION[o.action])} ${o.action !== 'signature_only' ? fmt(o.date) : fmt(o.signature)}` : '—'}</td></tr>`; }).join('')}</tbody></table><p>${ext(ins.url, 'Официална справка на депозитаря')}</p>`);
}

/* ---------- Справки ---------- */
function strategicAgenda() {
  const cfg=D.strategic_topics;
  if(!cfg||!ar(cfg.topics).length)return '';
  return '<section class="panel" id="strategic-agenda"><div class="strategic-header"><div><h2>'+E(cfg.title)+'</h2><p class="muted">Пет области на международно наблюдение. Разгледайте анализите и документите по всяка тема.</p></div><div class="strategic-total"><strong>'+cfg.topics.length+'</strong><span>теми</span></div></div><details class="strategic-method"><summary>Обхват и методика</summary><p>'+E(cfg.note)+'</p></details>'+ar(cfg.groups).map(g=>'<details class="panel strategic-group"><summary><strong>'+E(g.title)+'</strong> · '+cfg.topics.filter(t=>t.group===g.id).length+' теми</summary><div class="strategic-topic-grid">'+cfg.topics.filter(t=>t.group===g.id).map(t=>'<article class="doc obs-doc strategic-topic"><h3>'+E(t.title)+'</h3><p>'+E(t.scope)+'</p><p><a href="analyses.html?topic='+encodeURIComponent(t.id)+'">Свързани анализи →</a> · <a href="catalogue.html?topic='+encodeURIComponent(t.id)+'">Документи →</a></p>'+ar(t.monitors).filter(id=>mon(id)).map(id=>link('data-mon="'+E(id)+'"',mon(id).title)).join(' ') + (ar(t.source_ids).length?'<details><summary>Източници за наблюдение</summary><ul>'+t.source_ids.filter(id=>cfg.sources[id]).map(id=>'<li>'+ext(cfg.sources[id].url,cfg.sources[id].name)+'</li>').join('')+'</ul></details>':'')+'</article>').join('')+'</div></details>').join('')+'</section>';
}
function briefsPage() {
 const entries=analysisEntries().filter(e=>e.availability==='analysis'&&e.mass_type!=='document').slice().sort((a,b)=>String(b.date).localeCompare(String(a.date)));
 return title('','Анализи и политики','Тематични оценки, справки и източници за международното положение на България.')+statusStrip()+analyticalFilters('briefs')+visualOverview('briefs',analyticalSelection())+
 '<section class="panel"><h2>Последни публикувани тематични анализи</h2><p class="muted">Аналитични текстове от публичния индекс. Библиографските записи се показват отделно в библиотеката.</p>'+(entries.slice(0,8).map(e=>'<div class="scope-evidence-row">'+arrowLink('analyses.html?id='+encodeURIComponent(e.id),e.title)+'<small>'+fmt(e.date)+'</small></div>').join('')||'<p>Няма намерени публикувани текстове в индекса.</p>')+arrowLink('analyses.html','Библиотека с анализи')+'</section>'+
 '<section class="scope-block"><div class="scope-section-heading"><h2>Аналитични справки</h2>'+link('data-go="keyfindings"','Ключови изводи →')+'</div><div class="public-stories obs-briefs">'+briefs().map(storyCard).join('')+'</div></section>'+
 '<section class="scope-block"><div class="scope-section-heading"><h2>Обхват и въпроси</h2>'+link('data-go="topics"','Всички предмети на наблюдение →')+'</div>'+strategicAgenda()+'</section><section class="scope-block"><h2>Аналитични оценки на рисковете</h2>'+'<div class="viz-risk-list">'+analyticalSelection().map(compactRisk).join('')+'</div></section>';
}
function briefPage(id) {
  const b = briefs().find(x => x.id === id); if (!b) return empty('Справката не е намерена.');
  const q = obj(b.qualification);
  return `${title('Аналитична справка', b.title, '')}<div class="obs-brief-meta">${status(b)}<span>Към ${fmt(b.asof)}</span><span>${ar(b.scope).map(name).join(', ')}</span></div><p class="obs-provenance">${E(b.provenance)}</p>
  <section class="panel obs-brief"><h2>Факт</h2><p class="obs-fact-date">${fmt(b.fact?.date)}</p><p>${E(b.fact?.text)}</p></section>
  <section class="panel obs-brief"><h2>Международноправна квалификация</h2><p>${E(q.text)}</p>${ar(q.provisions).length ? `<ul class="obs-provisions">${q.provisions.map(p => `<li>${E(p)}</li>`).join('')}</ul>` : ''}</section>
  <div class="public-hero public-country-data"><section class="panel obs-brief"><h2>Значение за Република България</h2><p>${E(b.significance)}</p></section><section class="panel obs-brief"><h2>Алтернативно тълкуване</h2><p>${E(b.alternative)}</p></section></div>
  <section class="panel obs-brief"><h2>Какво да следим</h2><ul>${ar(b.indicators).map(t => `<li>${E(t)}</li>`).join('')}</ul><p><strong>Степен на увереност:</strong> ${E(b.confidence)}</p></section>
  <section class="panel obs-brief"><h2>Източници</h2><ul>${ar(b.sources).map(s => `<li>${ext(s.url, s.title)}</li>`).join('')}</ul>${link(`data-export="${E(b.id)}"`, 'Изтегли справката като текст')}</section>`;
}
function exportBrief(id) {
  const b = briefs().find(x => x.id === id); if (!b) return;
  const q = obj(b.qualification);
  const txt = [`STRATA BULGARICA · Аналитична справка`, b.title, `Към ${fmt(b.asof)} · ${b.reviewed ? `Прегледано от ${b.reviewed_by}, ${fmt(b.reviewed_on)}` : 'Анализ, изготвен с помощта на изкуствен интелект'}`, '', 'ФАКТ', `${fmt(b.fact?.date)}. ${b.fact?.text}`, '', 'МЕЖДУНАРОДНОПРАВНА КВАЛИФИКАЦИЯ', q.text, ...ar(q.provisions).map(p => `  • ${p}`), '', 'ЗНАЧЕНИЕ ЗА РЕПУБЛИКА БЪЛГАРИЯ', b.significance, '', 'АЛТЕРНАТИВНО ТЪЛКУВАНЕ', b.alternative, '', 'КАКВО ДА СЛЕДИМ', ...ar(b.indicators).map(t => `  • ${t}`), '', `СТЕПЕН НА УВЕРЕНОСТ: ${b.confidence}`, '', 'ИЗТОЧНИЦИ', ...ar(b.sources).map(s => `  • ${s.title}: ${s.url}`), '', b.provenance].join('\n');
  const u = URL.createObjectURL(new Blob([txt], {type: 'text/plain;charset=utf-8'})); const a = document.createElement('a'); a.href = u; a.download = `STRATA-${b.id}.txt`; a.click(); setTimeout(() => URL.revokeObjectURL(u), 1000);
}

/* ---------- Документи ---------- */
const docCard = d => `<article class="doc obs-doc"><small>${E(d.issuer)} · ${d.date ? fmt(d.date) : 'без дата'}</small><h3>${ext(d.url, d.title)}</h3><span class="label neutral">${E(d.status)}</span><p>${E(d.summary)}</p>${d.limit ? `<p class="muted">${E(d.limit)}</p>` : ''}</article>`;
function documentsPage() {
  const q = norm(docQ);
  const rows = docs().filter(d => (docEnt === 'ALL' || ar(d.scope).includes(docEnt)) && (!q || norm([d.title, d.issuer, d.summary, d.status].join(' ')).includes(q)));
  return `${title('Документална база', 'Официални документи', 'Подбрани официални документи с резюме, статус и ограничения. Пълните текстове са при издателя.')}${statusStrip()}${!LAB?empiricalScale():''}${$('observatoryData') ? '' : '<p><a href="catalogue.html">Всички индексирани институционални документи →</a></p>'}
  <div class="row obs-filters"><label>Търсене <input id="docQ" type="search" value="${E(docQ)}" placeholder="заглавие, издател, съдържание"></label><label>Субект <select id="docEnt"><option value="ALL">Всички</option>${Object.keys(entities()).map(k => `<option value="${E(k)}" ${k === docEnt ? 'selected' : ''}>${E(name(k))}</option>`).join('')}</select></label></div>
  <div class="obs-docs">${rows.map(docCard).join('') || empty('Няма документи по зададените условия.')}</div>`;
}

const SEVN = {1: 'Ограничени последици', 2: 'Съществени последици', 3: 'Тежки последици'};
function recsHtml(m, print) {
  const rs = ar(m.law?.recommendations); if (!rs.length) return '';
  const lk = n => ar(m.scenarios).find(s => s.name === n)?.likelihood;
  return `<section class="${print ? '' : 'panel '}obs-recs"><h2>Препоръки по последствия и сценарии</h2><p class="muted">Препоръките са подредени по тежестта на международноправните последици; всяка е свързана със сценарий от монитора. Те са аналитични предложения, а не правни становища.</p>
  ${[...rs].sort((a, b) => b.severity - a.severity).map(r => `<article class="obs-rec sev${r.severity}"><header><strong>${E(r.scenario)}</strong><span class="obs-chips"><span class="chip sevchip sev${r.severity}">${E(SEVN[r.severity] || '')}</span>${lk(r.scenario) ? `<span class="chip">Вероятност ${lk(r.scenario)} от 7</span>` : ''}</span></header>
  <p>${E(r.consequence)}</p><div class="obs-rec-cols"><div><h4>Подготовка сега</h4><ul>${ar(r.prepare).map(t => `<li>${E(t)}</li>`).join('')}</ul></div><div><h4>При настъпване на сценария</h4><ul>${ar(r.trigger).map(t => `<li>${E(t)}</li>`).join('')}</ul></div></div></article>`).join('')}</section>`;
}
/* ---------- За проекта ---------- */
function aboutPage() {
  const a = obj(scope().author);
  return `${title('За проекта', 'STRATA BULGARICA', scope().subtitle)}${!LAB?empiricalScale():''}
  <section class="panel"><h2>Изкуствен интелект и алгоритмични методи</h2><p>Аналитичните оценки (ключов извод, вероятност, въздействие, сценарии и препоръки) се изготвят с помощта на изкуствен интелект въз основа на открити източници. Нивата на предупреждение, кодовете за оценка на източниците, подреждането на матрицата, сравнението на вариантите, правилата „какво ако“ и анализът на конкуриращи се хипотези се изчисляват по прозрачни и възпроизводими правила, посочени в раздела за методиката. Изкуственият интелект не взема решения вместо аналитика.</p></section>
  <section class="panel obs-author"><div class="eyebrow">Автор и отговорност</div><h2>д-р Г. Бакьов</h2>${a.affiliation ? `<p>${E(a.affiliation)}</p>` : ''}<p class="muted">${E(a.role)}</p>${a.disclaimer ? `<p>${E(a.disclaimer)}</p>` : ''}${a.contact ? `<p>Сигнали за грешки: <a href="mailto:${E(a.contact)}">${E(a.contact)}</a></p>` : ''}</section>
  <section class="panel"><h2>Обхват и ограничения</h2><p>STRATA обединява стратегически оценки, международноправна практика и официални документи. Покритието се различава по държави и направления. Включването на документ не означава, че всяко твърдение в него е потвърдено. Липсата на данни не е доказателство за липса на събитие или риск.</p></section>
  <section class="panel"><h2>Методика на оценката</h2><p>${E(A().risk_model?.method||'')}</p><p>Всеки монитор формулира неблагоприятно развитие и оценява вероятността му за посочен срок по калибрирана словесна скала, въздействието му върху Република България и аналитичната увереност. Оценките са аналитични преценки, а не статистически изчисления. Вероятността се отнася до конкретно формулираното развитие, въздействието до последиците за България, а увереността до качеството и достатъчността на основанията. Трите величини не са взаимозаменяеми.</p><h3>Подреждане в матрицата</h3><p>Седемстепенната скала на вероятността се представя в пет реда чрез групиране на степени 1 и 2, както и 6 и 7. Степента на реда (1–5) се умножава по степента на въздействие (1–5). Стойности 1–7 означават нисък, 8–14 среден и 15–25 висок относителен риск. Това е порядъчен индекс за визуално сравнение, а не измерена вероятност, очаквана загуба или автоматична препоръка за действие.</p><h3>Увереност и актуалност</h3><p>Степента на увереност отразява качеството и достатъчността на доказателствата, а не вероятността за настъпване на събитието. Нов документ или сигнал не е сам по себе си основание за промяна на прогнозата. Датата на оценката и датата на последното събиране на информация се посочват отделно.</p>
   <div class="public-hero public-country-data"><table class="obs-table"><thead><tr><th>Вероятност</th><th>Приблизителен диапазон</th></tr></thead><tbody>${ar(A().scales?.likelihood).map(x => `<tr><td>${E(x.term)}</td><td>${E(x.range)}</td></tr>`).join('')}</tbody></table>
   <table class="obs-table"><thead><tr><th>Въздействие</th><th>Значение</th></tr></thead><tbody>${ar(A().scales?.impact).map(x => `<tr><td><strong>${E(x.term)}</strong></td><td>${E(x.text)}</td></tr>`).join('')}</tbody></table></div>
   <p class="muted">Автоматично при всеки цикъл: подреждане в матрицата, отбелязване на оценките отпреди повече от 30 дни и подбор на нови документи по ключови думи за следващата актуализация.</p></section>
  <section class="panel"><h2>Оценка на източниците и ранно предупреждение</h2><p>Към сведенията се посочва двузнаков код: надеждност на източника (от A до F) и достоверност на информацията (от 1 до 6). ${E(IN().provenance)}</p>
   <div class="public-hero public-country-data"><table class="obs-table"><thead><tr><th>Надеждност</th><th>Значение</th></tr></thead><tbody>${ar(IN().reliability).map(x => `<tr><td>${gchip(x.code)}</td><td>${E(x.term)}</td></tr>`).join('')}</tbody></table>
   <table class="obs-table"><thead><tr><th>Достоверност</th><th>Значение</th></tr></thead><tbody>${ar(IN().credibility).map(x => `<tr><td><strong>${E(x.code)}</strong></td><td>${E(x.term)}</td></tr>`).join('')}</tbody></table></div>
   <p><strong>Нива на предупреждение.</strong> ${E(IN().warning_rule)}</p><p class="muted">Анализът на конкуриращи се хипотези отчита за всяка хипотеза претеглените несъвместими доказателства; доказателства, еднакво съвместими с всички хипотези, не влияят на резултата.</p>
   <p><strong>Сигурност.</strong> Самостоятелният файл STRATA_BULGARICA.html работи без връзка с интернет и без сървър, не зарежда външни ресурси и не изпраща данни. Собствените донесения и промени се пазят само в браузъра на аналитика.</p></section>
  
  <section class="panel"><h2>Поправки и условия</h2><p>${E(scope().corrections)}</p><p class="muted">${E(scope().licence)}</p><p class="muted">Последно обновяване на данните: ${fmt(D.built)}</p></section>`;
}

/* ---------- Търсене, навигация ---------- */
function searchResults() {
  const q = norm($('search').value.trim()); const box = $('results');
  if (q.length < 2) { box.hidden = true; return; }
  const hits = [
    ...Object.entries(countryDirectory()).filter(([k,e])=>norm(e.name+' '+(e.short||'')+' '+k).includes(q)).sort(([ka,a],[kb,b])=>Number(norm(b.name)===q||norm(kb)===q)-Number(norm(a.name)===q||norm(ka)===q)||a.name.localeCompare(b.name,'bg')).map(([k,e])=>['data-country="'+E(k)+'"',e.name,'Държава или организация']),
    ...ar(scopeCfg().topics).filter(t=>norm(t.title+' '+t.question).includes(q)).map(t=>['data-topic="'+E(t.id)+'"',t.title,'Предмет на наблюдение']),
    ...mons().filter(m => norm(m.title + ' ' + m.area + ' ' + m.question).includes(q)).map(m => [`data-mon="${E(m.id)}"`, m.title, 'Наблюдение на рисковете · ' + m.area]),
    ...instruments().filter(i => norm(i.title + ' ' + i.ref).includes(q)).map(i => [`data-inst="${E(i.id)}"`, i.title, 'Международен договор']),
    ...briefs().filter(b => norm(b.title + ' ' + b.fact?.text).includes(q)).map(b => [`data-brief="${E(b.id)}"`, b.title, 'Аналитична справка']),
    ...docs().filter(d => norm(d.title + ' ' + d.issuer).includes(q)).slice(0, 8).map(d => [`data-doc="${E(d.id)}"`, d.title, d.issuer])];
  box.innerHTML = hits.slice(0, 16).map(([a, t, s]) => `<button ${a}>${E(t)}<small>${E(s)}</small></button>`).join('') || '<p class="muted">Няма резултати.</p>';
  if (!$('observatoryData')) box.insertAdjacentHTML('beforeend', `<p><a href="catalogue.html?q=${encodeURIComponent($('search').value.trim())}">Търси в документалния архив →</a></p><p><a href="analyses.html?q=${encodeURIComponent($('search').value.trim())}">Търси в тематичните анализи →</a></p>`);
  if (!$('observatoryData')) {
    const words=q.match(/[\p{L}\p{N}]+/gu)||[];
    const found=analysisEntries().filter(e=>e.availability==='analysis'&&words.every(w=>norm([e.title,e.search_text,...ar(e.source_titles),...ar(e.entities).map(k=>fullName(k))].join(' ')).includes(w))).slice(0,6);
    if(found.length)box.insertAdjacentHTML('beforeend','<p class="muted">Аналитична библиотека</p>'+found.map(e=>'<p>'+arrowLink('analyses.html?id='+encodeURIComponent(e.id),e.title)+'</p>').join(''));
  }
  box.hidden = false;
}
function drawer(t, html) { returnFocus = document.activeElement; $('drawerTitle').textContent = t; $('drawerBody').innerHTML = html; $('drawer').hidden = false; $('shade').hidden = false; $('close').focus(); }
function closeDrawer() { if ($('drawer').hidden) return; $('drawer').hidden = true; $('shade').hidden = true; returnFocus?.focus?.(); }

function contextualDashboard(){
 const cfg=scopeCfg(),t=ar(cfg.topics).find(x=>x.id===P.get('topic'));
 let rows=[];
 if(page==='topic'&&t) rows=mons().filter(m=>m.id==='nat-'+t.id||ar(t.monitors).includes(m.id));
 else if(page==='topics'){const group=P.get('group'),direction=P.get('direction'),ts=ar(cfg.topics).filter(t=>(!group||t.group===group)&&(!direction||ar(t.directions).includes(direction))); const ids=new Set(ts.flatMap(t=>['nat-'+t.id,...ar(t.monitors)]));rows=mons().filter(m=>ids.has(m.id));}
 else if(page==='zones'){const region=ar(D.public_scope?.regions).find(r=>r.id===P.get('region')),zone=P.get('zone'),country=countryKey(P.get('country')),keys=country?[country]:region?ar(region.members):zone?Object.entries(geoEntities()).filter(([k,e])=>e.group===zone).map(([k])=>k):[];rows=keys.length?mons().filter(m=>ar(m.entities).some(k=>keys.includes(k))):frontRisks();}
 else return '';
 const panels=[], add=(title,body)=>{if(body)panels.push(vizPanel(title,body));};
 if(page==='topics')add('Съпоставка на тематичните рискове',frontRiskTable(rows));
 if(page==='topic')add('Динамика на тематичните рискове',directionBoard(rows,5));
 if(page==='zones')add('Регионален радар на риска',spectrum(rows,5));
 add('Предстоящи събития и срокове',deadlineRail(rows,4));
 return panels.length?'<div class="instrument-front-grid" style="grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr))">'+panels.join('')+'</div>':'';
}

/* Optional analytical context: existing assessments and navigation stay authoritative.
   A failed import or missing index must never prevent the original page from rendering. */
let contextualAnalysis=null,contextualIndex=null;
function findingHtml(f){
  const kind=f.kind==='synthesis'?'Сравнителен анализ':f.kind==='strategic'?'Стратегически анализ':'Документална находка';
  const date=f.date?' · анализ от '+fmt(f.date):'';
  const sourceDates=f.sourceDates.length?' · дата на източник: '+fmt(f.sourceDates.slice().sort().at(-1)):'';
  return '<div class="scope-evidence-row strata-finding"><small>'+E(kind+date+sourceDates)+'</small><p>'+E(f.excerpt)+'</p>'+arrowLink('analyses.html?id='+encodeURIComponent(f.id),f.title)+'</div>';
}
function appendFindingCards(){
  if(LAB||!contextualAnalysis||!contextualIndex)return;
  try {
  document.querySelectorAll('[data-context-findings]').forEach(n=>n.remove());
  const make=(host,html)=>{if(!host||!html)return;const node=document.createElement('div');node.dataset.contextFindings='1';node.innerHTML=html;host.append(node);};
  if(page==='overview'){
    const ids=frontRisks().filter(m=>m.id!=='fiscal').map(m=>m.id);
    const findings=contextualAnalysis.recentEvidence(contextualIndex,ids);
    if($('home-analytical-findings')?.classList.contains('sf-finding-host')){
      const seen=new Set();
      const recent=findings.filter(f=>{const d=f.sourceDates.slice().sort().at(-1);const age=dayDistance(frontDay(),d);const key=norm(f.title);if(!d||age<0||age>30||!key||!/[А-Яа-я]{3}/.test(f.title)||seen.has(key))return false;seen.add(key);return true;});
      // Prioritise source-grounded analytical findings, never event headlines.
      const analyses=recent.map(f=>({title:f.title,excerpt:f.excerpt,meta:'Анализ · '+fmt(f.date),href:'analyses.html?id='+encodeURIComponent(f.id)}));
      const stories=analyses.slice(0,3);
      if(stories.length===3)make($('home-analytical-findings'),stories.map((f,i)=>frontEditionRow(i+1,f.title,f.excerpt,f.meta,f.href,f.id)).join(''));
    }
  }
  if(page==='monitor'||page==='intel'){
    const sorted=page==='intel'?analyticalSelection().slice().sort((a,b)=>(warnLevel(b)??-1)-(warnLevel(a)??-1)||(b.score||0)-(a.score||0)):[];
    const m=page==='monitor'?mon(monId):(sorted.find(x=>x.id===warnSel)||sorted[0]);
    if(m){
      const v=contextualAnalysis.riskEvidence(contextualIndex,m);
      if(v.total)make(page==='monitor'?$('detail-assessment'):$('indEditor'),
        '<div class="scope-module-note"><strong>Аналитична основа</strong><p>'+E(v.assessmentDate?'Оценка към '+fmt(v.assessmentDate)+'.':'')+' Свързани аналитични разработки.</p>'+
        v.findings.slice(0,3).map(findingHtml).join('')+arrowLink('analyses.html?risks='+encodeURIComponent(m.id),'Пълна аналитична основа')+'</div>');
    }
  }
  for(const card of document.querySelectorAll('article[data-risk-id],section.scope-scenario-case[data-risk-id]')){
    const m=mon(card.dataset.riskId);if(!m)continue;
    const v=contextualAnalysis.instrumentEvidence(contextualIndex,m,allMons(),page);if(!v.total)continue;
    const label=page==='horizon'?'Аналитични находки за прогнозата':page==='decide'?'Доказателства за условията на сценариите':page==='keyfindings'?'Аналитични находки към извода':'Свързани аналитични находки';
    make(card,'<details class="scope-disclosure"><summary>'+E(label)+'</summary>'+v.findings.slice(0,3).map(findingHtml).join('')+'<div class="scope-links">'+arrowLink('analyses.html?risks='+encodeURIComponent(v.ids.join(',')),'Всички свързани анализи')+'</div></details>');
  }
  for(const button of document.querySelectorAll('button.scope-warning-choice[data-wsel]')){
    const m=mon(button.dataset.wsel);if(!m)continue;
    const v=contextualAnalysis.riskEvidence(contextualIndex,m);
    if(v.newerCount){const note=document.createElement('small');note.dataset.contextFindings='1';note.textContent='Допълнителни аналитични находки';button.children[1]?.append(note);}
  }
  }catch(err){console.warn('STRATA finding presentation unavailable',err);}
}

function appendAnalyticalContext(){
  if(LAB||!contextualAnalysis||!contextualIndex)return;
  try {
    $('analysis-context-panel')?.remove();
    let rows=[],scopeSelection=null;
    if(page==='monitor')rows=[mon(monId)].filter(Boolean);
    else if(page==='intel'){
      const sorted=analyticalSelection().slice().sort((a,b)=>(warnLevel(b)??-1)-(warnLevel(a)??-1)||(b.score||0)-(a.score||0));
      rows=[sorted.find(m=>m.id===warnSel)||sorted[0]].filter(Boolean);
    }else if(['risk','riskmatrix','horizon','decide'].includes(page)){
      rows=analyticalSelection();
      if(page==='riskmatrix'){
        const band=Number(P.get('band')),impact=Number(P.get('impact'));
        if(band>=1&&band<=5&&impact>=1&&impact<=5)rows=rows.filter(m=>m.band===band&&m.impact===impact);
      }
    }else if(['keyfindings','developments'].includes(page))rows=mons();
    else if(page==='treaties')rows=mons().filter(m=>m.id==='nat-obligations');
    else if(page==='entity')scopeSelection={entityIds:[ent]};
    else if(page==='topic'){
      const id=P.get('topic');
      if(!ar(scopeCfg().topics).some(t=>t.id===id))return;
      scopeSelection={topicIds:[id]};
    }else if(page==='topics'){
      const group=P.get('group'),direction=P.get('direction');
      if(!group&&!direction)return;
      const topicIds=ar(scopeCfg().topics).filter(t=>(!group||t.group===group)&&(!direction||ar(t.directions).includes(direction))).map(t=>t.id);
      if(!topicIds.length)return;
      scopeSelection={topicIds};
    }else if(page==='zones'){
      const zone=P.get('zone'),region=P.get('region'),country=countryKey(P.get('country'));
      const entityIds=country?[country]:zone?Object.entries(geoEntities()).filter(([k,e])=>e.group===zone).map(([k])=>k):
        ar(ar(D.public_scope?.regions).find(r=>r.id===region)?.members);
      if(!entityIds.length)return;
      scopeSelection={entityIds};
    }else return;
    if(!rows.length&&!scopeSelection)return;
    const ids=[...new Set(rows.flatMap(m=>contextualAnalysis.instrumentRiskIds(m,allMons(),page)))],items=scopeSelection
      ? contextualAnalysis.selectScope(contextualIndex,scopeSelection)
      : contextualAnalysis.selectEntries(contextualIndex,ids);
    if(!items.length)return;
    const panel=document.createElement('details');panel.id='analysis-context-panel';panel.className='panel scope-disclosure';
    panel.open=['monitor','intel','horizon','decide','keyfindings'].includes(page);
    const make=(tag,value,parent)=>{const el=document.createElement(tag);el.textContent=value;parent.append(el);return el;};
    make('summary','Свързани анализи',panel);
    make('p','Тематично свързани разработки за допълнителен прочит.',panel).className='muted';
    const list=make('div','',panel);
    for(const entry of items.slice(0,6)){
      const line=make('div','',list);line.className='scope-evidence-row';
      const a=make('a',entry.title,line);a.className='context-link';a.href='analyses.html?id='+encodeURIComponent(entry.id);
      make('small',fmt(entry.date)+' · '+(entry.mass_type==='document'?'Документален анализ':entry.mass_type==='synthesis'?'Сравнителен анализ':'Стратегически анализ'),line);
      const finding=contextualAnalysis.findingPreview(entry);if(finding)make('p',finding.excerpt,line);
    }
    const a=make('a','Всички свързани анализи →',panel);a.className='context-link';a.href=scopeSelection?'analyses.html?'+new URLSearchParams(scopeSelection.entityIds?{contextEntities:scopeSelection.entityIds.join(',')}:{contextTopics:scopeSelection.topicIds.join(',')}).toString():'analyses.html?risks='+encodeURIComponent(ids.join(','));
    const fallback=page==='topic'?$('topic-analysis-fallback'):null;
    if(page==='topic'){const docs=make('a','Документи по темата →',panel);docs.className='context-link';docs.href='catalogue.html?topic='+encodeURIComponent(P.get('topic'));}
    if(fallback)fallback.replaceWith(panel);else $('main').append(panel);
  }catch(err){console.warn('STRATA analytical context unavailable',err);}
}
async function loadAnalyticalContext(){
  if(LAB||$('observatoryData'))return;
  try{
    if(!D.analysis_index&&!D.mass_index)return;
    const mod=await import('./analysis-context.mjs');
    contextualIndex=mod.buildIndex(analysisEntries(),ar(scopeCfg().topics),allMons());
    contextualAnalysis=mod;
    appendAnalyticalContext();
    appendFindingCards();
  }catch(err){console.warn('STRATA analytical context unavailable',err);}
}

// Source-linked qualitative evidence. Never mutates the monitor or forecast ledger.
let evidenceReview=[];
function showEvidenceReview(){
  if(LAB||!evidenceReview.length)return;
  $('review-20261216')?.remove();
  let ids=[],countries=[],topics=[];
  if(page==='monitor')ids=[monId];
  else if(page==='intel'){
    const a=analyticalSelection().slice().sort((x,y)=>(warnLevel(y)??-1)-(warnLevel(x)??-1)||(y.score||0)-(x.score||0));
    ids=[(a.find(x=>x.id===warnSel)||a[0])?.id];
  }else if(['risk','riskmatrix','horizon','decide'].includes(page)){
    ids=analyticalSelection().filter(m=>page!=='riskmatrix'||!(+P.get('band')&&+P.get('impact'))||(m.band===+P.get('band')&&m.impact===+P.get('impact'))).map(m=>m.id);
  }else if(page==='entity')countries=[ent];
  else if(page==='zones'){
    const c=countryKey(P.get('country')),z=P.get('zone');
    countries=c?[c]:z?Object.keys(geoEntities()).filter(k=>geoEntities()[k].group===z):ar(ar(D.public_scope?.regions).find(x=>x.id===P.get('region'))?.members);
  }else if(page==='topic')topics=[P.get('topic')];
  else if(page==='topics'){
    const g=P.get('group'),d=P.get('direction');
    topics=ar(scopeCfg().topics).filter(t=>(!g||t.group===g)&&(!d||ar(t.directions).includes(d))).map(t=>t.id);
  }else if(!['keyfindings','developments','briefs'].includes(page))return;
  const panel=document.createElement('section');
  panel.className='panel';panel.id='review-20261216';
  const add=(parent,tag,value)=>{const el=document.createElement(tag);el.textContent=value;parent.append(el);return el;};
  for(const item of evidenceReview){
    if(!item.risks.some(x=>ids.includes(x))&&!item.entities.some(x=>countries.includes(x))&&!item.topics.some(x=>topics.includes(x))&&!['keyfindings','developments','briefs'].includes(page))continue;
    if(!panel.children.length){
      add(panel,'h2','Основания и условия за преразглеждане');
      add(panel,'p','Анализ с изкуствен интелект без човешка проверка. Условията за наблюдение не са задействани предупреждения.');
    }
    const box=add(panel,'details','');box.className='scope-disclosure';
    add(box,'summary',item.title);
    const reviewed=item.reviewed_at||'2026-12-16';
    add(box,'p','Преглед от '+reviewed.split('-').reverse().join('.')+' г.');
    add(box,'p',item.effect);
    const sections={intel:'Наблюдение',horizon:'Прогнозна предпоставка',decide:'Сценарии и решение'};
    for(const k of [...new Set([page,'horizon','intel','decide'])]){
      if(!sections[k])continue;
      add(box,'strong',sections[k]);add(box,'p',item[k]);
    }
    const list=add(box,'ol','');
    for(const row of item.rows){
      const li=add(list,'li',row.text+' ');
      const a=add(li,'a',row.source+(item.reviewed_at?' · публикация ':' · ')+(row.date||'без дата')+' · '+row.locator);
      a.href=row.url;
      if(row.analysis_id)add(li,'a',' · Анализ в STRATA').href='analyses.html?id='+encodeURIComponent(row.analysis_id);
    }
  }
  if(panel.children.length)$('main').append(panel);
}
async function loadEvidenceReview(){
  try{
    const response=await fetch('review-20261216.json',{cache:'no-cache'});
    if(!response.ok)return;
    evidenceReview=await response.json();showEvidenceReview();
  }catch(error){console.warn('Прегледът на източниците е недостъпен.',error);}
}

function render() {
  const active = ['topic','topics'].includes(page)?'topics':['entities','entity','zones'].includes(page)?'zones' : ['monitor','riskmatrix'].includes(page)?'risk':['keyfindings','developments','brief'].includes(page)?'briefs':page;
  const front=page==='overview';
  document.body.classList.toggle('strategic-front-active',front);
  const navButton=([k,t,i])=>`<button data-go="${k}" class="${active===k?'active':''}" ${active===k?'aria-current="page"':''}>${icon(i)}${E(t)}</button>`;
  const primary=['risk','intel','horizon','decide','zones'];
  const compact=NAV.map(([k,t,i])=>[k,({zones:'Международна среда',briefs:'Анализи',risk:'Рискове',documents:'Библиотека',topics:'България'})[k]||t,i]);
  const unified=!!$('strata-header');
  $('nav').innerHTML=unified?'<details class="sf-menu"><summary aria-label="Основно меню"><span aria-hidden="true">☰</span> Меню</summary><div class="sf-menu-dropdown">'+[...primary,...compact.map(x=>x[0]).filter(k=>!primary.includes(k))].map(k=>navButton(compact.find(x=>x[0]===k))).join('')+'<a class="sf-menu-link" href="participation.html#institutions">'+icon('institution')+'България в институциите</a><a class="sf-menu-link" href="participation.html#programmes">'+icon('network')+'Програми и проекти</a></div></details>':NAV.map(navButton).join('')+'<a class="scope-participation-link" href="participation.html#institutions">'+icon('institution')+'България в институциите</a>';
  const back=page==='overview'?'':'<div class="scope-breadcrumb"><button data-go="overview">Начало</button><span aria-hidden="true">/</span><span>'+E(NAV.find(x=>x[0]===active)?.[1]||'Преглед')+'</span>'+(history.length?'<button data-back="1" class="scope-back">← Назад</button>':'')+'</div>';
  const modules=[['risk','Оценки на риска'],['intel','Ранно предупреждение'],['horizon','Прогнози'],['decide','Сценарии']];
  const subnav=!unified&&['risk','riskmatrix','monitor','intel','horizon','decide'].includes(page)?'<div class="scope-module-tabs" aria-label="Аналитични инструменти">'+modules.map(([k,t])=>{const q=new URLSearchParams({view:k});for(const key of ['focus','group','direction','risk'])if(P.get(key))q.set(key,P.get(key));return '<a href="index.html?'+E(q.toString())+'" '+(active===k?'aria-current="page"':'')+'>'+E(t)+'</a>';}).join('')+'</div>':'';
  const view = {overview,topics:topicsPage,topic:topicPage,zones:zonesPage, keyfindings:keyfindingsPage, developments:developmentsPage, riskmatrix:riskmatrixPage, resources:resourcesPage, risk: riskPage, monitor: () => monitorPage(monId), horizon: horizonPage, decide: decidePage, intel: intelPage, entities: entitiesPage, entity: () => entityPage(ent), treaties: treatiesPage, briefs: briefsPage, brief: () => briefPage(briefId), documents: documentsPage, about: aboutPage}[page] || overview;
  document.body.dataset.view=page;
  document.body.classList.toggle('strata-home', page === 'overview');
  document.body.classList.remove('approved-home-active');
  $('main').innerHTML = back + subnav + view() + contextualDashboard();
  appendAnalyticalContext();
  appendFindingCards();
  showEvidenceReview();
  if(page==='zones'&&P.get('country')&&!countryKey(P.get('country')))$('scopeCountrySearch')?.dispatchEvent(new Event('input',{bubbles:true}));
  document.title = `STRATA BULGARICA.AI · ${({overview: 'Начало',topics:'Теми и въпроси',topic:'Аналитичен въпрос',zones:'Международна среда', keyfindings:'Ключови изводи', developments:'Последни развития', riskmatrix:'Матрица на риска', resources:'Ресурси', risk: 'Наблюдение на рисковете', monitor: mon(monId)?.title || 'Монитор', horizon: 'Хоризонт', decide: 'Сценарии и възможни действия', intel: 'Ранно предупреждение', entities: 'Държави и ЕС', entity: name(ent), treaties: 'Международно право', briefs: 'Анализи', brief: 'Анализ', documents: 'Документи', about: 'За проекта'})[page] || ''}`;
}
const publicNavigation=()=>!LAB&&!$('observatoryData');
const publicRoutes=new Set(['overview','risk','intel','decide','treaties','briefs','brief','resources','about','keyfindings','developments','riskmatrix','entities','documents','horizon','topics','topic','zones','monitor','entity']);
function readPublicRoute(){
 const route=P.get('view');
 page=publicRoutes.has(route)?route:'overview';
 if(page==='monitor')monId=P.get('id');
 if(page==='entity')ent=P.get('id')||'BGR';
 if(page==='brief')briefId=P.get('id');
 if(page==='intel')warnSel=P.get('selection')||P.get('risk')||null;
 if(page==='documents'){docEnt=P.get('entity')||'ALL';docQ=P.get('q')||'';}
}
function savePublicRoute(mode='pushState'){
 if(!publicNavigation())return;
 const query=P.toString(),url=location.pathname+(query?'?'+query:'');
 if(mode==='pushState'&&location.pathname+location.search===url)return;
 window.history[mode]({strataDepth:history.length},'',url);
}
function go(p, opts = {}) {
  const prior={page,ent,briefId,monId,params:P.toString()};
  P=new URLSearchParams();
  if (p.startsWith('entity:')) { ent = p.slice(7); p = 'entity'; }
  if (opts.ent) ent = opts.ent; if (opts.brief) briefId = opts.brief; if (opts.mon) monId = opts.mon;
  page = p;
  if(publicNavigation()){
    if(p!=='overview')P.set('view',p);
    // Carry explicit filters only between related instruments in the shared menu.
    const instruments = ['risk','riskmatrix','intel','horizon','decide'];
    if (opts.menu && instruments.includes(prior.page) && instruments.includes(p) && p!==prior.page) {
      const previous = new URLSearchParams(prior.params);
      for (const key of ['focus','group','direction','risk']) {
        if (previous.get(key)) P.set(key, previous.get(key));
      }
    }
    if(p==='entity')P.set('id',ent);
    if(p==='monitor'&&monId)P.set('id',monId);
    if(p==='brief'&&briefId)P.set('id',briefId);
    if(p==='intel'&&opts.selection)P.set('selection',opts.selection);
    if(p==='documents'&&opts.entity)P.set('entity',opts.entity);
    if(prior.params!==P.toString()){history.push(prior);savePublicRoute();}
  }else history.push(prior);
  closeDrawer(); $('results').hidden = true; render(); window.scrollTo({top: 0, behavior: 'instant'});
}

function wire() {
  document.addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b) { if (!e.target.closest('.search')) $('results').hidden = true; return; }
    const d = b.dataset;
    if (d.go) { if (d.tool) toolTab = d.tool; if (d.wselgo) { warnSel = d.wselgo; intelTab = 'warn'; } go(d.go,{selection:d.wselgo,menu:!!b.closest('#nav')}); if (d.searchFocus) $('search').focus(); }
    else if ((LAB || d.wsel || d.print) && intelClick(d)) {}
    else if(d.topic){location.href=hrefTopic(d.topic);}
    else if(d.country){location.href='index.html?view=zones&country='+encodeURIComponent(d.country);}
    else if (d.entity) { $('search').value = ''; go('entity', {ent: d.entity}); }
    else if (d.brief) { $('search').value = ''; go('brief', {brief: d.brief}); }
    else if (d.mon) { $('search').value = ''; go('monitor', {mon: d.mon}); }
    else if (d.jump) { document.getElementById(d.jump)?.scrollIntoView({block:'start',behavior:'smooth'}); }
    else if (d.area) { areaF = d.area; render(); }
    else if (d.tool) { toolTab = d.tool; render(); }
    else if (d.dec) { decId = d.dec; render(); }
    else if (LAB && d.wreset) { weights = null; render(); }
    else if (LAB && d.evreset) { events.clear(); render(); }
    else if (d.nav) { navId = d.nav; const y = window.scrollY; render(); window.scrollTo(0, y); }
    else if (d.cell) { const [i, k] = d.cell.split('|'); cellDrawer(i, k); }
    else if (d.inst) { $('results').hidden = true; instDrawer(d.inst); }
    else if (d.doc) { const x = docs().find(z => z.id === d.doc); $('results').hidden = true; if (x) drawer(x.title, docCard(x)); }
    else if (d.docsFor) { docEnt = d.docsFor; docQ = ''; go('documents',{entity:d.docsFor}); }
    else if (d.export) exportBrief(d.export);
    else if (d.back) { if(publicNavigation()){window.history.back();return;}const p = history.pop(); if (p) { ({page, ent, briefId, monId} = p); P=new URLSearchParams(p.params||''); } render(); window.scrollTo(0, 0); }
    else if (b.id === 'close') closeDrawer();
    else if (b.id === 'brand') go('overview');
    else if (b.id === 'info' || b.id === 'method') go('about');
  });
  if(publicNavigation())window.addEventListener('popstate',e=>{P=new URLSearchParams(location.search);history.length=Number.isInteger(e.state?.strataDepth)?e.state.strataDepth:0;readPublicRoute();closeDrawer();$('results').hidden=true;render();window.scrollTo(0,0);});
  $('shade').addEventListener('click', closeDrawer);
  document.addEventListener('keydown', e => { if (e.key === 'Escape') { closeDrawer(); $('results').hidden = true; } });
  $('search').addEventListener('input', searchResults);
  document.addEventListener('input', e => { if(e.target.id==='scopeCountrySearch'){const q=norm(e.target.value),seen=new Set();document.querySelectorAll('[data-country-search]').forEach(x=>{const id=x.dataset.countryId,match=x.dataset.countrySearch.includes(q)&&(!q||!seen.has(id));x.hidden=!match;if(q&&match){seen.add(id);const d=x.closest('details');if(d)d.open=true;}});document.querySelectorAll('.scope-world').forEach(d=>{d.hidden=!!q&&![...d.querySelectorAll('[data-country-search]')].some(x=>!x.hidden);});const status=$('countrySearchStatus');if(status){status.hidden=!q;status.textContent=seen.size?'Намерени държави и организации: '+seen.size:'Няма съвпадения. Променете търсенето.';}} if (e.target.id === 'docQ') { docQ = e.target.value; const pos = e.target.selectionStart; render(); const el = $('docQ'); el.focus(); el.setSelectionRange(pos, pos); } });
  document.addEventListener('submit', e => { if (LAB && e.target.dataset?.form) { e.preventDefault(); intelSubmit(e.target); } });
  document.addEventListener('change', e => { const t = e.target, y = window.scrollY;
    if (t.id === 'docEnt') { docEnt = t.value; render(); }
    else if (LAB && t.id === 'wsImport' && t.files?.[0]) wsImport(t.files[0]);
    else if (LAB && t.dataset.ind) { const [mid, i] = t.dataset.ind.split(':'), m = mon(mid); if (t.value === m.indicators[+i].status) delete WS.indicators[t.dataset.ind]; else WS.indicators[t.dataset.ind] = t.value; wsSave(); render(); window.scrollTo(0, y); }
    else if (LAB && t.dataset.event) { t.checked ? events.add(t.dataset.event) : events.delete(t.dataset.event); render(); window.scrollTo(0, y); }
    else if (LAB && t.dataset.check) { t.checked ? checks.add(t.dataset.check) : checks.delete(t.dataset.check); } });
  document.addEventListener('input', e => { const k = e.target.dataset?.weight; if (!LAB || !k) return; weights[k] = +e.target.value; e.target.nextElementSibling.textContent = e.target.value;
    const ds = ar(TL().decisions), d = ds.find(x => x.id === decId) || ds[0]; if (d) $('decResult').innerHTML = decisionResult(d); });
}

// The site is static; refresh after a new verified Pages publication without reloading the page.
const snapshotInputs=[['external_indicators','external-indicators.json'],['thematic_assessments','thematic-assessments.json'],['public_scope','observation-zones.json'],['world_coverage','data/coverage.json'],['catalogue_index','data/catalogue/index.json'],['analysis_index','data/analyses/index.json'],['mass_index','data/mass/index.json'],['strategic_topics','strategic-topics.json']];
let publishedRevision=null,refreshBusy=false;
const getFresh=async path=>{const r=await fetch(path,{cache:'no-store'});if(!r.ok)throw Error(r.status);return r.json();};
async function refreshPublishedAnalyses(){
  if(LAB||$('observatoryData')||refreshBusy||document.visibilityState==='hidden')return;
  refreshBusy=true;
  try{
    const before=await getFresh('revision.json');
    if(typeof before.revision!=='string'||before.revision===publishedRevision)return;
    const [snapshot,...extras]=await Promise.all([getFresh('data/observatory.json'),...snapshotInputs.map(([,path])=>getFresh(path))]);
    const after=await getFresh('revision.json');
    if(before.revision!==after.revision)return;
    const next={...snapshot,...Object.fromEntries(snapshotInputs.map(([key],i)=>[key,extras[i]]))};
    if(next.analysis_index?.schema!=='strata.analyses/1'||next.mass_index?.schema!=='strata.mass/1'||next.strategic_topics?.schema!=='strata.strategic-topics/1'||!Array.isArray(next.analysis?.risk_register||next.analysis?.monitors))return;
    const mod=contextualAnalysis||await import('./analysis-context.mjs');
    const risks=next.analysis.risk_register?.length?next.analysis.risk_register:next.analysis.monitors;
    const index=mod.buildIndex([...next.analysis_index.entries,...publicMassEntries(next.mass_index)],next.strategic_topics.topics,risks);
    const y=window.scrollY;
    D=next;contextualAnalysis=mod;contextualIndex=index;publishedRevision=after.revision;render();window.scrollTo(0,y);
  }catch(err){/* A publication in progress or offline browser leaves the previous complete view intact. */}
  finally{refreshBusy=false;}
}
// Refresh the empirical scale independently of the analytical snapshot.
let corpusRefreshBusy=false;
async function refreshCorpusScale(){
  if(LAB||$('observatoryData')||corpusRefreshBusy||document.visibilityState==='hidden')return;
  corpusRefreshBusy=true;
  try{
    const next=await getFresh('data/catalogue/index.json');
    const n=next.unique_urls, old=D.catalogue_index?.unique_urls;
    if(!Number.isInteger(n)||n<=0||n===old)return;
    const card=document.querySelector('.sf-corpus');
    D.catalogue_index=next;
    if(!card)return;
    const focused=card.contains(document.activeElement);
    const href=focused?document.activeElement.getAttribute('href'):null;
    const previous=card.querySelector('.sf-flight svg circle:last-of-type');
    const fromX=Number(previous?.getAttribute('cx')),fromY=Number(previous?.getAttribute('cy'));
    card.outerHTML=frontEditionCorpus();
    const fresh=document.querySelector('.sf-corpus');
    if(href)Array.from(fresh.querySelectorAll('a')).find(a=>a.getAttribute('href')===href)?.focus({preventScroll:true});
    const marker=fresh.querySelector('.sf-flight svg circle:last-of-type');
    if(marker&&previous&&Number.isFinite(fromX)&&Number.isFinite(fromY)&&!window.matchMedia('(prefers-reduced-motion: reduce)').matches){
      const dx=fromX-Number(marker.getAttribute('cx')),dy=fromY-Number(marker.getAttribute('cy'));
      fresh.querySelectorAll('.sf-flight svg circle').forEach(el=>el.animate([{transform:'translate('+dx+'px,'+dy+'px)'},{transform:'translate(0px,0px)'}],{duration:1100,easing:'ease-out'}));
      fresh.querySelector('.sf-flight strong')?.animate([{opacity:.55},{opacity:1}],{duration:850});
    }
  }catch(err){/* Keep last valid catalogue count on network failure. */}
  finally{corpusRefreshBusy=false;}
}
async function init() {
  try {
    const emb = $('observatoryData');
    D = emb ? JSON.parse(emb.textContent) : await fetch('data/observatory.json', {cache: 'no-store'}).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); });
  } catch (err) {
    $('main').innerHTML = empty('Информацията временно не е достъпна.');
    return;
  }
  if (!$('observatoryData')) { try { const r=await fetch('strategic-topics.json',{cache:'no-cache'}); if(r.ok){const cfg=await r.json();if(cfg.schema==='strata.strategic-topics/1')D.strategic_topics=cfg;} } catch {} }
  if(!$('observatoryData')) {
  const inputs=[['external_indicators','external-indicators.json'],['thematic_assessments','thematic-assessments.json'],['public_scope','observation-zones.json'],['world_coverage','data/coverage.json'],['catalogue_index','data/catalogue/index.json'],['analysis_index','data/analyses/index.json'],['mass_index','data/mass/index.json']];
  await Promise.all(inputs.map(async ([key,path])=>{try{const r=await fetch(path,{cache:'no-cache'});if(r.ok)D[key]=await r.json();}catch{}}));
 }
 const footer = document.querySelector('footer span'); if (footer) footer.textContent = 'STRATA BULGARICA.AI · д-р Г. Бакьов · авторска научноприложна разработка';
  try {
    const route = new URLSearchParams(location.search).get('view');
    readPublicRoute();
    if(publicNavigation()){history.length=Number.isInteger(window.history.state?.strataDepth)?window.history.state.strataDepth:0;window.history.replaceState({strataDepth:history.length},'',location.href);}
    if (LAB) wsLoad(); wire(); render();
    void loadAnalyticalContext();
    if(!LAB)void loadEvidenceReview();
    if(!LAB&&!$('observatoryData')){
      setInterval(refreshPublishedAnalyses,60000);
      setInterval(refreshCorpusScale,30000);
      void refreshCorpusScale();
      document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='visible'){void refreshCorpusScale();void refreshPublishedAnalyses();}});
    }
    if(location.hash){const target=document.getElementById(decodeURIComponent(location.hash.slice(1)));if(target)target.scrollIntoView({block:'start'});}
  } catch (err) { console.error('STRATA interface:', err); $('main').innerHTML = empty('Интерфейсът не може да бъде зареден. Моля, презаредете страницата.'); }
}
init();
})();
