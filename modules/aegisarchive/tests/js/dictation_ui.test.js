const assert = require('node:assert/strict');
const {readFile} = require('node:fs/promises');
const {join} = require('node:path');
const {webcrypto, createHash} = require('node:crypto');
const {test} = require('node:test');
const vm = require('node:vm');

const root = join(__dirname, '../../portable/dictation_web');
const sha256 = bytes => createHash('sha256').update(bytes).digest('hex');

// Exercise the production handlers with deterministic browser API boundaries.
// The separate Playwright acceptance runner checks actual rendered browser behavior.
async function page({raw = '  Example dictation.\n', failTranscription = false} = {}) {
  const elements = new Map(), downloads = [], requests = [], urls = new Map(), timers = new Map();
  let nextURL = 0, nextTimer = 0, samples = new Float32Array([0, .25, -.5, .75]);
  class Element {
    constructor(id = '', attributes = '') {
      Object.assign(this, {id, value: '', checked: false, disabled: /\bdisabled\b/.test(attributes),
        hidden: /\bhidden\b/.test(attributes), textContent: '', files: [], listeners: new Map(), children: [], src: ''});
    }
    addEventListener(name, callback) {
      if (!this.listeners.has(name)) this.listeners.set(name, []);
      this.listeners.get(name).push(callback);
    }
    async fire(name, event = {}) { for (const callback of this.listeners.get(name) || []) await callback(event); }
    replaceChildren(...children) { this.children = children; }
    append(child) { this.children.push(child); }
    setAttribute(name, value) { this[name] = value; }
    removeAttribute(name) { this[name] = ''; }
    pause() {}
    play() { return Promise.resolve(); }
    load() {}
    focus() {}
    click() {
      if (this.download) downloads.push({name: this.download, blob: urls.get(this.href)});
      else return this.fire('click');
    }
  }
  const html = await readFile(join(root, 'index.html'), 'utf8');
  for (const match of html.matchAll(/<[a-z][^>]*\bid="([^"]+)"[^>]*>/g)) {
    elements.set(match[1], new Element(match[1], match[0]));
  }
  const document = new Element();
  document.hidden = false;
  document.getElementById = id => elements.get(id);
  document.createElement = () => new Element();
  const window = new Element();
  class MetadataAudio extends Element {
    set src(value) { this.audioSource = value; if (value) queueMicrotask(() => this.onloadedmetadata?.()); }
    get src() { return this.audioSource; }
    get duration() { return samples.length / 16000; }
  }
  class AudioContext {
    get destination() { return {}; }
    async decodeAudioData() { return {length: samples.length, duration: samples.length / 16000}; }
    createBufferSource() { return {connect() {}, start() {}}; }
    async startRendering() { return {getChannelData: () => samples}; }
  }
  const URLApi = {
    createObjectURL(blob) { const url = 'blob:fixture-' + ++nextURL; urls.set(url, blob); return url; },
    revokeObjectURL(url) { urls.delete(url); }
  };
  const fetch = async (path, options) => {
    requests.push({path, body: options.body});
    let value;
    if (path === '/status') value = {agentic: false, max_audio_bytes: 64 * 1024 * 1024, max_audio_seconds: 1800};
    else if (path === '/transcribe') {
      if (failTranscription) return {ok: false, json: async () => ({error: 'transcription_timed_out'})};
      value = {schema_version: 1, agentic: false, review_required: true, raw_text: raw, text: raw,
        engine: {name: 'transcribe.cpp', model_sha256: 'a'.repeat(64), executable_sha256: 'b'.repeat(64)},
        source: {sha256: sha256(Buffer.from(await options.body.arrayBuffer())), duration_seconds: samples.length / 16000},
        segments: [], words: [], confidence: null, warnings: raw ? [] : ['no_text_recognised']};
    } else throw Error('Unexpected request');
    return {ok: true, json: async () => value};
  };
  vm.runInNewContext(await readFile(join(root, 'app.js'), 'utf8'), {
    document, window, location: {hash: '#' + 'a'.repeat(43), pathname: '/'}, history: {replaceState() {}},
    navigator: {}, Blob, ArrayBuffer, DataView, Uint8Array, crypto: webcrypto, URL: URLApi,
    Audio: MetadataAudio, OfflineAudioContext: AudioContext, fetch,
    setTimeout(callback) { timers.set(++nextTimer, callback); return nextTimer; },
    clearTimeout(id) { timers.delete(id); }, clearInterval() {},
  }, {filename: 'dictation_web/app.js'});
  await new Promise(resolve => setImmediate(resolve));
  const get = id => { assert(elements.has(id), 'Missing actual UI element: ' + id); return elements.get(id); };
  return {
    get, downloads, requests, urls,
    async importAudio(nextSamples) {
      if (nextSamples) samples = new Float32Array(nextSamples);
      const original = new Blob(['fictional source audio']);
      original.name = 'private-source-name.wav';
      get('audio-file').files = [original];
      await get('audio-file').fire('change');
    },
    async click(id) { await get(id).fire('click'); },
    async edit(text) { get('draft').value = text; await get('draft').fire('input'); },
    async review() { get('reviewed').checked = true; await get('reviewed').fire('change'); },
    async unloadIsWarned() { let warned = false; await window.fire('beforeunload', {preventDefault() { warned = true; }}); return warned; },
    flushDownloadTimers() { for (const callback of timers.values()) callback(); timers.clear(); },
    async downloadedJSON() { return JSON.parse(await downloads.at(-1).blob.text()); },
  };
}

