/* Headless client for the Archive console. Licensed under Apache-2.0. */
'use strict';

const {spawnSync} = require('node:child_process');
const {createHash} = require('node:crypto');
const {constants, existsSync, readFileSync} = require('node:fs');
const {open, readFile, readdir, realpath, unlink} = require('node:fs/promises');
const http = require('node:http');
const {basename, dirname, resolve, join, isAbsolute, relative, sep} = require('node:path');
const {createInterface} = require('node:readline');
const {Readable} = require('node:stream');
const {setTimeout: delay} = require('node:timers/promises');
const {parseArgs, promisify} = require('node:util');
const {gunzip} = require('node:zlib');
const {NativeCapture, captureFailureReport} = require('../../web/lib/native_capture.js');
const WarcReader = require('../../web/lib/warc_reader.js');
const CoreCrawler = require('../../web/lib/core_crawler.js');
const CrawlRules = require('../../web/lib/crawl_rules.js');
const OfflineNavigation = require('../../web/lib/offline_navigation.js');
const ArchiveReports = require('../../web/lib/capture_report.js');
const AuditCSV = require('../../web/lib/audit_csv.js');
const {DebugRecorder} = require('../../web/lib/debug_recorder.js');

globalThis.PolitenessEngine = require('../../web/lib/politeness_engine.js');
globalThis.WarcWriter = require('../../web/lib/warc_writer.js');
globalThis.SelfReflectionEngine = require('../../web/lib/self_reflection.js');

const root = resolve(__dirname, '../..');
const profiles = join(root, 'profiles');
const workbenchRoot = (() => {
  const candidate = resolve(root, '../..');
  try {
    const suite = JSON.parse(readFileSync(join(candidate, 'suite.json'), 'utf8'));
    const archive = suite.modules?.archive?.path;
    return typeof archive === 'string' && resolve(candidate, archive) === root ? candidate : null;
  } catch {
    return null;
  }
})();
const installed = existsSync(join(root, '..', 'aegisarchive_cli', 'console_entry.py'));
const sourceRoot = workbenchRoot || (installed ? dirname(root) : root);
const remoteFetch = globalThis.fetch.bind(globalThis);
const decompress = promisify(gunzip);
const commands = [
  'help', 'profiles', 'profile', 'profile-select', 'profile-create', 'profile-validate', 'discover',
  'start', 'capture', 'pause', 'resume', 'stop', 'suspend', 'wait', 'status', 'recover',
  'assets', 'activity', 'coverage', 'audit', 'report', 'summary', 'archive-export', 'coverage-report', 'link-graph', 'preview-rules',
  'station-status', 'debug-start', 'debug-status', 'index', 'record', 'quit',
  'viewer-open', 'viewer-list', 'viewer-select', 'viewer-follow', 'viewer-current',
  'viewer-back', 'viewer-forward', 'viewer-download', 'viewer-close',
];
const liveOnly = new Set([
  'profile-select', 'start', 'pause', 'resume', 'stop', 'suspend', 'wait', 'quit', 'archive-export', 'activity',
  'viewer-open', 'viewer-list', 'viewer-select', 'viewer-follow', 'viewer-current',
  'viewer-back', 'viewer-forward', 'viewer-download', 'viewer-close',
]);
const usage = [
  'Usage: node optional/browser_capture/archive_console.js [--station http://127.0.0.1:PORT]',
  '       [--python /absolute/python3.15] (--stdio | --request \'{"command":"help"}\')',
  '',
  'Control an Archive station started with cli/launch.py --no-browser.',
  'Profiles, saved coverage reports, rule previews and WARC records are available without a station.',
  'Commands: ' + commands.join(', ') + '. See docs/CLI.md for arguments and examples.',
].join('\n');
const guide = [
  {title: '1. Server Preservation by Design', text: 'AegisArchive enforces human-cadence browsing, decorrelated exponential backoff, and real-time latency monitoring. It automatically slows down when target servers experience load spikes, ensuring servers are protected against accidental denial-of-service (DDoS).'},
  {title: '2. ISO 28500 WARC/1.1 Archival Standard', text: 'All captured HTTP request and response records are serialized into standard WARC containers accompanied by 11-field CDX indexes. Content-addressable SHA-256 deduplication ensures identical styles, images, and documents write lightweight revisit records, reducing storage footprints by up to 70%.'},
  {title: '3. Replaying Captured Archives Offline', text: 'You can verify and browse captured archives completely offline by clicking the Offline WARC Viewer button. It loads your .warc file locally inside an isolated, sandboxed viewer with zero internet required.'},
  {title: '4. Cross-Platform Standalone Execution', text: 'AegisArchive runs on Windows, macOS, and Linux without administrator permissions or external package installations. Use START_MAC.command, START_WINDOWS.cmd, or START_LINUX.sh to launch anywhere.'},
];

class CommandError extends Error {
  constructor(code, message) {
    super(message);
    this.code = code;
  }
}

function text(value, field) {
  if (typeof value !== 'string' || !value.trim()) {
    throw new CommandError('invalid_request', 'Provide ' + field + '.');
  }
  return value;
}

function positive(value, field) {
  if (!Number.isSafeInteger(value) || value < 1) {
    throw new CommandError('invalid_request', field + ' must be a positive integer.');
  }
  return value;
}

function stationURL(address) {
  if (typeof address !== 'string' || !/^http:\/\/127\.0\.0\.1:\d{1,5}\/?$/.test(address)) {
    throw new CommandError('invalid_station', 'Use the numeric loopback origin printed by the station.');
  }
  return new URL(address);
}

