/** Offline browser acceptance for the real CraftLink client Web UI. */
import fs from 'node:fs';
import path from 'node:path';

const cdp = process.env.CDP_URL || 'http://127.0.0.1:9222';
const preview = JSON.parse(fs.readFileSync('logs/client-web-preview.json', 'utf8'));
const output = path.resolve('logs/client-web-browser-audit.json');
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const targets = await (await fetch(`${cdp}/json/list`)).json();
const target = targets.find((item) => item.type === 'page' && item.url.includes(`127.0.0.1:${preview.port}`))
  || targets.find((item) => item.type === 'page');
if (!target) throw new Error('No Chromium page target found');

const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((resolve, reject) => {
  ws.addEventListener('open', resolve, { once: true });
  ws.addEventListener('error', reject, { once: true });
});
let sequence = 0;
const pending = new Map();
const exceptions = [];
ws.addEventListener('message', (event) => {
  const message = JSON.parse(event.data);
  if (message.id && pending.has(message.id)) {
    const item = pending.get(message.id);
    pending.delete(message.id);
    if (message.error) item.reject(new Error(JSON.stringify(message.error)));
    else item.resolve(message.result);
  }
  if (message.method === 'Runtime.exceptionThrown') {
    exceptions.push(message.params.exceptionDetails?.exception?.description || message.params.exceptionDetails?.text || 'Browser exception');
  }
});
function send(method, params = {}) {
  const id = ++sequence;
  return new Promise((resolve, reject) => {
    pending.set(id, { resolve, reject });
    ws.send(JSON.stringify({ id, method, params }));
  });
}
async function evaluate(expression) {
  const result = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
  if (result.exceptionDetails) throw new Error(result.exceptionDetails.exception?.description || result.exceptionDetails.text);
  return result.result.value;
}

await send('Page.enable');
await send('Runtime.enable');
await send('Page.bringToFront');
await send('Page.navigate', { url: preview.url });
await sleep(1000);

