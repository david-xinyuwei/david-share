const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const path = require('node:path');
const { test } = require('node:test');
const vm = require('node:vm');
const { pathToFileURL } = require('node:url');

const source = readFileSync(path.join(__dirname, '..', 'static', 'viewer-bridge.js'), 'utf8');
const RENDER_ID = '7';

// Minimal DOM/WebGL stand-in: the bridge only needs a canvas whose getContext it can wrap, a controllable
// clock, and a parent window to postMessage to. Time is driven manually so the 30 s budget costs no real time.
function harness({ visible = true, texts = [], errorBox = null } = {}) {
  const messages = [];
  const listeners = {};
  let now = 0;
  let timers = [];
  let nextTimerId = 1;

  class HTMLCanvasElement {}
  HTMLCanvasElement.prototype.getContext = function (type, attributes) {
    if (type !== 'webgl2' && type !== 'webgl' && type !== 'experimental-webgl') return null;
    this.contextAttributes = attributes;
    return this.gl ||= {
      FRAMEBUFFER_BINDING: 36006,
      framebuffer: null, lost: false,
      getParameter() { return this.framebuffer; },
      isContextLost() { return this.lost; },
      drawArrays() {},
      drawElements() {},
      drawArraysInstanced() {},
      drawElementsInstanced() {},
    };
  };

  const canvas = Object.assign(Object.create(HTMLCanvasElement.prototype), {
    width: 1280, height: 720, isConnected: true,
    toDataURL: () => 'data:image/png;base64,SNAPSHOT',
  });

  const context = vm.createContext({
    HTMLCanvasElement,
    performance: { now: () => now },
    setTimeout: (fn, ms) => { const id = nextTimerId++; timers.push({ id, fn, at: now + (ms || 0) }); return id; },
    clearTimeout: (id) => { timers = timers.filter((t) => t.id !== id); },
    document: {
      currentScript: { dataset: { renderId: RENDER_ID }, src: 'https://studio.example.com/static/viewer-bridge.js' },
      visibilityState: 'visible',
      body: { innerText: 'Cold plate 320 mm' },
      querySelectorAll: (selector) => (selector.includes('button') ? texts : errorBox ? [errorBox] : []).map((textContent) => ({ textContent, getAttribute: () => null })),
    },
    console: { error() {} },
    parent: { postMessage: (msg) => messages.push(msg) },
    URL,
    Event: class { constructor(type) { this.type = type; } },
  });
  context.window = context;
  context.window.innerWidth = visible ? 1280 : 0;
  context.window.innerHeight = visible ? 720 : 0;
  context.window.addEventListener = (name, fn) => { (listeners[name] = listeners[name] || []).push(fn); };
  context.window.dispatchEvent = (ev) => (listeners[ev.type] || []).forEach((fn) => fn(ev));

  vm.runInContext(source, context);

  // Advance the fake clock, running any timer the bridge scheduled along the way.
  function advance(ms) {
    const until = now + ms;
    for (let guard = 0; guard < 10000; guard++) {
      const due = timers.filter((t) => t.at <= until).sort((a, b) => a.at - b.at)[0];
      if (!due) break;
      timers = timers.filter((t) => t.id !== due.id);
      now = due.at;
      due.fn();
    }
    now = until;
  }

  return {
    context, canvas, messages, advance,
    of: (type) => messages.find((m) => m.type === type),
    // A scene that draws through its own (module-scoped) renderer.
    draw(target = canvas) {
      const gl = target.getContext('webgl2', { antialias: true });
      gl.drawElements(4, 3, 5123, 0);
      return gl;
    },
    // A scene that follows the contract and publishes its three.js objects.
    publish({ objects = [{ isMesh: true }], calls = 3, width = 1280 } = {}) {
      context.window.__scene = { traverse: (fn) => objects.forEach(fn) };
      context.window.__camera = { isPerspectiveCamera: true };
      context.window.__renderer = {
        domElement: Object.assign(Object.create(HTMLCanvasElement.prototype), { width, height: 720, isConnected: true, toDataURL: () => 'data:image/png;base64,RENDERER' }),
        info: { render: { calls } },
        render() { this.info.render.calls = calls; },
        setSize() {},
      };
    },
    async message(data) {
      const handlers = listeners.message || [];
      for (const fn of handlers) await fn({ source: context.parent, data: { renderId: RENDER_ID, ...data } });
    },
  };
}