function stationTransport(station) {
  const agent = new http.Agent({keepAlive: true});
  return (path, options = {}) => new Promise((resolveResponse, reject) => {
    if (typeof path !== 'string' || (path !== '/__station/status' && !path.startsWith('/__station/capture/'))) {
      reject(new TypeError('Unexpected station path.'));
      return;
    }
    const headers = new Headers(options.headers);
    if (options.body) headers.set('Content-Length', String(Buffer.byteLength(options.body)));
    const request = http.request(new URL(path, station), {
      agent, headers: Object.fromEntries(headers), method: options.method || 'GET',
      signal: options.signal,
    }, response => {
      const status = response.statusCode;
      const body = [204, 205, 304].includes(status) ? null : Readable.toWeb(response);
      resolveResponse(new Response(body, {status, headers: response.headers}));
    });
    request.on('error', error => reject(new TypeError('Station connection failed.', {cause: error})));
    request.end(options.body);
  });
}

async function profileNames() {
  return (await readdir(profiles)).filter(name => name.endsWith('.json') && name !== 'schema.json').sort();
}

async function stationText(station, address, limit) {
  if (!station) throw new CommandError('station_required', 'Pass --station with the local station origin.');
  let url;
  try { url = new URL(text(address, 'station URL'), station); }
  catch { throw new CommandError('invalid_request', 'Use a URL on the selected station.'); }
  if (url.origin !== station.origin || url.username || url.password || url.protocol !== 'http:') {
    throw new CommandError('invalid_request', 'Use a URL on the selected station.');
  }
  const response = await remoteFetch(url, {
    credentials: 'omit', redirect: 'manual', cache: 'no-store', signal: AbortSignal.timeout(10000),
  });
  if (!response.ok) {
    await response.body?.cancel();
    throw new CommandError('invalid_response', 'The selected station did not return the requested file.');
  }
  const reader = response.body?.getReader();
  const chunks = [];
  let size = 0;
  try {
    if (reader) for (;;) {
      const {done, value} = await reader.read();
      if (done) break;
      size += value.byteLength;
      if (size > limit) throw new CommandError('invalid_response', 'The station file exceeds its size limit.');
      chunks.push(value);
    }
  } catch (error) {
    await reader?.cancel().catch(() => {});
    throw error;
  }
  return new TextDecoder('utf-8', {fatal: true, ignoreBOM: true}).decode(Buffer.concat(chunks, size));
}

function stationJSON(source, parse = JSON.parse) {
  try { return parse(source); }
  catch { throw new CommandError('invalid_response', 'The selected station returned invalid JSON.'); }
}

async function sourceProfile(request, station) {
  const sources = [request.profile, request.profile_path, request.preset, request.profile_url].filter(value => value !== undefined);
  if (sources.length > 1) throw new CommandError('invalid_request', 'Choose one profile source.');
  if (request.profile !== undefined) return structuredClone(request.profile);
  if (request.profile_path !== undefined) {
    return JSON.parse(await readFile(text(request.profile_path, 'profile_path'), 'utf8'));
  }
  if (request.profile_url !== undefined) {
    return stationJSON(await stationText(station, request.profile_url, 1024 * 1024));
  }
  const preset = (request.preset ?? 'default_polite') + '.json';
  if (!(await profileNames()).includes(preset)) throw new CommandError('unknown_profile', 'No preset has that name.');
  return JSON.parse(await readFile(join(profiles, preset), 'utf8'));
}

async function buildProfile(request, python, station) {
  const profile = await sourceProfile(request, station);
  if (request.target !== undefined && (request.allowed_domains !== undefined || request.seeds !== undefined)) {
    throw new CommandError('invalid_request', 'Choose a quick target or explicit domains and seeds.');
  }
  if (request.target !== undefined) {
    const address = new URL(text(request.target, 'target'));
    if (!['http:', 'https:'].includes(address.protocol) || address.username || address.password) {
      throw new CommandError('invalid_request', 'Target must be an HTTP(S) address without credentials.');
    }
    profile.target = {
      ...profile.target, allowed_domains: [address.hostname], domain_aliases: {}, sitemap_seeds: [],
      seed_urls: {tier_1_core: [address.href], tier_2_breadth: [], tier_3_discovery: []},
    };
  }
  if (request.name !== undefined) profile.profile_name = text(request.name, 'name');
  if (request.robots_policy !== undefined) profile.politeness.robots_policy = request.robots_policy;
  if (request.max_pages !== undefined) profile.target.max_pages = positive(request.max_pages, 'max_pages');
  for (const field of ['allowed_domains', 'path_blacklist_regex', 'max_depth']) {
    if (request[field] !== undefined) profile.target[field] = request[field];
  }
  if (request.seeds !== undefined) {
    profile.target.seed_urls = {tier_1_core: request.seeds};
  }
  for (const field of ['min_delay_ms', 'max_delay_ms', 'max_requests_per_minute']) {
    if (request[field] !== undefined) profile.politeness[field] = request[field];
  }
  const script = [
    'import importlib.util, json, sys',
    'spec = importlib.util.spec_from_file_location("aegis_profile_schema", sys.argv[1])',
    'module = importlib.util.module_from_spec(spec)',
    'spec.loader.exec_module(module)',
    'if not (3, 15, 2) <= sys.version_info[:3] < (3, 16, 0):',
    '    raise ValueError("Use the qualified Python 3.15.2 or later 3.15 interpreter")',
    'with open(sys.argv[2], encoding="utf-8") as f:',
    '    module.validate(json.load(sys.stdin), json.load(f))',
  ].join('\n');
  const localValidator = join(root, 'mcp', 'profile_schema.py');
  const validator = existsSync(localValidator) ? localValidator : join(root, '..', 'aegisarchive_mcp', 'profile_schema.py');
  const result = spawnSync(python, ['-I', '-B', '-c', script, validator, join(profiles, 'schema.json')], {
    cwd: root, input: JSON.stringify(profile), encoding: 'utf8', timeout: 10000,
  });
  if (result.error) throw new CommandError('python_unavailable', 'Select a repository-local Python 3.15 interpreter.');
  if (result.status !== 0) {
    const cause = result.stderr.trim().split('\n').at(-1);
    throw new CommandError('invalid_profile', cause || 'Profile did not validate.');
  }
  if ((profile.politeness.min_delay_ms ?? 1200) > (profile.politeness.max_delay_ms ?? 3500)) {
    throw new CommandError('invalid_profile', 'Minimum delay exceeds maximum.');
  }
  try {
    const hosts = CrawlRules.scopeHosts(profile.target.allowed_domains, profile.target.domain_aliases ?? {});
    if (!hosts.length) throw Error('Choose at least one allowed host.');
    if ((profile.authentication?.allowed_domains ?? []).some(host => !hosts.includes(host))) {
      throw Error('Credential scope must be within capture scope.');
    }
    new CoreCrawler(profile);
  } catch (error) {
    throw new CommandError('invalid_profile', error.message);
  }
  return profile;
}

