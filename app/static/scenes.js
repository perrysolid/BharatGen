// Every 3D object on the site. Molecules are real structures from PubChem; capsules, strips and packs are drawn here.
import * as T from './three.module.min.js';

const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
const ease = t => t < 0 ? 0 : t > 1 ? 1 : t * t * (3 - 2 * t);
const gloss = (color, more = {}) => new T.MeshPhysicalMaterial({ color, roughness: .34, clearcoat: .8, clearcoatRoughness: .18, envMapIntensity: .5, ...more });

function room() {
  const r = new T.Scene();
  r.background = new T.Color('#aeb6c4');
  for (const [x, y, z, w, h, c, k] of [[0, 6, 3, 9, 3, '#ffffff', 7], [-7, 1, 2, 2, 8, '#dfe2ff', 5], [7, 0, 3, 2, 8, '#ffffff', 4], [0, -6, 2, 10, 2, '#5b5f86', 1], [0, 1, -8, 6, 6, '#ffffff', 3]]) {
    const m = new T.Mesh(new T.BoxGeometry(w, h, .1), new T.MeshBasicMaterial({ color: new T.Color(c).multiplyScalar(k), side: T.DoubleSide }));
    m.position.set(x, y, z); m.lookAt(0, 0, 0); r.add(m);
  }
  return r;
}

// One canvas. tick(seconds, step) moves things; it runs only while the canvas can be seen.
function stage(box, { fov = 30, far = 12, fit = 0, tick, resize }) {
  const view = new T.WebGLRenderer({ antialias: true, alpha: true });
  view.setPixelRatio(Math.min(devicePixelRatio, 2));
  view.toneMapping = T.ACESFilmicToneMapping;
  view.toneMappingExposure = 1.12;
  const scene = new T.Scene(), eye = new T.PerspectiveCamera(fov, 1, .1, 80), sun = new T.DirectionalLight('#ffffff', 1.6);
  scene.environment = new T.PMREMGenerator(view).fromScene(room(), .03).texture;
  sun.position.set(3, 5, 6); scene.add(sun);
  let seen = true, last = 0, time = 0;
  const draw = () => view.render(scene, eye);
  const size = () => {
    const { clientWidth: w, clientHeight: h } = box;
    if (!w || !h) return;
    view.setSize(w, h);
    eye.aspect = w / h;
    eye.position.z = Math.max(far, fit / (2 * Math.tan(fov * Math.PI / 360) * eye.aspect));
    eye.updateProjectionMatrix();
    resize?.(eye.aspect, 2 * Math.tan(fov * Math.PI / 360) * eye.position.z);
    if (still) tick(99, 0);
    draw();
  };
  box.append(view.domElement);
  box.classList.add('live');
  new IntersectionObserver(([e]) => { seen = e.isIntersecting; }).observe(box);
  if (!still) view.setAnimationLoop(now => {
    const step = Math.min(now - last, 50) / 1000; last = now;
    if (!seen || document.hidden || !box.clientWidth) return;
    time += step; tick(time, step); draw();
  });
  return { scene, draw: () => { if (still) { tick(99, 0); draw(); } }, start: () => new ResizeObserver(size).observe(box) };
}

// Turning by hand. Returns { x, y, held, flips } where y is the angle the person asked for.
function hand(box, again, half = false) {
  const h = { y: 0, held: false, touched: -1e9 };
  let from = null;
  box.addEventListener('pointerdown', e => { from = { x: e.clientX, y: h.y, moved: false }; h.held = true; });
  addEventListener('pointermove', e => { if (from) { const d = e.clientX - from.x; from.moved ||= Math.abs(d) > 5; h.y = from.y + d * .011; h.touched = performance.now(); again(); } });
  const drop = () => { if (from && !from.moved && half) { h.y += Math.PI; h.touched = performance.now(); again(); } from = null; h.held = false; };
  addEventListener('pointerup', drop); addEventListener('pointercancel', () => { from = null; h.held = false; });
  if (half) box.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); h.y += Math.PI; h.touched = performance.now(); again(); } });
  return h;
}

