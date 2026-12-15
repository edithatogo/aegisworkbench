const assert = require('node:assert/strict');
const {spawn, spawnSync} = require('node:child_process');
const {createHash} = require('node:crypto');
const {once} = require('node:events');
const {existsSync} = require('node:fs');
const {cp, mkdir, mkdtemp, readFile, rm, unlink, writeFile} = require('node:fs/promises');
const http = require('node:http');
const {tmpdir} = require('node:os');
const {join, resolve} = require('node:path');
const {createInterface} = require('node:readline');
const {test} = require('node:test');
const {setTimeout: delay} = require('node:timers/promises');
const vm = require('node:vm');
const WarcWriter = require('../../web/lib/warc_writer.js');

const root = resolve(__dirname, '../..');
const entry = join(root, 'optional/browser_capture/archive_console.js');
const venv = join(root, '.venv', ...(process.platform === 'win32' ? ['Scripts', 'python.exe'] : ['bin', 'python']));
const python = process.env.AEGIS_ARCHIVE_TEST_PYTHON || (existsSync(venv) ? venv : 'python3');
const pythonOK = spawnSync(python, ['-c', 'import sys; sys.exit(sys.version_info[:2] != (3, 15))']).status === 0;

function one(station, request, exitCode = 0) {
  const args = [entry, '--python', python, '--request', JSON.stringify(request)];
  if (station) args.push('--station', station);
  const result = spawnSync(process.execPath, args, {cwd: root, encoding: 'utf8', timeout: 15000});
  assert.equal(result.status, exitCode, result.stderr + '\n' + result.stdout);
  return JSON.parse(result.stdout);
}

async function ask(station, request, exitCode = 0) {
  const client = peer(station);
  const response = await client.request(request);
  client.child.stdin.end();
  assert.equal((await client.exited)[0], exitCode);
  return response;
}

function peer(station) {
  const args = [entry, '--python', python];
  if (station) args.push('--station', station);
  args.push('--stdio');
  const child = spawn(process.execPath, args, {
    cwd: root, stdio: ['pipe', 'pipe', 'inherit'],
  });
  const input = createInterface({input: child.stdout})[Symbol.asyncIterator]();
  const exited = once(child, 'exit');
  let count = 0;
  return {
    child, exited,
    async request(message) {
      const id = String(++count);
      child.stdin.write(JSON.stringify({...message, id}) + '\n');
      const line = await input.next();
      assert.equal(line.done, false);
      const response = JSON.parse(line.value);
      assert.equal(response.id, id);
      return response;
    },
  };
}

function value(answer) {
  assert.equal(answer.ok, true, JSON.stringify(answer));
  return answer.result;
}

const stationCode = [
  'import sys, time',
  'from pathlib import Path',
  'from cli import launch',
  'class Fixture(launch.AegisArchiveHandler):',
  '    def log_message(self, *args): pass',
  '    def do_GET(self):',
  '        if "file-fixtures" in sys.argv[2:] and self.path in ("/fixture-profile.json", "/fixture-coverage.json", "/resume-settings.json", "/fixture-redirect.json"):',
  '            if not self._pre_flight_checks(): return',
  '            if self.path == "/fixture-redirect.json":',
  '                self.send_response(302); self.send_header("Location", "http://127.0.0.1:1/forbidden"); self.end_headers(); return',
  '            path = Path(sys.argv[1]) / self.path[1:]',
  '            if not path.is_file(): self.send_error(404); return',
  '            body = path.read_bytes()',
  '            self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body); return',
  '        super().do_GET()',
  '    def do_POST(self):',
  '        if "hold-start" in sys.argv[2:] and self.path == "/__station/capture/start":',
  '            directory = Path(sys.argv[1])',
  '            (directory / "start-seen").touch()',
  '            deadline = time.monotonic() + 5',
  '            while not (directory / "release-start").is_file() and time.monotonic() < deadline:',
  '                time.sleep(0.02)',
  '        if "hold-start" in sys.argv[2:] and self.path == "/__station/capture/stop":',
  '            (Path(sys.argv[1]) / "stop-seen").touch()',
  '        if "debug-failure" in sys.argv[2:] and self.path == "/__station/capture/debug-events" and (Path(sys.argv[1]) / "fail-debug").exists():',
  '            self.rfile.read(int(self.headers.get("Content-Length", "0")))',
  '            body = __import__("json").dumps({"error": "Synthetic debug delivery failure"}).encode()',
  '            self.send_response(503)',
  '            self.send_header("Content-Type", "application/json")',
  '            self.send_header("Content-Length", str(len(body)))',
  '            self.end_headers()',
  '            self.wfile.write(body)',
  '            return',
  '        super().do_POST()',
  'server = launch.ThreadingHTTPServer(("127.0.0.1", 0), Fixture)',
  'port = server.server_port',
  'Fixture.allowed_hosts = {f"127.0.0.1:{port}"}',
  'server.capture_bridge = launch.capture_bridge.CaptureBridge(Path(sys.argv[1]) / "capture-logs", port)',
  'print(f"http://127.0.0.1:{port}", flush=True)',
  'server.serve_forever()',
].join('\n');

async function station(t, directory, ...args) {
  const process = spawn(python, ['-u', '-c', stationCode, directory, ...args], {cwd: root, stdio: ['ignore', 'pipe', 'inherit']});
  const exited = once(process, 'exit');
  exited.catch(() => {});
  t.after(async () => {
    if (process.exitCode === null && process.signalCode === null) process.kill();
    await exited;
  });
  const lines = createInterface({input: process.stdout});
  const address = await Promise.race([
    once(lines, 'line'),
    once(process, 'close').then(([code, signal]) => { throw new Error(`Fixture station exited before binding (${signal ?? code})`); }),
  ]);
  return address[0];
}

async function site(t, serve) {
  const server = http.createServer(serve);
  server.listen(0, '127.0.0.1');
  await once(server, 'listening');
  t.after(() => { server.closeAllConnections(); server.close(); });
  return 'http://127.0.0.1:' + server.address().port;
}