async function freshOutput(path) {
  const destination = text(path, 'output');
  if (!isAbsolute(destination)) throw new CommandError('invalid_request', 'Use an absolute output path.');
  const source = await realpath(sourceRoot);
  const target = join(await realpath(dirname(destination)), basename(destination));
  const fromSource = relative(source, target);
  if (!fromSource || (!isAbsolute(fromSource) && fromSource !== '..' && !fromSource.startsWith('..' + sep))) {
    throw new CommandError('invalid_request', 'Choose an output outside the application source.');
  }
  const file = await open(target, 'wx', 0o600);
  return {destination, target, file};
}

async function newFile(path, data) {
  const {destination, target, file} = await freshOutput(path);
  try {
    await file.writeFile(data);
    await file.close();
  } catch (error) {
    await file.close().catch(() => {});
    await unlink(target).catch(() => {});
    throw error;
  }
  return destination;
}

async function exportArchive(results, kind, output) {
  if (!['warc', 'cdx'].includes(kind)) throw new CommandError('invalid_request', 'Choose warc or cdx.');
  if (!results) throw new CommandError('invalid_state', 'No finalized archive is available.');
  const receipt = results.storageReceipt;
  const expected = (receipt?.archives ?? results.coverage?.archives)?.[kind];
  if (!expected || !Number.isSafeInteger(expected.bytes) || expected.bytes < 0 ||
      typeof expected.sha256 !== 'string' || !/^[a-f0-9]{64}$/.test(expected.sha256)) {
    throw new CommandError('invalid_receipt', 'A size and SHA-256 are required for the archive.');
  }
  let input;
  let source;
  try {
    if (receipt) {
      const flags = constants.O_RDONLY | (constants.O_NONBLOCK ?? 0) | (constants.O_NOFOLLOW ?? 0);
      input = await open(text(receipt[kind + '_path'], kind + '_path'), flags);
      const stat = await input.stat();
      if (!stat.isFile() || stat.size !== expected.bytes) {
        throw new CommandError('archive_integrity', 'Saved archive size or file type does not match its receipt.');
      }
      source = input.createReadStream({autoClose: false});
    } else {
      const blob = results[kind + 'Blob'];
      if (!blob || typeof blob.stream !== 'function' || blob.size !== expected.bytes) {
        throw new CommandError('archive_integrity', 'In-memory archive does not match its recorded size.');
      }
      source = Readable.fromWeb(blob.stream());
    }
    const {destination, target, file} = await freshOutput(output);
    try {
      const digest = createHash('sha256');
      let bytes = 0;
      for await (const chunk of source) {
        bytes += chunk.length;
        if (bytes > expected.bytes) throw new CommandError('archive_integrity', 'Archive exceeds its recorded size.');
        digest.update(chunk);
        await file.writeFile(chunk);
      }
      if (bytes !== expected.bytes || digest.digest('hex') !== expected.sha256) {
        throw new CommandError('archive_integrity', 'Archive bytes do not match their recorded SHA-256.');
      }
      await file.close();
      return {output: destination, kind, bytes, sha256: expected.sha256, source: receipt ? 'saved' : 'memory'};
    } catch (error) {
      await file.close().catch(() => {});
      await unlink(target).catch(() => {});
      throw error;
    }
  } finally {
    await input?.close();
  }
}

async function savedCoverageReport(request, station) {
  if ((request.receipt === undefined) === (request.receipt_url === undefined)) {
    throw new CommandError('invalid_request', 'Choose one coverage receipt source.');
  }
  if (request.receipt_url !== undefined) {
    const source = await stationText(station, request.receipt_url, ArchiveReports.receiptByteLimit);
    return ArchiveReports.buildReport(stationJSON(source, ArchiveReports.strictParse), request.sha256 ?? null, source);
  }
  const flags = process.platform === 'win32' ? constants.O_RDONLY : constants.O_RDONLY | constants.O_NONBLOCK;
  const file = await open(text(request.receipt, 'receipt'), flags);
  let source;
  try {
    const stat = await file.stat();
    if (!stat.isFile() || stat.size > ArchiveReports.receiptByteLimit) {
      throw new CommandError('invalid_receipt', 'Use a coverage receipt file of at most 16 MiB.');
    }
    const bytes = Buffer.alloc(stat.size + 1);
    let offset = 0;
    while (offset < bytes.length) {
      const {bytesRead} = await file.read(bytes, offset, bytes.length - offset);
      if (!bytesRead) break;
      offset += bytesRead;
    }
    if (offset !== stat.size) throw new CommandError('invalid_receipt', 'Coverage receipt size changed while reading.');
    source = new TextDecoder('utf-8', {fatal: true, ignoreBOM: true}).decode(bytes.subarray(0, offset));
  } finally {
    await file.close();
  }
  return ArchiveReports.buildReport(ArchiveReports.strictParse(source), request.sha256 ?? null, source);
}

