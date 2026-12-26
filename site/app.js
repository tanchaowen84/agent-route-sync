// Only a local bookmark can select the section. Never forward queries or arbitrary fragments.
const home = document.querySelector('link[rel="canonical"]').href;
const aliases = new Map([
  ['start', 'readme'], ['page-name', 'readme'], ['setup', 'agent-prompt'],
  ['get-prompt', 'agent-prompt'], ['copy-prompt', 'agent-prompt'], ['manual', 'agent-prompt'],
  ['setup-title', 'agent-prompt'], ['manual-title', 'agent-prompt'],
  ['file-hint', 'rule-subscriptions'], ['format', 'rule-subscriptions'],
  ['catalog-data', 'rule-subscriptions'], ['theme', 'readme'], ['toast', 'readme'],
  ['catalog', 'rule-subscriptions'], ['rules-title', 'rule-subscriptions'],
  ['agent-address', 'rule-subscriptions'], ['files', 'rule-subscriptions'],
  ['rows', 'rule-subscriptions'], ['guide', 'rule-subscriptions'], ['checks', 'browser-checks'],
  ...['mihomo', 'surge', 'shadowrocket', 'sing-box'].map(id => ['tab-' + id, id]),
]);
const sections = ['about', 'agentroute', 'agent-prompt', 'rule-subscriptions', 'browser-checks',
  'test-results', 'updates', 'english', 'mihomo', 'surge', 'shadowrocket', 'sing-box',
  '让我的-agent-接入', '按客户端拿规则', '记得经常更新', '反馈问题', '快速开始', '规则直链',
  '浏览器防护与验收', '更新状态', '问题反馈'];
let id = '';
try { id = decodeURIComponent(location.hash.slice(1)); } catch { /* malformed bookmark */ }
location.replace(home + '#' + (aliases.get(id) || (sections.includes(id) ? id : 'readme')));
