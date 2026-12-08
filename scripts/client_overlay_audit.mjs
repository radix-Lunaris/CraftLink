import fs from 'node:fs';
const cdp = 'http://127.0.0.1:9222';
const preview = JSON.parse(fs.readFileSync('logs/client-web-preview.json', 'utf8'));
const targets = await (await fetch(`${cdp}/json/list`)).json();
const target = targets.find(t => t.type === 'page' && t.url.includes(`127.0.0.1:${preview.port}`)) || targets.find(t => t.type === 'page');
if (!target) throw new Error('No preview page');
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((resolve, reject) => { ws.addEventListener('open', resolve, { once: true }); ws.addEventListener('error', reject, { once: true }); });
let id = 0;
const pending = new Map();
ws.addEventListener('message', event => {
  const msg = JSON.parse(event.data);
  if (msg.id && pending.has(msg.id)) {
    const { resolve, reject } = pending.get(msg.id); pending.delete(msg.id);
    msg.error ? reject(new Error(JSON.stringify(msg.error))) : resolve(msg.result);
  }
});
function send(method, params = {}) { const n = ++id; return new Promise((resolve, reject) => { pending.set(n, { resolve, reject }); ws.send(JSON.stringify({ id: n, method, params })); }); }
const sleep = ms => new Promise(r => setTimeout(r, ms));
async function evaluate(expression) { const r = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true }); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value; }
await send('Page.enable'); await send('Runtime.enable'); await send('Page.bringToFront');
const viewports = [
  { name: 'desktop', width: 1440, height: 900 },
  { name: 'tablet', width: 834, height: 900 },
  { name: 'mobile', width: 390, height: 844 },
  { name: 'minimum', width: 320, height: 740 },
];
const failures = [];
const measurements = [];
for (const viewport of viewports) {
  await send('Emulation.setDeviceMetricsOverride', { width: viewport.width, height: viewport.height, deviceScaleFactor: 1, mobile: viewport.width <= 480 });
  await send('Page.navigate', { url: preview.url }); await sleep(800);
  for (const page of ['home', 'rooms', 'network', 'logs', 'settings']) {
    await evaluate(`document.querySelector('.nav-link[data-page-target="${page}"]').click()`);
    await evaluate(`(() => { const scroller = document.scrollingElement; scroller.scrollTop = scroller.scrollHeight; })()`);
    await sleep(250);
    const result = await evaluate(`(() => {
      const blocked = [];
      const dock = document.querySelector('.action-dock')?.getBoundingClientRect();
      const nav = document.querySelector('.studio-nav')?.getBoundingClientRect();
      const overlays = [dock, nav].filter(Boolean);
      document.querySelectorAll('.page:not([hidden]) button, .page:not([hidden]) input, .page:not([hidden]) select, .page:not([hidden]) a').forEach(el => {
        const r = el.getBoundingClientRect();
        if (!r.width || !r.height || r.bottom < 0 || r.top > innerHeight) return;
        const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
        if (cx < 0 || cy < 0 || cx > innerWidth || cy > innerHeight) return;
        const hit = document.elementFromPoint(cx, cy);
        if (hit && !el.contains(hit) && !hit.contains(el)) {
          const owner = hit.closest('.action-dock, .studio-nav');
          if (owner) blocked.push({ tag: el.tagName, id: el.id, text: el.textContent.trim().slice(0, 40), hit: hit.tagName + '.' + hit.className, owner: owner.className, rect: r.toJSON() });
        }
      });
      return { page: '${page}', dock: dock?.toJSON(), nav: nav?.toJSON(), blocked,
        scrollY: document.scrollingElement.scrollTop,
        scrollHeight: document.scrollingElement.scrollHeight,
        innerHeight: window.innerHeight,
        bodyClass: document.body.className };
    })()`);
    measurements.push({ viewport: viewport.name, ...result });
    if (result.blocked.length) failures.push({ viewport: viewport.name, page, blocked: result.blocked });
  }

  // Open each dialog and hit its primary/close controls through the top layer.
  for (const [button, dialog] of [
    ['#login-open', '#login-dialog'],
    ['[data-action="show_members"]', '#members-dialog'],
  ]) {
    await evaluate(`document.querySelector('.nav-link[data-page-target="home"]').click()`);
    if (dialog === '#login-dialog') {
      await evaluate(`document.querySelector('.nav-link[data-page-target="settings"]').click()`);
    }
    const exists = await evaluate(`!!document.querySelector('${button}')`);
    if (!exists) continue;
    await evaluate(`document.querySelector('${button}').click()`);
    await sleep(300);
    const result = await evaluate(`(() => {
      const dialog = document.querySelector('${dialog}');
      const rect = dialog.getBoundingClientRect();
      const blocked = [];
      dialog.querySelectorAll('button, input, select').forEach(el => {
        const r = el.getBoundingClientRect();
        if (!r.width || !r.height) return;
        const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
        const hit = document.elementFromPoint(cx, cy);
        if (hit && !el.contains(hit) && !hit.contains(el)) {
          blocked.push({ tag: el.tagName, id: el.id, hit: hit.tagName + '.' + hit.className });
        }
      });
      return { open: dialog.open, rect: rect.toJSON(), blocked, viewport: { width: innerWidth, height: innerHeight } };
    })()`);
    measurements.push({ viewport: viewport.name, dialog, ...result });
    if (!result.open || result.blocked.length) failures.push({ viewport: viewport.name, dialog, ...result });
    await evaluate(`document.querySelector('${dialog}').close()`);
  }
}
fs.writeFileSync('logs/client-overlay-audit.json', JSON.stringify({ measurements, failures }, null, 2) + '\n');
console.log(JSON.stringify({ checks: measurements.length, failures, output: 'logs/client-overlay-audit.json' }, null, 2));
ws.close();
process.exit(failures.length ? 1 : 0);