const corsSafe = new Set(['cache-control', 'content-language', 'content-length', 'content-type', 'expires', 'last-modified', 'pragma']);
const headerNames = value => (value || '').split(',').map(name => name.trim().toLowerCase());

// The console sends an anonymous GET with one non-safelisted header. Check
// both preflight and response sharing. The crawler gates the first request.
async function corsFetch(origin, crawler, url, options) {
  const target = new URL(url);
  const headers = new Headers(options.headers);
  const fetchOptions = {method: 'GET', redirect: 'manual', signal: AbortSignal.timeout(30000), credentials: 'omit'};
  const allowsOrigin = response => [origin, '*'].includes(response.headers.get('access-control-allow-origin'));
  const finish = async response => { await response.body?.cancel(); };
  const crossOrigin = target.origin !== origin;
  if (crossOrigin) {
    const requested = [...headers.keys()].filter(name => name !== 'accept').sort();
    if (requested.length) {
      const preflight = await remoteFetch(target, {
        ...fetchOptions, method: 'OPTIONS',
        headers: {Origin: origin, 'Access-Control-Request-Method': 'GET', 'Access-Control-Request-Headers': requested.join(',')},
      });
      const allowed = headerNames(preflight.headers.get('access-control-allow-headers'));
      const permitted = preflight.ok && allowsOrigin(preflight) &&
        (allowed.includes('*') || requested.every(name => allowed.includes(name)));
      if (!preflight.ok) crawler.politeness.recordFailure(url, preflight.status, preflight.headers.get('retry-after'));
      await finish(preflight);
      if (!permitted || (await crawler.politeness.acquirePermission(url)).aborted || crawler.shouldStop) {
        return Response.error();
      }
    }
    headers.set('Origin', origin);
  }
  const response = await remoteFetch(target, {...fetchOptions, headers});
  if ((crossOrigin && !allowsOrigin(response)) || [301, 302, 303, 307, 308].includes(response.status)) {
    if (!response.ok) crawler.politeness.recordFailure(url, response.status, response.headers.get('retry-after'));
    await finish(response);
    return Response.error();
  }
  const exposed = headerNames(response.headers.get('access-control-expose-headers'));
  const shared = [...response.headers].filter(([name]) =>
    name !== 'set-cookie' && name !== 'set-cookie2' &&
    (!crossOrigin || corsSafe.has(name) || exposed.includes('*') || exposed.includes(name)));
  if (!response.ok && !shared.some(([name]) => name === 'retry-after') && response.headers.has('retry-after')) {
    crawler.politeness.recordFailure(url, response.status, response.headers.get('retry-after'));
  }
  return new Response(response.body, {status: response.status, headers: shared});
}

async function readArchive(path) {
  const source = text(path, 'archive');
  let bytes = await readFile(source);
  if (source.toLowerCase().endsWith('.gz')) bytes = await decompress(bytes);
  const reader = new WarcReader();
  const index = await reader.loadWarcBuffer(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength));
  if (index.warnings.length) throw new CommandError('invalid_archive', index.warnings.join('; '));
  return {reader, index};
}

function recordInfo(record) {
  return {url: record.url, status: record.status, mime_type: record.mimeType,
    bytes: record.bodyBytes.byteLength, is_revisit: record.isRevisit, unresolved: !!record.unresolved};
}

function matchingRecords(reader, index, query) {
  if (typeof query !== 'string') throw new CommandError('invalid_request', 'Query must be text.');
  const needle = query.toLowerCase();
  return [...new Set(index.urls)].filter(url => url.toLowerCase().includes(needle))
    .map(url => recordInfo(reader.getRecord(url)));
}

function liveCoverage(crawler) {
  const resources = [...(crawler?.resourceOutcomes.values() ?? [])];
  const counts = {captured: 0, failed: 0, excluded: 0, pending: 0, unsupported: 0};
  for (const item of resources) if (Object.hasOwn(counts, item.state)) counts[item.state]++;
  return {complete: false, discovered: resources.length, counts, resources};
}

class ArchiveConsole {
  constructor(options) {
    this.station = options.station && stationURL(options.station);
    const pythonPath = process.platform === 'win32' ? ['Scripts', 'python.exe'] : ['bin', 'python'];
    const archivePython = join(root, '.venv', ...pythonPath);
    this.python = options.python || (existsSync(archivePython) || !workbenchRoot
      ? archivePython : join(workbenchRoot, '.venv', ...pythonPath));
    this.state = 'idle';
    this.suspended = false;
    this.activityEvents = [];
    this.activitySequence = 0;
    if (this.station) {
      globalThis.location = this.station;
      globalThis.fetch = stationTransport(this.station);
    }
  }

  requireStation() {
    if (!this.station) throw new CommandError('station_required', 'Pass --station with the local station origin.');
  }

  withSelectedProfile(request) {
    const hasSource = ['profile', 'profile_path', 'preset', 'profile_url'].some(field => request[field] !== undefined);
    return !hasSource && this.selectedProfile ? {...request, profile: this.selectedProfile} : request;
  }

  recordActivity(message) {
    const value = String(message);
    this.activityEvents.push({sequence: ++this.activitySequence, timestamp: new Date().toISOString(),
      message: value.slice(0, 4096), truncated: value.length > 4096});
    if (this.activityEvents.length > 1000) this.activityEvents.shift();
  }