async function fixtureProfile(target) {
  const profile = JSON.parse(await readFile(join(root, 'profiles/default_polite.json'), 'utf8'));
  profile.target.allowed_domains = ['127.0.0.1'];
  profile.target.seed_urls.tier_1_core = [target];
  profile.target.max_pages = 6;
  Object.assign(profile.politeness, {min_delay_ms: 250, max_delay_ms: 250, max_requests_per_minute: 100});
  return profile;
}

const fixtureGate = {timeout: 20000, skip: !pythonOK && 'Archive station tests require a qualified Python 3.15 interpreter'};

test('Archive CLI advertises offline tasks and refuses an external station', () => {
  assert.ok(value(one(null, {command: 'help'})).commands.includes('record'));
  assert.ok(value(one(null, {command: 'profiles'})).profiles.includes('default_polite'));
  assert.equal(one(null, {command: 'discover'}, 1).error.code, 'station_required');
  const rejected = spawnSync(process.execPath, [entry, '--station', 'https://example.org', '--stdio'], {encoding: 'utf8'});
  assert.equal(rejected.status, 64);
});

test('GUI guide is available through terminal help', async () => {
  const gui = await readFile(join(root, 'web/index.html'), 'utf8');
  const start = gui.indexOf('<!-- Guide & Help Modal -->');
  const end = gui.indexOf('<script type="text/plain" id="consoleBootstrap">', start);
  assert.ok(start >= 0 && end > start);
  const guiText = gui.slice(start, end)
    .replaceAll('<strong>', '').replaceAll('</strong>', '')
    .replaceAll('<code>', '').replaceAll('</code>', '')
    .replaceAll('&amp;', '&').replace(/\s+/g, ' ');
  const guide = value(one(null, {command: 'help', topic: 'guide'})).guide;
  assert.equal(guide.length, 4);
  for (const section of guide) {
    assert.ok(guiText.includes(section.title), section.title);
    assert.ok(guiText.includes(section.text), section.text);
  }
  assert.equal(one(null, {command: 'help', topic: 'unknown'}, 1).error.code, 'invalid_request');
});

test('archive export preserves memory and saved bytes and rejects tampering', async t => {
  const {ArchiveConsole} = require(entry);
  assert.equal(typeof ArchiveConsole, 'function');
  const directory = await mkdtemp(join(tmpdir(), 'aegis-archive-export-'));
  t.after(() => rm(directory, {recursive: true, force: true}));
  const fixture = {warc: Buffer.concat([Buffer.from('fictional WARC bytes'), Buffer.alloc(131089, 'a')]),
    cdx: Buffer.from('fictional CDX bytes')};
  const archives = Object.fromEntries(Object.entries(fixture).map(([kind, bytes]) => [kind, {
    bytes: bytes.length, sha256: createHash('sha256').update(bytes).digest('hex'),
  }]));
  const client = new ArchiveConsole({});
  await assert.rejects(client.execute({command: 'archive-export', kind: 'warc', output: join(directory, 'empty')}));
  client.results = {storageReceipt: null, warcBlob: new Blob([fixture.warc]),
    cdxBlob: new Blob([fixture.cdx]), coverage: {archives}};
  for (const kind of ['warc', 'cdx']) {
    const output = join(directory, 'memory.' + kind);
    const result = await client.execute({command: 'archive-export', kind, output});
    assert.equal(result.sha256, archives[kind].sha256);
    assert.deepEqual(await readFile(output), fixture[kind]);
    await assert.rejects(client.execute({command: 'archive-export', kind, output}));
    assert.deepEqual(await readFile(output), fixture[kind]);
  }
  const saved = join(directory, 'saved.warc');
  await writeFile(saved, fixture.warc);
  client.results.storageReceipt = {warc_path: saved, archives};
  const copy = join(directory, 'copy.warc');
  await client.execute({command: 'archive-export', kind: 'warc', output: copy});
  assert.deepEqual(await readFile(copy), fixture.warc);
  await assert.rejects(client.execute({command: 'archive-export', kind: 'warc', output: join(root, 'forbidden.warc')}));
  assert.equal(existsSync(join(root, 'forbidden.warc')), false);
  await writeFile(saved, Buffer.alloc(fixture.warc.length, 'x'));
  const rejected = join(directory, 'rejected.warc');
  await assert.rejects(client.execute({command: 'archive-export', kind: 'warc', output: rejected}));
  assert.equal(existsSync(rejected), false);
  await assert.rejects(client.execute({command: 'archive-export', kind: 'invalid', output: rejected}));
});

test('selected profile persists in the terminal session and rejects invalid replacement', fixtureGate, async t => {
  const client = peer(null);
  t.after(() => { if (client.child.exitCode === null) client.child.kill(); });
  const selected = await fixtureProfile('http://127.0.0.1:8090/selected');
  assert.equal(one(null, {command: 'profile-select', profile: selected}, 1).error.code, 'stdio_required');
  assert.equal(value(await client.request({command: 'profile-select', profile: selected})).selected, true);
  assert.deepEqual(value(await client.request({command: 'profile'})).profile, selected);
  assert.equal(value(await client.request({command: 'profile-create', name: 'Edited'})).profile.profile_name, 'Edited');
  assert.notDeepEqual(value(await client.request({command: 'profile', preset: 'default_polite'})).profile, selected);
  assert.equal((await client.request({command: 'profile-select', profile: selected, min_delay_ms: 5000})).error.code, 'invalid_profile');
  assert.deepEqual(value(await client.request({command: 'profile'})).profile, selected);
  value(await client.request({command: 'quit'})); client.child.stdin.end();
  assert.equal((await client.exited)[0], 0);
});

