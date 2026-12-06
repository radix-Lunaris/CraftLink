/** Browser-level smoke audit for the CraftLink UI preview.
 *
 * Uses only Node's built-in WebSocket and the local Chromium CDP endpoint;
 * no npm packages are required. Run ui_preview.py + PHP's built-in server and
 * launch the research browser first.
 */
import fs from 'node:fs';
import path from 'node:path';

const cdp = process.env.CDP_URL || 'http://127.0.0.1:9222';
const base = process.env.PREVIEW_URL || 'http://127.0.0.1:8765/index.php';
const output = path.resolve(process.env.AUDIT_OUT || 'logs/ui-browser-audit.json');
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

const targets = await (await fetch(`${cdp}/json/list`)).json();
const target = targets.find((item) => item.type === 'page' && item.url.includes('127.0.0.1:8765'))
  || targets.find((item) => item.type === 'page');
if (!target) throw new Error('No browser page target found');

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
    const { resolve, reject } = pending.get(message.id);
    pending.delete(message.id);
    if (message.error) reject(new Error(JSON.stringify(message.error)));
    else resolve(message.result);
  }
  if (message.method === 'Runtime.exceptionThrown') {
    exceptions.push(message.params.exceptionDetails?.text || 'Browser exception');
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
  const result = await send('Runtime.evaluate', {
    expression, returnByValue: true, awaitPromise: true,
  });
  if (result.exceptionDetails) {
    throw new Error(result.exceptionDetails.text || 'Evaluation failed');
  }
  return result.result.value;
}

await send('Page.enable');
await send('Runtime.enable');
await send('Page.bringToFront');

const pages = ['login', 'dashboard', 'rooms', 'users', 'events', 'account'];
const viewports = [
  { name: 'desktop', width: 1440, height: 1000 },
  { name: 'laptop', width: 1138, height: 800 },
  { name: 'tablet', width: 768, height: 1024 },
  { name: 'mobile', width: 390, height: 844 },
  { name: 'minimum', width: 320, height: 740 },
];
const results = [];

for (const viewport of viewports) {
  await send('Emulation.setDeviceMetricsOverride', {
    width: viewport.width, height: viewport.height,
    deviceScaleFactor: 1, mobile: viewport.width <= 480,
  });

  for (const page of pages) {
    await send('Page.navigate', { url: `${base}?page=${page}` });
    await sleep(450);

    const metrics = await evaluate(`(() => {
      const q = (s) => document.querySelector(s);
      const rect = (s) => q(s)?.getBoundingClientRect().toJSON() || null;
      const visible = (s) => {
        const el = q(s);
        if (!el) return false;
        const style = getComputedStyle(el);
        const r = el.getBoundingClientRect();
        return style.display !== 'none' && style.visibility !== 'hidden'
          && r.width > 0 && r.height > 0 && r.right > 0 && r.left < innerWidth;
      };
      return {
        title: document.title,
        lang: document.documentElement.lang,
        theme: document.documentElement.dataset.theme,
        width: innerWidth,
        scrollWidth: document.documentElement.scrollWidth,
        bodyOverflow: document.body.scrollWidth > innerWidth,
        pageOverflow: document.documentElement.scrollWidth > innerWidth + 1,
        stylesheets: document.styleSheets.length,
        rules: document.styleSheets[0]?.cssRules.length || 0,
        bodyBg: getComputedStyle(document.body).backgroundColor,
        sidebar: rect('.sidebar'),
        sidebarVisible: visible('.sidebar'),
        menuVisible: visible('.menu-toggle'),
        metrics: document.querySelectorAll('.metric-card').length,
        tables: document.querySelectorAll('table').length,
        tableRegions: document.querySelectorAll('.table-scroll[role="region"]').length,
        forms: document.querySelectorAll('form').length,
        csrfFields: document.querySelectorAll('input[name="csrf"]').length,
        h1: q('h1')?.textContent.trim() || '',
        loginCard: rect('.login-card'),
        prefs: document.querySelectorAll('.prefs a').length,
        passwordButtons: document.querySelectorAll('.password-toggle').length,
        hiddenPasswordButtons: [...document.querySelectorAll('.password-toggle')]
          .filter(el => el.tabIndex < 0 || el.getAttribute('aria-hidden') === 'true').length,
        navCurrent: document.querySelectorAll('.nav-link[aria-current="page"]').length,
        phpErrors: (document.body.innerText.match(/(?:Fatal error|Warning|Parse error)/g) || []).length,
      };
    })()`);

    const expectedTables = { dashboard: 2, rooms: 6, users: 1, events: 1 };
    const failures = [];
    if (metrics.pageOverflow) failures.push(`page overflow ${metrics.scrollWidth}>${metrics.width}`);
    if (metrics.rules < 350) failures.push(`stylesheet incomplete: ${metrics.rules} rules`);
    if (metrics.phpErrors !== 0) failures.push(`PHP warnings/errors visible: ${metrics.phpErrors}`);
    if (!metrics.title.includes('CraftLink')) failures.push('missing document title');
    if (page === 'dashboard' && metrics.metrics !== 6) failures.push('dashboard metric count');
    if (expectedTables[page] !== undefined && metrics.tables !== expectedTables[page]) {
      failures.push(`table count ${metrics.tables}, expected ${expectedTables[page]}`);
    }
    if (metrics.tableRegions !== metrics.tables) failures.push('table accessible region missing');
    if (metrics.hiddenPasswordButtons !== 0) failures.push('password control hidden from keyboard');
    if (page !== 'login' && metrics.navCurrent !== 1) failures.push('current navigation landmark missing');
    if (viewport.width > 960 && page !== 'login' && !metrics.sidebarVisible) failures.push('desktop sidebar hidden');
    if (viewport.width <= 960 && page !== 'login' && metrics.sidebarVisible) failures.push('mobile drawer should start closed');
    if (viewport.width <= 960 && page !== 'login' && !metrics.menuVisible) failures.push('mobile menu button missing');

    results.push({ viewport: viewport.name, page, ...metrics, failures });
  }
}