  activity(since = 0) {
    if (!Number.isSafeInteger(since) || since < 0 || since > this.activitySequence) {
      throw new CommandError('invalid_request', 'since must be an activity sequence in the current capture.');
    }
    const oldest = this.activityEvents[0]?.sequence ?? this.activitySequence + 1;
    return {events: this.activityEvents.filter(event => event.sequence > since),
      latest_sequence: this.activitySequence, dropped: Math.max(0, oldest - since - 1)};
  }

  async ensureDebugRecorder() {
    this.requireStation();
    if (!this.debugRecorder) {
      const session = (await NativeCapture.archive()).session;
      this.debugRecorder = new DebugRecorder((action, payload) => session.call(action, payload),
        state => {
          this.debugInfo = state;
          if (Number.isSafeInteger(state.saved)) this.debugSaved = state.saved;
          if (state.failed && !state.overflow) this.debugDeliveryFailed = true;
          else if (!state.failed) this.debugDeliveryFailed = false;
        },
        () => { if (this.crawler?.isRunning && !this.crawler.isPaused) this.crawler.pause(); },
        {source: 'terminal'});
    }
    return this.debugRecorder;
  }

  debugClient() {
    const recorder = this.debugRecorder;
    return {active: !!recorder?.active, terminal: !!recorder?.terminal, saved: this.debugSaved ?? 0,
      pending: recorder?.queue.length ?? 0, dropped: recorder?.droppedTotal ?? 0,
      failed: !!this.debugDeliveryFailed || !!this.debugInfo?.failed, overflow: !!this.debugInfo?.overflow,
      path: recorder?.path};
  }

  async attachDebug(create) {
    const recorder = await this.ensureDebugRecorder();
    try {
      await recorder.enable(create);
    } catch (error) {
      if (create) {
        recorder.terminal = true;
        this.debugDeliveryFailed = true;
        this.debugInfo = {failed: true, permanent: true, pending: recorder.queue.length};
      }
      throw error;
    }
    if (recorder.active && !this.debugTimer) {
      this.debugTimer = setInterval(() => {
        if (recorder.active) {
          recorder.record('heartbeat', this.crawler?.getProgressStats() ?? {});
          void recorder.flush();
        }
      }, 1000);
      this.debugTimer.unref();
    }
    return recorder;
  }

  async requireDebugReady() {
    const recorder = this.debugRecorder;
    if (!recorder) return;
    while (recorder.sending) await delay(10);
    if (recorder.terminal || this.debugDeliveryFailed) {
      throw new CommandError('debug_unavailable', 'Debug recording failed or has an unacknowledged delivery.');
    }
  }

  async debugStatus() {
    const recorder = await this.ensureDebugRecorder();
    const server = await recorder.call('debug-status', {});
    return {...server, client: this.debugClient()};
  }

  summary() {
    const coverage = this.results?.coverage ?? this.report?.coverage ?? liveCoverage(this.crawler);
    const debug = this.debugClient();
    const checkpoint = this.checkpointInfo ?? null;
    const counts = coverage?.counts ?? {};
    const outcome = this.report?.outcome ?? null;
    const text = [
      'Capture state: ' + this.state,
      'Outcome: ' + (outcome ?? 'not finalized') + '; coverage: ' + JSON.stringify(counts),
      'Checkpoint: ' + (checkpoint ? JSON.stringify(checkpoint) : 'no save confirmed in this session'),
      'Debug: ' + JSON.stringify(debug),
    ].join('\n');
    return {state: this.state, outcome, counts, checkpoint, debug, text};
  }

  active() {
    return ['connecting', 'running', 'paused', 'stopping', 'finalizing'].includes(this.state);
  }

  status() {
    return {
      state: this.state, archive_id: this.archive?.id, generation: this.archive?.generation,
      processing: !!this.crawler?.processingTask, progress: this.crawler?.getProgressStats(),
      receipt: this.results?.storageReceipt, diagnostic_path: this.diagnosticPath,
      failure: this.report?.outcome === 'failed' ? this.report.events?.[0] : undefined,
      debug: this.debugClient(),
    };
  }

  start(request) {
    this.requireStation();
    if (this.starting || this.active()) throw new CommandError('invalid_state', 'A capture is already active.');
    this.starting = this.connect(request).finally(() => { this.starting = undefined; });
    return this.starting;
  }