test('profile and coverage URLs stay on the selected station and reject redirects', fixtureGate, async t => {
  const directory = await mkdtemp(join(tmpdir(), 'aegis-station-input-'));
  t.after(() => rm(directory, {recursive: true, force: true}));
  const selected = await fixtureProfile('http://127.0.0.1:8090/fixture');
  await writeFile(join(directory, 'fixture-profile.json'), JSON.stringify(selected));
  const item = {url: 'https://example.test/', state: 'captured', status: 200, bytes: 1, sha256: 'a'.repeat(64)};
  const receipt = {schema_version: 1, discovered: 1, counts: {captured: 1, excluded: 0, failed: 0, pending: 0, unsupported: 0},
    resources: [item], complete: true, limitations: [], archives: {warc: {bytes: 1, sha256: 'b'.repeat(64)}, cdx: {bytes: 1, sha256: 'c'.repeat(64)}}};
  const raw = JSON.stringify(receipt);
  await writeFile(join(directory, 'fixture-coverage.json'), raw);
  const address = await station(t, directory, 'file-fixtures');
  assert.equal(one(null, {command: 'profile', profile_url: '/fixture-profile.json'}, 1).error.code, 'station_required');
  assert.deepEqual(value(one(address, {command: 'profile', profile_url: '/fixture-profile.json'})).profile, selected);
  const digest = createHash('sha256').update(raw).digest('hex');
  assert.equal(value(one(address, {command: 'coverage-report', receipt_url: '/fixture-coverage.json', sha256: digest})).report.capture_receipt_sha256, digest);
  assert.equal(one(address, {command: 'profile', profile_url: 'http://127.0.0.1:1/off-origin'}, 1).error.code, 'invalid_request');
  assert.equal(one(address, {command: 'profile', profile_url: '/fixture-profile.json', preset: 'default_polite'}, 1).error.code, 'invalid_request');
  assert.equal(one(address, {command: 'profile', profile_url: '/fixture-redirect.json'}, 1).error.code, 'invalid_response');
  assert.equal(one(address, {command: 'coverage-report', receipt_url: '/fixture-coverage.json', sha256: '0'.repeat(64)}, 1).ok, false);
  await writeFile(join(directory, 'fixture-profile.json'), ' '.repeat(1024 * 1024 + 1));
  assert.equal(one(address, {command: 'profile', profile_url: '/fixture-profile.json'}, 1).error.code, 'invalid_response');
  await writeFile(join(directory, 'fixture-profile.json'), '{"password":"fictional-secret",broken}');
  const malformed = one(address, {command: 'profile', profile_url: '/fixture-profile.json'}, 1);
  assert.equal(malformed.error.code, 'invalid_response');
  assert.doesNotMatch(JSON.stringify(malformed), /fictional-secret/);
});

test('rule preview rejects a configuration larger than the GUI input limit', async t => {
  const rules = {version: 1, rules: Array.from({length: 80}, (_, index) => ({id: 'r' + index,
    match: {url_prefix: 'https://example.test/' + 'a'.repeat(1900), path_prefix: '/' + 'b'.repeat(1900)},
    decision: {discover: true}}))};
  assert.ok(JSON.stringify(rules).length > 262144);
  const client = peer(null);
  t.after(() => { if (client.child.exitCode === null) client.child.kill(); });
  assert.equal((await client.request({command: 'preview-rules', rules, resources: [], allowed_hosts: ['example.test']})).error.code, 'invalid_request');
  value(await client.request({command: 'quit'})); client.child.stdin.end();
  assert.equal((await client.exited)[0], 0);
});

test('activity is bounded, incremental and reports lost or truncated messages', async () => {
  const {ArchiveConsole} = require(entry);
  const client = new ArchiveConsole({});
  assert.equal(one(null, {command: 'activity'}, 1).error.code, 'stdio_required');
  assert.deepEqual(await client.execute({command: 'report'}), {report: null, message: 'No report available.'});
  for (let index = 0; index < 1005; index++) client.recordActivity('Fictional event ' + index);
  client.recordActivity('x'.repeat(5000));
  const all = await client.execute({command: 'activity', since: 0});
  assert.equal(all.events.length, 1000);
  assert.equal(all.dropped, 6);
  assert.equal(all.latest_sequence, 1006);
  assert.equal(all.events[0].sequence, 7);
  assert.equal(all.events.at(-1).message.length, 4096);
  assert.equal(all.events.at(-1).truncated, true);
  const incremental = await client.execute({command: 'activity', since: 1003});
  assert.deepEqual(incremental.events.map(event => event.sequence), [1004, 1005, 1006]);
  assert.equal(incremental.dropped, 0);
  for (const since of [-1, 1007, '1']) {
    await assert.rejects(client.execute({command: 'activity', since}), error => error.code === 'invalid_request');
  }
});

test('profile editing retains the wizard scope and rejects invalid pacing', fixtureGate, async t => {
  const directory = await mkdtemp(join(tmpdir(), 'aegis-profile-'));
  t.after(() => rm(directory, {recursive: true, force: true}));
  const output = join(directory, 'profile.json');
  const request = {
    command: 'profile-create', preset: 'default_polite', name: 'Fixture profile',
    allowed_domains: ['127.0.0.1'], seeds: ['http://127.0.0.1:8090/start'],
    min_delay_ms: 300, max_delay_ms: 500, max_requests_per_minute: 25,
    path_blacklist_regex: '/private|/temp', max_depth: 2, max_pages: 10,
    robots_policy: 'respect', output,
  };
  assert.equal(value(one(null, request)).output, output);
  const profile = JSON.parse(await readFile(output, 'utf8'));
  assert.equal(profile.profile_name, request.name);
  assert.deepEqual(profile.target.allowed_domains, request.allowed_domains);
  assert.deepEqual(profile.target.seed_urls.tier_1_core, request.seeds);
  assert.equal(profile.target.path_blacklist_regex, request.path_blacklist_regex);
  assert.equal(profile.target.max_depth, 2);
  assert.equal(profile.target.max_pages, 10);
  assert.equal(profile.politeness.min_delay_ms, 300);
  assert.equal(profile.politeness.max_delay_ms, 500);
  assert.equal(profile.politeness.max_requests_per_minute, 25);
  assert.equal(profile.politeness.robots_policy, 'respect');
  assert.equal(value(one(null, {command: 'profile-validate', profile_path: output})).valid, true);
  const bad = join(directory, 'invalid.json');
  assert.equal(one(null, {...request, output: bad, min_delay_ms: 600}, 1).error.code, 'invalid_profile');
  assert.equal(existsSync(bad), false);
  assert.equal(one(null, {...request, output: bad, seeds: 'not-an-array'}, 1).error.code, 'invalid_profile');
  assert.equal(existsSync(bad), false);
  assert.equal(one(null, {...request, output: bad, allowed_domains: []}, 1).error.code, 'invalid_profile');
  assert.equal(one(null, {...request, output: bad, path_blacklist_regex: '(.+)+'}, 1).error.code, 'invalid_profile');
  assert.equal(one(null, {...request, output: bad, target: 'http://127.0.0.1:8090/'}, 1).error.code, 'invalid_request');
  assert.equal(existsSync(bad), false);
  assert.equal(one(null, request, 1).ok, false);
});