// Keyboard-accessible password reveal on the real login template.
await send('Emulation.setDeviceMetricsOverride', { width: 390, height: 844, deviceScaleFactor: 1, mobile: true });
await send('Page.navigate', { url: `${base}?page=login` });
await sleep(350);
const passwordToggle = await evaluate(`(() => {
  const input = document.querySelector('#login-password');
  const button = document.querySelector('.password-toggle');
  button.click();
  return { type: input.type, pressed: button.getAttribute('aria-pressed'), label: button.getAttribute('aria-label') };
})()`);

// Mobile drawer opens, exposes navigation, and closes with Escape.
await send('Page.navigate', { url: `${base}?page=dashboard` });
await sleep(350);
const drawer = await evaluate(`(() => {
  const open = document.querySelector('[data-sidebar-open]');
  open.click();
  const opened = {
    body: document.body.classList.contains('nav-open'),
    expanded: open.getAttribute('aria-expanded'),
    hidden: document.querySelector('#app-sidebar').getAttribute('aria-hidden'),
  };
  document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
  const closed = {
    body: document.body.classList.contains('nav-open'),
    expanded: open.getAttribute('aria-expanded'),
    hidden: document.querySelector('#app-sidebar').getAttribute('aria-hidden'),
  };
  return { opened, closed };
})()`);

// English + light theme rendering, including translated navigation.
await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 1000, deviceScaleFactor: 1, mobile: false });
await send('Page.navigate', { url: `${base}?page=dashboard&lang=en&theme=light` });
await sleep(350);
const englishLight = await evaluate(`(() => ({
  lang: document.documentElement.lang,
  theme: document.documentElement.dataset.theme,
  nav: [...document.querySelectorAll('.nav-link')].map(n => n.textContent.trim()),
  background: getComputedStyle(document.body).backgroundColor,
  overflow: document.documentElement.scrollWidth > innerWidth + 1,
}))()`);

// Polling must update real data and cannot overlap requests. Bring the tab
// forward because the production poller deliberately pauses in hidden tabs.
await send('Page.bringToFront');
await send('Page.navigate', { url: `${base}?page=dashboard` });
await sleep(3900);
const live = await evaluate(`(() => ({
  rooms: document.querySelector('[data-live="rooms"]')?.textContent.trim(),
  connected: document.querySelector('[data-live="connected_members"]')?.textContent.trim(),
  uptime: document.querySelector('[data-live="uptime_text"]')?.textContent.trim(),
  hidden: document.hidden,
  requests: performance.getEntriesByType('resource').filter(n => n.name.includes('live.php')).length,
}))()`);

const interactions = { passwordToggle, drawer, englishLight, live };
const failures = results.flatMap((item) => item.failures.map((failure) => `${item.viewport}/${item.page}: ${failure}`));
if (passwordToggle.type !== 'text' || passwordToggle.pressed !== 'true') failures.push('password reveal interaction');
if (!drawer.opened.body || drawer.opened.expanded !== 'true' || drawer.closed.body || drawer.closed.expanded !== 'false') {
  failures.push('mobile drawer interaction');
}
if (englishLight.lang !== 'en' || englishLight.theme !== 'light' || !englishLight.nav.some((item) => item.includes('Dashboard'))) {
  failures.push('English/light rendering');
}
if (live.rooms !== '4' || live.connected !== '5' || live.uptime !== '1d 3h') failures.push('live polling update');

const report = {
  generatedAt: new Date().toISOString(),
  browser: target.url,
  matrix: results,
  interactions,
  exceptions,
  failures,
  ok: failures.length === 0 && exceptions.length === 0,
};
fs.mkdirSync(path.dirname(output), { recursive: true });
fs.writeFileSync(output, JSON.stringify(report, null, 2) + '\n');
console.log(JSON.stringify({ ok: report.ok, checks: results.length, failures, exceptions, output }, null, 2));
ws.close();
process.exit(report.ok ? 0 : 1);
