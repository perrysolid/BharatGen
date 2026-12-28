// Two strips with different fronts and the same back. They turn by themselves, or by dragging.
import * as T from './three.module.min.js';

const box = document.querySelector('#stage'), still = matchMedia('(prefers-reduced-motion: reduce)').matches;
const W = 2.5, H = 5.2, DEEP = .07;

function rounded(w, h, r) {
  const s = new T.Shape(), x = -w / 2, y = -h / 2;
  s.moveTo(x + r, y).lineTo(x + w - r, y).quadraticCurveTo(x + w, y, x + w, y + r).lineTo(x + w, y + h - r).quadraticCurveTo(x + w, y + h, x + w - r, y + h)
    .lineTo(x + r, y + h).quadraticCurveTo(x, y + h, x, y + h - r).lineTo(x, y + r).quadraticCurveTo(x, y, x + r, y);
  return s;
}

function print(lines) {
  const c = document.createElement('canvas');
  c.width = 1000; c.height = 2080;
  const g = c.getContext('2d');
  g.fillStyle = '#dfe4ea'; g.fillRect(0, 0, 1000, 2080);
  g.strokeStyle = 'rgba(120,132,146,.28)'; g.lineWidth = 2;
  for (let i = -2080; i < 1000; i += 26) { g.beginPath(); g.moveTo(i, 0); g.lineTo(i + 2080, 2080); g.moveTo(i + 2080, 0); g.lineTo(i, 2080); g.stroke(); }
  g.fillStyle = '#c8102e'; g.fillRect(70, 0, 22, 2080);
  g.fillStyle = '#241f63';
  for (let k = 0; k < 2; k++) {
    let y = 210 + k * 1010;
    for (const [text, size, weight] of lines) {
      g.font = `${weight} ${size}px Anek, sans-serif`;
      g.fillText(text, 150, y);
      y += size * 1.32;
    }
  }
  const t = new T.CanvasTexture(c);
  t.colorSpace = T.SRGBColorSpace; t.anisotropy = 8;
  return t;
}

function strip(tint, back, foil) {
  const g = new T.Group();
  g.add(new T.Mesh(new T.ExtrudeGeometry(rounded(W, H, .2), { depth: DEEP, bevelEnabled: true, bevelSize: .02, bevelThickness: .02, bevelSegments: 3, curveSegments: 10 }).translate(0, 0, -DEEP / 2), foil));
  const sheet = new T.Mesh(new T.PlaneGeometry(W * .97, H * .97), new T.MeshStandardMaterial({ map: back, metalness: .35, roughness: .42 }));
  sheet.rotation.y = Math.PI; sheet.position.z = -DEEP / 2 - .024;
  g.add(sheet);
  const edge = [[0, -.13], [.3, -.13], [.36, -.09], [.375, 0], [.36, .09], [.3, .13], [0, .13]].map(p => new T.Vector2(...p));
  const pill = new T.LatheGeometry(edge, 40).rotateX(Math.PI / 2), dome = new T.SphereGeometry(.46, 32, 16, 0, Math.PI * 2, 0, Math.PI / 2).rotateX(Math.PI / 2).scale(1, 1, .8);
  const coat = new T.MeshPhysicalMaterial({ color: tint, roughness: .45, clearcoat: .6, clearcoatRoughness: .2, envMapIntensity: .42 });
  const clear = new T.MeshPhysicalMaterial({ color: '#ffffff', transparent: true, opacity: .2, roughness: .04, clearcoat: 1, envMapIntensity: 1.6, depthWrite: false });
  for (let r = 0; r < 5; r++) for (const x of [-.58, .58]) {
    const y = (r - 2) * .98, p = new T.Mesh(pill, coat), d = new T.Mesh(dome, clear);
    p.position.set(x, y, DEEP / 2 + .14); d.position.set(x, y, DEEP / 2 + .02);
    g.add(p, d);
  }
  return g;
}