test('profile edits match the GUI wizard with multiple seed tiers', fixtureGate, async () => {
  const profile = await fixtureProfile('http://127.0.0.1:8090/old');
  profile.target.seed_urls.tier_2_breadth = ['http://127.0.0.1:8090/old-tier'];
  const fields = {
    wizProfileName: 'Fixture profile',
    wizDomains: '127.0.0.1',
    wizSeeds: 'http://127.0.0.1:8090/new',
    wizMinDelay: '300',
    wizMaxDelay: '500',
    wizMaxRpm: '25',
    wizBlacklist: '/private|/temp',
  };
  const html = await readFile(join(root, 'web/index.html'), 'utf8');
  const start = html.indexOf('    function saveProfileWizard(event)');
  const end = html.indexOf('    let nativeCapture = null;', start);
  assert.ok(start >= 0 && end > start);
  const context = {
    activeProfile: structuredClone(profile),
    document: {getElementById: id => ({value: fields[id]})},
    updateProfileDisplay() {}, closeModal() {}, log() {},
  };
  vm.createContext(context);
  vm.runInContext(html.slice(start, end), context);
  context.saveProfileWizard({preventDefault() {}});
  const expected = JSON.parse(JSON.stringify(context.activeProfile));
  const result = value(one(null, {
    command: 'profile-create', profile, name: fields.wizProfileName,
    allowed_domains: [fields.wizDomains], seeds: [fields.wizSeeds],
    min_delay_ms: 300, max_delay_ms: 500, max_requests_per_minute: 25,
    path_blacklist_regex: fields.wizBlacklist,
  })).profile;
  assert.deepEqual(result, expected);
});

test('profile validation finds the Workbench interpreter and protects its source', fixtureGate, async t => {
  const directory = await mkdtemp(join(tmpdir(), 'aegis-monorepo-'));
  t.after(() => rm(directory, {recursive: true, force: true}));
  const workbench = join(directory, 'workbench');
  const archive = join(workbench, 'modules', 'aegisarchive');
  await mkdir(join(archive, 'optional'), {recursive: true});
  await mkdir(join(archive, 'web'), {recursive: true});
  await cp(join(root, 'optional/browser_capture'), join(archive, 'optional/browser_capture'), {recursive: true});
  await cp(join(root, 'web/lib'), join(archive, 'web/lib'), {recursive: true});
  await cp(join(root, 'profiles'), join(archive, 'profiles'), {recursive: true});
  await cp(join(root, 'mcp'), join(archive, 'mcp'), {recursive: true});
  await writeFile(join(workbench, 'suite.json'), JSON.stringify({modules: {archive: {path: 'modules/aegisarchive'}}}));
  const venvResult = spawnSync(python, ['-m', 'venv', '--without-pip', join(workbench, '.venv')], {encoding: 'utf8'});
  assert.equal(venvResult.status, 0, venvResult.stderr);
  const entrypoint = join(archive, 'optional/browser_capture/archive_console.js');
  function request(message) {
    const result = spawnSync(process.execPath, [entrypoint, '--request', JSON.stringify(message)], {
      cwd: archive, encoding: 'utf8', timeout: 15000,
    });
    return {status: result.status, response: JSON.parse(result.stdout)};
  }
  const checked = request({command: 'profile-validate', preset: 'default_polite'});
  assert.equal(checked.status, 0, JSON.stringify(checked.response));
  assert.equal(checked.response.result.valid, true);
  const sourceOutput = join(workbench, 'profile.json');
  const rejected = request({command: 'profile-create', preset: 'default_polite', output: sourceOutput});
  assert.equal(rejected.status, 1, JSON.stringify(rejected.response));
  assert.equal(existsSync(sourceOutput), false);
  const output = join(directory, 'profile.json');
  assert.equal(request({command: 'profile-create', preset: 'default_polite', output}).status, 0);
});

test('viewer opens, filters, navigates history and downloads the selected record', async t => {
  const directory = await mkdtemp(join(tmpdir(), 'aegis-viewer-'));
  t.after(() => rm(directory, {recursive: true, force: true}));
  const archive = join(directory, 'fixture.warc');
  const writer = new WarcWriter();
  const records = [
    ['http://example.test/first.txt', 'text/plain', 'first'],
    ['http://example.test/PAGE', 'text/html', '<p>second</p>'],
    ['http://example.test/third.txt', 'text/plain', 'third'],
  ];
  for (const [url, mime, content] of records) {
    await writer.addResponseRecord(url, {status: 200, headers: new Headers({'content-type': mime})},
      new TextEncoder().encode(content));
  }
  await writeFile(archive, Buffer.from(await (await writer.getWarcBlob()).arrayBuffer()));
  assert.equal(one(null, {command: 'viewer-open', archive}, 1).error.code, 'stdio_required');
  const client = peer(null);
  t.after(() => { if (client.child.exitCode === null) client.child.kill(); });
  assert.equal((await client.request({command: 'viewer-current'})).error.code, 'invalid_state');
  assert.equal((await client.request({command: 'report', output: join(directory, 'missing-report.json')})).error.code, 'invalid_state');
  assert.equal(existsSync(join(directory, 'missing-report.json')), false);
  const opened = value(await client.request({command: 'viewer-open', archive}));
  assert.equal(opened.record_count, 3);
  assert.equal(opened.selected.url, records[1][0]);
  assert.equal(opened.can_go_back, false);
  const filtered = value(await client.request({command: 'viewer-list', query: ' /page '})).records;
  assert.deepEqual(filtered.map(record => record.url), [records[1][0]]);
  const missing = value(await client.request({command: 'viewer-follow', target: '/missing'}));
  assert.equal(missing.navigation.state, 'missing');
  assert.equal(missing.selected.url, records[1][0]);
  const followed = value(await client.request({command: 'viewer-follow', target: '/first.txt#part'}));
  assert.equal(followed.selected.url, records[0][0]);
  assert.equal(followed.navigation.target, records[0][0] + '#part');
  assert.equal(followed.active_url, records[0][0] + '#part');
  assert.equal(value(await client.request({command: 'viewer-back'})).selected.url, records[1][0]);
  const forward = value(await client.request({command: 'viewer-forward'}));
  assert.equal(forward.selected.url, records[0][0]);
  assert.equal(forward.active_url, records[0][0] + '#part');
  assert.equal(value(await client.request({command: 'viewer-back'})).selected.url, records[1][0]);
  assert.equal(value(await client.request({command: 'viewer-select', url: records[2][0]})).selected.url, records[2][0]);
  assert.equal((await client.request({command: 'viewer-forward'})).error.code, 'invalid_state');
  assert.equal((await client.request({command: 'viewer-select', url: 'http://example.test/missing'})).error.code, 'record_unavailable');
  assert.equal((await client.request({command: 'viewer-open', archive: join(directory, 'missing.warc')})).ok, false);
  assert.equal(value(await client.request({command: 'viewer-current'})).selected.url, records[2][0]);
  const output = join(directory, 'selected.txt');
  assert.equal(value(await client.request({command: 'viewer-download', output})).output, output);
  assert.equal(await readFile(output, 'utf8'), 'third');
  assert.equal((await client.request({command: 'viewer-download', output})).ok, false);
  assert.equal(await readFile(output, 'utf8'), 'third');
  assert.equal(value(await client.request({command: 'viewer-close'})).closed, true);
  assert.equal((await client.request({command: 'viewer-current'})).error.code, 'invalid_state');
  value(await client.request({command: 'quit'}));
  client.child.stdin.end();
  assert.equal((await client.exited)[0], 0);
});