/* Molecules */
const COLOUR = { C: '#2f2880', H: '#f4f6fb', N: '#5b8dff', O: '#d9143a', S: '#f3b61f', Cl: '#17a673', F: '#3cc9a3', P: '#ff8a3d', Br: '#8c3b2a' };
const ball = new T.SphereGeometry(1, 28, 20), rod = new T.CylinderGeometry(1, 1, 1, 14).rotateX(Math.PI / 2);
const skins = {}, skin = e => skins[e] ??= gloss(COLOUR[e] || '#8f97a8'), stick = gloss('#c3cad6');

export function molecule(d, width) {
  const g = new T.Group(), at = d.atoms.map((_, i) => new T.Vector3(...d.at.slice(i * 3, i * 3 + 3))), mid = new T.Box3().setFromPoints(at).getCenter(new T.Vector3());
  at.forEach(p => p.sub(mid));
  const reach = Math.max(...at.map(p => p.length())) + .5, one = new T.Object3D();
  for (const e of new Set(d.atoms)) {
    const mine = at.filter((_, i) => d.atoms[i] === e), m = new T.InstancedMesh(ball, skin(e), mine.length);
    mine.forEach((p, i) => { one.position.copy(p); one.scale.setScalar(e === 'H' ? .27 : .43); one.rotation.set(0, 0, 0); one.updateMatrix(); m.setMatrixAt(i, one.matrix); });
    m.frustumCulled = false; g.add(m);
  }
  const rods = [];
  for (let i = 0; i < d.bonds.length; i += 3) {
    const a = at[d.bonds[i]], b = at[d.bonds[i + 1]], way = b.clone().sub(a), side = way.clone().cross(new T.Vector3(0, 0, 1));
    if (side.length() < .01) side.set(1, 0, 0);
    side.setLength(.16);
    for (const s of d.bonds[i + 2] === 2 ? [-1, 1] : [0]) rods.push([a.clone().add(b).multiplyScalar(.5).addScaledVector(side, s), b.clone().addScaledVector(side, s), way.length(), s ? .085 : .13]);
  }
  const m = new T.InstancedMesh(rod, stick, rods.length);
  rods.forEach(([p, to, long, thick], i) => { one.position.copy(p); one.lookAt(to); one.scale.set(thick, thick, long); one.updateMatrix(); m.setMatrixAt(i, one.matrix); });
  m.frustumCulled = false; g.add(m);
  g.scale.setScalar(width / 2 / reach);
  return g;
}

/* Two capsules, one molecule */
function shell(color, r, long) {
  const pts = [];
  for (let i = 0; i <= 14; i++) { const a = i / 14 * Math.PI / 2; pts.push(new T.Vector2(Math.sin(a) * r, -Math.cos(a) * r - long)); }
  pts.push(new T.Vector2(r, 0), new T.Vector2(r - .02, .03), new T.Vector2(r - .07, .03), new T.Vector2(r - .09, 0));
  for (let i = 14; i >= 0; i--) { const a = i / 14 * Math.PI / 2; pts.push(new T.Vector2(Math.sin(a) * (r - .09), -Math.cos(a) * (r - .09) - long)); }
  return new T.Mesh(new T.LatheGeometry(pts, 56), gloss(color, { side: T.DoubleSide, roughness: .22 }));
}

