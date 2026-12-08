import fs from 'node:fs';
const cdp = 'http://127.0.0.1:9222';
const targets = await (await fetch(`${cdp}/json/list`)).json();
const target = targets.find(t => t.type === 'page' && t.url.includes('127.0.0.1:8765')) || targets.find(t => t.type === 'page');
if (!target) throw new Error('No panel page target');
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
async function evaluate(expression) { const r = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true }); if (r.exceptionDetails) throw new Error(r.exceptionDetails.text); return r.result.value; }
await send('Page.enable'); await send('Runtime.enable'); await send('Page.bringToFront');
const width = Number(process.argv[2] || 1440);
await send('Emulation.setDeviceMetricsOverride', { width, height: 1000, deviceScaleFactor: 1, mobile: width <= 480 });
await send('Page.navigate', { url: 'http://127.0.0.1:8765/index.php?page=users' }); await sleep(1000);
const data = await evaluate(`JSON.stringify({title:document.title,table:document.querySelector('.users-table')?.getBoundingClientRect().toJSON(),headers:[...document.querySelectorAll('.users-table th')].map(th=>({text:th.textContent,width:th.getBoundingClientRect().width,font:getComputedStyle(th).fontSize})),actions:[...document.querySelectorAll('.users-table td.actions')].map(td=>({text:td.textContent,buttons:[...td.querySelectorAll('button')].map(b=>({text:b.textContent,rect:b.getBoundingClientRect().toJSON(),display:getComputedStyle(b).display})),forms:td.querySelectorAll('form').length,html:td.innerHTML.slice(0,800)})),viewport:innerWidth,docWidth:document.documentElement.scrollWidth})`);
console.log(data);
fs.writeFileSync('logs/panel-users-inspection.json', data + '\n');
ws.close();