test('Archive CLI reconciles saved coverage, exports filtered graphs and previews rules offline', async t => {
  const directory = await mkdtemp(join(tmpdir(), 'aegis-report-'));
  t.after(() => rm(directory, {recursive: true, force: true}));
  const source = 'https://example.test/';
  const target = 'https://outside.test/page?one=1&two=2';
  const fingerprint = {sha256: 'a'.repeat(64), bytes: 10};
  const resource = {url: source, state: 'captured', status: 200, bytes: 10, sha256: fingerprint.sha256};
  const receipt = {
    schema_version: 1, discovered: 2, counts: {captured: 1, excluded: 1, failed: 0, pending: 0, unsupported: 0},
    resources: [resource, {url: target, state: 'excluded', parentUrl: source}],
    complete: false, limitations: [], archives: {warc: fingerprint, cdx: fingerprint},
    scope_hosts: ['example.test'], link_edges: [{source, target}, {source, target}],
  };
  const input = JSON.stringify(receipt, null, 2) + '\n';
  const path = join(directory, 'coverage.json');
  const sha256 = createHash('sha256').update(input).digest('hex');
  await writeFile(path, input);
  const summary = value(one(null, {command: 'coverage-report', receipt: path, sha256})).report;
  assert.equal(summary.capture_receipt_sha256, sha256);
  assert.equal(summary.receipt_identity_format, 'source_json_utf8');
  assert.equal(summary.storage.captured_payload_bytes, 10);
  assert.equal(one(null, {command: 'coverage-report', receipt: path, sha256: '0'.repeat(64)}, 1).ok, false);
  const graph = {command: 'link-graph', receipt: path};
  assert.deepEqual(value(one(null, {...graph, filter: 'external'})).graph.edges, [{source, target}]);
  assert.deepEqual(value(one(null, {...graph, filter: 'internal'})).graph.edges, []);
  const output = join(directory, 'graph.svg');
  assert.equal(value(one(null, {...graph, format: 'svg', output})).output, output);
  assert.match(await readFile(output, 'utf8'), /one=1&amp;two=2/);
  assert.equal(one(null, {...graph, format: 'svg', output}, 1).ok, false);
  const candidates = [{url: source, kind: 'page'}, {url: target, kind: 'page'}];
  const preview = value(one(null, {command: 'preview-rules', rules: {version: 1, rules: []},
    resources: candidates, allowed_hosts: ['example.test']}));
  assert.deepEqual(preview.decisions.map(row => row.decision.state), ['decided', 'out_of_scope']);
  if (process.platform !== 'win32') {
    const pipe = join(directory, 'receipt.pipe');
    assert.equal(spawnSync('mkfifo', [pipe]).status, 0);
    assert.equal(one(null, {command: 'coverage-report', receipt: pipe}, 1).error.code, 'invalid_receipt');
  }
});

test('Archive CLI closes its native session when signalled during connection', {
  ...fixtureGate, skip: fixtureGate.skip || (process.platform === 'win32' && 'POSIX SIGTERM delivery is required'),
}, async t => {
  const directory = await mkdtemp(join(tmpdir(), 'aegis-connect-'));
  t.after(() => rm(directory, {recursive: true, force: true}));
  const address = await station(t, directory, 'hold-start');
  const profile = await fixtureProfile(address + '/fixture');
  const client = peer(address);
  t.after(() => { if (client.child.exitCode === null) client.child.kill('SIGKILL'); });
  client.child.stdin.write(JSON.stringify({command: 'start', profile}) + '\n');
  const marker = join(directory, 'start-seen');
  for (let attempt = 0; attempt < 150 && !existsSync(marker); attempt++) await delay(20);
  assert.ok(existsSync(marker), 'native start request reached the station');
  client.child.kill('SIGTERM');
  await writeFile(join(directory, 'release-start'), '');
  assert.equal((await client.exited)[0], 143);
  assert.ok(existsSync(join(directory, 'stop-seen')), 'client closed its own native session before exiting');
});

test('start and capture reject incomplete checkpoints and invalid routes before station access', async t => {
  const requests = [];
  const address = await site(t, (request, response) => {
    requests.push(request.url);
    response.writeHead(404).end();
  });
  const client = peer(address);
  t.after(() => { if (client.child.exitCode === null) client.child.kill(); });
  for (const command of ['start', 'capture']) {
    for (const fields of [{generation: 1}, {archive_id: 'fixture'}, {restore_settings: true}, {route: null}]) {
      const reply = await client.request({command, ...fields});
      assert.equal(reply.error?.code, 'invalid_request', JSON.stringify({command, fields, reply}));
    }
  }
  assert.deepEqual(requests, []);
  assert.equal(value(await client.request({command: 'status'})).state, 'idle');
  value(await client.request({command: 'quit'}));
  client.child.stdin.end();
  assert.equal((await client.exited)[0], 0);
});

