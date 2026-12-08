const {spawn} = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

// Each hosted browser run writes its synthetic captures outside the source tree.
const dataRoot = fs.mkdtempSync(path.join(fs.realpathSync(os.tmpdir()), 'aegis-browser-station-'));
const python = process.env.AEGIS_TEST_PYTHON || (process.platform === 'win32' ? 'python' : 'python3');
const child = spawn(python, ['-I', '-B', 'cli/launch.py', '--no-browser', '--port', '8130', '--data-root', dataRoot], {
  cwd: path.resolve(__dirname, '../..'), stdio: 'inherit',
});
child.once('error', error => { console.error(error.message); process.exitCode = 1; });
child.once('exit', (code, signal) => { process.exitCode = code ?? (signal ? 1 : 0); });
for (const signal of ['SIGINT', 'SIGTERM']) {
  process.once(signal, () => { if (child.exitCode === null) child.kill(signal); });
}
