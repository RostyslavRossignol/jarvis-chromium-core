// Functional checks of a built core, run on an isolated Windows runner (no person's data, no proxy, local pages only).
// Copyright (c) 2026 The Jarvis Browser Authors. BSD-3-Clause, see LICENSE.
//
// The core is launched the way Jarvis's agent launches it: the fingerprint config on C-runtime descriptor 5 (--fury-fp-fd=5,
// patches/jarvis/0001), a temp profile, CDP on a port. Every claim compares what a page sees with the config it was given — or,
// for noise, what one seed gives against another seed, the same seed after a restart, and the same persona without noise. One line per claim;
// a non-zero exit if any claim is false. Results also go to verify-results.json.
//
//   node verify/verify.mjs <path to chrome.exe> [<chromium version the core must be, e.g. 159.0.8154.113>]
//
// Without the version the core's own answer is taken (no config), and the claim is only that a persona does not change it.

import { spawn, spawnSync } from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';

const CHROME = process.argv[2];
if (!CHROME || !fs.existsSync(CHROME)) {
  console.error(`usage: node verify.mjs <chrome.exe> [<chromium version>]  (not found: ${CHROME})`);
  process.exit(2);
}
const EXPECTED = process.argv[3] || null;
if (EXPECTED && !/^\d+\.\d+\.\d+\.\d+$/.test(EXPECTED)) {
  console.error(`not a Chromium version: ${EXPECTED}`);
  process.exit(2);
}

// ClientRects noise moves an edge by one of four steps of 1/64 px (Fury keeps every value one real Chrome could report), and a
// single box has only two moving edges: two seeds give the same box about one time in sixteen (run 46434953408 met that). So the
// noise claims read 24 text boxes in three fonts and eleven sizes, where two seeds agreeing everywhere is out of reach.
const LINES = ['The quick brown fox jumps over the lazy dog 0123456789', 'Jarvis', 'Sphinx of black quartz, judge my vow',
  'Pack my box with five dozen liquor jugs', 'Äpfel Öl Übermut ß éèê ñ', '1234.5678', 'mmmmllliii', 'Hamburgefonstiv'];
const FONTS = ["'Times New Roman'", 'Arial', "'Courier New'"];
const BOXES = Array.from({ length: 24 }, (_, i) =>
  `<div class="r"><span style="font: ${11 + (i * 7) % 13}px ${FONTS[i % 3]}">${LINES[i % LINES.length]}</span></div>`).join('');
const PAGE = `<!doctype html><meta charset="utf-8"><title>verify</title><body>
<span id="t" style="font: 16px 'Times New Roman'">The quick brown fox jumps over the lazy dog 0123456789</span>${BOXES}</body>`;

// A local page: a secure context (127.0.0.1), so navigator.userAgentData and the rest are there.
const server = http.createServer((req, res) => { res.writeHead(200, { 'content-type': 'text/html; charset=utf-8' }); res.end(PAGE); });
await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
const URL_ = `http://127.0.0.1:${server.address().port}/`;

// What this core says it can do: jarvis-core.json beside chrome.exe (package.py), from the `# Capability:` lines of its own
// patches. A claim about a key the core does not list is not made (an older core has an older series); a package without the
// file is asked everything.
const MANIFEST = path.join(path.dirname(CHROME), 'jarvis-core.json');
const CAPABILITIES = fs.existsSync(MANIFEST) ? new Set(JSON.parse(fs.readFileSync(MANIFEST, 'utf8')).capabilities ?? []) : null;
const can = key => CAPABILITIES === null || CAPABILITIES.has(key);
console.log(`capabilities: ${CAPABILITIES === null ? 'no jarvis-core.json, every claim is made' : [...CAPABILITIES].join(', ') || 'none'}`);

const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));