function capsules(box, shape) {
  const all = new T.Group(), made = [];
  for (const [a, b, x, y, tilt, wait] of [['#3a2fb0', '#e9ebf6', -1.35, 1.3, -.95, .5], ['#0b8a5e', '#d8f2e6', 1.35, -1.3, -1.12, .95]]) {
    const g = new T.Group(), low = shell(a, .78, 1.02), top = shell(b, .74, 1.02), mol = molecule(shape, 2.5);
    top.rotation.z = Math.PI;
    g.add(low, top, mol); g.position.set(x, y, 0); g.rotation.z = tilt;
    all.add(g); made.push({ g, low, top, mol, x, y, tilt, wait });
  }
  const round = new T.LatheGeometry([[0, -.16], [.42, -.16], [.5, -.1], [.52, 0], [.5, .1], [.42, .16], [0, .16]].map(p => new T.Vector2(...p)), 44), long = new T.CapsuleGeometry(.24, .62, 10, 28);
  const bits = [['#ffffff', round, -2.5, 3.5, -2.6], ['#c8102e', long, 3.5, 2.4, -2.2], ['#f3b61f', round, 3.9, -.2, -3.4], ['#ffffff', long, -2.7, -2.9, -1.8], ['#8f86ee', round, .3, -3.2, -3]].map(([c, geo, x, y, z], i) => {
    const m = new T.Mesh(geo, gloss(c)); m.position.set(x, y, z); m.rotation.set(i, i * 2, i * 1.3); all.add(m); return { m, x, y };
  });
  let open = 1, look = { x: 0, y: 0 }, now = { x: 0, y: 0 }, spin = 0;
  const h = hand(box, () => s.draw());
  const s = stage(box, {
    far: 14.5, fit: 7.4,
    resize: (aspect, tall) => { all.position.x = aspect > 1.15 ? tall * aspect * .245 : 0; all.scale.setScalar(aspect > 1.15 ? .82 : 1); },
    tick: (t, step) => {
      now.x += (look.x - now.x) * Math.min(1, step * 3); now.y += (look.y - now.y) * Math.min(1, step * 3);
      spin += step * .55;
      all.rotation.set(now.y * .16, now.x * .26, 0);
      for (const c of made) {
        const k = ease((t - c.wait) / 1.6) * open;
        c.low.position.y = -.04 - k * 1.28; c.top.position.y = .04 + k * 1.28;
        c.mol.scale.setScalar(Math.max(.001, k) * c.mol.userData.full);
        c.mol.rotation.set(.35, spin + h.y, -c.tilt * .6);
        c.low.rotation.y = c.top.rotation.y = t * .1;
        c.g.position.y = c.y + Math.sin(t * .8 + c.x) * .12;
      }
      bits.forEach(({ m, x, y }, i) => { m.position.set(x + now.x * .5, y + Math.sin(t * .5 + i * 2) * .22 - now.y * .4, m.position.z); m.rotation.x += step * .18; m.rotation.y += step * .13; });
    },
  });
  for (const c of made) c.mol.userData.full = c.mol.scale.x;
  addEventListener('pointermove', e => { look = { x: e.clientX / innerWidth - .5, y: e.clientY / innerHeight - .5 }; }, { passive: true });
  addEventListener('scroll', () => { open = 1 - ease((scrollY - innerHeight * .15) / (innerHeight * .6)); }, { passive: true });   // they close as you leave
  s.scene.add(all); s.start();
}

/* Things with a front and a back */
// Whenever a new side comes round, a red scan line passes down it. The words it finds light up, then the result beside it appears.
function turning(box, build, far, fit, tell) {
  const { parts, marks, wide, tall, deep, fronts } = build();
  let turn = -.35, wait = 3.2, side = 0, scan = 1;
  const line = new T.Group(), beam = new T.MeshBasicMaterial({ color: '#ff1f45', transparent: true, depthWrite: false }), glow = beam.clone();
  glow.map = sheet(8, 128, g => { const f = g.createLinearGradient(0, 0, 0, 128); f.addColorStop(0, 'rgba(255,255,255,0)'); f.addColorStop(1, 'rgba(255,255,255,.5)'); g.fillStyle = f; g.fillRect(0, 0, 8, 128); });
  const trail = new T.Mesh(new T.PlaneGeometry(wide, 1.1), glow); trail.position.y = .55;
  line.add(new T.Mesh(new T.PlaneGeometry(wide, .035), beam), trail); line.visible = false;
  const h = hand(box, () => s.draw(), true), g = new T.Group();
  h.y = -.35;
  const s = stage(box, { far, fit, tick: (t, step) => {
    if (!h.held && performance.now() - h.touched > 3800) { wait += step; if (wait > 3.6) { wait = 0; h.y += Math.PI; } } else wait = 0;
    turn = still ? h.y : turn + (h.y - turn) * (1 - Math.exp(-step / (h.held ? .06 : .33)));
    g.rotation.set(-.12 + Math.sin(t / 2.1) * .035, turn, 0);
    g.position.y = Math.sin(t / 1.5) * .07;
    const now = Math.cos(turn) < 0 ? 1 : 2;
    if (still) { marks.forEach(m => { m.opacity = 1; }); return; }
    if (now !== side && Math.abs(h.y - turn) < .25) { side = now; if (now === 1 || fronts) scan = 0; if (now === 1) tell.classList.add('before'); }
    if (scan < 1) {
      scan = Math.min(1, scan + step / 1.9);
      line.visible = scan < 1; line.position.set(0, tall * (.5 - scan), side === 1 ? -deep : deep); line.rotation.y = side === 1 ? Math.PI : 0;
      if (scan === 1 && side === 1) tell.classList.remove('before');
    }
    const lit = side === 1 ? ease(scan * 1.6 - .6) : 0;
    marks.forEach(m => { m.opacity = lit; });
  } });
  g.add(...parts, line); s.scene.add(g); s.start();
}

