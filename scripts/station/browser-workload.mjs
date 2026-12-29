// Run on a signed-in workstation with MO_REMOTE_CHROMIUM.
// Reports tab visibility and two animation frames, not physical scanout or KWin latency.
import {accessSync, constants, readFileSync, mkdtempSync, writeFileSync, rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';
import {spawn} from 'node:child_process';
import assert from 'node:assert/strict';

// Use the browser's own private pipe. Playwright would force both pages to report focus.
const executable = process.env.MO_REMOTE_CHROMIUM;
assert.ok(executable?.startsWith('/'), 'Set MO_REMOTE_CHROMIUM to the absolute Chromium path');
accessSync(executable, constants.X_OK);
const dir = mkdtempSync(join(tmpdir(), 'moos-browser-'));
const profile = join(dir, 'profile');
const browser = spawn(executable, [
  '--user-data-dir=' + profile, '--ozone-platform=wayland', '--no-first-run',
  '--disable-background-networking', '--disable-sync', '--no-default-browser-check',
  '--remote-debugging-pipe', 'about:blank'
], {stdio: ['ignore', 'ignore', 'ignore', 'pipe', 'pipe']});
let id = 0;
const pending = new Map();
let buffer = '';
browser.stdio[4].setEncoding('utf8').on('data', chunk => {
  const messages = (buffer + chunk).split('\0');
  buffer = messages.pop();
  for (const raw of messages) {
    const message = JSON.parse(raw);
    pending.get(message.id)?.(message);
  }
});
function send(method, params = {}, sessionId) {
  return new Promise((resolve, reject) => {
    const key = ++id;
    const timer = setTimeout(() => reject(new Error('Timeout ' + method)), 8000);
    pending.set(key, message => {
      clearTimeout(timer);
      pending.delete(key);
      if (message.error) reject(new Error(message.error.message));
      else resolve(message.result);
    });
    browser.stdio[3].write(JSON.stringify({id: key, method, params, sessionId}) + '\0');
  });
}
async function tab(url) {
  const {targetId} = await send('Target.createTarget', {url});
  const {sessionId} = await send('Target.attachToTarget', {targetId, flatten: true});
  async function evaluate(fn) {
    const data = await send('Runtime.evaluate', {expression: '(' + fn + ')()',
      awaitPromise: true, returnByValue: true}, sessionId);
    assert.ok(!data.exceptionDetails);
    return data.result.value;
  }
  return {evaluate, bringToFront: () => send('Target.activateTarget', {targetId}),
    async goto(url) {
      const result = await send('Page.navigate', {url}, sessionId);
      assert.ok(!result.errorText);
      const deadline = performance.now() + 4000;
      while (performance.now() < deadline) {
        try {
          if (await evaluate(() => document.readyState === 'complete' && location.href) === url) return;
        } catch (error) {
          if (!/context/i.test(error.message)) throw error;
        }
        await new Promise(resolve => setTimeout(resolve, 5));
      }
      throw new Error('Navigation incomplete');
    }};
}
const samples = 30;
const kinds = ['cpu', 'memory', 'io'];
const pressure = () => kinds.map(k => Number(readFileSync('/proc/pressure/' + k, 'utf8')
  .match(/^some .*total=(\d+)/m)[1]));
const round = value => Math.round(value * 100) / 100;
function summary(values) {
  assert.equal(values.length, samples);
  const sorted = [...values].sort((a, b) => a - b);
  const middle = Math.floor(samples / 2);
  return {median: round((sorted[middle - 1] + sorted[middle]) / 2),
    p95: sorted[Math.ceil(samples * 0.95) - 1]};
}
async function timed(page, action) {
  const start = performance.now();
  await action();
  await page.evaluate(() => new Promise(resolve =>
    requestAnimationFrame(() => requestAnimationFrame(() => resolve()))));
  assert.ok(await page.evaluate(() => document.visibilityState === 'visible' && document.hasFocus()));
  return round(performance.now() - start);
}
async function measure(tabs, files) {
  const ms = {open: [], find: [], switchTab: []};
  const before = pressure();
  const start = performance.now();
  for (let i = 0; i < samples; i++) {
    const current = tabs[i % 2];
    const url = pathToFileURL(files[Math.floor(i / 2) % 2]).href;
    ms.open.push(await timed(current, () => current.goto(url)));
    ms.find.push(await timed(current, async () => {
      assert.equal(await current.evaluate(() => window.find('نهاية القياس')), true);
    }));
    const next = tabs[1 - i % 2];
    ms.switchTab.push(await timed(next, () => next.bringToFront()));
    assert.equal(await current.evaluate(() => document.hidden), true);
    assert.equal(await next.evaluate(() => document.hidden), false);
  }
  const elapsed = performance.now() - start;
  const after = pressure();
  return {ms: Object.fromEntries(Object.entries(ms).map(([k, v]) => [k, summary(v)])),
    psiSomePercent: Object.fromEntries(kinds.map((k, i) => [k, round((after[i] - before[i]) / (10 * elapsed))])),
    elapsedMs: round(elapsed), rawMs: ms};
}

const exited = new Promise(resolve => browser.once('close', resolve));
try {
  const files = [];
  for (const n of [1, 2]) {
    const file = join(dir, 'MoOS-' + n + '.html');
    writeFileSync(file, '<meta charset="utf-8"><title>MoOS ' + n + '</title><main dir="rtl">' +
      ('<p>اختبار فتح الملف والبحث • MoOS ' + n + '</p>').repeat(500) + 'نهاية القياس</main>');
    files.push(file);
  }
  const version = (await send('Browser.getVersion')).product;
  await new Promise(resolve => setTimeout(resolve, 1800));
  const initial = pathToFileURL(files[1]).href;
  const tabs = [await tab(initial), await tab(initial)];
  await new Promise(resolve => setTimeout(resolve, 800));
  await tabs[0].bringToFront();
  const baseline = await measure(tabs, files);
  // One low-priority worker with a hard lifetime limit, no disk writes.
  const worker = spawn('/usr/bin/timeout', ['65', '/usr/bin/nice', '-n', '15',
    process.execPath, '-e', 'while(true) Math.sqrt(Math.random())'], {stdio: 'ignore'});
  try {
    const loaded = await measure(tabs, [...files].reverse());
    assert.equal(worker.exitCode, null);
    assert.equal(worker.signalCode, null);
    console.log(JSON.stringify({version, samples, baseline, loaded}));
  } finally {
    if (worker.exitCode === null) worker.kill();
  }
} finally {
  if (browser.exitCode === null) await send('Browser.close').catch(() => browser.kill());
  await exited;
  rmSync(dir, {recursive: true, maxRetries: 3});
}
