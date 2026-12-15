const {test, expect} = require('playwright/test');
const {spawn, execFile} = require('node:child_process');
const {createHash} = require('node:crypto');
const {once} = require('node:events');
const fs = require('node:fs/promises');
const http = require('node:http');
const os = require('node:os');
const path = require('node:path');
const {createInterface} = require('node:readline');
const {promisify} = require('node:util');

const root = path.resolve(__dirname, '../..');
const python = process.env.AEGIS_TEST_PYTHON || (process.platform === 'win32' ? 'python' : 'python3');
const station = 'http://127.0.0.1:8130';
const execFileAsync = promisify(execFile);
let server, origin, held, requests;

function gate() {
  let arrived, release;
  const seen = new Promise(resolve => { arrived = resolve; });
  const released = new Promise(resolve => { release = resolve; });
  held = {arrived, released};
  return {seen, release};
}

test.beforeAll(async () => {
  requests = [];
  server = http.createServer(async (req, res) => {
    requests.push(req.url);
    if (req.url === '/robots.txt') {
      res.writeHead(200, {'Content-Type':'text/plain'});
      return res.end('User-agent: *\nDisallow: /blocked\n');
    }
    if (req.url === '/denied') { res.writeHead(403); return res.end('Fictional denial'); }
    if (req.url === '/recover/first' && held) {
      const current = held;
      held = null;
      current.arrived();
      await current.released;
    }
    switch (req.url) {
      case '/ok': res.writeHead(200, {'Content-Type':'text/html'}); return res.end('<h1>Fictional success</h1>');
      case '/blocked': res.writeHead(200, {'Content-Type':'text/html'}); return res.end('<h1>Fictional blocked page</h1>');
      case '/recover': res.writeHead(200, {'Content-Type':'text/html'}); return res.end('<h1>Recovery</h1><a href="/recover/first">First</a><a href="/recover/second">Second</a>');
      case '/recover/first': res.writeHead(200, {'Content-Type':'text/html'}); return res.end('<h1>Fictional first page</h1>');
      case '/recover/second': res.writeHead(200, {'Content-Type':'text/html'}); return res.end('<h1>Fictional second page</h1>');
      default: res.writeHead(404); return res.end('Not found');
    }
  });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  origin = 'http://127.0.0.1:' + server.address().port;
});
test.afterAll(async () => {
  server.closeAllConnections();
  await new Promise(resolve => server.close(resolve));
});
test.beforeEach(async ({page}) => { page.on('dialog', dialog => dialog.accept()); });

function peer() {
  const child = spawn(process.execPath, [path.join(root, 'optional/browser_capture/archive_console.js'),
    '--python', python, '--station', station, '--stdio'], {cwd:root, stdio:['pipe','pipe','inherit']});
  const lines = createInterface({input:child.stdout})[Symbol.asyncIterator]();
  const exited = once(child, 'exit');
  let id = 0;
  return {
    child, exited,
    async ask(command, fields = {}) {
      const current = String(++id);
      child.stdin.write(JSON.stringify({id:current, command, ...fields}) + '\n');
      const line = await lines.next();
      expect(line.done).toBe(false);
      const reply = JSON.parse(line.value);
      expect(reply.id).toBe(current);
      expect(reply.ok, JSON.stringify(reply)).toBe(true);
      return reply.result;
    },
    async close() {
      await this.ask('quit');
      child.stdin.end();
      expect((await exited)[0]).toBe(0);
    },
  };
}

function request(target) {
  return {preset:'default_polite', target:origin + target, robots_policy:'respect',
    min_delay_ms:250, max_delay_ms:250, max_requests_per_minute:300};
}
async function configure(page, target, navigate = true) {
  if (navigate) await page.goto('/index.html');
  await page.getByRole('button', {name:'⚙️ Configure Profile'}).click();
  await page.locator('#wizMinDelay').fill('250');
  await page.locator('#wizMaxDelay').fill('250');
  await page.locator('#wizMaxRpm').fill('300');
  await page.getByRole('button', {name:'Apply Profile'}).click();
  await page.locator('#simpleTarget').fill(origin + target);
}
async function guiResult(page) {
  return page.evaluate(() => ({coverage:finalResults.coverage, receipt:finalResults.storageReceipt}));
}
function normalized(coverage) {
  return {counts:coverage.counts, resources:coverage.resources.map(row => ({
    url:row.url, state:row.state, reason:row.reason ?? null, status:row.status ?? null,
    sha256:row.sha256 ?? null, bytes:row.bytes ?? null,
  })).sort((a,b) => a.url.localeCompare(b.url))};
}
function hash(bytes) { return createHash('sha256').update(bytes).digest('hex'); }
async function verifyReceipt(receipt) {
  for (const kind of ['warc','cdx']) {
    const bytes = await fs.readFile(receipt[kind + '_path']);
    expect(bytes.length).toBe(receipt.archives[kind].bytes);
    expect(hash(bytes)).toBe(receipt.archives[kind].sha256);
  }
  await execFileAsync(python, ['-I','-B','cli/warc_verify.py', receipt.warc_path, '--cdx', receipt.cdx_path], {cwd:root, timeout:30000});
}
async function verifyExports(client, receipt, folder) {
  for (const kind of ['warc','cdx']) {
    const output = path.join(folder, 'export.' + kind);
    const result = await client.ask('archive-export', {kind, output});
    const data = await fs.readFile(output);
    expect(result.sha256).toBe(receipt.archives[kind].sha256);
    expect(hash(data)).toBe(result.sha256);
    expect(data.length).toBe(receipt.archives[kind].bytes);
  }
}

