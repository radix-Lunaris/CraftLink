import fs from 'node:fs';
const cdp = 'http://127.0.0.1:9222';
const preview = JSON.parse(fs.readFileSync('logs/client-web-preview.json', 'utf8'));
const targets = await (await fetch(`${cdp}/json/list`)).json();
const target = targets.find(t => t.type === 'page' && t.url.includes(`127.0.0.1:${preview.port}`)) || targets.find(t => t.type === 'page');
if (!target) throw new Error('No page');
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((resolve, reject) => { ws.addEventListener('open', resolve, {once:true}); ws.addEventListener('error', reject, {once:true}); });
let id = 0;
const pending = new Map();
ws.addEventListener('message', event => {
  const msg = JSON.parse(event.data);
  if (msg.id && pending.has(msg.id)) {
    const {resolve,reject} = pending.get(msg.id); pending.delete(msg.id);
    msg.error ? reject(new Error(JSON.stringify(msg.error))) : resolve(msg.result);
  }
});
function send(method, params={}) { const n=++id; return new Promise((resolve,reject)=>{pending.set(n,{resolve,reject});ws.send(JSON.stringify({id:n,method,params}));}); }
const sleep = ms => new Promise(r=>setTimeout(r,ms));
async function evaluate(expression) { const r=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true}); if(r.exceptionDetails)throw new Error(r.exceptionDetails.text);return r.result.value; }
await send('Page.enable'); await send('Runtime.enable'); await send('Page.bringToFront'); await send('Page.navigate',{url:preview.url}); await sleep(800);
const widths=[1440,1280,1138,1024,960,768,480,390,320];
const results=[];
for(const width of widths){
  await send('Emulation.setDeviceMetricsOverride',{width,height:width<=480?844:960,deviceScaleFactor:1,mobile:width<=480});
  await evaluate(`document.querySelector('.nav-link[data-page-target="rooms"]').click()`); await sleep(400);
  const data=await evaluate(`(() => {
    const rect = s => { const e=document.querySelector(s); if(!e)return null; const r=e.getBoundingClientRect(); return {x:r.x,y:r.y,w:r.width,h:r.height,right:r.right,bottom:r.bottom}; };
    const style = s => { const e=document.querySelector(s); if(!e)return null; const c=getComputedStyle(e); return {display:c.display,grid:c.gridTemplateColumns,position:c.position,font:c.fontSize,padding:c.padding,overflow:c.overflow}; };
    return {
      width:innerWidth,height:innerHeight,scrollWidth:document.documentElement.scrollWidth,
      heading:rect('.page-heading'),layout:rect('.rooms-layout'),layoutStyle:style('.rooms-layout'),
      aside:rect('.rooms-command'),tableCard:rect('.rooms-directory'),table:rect('.rooms-table'),
      tableScroll:{client:document.querySelector('.rooms-table-scroll').clientWidth,scroll:document.querySelector('.rooms-table-scroll').scrollWidth},
      rows:[...document.querySelectorAll('#rooms-body tr')].map(r=>({rect:r.getBoundingClientRect().toJSON(),cells:[...r.cells].map(c=>({text:c.textContent.trim(),width:c.getBoundingClientRect().width,scroll:c.scrollWidth,client:c.clientWidth}))})),
      buttons:[...document.querySelectorAll('.rooms-command .button')].map(b=>({text:b.textContent.trim(),rect:b.getBoundingClientRect().toJSON()})),
      nav:rect('.studio-nav'),dock:rect('.action-dock'),footer:rect('.footer')
    };
  })()`);
  results.push(data);
}
fs.writeFileSync('logs/layout-inspection.json',JSON.stringify(results,null,2)+'\n');
console.log(JSON.stringify(results,null,2));
ws.close();
