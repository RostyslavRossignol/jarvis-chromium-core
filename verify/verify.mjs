// Functional checks of a built core, run on an isolated Windows runner (no person's data, no proxy, local pages only).
// Copyright (c) 2026 The Jarvis Browser Authors. BSD-3-Clause, see LICENSE.
//
// The core is launched the way Jarvis's agent launches it: the fingerprint config on C-runtime descriptor 5 (--fury-fp-fd=5,
// patches/jarvis/0001), a temp profile, CDP on a port. Every claim compares what a page sees with the config it was given — or,
// for noise, what one seed gives against another seed, the same seed after a restart, and no config at all. One line per claim;
// a non-zero exit if any claim is false. Results also go to verify-results.json.
//
//   node verify/verify.mjs <path to chrome.exe>

import { spawn } from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';

const CHROME = process.argv[2];
if (!CHROME || !fs.existsSync(CHROME)) {
  console.error(`usage: node verify.mjs <chrome.exe>  (not found: ${CHROME})`);
  process.exit(2);
}

const PAGE = `<!doctype html><meta charset="utf-8"><title>verify</title><body>
<span id="t" style="font: 16px 'Times New Roman'">The quick brown fox jumps over the lazy dog 0123456789</span></body>`;

// A local page: a secure context (127.0.0.1), so navigator.userAgentData and the rest are there.
const server = http.createServer((req, res) => { res.writeHead(200, { 'content-type': 'text/html; charset=utf-8' }); res.end(PAGE); });
await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
const URL_ = `http://127.0.0.1:${server.address().port}/`;

const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));

async function launch(config) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'jcc-verify-'));
  // Headed, parked off-screen: --headless=new answers some questions differently (HeadlessChrome, webdriver), and the product never
  // runs headless with a person's profile.
  // --disable-blink-features=AutomationControlled: what Jarvis's Core passes for a person's (visible) window (plan.ts).
  const args = [`--user-data-dir=${dir}`, '--remote-debugging-port=0', '--no-first-run', '--no-default-browser-check',
    '--disable-blink-features=AutomationControlled', '--window-position=-4000,-4000', '--window-size=1280,800'];
  const stdio = ['ignore', 'ignore', 'pipe', 'ignore', 'ignore'];
  let file = null;
  if (config) {
    file = path.join(dir, 'config.json');
    fs.writeFileSync(file, JSON.stringify({ schema_version: 1, ...config }), { mode: 0o600 });
    stdio.push(fs.openSync(file, 'r'));
    args.push('--fury-fp-fd=5');
  }
  args.push('about:blank');
  const child = spawn(CHROME, args, { stdio });
  if (config) { fs.closeSync(stdio[5]); fs.rmSync(file, { force: true }); }
  let stderr = '';
  child.stderr.on('data', chunk => { stderr = (stderr + chunk).slice(-4000); });
  let exited = null;
  child.once('exit', code => { exited = code; });
  const portFile = path.join(dir, 'DevToolsActivePort');
  for (let i = 0; i < 150 && !fs.existsSync(portFile); i++) {
    if (exited !== null) throw new Error(`the core exited (${exited}) before CDP: ${stderr.slice(-800)}`);
    await sleep(200);
  }
  const [port, wsPath] = fs.readFileSync(portFile, 'utf8').split('\n');
  const ws = new WebSocket(`ws://127.0.0.1:${port}${wsPath}`);
  await new Promise((resolve, reject) => { ws.onopen = resolve; ws.onerror = reject; });
  let next = 0;
  const pending = new Map();
  ws.onmessage = event => {
    const msg = JSON.parse(event.data);
    if (msg.id && pending.has(msg.id)) { const { resolve, reject } = pending.get(msg.id); pending.delete(msg.id); msg.error ? reject(new Error(msg.error.message)) : resolve(msg.result); }
  };
  const send = (method, params = {}, sessionId) => new Promise((resolve, reject) => {
    const id = ++next;
    pending.set(id, { resolve, reject });
    ws.send(JSON.stringify({ id, method, params, ...(sessionId ? { sessionId } : {}) }));
  });
  const { targetId } = await send('Target.createTarget', { url: URL_ });
  const { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true });
  await sleep(1500);
  const evaluate = async expression => {
    const result = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true }, sessionId);
    if (result.exceptionDetails) throw new Error(result.exceptionDetails.exception?.description ?? result.exceptionDetails.text);
    return result.result.value;
  };
  const close = async () => {
    try { await send('Browser.close'); } catch { /* gone */ }
    for (let i = 0; i < 50 && exited === null; i++) await sleep(100);
    if (exited === null) child.kill();
    ws.close();
    fs.rmSync(dir, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
  };
  return { evaluate, close };
}