function sheet(w, h, paint) {
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  paint(c.getContext('2d'), w, h);
  const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; t.anisotropy = 8;
  return t;
}
const write = (g, text, x, y, size, weight, color) => { g.font = `${weight} ${size}px Anek, sans-serif`; g.fillStyle = color; g.fillText(text, x, y); };

function rounded(w, h, r) {
  const s = new T.Shape(), x = -w / 2, y = -h / 2;
  s.moveTo(x + r, y).lineTo(x + w - r, y).quadraticCurveTo(x + w, y, x + w, y + r).lineTo(x + w, y + h - r).quadraticCurveTo(x + w, y + h, x + w - r, y + h).lineTo(x + r, y + h).quadraticCurveTo(x, y + h, x, y + h - r).lineTo(x, y + r).quadraticCurveTo(x, y, x + r, y);
  return s;
}

// Highlighter pen over the words the scan found.
function lit(w, h, shapes) {
  const map = sheet(w, h, g => { g.fillStyle = 'rgba(255,214,60,.36)'; g.beginPath(); shapes(g); g.fill(); });
  return new T.MeshBasicMaterial({ map, transparent: true, opacity: 0, depthWrite: false, toneMapped: false });
}

function strips() {
  const W = 2.5, H = 5.2, DEEP = .07, foil = new T.MeshStandardMaterial({ color: '#e3e8ee', metalness: 1, roughness: .24 });
  const back = sheet(1000, 2080, (g, w, h) => {
    g.fillStyle = '#dfe4ea'; g.fillRect(0, 0, w, h);
    g.strokeStyle = 'rgba(120,132,146,.28)'; g.lineWidth = 2;
    for (let i = -h; i < w; i += 26) { g.beginPath(); g.moveTo(i, 0); g.lineTo(i + h, h); g.moveTo(i + h, 0); g.lineTo(i, h); g.stroke(); }
    g.fillStyle = '#c8102e'; g.fillRect(70, 0, 22, h);
    for (let k = 0; k < 2; k++) {
      let y = 210 + k * 1010;
      for (const [t, size, weight] of [['Amlodipine Tablets IP', 78, 800], ['5 mg', 128, 800], ['Each tablet contains:', 50, 500], ['Amlodipine Besylate IP', 50, 500], ['equivalent to Amlodipine 5 mg', 50, 500]]) { write(g, t, 150, y, size, weight, '#241f63'); y += size * 1.32; }
    }
  });
  const found = lit(1000, 2080, g => { for (const y of [130, 1140]) { g.roundRect(135, y, 800, 262, 24); } });
  const pill = new T.LatheGeometry([[0, -.13], [.3, -.13], [.36, -.09], [.375, 0], [.36, .09], [.3, .13], [0, .13]].map(p => new T.Vector2(...p)), 40).rotateX(Math.PI / 2);
  const dome = new T.SphereGeometry(.46, 32, 16, 0, Math.PI * 2, 0, Math.PI / 2).rotateX(Math.PI / 2).scale(1, 1, .8);
  const clear = new T.MeshPhysicalMaterial({ color: '#ffffff', transparent: true, opacity: .2, roughness: .04, clearcoat: 1, envMapIntensity: 1.6, depthWrite: false });
  const parts = [['#3a2fb0', -1.42, .3, .09], ['#0b8a5e', 1.42, -.3, -.07]].map(([tint, x, y, tilt]) => {
    const g = new T.Group(), coat = gloss(tint, { envMapIntensity: .42 });
    g.add(new T.Mesh(new T.ExtrudeGeometry(rounded(W, H, .2), { depth: DEEP, bevelEnabled: true, bevelSize: .02, bevelThickness: .02, bevelSegments: 3, curveSegments: 10 }).translate(0, 0, -DEEP / 2), foil));
    const label = new T.Mesh(new T.PlaneGeometry(W * .97, H * .97), new T.MeshStandardMaterial({ map: back, metalness: .35, roughness: .42 }));
    label.rotation.y = Math.PI; label.position.z = -DEEP / 2 - .024; g.add(label);
    const mark = new T.Mesh(label.geometry, found); mark.rotation.y = Math.PI; mark.position.z = label.position.z - .012; g.add(mark);
    for (let r = 0; r < 5; r++) for (const px of [-.58, .58]) {
      const p = new T.Mesh(pill, coat), d = new T.Mesh(dome, clear), py = (r - 2) * .98;
      p.position.set(px, py, DEEP / 2 + .14); d.position.set(px, py, DEEP / 2 + .02); g.add(p, d);
    }
    g.position.set(x, y, 0); g.rotation.z = tilt;
    return g;
  });
  return { parts, marks: [found], wide: 6, tall: 6.2, deep: .62 };
}