test('Archive CLI resumes a verified checkpoint and extracts saved bytes', fixtureGate, async t => {
  const directory = await mkdtemp(join(tmpdir(), 'aegis-console-'));
  t.after(() => rm(directory, {recursive: true, force: true}));
  const address = await station(t, directory, 'file-fixtures');
  assert.ok(value(one(address, {command: 'station-status'})).station);
  let startRoot, releaseRoot;
  const sawRoot = new Promise(resolvePromise => { startRoot = resolvePromise; });
  const release = new Promise(resolvePromise => { releaseRoot = resolvePromise; });
  const observed = [];
  const host = await site(t, async (request, response) => {
    observed.push(request.url);
    if (request.url === '/') {
      startRoot();
      await release;
      response.setHeader('Content-Type', 'text/html');
      response.end('<!doctype html><a href="/page">Page</a><link rel="stylesheet" href="/style.css">');
    } else if (request.url === '/robots.txt') {
      response.end('User-agent: *\nAllow: /\n');
    } else {
      response.setHeader('Content-Type', request.url.endsWith('.css') ? 'text/css' : 'text/html');
      response.end(request.url.endsWith('.css') ? 'body { color: #111; }' : '<p>Saved fixture page</p>');
    }
  });
  const profile = await fixtureProfile(host + '/');
  const profilePath = join(directory, 'profile.json');
  assert.equal(value(one(null, {command: 'profile-create', profile, output: profilePath})).output, profilePath);
  assert.deepEqual(JSON.parse(await readFile(profilePath, 'utf8')), profile);
  const client = peer(address);
  t.after(() => { releaseRoot(); if (client.child.exitCode === null) client.child.kill(); });
  value(await client.request({command: 'profile-validate', profile}));
  value(await client.request({command: 'profile-select', profile}));
  const debug = value(await client.request({command: 'debug-start'}));
  assert.equal(debug.client.active, true);
  value(await client.request({command: 'start'}));
  const debugRows = (await readFile(debug.log_file, 'utf8')).trim().split('\n').map(line => JSON.parse(line));
  assert.ok(debugRows.some(row => row.event === 'terminal_attached' && row.origin === 'terminal'));
  assert.ok(debugRows.some(row => row.event === 'capture_start_requested' && row.origin === 'terminal'));
  await sawRoot;
  const activity = value(await client.request({command: 'activity'}));
  assert.ok(activity.events.some(event => event.message.startsWith('[AegisArchive] Engine started.')));
  assert.equal(value(await client.request({command: 'pause'})).state, 'paused');
  assert.equal(value(await client.request({command: 'resume'})).state, 'running');
  const changes = value(await client.request({command: 'activity', since: activity.latest_sequence}));
  assert.ok(changes.events.some(event => event.message.includes('Resuming operations')));
  assert.equal(changes.dropped, 0);
  assert.equal(value(await client.request({command: 'pause'})).state, 'paused');
  assert.equal(value(await client.request({command: 'status'})).processing, true);
  releaseRoot();
  const paused = value(await client.request({command: 'suspend'}));
  assert.equal(paused.state, 'suspended');
  assert.equal((await client.exited)[0], 0);
  const {archives} = value(one(address, {command: 'discover'}));
  assert.equal(archives[0].archive_id, paused.archive_id);
  assert.ok(archives[0].generation >= 1 && archives[0].queued >= 1);
  await writeFile(join(directory, 'resume-settings.json'), JSON.stringify({[paused.archive_id]: {profile, route: 'native'}}));
  const resume = {command: 'capture', restore_settings: true, archive_id: paused.archive_id, generation: paused.generation};
  assert.equal(one(address, {...resume, generation: paused.generation + 1}, 1).error.code, 'checkpoint_mismatch');
  assert.equal(one(address, {...resume, route: 'browser'}, 1).error.code, 'checkpoint_mismatch');
  assert.equal(one(address, {...resume, target: host + '/'}, 1).error.code, 'invalid_request');
  const altered = structuredClone(profile);
  altered.target.max_pages -= 1;
  await writeFile(join(directory, 'resume-settings.json'), JSON.stringify({[paused.archive_id]: {profile: altered, route: 'native'}}));
  assert.equal(one(address, resume, 1).error.code, 'checkpoint_mismatch');
  assert.ok(value(one(address, {command: 'discover'})).archives.some(item => item.archive_id === paused.archive_id && item.generation === paused.generation));
  await writeFile(join(directory, 'resume-settings.json'), JSON.stringify({[paused.archive_id]: {profile, route: 'native'}}));
  const resumedClient = peer(address);
  t.after(() => { if (resumedClient.child.exitCode === null) resumedClient.child.kill(); });
  const resumed = value(await resumedClient.request(resume));
  assert.equal(resumed.state, 'complete');
  assert.equal(resumed.receipt.archive_id, paused.archive_id);
  for (const kind of ['warc', 'cdx']) {
    const output = join(directory, 'exported.' + kind);
    const exported = value(await resumedClient.request({command: 'archive-export', kind, output}));
    assert.equal(exported.source, 'saved');
    assert.equal(exported.sha256, resumed.receipt.archives[kind].sha256);
    assert.deepEqual(await readFile(output), await readFile(resumed.receipt[kind + '_path']));
    assert.equal((await resumedClient.request({command: 'archive-export', kind, output})).ok, false);
  }
  assert.equal(value(await resumedClient.request({command: 'coverage'})).coverage.counts.captured, 3);
  assert.ok(Array.isArray(value(await resumedClient.request({command: 'assets'})).assets));
  const audit = value(await resumedClient.request({command: 'audit'})).csv;
  const auditPath = join(directory, 'audit.csv');
  value(await resumedClient.request({command: 'audit', output: auditPath}));
  assert.ok(audit.includes('/style.css'));
  assert.equal(await readFile(auditPath, 'utf8'), audit);
  const report = value(await resumedClient.request({command: 'report'})).report;
  assert.equal(report.outcome, 'complete');
  const reportPath = join(directory, 'diagnostic-copy.json');
  assert.equal(value(await resumedClient.request({command: 'report', output: reportPath})).output, reportPath);
  assert.deepEqual(JSON.parse(await readFile(reportPath, 'utf8')), report);
  assert.equal((await resumedClient.request({command: 'report', output: reportPath})).ok, false);
  value(await resumedClient.request({command: 'quit'}));
  resumedClient.child.stdin.end();
  assert.equal((await resumedClient.exited)[0], 0);
  assert.equal(observed.filter(url => url === '/').length, 1);
  assert.ok((await readFile(resumed.diagnostic_path, 'utf8')).includes('"outcome": "complete"'));
  assert.ok(value(one(address, {command: 'debug-status'})).saved_events > 0);
  const archive = resumed.receipt.warc_path;
  assert.equal(value(one(null, {command: 'index', archive, query: '/page'})).records.length, 1);
  const output = join(directory, 'saved-page.html');
  const result = value(one(null, {command: 'record', archive, url: host + '/page', output}));
  assert.equal(result.mime_type, 'text/html');
  assert.equal(await readFile(output, 'utf8'), '<p>Saved fixture page</p>');
  assert.equal(one(null, {command: 'record', archive, url: host + '/missing'}, 1).error.code, 'record_unavailable');
  const compressed = join(directory, 'saved.warc.gz');
  const gzip = spawnSync(python, ['-m', 'cli.export_mirror', 'warc-gzip', archive, compressed], {cwd: root, encoding: 'utf8'});
  assert.equal(gzip.status, 0, gzip.stderr);
  assert.equal(value(one(null, {command: 'index', archive: compressed})).records.length, 3);
  assert.deepEqual(observed.sort(), ['/', '/page', '/robots.txt', '/style.css'].sort());
});