  async connect(request) {
    await this.running;
    if (this.debugRecorder?.terminal) await this.requireDebugReady();
    try { await this.attachDebug(false); } catch { /* A disabled journal must not prevent station diagnostics. */ }
    await this.requireDebugReady();
    if (request.restore_settings !== undefined && typeof request.restore_settings !== 'boolean') {
      throw new CommandError('invalid_request', 'restore_settings must be a boolean.');
    }
    let existing;
    let profileRequest = this.withSelectedProfile(request);
    let route = request.route ?? 'native';
    if (request.restore_settings) {
      const id = text(request.archive_id, 'archive_id');
      const generation = positive(request.generation, 'generation');
      existing = (await NativeCapture.discoverArchives()).find(item => item.archive_id === id && item.generation === generation);
      if (!existing) throw new CommandError('checkpoint_mismatch', 'The saved archive ID and generation must match.');
      const fields = ['target', 'name', 'robots_policy', 'max_pages', 'allowed_domains', 'path_blacklist_regex',
        'max_depth', 'seeds', 'min_delay_ms', 'max_delay_ms', 'max_requests_per_minute'];
      if (fields.some(field => request[field] !== undefined)) {
        throw new CommandError('invalid_request', 'Restore saved settings without profile edits.');
      }
      const settings = stationJSON(await stationText(this.station, '/resume-settings.json', 1024 * 1024));
      const saved = settings && typeof settings === 'object' && !Array.isArray(settings) && Object.hasOwn(settings, id)
        ? settings[id] : null;
      if (!saved || !saved.profile || !['native', 'browser'].includes(saved.route) ||
          (request.route !== undefined && request.route !== saved.route)) {
        throw new CommandError('checkpoint_mismatch', 'Saved settings and route must match the selected checkpoint.');
      }
      let restored = structuredClone(saved.profile);
      if (profileRequest.profile !== undefined || profileRequest.profile_path !== undefined ||
          profileRequest.profile_url !== undefined || profileRequest.preset !== undefined) {
        const selected = await sourceProfile(profileRequest, this.station);
        if (selected.authentication) restored.authentication = selected.authentication;
      }
      profileRequest = {profile: restored};
      route = saved.route;
    }
    if (!['native', 'browser'].includes(route)) throw new CommandError('invalid_request', 'Choose native or browser route.');
    const profile = await buildProfile(profileRequest, this.python, this.station);
    if (route === 'browser' && profile.authentication?.mode && profile.authentication.mode !== 'none') {
      throw new CommandError('invalid_profile', 'Use the native route for explicit authentication profiles.');
    }
    const profileHash = await NativeCapture.profileHash(profile, route);
    const crawlerProfile = {
      ...profile, politeness: {...profile.politeness, respect_retry_after: true, adaptive_ewma_backoff: true},
    };
    let checkpoint;
    if (request.archive_id !== undefined) {
      const id = text(request.archive_id, 'archive_id');
      const generation = positive(request.generation, 'generation');
      existing ??= (await NativeCapture.discoverArchives()).find(item => item.archive_id === id && item.generation === generation);
      if (!existing || existing.profile_hash !== profileHash) {
        throw new CommandError('checkpoint_mismatch', 'The saved archive ID, generation and profile must all match.');
      }
    }
    Object.assign(this, {state: 'connecting', results: undefined, report: undefined, diagnosticPath: undefined,
      archive: undefined, crawler: undefined, native: undefined, checkpoint: undefined, checkpointInfo: undefined, closing: undefined,
      activityEvents: [], activitySequence: 0});
    try {
      this.debugRecorder?.record('capture_start_requested', {route});
      this.debugRecorder?.record('capture_configuration', {...profile.politeness,
        max_pages: profile.target.max_pages, max_depth: profile.target.max_depth});
      await this.requireDebugReady();
      this.archive = await NativeCapture.archive();
      if (existing) checkpoint = await this.archive.reopen(existing, profileHash);
      await this.archive.init();
      if (route === 'native') this.native = await NativeCapture.start(profile, this.archive);
      this.debugRecorder?.record('capture_connected', {native_log_name: this.native?.logFile?.split(/[\\/]/).pop() || 'browser'});
      await this.requireDebugReady();
      this.crawler = new CoreCrawler(crawlerProfile, {
        streamer: this.archive,
        fetchResource: this.native ? (url, options) => this.native.fetch(url, options)
          : (url, options) => corsFetch(this.station.origin, this.crawler, url, options),
        onLog: message => {
          this.recordActivity(message);
          this.debugRecorder?.record('activity', {label: /^\[([A-Za-z ]+)/.exec(String(message))?.[1]?.trim() || 'application'});
        },
        onAudit: event => this.debugRecorder?.record('audit', event),
        onDebug: (event, fields) => this.debugRecorder?.record(event, fields),
        onProgress: stats => this.debugRecorder?.record('progress', {...stats, ...stats.telemetry}),
        onRecoveryCheckpoint: state => {
          this.checkpoint = this.archive.checkpoint(state, profileHash).then(result => {
            if (state) this.checkpointInfo = {generation: this.archive.generation,
              visited: state.frontier?.visited?.length, queued: state.frontier?.queue?.length};
            return result;
          });
          return this.checkpoint;
        },
        onStatusChange: state => {
          this.state = state === 'STOPPED' ? 'finalizing' : state.toLowerCase();
          this.debugRecorder?.record('capture_state', {state});
        },
        onComplete: async results => {
          this.results = results;
          this.report = SelfReflectionEngine.generateJSONReport(results, {route, native_log_file: this.native?.logFile});
          await this.saveReport();
          this.state = this.report.outcome;
          this.debugRecorder?.record('capture_complete', {...results.coverage?.counts,
            complete: !!results.coverage?.complete, archive_storage_verified: !!results.storageReceipt,
            archive_id: this.archive?.id});
        },
      });
      if (checkpoint) this.crawler.importRecoveryState(checkpoint);
      this.running = this.crawler.start().catch(async error => {
        this.report = captureFailureReport(error, this.crawler);
        this.state = 'failed';
        this.debugRecorder?.record('capture_failed', this.report.events?.[0]);
        await this.saveReport();
      }).finally(() => this.closeTransport());
      return this.status();
    } catch (error) {
      this.report = captureFailureReport(error, this.crawler);
      this.state = 'failed';
      this.debugRecorder?.record('capture_start_failed', this.report.events?.[0]);
      await this.closeTransport();
      throw error;
    }
  }

  async saveReport() {
    try { this.diagnosticPath = (await NativeCapture.saveReport(this.report)).log_file; }
    catch { this.diagnosticPath = undefined; }
  }

  closeTransport() {
    if (this.native) {
      // Finalization and receipt are independent of close diagnostics.
      this.closing ??= this.native.close().catch(() => {});
    }
    return this.closing;
  }

  async wait() {
    await this.running;
    return this.status();
  }

  async stop() {
    await this.starting?.catch(() => {});
    if (this.crawler?.isRunning) {
      this.crawler.stop();
      await this.closeTransport();
    }
    return this.wait();
  }

  async suspend() {
    if (!this.crawler?.isRunning) throw new CommandError('invalid_state', 'There is no active capture.');
    this.crawler.pause();
    while (this.crawler.isRunning && (this.crawler.processingTask || !this.crawler.streamerAttached)) await delay(25);
    await this.checkpoint;
    if (!this.crawler.isRunning || !this.archive.generation) {
      throw new CommandError('checkpoint_unavailable', 'Wait for a durable checkpoint before suspending.');
    }
    await this.requireDebugReady();
    await this.closeTransport();
    this.suspended = true;
    this.state = 'suspended';
    return this.status();
  }

  requireViewer() {
    if (!this.viewer) throw new CommandError('invalid_state', 'Open an archive first.');
    return this.viewer;
  }

  viewerStatus() {
    const viewer = this.requireViewer();
    const url = viewer.history[viewer.position];
    const selected = url === undefined ? null : recordInfo(viewer.reader.getRecord(url));
    return {
      archive: viewer.archive, record_count: viewer.index.totalRecords, active_url: url ?? null, selected,
      can_go_back: viewer.position > 0,
      can_go_forward: viewer.position + 1 < viewer.history.length,
    };
  }

  selectViewer(url) {
    const viewer = this.requireViewer();
    if (!viewer.reader.getRecord(text(url, 'url'))) {
      throw new CommandError('record_unavailable', 'There is no saved record for this URL.');
    }
    viewer.history = viewer.history.slice(0, viewer.position + 1);
    viewer.history.push(url);
    if (viewer.history.length > 1000) viewer.history.shift();
    viewer.position = viewer.history.length - 1;
    return this.viewerStatus();
  }

  async execute(request) {
    switch (request.command) {
      case 'help':
        if (request.topic === 'guide') return {guide, note: 'This reproduces the GUI guide; platform and performance claims are not acceptance evidence.'};
        if (request.topic !== undefined) throw new CommandError('invalid_request', 'Choose the guide topic or omit topic.');
        return {commands};
      case 'profiles': return {profiles: (await profileNames()).map(name => name.slice(0, -5))};
      case 'profile': return {profile: await sourceProfile(this.withSelectedProfile(request), this.station)};
      case 'profile-select': {
        const profile = await buildProfile(this.withSelectedProfile(request), this.python, this.station);
        this.selectedProfile = structuredClone(profile);
        return {selected: true, profile_id: profile.profile_id, profile_name: profile.profile_name};
      }
      case 'profile-validate': await buildProfile(this.withSelectedProfile(request), this.python, this.station); return {valid: true};
      case 'profile-create': {
        const profile = await buildProfile(this.withSelectedProfile(request), this.python, this.station);
        return request.output ? {output: await newFile(request.output, JSON.stringify(profile, null, 2) + '\n')} : {profile};
      }
      case 'discover': this.requireStation(); return {archives: await NativeCapture.discoverArchives()};
      case 'start': return this.start(request);
      case 'capture': await this.start(request); return this.wait();
      case 'status': return this.status();
      case 'wait': return this.wait();
      case 'pause':
        if (!this.crawler?.isRunning) throw new CommandError('invalid_state', 'There is no active capture.');
        this.crawler.pause();
        return this.status();
      case 'resume':
        if (!this.crawler?.isPaused) throw new CommandError('invalid_state', 'The capture is not paused.');
        await this.requireDebugReady();
        this.crawler.resume();
        return this.status();
      case 'stop': case 'quit': return this.stop();
      case 'suspend': return this.suspend();
      case 'recover':
        this.requireStation();
        if (this.active()) throw new CommandError('invalid_state', 'Use stop or suspend for your active capture.');
        return NativeCapture.recover();
      case 'assets': return {assets: this.results?.documents ?? this.crawler?.documents ?? []};
      case 'activity': return this.activity(request.since);
      case 'coverage': return {coverage: this.results?.coverage ?? this.report?.coverage ?? liveCoverage(this.crawler)};
      case 'report': {
        if (!this.report && request.output === undefined) return {report: null, message: 'No report available.'};
        if (request.output === undefined) return {report: this.report, output: this.diagnosticPath};
        if (!this.report) throw new CommandError('invalid_state', 'No diagnostic report is available.');
        const output = await newFile(request.output, JSON.stringify(this.report, null, 2) + '\n');
        return {report: this.report, output};
      }
      case 'summary': return this.summary();
      case 'archive-export': return exportArchive(this.results, request.kind, request.output);
      case 'coverage-report': case 'link-graph': {
        const report = await savedCoverageReport(request, this.station);
        let result = {report};
        let format = 'json';
        if (request.command === 'link-graph') {
          format = request.format ?? 'json';
          if (!['json', 'svg'].includes(format)) throw new CommandError('invalid_request', 'Choose json or svg.');
          const graph = ArchiveReports.graphData(report, request.filter ?? 'all');
          result = format === 'svg' ? {svg: ArchiveReports.graphSvg(graph)} : {graph};
        }
        if (!request.output) return result;
        const data = format === 'svg' ? result.svg : JSON.stringify(result.report ?? result.graph, null, 2);
        return {output: await newFile(request.output, data), capture_receipt_sha256: report.capture_receipt_sha256};
      }
      case 'preview-rules':
        if (typeof JSON.stringify(request.rules) !== 'string' || JSON.stringify(request.rules).length > 262144) {
          throw new CommandError('invalid_request', 'Rules must be at most 262144 JSON characters.');
        }
        return {decisions: ArchiveReports.preview(request.rules, request.resources, request.allowed_hosts)};
      case 'station-status': {
        this.requireStation();
        const response = await fetch('/__station/status');
        if (!response.ok) throw new CommandError('station_unavailable', 'The station status endpoint is unavailable.');
        return {station: await response.json()};
      }
      case 'audit': {
        const csv = AuditCSV.serialize(this.results?.auditLedger ?? this.crawler?.auditLedger ?? []);
        return request.output ? {output: await newFile(request.output, csv)} : {csv};
      }
      case 'debug-start': {
        const recorder = await this.attachDebug(true);
        await this.requireDebugReady();
        return {...await this.debugStatus(), client_id: recorder.client, next_sequence: recorder.sequence};
      }
      case 'debug-status': return this.debugStatus();
      case 'index': {
        const {index, reader} = await readArchive(request.archive);
        return {records: matchingRecords(reader, index, request.query ?? '')};
      }
      case 'record': {
        const {reader} = await readArchive(request.archive);
        const entry = reader.getRecord(text(request.url, 'url'));
        if (!entry || entry.unresolved) throw new CommandError('record_unavailable', 'There is no complete saved record for this URL.');
        const result = {...recordInfo(entry), headers: entry.headers};
        if (request.output) result.output = await newFile(request.output, entry.bodyBytes);
        return result;
      }
      case 'viewer-open': {
        const archive = text(request.archive, 'archive');
        const {reader, index} = await readArchive(archive);
        const first = index.urls.find(url => reader.getRecord(url)?.mimeType.includes('html')) ?? index.urls[0];
        this.viewer = {archive, reader, index, history: [], position: -1};
        return first === undefined ? this.viewerStatus() : this.selectViewer(first);
      }
      case 'viewer-list': {
        const viewer = this.requireViewer();
        const query = request.query ?? '';
        if (typeof query !== 'string') throw new CommandError('invalid_request', 'Query must be text.');
        return {records: matchingRecords(viewer.reader, viewer.index, query.trim())};
      }
      case 'viewer-select': return this.selectViewer(request.url);
      case 'viewer-follow': {
        const viewer = this.requireViewer();
        const current = viewer.history[viewer.position];
        if (current === undefined) throw new CommandError('invalid_state', 'Select a record first.');
        const navigation = OfflineNavigation.resolve(text(request.target, 'target'), current, viewer.reader);
        const status = navigation.state === 'captured' ? this.selectViewer(navigation.target) : this.viewerStatus();
        return {...status, navigation: {state: navigation.state, target: navigation.target}};
      }
      case 'viewer-current': return this.viewerStatus();
      case 'viewer-back': case 'viewer-forward': {
        const viewer = this.requireViewer();
        const next = viewer.position + (request.command === 'viewer-back' ? -1 : 1);
        if (next < 0 || next >= viewer.history.length) {
          throw new CommandError('invalid_state', 'There is no record in that direction.');
        }
        viewer.position = next;
        return this.viewerStatus();
      }
      case 'viewer-download': {
        const viewer = this.requireViewer();
        const entry = viewer.reader.getRecord(viewer.history[viewer.position]);
        if (!entry || entry.unresolved) throw new CommandError('record_unavailable', 'There is no complete selected record.');
        return {...recordInfo(entry), headers: entry.headers, output: await newFile(request.output, entry.bodyBytes)};
      }
      case 'viewer-close':
        this.requireViewer();
        this.viewer = undefined;
        return {closed: true};
      default: throw new CommandError('unknown_command', 'Use help to list commands.');
    }
  }
}

async function reply(consoleClient, line, persistent) {
  let request;
  try {
    request = JSON.parse(line);
    if (!request || typeof request.command !== 'string' || (request.id !== undefined && typeof request.id !== 'string')) {
      throw new CommandError('invalid_request', 'Supply a command object with documented field types.');
    }
    if (!persistent && liveOnly.has(request.command)) throw new CommandError('stdio_required', 'Use --stdio for that command.');
    const result = await consoleClient.execute(request);
    return {id: request.id, ok: true, result};
  } catch (error) {
    return {id: request?.id, ok: false, error: {
      code: error instanceof SyntaxError ? 'invalid_request' : error.code ?? 'operation_failed',
      message: error.message,
    }};
  }
}

function send(value) {
  return new Promise((resolveWrite, reject) => process.stdout.write(JSON.stringify(value) + '\n',
    error => error ? reject(error) : resolveWrite()));
}

async function main(argv) {
  const {values} = parseArgs({args: argv, options: {
    help: {type: 'boolean', short: 'h'}, station: {type: 'string'}, python: {type: 'string'},
    stdio: {type: 'boolean'}, request: {type: 'string'},
  }});
  if (values.help || argv.length === 0) {
    process.stdout.write(usage + '\n');
    return;
  }
  if (!!values.stdio === (values.request !== undefined)) throw new Error('Choose --stdio or --request.');
  const client = new ArchiveConsole(values);
  for (const [signal, code] of [['SIGINT', 130], ['SIGTERM', 143]]) {
    process.once(signal, async () => { await client.stop(); process.exit(code); });
  }
  if (values.request !== undefined) {
    const result = await reply(client, values.request, false);
    await send(result);
    process.exitCode = !result.ok || result.result.state === 'failed' ? 1 : 0;
    return;
  }
  const lines = createInterface({input: process.stdin, crlfDelay: Infinity, terminal: false});
  for await (const line of lines) {
    const result = await reply(client, line, true);
    await send(result);
    if (client.suspended) process.exit(0);
    if (result.ok && JSON.parse(line).command === 'quit') break;
  }
  lines.close();
  if (client.active()) await client.stop();
}

if (require.main === module) {
  main(process.argv.slice(2)).catch(error => {
    process.stderr.write('Archive console: ' + error.message + '\n');
    process.exitCode = 64;
  });
} else {
  module.exports = {ArchiveConsole};
}