function pack() {
  const W = 3.3, H = 4.7, w = 990, h = 1410;
  const front = sheet(w, h, g => {
    g.fillStyle = '#2a2472'; g.fillRect(0, 0, w, h);
    write(g, 'Sample protein', 110, 250, 96, 800, '#ffffff'); write(g, '21 g', 100, 610, 330, 800, '#ffffff'); write(g, 'protein per serving', 110, 775, 70, 500, '#cfd0f3');
    g.fillStyle = '#ffd34d'; g.beginPath(); g.roundRect(110, 890, 670, 150, 75); g.fill();
    write(g, 'No added sugar', 165, 990, 80, 800, '#2a2472'); write(g, '990 g', 110, 1250, 64, 500, '#cfd0f3');
  });
  const back = sheet(w, h, g => {
    g.fillStyle = '#f7f8fb'; g.fillRect(0, 0, w, h);
    write(g, 'Nutrition', 110, 230, 84, 800, '#2a2472'); write(g, 'per 100 g', 640, 230, 52, 500, '#4c5268');
    [['Energy', '394 kcal'], ['Protein', '70 g'], ['Carbohydrate', '15 g'], ['Fat', '6 g']].forEach(([a, b], i) => {
      g.fillStyle = '#b7bfca'; g.fillRect(110, 285 + i * 105, 770, 3); write(g, a, 110, 360 + i * 105, 58, 500, '#23263a'); write(g, b, 640, 360 + i * 105, 58, 700, '#23263a');
    });
    write(g, 'Serving size', 110, 755, 52, 500, '#23263a'); write(g, '30 g', 640, 755, 52, 700, '#23263a');
    write(g, 'Ingredients', 110, 880, 70, 800, '#2a2472'); write(g, 'Whey protein concentrate,', 110, 975, 60, 500, '#23263a'); write(g, 'sugar', 110, 1085, 96, 800, '#c8102e');
    g.fillStyle = '#c8102e'; g.fillRect(108, 1105, 232, 10);
  });
  const found = lit(w, h, g => { g.roundRect(90, 398, 810, 90, 18); g.roundRect(85, 995, 290, 130, 24); });
  const parts = [[front, 0], [back, Math.PI], [null, Math.PI]].map(([map, turn]) => {
    const geo = new T.PlaneGeometry(W, H, 40, 56), p = geo.attributes.position;
    for (let i = 0; i < p.count; i++) {
      const x = p.getX(i) / W * 2, y = p.getY(i) / H * 2;
      p.setZ(i, .56 * Math.pow(Math.max(0, 1 - Math.abs(x) ** 2.6), .62) * Math.pow(Math.max(0, 1 - Math.abs(y) ** 3.4), .7) + .02 * Math.sin(y * 9 + x * 4) * (1 - x * x));
    }
    geo.computeVertexNormals();
    if (!map) geo.translate(0, 0, .015);
    const m = new T.Mesh(geo, !map ? found : new T.MeshPhysicalMaterial({ map, roughness: .38, clearcoat: .5, clearcoatRoughness: .3, envMapIntensity: .55, side: T.DoubleSide }));
    m.rotation.y = turn;
    return m;
  });
  return { parts, marks: [found], wide: 3.9, tall: 5, deep: .66, fronts: true };
}