async function launch(config, { netLog = false } = {}) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'jcc-verify-'));
  // Headed, parked off-screen: --headless=new answers some questions differently (HeadlessChrome, webdriver), and the product never
  // runs headless with a person's profile.
  // --disable-blink-features=AutomationControlled: what Jarvis's Core passes for a person's (visible) window (plan.ts).
  const args = [`--user-data-dir=${dir}`, '--remote-debugging-port=0', '--no-first-run', '--no-default-browser-check',
    '--disable-blink-features=AutomationControlled', '--window-position=-4000,-4000', '--window-size=1280,800', ...gpuArgs];
  const stdio = ['ignore', 'ignore', 'pipe', 'ignore', 'ignore'];
  const netLogFile = path.join(os.tmpdir(), `jcc-verify-netlog-${process.pid}-${Date.now()}.json`);
  if (netLog) args.push(`--log-net-log=${netLogFile}`);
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
  // The file exists before the browser has finished writing it: busy or half written, it is read again.
  let port, wsPath;
  for (let i = 0; ; i++) {
    try { [port, wsPath] = fs.readFileSync(portFile, 'utf8').split('\n'); } catch (error) { if (i >= 50) throw error; }
    if (port && wsPath) break;
    if (i >= 50) throw new Error('DevToolsActivePort stayed empty');
    await sleep(200);
  }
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
  // The page itself, not the blank one before it: crypto.subtle and userAgentData are only in a secure context.
  for (let i = 0; !(await evaluate(`isSecureContext && document.readyState === 'complete' && Boolean(document.getElementById('t'))`).catch(() => false)); i++) {
    if (i >= 100) throw new Error('the local page did not load');
    await sleep(200);
  }
  const close = async () => {
    try { await send('Browser.close'); } catch { /* gone */ }
    for (let i = 0; i < 50 && exited === null; i++) await sleep(100);
    if (exited === null) child.kill();
    ws.close();
    fs.rmSync(dir, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
  };
  // Goes to a URL in the same tab; the answer is Chromium's own error text ('net::ERR_NAME_NOT_RESOLVED'), or null if it loaded.
  const navigate = async url => {
    const result = await send('Page.navigate', { url }, sessionId);
    await sleep(700);
    return result.errorText ?? null;
  };
  // After close(): the events of the net log whose type starts with one of the prefixes and that mention the text.
  const netLogEvents = (prefixes, text) => {
    let raw = fs.readFileSync(netLogFile, 'utf8').trimEnd();
    fs.rmSync(netLogFile, { force: true });
    let log;
    try { log = JSON.parse(raw); } catch { log = JSON.parse(raw.replace(/,\s*$/, '') + ']}'); }  // a log the browser did not finish
    const types = new Set(Object.entries(log.constants.logEventTypes).filter(([name]) => prefixes.some(p => name.startsWith(p))).map(([, id]) => id));
    return log.events.filter(event => types.has(event.type) && JSON.stringify(event.params ?? {}).includes(text)).length;
  };
  return { evaluate, navigate, netLogEvents, close, pid: child.pid };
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
  const boxes = [...document.querySelectorAll('.r span')].map(s => { const r = s.getBoundingClientRect(); return [r.left, r.top, r.width, r.height].join(','); });
  const rects = await hash(boxes.join(';'));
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
    rect: [rect.width, rect.height].join('x'), rects, audio: sum.toFixed(10),
    gpuVendor: dbg ? gl.getParameter(dbg.UNMASKED_VENDOR_WEBGL) : null, gpuRenderer: dbg ? gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) : null,
    segoeVisible: Math.abs(width("'Segoe UI', monospace") - width('monospace')) > 0.5, webrtcCandidates: candidates.length,
    webdriver: navigator.webdriver,
  };
})()`;

async function probe(config) {
  const browser = await launch(config);
  try { return await browser.evaluate(PROBE); } finally { await browser.close(); }
}

// A persona with noise seeds, or (seed null) the same persona with no noise at all — what the noise claims compare against, so
// that a difference can only come from the noise (the no-config core also has another screen and DPR).
const persona = seed => ({
  navigator: { hardwareConcurrency: 6, deviceMemory: 4, languages: ['de-DE', 'de'] },
  locale: { locale: 'de-DE', timezone: 'America/Chicago' },
  screen: { width: 1536, height: 864, devicePixelRatio: 1.25 },
  gpu: { webglParams: { UNMASKED_VENDOR_WEBGL: 'Google Inc. (Intel)', UNMASKED_RENDERER_WEBGL: 'ANGLE (Intel, Intel(R) UHD Graphics 620 Direct3D11 vs_5_0 ps_5_0, D3D11)' } },
  fonts: ['Arial', 'Times New Roman', 'Courier New'],
  webrtc: { ipHandlingPolicy: 'disable_non_proxied_udp' },
  ...(seed === null ? {} : { noise: { canvasSeed: seed, clientRectsSeed: seed + 1, audioSeed: seed + 2 } }),
});

const results = [];
const skipped = [];
// A claim this runner cannot judge: said, kept in the results, and neither counted as holding nor as failed.
const skip = (name, why) => { skipped.push({ name, why }); console.log(`skip  ${name}  — NOT CHECKED: ${why}`); };
const claim = (name, ok, detail) => { results.push({ name, ok: Boolean(ok), detail }); console.log(`${ok ? 'ok  ' : 'FAIL'}  ${name}  — ${detail}`); };

// A hosted runner has no GPU, and the core is built without SwiftShader: WebGL is simply absent there (run 46434953408: null
// names with no config too), so the GPU-name claim could not be judged. Then Windows's own software rasterizer (WARP, through
// ANGLE's D3D11) stands in for the missing GPU — the names a page reads come from the config whichever backend draws.
const GPU_FALLBACKS = [[], ['--use-angle=d3d11-warp', '--ignore-gpu-blocklist'], ['--use-angle=warp', '--ignore-gpu-blocklist'],
  ['--use-gl=angle', '--use-angle=d3d11', '--ignore-gpu-blocklist']];
let gpuArgs = [];
let base = null;
for (const extra of GPU_FALLBACKS) {
  gpuArgs = extra;
  base = await probe(null);
  if (base.gpuVendor !== null) break;
}
console.log(`WebGL on this runner: ${base.gpuVendor === null ? 'none with any flags tried' : `${gpuArgs.join(' ') || 'default flags'} → ${base.gpuVendor} | ${base.gpuRenderer}`}`);
console.log('no config:', JSON.stringify(base));
const plain = await probe(persona(null));
console.log('no noise: ', JSON.stringify(plain));
const a1 = await probe(persona(1111));
console.log('seed A:   ', JSON.stringify(a1));
const a2 = await probe(persona(1111));
const b = await probe(persona(2222));
console.log('seed B:   ', JSON.stringify(b));

// The version: the one the package is named after (verify.yml passes it), else what the core says with no config.
const version = EXPECTED ?? (/Chrome\/(\d+)\./.test(base.userAgent) ? (base.uaFull ?? '').match(/Chromium (\d+\.\d+\.\d+\.\d+)/)?.[1] : null) ?? '0.0.0.0';
const [major, , build] = version.split('.');
claim(`the core is Chromium ${major} (${version}) and says so in UA and Client Hints`,
  a1.userAgent.includes(`Chrome/${major}.0.0.0`) && (a1.uaFull ?? '').includes(`${major}.0.${build}.`),
  `${a1.userAgent} | ${a1.uaFull} | no config: ${base.uaFull}`);
claim('no HeadlessChrome and no webdriver flag in the UA a page reads', !/Headless/.test(a1.userAgent) && a1.webdriver === false, `webdriver=${a1.webdriver}`);
claim('hardwareConcurrency from the config', a1.hardwareConcurrency === 6, `${a1.hardwareConcurrency} (no config: ${base.hardwareConcurrency})`);
claim('deviceMemory from the config', a1.deviceMemory === 4, `${a1.deviceMemory} (no config: ${base.deviceMemory})`);
claim('timezone from the config', a1.timeZone === 'America/Chicago', `${a1.timeZone} (no config: ${base.timeZone})`);
claim('languages from the config', a1.languages === 'de-DE,de', `${a1.languages}`);
claim('screen and devicePixelRatio from the config', a1.screen === '1536x864' && a1.dpr === 1.25, `${a1.screen} @${a1.dpr} (no config: ${base.screen} @${base.dpr})`);
claim('GPU names from the config', a1.gpuVendor === 'Google Inc. (Intel)' && /UHD Graphics 620/.test(a1.gpuRenderer ?? ''), `${a1.gpuVendor} | ${a1.gpuRenderer}`);
claim('a font outside the list is hidden (Segoe UI)', base.segoeVisible === true && a1.segoeVisible === false, `no config: ${base.segoeVisible}, with list: ${a1.segoeVisible}`);
claim('WebRTC gathers no candidate under disable_non_proxied_udp', a1.webrtcCandidates === 0, `${a1.webrtcCandidates} (no config: ${base.webrtcCandidates})`);
for (const [key, label] of [['canvasData', 'canvas toDataURL'], ['canvasPixels', 'canvas getImageData'], ['rects', 'ClientRects (24 text boxes)'], ['audio', 'audio render']]) {
  claim(`${label}: same seed after a restart gives the same value`, a1[key] === a2[key], `${a1[key]} / ${a2[key]}`);
  claim(`${label}: another seed gives another value`, a1[key] !== b[key], `${a1[key]} / ${b[key]}`);
  claim(`${label}: differs from the same persona without noise`, a1[key] !== plain[key], `${a1[key]} / ${plain[key]}`);
}

// The host mapping rules of the config (patches/jarvis/0002): what Jarvis's Core used to pass as --host-resolver-rules, now the
// key network.hostResolverRules and no switch. The browser's own resolver must refuse every name before a resolver job exists
// (so nothing can reach this computer's DNS), 127.0.0.1 must stay reachable, and the command line must not carry the switch.
// `localhost` is the name Chromium resolves by itself, without any DNS: it loads without the rules and must not with them.
// A name under .invalid never exists: without the rules the browser asks the system for it (a resolver job in the net log),
// with them it must not even ask.
const RULES = 'MAP * ~NOTFOUND , EXCLUDE 127.0.0.1';
const PROBE_HOST = 'jarvis-verify-probe.invalid';
const JOBS = ['HOST_RESOLVER_MANAGER_JOB', 'HOST_RESOLVER_SYSTEM_TASK', 'HOST_RESOLVER_DNS_TASK', 'HOST_RESOLVER_MANAGER_ATTEMPT'];
async function resolverProbe(config) {
  const browser = await launch(config, { netLog: true });
  const out = {};
  try {
    out.loopback = await browser.navigate(URL_);
    out.localhost = await browser.navigate(`http://localhost:${server.address().port}/`);
    out.invalid = await browser.navigate(`http://${PROBE_HOST}/`);
    await browser.navigate('chrome://version');
    out.commandLine = await browser.evaluate(`(document.querySelector('#command_line') ?? document.body).innerText`);
  } finally { await browser.close(); }
  try { out.jobs = browser.netLogEvents(JOBS, PROBE_HOST); } catch (error) { out.jobs = `net log unreadable: ${error.message}`; }
  return out;
}
const free = await resolverProbe(persona(null));
const ruled = can('network.hostResolverRules') ? await resolverProbe({ ...persona(null), network: { hostResolverRules: RULES } }) : null;
if (ruled === null) {
  skip('host rules from the config (network.hostResolverRules)', 'this core does not list the capability');
} else {
  console.log('resolver, no rules:', JSON.stringify(free));
  console.log('resolver, rules:   ', JSON.stringify(ruled));
  claim('host rules from the config: 127.0.0.1 still loads', ruled.loopback === null && free.loopback === null, `${ruled.loopback} (without: ${free.loopback})`);
  claim('host rules from the config: a name is refused by the browser itself (localhost)', /ERR_NAME_NOT_RESOLVED/.test(ruled.localhost ?? '') && free.localhost === null,
    `${ruled.localhost} (without: ${free.localhost})`);
  claim('host rules from the config: no resolver job is ever made for a name', /ERR_NAME_NOT_RESOLVED/.test(ruled.invalid ?? '') && ruled.jobs === 0 && free.jobs > 0,
    `${ruled.invalid}, ${ruled.jobs} resolver events for ${PROBE_HOST} (without: ${free.invalid}, ${free.jobs})`);
  claim('host rules from the config: the command line carries no --host-resolver-rules', typeof ruled.commandLine === 'string' && ruled.commandLine.includes('--user-data-dir')
    && !ruled.commandLine.includes('host-resolver-rules'), (ruled.commandLine ?? '').replace(/\s+/g, ' ').slice(0, 200));
}