// Everything a page can read that the checks compare, in one pass.
const PROBE = `(async () => {
  const hash = async data => { const d = await crypto.subtle.digest('SHA-256', typeof data === 'string' ? new TextEncoder().encode(data) : data);
    return [...new Uint8Array(d)].map(b => b.toString(16).padStart(2, '0')).join('').slice(0, 16); };
  const c = document.createElement('canvas'); c.width = 280; c.height = 60;
  const g = c.getContext('2d');
  g.fillStyle = '#f60'; g.fillRect(10, 5, 100, 30); g.fillStyle = '#069'; g.font = '18px Arial';
  g.fillText('Jarvis canvas probe 😃', 4, 40); g.strokeStyle = 'rgba(102,204,0,0.7)'; g.arc(200, 30, 20, 0, Math.PI * 2); g.stroke();
  const canvasData = await hash(c.toDataURL());
  const canvasPixels = await hash(g.getImageData(0, 0, c.width, c.height).data.buffer);
  const rect = document.getElementById('t').getBoundingClientRect();
  const off = new OfflineAudioContext(1, 5000, 44100); const osc = off.createOscillator(); osc.type = 'triangle'; osc.frequency.value = 1000;
  const comp = off.createDynamicsCompressor(); osc.connect(comp); comp.connect(off.destination); osc.start(0);
  const buf = await off.startRendering(); const ch = buf.getChannelData(0); let sum = 0; for (let i = 4500; i < 5000; i++) sum += Math.abs(ch[i]);
  const gl = document.createElement('canvas').getContext('webgl'); const dbg = gl && gl.getExtension('WEBGL_debug_renderer_info');
  const width = (family) => { const s = document.createElement('span'); s.style.font = '40px ' + family; s.textContent = 'mmmmmmmmmmlli 0123'; document.body.appendChild(s);
    const w = s.getBoundingClientRect().width; s.remove(); return w; };
  const candidates = await new Promise(resolve => { const pc = new RTCPeerConnection({ iceServers: [] }); const out = [];
    pc.onicecandidate = e => { if (e.candidate && e.candidate.candidate) out.push(e.candidate.candidate); };
    pc.createDataChannel('x'); pc.createOffer().then(o => pc.setLocalDescription(o));
    setTimeout(() => { pc.close(); resolve(out); }, 4000); });
  const uad = navigator.userAgentData ? await navigator.userAgentData.getHighEntropyValues(['fullVersionList', 'platform', 'platformVersion']) : null;
  return {
    userAgent: navigator.userAgent, uaFull: uad && uad.fullVersionList.map(b => b.brand + ' ' + b.version).join(', '), uaPlatform: uad && uad.platform,
    hardwareConcurrency: navigator.hardwareConcurrency, deviceMemory: navigator.deviceMemory, languages: navigator.languages.join(','),
    timeZone: Intl.DateTimeFormat().resolvedOptions().timeZone, locale: Intl.DateTimeFormat().resolvedOptions().locale,
    screen: [screen.width, screen.height].join('x'), dpr: devicePixelRatio, canvasData, canvasPixels,
    rect: [rect.width, rect.height].join('x'), audio: sum.toFixed(10),
    gpuVendor: dbg ? gl.getParameter(dbg.UNMASKED_VENDOR_WEBGL) : null, gpuRenderer: dbg ? gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) : null,
    segoeVisible: Math.abs(width("'Segoe UI', monospace") - width('monospace')) > 0.5, webrtcCandidates: candidates.length,
    webdriver: navigator.webdriver,
  };
})()`;

async function probe(config) {
  const browser = await launch(config);
  try { return await browser.evaluate(PROBE); } finally { await browser.close(); }
}