test('render-ready carries sampled points of the model in world space, copies of instanced parts included', () => {
  const h = harness();
  // Just enough of three.js: a translation-only matrix and a vector.
  class M { constructor(t = [0, 0, 0]) { this.t = t; } clone() { return new M([...this.t]); } copy(m) { this.t = [...m.t]; return this; } premultiply(m) { this.t = this.t.map((v, i) => v + m.t[i]); return this; } }
  class V { clone() { return new V(); } fromBufferAttribute(a, i) { [this.x, this.y, this.z] = a.at(i); return this; } applyMatrix4(m) { this.x += m.t[0]; this.y += m.t[1]; this.z += m.t[2]; return this; } }
  const mesh = (vertices, at, extra = {}) => ({ isMesh: true, position: new V(), matrixWorld: new M(at), geometry: { attributes: { position: Object.assign(vertices, { count: vertices.length }) } }, ...extra });
  const lug = mesh([[0, 0, 0], [1, 0, 0]], [15, 0, 33.5]);
  const fins = mesh([[0, 0, 0]], [0, 5, 0], { isInstancedMesh: true, count: 3, getMatrixAt(i, m) { m.t = [i * 10, 0, 0]; } });
  h.publish();
  h.context.window.__studioKit = '1.1.0';
  h.context.window.__model = { updateMatrixWorld() {}, traverse: (fn) => [lug, fins].forEach(fn) };
  h.advance(200);
  assert.deepEqual([...h.of('render-ready').points], [15, 0, 33.5, 16, 0, 33.5, 0, 5, 0, 10, 5, 0, 20, 5, 0]);

  const bare = harness();
  bare.publish();
  bare.advance(200);
  assert.deepEqual([...bare.of('render-ready').points], []);
});

test('animation frames never get a timestamp earlier than the moment they run', () => {
  // nb_thermal (GPT-6.2, 2026-12-13): last = performance.now() at load, first rAF stamp earlier -> dt < 0 -> getPointAt(u < 0).
  const h = harness();
  let queued = null;
  h.context.window.requestAnimationFrame = (cb) => { queued = cb; return 1; };
  h.context.window.cancelAnimationFrame = () => {};
  vm.runInContext(source, h.context);   // a second bridge instance wraps the stub above
  h.advance(100);
  const loadedAt = h.context.performance.now();
  let got = null;
  h.context.window.requestAnimationFrame((ts) => { got = ts; });
  h.advance(4);
  queued(loadedAt - 12);   // the frame began before the scene read performance.now()
  assert.ok(got >= loadedAt, `callback stamp ${got} < ${loadedAt}`);
  queued(loadedAt + 500);
  assert.equal(got, loadedAt + 500, 'a stamp later than now is passed through unchanged');
});

test('a background tab gets its animation frames from a timer, and can cancel them', () => {
  const h = harness();
  const native = [], cancelled = [];
  h.context.window.requestAnimationFrame = (cb) => native.push(cb);
  h.context.window.cancelAnimationFrame = (id) => cancelled.push(id);
  vm.runInContext(source, h.context);
  h.context.document.visibilityState = 'hidden';
  const seen = [];
  h.context.window.requestAnimationFrame((ts) => seen.push(ts));
  h.context.window.cancelAnimationFrame(h.context.window.requestAnimationFrame(() => seen.push('cancelled')));
  h.advance(50);
  assert.deepEqual([seen.length, seen[0] > 0, native.length, cancelled.length], [1, true, 0, 0]);
  h.context.document.visibilityState = 'visible';
  h.context.window.cancelAnimationFrame(h.context.window.requestAnimationFrame(() => {}));
  assert.deepEqual([native.length, cancelled], [1, [1]]);
});

