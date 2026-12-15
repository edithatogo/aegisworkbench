'use strict';
// Real browser acceptance using an explicitly selected public or synthetic WAV.
// No model downloads, patient fixtures, browser sandbox bypass, screenshots or traces.
const assert = require('node:assert/strict');
const {spawn} = require('node:child_process');
const crypto = require('node:crypto');
const fs = require('node:fs/promises');
const {createRequire} = require('node:module');
const path = require('node:path');
const readline = require('node:readline');
const {parseArgs} = require('node:util');
const root = path.resolve(__dirname, '..');
const sha256 = bytes => crypto.createHash('sha256').update(bytes).digest('hex');
const receipt = {schema_version: 1, browser_sandbox: true, external_requests: 0, page_errors: 0, checks: []};
let stage = 'arguments';
let receiptPath;

function argumentsFromCommandLine() {
  const {values} = parseArgs({options: {
    manifest: {type: 'string'}, 'expect-manifest': {type: 'string'}, audio: {type: 'string'},
    'expect-text': {type: 'string'}, python: {type: 'string'}, browser: {type: 'string'}, channel: {type: 'string'},
    entrypoint: {type: 'string'}, receipt: {type: 'string'}, 'launch-probe': {type: 'boolean'}, help: {type: 'boolean'}
  }});
  if (values.help) {
    console.log('Usage: node scripts/dictation_browser_acceptance.cjs --manifest PATH --expect-manifest SHA256 --audio PUBLIC_OR_SYNTHETIC_WAV [--expect-text LITERAL] [--launch-probe] [--python EXECUTABLE] [--browser EXECUTABLE | --channel CHANNEL] [--entrypoint DICTATE_PY] [--receipt NEW_EXTERNAL_JSON]\n' +
      'Use only a non-sensitive speech fixture. Reuses the installed Playwright development dependency.\n' +
      'The full workflow requires --expect-text. --launch-probe only opens and closes the browser; it starts no server, ASR or application UI.\n' +
      'Python defaults to AEGIS_TEST_PYTHON or python3 (python on Windows). Chromium uses its installed Playwright runtime unless --browser or --channel is supplied.\n' +
      'The channel defaults to AEGIS_BROWSER_CHANNEL when set; a channel and --browser are mutually exclusive.\n' +
      'A receipt contains counts and hashes only; downloads are read transiently, and no transcript or screenshot is retained.');
    return null;
  }
  for (const name of ['manifest', 'expect-manifest', 'audio']) {
    if (!values[name]) throw Error('required_argument_missing');
  }
  if (!values['launch-probe'] && !values['expect-text']) throw Error('required_argument_missing');
  if (!/^[a-f0-9]{64}$/.test(values['expect-manifest'])) throw Error('invalid_manifest_digest');
  values.channel = values.channel || process.env.AEGIS_BROWSER_CHANNEL || undefined;
  if (values.browser && values.channel) throw Error('browser_and_channel_mutually_exclusive');
  return values;
}

function ready(child) {
  return new Promise((resolve, reject) => {
    const lines = readline.createInterface({input: child.stdout});
    const finish = (error, line) => {
      clearTimeout(timer); lines.close(); child.removeListener('exit', exited); child.removeListener('error', failed);
      error ? reject(error) : resolve(line);
    };
    const exited = () => finish(Error('startup_exited'));
    const failed = () => finish(Error('startup_failed'));
    const timer = setTimeout(() => finish(Error('startup_timeout')), 60000);
    child.once('exit', exited); child.once('error', failed);
    lines.once('line', line => finish(null, line));
  });
}

function category(error) {
  const message = String(error?.message || '');
  if (stage === 'browser_launch' && (/socket path too long|af_unix path too long/i.test(message)
      || (/\b(?:socket|singleton)\b/i.test(message) && /\bENAMETOOLONG\b/.test(message)))) {
    return 'browser_temporary_path_too_long';
  }
  if (message.includes("Executable doesn't exist") || message.includes('executablePath')) return 'browser_runtime_unavailable';
  if (message.includes('sandbox') && stage === 'browser_launch') return 'browser_sandbox_unavailable';
  if (error?.code === 'MODULE_NOT_FOUND') return 'development_dependency_unavailable';
  if (error?.name === 'TimeoutError' || message.endsWith('_timeout')) return 'timeout';
  if (error?.name === 'AssertionError') return 'assertion';
  if (stage === 'startup') return 'startup_failed';
  return 'acceptance_failed';
}

