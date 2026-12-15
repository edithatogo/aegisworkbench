const { defineConfig } = require('playwright/test');
module.exports = defineConfig({
  testDir: '.', fullyParallel: false, workers: 1, timeout: 90000,
  expect: {timeout:30000},
  use: {headless: true, baseURL: 'http://127.0.0.1:8130',
    channel: process.env.AEGIS_BROWSER_CHANNEL || undefined,
    launchOptions: {chromiumSandbox: true},
    trace: 'retain-on-failure', screenshot: 'only-on-failure'},
  webServer: {cwd: require('node:path').resolve(__dirname, '../..'), command: 'node tests/browser/launch_station.cjs',
    url: 'http://127.0.0.1:8130/__station/status', reuseExistingServer: false}
});