test('GUI and CLI agree on fictional success, denial, robots and exports', async ({page}) => {
  const folder = await fs.mkdtemp(path.join(await fs.realpath(os.tmpdir()), 'aegis-paired-'));
  const client = peer();
  try {
    for (const [target, label] of [['/ok','COMPLETE'], ['/denied','FAILED'], ['/blocked','FAILED']]) {
      await configure(page, target);
      const guiClosed = page.waitForResponse(response => response.url().endsWith('/__station/capture/stop') && response.ok());
      await page.locator('#btnStart').click();
      await expect(page.locator('#captureState')).toContainText(label);
      await guiClosed;
      const gui = await guiResult(page);
      const terminal = await client.ask('capture', request(target));
      const coverage = (await client.ask('coverage')).coverage;
      expect(terminal.state).toBe(label === 'COMPLETE' ? 'complete' : 'failed');
      expect(normalized(coverage)).toEqual(normalized(gui.coverage));
      if (target === '/ok') {
        expect(coverage.counts.captured).toBe(1);
        await page.locator('#btnExportWarc').click();
        await expect(page.locator('#logContainer')).toContainText(gui.receipt.warc_path);
        await expect(page.locator('#logContainer')).toContainText(gui.receipt.cdx_path);
        await verifyReceipt(gui.receipt);
        await verifyReceipt(terminal.receipt);
        await verifyExports(client, terminal.receipt, folder);
      } else if (target === '/denied') {
        expect(coverage.resources[0].status).toBe(403);
      } else {
        expect(coverage.resources[0].reason).toBe('robots_policy');
        expect(requests.filter(value => value === '/blocked')).toHaveLength(0);
      }
    }
    await client.close();
  } finally {
    if (client.child.exitCode === null) client.child.kill();
    await fs.rm(folder, {recursive:true, force:true});
  }
});

test('GUI and CLI resume matching fictional checkpoints and verify exports', async ({page}) => {
  const folder = await fs.mkdtemp(path.join(await fs.realpath(os.tmpdir()), 'aegis-paired-recovery-'));
  let first, second, guiGate, cliGate;
  try {
    guiGate = gate();
    await configure(page, '/recover');
    await page.locator('#btnStart').click();
    await guiGate.seen;
    await page.locator('#btnPause').click();
    guiGate.release();
    await expect(page.locator('#checkpointStatus')).toContainText('2 visited');
    const saved = await page.evaluate(() => ({id:usbStorage.id, directory:usbStorage.directory}));
    const checkpoint = JSON.parse(await fs.readFile(path.join(saved.directory, 'checkpoint.json'), 'utf8'));
    const prefix = (await fs.readFile(path.join(saved.directory, 'archive.warc.partial'))).subarray(0, checkpoint.prefixes.warc.bytes);
    expect(hash(prefix)).toBe(checkpoint.prefixes.warc.sha256);
    await page.reload();
    await expect(page.locator('#resumeBanner')).toBeVisible();
    await configure(page, '/recover', false);
    await page.locator('#resumeArchive').selectOption(saved.id);
    const guiClosed = page.waitForResponse(response => response.url().endsWith('/__station/capture/stop') && response.ok());
    await page.locator('#resumeBanner').getByRole('button', {name:'▶️ Resume saved capture'}).click();
    await expect(page.locator('#captureState')).toContainText('COMPLETE');
    await guiClosed;
    const gui = await guiResult(page);
    expect(gui.receipt.archive_id).toBe(saved.id);
    expect((await fs.readFile(gui.receipt.warc_path)).subarray(0, prefix.length).equals(prefix)).toBe(true);
    await verifyReceipt(gui.receipt);

    cliGate = gate();
    first = peer();
    await first.ask('start', request('/recover'));
    await cliGate.seen;
    expect((await first.ask('pause')).state).toBe('paused');
    cliGate.release();
    const suspended = await first.ask('suspend');
    expect(suspended.state).toBe('suspended');
    expect((await first.exited)[0]).toBe(0);
    second = peer();
    const archives = (await second.ask('discover')).archives;
    expect(archives.some(item => item.archive_id === suspended.archive_id && item.generation === suspended.generation)).toBe(true);
    const resumed = await second.ask('capture', {...request('/recover'), archive_id:suspended.archive_id, generation:suspended.generation});
    expect(resumed.state).toBe('complete');
    const coverage = (await second.ask('coverage')).coverage;
    expect(normalized(coverage)).toEqual(normalized(gui.coverage));
    expect(coverage.counts.captured).toBe(3);
    expect(requests.filter(value => value === '/recover')).toHaveLength(2);
    await verifyReceipt(resumed.receipt);
    await verifyExports(second, resumed.receipt, folder);
    await second.close();
  } finally {
    guiGate?.release(); cliGate?.release();
    for (const client of [first, second]) if (client && client.child.exitCode === null) client.child.kill();
    await fs.rm(folder, {recursive:true, force:true});
  }
});