function launchOptions(args, audio) {
  return {headless: true, chromiumSandbox: true, executablePath: args.browser || undefined,
    channel: args.channel,
    args: ['--use-fake-device-for-media-stream', '--use-file-for-fake-audio-capture=' + audio]};
}

async function main() {
  const args = argumentsFromCommandLine();
  if (!args) return;
  receipt.acceptance_scope = args['launch-probe'] ? 'browser_launch_only'
    : 'public_or_synthetic_browser_workflow_not_actual_microphone_or_domain_accuracy';
  if (args.receipt) {
    const candidate = path.resolve(args.receipt);
    const parent = await fs.realpath(path.dirname(candidate));
    if (parent === root || parent.startsWith(root + path.sep)) throw Error('receipt_must_be_external');
    receiptPath = candidate;
  }
  stage = 'fixture';
  const audio = await fs.realpath(args.audio);
  const manifest = await fs.realpath(args.manifest);
  const entrypoint = await fs.realpath(args.entrypoint || path.join(root, 'dictate.py'));
  const audioSize = (await fs.stat(audio)).size;
  assert(audioSize > 44 && audioSize <= 64 * 1024 * 1024);
  const audioBytes = await fs.readFile(audio);
  assert.equal(audioBytes.length, audioSize);
  assert.equal(audioBytes.toString('ascii', 0, 4), 'RIFF');
  assert.equal(audioBytes.toString('ascii', 8, 12), 'WAVE');
  assert.equal(sha256(await fs.readFile(manifest)), args['expect-manifest']);
  Object.assign(receipt, {fixture_sha256: sha256(audioBytes), manifest_sha256: args['expect-manifest'],
    entrypoint_sha256: sha256(await fs.readFile(entrypoint)), test_sha256: sha256(await fs.readFile(__filename)),
    node_version: process.version, platform: process.platform, architecture: process.arch});
  stage = 'development_dependency';
  let playwright;
  try { playwright = createRequire(path.join(root, 'modules', 'aegisarchive', 'package.json'))('playwright'); }
  catch (_) { playwright = require('playwright'); }
  if (args['launch-probe']) {
    stage = 'browser_launch';
    const browser = await playwright.chromium.launch(launchOptions(args, audio));
    try {
      receipt.browser_version = browser.version();
      receipt.checks.push('browser_launch');
    } finally {
      stage = 'browser_close';
      await browser.close();
    }
    receipt.status = 'passed';
    return;
  }
  const python = args.python || process.env.AEGIS_TEST_PYTHON || (process.platform === 'win32' ? 'python' : 'python3');
  const child = spawn(python, ['-I', '-B', entrypoint, '--manifest', manifest,
    '--expect-manifest', args['expect-manifest'], 'serve'], {cwd: root, stdio: ['ignore', 'pipe', 'pipe']});
  child.stderr.resume();
  const closed = new Promise(resolve => child.once('close', resolve));
  let browser;
  try {
    stage = 'startup';
    const address = new URL(await ready(child));
    assert.equal(address.protocol, 'http:'); assert.equal(address.hostname, '127.0.0.1');
    assert.equal(address.pathname, '/'); assert.equal(address.search, ''); assert.match(address.hash, /^#[A-Za-z0-9_-]{43}$/);
    const origin = address.origin;
    stage = 'browser_launch';
    browser = await playwright.chromium.launch(launchOptions(args, audio));
    receipt.browser_version = browser.version();
    const context = await browser.newContext({viewport: {width: 1180, height: 1000}, serviceWorkers: 'block', acceptDownloads: true});
    await context.grantPermissions(['microphone'], {origin});
    let refusedFormatting = false, transcriptionRequests = 0;
    await context.route('**/*', route => {
      const requested = new URL(route.request().url());
      if (requested.origin !== origin) { receipt.external_requests += 1; return route.abort(); }
      if (requested.pathname === '/transcribe') transcriptionRequests += 1;
      if (requested.pathname === '/format' && !refusedFormatting) {
        refusedFormatting = true;
        return route.fulfill({status: 422, contentType: 'application/json', body: '{"error":"invalid_request"}'});
      }
      return route.continue();
    });
    const page = await context.newPage(); page.setDefaultTimeout(30000);
    page.on('pageerror', () => { receipt.page_errors += 1; });
    page.on('dialog', dialog => dialog.dismiss());
    stage = 'ready'; await page.goto(address.href);
    await page.locator('#status').filter({hasText: 'Ready.'}).waitFor();
    assert.equal(new URL(page.url()).hash, ''); assert(await page.locator('#record').isEnabled());
    receipt.checks.push('connected_without_token_in_address');
    stage = 'import'; await page.locator('#audio-file').setInputFiles(audio);
    await page.locator('#status').filter({hasText: 'Recording ready.'}).waitFor();
    assert(await page.locator('#transcribe').isEnabled()); await page.locator('#format-commands').check();
    stage = 'actual_asr'; await page.locator('#transcribe').click();
    await page.locator('#status').filter({hasText: 'Transcription ready.'}).waitFor({timeout: 360000});
    const raw = await page.locator('#raw-text').inputValue();
    assert(raw.toLowerCase().includes(args['expect-text'].toLowerCase()));
    assert.equal(await page.locator('#raw-text').getAttribute('readonly'), '');
    assert(await page.locator('#export-json').isDisabled());
    assert.equal(await page.locator('#draft').inputValue(), raw);
    assert.equal(await page.locator('#format-commands').isChecked(), false);
    assert((await page.locator('#status').innerText()).includes('formatting could not be applied'));
    assert.equal(transcriptionRequests, 1);
    await page.locator('#timing-details summary').click();
    receipt.timed_segments = await page.locator('#segments button').count();
    if (receipt.timed_segments) await page.locator('#segments button').first().click();
    else assert((await page.locator('#timing-help').innerText()).includes('No timestamps'));
    receipt.checks.push('browser_conversion_and_real_local_asr', 'audio_segments_or_explicit_missing_timestamps',
      'formatting_failure_preserves_raw_without_recognition_retry');
    stage = 'review_and_export';
    const edited = raw + '\nManually edited synthetic review.';
    await page.locator('#draft').fill(edited); await page.locator('#reviewed').check();
    assert(await page.locator('#export-text').isEnabled());
    await page.locator('#draft').fill(edited + ' Updated.');
    assert.equal(await page.locator('#reviewed').isChecked(), false); assert(await page.locator('#export-text').isDisabled());
    await page.locator('#reviewed').check();
    const downloaded = page.waitForEvent('download'); await page.locator('#export-json').click();
    const download = await downloaded;
    const document = JSON.parse(await fs.readFile(await download.path(), 'utf8'));
    assert.equal(document.transcription.raw_text, raw); assert.equal(document.document.text, edited + ' Updated.');
    assert.equal(document.document.reviewed, true); assert.equal(document.document.manually_edited, true);
    assert.equal(document.transcription.source.sha256, document.browser_audio.normalized_sha256);
    assert.equal(document.browser_audio.original_sha256, receipt.fixture_sha256);
    const textDownload = page.waitForEvent('download'); await page.locator('#export-text').click();
    assert.equal(await fs.readFile(await (await textDownload).path(), 'utf8'), edited + ' Updated.\n');
    assert.deepEqual(await context.storageState(), {cookies: [], origins: []});
    receipt.checks.push('review_reset_after_edit', 'text_and_provenance_json_export');
    stage = 'clear'; await page.locator('#clear').click();
    assert.equal(await page.locator('#raw-text').inputValue(), ''); assert.equal(await page.locator('#draft').inputValue(), '');
    assert.equal(await page.locator('#review').isVisible(), false);
    receipt.checks.push('clear_removes_local_document_and_no_browser_storage');
    stage = 'synthetic_microphone'; await page.locator('#record').click();
    await page.locator('#status').filter({hasText: 'Recording. Stop'}).waitFor();
    await page.locator('#recording-time').filter({hasText: /0:0[2-9]/}).waitFor();
    await page.locator('#stop').click(); await page.locator('#status').filter({hasText: 'Recording ready.'}).waitFor();
    assert(await page.locator('#audio').isVisible()); assert(await page.locator('#stop').isDisabled());
    receipt.checks.push('fake_microphone_explicit_start_stop_and_wav_prepare');
    await page.locator('#clear').click(); assert.equal(receipt.page_errors, 0); assert.equal(receipt.external_requests, 0);
    receipt.status = 'passed';
  } finally {
    try { if (browser) await browser.close(); }
    finally {
      if (child.exitCode === null && child.signalCode === null) child.kill('SIGTERM');
      await closed;
    }
  }
}

main().catch(error => {
  Object.assign(receipt, {status: 'failed', stage, failure: category(error)});
  process.exitCode = 1;
}).finally(async () => {
  if (!receipt.status) return;
  const data = JSON.stringify(receipt, null, 2) + '\n';
  if (receiptPath) {
    try { await fs.writeFile(receiptPath, data, {flag: 'wx', mode: 0o600}); }
    catch (_) { receipt.receipt_write_failed = true; process.exitCode = 1; }
  }
  console.log(JSON.stringify(receipt));
});