test('a scene that shows its own error text fails with that text, without waiting for the budget', () => {
  const h = harness({ errorBox: 'TypeError: plate is not defined' });
  h.advance(5000);
  assert.match(h.of('render-error').message, /plate is not defined/);
});

test('the finished scene reports its buttons and texts, and metal without texture coordinates is not drawn white', () => {
  const h = harness({ texts: [' Section ', 'Explode', ''] });
  const metal = { anisotropy: 0.7 }, mapped = { anisotropy: 0.7 };
  h.publish({ objects: [{ isMesh: true, geometry: { attributes: {} }, material: metal },
                        { isMesh: true, geometry: { attributes: { uv: {} } }, material: mapped }] });
  h.advance(1000);
  const ready = h.of('render-ready');
  assert.deepEqual([...ready.controls], ['Section', 'Explode']);
  assert.equal(ready.labels, 'Cold plate 320 mm');
  assert.deepEqual([metal.anisotropy, mapped.anisotropy], [0, 0.7]);
});

test('a scene that draws without publishing the globals contract is a degraded success, not a failure', () => {
  const h = harness();
  h.draw();
  h.advance(30000);
  assert.equal(h.of('render-error'), undefined);
  const ready = h.of('render-ready');
  assert.ok(ready, 'expected render-ready');
  assert.equal(ready.degraded, true);
  assert.equal(ready.missing, '__scene / __camera / __renderer');
  assert.equal(ready.canExportGlb, false);
  assert.equal(ready.canInspect, false);
});

test('the degraded result arrives well before the 30 s budget expires', () => {
  const h = harness();
  h.draw();
  h.advance(3000);
  assert.equal(h.of('render-ready'), undefined, 'the globals contract must get priority first');
  h.advance(4000);
  assert.equal(h.of('render-ready').degraded, true);
});

test('the published globals contract still wins and reports a full, non-degraded render', () => {
  const h = harness();
  h.publish();
  h.draw();
  h.advance(1000);
  const ready = h.of('render-ready');
  assert.equal(ready.meshes, 1);
  assert.equal(ready.degraded, undefined);
  assert.equal(ready.canExportGlb, true);
  assert.equal(ready.canInspect, true);
});

test('a scene drawn only from sprites, lines or points counts as rendered', () => {
  for (const object of [{ isSprite: true }, { isLine: true }, { isPoints: true }]) {
    const h = harness();
    h.publish({ objects: [object] });
    h.advance(1000);
    assert.equal(h.of('render-ready').meshes, 1, JSON.stringify(object));
    assert.equal(h.of('render-error'), undefined);
  }
});

test('a page that never draws anything still fails with the explicit timeout', () => {
  const h = harness();
  h.advance(30000);
  assert.equal(h.of('render-ready'), undefined);
  assert.match(h.of('render-error').message, /No rendered 3D scene within 30 seconds/);
});

test('a detached or zero-sized canvas is not accepted as a rendered scene', () => {
  for (const broken of [{ isConnected: false }, { width: 0 }]) {
    const h = harness();
    Object.assign(h.canvas, broken);
    h.draw();
    h.advance(30000);
    assert.equal(h.of('render-ready'), undefined, JSON.stringify(broken));
    assert.ok(h.of('render-error'));
  }
});

test('hidden time is not counted against the budget, so a background tab is never failed', () => {
  const h = harness({ visible: false });
  h.draw();
  h.advance(60000);
  assert.equal(h.of('render-error'), undefined);
  assert.equal(h.of('render-ready'), undefined);
});