// The picture a WebGL canvas gives back (patches/jarvis/0003). The scene is opaque everywhere -- a disc with a soft edge drawn by
// the shader on a cleared background, no multisampling -- which is what Fury's own rule leaves exactly as the GPU drew it. With
// noise.webglSeed its edge must move by one level at most, alike on every way out of the canvas, the same after a restart and
// otherwise with another seed; without the key nothing may differ from the Fury series' behaviour.
const GL_SIZE = 128;
const GL_PROBE = `(async () => {
  const N = ${GL_SIZE};
  const b64 = bytes => { let s = ''; for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000)); return btoa(s); };
  const differing = (a, b) => { let n = 0; for (let i = 0; i < a.length; i += 4) if (a[i] !== b[i] || a[i + 1] !== b[i + 1] || a[i + 2] !== b[i + 2] || a[i + 3] !== b[i + 3]) n++; return n; };
  const scene = type => {
    const canvas = document.createElement('canvas'); canvas.width = N; canvas.height = N;
    const gl = canvas.getContext(type, { antialias: false, preserveDrawingBuffer: true });
    if (!gl) return null;
    const shader = (kind, source) => { const s = gl.createShader(kind); gl.shaderSource(s, source); gl.compileShader(s); return s; };
    const program = gl.createProgram();
    gl.attachShader(program, shader(gl.VERTEX_SHADER, 'attribute vec2 a; void main() { gl_Position = vec4(a, 0.0, 1.0); }'));
    gl.attachShader(program, shader(gl.FRAGMENT_SHADER, 'precision mediump float; void main() { float d = distance(gl_FragCoord.xy, vec2(61.3, 66.7));' +
      ' float t = smoothstep(36.0, 41.0, d); gl_FragColor = vec4(mix(vec3(0.95, 0.80, 0.10), vec3(0.10, 0.20, 0.90), t), 1.0); }'));
    gl.linkProgram(program); gl.useProgram(program);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    const at = gl.getAttribLocation(program, 'a'); gl.enableVertexAttribArray(at); gl.vertexAttribPointer(at, 2, gl.FLOAT, false, 0, 0);
    gl.clearColor(0.10, 0.20, 0.90, 1.0); gl.clear(gl.COLOR_BUFFER_BIT); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    return { canvas, gl };
  };
  const read = gl => { const out = new Uint8Array(N * N * 4); gl.readPixels(0, 0, N, N, gl.RGBA, gl.UNSIGNED_BYTE, out); return out; };
  const one = scene('webgl');
  if (!one) return { pixels: null };
  const pixels = read(one.gl);
  // The same canvas through its encoder, decoded again: rows come top first there and bottom first from readPixels.
  const bitmap = await createImageBitmap(await (await fetch(one.canvas.toDataURL())).blob(), { premultiplyAlpha: 'none', colorSpaceConversion: 'none' });
  const flat = document.createElement('canvas'); flat.width = N; flat.height = N;
  const g = flat.getContext('2d', { willReadFrequently: true }); g.drawImage(bitmap, 0, 0);
  const encoded = g.getImageData(0, 0, N, N).data;
  const upright = new Uint8Array(N * N * 4);
  for (let y = 0; y < N; y++) upright.set(pixels.subarray((N - 1 - y) * N * 4, (N - y) * N * 4), y * N * 4);
  const out = { pixels: b64(pixels), encoderDiffers: differing(upright, encoded), again: differing(pixels, read(one.gl)), packDiffers: null };
  const two = scene('webgl2');
  if (two) {
    const gl = two.gl; const direct = read(gl);
    const pack = gl.createBuffer(); gl.bindBuffer(gl.PIXEL_PACK_BUFFER, pack); gl.bufferData(gl.PIXEL_PACK_BUFFER, N * N * 4, gl.STREAM_READ);
    gl.readPixels(0, 0, N, N, gl.RGBA, gl.UNSIGNED_BYTE, 0);
    const packed = new Uint8Array(N * N * 4); gl.getBufferSubData(gl.PIXEL_PACK_BUFFER, 0, packed); gl.bindBuffer(gl.PIXEL_PACK_BUFFER, null);
    out.packDiffers = differing(direct, packed); out.pixels2 = b64(direct);
  }
  return out;
})()`;
async function glProbe(config) {
  const browser = await launch(config);
  try { return await browser.evaluate(GL_PROBE); } finally { await browser.close(); }
}
// How two readbacks differ: pixels moved, the largest step of a colour channel, and whether any alpha moved.
const glCompare = (x, y) => {
  const p = Buffer.from(x, 'base64'), q = Buffer.from(y, 'base64');
  let moved = 0, largest = 0, alpha = 0;
  for (let i = 0; i < p.length; i += 4) {
    const step = Math.max(Math.abs(p[i] - q[i]), Math.abs(p[i + 1] - q[i + 1]), Math.abs(p[i + 2] - q[i + 2]));
    if (step || p[i + 3] !== q[i + 3]) moved++;
    largest = Math.max(largest, step);
    if (p[i + 3] !== q[i + 3]) alpha++;
  }
  return { moved, largest, alpha };
};
const withGl = (config, seed) => ({ ...config, noise: { ...(config.noise ?? {}), webglSeed: seed } });
const GL_CLAIMS = 'WebGL image (noise.webglSeed)';
const glNone = await glProbe(null);
if (!glNone.pixels) {
  skip(GL_CLAIMS, 'no WebGL on this runner with any flags tried');
} else {
  const glPlain = await glProbe(persona(null));
  const glFury = await glProbe(persona(1111));
  if (!can('noise.webglSeed')) skip(GL_CLAIMS, 'this core does not list the capability; the claims without the key are still made');
  const glA1 = await glProbe(withGl(persona(1111), 7001));
  const glA2 = await glProbe(withGl(persona(1111), 7001));
  const glB = await glProbe(withGl(persona(1111), 7002));
  const glOnly = await glProbe(withGl(persona(null), 7001));
  const short = x => crypto.createHash('sha256').update(x ?? '').digest('hex').slice(0, 12);
  const moved = glCompare(glA1.pixels, glPlain.pixels);
  const between = glCompare(glA1.pixels, glB.pixels);
  console.log('WebGL image:', JSON.stringify({ none: short(glNone.pixels), plain: short(glPlain.pixels), fury: short(glFury.pixels), a1: short(glA1.pixels),
    a2: short(glA2.pixels), b: short(glB.pixels), only: short(glOnly.pixels), moved, between, encoder: [glPlain.encoderDiffers, glOnly.encoderDiffers],
    pack: [glPlain.packDiffers, glA1.packDiffers] }));
  claim('WebGL image: a persona without noise reads what the core draws with no config', glPlain.pixels === glNone.pixels && glPlain.encoderDiffers === 0,
    `${short(glPlain.pixels)} / ${short(glNone.pixels)}, readPixels against toDataURL: ${glPlain.encoderDiffers} pixels`);
  claim('WebGL image: without noise.webglSeed nothing changes (Fury leaves an opaque scene as drawn)', glFury.pixels === glPlain.pixels, `${short(glFury.pixels)} / ${short(glPlain.pixels)}`);
  if (can('noise.webglSeed')) {
  claim('WebGL image: with noise.webglSeed the edge moves, one level at most and no alpha', moved.moved > 0 && moved.largest === 1 && moved.alpha === 0,
    `${moved.moved} of ${GL_SIZE * GL_SIZE} pixels, largest step ${moved.largest}, alpha moved in ${moved.alpha}`);
  claim('WebGL image: same seed after a restart gives the same picture', glA1.pixels === glA2.pixels && glA1.again === 0, `${short(glA1.pixels)} / ${short(glA2.pixels)}, read twice: ${glA1.again} pixels`);
  claim('WebGL image: another seed gives another picture', between.moved > 0, `${between.moved} pixels differ`);
  claim('WebGL image: the seed is noise.webglSeed alone (not the canvas seed)', glOnly.pixels === glA1.pixels, `${short(glOnly.pixels)} / ${short(glA1.pixels)}`);
  claim('WebGL image: readPixels and toDataURL give one picture', glOnly.encoderDiffers === 0, `${glOnly.encoderDiffers} pixels differ`);
  if (glA1.packDiffers === null) skip('WebGL image: a pixel pack buffer reads what readPixels reads', 'no WebGL 2 on this runner');
  else claim('WebGL image: a pixel pack buffer (WebGL 2) reads what readPixels reads, noised', glA1.packDiffers === 0 && glA1.pixels2 !== glPlain.pixels2,
    `${glA1.packDiffers} pixels differ; noised ${short(glA1.pixels2)} / drawn ${short(glPlain.pixels2)}`);
  }
}

