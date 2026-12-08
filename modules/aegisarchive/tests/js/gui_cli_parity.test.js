const test = require('node:test');
const assert = require('node:assert/strict');
const {spawnSync} = require('node:child_process');
const {existsSync, readFileSync} = require('node:fs');
const {join, resolve} = require('node:path');
const vm = require('node:vm');

const root = resolve(__dirname, '../..');
const entry = join(root, 'optional/browser_capture/archive_console.js');
const venv = join(root, '.venv', ...(process.platform === 'win32' ? ['Scripts', 'python.exe'] : ['bin', 'python']));
const python = process.env.AEGIS_ARCHIVE_TEST_PYTHON || (existsSync(venv) ? venv : 'python3');
const gui = readFileSync(join(root, 'web/index.html'), 'utf8');
const cli = readFileSync(entry, 'utf8');
const profile = () => JSON.parse(readFileSync(join(root, 'profiles/default_polite.json'), 'utf8'));

function between(source, start, end) {
  const first = source.indexOf(start);
  const last = source.indexOf(end, first);
  assert.ok(first >= 0 && last > first, 'Expected source action was not found');
  return source.slice(first, last);
}

test('quick target applies the same scoped profile in GUI and CLI', () => {
  const original = profile();
  original.target.allowed_domains = ['example.test'];
  original.target.domain_aliases = {'example.test': ['alias.example.test']};
  original.target.sitemap_seeds = ['https://example.test/sitemap.xml'];
  original.target.seed_urls = {tier_1_core: ['https://example.test/'], tier_2_breadth: [], tier_3_discovery: []};
  const target = 'http://127.0.0.1:8090/';
  const snippet = between(gui, 'activeProfile = { ...activeProfile, target: { ...activeProfile.target, allowed_domains: [parsed.hostname]',
    "        log(`[Capture] Quick target selected:");
  const context = {activeProfile: structuredClone(original), parsed: new URL(target)};
  vm.runInNewContext(snippet, context);
  const request = {command: 'profile-create', profile: original, target};
  const run = spawnSync(process.execPath, [entry, '--python', python, '--request', JSON.stringify(request)],
    {cwd: root, encoding: 'utf8'});
  assert.equal(run.status, 0, run.stderr + run.stdout);
  const actual = JSON.parse(run.stdout).result.profile;
  assert.deepEqual(JSON.parse(JSON.stringify(context.activeProfile)), actual);
});

test('GUI and CLI reject unsafe quick targets before acquisition', async () => {
  const start = between(gui, '    async function startHarvest() {', '    function togglePause() {');
  const credentialTarget = new URL('https://example.test/');
  credentialTarget.username = 'user';
  credentialTarget.password = 'pass';
  for (const target of ['ftp://example.test/', credentialTarget.href]) {
    const elements = {simpleTarget: {value: target}, captureRoute: {value: 'native'}, captureOutcome: {textContent: ''}};
    let confirmations = 0;
    const context = {activeProfile: profile(), pendingArchive: null, URL,
      debugRecorder: {terminal: false, record() {}},
      document: {getElementById(id) { return elements[id] ??= {textContent: '', value: ''}; }},
      window: {confirm() { confirmations++; return false; }}, result: null};
    vm.runInNewContext(start + '\nresult = startHarvest();', context);
    await context.result;
    assert.equal(confirmations, 0);
    assert.match(elements.captureOutcome.textContent, /http\(s\).*without credentials/i);
    const run = spawnSync(process.execPath, [entry, '--python', python, '--request',
      JSON.stringify({command: 'profile-validate', target})], {cwd: root, encoding: 'utf8'});
    assert.equal(run.status, 1);
    assert.equal(JSON.parse(run.stdout).error.code, 'invalid_request');
  }
});

test('GUI and CLI preserve the same client protection flags without changing profile identity', () => {
  const original = profile();
  original.politeness.respect_retry_after = false;
  original.politeness.adaptive_ewma_backoff = false;
  const guiSection = between(gui, '      const crawlerProfile = {', '      crawler = new CoreCrawler(crawlerProfile');
  const cliSection = between(cli, '    const crawlerProfile = {', '    let checkpoint;');
  const guiContext = {activeProfile: structuredClone(original), result: null};
  const cliContext = {profile: structuredClone(original), result: null};
  vm.runInNewContext(guiSection + '\nresult = crawlerProfile;', guiContext);
  vm.runInNewContext(cliSection + '\nresult = crawlerProfile;', cliContext);
  assert.equal(guiContext.result.politeness.respect_retry_after, true);
  assert.equal(guiContext.result.politeness.adaptive_ewma_backoff, true);
  assert.deepEqual(JSON.parse(JSON.stringify(guiContext.result.politeness)),
    JSON.parse(JSON.stringify(cliContext.result.politeness)));
  assert.equal(guiContext.activeProfile.politeness.respect_retry_after, false);
  assert.equal(guiContext.activeProfile.politeness.adaptive_ewma_backoff, false);
});

test('GUI and CLI use the same escaped audit CSV', async () => {
  const AuditCSV = require('../../web/lib/audit_csv.js');
  const {ArchiveConsole} = require(entry);
  const event = {timestamp: '2026-12-08T00:00:00Z', status: 403, latency_ms: 1, size_bytes: 0,
    mimeType: 'text/plain; note="one,two"', digest: '=1+1', isRevisit: false, url: 'https://example.test/path'};
  let exported;
  const context = {finalResults: {auditLedger: [event]}, Blob, AuditCSV,
    downloadBlob(blob) { exported = blob; }, Date};
  const section = between(gui, '    function exportAuditCsv() {', '    function downloadBlob(');
  vm.runInNewContext(section + '\nexportAuditCsv();', context);
  const client = new ArchiveConsole({});
  client.results = {auditLedger: [event]};
  const result = await client.execute({command: 'audit'});
  assert.equal(await exported.text(), result.csv);
  assert.match(result.csv, /"text\/plain; note=""one,two"""/);
  assert.match(result.csv, /"'=1\+1"/);
  assert.match(result.csv, /\r\n/);
});
