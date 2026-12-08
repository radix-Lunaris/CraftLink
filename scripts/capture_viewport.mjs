import fs from 'node:fs';

const cdp = 'http://127.0.0.1:9222';
const preview = JSON.parse(fs.readFileSync('logs/client-web-preview.json', 'utf8'));
const width = Number(process.argv[2] || 390);
const height = Number(process.argv[3] || 844);
const page = process.argv[4] || 'home';
const out = process.argv[5] || `logs/viewport-${width}-${page}.png`;

const targets = await (await fetch(`${cdp}/json/list`)).json();
const target = targets.find((t) => t.type === 'page' && t.url.includes(`127.0.0.1:${preview.port}`))
  || targets.find((t) => t.type === 'page');
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((resolve, reject) => {
  ws.addEventListener('open', resolve, { once: true });
  ws.addEventListener('error', reject, { once: true });
});
let id = 0;
const pending = new Map();
ws.addEventListener('message', (event) => {
  const message = JSON.parse(event.data);
  if (message.id && pending.has(message.id)) {
    const item = pending.get(message.id);
    pending.delete(message.id);
    message.error ? item.reject(new Error(JSON.stringify(message.error))) : item.resolve(message.result);
  }
});
const send = (method, params = {}) => {
  const n = ++id;
  return new Promise((resolve, reject) => {
    pending.set(n, { resolve, reject });
    ws.send(JSON.stringify({ id: n, method, params }));
  });
};
await send('Page.enable');
await send('Runtime.enable');
await send('Emulation.setDeviceMetricsOverride', {
  width, height, deviceScaleFactor: 2, mobile: width <= 600,
});
await send('Page.navigate', { url: preview.url });
await new Promise((r) => setTimeout(r, 900));
await send('Runtime.evaluate', {
  expression: `document.querySelector('.nav-link[data-page-target="${page}"]').click()`,
});
await new Promise((r) => setTimeout(r, 500));
const shot = await send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true });
fs.writeFileSync(out, Buffer.from(shot.data, 'base64'));
console.log(`saved ${out}`);
ws.close();