async function start() {
  await document.fonts.load('700 60px Anek');
  const view = new T.WebGLRenderer({ antialias: true, alpha: true });
  view.setPixelRatio(Math.min(devicePixelRatio, 2));
  view.toneMapping = T.ACESFilmicToneMapping;
  view.toneMappingExposure = 1.12;
  const scene = new T.Scene(), eye = new T.PerspectiveCamera(30, 1, .1, 60);
  // A small lit room, so the foil has something to reflect.
  const room = new T.Scene();
  room.background = new T.Color('#aab4c0');
  for (const [x, y, z, w, h, c, k] of [[0, 6, 3, 9, 3, '#ffffff', 7], [-7, 1, 2, 2, 8, '#dfe6ff', 5], [7, 0, 3, 2, 8, '#ffffff', 4], [0, -6, 2, 10, 2, '#56607a', 1], [0, 1, -8, 6, 6, '#ffffff', 3]]) {
    const m = new T.Mesh(new T.BoxGeometry(w, h, .1), new T.MeshBasicMaterial({ color: new T.Color(c).multiplyScalar(k), side: T.DoubleSide }));
    m.position.set(x, y, z); m.lookAt(0, 0, 0); room.add(m);
  }
  scene.environment = new T.PMREMGenerator(view).fromScene(room, .03).texture;
  const sun = new T.DirectionalLight('#ffffff', 1.5);
  sun.position.set(3, 5, 6); scene.add(sun);

  const back = print([['Amlodipine Tablets IP', 78, 800], ['5 mg', 128, 800], ['Each tablet contains:', 50, 500], ['Amlodipine Besylate IP', 50, 500], ['equivalent to Amlodipine 5 mg', 50, 500]]);
  const silver = new T.MeshStandardMaterial({ color: '#e3e8ee', metalness: 1, roughness: .24 });
  const yours = strip('#3a2fb0', back, silver), twin = strip('#0b8a5e', back, silver), pair = new T.Group();
  yours.position.set(-1.42, .3, 0); yours.rotation.z = .09;
  twin.position.set(1.42, -.3, 0); twin.rotation.z = -.07;
  pair.add(yours, twin); pair.rotation.x = -.12; scene.add(pair);

  let turn = -.35, goal = -.35, held = null, touched = 0, seen = true, last = 0, away = 0;
  const flip = () => { goal += Math.PI; touched = performance.now(); if (still) { turn = goal; draw(); } };
  box.append(view.domElement);
  box.classList.add('live');
  box.onpointerdown = e => { held = { x: e.clientX, goal, moved: false }; };
  addEventListener('pointermove', e => { if (held) { const d = e.clientX - held.x; held.moved ||= Math.abs(d) > 5; goal = held.goal + d * .011; touched = performance.now(); if (still) { turn = goal; draw(); } } });
  addEventListener('pointerup', () => { if (held && !held.moved) flip(); held = null; });
  addEventListener('pointercancel', () => { held = null; });
  box.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); flip(); } };

  function draw() { pair.rotation.y = turn; view.render(scene, eye); }
  function size() {
    const { clientWidth: w, clientHeight: h } = box;
    if (!w || !h) return;
    view.setSize(w, h); eye.aspect = w / h;
    eye.position.set(0, 0, Math.max(12.4, 12.4 * .98 / eye.aspect)); eye.updateProjectionMatrix(); draw();
  }
  new ResizeObserver(size).observe(box);
  new IntersectionObserver(([e]) => { seen = e.isIntersecting; }).observe(box);
  size();
  if (still) return;
  view.setAnimationLoop(now => {
    const dt = Math.min(now - last, 50); last = now;
    if (!seen || document.hidden || !box.clientWidth) return;
    if (!held && now - touched > 3800) { away += dt; if (away > 4200) { away = 0; goal += Math.PI; } } else away = 0;
    turn += (goal - turn) * (1 - Math.exp(-dt / (held ? 60 : 330)));
    pair.position.y = Math.sin(now / 1500) * .07;
    pair.rotation.x = -.12 + Math.sin(now / 2100) * .035;
    draw();
  });
}
start().catch(() => box.classList.add('flat'));       // no 3D on this device: the drawn strip in the page stays