const pages = ['home', 'rooms', 'network', 'logs', 'settings'];
const viewports = [
  { name: 'desktop', width: 1440, height: 960 },
  { name: 'laptop', width: 1138, height: 800 },
  { name: 'tablet', width: 768, height: 1024 },
  { name: 'mobile', width: 390, height: 844 },
  { name: 'minimum', width: 320, height: 740 },
];
const results = [];
for (const viewport of viewports) {
  await send('Emulation.setDeviceMetricsOverride', {
    width: viewport.width, height: viewport.height, deviceScaleFactor: 1, mobile: viewport.width <= 480,
  });
  for (const page of pages) {
    await evaluate(`document.querySelector('.nav-link[data-page-target="${page}"]').click()`);
    await sleep(120);
    const metrics = await evaluate(`(() => {
      const active = document.querySelector('.page:not([hidden])');
      return {
        page: active?.dataset.page,
        title: document.title,
        width: innerWidth,
        scrollWidth: document.documentElement.scrollWidth,
        rules: [...document.styleSheets].reduce((count, sheet) => {
          try { return count + sheet.cssRules.length; } catch (_error) { return count; }
        }, 0),
        theme: document.documentElement.dataset.theme,
        nav: (() => { const r = document.querySelector('.studio-nav').getBoundingClientRect(); return { top:r.top,bottom:r.bottom,width:r.width,position:getComputedStyle(document.querySelector('.studio-nav')).position }; })(),
        dock: (() => { const r = document.querySelector('.action-dock').getBoundingClientRect(); return { top:r.top,bottom:r.bottom,width:r.width }; })(),
        headerVisible: document.querySelector('.studio-header').getBoundingClientRect().height > 0,
        drawerOpen: document.body.classList.contains('drawer-open'),
        statusItems: document.querySelectorAll('.status-item').length,
        statusGroups: document.querySelectorAll('.status-group').length,
        roomRows: document.querySelectorAll('#rooms-body tr').length,
        roomHeaderCells: document.querySelectorAll('#rooms-head th').length,
        roomBodyCells: document.querySelector('#rooms-body tr')?.cells.length || 0,
        roomTableOverflow: document.querySelector('.rooms-table-scroll').scrollWidth > document.querySelector('.rooms-table-scroll').clientWidth + 1,
        roomScrollClient: document.querySelector('.rooms-table-scroll').clientWidth,
        roomScrollWidth: document.querySelector('.rooms-table-scroll').scrollWidth,
        roomCommandHeight: document.querySelector('.rooms-command').getBoundingClientRect().height,
        homeRoomFields: [...document.querySelectorAll('.room-detail dt')].map(n => n.textContent),
        homeRoomRawFields: [...document.querySelectorAll('.room-detail dt')].map(n => n.textContent).filter(t => /[a-z_]{3,}/.test(t)),
        homeRoleLine: document.querySelector('.room-role-line')?.textContent || '',
        stageBalance: (() => {
          const a = document.querySelector('.connection-card')?.getBoundingClientRect();
          const b = document.querySelector('.room-control-card')?.getBoundingClientRect();
          if (!a || !b) return 0;
          return Math.abs(a.height - b.height);
        })(),
        stageSideBySide: (() => {
          const a = document.querySelector('.connection-card')?.getBoundingClientRect();
          const b = document.querySelector('.room-control-card')?.getBoundingClientRect();
          if (!a || !b) return false;
          return Math.abs(a.y - b.y) < 4 && b.x > a.x;
        })(),
        connectionRows: document.querySelectorAll('#connections-list .connection-card').length,
        statusLabels: document.querySelectorAll('#status-grid .status-item-label').length,
        statusLabelFont: getComputedStyle(document.querySelector('#status-grid .status-item-label') || document.body).fontSize,
        logLength: document.querySelector('#log-output').textContent.length,
        forms: document.querySelectorAll('form').length,
        visibleButtons: [...document.querySelectorAll('.page:not([hidden]) button')].filter(b => b.getBoundingClientRect().width > 0).length,
        undersizedControls: [...document.querySelectorAll('.page:not([hidden]) button, .page:not([hidden]) a, .page:not([hidden]) input, .page:not([hidden]) select')]
          .filter(el => {
            const r = el.getBoundingClientRect();
            return r.width > 0 && r.height > 0 && el.type !== 'checkbox' && (r.width < 30 || r.height < 30);
          }).map(el => ({ tag:el.tagName, id:el.id, width:el.getBoundingClientRect().width, height:el.getBoundingClientRect().height })),
        tokenInURL: location.href.includes('token='),
      };
    })()`);
    const failures = [];
    if (metrics.page !== page) failures.push(`wrong active page ${metrics.page}`);
    if (metrics.scrollWidth > metrics.width + 1) failures.push(`overflow ${metrics.scrollWidth}>${metrics.width}`);
    if (metrics.rules < 250) failures.push(`CSS incomplete ${metrics.rules}`);
    if (metrics.undersizedControls.length) failures.push(`undersized controls: ${JSON.stringify(metrics.undersizedControls)}`);
    if (metrics.tokenInURL) failures.push('capability token left in URL');
    if (page === 'rooms' && metrics.roomRows !== 3) failures.push('room fixture rows missing');
    if (page === 'rooms' && (metrics.roomHeaderCells !== 6 || metrics.roomBodyCells !== 6)) failures.push(`room column mismatch ${metrics.roomHeaderCells}/${metrics.roomBodyCells}`);
    if (page === 'rooms' && metrics.roomTableOverflow) failures.push(`room table/card overflows its container (${metrics.roomScrollWidth}>${metrics.roomScrollClient})`);
    if (page === 'rooms' && metrics.roomCommandHeight > (viewport.width <= 480 ? 320 : 220)) failures.push(`room command area too tall ${metrics.roomCommandHeight}`);
    if (page === 'network' && (metrics.statusLabels < 10 || parseFloat(metrics.statusLabelFont) > 14)) failures.push('status label typography missing');
    if (page === 'network' && metrics.statusGroups !== 3) failures.push('status groups missing');
    if (page === 'home' && metrics.homeRoomRawFields.length) failures.push(`raw room fields leaked: ${metrics.homeRoomRawFields.join(',')}`);
    if (page === 'home' && metrics.homeRoomFields.length > 6) failures.push(`too many room fields: ${metrics.homeRoomFields.length}`);
    if (page === 'home' && metrics.stageSideBySide && metrics.stageBalance > 40) failures.push(`home stage imbalance ${metrics.stageBalance}`);
    if (page === 'network' && (metrics.statusItems < 10 || metrics.connectionRows !== 2)) failures.push('network details missing');
    if (page === 'logs' && metrics.logLength < 50) failures.push('logs missing');
    if (page === 'settings' && metrics.forms < 5) failures.push('settings forms missing');
    if (!metrics.headerVisible) failures.push('studio header missing');
    if (viewport.width > 960 && metrics.nav.position === 'fixed') failures.push('desktop navigation should be in header');
    if (viewport.width <= 960 && (metrics.nav.position !== 'fixed' || metrics.nav.bottom < viewport.height - 100)) failures.push('mobile bottom navigation missing');
    if (metrics.dock.width <= 0 || metrics.dock.bottom > metrics.nav.top + 1 && viewport.width <= 960) failures.push('action dock overlaps mobile navigation');
    results.push({ viewport: viewport.name, page, ...metrics, failures });
  }
}

