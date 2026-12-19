'use strict';
const db = JSON.parse(document.getElementById('catalog-data').textContent);
const $ = (s) => document.querySelector(s),
  many = (s) => Array.from(document.querySelectorAll(s));
const root = document.documentElement,
  tabs = many('[role="tab"]'),
  setup = $('#setup'),
  manual = $('#manual'),
  notice = $('#toast');
function theme(dark) {
  root.dataset.theme = dark ? 'dark' : 'light';
  $('#theme use').setAttribute('href', dark ? '#sun' : '#moon');
}
theme(matchMedia('(prefers-color-scheme: dark)').matches);
$('#theme').onclick = () => theme(root.dataset.theme !== 'dark');
const sym = { DIRECT: 'direct-icon', PROXY: 'proxy-icon', REJECT: 'reject-icon' };
const explain = {
  mihomo: 'Mihomo 和 Clash Meta 使用 YAML。WebRTC 防护单独使用 classical 格式。',
  surge: 'Surge 使用 LIST 规则集。纯域名集等其他格式可在公开索引中查看。',
  shadowrocket: '小火箭与 Surge 共用 LIST。远程加载及实际拦截仍需真机验证。',
  'sing-box': 'sing-box 使用 JSON 源规则。编译版 SRS 和 DNS 辅助规则可在公开索引中查看。',
};
function external(a) {
  a.target = '_blank';
  a.rel = 'noopener noreferrer';
}
many('a[href^="https://"]').forEach(external);
let timer;
const pending = new WeakMap();
function flash(el, label) {
  clearTimeout(timer);
  if (!setup.open) {
    notice.textContent = label;
    timer = setTimeout(() => (notice.textContent = ''), 2200);
  }
  clearTimeout(pending.get(el));
  const icon = el.querySelector('use'),
    t = el.querySelector('span');
  if (!t.dataset.original) t.dataset.original = t.textContent;
  t.textContent = '已复制';
  icon.setAttribute('href', '#check');
  el.setAttribute('aria-label', label);
  pending.set(
    el,
    setTimeout(() => {
      icon.setAttribute('href', '#copy');
      t.textContent = t.dataset.original;
      el.setAttribute('aria-label', el.dataset.action || t.textContent);
    }, 2000),
  );
}
async function copyValue(raw, el, label) {
  try {
    await navigator.clipboard.writeText(raw);
  } catch (e) {
    const box = manual.querySelector('textarea');
    box.value = raw;
    manual.showModal();
    box.focus();
    box.select();
    box.setSelectionRange(0, raw.length);
    return;
  }
  flash(el, label);
}
function make(tag, cls, value) {
  const x = document.createElement(tag);
  if (cls) x.className = cls;
  if (value !== undefined) x.textContent = value;
  return x;
}
function symbol(id) {
  const ns = 'http://www.w3.org/2000/svg',
    s = document.createElementNS(ns, 'svg'),
    u = document.createElementNS(ns, 'use');
  s.setAttribute('class', 'ic');
  s.setAttribute('aria-hidden', 'true');
  u.setAttribute('href', '#' + id);
  s.append(u);
  return s;
}
function choose(b) {
  const key = b.dataset.client,
    obj = db[key];
  tabs.forEach((el) => {
    el.setAttribute('aria-selected', String(el === b));
    el.tabIndex = el === b ? 0 : -1;
  });
  $('#files').setAttribute('aria-labelledby', b.id);
  $('#guide').href = obj.docs;
  $('#file-hint').textContent = explain[key];
  $('#format').textContent = obj.ext + ' 文件';
  const container = $('#rows');
  container.replaceChildren();
  for (const entry of obj.rules) {
    const row = make('div', 'route');
    row.dataset.id = entry.id;
    const state = make('div', 'state ' + entry.action, entry.action);
    state.prepend(symbol(sym[entry.action]));
    const file = make('a', 'file', entry.file);
    file.href = entry.url;
    external(file);
    file.append(symbol('external'));
    const btn = make('button', 'row-action');
    const label = '复制 ' + entry.file + ' 地址';
    btn.dataset.action = label;
    btn.setAttribute('aria-label', label);
    btn.title = label;
    btn.append(symbol('copy'), make('span', '', '复制'));
    btn.onclick = () => copyValue(entry.url, btn, entry.file + ' 地址已复制');
    row.append(make('span', 'serial', entry.order), make('h3', '', entry.name), state, file, btn);
    container.append(row);
  }
  const agent = $('#agent-address');
  clearTimeout(pending.get(agent));
  agent.querySelector('span').textContent = '复制 Agent 格式入口';
  agent.querySelector('use').setAttribute('href', '#copy');
  agent.dataset.action = '复制 ' + b.textContent.trim() + ' 的 Agent 格式入口';
  agent.setAttribute('aria-label', agent.dataset.action);
  agent.title = obj.agent;
  agent.onclick = () => copyValue(obj.agent, agent, '已复制 ' + b.textContent.trim() + ' 格式入口');
}
tabs.forEach((b, n) => {
  b.onclick = () => choose(b);
  b.onkeydown = (e) => {
    const k = {
      ArrowLeft: (n + tabs.length - 1) % tabs.length,
      ArrowRight: (n + 1) % tabs.length,
      Home: 0,
      End: tabs.length - 1,
    }[e.key];
    if (k !== undefined) {
      e.preventDefault();
      tabs[k].focus();
      choose(tabs[k]);
    }
  };
});
choose(tabs[0]);
$('#get-prompt').onclick = () => {
  setup.showModal();
  setup.querySelector('pre').scrollTop = 0;
};
$('#copy-prompt').onclick = () =>
  copyValue(setup.querySelector('pre').textContent, $('#copy-prompt'), '完整提示词已复制');
many('dialog').forEach((d) => {
  d.querySelector('.close').onclick = () => d.close();
  d.addEventListener('click', (e) => {
    if (e.target !== d) return;
    const r = d.getBoundingClientRect();
    if (e.clientY < r.top || e.clientY > r.bottom || e.clientX < r.left || e.clientX > r.right)
      d.close();
  });
});
if (typeof setup.showModal === 'function') root.classList.add('interactive');