test('explicit prepared recording export preserves exact ASR input without starting recognition', async () => {
  const p = await page();
  assert.equal(p.get('save-audio').disabled, true);
  assert.equal(p.get('export-raw').disabled, true);
  await p.importAudio();
  assert.equal(p.downloads.length, 0);
  assert.equal(p.get('save-audio').disabled, false);
  await p.click('save-audio');
  const bytes = Buffer.from(await p.downloads[0].blob.arrayBuffer());
  assert.match(p.downloads[0].name, /^dictation-recording-[a-f0-9]{12}\.wav$/);
  assert.equal(bytes.toString('ascii', 0, 4), 'RIFF');
  assert.equal(bytes.toString('ascii', 8, 12), 'WAVE');
  assert.equal(bytes.readUInt16LE(22), 1);
  assert.equal(bytes.readUInt32LE(24), 16000);
  assert.equal(bytes.readUInt16LE(34), 16);
  assert.equal(p.requests.filter(r => r.path === '/transcribe').length, 0);
  assert.equal(await p.unloadIsWarned(), true);
  await p.click('transcribe');
  const sent = p.requests.find(r => r.path === '/transcribe').body;
  assert.deepEqual(Buffer.from(await sent.arrayBuffer()), bytes);
  await p.click('export-raw');
  const result = await p.downloadedJSON();
  assert.equal(result.browser_audio.normalized_sha256, sha256(bytes));
  assert.equal(result.transcription.source.sha256, sha256(bytes));
  assert.equal(p.get('export-json').disabled, true);
});

test('raw result export stays unreviewed and unchanged by draft edits or review', async () => {
  const raw = '  Original words, unchanged.\n';
  const p = await page({raw});
  await p.importAudio(); await p.click('transcribe');
  assert.equal(p.downloads.length, 0);
  assert.equal(p.get('export-raw').disabled, false);
  assert.equal(p.get('export-text').disabled, true);
  await p.click('export-raw');
  const original = await p.downloadedJSON();
  assert.match(p.downloads.at(-1).name, /^dictation-raw-[a-f0-9]{12}\.json$/);
  assert.equal(original.transcription.raw_text, raw);
  assert.equal(original.document.text, raw);
  assert.equal(original.document.reviewed, false);
  assert.deepEqual(original.document.formatting_edits, []);
  assert.equal(original.document.reviewed_at, undefined);
  await p.edit('Changed document.'); await p.review();
  await p.click('export-raw');
  assert.deepEqual(await p.downloadedJSON(), original);
  assert.equal(p.get('reviewed').checked, true);
  await p.click('export-json');
  const reviewed = await p.downloadedJSON();
  assert.equal(reviewed.document.text, 'Changed document.');
  assert.equal(reviewed.document.reviewed, true);
  assert.equal(reviewed.transcription.raw_text, raw);
  await p.edit('Further correction.');
  assert.equal(p.get('reviewed').checked, false);
  assert.equal(p.get('export-text').disabled, true);
  assert.equal(p.get('export-json').disabled, true);
  assert.equal(p.get('export-raw').disabled, false);
});

test('an empty ASR result can be retained without inventing or reviewing a document', async () => {
  const p = await page({raw: ''});
  await p.importAudio(); await p.click('transcribe');
  assert.equal(p.get('raw-text').value, '');
  assert.equal(p.get('export-raw').disabled, false);
  await p.click('export-raw');
  const result = await p.downloadedJSON();
  assert.equal(result.transcription.raw_text, '');
  assert(result.transcription.warnings.includes('no_text_recognised'));
  assert.equal(result.document.reviewed, false);
  assert.equal(result.document.text, '');
  await p.review();
  assert.equal(p.get('export-json').disabled, true);
  assert.equal(p.get('export-text').disabled, true);
});

test('Clear removes evidence state and a new recording cannot export the previous raw result', async () => {
  const p = await page();
  await p.importAudio(); await p.click('transcribe');
  await p.click('save-audio'); await p.click('export-raw');
  const oldHash = (await p.downloadedJSON()).browser_audio.normalized_sha256;
  assert.equal(await p.unloadIsWarned(), true);
  await p.click('clear'); p.flushDownloadTimers();
  assert.equal(p.urls.size, 0);
  assert.equal(await p.unloadIsWarned(), false);
  assert.equal(p.get('save-audio').disabled, true);
  assert.equal(p.get('export-raw').disabled, true);
  assert.equal(p.get('raw-text').value, '');
  const saved = p.downloads.length;
  await p.click('save-audio'); await p.click('export-raw');
  assert.equal(p.downloads.length, saved);
  await p.importAudio([0, -.25, .5]);
  assert.equal(p.get('export-raw').disabled, true);
  await p.click('save-audio');
  assert.notEqual(sha256(Buffer.from(await p.downloads.at(-1).blob.arrayBuffer())), oldHash);
});

test('a failed transcription leaves only the recording export available', async () => {
  const p = await page({failTranscription: true});
  await p.importAudio(); await p.click('transcribe');
  assert.equal(p.get('save-audio').disabled, false);
  assert.equal(p.get('export-raw').disabled, true);
  assert.equal(p.downloads.length, 0);
  await p.click('export-raw');
  assert.equal(p.downloads.length, 0);
  await p.click('save-audio');
  assert.equal(p.downloads.length, 1);
});
