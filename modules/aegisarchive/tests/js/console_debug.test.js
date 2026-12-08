const {test} = require('node:test');
const assert = require('node:assert/strict');
const {ArchiveConsole} = require('../../optional/browser_capture/archive_console.js');
const {NativeCapture} = require('../../web/lib/native_capture.js');
const tick = () => new Promise(resolve => setImmediate(resolve));

test('terminal debug blocks failed activation and pauses on delivery failure', async t => {
  const original = NativeCapture.archive;
  let failStart = true, failDelivery = false, active = false, saved = 0;
  const calls = [];
  NativeCapture.archive = async () => ({session: {async call(action, payload) {
    calls.push({action, payload});
    if (action === 'debug-status') return {active, failed: false, log_file: 'fixture.jsonl', saved_events: saved};
    if (action === 'debug-start') {
      if (failStart) throw Object.assign(Error('storage'), {diagnostic: {stage: 'storage'}});
      active = true;
      return {client_id: 'fixture', next_sequence: 0, log_file: 'fixture.jsonl', saved_events: saved};
    }
    if (failDelivery) throw Object.assign(Error('storage'), {diagnostic: {stage: 'storage'}});
    saved += payload.events.length;
    return {next_sequence: payload.sequence + payload.events.length, saved_events: saved};
  }}});
  const client = new ArchiveConsole({});
  client.station = new URL('http://127.0.0.1:8000');
  t.after(() => { NativeCapture.archive = original; clearInterval(client.debugTimer); });
  await assert.rejects(client.execute({command: 'debug-start'}));
  assert.equal(client.debugRecorder.terminal, true);
  await assert.rejects(client.execute({command: 'start'}), error => error.code === 'debug_unavailable');
  failStart = false;
  const started = await client.execute({command: 'debug-start'});
  assert.equal(started.client.active, true);
  await tick();
  assert.equal(calls.find(call => call.action === 'debug-start' && call.payload.source === 'terminal').payload.source, 'terminal');
  assert.ok(calls.some(call => call.action === 'debug-events' && call.payload.events[0].event === 'terminal_attached'));
  client.crawler = {isRunning: true, isPaused: false, resourceOutcomes: new Map(),
    getProgressStats() { return {visitedCount: 1, queueLength: 2}; },
    pause() { this.isPaused = true; }};
  client.state = 'running';
  failDelivery = true;
  client.debugRecorder.record('progress', {visitedCount: 1});
  await tick();
  assert.equal(client.crawler.isPaused, true);
  const status = await client.execute({command: 'debug-status'});
  assert.equal(status.client.terminal, true);
  assert.equal(status.client.pending, 1);
  assert.equal(client.status().debug.terminal, true);
  await assert.rejects(client.execute({command: 'resume'}), error => error.code === 'debug_unavailable');
  client.crawler.streamerAttached = true;
  client.archive = {generation: 1};
  let closed = false;
  client.closeTransport = () => { closed = true; };
  await assert.rejects(client.suspend(), error => error.code === 'debug_unavailable');
  assert.equal(closed, false);
  client.checkpointInfo = {generation: 1, visited: 1, queued: 2};
  const summary = await client.execute({command: 'summary'});
  assert.equal(summary.debug.terminal, true);
  assert.ok(summary.debug.saved >= 1);
  assert.equal(summary.checkpoint.generation, 1);
  assert.match(summary.text, /debug/i);
  client.crawler.stop = function() { this.isRunning = false; this.isPaused = false; };
  const stopped = await client.stop();
  assert.equal(stopped.debug.terminal, true);
});

test('terminal debug resumes only after the identical failed batch is acknowledged', async t => {
  const original = NativeCapture.archive;
  let active = false, failing = false, saved = 0;
  const batches = [];
  NativeCapture.archive = async () => ({session: {async call(action, payload) {
    if (action === 'debug-status') return {active, failed: false, saved_events: saved};
    if (action === 'debug-start') {
      active = true;
      return {client_id: 'fixture', next_sequence: 0, log_file: 'fixture.jsonl', saved_events: saved};
    }
    batches.push(JSON.stringify(payload));
    if (failing) throw Error('temporary delivery failure');
    saved += payload.events.length;
    return {next_sequence: payload.sequence + payload.events.length, saved_events: saved};
  }}});
  const client = new ArchiveConsole({});
  client.station = new URL('http://127.0.0.1:8000');
  t.after(() => { NativeCapture.archive = original; clearInterval(client.debugTimer); });
  await client.execute({command: 'debug-start'});
  client.crawler = {isRunning: true, isPaused: false, resourceOutcomes: new Map(),
    getProgressStats() { return {}; }, pause() { this.isPaused = true; }, resume() { this.isPaused = false; }};
  client.state = 'running';
  failing = true;
  client.debugRecorder.record('progress', {visitedCount: 2});
  await tick();
  assert.equal(client.crawler.isPaused, true);
  client.debugRecorder.notify({failed: true, overflow: true, pending: 1});
  await assert.rejects(client.execute({command: 'resume'}), error => error.code === 'debug_unavailable');
  failing = false;
  await client.debugRecorder.flush();
  assert.equal(batches.at(-1), batches.at(-2));
  await client.execute({command: 'resume'});
  assert.equal(client.crawler.isPaused, false);
});