test('Archive CLI stops an active capture and finalizes its saved prefix', fixtureGate, async t => {
  const directory = await mkdtemp(join(tmpdir(), 'aegis-stop-'));
  t.after(() => rm(directory, {recursive: true, force: true}));
  const address = await station(t, directory);
  let reached, release;
  const sawPage = new Promise(resolvePromise => { reached = resolvePromise; });
  const waitForRelease = new Promise(resolvePromise => { release = resolvePromise; });
  const observed = [];
  const host = await site(t, async (request, response) => {
    observed.push(request.url);
    if (request.url === '/robots.txt') {
      response.end('User-agent: *\nAllow: /\n');
    } else if (request.url === '/') {
      reached();
      await waitForRelease;
      response.setHeader('Content-Type', 'text/html');
      response.end('<a href="/later">Later</a>');
    } else {
      response.end('unexpected follow-up');
    }
  });
  const client = peer(address);
  t.after(() => { release(); if (client.child.exitCode === null) client.child.kill(); });
  const profile = await fixtureProfile(host + '/');
  value(await client.request({command: 'start', profile}));
  await sawPage;
  assert.equal((await client.request({command: 'recover'})).error.code, 'invalid_state');
  const stopping = client.request({command: 'stop'});
  await delay(50);
  release();
  const stopped = value(await stopping);
  assert.equal(stopped.state, 'incomplete');
  assert.ok(stopped.receipt.warc_path);
  const coverage = value(await client.request({command: 'coverage'})).coverage;
  assert.equal(coverage.counts.captured, 1);
  assert.equal(coverage.counts.pending, 1);
  assert.equal(observed.includes('/later'), false);
  assert.equal(value(one(null, {command: 'index', archive: stopped.receipt.warc_path})).records.length, 1);
  assert.equal(value(await ask(address, {command: 'recover'})).stopped, true);
  value(await client.request({command: 'quit'}));
  client.child.stdin.end();
  assert.equal((await client.exited)[0], 0);
});

test('terminal debug pauses and resumes around a station delivery failure', fixtureGate, async t => {
  const directory = await mkdtemp(join(tmpdir(), 'aegis-debug-station-'));
  t.after(() => rm(directory, {recursive: true, force: true}));
  const address = await station(t, directory, 'debug-failure');
  let releaseRoot, sawRoot;
  const requested = new Promise(resolvePromise => { sawRoot = resolvePromise; });
  const release = new Promise(resolvePromise => { releaseRoot = resolvePromise; });
  const host = await site(t, async (request, response) => {
    if (request.url === '/robots.txt') return response.end('User-agent: *\nAllow: /\n');
    if (request.url === '/') {
      sawRoot();
      await release;
      response.setHeader('Content-Type', 'text/html');
      return response.end('<a href="/next">Next</a>');
    }
    response.setHeader('Content-Type', 'text/html');
    response.end('<p>Fictional page</p>');
  });
  const client = peer(address);
  t.after(() => { releaseRoot(); if (client.child.exitCode === null) client.child.kill(); });
  value(await client.request({command: 'debug-start'}));
  value(await client.request({command: 'start', profile: await fixtureProfile(host + '/')}));
  await requested;
  const marker = join(directory, 'fail-debug');
  await writeFile(marker, 'fail');
  releaseRoot();
  let debug;
  let deadline = Date.now() + 5000;
  while (Date.now() < deadline) {
    debug = value(await client.request({command: 'debug-status'}));
    if (debug.client.failed) break;
    await delay(25);
  }
  assert.equal(debug.client.failed, true);
  assert.ok(debug.client.pending > 0);
  assert.equal(value(await client.request({command: 'status'})).state, 'paused');
  assert.equal((await client.request({command: 'resume'})).error.code, 'debug_unavailable');
  await unlink(marker);
  deadline = Date.now() + 5000;
  while (Date.now() < deadline) {
    debug = value(await client.request({command: 'debug-status'}));
    if (!debug.client.failed && debug.client.pending === 0) break;
    await delay(25);
  }
  assert.equal(debug.client.failed, false);
  assert.equal(debug.client.pending, 0);
  assert.equal(value(await client.request({command: 'resume'})).state, 'running');
  value(await client.request({command: 'stop'}));
  value(await client.request({command: 'quit'}));
  client.child.stdin.end();
  assert.equal((await client.exited)[0], 0);
});