// Mobile bottom navigation and the separate action dock must both remain usable.
await send('Emulation.setDeviceMetricsOverride', { width: 390, height: 844, deviceScaleFactor: 1, mobile: true });
await evaluate(`document.querySelector('.nav-link[data-page-target="home"]').click()`);
const navigation = await evaluate(`(() => {
  const nav = document.querySelector('.studio-nav');
  const dock = document.querySelector('.action-dock');
  const nr = nav.getBoundingClientRect();
  const dr = dock.getBoundingClientRect();
  return { position:getComputedStyle(nav).position, navTop:nr.top, dockBottom:dr.bottom,
           home:document.querySelector('.page:not([hidden])').dataset.page,
           overflow:document.documentElement.scrollWidth > innerWidth + 1 };
})()`);

// Member dialog uses real action/API and fixture rows.
await evaluate(`document.querySelector('[data-action="show_members"]').click()`);
await sleep(1500);
const members = await evaluate(`({open:document.querySelector('#members-dialog').open,rows:document.querySelectorAll('#members-body tr').length,kicks:document.querySelectorAll('#members-body [data-action="kick_member"]').length})`);
await evaluate(`document.querySelector('[data-members-close]').click()`);

// Login is a Web dialog, not a native window.
await evaluate(`document.querySelector('.nav-link[data-page-target="settings"]').click(); document.querySelector('#login-open').click()`);
const login = await evaluate(`({open:document.querySelector('#login-dialog').open,passwordType:document.querySelector('#login-password').type,host:document.querySelector('#login-host').value})`);
await evaluate(`document.querySelector('#login-dialog [data-dialog-close]').click()`);

// Language and theme actions persist through the actual controller.
await evaluate(`document.querySelector('#language-select').value='en'; document.querySelector('#language-select').dispatchEvent(new Event('change',{bubbles:true}))`);
await sleep(1800);
const english = await evaluate(`({lang:document.documentElement.lang,title:document.querySelector('#settings-title').textContent})`);
await evaluate(`document.querySelector('#theme-select').value='light'; document.querySelector('#theme-select').dispatchEvent(new Event('change',{bubbles:true}))`);
await sleep(1800);
const light = await evaluate(`({theme:document.documentElement.dataset.theme,bg:getComputedStyle(document.body).backgroundColor})`);
await evaluate(`document.querySelector('#language-select').value='zh'; document.querySelector('#language-select').dispatchEvent(new Event('change',{bubbles:true})); document.querySelector('#theme-select').value='dark'; document.querySelector('#theme-select').dispatchEvent(new Event('change',{bubbles:true}))`);
await sleep(700);

await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 960, deviceScaleFactor: 1, mobile: false });
await evaluate(`document.querySelector('.nav-link[data-page-target="logs"]').click(); document.querySelector('#download-logs').click()`);
await sleep(400);

const failures = results.flatMap((item) => item.failures.map((failure) => `${item.viewport}/${item.page}: ${failure}`));
if (navigation.position !== 'fixed' || navigation.dockBottom > navigation.navTop + 1 || navigation.home !== 'home' || navigation.overflow) failures.push('mobile navigation or action dock');
if (!members.open || members.rows !== 3 || members.kicks < 1) failures.push('member dialog or kick controls');
if (!login.open || login.passwordType !== 'password' || !login.host) failures.push('login dialog');
if (english.lang !== 'en' || !english.title.includes('Settings')) failures.push('English rendering');
if (light.theme !== 'light') failures.push('light theme');

const report = {
  generatedAt: new Date().toISOString(),
  matrix: results,
  interactions: { navigation, members, login, english, light },
  exceptions,
  failures,
  ok: failures.length === 0 && exceptions.length === 0,
};
fs.writeFileSync(output, JSON.stringify(report, null, 2) + '\n');

// Always close the preview cleanly through the real endpoint.
try {
  await evaluate(`fetch('/api/shutdown',{method:'POST',headers:{'Content-Type':'application/json','X-CraftLink-Token':sessionStorage.getItem('craftlink.webui.token')},body:'{}'}).then(r=>r.status)`);
} catch (_error) { /* cleanup is best effort */ }
ws.close();
console.log(JSON.stringify({ ok: report.ok, checks: results.length, failures, exceptions, output }, null, 2));
process.exit(report.ok ? 0 : 1);
