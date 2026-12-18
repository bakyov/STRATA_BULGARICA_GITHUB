'use strict';
const byId = id => document.getElementById(id);
const menu = document.querySelector('.menu');
const nav = byId('primary');
function toggleMenu(show) {
  nav.classList.toggle('expanded', show);
  menu.setAttribute('aria-expanded', String(show));
  menu.textContent = show ? 'Close' : 'Menu';
}
menu.hidden = false;
document.documentElement.classList.add('enhanced');
menu.addEventListener('click', () => toggleMenu(!nav.classList.contains('expanded')));
nav.addEventListener('click', event => { if(event.target.closest('a')) toggleMenu(false); });
document.addEventListener('keydown', event => {
  if (event.key === 'Escape' && nav.classList.contains('expanded')) {
    toggleMenu(false);
    menu.focus();
  }
});
function updateNavigation() {
  const target = location.hash.startsWith('#brief-') ? '#assessments' : location.hash || '#home';
  for (const link of nav.querySelectorAll('a')) {
    if (link.hash === target) link.setAttribute('aria-current','location');
    else link.removeAttribute('aria-current');
  }
  if (/^#brief-[0-2]$/.test(location.hash)) {
    const article = byId(location.hash.slice(1));
    article.focus({preventScroll: true});
    article.scrollIntoView();
  }
}
window.addEventListener('hashchange', updateNavigation);
const buttons = document.querySelectorAll('[data-chart]');
function compareIndicators(name){
  for(const button of buttons) {
    const selected = name === button.dataset.chart;
    button.setAttribute('aria-pressed',String(selected));
    byId(button.dataset.chart).hidden = !selected;
  }
}
document.querySelector('.toggle').hidden = false;
for(const button of buttons) button.addEventListener('click', () => compareIndicators(button.dataset.chart));
compareIndicators('deficit');

function download(name, text, mime = 'text/plain') {
  const link = document.createElement('a');
  const url = URL.createObjectURL(new Blob([text],{type:mime+';charset=utf-8'}));
  link.href = url;
  link.download = name;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
}
const counterpart = byId('counterpart');
const cards = Array.from(document.querySelectorAll('[data-issue]'));
function selectCard() {
  cards.forEach((card, i) => {card.hidden = i !== counterpart.selectedIndex;});
}
selectCard();
counterpart.addEventListener('change',selectCard);
byId('save-note').hidden = false;
byId('save-note').addEventListener('click', () => {
  const i = counterpart.selectedIndex;
  const article = byId('brief-' + i);
  const links = Array.from(article.querySelectorAll('.references a'), link => link.textContent + '\n' + link.href);
  download('Sofia-meeting-note.txt',[
    'STRATA BULGARICA | Meeting note | 18 December 2026 | Unsigned extract',
    counterpart.value, cards[i].querySelector('h3').textContent, cards[i].querySelector('p').textContent,
    'Assessment',article.querySelectorAll('dd')[1].textContent,
    'Confidence',article.querySelectorAll('dd')[3].textContent,
    'Public records',...links
  ].join('\n\n'));
});
updateNavigation();

const request = byId('request');
const submit = request.querySelector('button');
const confirmation = byId('confirmation');
let connected = false;
async function detectPortal(){
  try {
    if (!/^https?:$/.test(location.protocol) || location.hostname.endsWith('.chatgpt.site') ||
        !['/','/index.html','/research.html'].includes(location.pathname)) return;
    const response = await fetch('/health',{cache:'no-store',redirect:'error',signal:AbortSignal.timeout(3500)});
    if (!response.ok) return;
    const status = await response.json();
    if (status.status !== 'ok' || status.service !== 'strata') return;
    connected = true;
    byId('mode').textContent = 'Your request will be stored in this installation for review by the administrator. No account is created automatically.';
    submit.textContent = 'Submit request';
    byId('portal-info').textContent = 'For readers and administrators with an active account.';
    byId('local-login').hidden = false;
    for(const a of document.querySelectorAll('.signin')) a.href = '/portal';
  } catch {
    // The standalone edition only prepares a local file.
  } finally {
    submit.disabled = false;
  }
}
request.addEventListener('submit',async event => {
  event.preventDefault();
  if (submit.disabled || !request.reportValidity()) return;
  const values = Object.fromEntries(new FormData(request));
  if(!connected) {
    download('STRATA-access-request.txt',[
      'STRATA BULGARICA | Institutional access request',values.institution,values.email,
      values.plan,values.note,'This draft has not been submitted.'
    ].join('\n\n'));
    confirmation.textContent = 'A local draft was prepared. No request has been submitted.';
    return;
  }
  submit.disabled = true;
  confirmation.textContent = 'Submitting…';
  try {
    const response = await fetch('/api/access',{
      method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(values),redirect:'error',
      signal:AbortSignal.timeout(12000)
    });
    const data = await response.json();
    if(response.ok && data.ok === true) {
      request.reset();
      confirmation.textContent = 'Request received for review. No payment has been taken.';
    } else confirmation.textContent = data.error || 'The service could not accept this request.';
  } catch {
    confirmation.textContent = 'Receipt could not be confirmed. Please check with your administrator before submitting again.';
  } finally {submit.disabled = false;}
});
detectPortal();
for(const link of document.querySelectorAll('a[download]')) {
  link.addEventListener('click', async event => {
    if(location.protocol === 'file:' || event.ctrlKey || event.metaKey || event.shiftKey) return;
    event.preventDefault();
    try {
      const [html, css] = await Promise.all([link.href,'extract.css'].map(async url => {
        const response = await fetch(url,{redirect:'error'});
        if(!response.ok) throw new Error('Sample unavailable.');
        return response.text();
      }));
      const page = new DOMParser().parseFromString(html, 'text/html');
      const style = page.createElement('style');
      style.textContent = css;
      page.head.querySelectorAll('link').forEach(l => l.remove());
      page.head.append(style);
      page.querySelectorAll('a[href^="index.html"]').forEach(a => a.replaceWith(a.textContent));
      download(link.getAttribute('href'), '<!doctype html>\n' + page.documentElement.outerHTML, 'text/html');
    } catch {location.assign(link.href);}
  });
}