// One taskbar button a profile (patches/jarvis/0004): the windows of a browser given window.appId carry an AppUserModelID that
// ends with it, so Windows does not stack two profiles in one button. Read from the window's own property store, the way the
// taskbar reads it.
const APP_ID_SCRIPT = String.raw`
param([uint32]$ProcessId)
Add-Type -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Text;
public static class JccAppId {
  [StructLayout(LayoutKind.Sequential, Pack = 4)] public struct PROPERTYKEY { public Guid fmtid; public uint pid; }
  [StructLayout(LayoutKind.Explicit)] public struct PROPVARIANT { [FieldOffset(0)] public ushort vt; [FieldOffset(8)] public IntPtr pointer; [FieldOffset(16)] public IntPtr more; }
  [ComImport, Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  public interface IPropertyStore {
    void GetCount(out uint count);
    void GetAt(uint index, out PROPERTYKEY key);
    void GetValue(ref PROPERTYKEY key, out PROPVARIANT value);
    void SetValue(ref PROPERTYKEY key, ref PROPVARIANT value);
    void Commit();
  }
  [DllImport("shell32.dll")] static extern int SHGetPropertyStoreForWindow(IntPtr hwnd, ref Guid riid, [MarshalAs(UnmanagedType.Interface)] out IPropertyStore store);
  [DllImport("ole32.dll")] static extern int PropVariantClear(ref PROPVARIANT value);
  delegate bool EnumProc(IntPtr hwnd, IntPtr lparam);
  [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc callback, IntPtr lparam);
  [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr hwnd, out uint processId);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassName(IntPtr hwnd, StringBuilder name, int count);
  [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr hwnd);
  public static List<string> Read(uint processId) {
    var found = new List<string>();
    EnumWindows((hwnd, lparam) => {
      uint owner; GetWindowThreadProcessId(hwnd, out owner);
      if (owner != processId || !IsWindowVisible(hwnd)) return true;
      var name = new StringBuilder(256); GetClassName(hwnd, name, 256);
      if (name.ToString() != "Chrome_WidgetWin_1") return true;
      Guid iid = new Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99"); IPropertyStore store;
      if (SHGetPropertyStoreForWindow(hwnd, ref iid, out store) != 0 || store == null) { found.Add("window"); return true; }
      var key = new PROPERTYKEY { fmtid = new Guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3"), pid = 5 };  // PKEY_AppUserModel_ID
      PROPVARIANT value;
      try { store.GetValue(ref key, out value); } catch (Exception) { found.Add("window"); return true; }
      found.Add(value.vt == 31 ? "id " + Marshal.PtrToStringUni(value.pointer) : "window");  // VT_LPWSTR
      PropVariantClear(ref value); Marshal.ReleaseComObject(store);
      return true;
    }, IntPtr.Zero);
    return found;
  }
}
'@
[JccAppId]::Read($ProcessId) | ForEach-Object { Write-Output $_ }
`;
async function appIdProbe(config) {
  const browser = await launch(config);
  try {
    const script = path.join(os.tmpdir(), `jcc-verify-appid-${process.pid}.ps1`);
    fs.writeFileSync(script, APP_ID_SCRIPT);
    const run = spawnSync('powershell.exe', ['-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', script, String(browser.pid)], { encoding: 'utf8', timeout: 120000 });
    fs.rmSync(script, { force: true });
    const lines = (run.stdout ?? '').split(/\r?\n/).map(line => line.trim()).filter(Boolean);
    return { windows: lines.length, ids: [...new Set(lines.filter(line => line.startsWith('id ')).map(line => line.slice(3)))], error: (run.stderr ?? '').trim().slice(0, 300) };
  } finally { await browser.close(); }
}
const APP_ID_CLAIMS = 'window.appId: one taskbar button a profile';
if (process.platform !== 'win32') {
  skip(APP_ID_CLAIMS, 'the AppUserModelID is a Windows property');
} else {
  const stock = await appIdProbe(persona(null));
  if (!can('window.appId')) {
    skip(APP_ID_CLAIMS, 'this core does not list the capability');
  } else if (stock.ids.length === 0) {
    skip(APP_ID_CLAIMS, `no window's AppUserModelID could be read here (${stock.windows} windows seen; ${stock.error || 'no error'}) — check by hand: two open profiles are two taskbar buttons`);
  } else {
    const first = await appIdProbe({ ...persona(null), window: { profileName: 'Verify one', appId: 'jarvis-verify-0001' } });
    const second = await appIdProbe({ ...persona(null), window: { profileName: 'Verify two', appId: 'jarvis-verify-0002' } });
    console.log('app ids:', JSON.stringify({ stock, first, second }));
    claim('window.appId: every window of the browser carries an AppUserModelID ending with it (letters and digits)',
      first.ids.length === 1 && first.ids[0].endsWith('.jarvisverify0001') && first.ids[0].length <= 128, `${first.ids.join(' | ')}`);
    claim('window.appId: two profiles have two AppUserModelIDs (two taskbar buttons)', second.ids.length === 1 && second.ids[0].endsWith('.jarvisverify0002') && second.ids[0] !== first.ids[0],
      `${first.ids.join(' | ')} / ${second.ids.join(' | ')}`);
    claim('window.appId: without the key the AppUserModelID is Chromium\'s own', stock.ids.every(id => !id.includes('jarvisverify')), `${stock.ids.join(' | ')}`);
  }
}

server.close();
const failed = results.filter(r => !r.ok).length;
fs.writeFileSync('verify-results.json', JSON.stringify({ chrome: CHROME, at: new Date().toISOString(), gpuArgs, base, plain, a1, a2, b, free, ruled, results, skipped }, null, 2));
console.log(`\n${results.length - failed} of ${results.length} claims hold${skipped.length ? `, ${skipped.length} not checked` : ''}`);
process.exit(failed ? 1 : 0);
