// Material preview renderer: three.js (MIT) in headless Chromium (Playwright, Apache-2.0).
// Usage: node render.cjs <job.json>
// job.json: { "three": "<node_modules/three dir>", "root": "<dir the texture paths are relative to>",
//             "size": 1024, "items": [ { "name", "maps": {basecolor, normal_gl, orm, height, opacity?},
//             "sphere": "<out.jpg>", "tile": "<out.jpg>", "disp": 0.025 } ] }
// Files are served from 127.0.0.1 only; every other request is blocked.
'use strict';
const fs = require('fs');
const path = require('path');
const http = require('http');
const { chromium } = require('playwright');

const job = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const TYPES = { '.js': 'text/javascript', '.png': 'image/png', '.html': 'text/html', '.json': 'application/json' };

const PAGE = `<!doctype html><html><head><meta charset="utf-8">
<script type="importmap">{"imports":{"three":"/three/build/three.module.js","three/addons/":"/three/examples/jsm/"}}</script>
</head><body style="margin:0;background:#000">
<script type="module">
import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
const size = ${Number(job.size) || 1024};
const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderer.setSize(size, size);
renderer.setPixelRatio(1);
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.0;
renderer.outputColorSpace = THREE.SRGBColorSpace;
document.body.appendChild(renderer.domElement);
const pmrem = new THREE.PMREMGenerator(renderer);
const envTex = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
const loader = new THREE.TextureLoader();
async function tex(url, srgb, rx, ry) {
  const t = await loader.loadAsync(url);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.repeat.set(rx, ry);
  t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  t.anisotropy = 8;
  return t;
}
async function material(maps, rx, ry, disp) {
  const p = { metalness: 1.0, roughness: 1.0 };
  p.map = await tex(maps.basecolor, true, rx, ry);
  p.normalMap = await tex(maps.normal_gl, false, rx, ry);
  const orm = await tex(maps.orm, false, rx, ry);
  p.aoMap = orm; p.roughnessMap = orm; p.metalnessMap = orm;
  if (disp > 0) { p.displacementMap = await tex(maps.height, false, rx, ry); p.displacementScale = disp; p.displacementBias = -disp * 0.5; }
  if (maps.opacity) { p.alphaMap = await tex(maps.opacity, false, rx, ry); p.alphaTest = 0.5; p.side = THREE.DoubleSide; }
  return new THREE.MeshStandardMaterial(p);
}
window.renderSphere = async (maps, disp) => {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x16181c);
  scene.environment = envTex;
  scene.environmentIntensity = 0.55;
  const cam = new THREE.PerspectiveCamera(30, 1, 0.1, 50);
  cam.position.set(0, 0.35, 4.2); cam.lookAt(0, 0, 0);
  const sun = new THREE.DirectionalLight(0xfff4e6, 2.6); sun.position.set(-3, 3, 2.5); scene.add(sun);
  const rim = new THREE.DirectionalLight(0xbfd4ff, 0.8); rim.position.set(3, 1, -2); scene.add(rim);
  const geo = new THREE.SphereGeometry(1, 512, 256);
  const mesh = new THREE.Mesh(geo, await material(maps, 2, 1, disp));
  mesh.rotation.set(0.12, -0.6, 0.05);
  scene.add(mesh);
  if (maps.opacity) {
    const floor = new THREE.Mesh(new THREE.SphereGeometry(0.55, 64, 32), new THREE.MeshStandardMaterial({ color: 0x3a3f46, roughness: 0.6 }));
    scene.add(floor);
  }
  renderer.render(scene, cam);
  const url = renderer.domElement.toDataURL('image/jpeg', 0.92);
  geo.dispose();
  return url;
};
window.renderTile = async (maps) => {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x101113);
  scene.environment = envTex;
  scene.environmentIntensity = 0.45;
  const cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.1, 10);
  cam.position.set(0, 0, 3); cam.lookAt(0, 0, 0);
  // low, grazing light from the upper left: shows relief and any seam
  const sun = new THREE.DirectionalLight(0xffffff, 3.4); sun.position.set(-2.4, 1.4, 0.7); scene.add(sun);
  const geo = new THREE.PlaneGeometry(2, 2, 1, 1);
  const mesh = new THREE.Mesh(geo, await material(maps, 2, 2, 0));
  scene.add(mesh);
  if (maps.opacity) {
    const back = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.MeshStandardMaterial({ color: 0x2a2d31, roughness: 0.9 }));
    back.position.z = -0.4; scene.add(back);
  }
  renderer.render(scene, cam);
  const url = renderer.domElement.toDataURL('image/jpeg', 0.92);
  geo.dispose();
  return url;
};
window.ready = true;
</script></body></html>`;

function serve() {
  const roots = { '/three/': path.resolve(job.three), '/tex/': path.resolve(job.root) };
  const srv = http.createServer((req, res) => {
    const u = decodeURIComponent(req.url.split('?')[0]);
    if (u === '/' || u === '/index.html') { res.writeHead(200, { 'Content-Type': 'text/html' }); res.end(PAGE); return; }
    for (const [prefix, dir] of Object.entries(roots)) {
      if (u.startsWith(prefix)) {
        const p = path.resolve(dir, '.' + u.slice(prefix.length - 1));
        if (!p.startsWith(dir)) break;
        fs.readFile(p, (err, data) => {
          if (err) { res.writeHead(404); res.end(); return; }
          res.writeHead(200, { 'Content-Type': TYPES[path.extname(p)] || 'application/octet-stream' });
          res.end(data);
        });
        return;
      }
    }
    res.writeHead(404); res.end();
  });
  return new Promise((ok) => srv.listen(0, '127.0.0.1', () => ok(srv)));
}

(async () => {
  const srv = await serve();
  const base = `http://127.0.0.1:${srv.address().port}`;
  const browser = await chromium.launch({ args: ['--enable-unsafe-swiftshader', '--use-angle=swiftshader', '--ignore-gpu-blocklist'] });
  const page = await browser.newPage({ viewport: { width: job.size || 1024, height: job.size || 1024 } });
  await page.route('**/*', (route) => (route.request().url().startsWith(base) ? route.continue() : route.abort()));
  const errors = [];
  page.on('pageerror', (e) => errors.push(String(e)));
  await page.goto(base + '/');
  await page.waitForFunction('window.ready === true', null, { timeout: 60000 });
  const rel = (m) => Object.fromEntries(Object.entries(m).map(([k, v]) => [k, '/tex/' + v.split(path.sep).join('/')]));
  for (const it of job.items) {
    const maps = rel(it.maps);
    const s = await page.evaluate(([m, d]) => window.renderSphere(m, d), [maps, it.disp || 0]);
    fs.writeFileSync(it.sphere, Buffer.from(s.split(',')[1], 'base64'));
    const t = await page.evaluate((m) => window.renderTile(m), maps);
    fs.writeFileSync(it.tile, Buffer.from(t.split(',')[1], 'base64'));
    process.stdout.write(`rendered ${it.name}\n`);
  }
  await browser.close();
  srv.close();
  if (errors.length) { console.error(errors.join('\n')); process.exit(1); }
})().catch((e) => { console.error(e); process.exit(1); });
