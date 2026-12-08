import fs from 'node:fs';
import path from 'node:path';

/**
 * Layout stress audit: renders every page at several widths with the worst-case
 * fixture and reports concrete breaks (overflow, clipped text, tiny targets).
 */
const cdp = process.env.CDP_URL || 'http://127.0.0.1:9222';
const previewPath = process.env.PREVIEW_JSON || 'logs/client-web-preview.json';
const preview = JSON.parse(fs.readFileSync(previewPath, 'utf8'));
const output = path.resolve(process.env.AUDIT_OUT || 'logs/ui-layout-audit.json');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const targets = await (await fetch(`${cdp}/json/list`)).json();
const target = targets.find((t) => t.type === 'page' && t.url.includes(`127.0.0.1:${preview.port}`))
  || targets.find((t) => t.type === 'page');
if (!target) throw new Error('No browser page target');

const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((resolve, reject) => {
  ws.addEventListener('open', resolve, { once: true });
  ws.addEventListener('error', reject, { once: true });
});
let id = 0;
const pending = new Map();
ws.addEventListener('message', (event) => {
  const msg = JSON.parse(event.data);
  if (msg.id && pending.has(msg.id)) {
    const { resolve, reject } = pending.get(msg.id);
    pending.delete(msg.id);
    msg.error ? reject(new Error(JSON.stringify(msg.error))) : resolve(msg.result);
  }
});
function send(method, params = {}) {
  const n = ++id;
  return new Promise((resolve, reject) => {
    pending.set(n, { resolve, reject });
    ws.send(JSON.stringify({ id: n, method, params }));
  });
}
async function evaluate(expression) {
  const r = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.text);
  return r.result.value;
}

await send('Page.enable');
await send('Runtime.enable');
await send('Page.bringToFront');
await send('Page.navigate', { url: preview.url });
await sleep(900);

const widths = [1920, 1440, 1280, 1024, 834, 768, 600, 480, 390, 320];
const pages = ['home', 'rooms', 'network', 'logs', 'settings'];
const findings = [];

for (const width of widths) {
  await send('Emulation.setDeviceMetricsOverride', {
    width, height: width <= 600 ? 800 : 1000, deviceScaleFactor: 1, mobile: width <= 600,
  });
  for (const page of pages) {
    await evaluate(`document.querySelector('.nav-link[data-page-target="${page}"]').click()`);
    await sleep(260);
    const data = await evaluate(`(() => {
      const root = document.querySelector('.page:not([hidden])');
      const clipped = [];
      const tiny = [];
      const overflowX = document.documentElement.scrollWidth > innerWidth + 1;
      root.querySelectorAll('*').forEach((el) => {
        const style = getComputedStyle(el);
        if (style.display === 'none' || style.visibility === 'hidden') return;
        // Visually-hidden accessibility text is clipped on purpose.
        if (el.closest('.sr-only') || el.classList.contains('sr-only')) return;
        const rect = el.getBoundingClientRect();
        if (!rect.width || !rect.height) return;
        // Text that is cut off by its own box.
        if (el.children.length === 0 && el.textContent.trim()) {
          if (el.scrollWidth > el.clientWidth + 2 && style.overflow !== 'visible' && style.textOverflow !== 'ellipsis') {
            clipped.push({ tag: el.tagName, cls: el.className, text: el.textContent.trim().slice(0, 40), scroll: el.scrollWidth, client: el.clientWidth });
          }
          if (el.scrollHeight > el.clientHeight + 2 && style.overflowY !== 'visible') {
            clipped.push({ tag: el.tagName, cls: el.className, text: el.textContent.trim().slice(0, 40), scrollH: el.scrollHeight, clientH: el.clientHeight });
          }
        }
        // Controls that are too small to hit comfortably.
        if ((el.tagName === 'BUTTON' || el.tagName === 'A') && el.getAttribute('aria-hidden') !== 'true') {
          if (rect.height < 30 || rect.width < 24) {
            tiny.push({ tag: el.tagName, cls: el.className, text: el.textContent.trim().slice(0, 24), w: Math.round(rect.width), h: Math.round(rect.height) });
          }
        }
      });
      return {
        width: innerWidth,
        overflowX,
        scrollWidth: document.documentElement.scrollWidth,
        clipped: clipped.slice(0, 12),
        clippedCount: clipped.length,
        tiny: tiny.slice(0, 12),
        tinyCount: tiny.length,
        cards: document.querySelectorAll('.card').length,
        connections: document.querySelectorAll('.connection-card').length,
        statusItems: document.querySelectorAll('.status-item').length,
        roomRows: document.querySelectorAll('#rooms-body tr').length,
        roomTableClient: document.querySelector('.rooms-table-scroll').clientWidth,
        roomTableScroll: document.querySelector('.rooms-table-scroll').scrollWidth,
        pageHeight: root.getBoundingClientRect().height,
      };
    })()`);
    if (data.overflowX) findings.push({ severity: 'Broken', width, page, issue: `页面横向溢出 ${data.scrollWidth}>${data.width}` });
    if (page === 'rooms' && data.roomTableScroll > data.roomTableClient + 1) findings.push({ severity: 'Broken', width, page, issue: `房间表内部横向溢出 ${data.roomTableScroll}>${data.roomTableClient}` });
    if (data.clippedCount) findings.push({ severity: 'Ugly', width, page, issue: `${data.clippedCount} 处文本被裁剪`, samples: data.clipped });
    if (data.tinyCount) findings.push({ severity: 'Fragile', width, page, issue: `${data.tinyCount} 个可点击目标过小`, samples: data.tiny });
    findings.push({ info: true, width, page, stats: {
      cards: data.cards, connections: data.connections, statusItems: data.statusItems,
      roomRows: data.roomRows, pageHeight: Math.round(data.pageHeight),
    } });
  }
}

const report = { generatedAt: new Date().toISOString(), findings };
fs.writeFileSync(output, JSON.stringify(report, null, 2) + '\n');
const problems = findings.filter((f) => !f.info);
console.log(JSON.stringify({ problems: problems.length, sample: problems.slice(0, 12), output }, null, 2));
ws.close();
process.exit(problems.length ? 1 : 0);