/* A molecule that changes when asked. Used on the home page and beside every answer. */
function shifting(box, far) {
  const g = new T.Group(), old = [];
  let grow = 1, tilt = 0;
  const h = hand(box, () => s.draw());
  const s = stage(box, { far, fit: 5.2, tick: (t, step) => {
    grow = still ? 1 : Math.min(1, grow + step * 1.7);
    for (const o of old.splice(0)) g.remove(o);
    const k = ease(grow);
    g.scale.setScalar(.4 + .6 * k); tilt += step * .4;
    g.children.forEach(c => { c.rotation.set(.3, tilt + h.y + (1 - k) * 2.4, 0); });
  } });
  s.scene.add(g); s.start();
  return shapes => {
    old.push(...g.children);
    const n = shapes.length, width = n > 1 ? 5 / n : 4.6;
    shapes.forEach((d, i) => { const m = molecule(d, width); m.position.x = (i - (n - 1) / 2) * width * 1.08; g.add(m); });
    for (const o of old.splice(0)) g.remove(o);
    grow = 0; s.draw();
  };
}

let answer = null, show = null;
// app.js calls this with the drugs in an answer. One canvas is reused, because browsers allow only a few.
window.showMolecule = async (box, drugs) => {
  const shapes = (await Promise.all(drugs.slice(0, 3).map(d => fetch('/api/molecule?name=' + encodeURIComponent(d)).then(r => r.json()).catch(() => null)))).filter(Boolean);
  if (!shapes.length || !box.isConnected) return;
  if (!answer) { answer = document.createElement('div'); answer.className = 'mol'; box.prepend(answer); show = shifting(answer, 9.5); } else box.prepend(answer);
  show(shapes);
};

const $ = s => document.querySelector(s);
const lazy = (box, make) => new IntersectionObserver(([e], me) => { if (e.isIntersecting) { me.disconnect(); try { make(); } catch { box.classList.add('flat'); } } }, { rootMargin: '300px' }).observe(box);

(async () => {
  const shapes = await (await fetch('shapes.json')).json();
  capsules($('#capsules'), shapes.paracetamol);
  await document.fonts.load('700 60px Anek');
  lazy($('#stage'), () => turning($('#stage'), strips, 12.4, 6.5, $('#striptell')));
  lazy($('#pack'), () => turning($('#pack'), pack, 11.2, 4.4, $('#packtell')));
  lazy($('#shape'), () => {
    const set = shifting($('#shape'), 9.5), buttons = [...document.querySelectorAll('[data-shape]')];
    const pick = b => { buttons.forEach(x => x.setAttribute('aria-pressed', x === b)); set([shapes[b.dataset.shape]]); };
    buttons.forEach(b => { b.onclick = () => pick(b); });
    pick(buttons[0]);
  });
})().catch(() => document.body.classList.add('no3d'));