test('WebGL contexts keep the last frame readable so degraded snapshots are not blank', async () => {
  const h = harness();
  const gl = h.draw();
  assert.equal(typeof gl.drawElements, 'function', 'the instrumented context stays usable by the scene');
  assert.equal(h.canvas.contextAttributes.preserveDrawingBuffer, true);
  assert.equal(h.canvas.contextAttributes.antialias, true, 'the scene\'s own attributes must survive');
  h.advance(30000);
  await h.message({ type: 'export-png' });
  assert.equal(h.of('png').url, 'data:image/png;base64,SNAPSHOT');
});

test('snapshots prefer a freshly rendered frame when the renderer is published', async () => {
  const h = harness();
  h.publish();
  h.advance(1000);
  await h.message({ type: 'export-png' });
  assert.equal(h.of('png').url, 'data:image/png;base64,RENDERER');
});

test('GLB export explains the missing contract instead of throwing an opaque type error', async () => {
  const h = harness();
  h.draw();
  h.advance(30000);
  await h.message({ type: 'export-glb' });
  assert.match(h.of('export-error').message, /window\.__scene/);
});

test('non-WebGL canvas contexts are passed through untouched', () => {
  const h = harness();
  assert.equal(h.canvas.getContext('2d'), null);         // the stub only serves WebGL
  assert.equal(h.canvas.contextAttributes, undefined);   // and 2d requests are never rewritten
});

test('repeated getContext calls do not wrap the same draw method twice', () => {
  const h = harness();
  const gl = h.draw(), draw = gl.drawElements;
  assert.equal(h.canvas.getContext('webgl2').drawElements, draw);
});

test('empty, offscreen and lost-context draws cannot turn a blank canvas into a success', () => {
  for (const kind of ['empty', 'zero-instances', 'offscreen', 'lost', 'resized']) {
    const h = harness();
    const gl = h.canvas.getContext('webgl2');
    if (kind === 'offscreen') gl.framebuffer = {};
    if (kind === 'lost') gl.lost = true;
    if (kind === 'zero-instances') gl.drawElementsInstanced(4, 3, 5123, 0, 0);
    else gl.drawElements(4, kind === 'empty' ? 0 : 3, 5123, 0);
    if (kind === 'resized') h.canvas.width = 640;
    h.advance(30000);
    assert.equal(h.of('render-ready'), undefined, kind);
    assert.ok(h.of('render-error'), kind);
  }
});

test('each WebGL draw entry point can prove canvas rendering', () => {
  for (const [name, args] of [
    ['drawArrays', [4, 0, 3]], ['drawElements', [4, 3, 5123, 0]],
    ['drawArraysInstanced', [4, 0, 3, 2]], ['drawElementsInstanced', [4, 3, 5123, 0, 2]],
  ]) {
    const h = harness();
    h.canvas.getContext('webgl2')[name](...args);
    h.advance(7000);
    assert.ok(h.of('render-ready'), name);
  }
});

test('degraded readiness preserves independently published metrics, stages and GLB source', () => {
  const h = harness();
  h.context.__model = {};
  h.context.__metrics = [{ label: 'rate', value: '10', unit: 'units/h' }];
  h.context.__hotspots = [{ id: 'station', label: 'Station' }];
  h.context.__focus = () => {};
  h.context.__stages = [{ title: 'Assembly', text: 'Running' }];
  h.context.__setStage = () => {};
  h.draw(); h.advance(7000);
  const ready = h.of('render-ready');
  assert.equal(ready.canExportGlb, true);
  assert.equal(ready.metrics[0].value, '10');
  assert.equal(ready.hotspots[0].id, 'station');
  assert.equal(ready.stages[0].title, 'Assembly');
});

test('runtime exceptions remain errors even after a canvas has drawn', () => {
  const h = harness();
  h.draw();
  h.context.dispatchEvent({ type: 'error', message: 'Scene crashed' });
  h.advance(30000);
  assert.equal(h.of('render-ready'), undefined);
  assert.equal(h.of('render-error').message, 'Scene crashed');
});

test('messages from unrelated frames cannot trigger exports', async () => {
  const h = harness();
  h.draw(); h.advance(7000);
  h.context.dispatchEvent({ type: 'message', source: {}, data: { type: 'export-png', renderId: RENDER_ID } });
  await h.message({ type: 'export-png', renderId: 'stale-render' });
  assert.equal(h.of('png'), undefined);
});