test('Archive CLI enforces selected robots policy and rejects browser credentials', fixtureGate, async t => {
  const directory = await mkdtemp(join(tmpdir(), 'aegis-policy-'));
  t.after(() => rm(directory, {recursive: true, force: true}));
  const address = await station(t, directory);
  const observed = [];
  const host = await site(t, (request, response) => {
    observed.push(request.url);
    if (request.url === '/robots.txt') response.end('User-agent: *\nDisallow: /restricted\n');
    else { response.setHeader('Content-Type', 'text/html'); response.end('<p>Fictional page</p>'); }
  });
  const profile = await fixtureProfile(host + '/restricted');
  const client = peer(address);
  t.after(() => { if (client.child.exitCode === null) client.child.kill(); });
  const denied = value(await client.request({command: 'capture', profile, robots_policy: 'respect'}));
  assert.equal(denied.state, 'failed');
  assert.equal(observed.includes('/restricted'), false);
  assert.equal(value(await client.request({command: 'coverage'})).coverage.counts.excluded, 1);
  const credentialed = structuredClone(profile);
  credentialed.authentication = {mode: 'headers_env', source: 'TEST_HEADER_NAME', allowed_domains: ['127.0.0.1']};
  assert.equal((await client.request({command: 'capture', profile: credentialed, route: 'browser'})).error.code, 'invalid_profile');
  assert.equal(observed.includes('/restricted'), false);
  const allowed = value(await client.request({command: 'capture', profile, robots_policy: 'ignore_authorised'}));
  assert.equal(allowed.state, 'complete');
  assert.equal(observed.filter(path => path === '/restricted').length, 1);
  assert.equal(value(await client.request({command: 'coverage'})).coverage.robots_policy, 'ignore_authorised');
  assert.match(value(await client.request({command: 'audit'})).csv, /robots_policy/);
  value(await client.request({command: 'quit'}));
  client.child.stdin.end();
  assert.equal((await client.exited)[0], 0);
});

test('Archive CLI recovers an abandoned native session before a new capture', fixtureGate, async t => {
  const directory = await mkdtemp(join(tmpdir(), 'aegis-recover-'));
  let address;
  try { address = await station(t, directory); }
  finally { t.after(() => rm(directory, {recursive: true, force: true})); }
  let reached, release;
  const sawPage = new Promise(resolvePromise => { reached = resolvePromise; });
  const waitForRelease = new Promise(resolvePromise => { release = resolvePromise; });
  const host = await site(t, async (request, response) => {
    if (request.url === '/robots.txt') { response.end('User-agent: *\nAllow: /\n'); return; }
    if (request.url === '/held') { reached(); await waitForRelease; }
    response.setHeader('Content-Type', 'text/html');
    response.end(request.url === '/held' ? '<a href="/next">Next</a>' : '<p>Fictional recovery fixture</p>');
  });
  const abandoned = peer(address);
  t.after(() => { release(); if (abandoned.child.exitCode === null) abandoned.child.kill(); });
  value(await abandoned.request({command: 'start', profile: await fixtureProfile(host + '/held')}));
  await sawPage;
  assert.equal(value(await abandoned.request({command: 'pause'})).state, 'paused');
  release();
  let paused;
  for (let attempt = 0; attempt < 100; attempt++) {
    paused = value(await abandoned.request({command: 'status'}));
    if (!paused.processing && paused.generation >= 1) break;
    await delay(25);
  }
  assert.equal(paused.processing, false);
  assert.ok(paused.generation >= 1);
  abandoned.child.kill('SIGKILL');
  await abandoned.exited;
  assert.equal(value(await ask(address, {command: 'recover'})).stopped, true);
  assert.ok(value(one(address, {command: 'discover'})).archives.some(item => item.archive_id === paused.archive_id));
  const replacement = peer(address);
  t.after(() => { if (replacement.child.exitCode === null) replacement.child.kill(); });
  const saved = value(await replacement.request({command: 'capture', profile: await fixtureProfile(host + '/fresh')}));
  assert.equal(saved.state, 'complete');
  assert.equal(value(one(null, {command: 'index', archive: saved.receipt.warc_path})).records[0].url, host + '/fresh');
  value(await replacement.request({command: 'quit'}));
  replacement.child.stdin.end();
  assert.equal((await replacement.exited)[0], 0);
});

test('Archive CLI preserves CORS preflight and shares only allowed response fields', fixtureGate, async t => {
  const directory = await mkdtemp(join(tmpdir(), 'aegis-cors-'));
  t.after(() => rm(directory, {recursive: true, force: true}));
  const address = await station(t, directory);
  const observed = [];
  const host = await site(t, (request, response) => {
    observed.push([request.method, request.url, request.headers.origin]);
    if (request.url === '/denied') {
      response.statusCode = 403;
      response.end();
      return;
    }
    response.setHeader('Access-Control-Allow-Origin', address);
    response.setHeader('Access-Control-Allow-Headers', 'x-preservation-agent');
    if (request.method === 'OPTIONS') {
      response.statusCode = 204;
      response.end();
    } else {
      response.setHeader('Content-Type', request.url === '/robots.txt' ? 'text/plain' : 'text/html');
      response.setHeader('X-Private-Fake', 'fixture-only');
      response.end(request.url === '/robots.txt' ? 'User-agent: *\nAllow: /\n' : '<p>Shared CORS fixture</p>');
    }
  });
  const base = {command: 'capture', route: 'browser'};
  const result = value(await ask(address, {...base, profile: await fixtureProfile(host + '/allowed')}));
  assert.equal(result.state, 'complete');
  const captured = value(one(null, {command: 'record', archive: result.receipt.warc_path, url: host + '/allowed'}));
  assert.equal(captured.headers['x-private-fake'], undefined);
  const refused = value(await ask(address, {...base, profile: await fixtureProfile(host + '/denied')}));
  assert.equal(refused.state, 'failed');
  assert.ok(observed.some(([method, path]) => method === 'OPTIONS' && path === '/denied'));
  assert.ok(!observed.some(([method, path]) => method === 'GET' && path === '/denied'));
  assert.ok(observed.every(([, , origin]) => origin === address));
});