const persona = seed => ({
  navigator: { hardwareConcurrency: 6, deviceMemory: 4, languages: ['de-DE', 'de'] },
  locale: { locale: 'de-DE', timezone: 'America/Chicago' },
  screen: { width: 1536, height: 864, devicePixelRatio: 1.25 },
  gpu: { webglParams: { UNMASKED_VENDOR_WEBGL: 'Google Inc. (Intel)', UNMASKED_RENDERER_WEBGL: 'ANGLE (Intel, Intel(R) UHD Graphics 620 Direct3D11 vs_5_0 ps_5_0, D3D11)' } },
  fonts: ['Arial', 'Times New Roman', 'Courier New'],
  webrtc: { ipHandlingPolicy: 'disable_non_proxied_udp' },
  noise: { canvasSeed: seed, clientRectsSeed: seed + 1, audioSeed: seed + 2 },
});

const results = [];
const claim = (name, ok, detail) => { results.push({ name, ok: Boolean(ok), detail }); console.log(`${ok ? 'ok  ' : 'FAIL'}  ${name}  — ${detail}`); };

const base = await probe(null);
console.log('no config:', JSON.stringify(base));
const a1 = await probe(persona(1111));
console.log('seed A:   ', JSON.stringify(a1));
const a2 = await probe(persona(1111));
const b = await probe(persona(2222));
console.log('seed B:   ', JSON.stringify(b));

claim('the core is Chromium 158 and says so in UA and Client Hints', /Chrome\/158\.0\.0\.0/.test(a1.userAgent) && /158\.0\.8127/.test(a1.uaFull ?? ''), `${a1.userAgent} | ${a1.uaFull}`);
claim('no HeadlessChrome and no webdriver flag in the UA a page reads', !/Headless/.test(a1.userAgent) && a1.webdriver === false, `webdriver=${a1.webdriver}`);
claim('hardwareConcurrency from the config', a1.hardwareConcurrency === 6, `${a1.hardwareConcurrency} (no config: ${base.hardwareConcurrency})`);
claim('deviceMemory from the config', a1.deviceMemory === 4, `${a1.deviceMemory} (no config: ${base.deviceMemory})`);
claim('timezone from the config', a1.timeZone === 'America/Chicago', `${a1.timeZone} (no config: ${base.timeZone})`);
claim('languages from the config', a1.languages === 'de-DE,de', `${a1.languages}`);
claim('screen and devicePixelRatio from the config', a1.screen === '1536x864' && a1.dpr === 1.25, `${a1.screen} @${a1.dpr} (no config: ${base.screen} @${base.dpr})`);
claim('GPU names from the config', a1.gpuVendor === 'Google Inc. (Intel)' && /UHD Graphics 620/.test(a1.gpuRenderer ?? ''), `${a1.gpuVendor} | ${a1.gpuRenderer}`);
claim('a font outside the list is hidden (Segoe UI)', base.segoeVisible === true && a1.segoeVisible === false, `no config: ${base.segoeVisible}, with list: ${a1.segoeVisible}`);
claim('WebRTC gathers no candidate under disable_non_proxied_udp', a1.webrtcCandidates === 0, `${a1.webrtcCandidates} (no config: ${base.webrtcCandidates})`);
for (const [key, label] of [['canvasData', 'canvas toDataURL'], ['canvasPixels', 'canvas getImageData'], ['rect', 'ClientRects'], ['audio', 'audio render']]) {
  claim(`${label}: same seed after a restart gives the same value`, a1[key] === a2[key], `${a1[key]} / ${a2[key]}`);
  claim(`${label}: another seed gives another value`, a1[key] !== b[key], `${a1[key]} / ${b[key]}`);
  claim(`${label}: differs from the core with no config`, a1[key] !== base[key], `${a1[key]} / ${base[key]}`);
}

server.close();
const failed = results.filter(r => !r.ok).length;
fs.writeFileSync('verify-results.json', JSON.stringify({ chrome: CHROME, at: new Date().toISOString(), base, a1, a2, b, results }, null, 2));
console.log(`\n${results.length - failed} of ${results.length} claims hold`);
process.exit(failed ? 1 : 0);
