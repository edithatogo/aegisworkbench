const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {join} = require('node:path');
const {test} = require('node:test');
const vm = require('node:vm');

const root = join(__dirname, '../..');
const scope = 'http://0123456789abcdef0123456789abcdef.localhost:8123/0123456789abcdef0123456789abcdef/';

function harness() {
  const handlers = {};
  const clients = [];
  const controller = {};
  let live = true;
  let unregistered = 0;
  const registration = {scope, async unregister() { unregistered++; return true; }};
  const worker = vm.createContext({
    URL, Response, Request, AbortController, TextDecoder,
    importScripts() {},
    self: {registration, clients: {async matchAll() { return clients; }},
      addEventListener(name, handler) { handlers[name] = handler; }},
    async fetch(request) {
      if (!live) throw new TypeError('Synthetic server shutdown');
      const name = new URL(request.url).pathname.slice(new URL(scope).pathname.length);
      if (name === 'health') return new Response(null, {status: 204});
      if (name === 'stop') { live = false; return new Response(null, {status: 204}); }
      throw new Error('Unexpected network request');
    },
  });
  vm.runInContext(readFileSync(join(root, 'web/replay/worker.js'), 'utf8'), worker);
  vm.runInContext('archive = Promise.resolve({urlList: [], getRecord() { return null; }})', worker);
  function fetchThroughWorker(input, options = {}) {
    const request = new Request(new URL(input, scope), options);
    let response;
    handlers.fetch({request, respondWith(promise) { response = promise; }});
    return response;
  }
  async function page() {
    const listeners = {};
    const timers = new Map();
    let nextTimer = 0;
    const frame = {hidden: false, contentDocument: {title: 'private page', body: {replaceChildren() { this.cleared = true; }}}, addEventListener() {}};
    const pages = {disabled: false, options: [], replaceChildren() { this.options = []; }, addEventListener() {}};
    const status = {textContent: ''};
    const stop = {disabled: false, addEventListener(name, handler) { this[name] = handler; }};
    const elements = {replayFrame: frame, pages, status, stop};
    const serviceWorker = {controller, async register() { return registration; },
      addEventListener(name, handler) { listeners[name] = handler; }};
    clients.push({postMessage(data) { listeners.message?.({source: controller, data}); }});
    const context = vm.createContext({
      URL, AbortSignal, navigator: {serviceWorker}, location: new URL(scope),
      document: {getElementById(id) { return elements[id]; }},
      fetch: fetchThroughWorker,
      setTimeout(callback) { const id = ++nextTimer; timers.set(id, callback); return id; },
      clearTimeout(id) { timers.delete(id); },
    });
    vm.runInContext(readFileSync(join(root, 'web/replay/app.js'), 'utf8'), context);
    await vm.runInContext('start()', context);
    return {frame, pages, status, stop, timers, async tick() {
      const [id, callback] = timers.entries().next().value;
      timers.delete(id);
      await callback();
    }};
  }
  return {page, worker, fetchThroughWorker, stopServer() { live = false; },
    get unregistered() { return unregistered; }};
}

test('terminal server loss clears the replay worker and all controlled tabs', async () => {
  const fixture = harness();
  const first = await fixture.page();
  const second = await fixture.page();
  assert.equal((await fixture.fetchThroughWorker('health', {mode: 'same-origin'})).status, 204);
  assert.equal(first.timers.size, 1);
  await first.tick();
  assert.equal(first.frame.hidden, false);
  assert.equal(first.timers.size, 1);

  fixture.stopServer();
  await first.tick();
  for (const page of [first, second]) {
    assert.equal(page.frame.hidden, true);
    assert.equal(page.frame.contentDocument.title, '');
    assert.equal(page.frame.contentDocument.body.cleared, true);
    assert.equal(page.stop.disabled, true);
    assert.equal(page.timers.size, 0);
    assert.match(page.status.textContent, /Replay cleared/);
  }
  assert.equal(vm.runInContext('stopped && archive === null && archiveRead.signal.aborted', fixture.worker), true);
  assert.equal(fixture.unregistered, 1);
});

test('the existing stop control still clears other tabs and shuts down the server', async () => {
  const fixture = harness();
  const first = await fixture.page();
  const second = await fixture.page();
  first.stop.click();
  // The handler is deliberately non-blocking, as it is in a browser event loop.
  await new Promise(resolve => setImmediate(resolve));
  assert.match(first.status.textContent, /Replay stopped/);
  assert.match(second.status.textContent, /Replay cleared/);
  assert.equal(first.frame.hidden && second.frame.hidden, true);
  assert.equal(fixture.unregistered, 1);
  assert.equal((await fixture.fetchThroughWorker('health', {mode: 'same-origin'})).status, 404);
});