test('engineering view requests fail explicitly when only a canvas was published', async () => {
  const harnessInstance = harness();
  harnessInstance.draw(); harnessInstance.advance(7000);
  await harnessInstance.message({ type: 'workspace', options: { layout: 'quad' } });
  assert.match(harnessInstance.of('workspace-error').message, /scene, camera and renderer/);
  assert.equal(harnessInstance.of('render-error'), undefined);
});

test('quad view covers every pixel once even at odd viewport dimensions', async () => {
  const { viewportRects } = await import(pathToFileURL(path.join(__dirname, '..', 'static', 'viewer-workspace.mjs')));
  const rects = viewportRects(801, 603, 'quad');
  assert.equal(rects.length, 4);
  assert.equal(rects.reduce((area, rect) => area + rect.width * rect.height, 0), 801 * 603);
  assert.deepEqual(rects.map(rect => rect.name), ['top', 'perspective', 'front', 'right']);
  assert.equal(rects[0].left + rects[0].width, rects[1].left);
  assert.equal(rects[0].top + rects[0].height, rects[2].top);
  assert.equal(viewportRects(390, 520, 'single').length, 1);
});

test('perspective and orthographic cameras frame thin, tall and wide real geometry without clipping', async () => {
  const { frameCamera } = await import(pathToFileURL(path.join(__dirname, '..', 'static', 'viewer-workspace.mjs')));
  const THREE = await import(pathToFileURL(path.join(__dirname, '..', 'static', 'vendor', 'three', 'three.module.js')));
  for (const dimensions of [[320, 12, 180], [32, 120, 40], [10, 10, 1800]]) {
    const bounds = new THREE.Box3(new THREE.Vector3(-20, 5, 30), new THREE.Vector3(dimensions[0] - 20, dimensions[1] + 5, dimensions[2] + 30));
    for (const [width, height] of [[640, 300], [190, 380]]) {
      for (const name of ['perspective', 'top', 'front', 'right']) {
        const camera = name === 'perspective' ? new THREE.PerspectiveCamera(38) : new THREE.OrthographicCamera();
        const direction = new THREE.Vector3(...({ perspective: [1, 0.72, 1.15], top: [0, 1, 0], front: [0, 0, 1], right: [1, 0, 0] }[name])).normalize();
        const up = name === 'top' ? new THREE.Vector3(0, 0, -1) : new THREE.Vector3(0, 1, 0);
        frameCamera(THREE, camera, bounds, width, height, direction, up);
        for (const horizontal of [bounds.min.x, bounds.max.x]) for (const vertical of [bounds.min.y, bounds.max.y]) for (const depth of [bounds.min.z, bounds.max.z]) {
          const projected = new THREE.Vector3(horizontal, vertical, depth).project(camera);
          assert.ok(Math.abs(projected.x) <= 1 && Math.abs(projected.y) <= 1 && Math.abs(projected.z) <= 1, `${name}: ${dimensions} in ${width}x${height}`);
        }
      }
    }
  }
});

test('engineering view orientation follows both Z-up cold plates and Y-up assemblies', async () => {
  const { modelViews } = await import(pathToFileURL(path.join(__dirname, '..', 'static', 'viewer-workspace.mjs')));
  const THREE = await import(pathToFileURL(path.join(__dirname, '..', 'static', 'vendor', 'three', 'three.module.js')));
  for (const sourceUp of [new THREE.Vector3(0, 0, 1), new THREE.Vector3(0, 1, 0)]) {
    const axes = modelViews(THREE, sourceUp);
    assert.ok(axes.directions.top.equals(sourceUp));
    assert.equal(axes.topUp.dot(axes.directions.top), 0);
    assert.equal(axes.up.dot(axes.directions.front), 0);
    assert.equal(axes.up.dot(axes.directions.right), 0);
  }
});
