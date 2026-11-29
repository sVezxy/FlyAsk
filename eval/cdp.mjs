// Minimal headless-Chrome driver over the DevTools protocol (no npm deps), for eval/test_frontend_*.mjs.
import { spawn } from 'node:child_process';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

export const BASE = process.env.BASE || 'http://127.0.0.1:8000';
const CHROME = process.env.CHROME || 'google-chrome';

export class Page {
  constructor(ws, errors) {
    this.ws = ws; this.id = 0; this.wait = new Map();
    ws.onmessage = ({ data }) => {
      const m = JSON.parse(data);
      if (m.id && this.wait.has(m.id)) { this.wait.get(m.id)(m); this.wait.delete(m.id); }
      if (m.method === 'Runtime.exceptionThrown') errors.push(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text);
      if (m.method === 'Runtime.consoleAPICalled' && m.params.type === 'error') errors.push(m.params.args.map((a) => a.value ?? a.description).join(' '));
      if (m.method === 'Log.entryAdded' && m.params.entry.level === 'error' && !/favicon/.test(m.params.entry.url || '')) {
        errors.push(`${m.params.entry.text} ${m.params.entry.url || ''}`);
      }
    };
  }
  send(method, params = {}) {
    const id = ++this.id;
    this.ws.send(JSON.stringify({ id, method, params }));
    return new Promise((res) => this.wait.set(id, res));
  }
  async eval(expr) {
    const r = await this.send('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true });
    if (r.result.exceptionDetails) throw new Error(`${expr}: ${r.result.exceptionDetails.exception?.description}`);
    return r.result.result.value;
  }
  async until(expr, ms = 15000) {
    const end = Date.now() + ms;
    while (Date.now() < end) {
      if (await this.eval(expr).catch(() => false)) return;
      await new Promise((r) => setTimeout(r, 150));
    }
    throw new Error(`timeout: ${expr}`);
  }
  async open(path) {
    await this.send('Page.navigate', { url: BASE + path });
    await this.until('document.readyState === "complete"');
  }
  /** Run `source` in every page before its own scripts (e.g. to fake a browser API). Returns an id. */
  async addInitScript(source) {
    return (await this.send('Page.addScriptToEvaluateOnNewDocument', { source })).result.identifier;
  }
  removeInitScript(identifier) {
    return this.send('Page.removeScriptToEvaluateOnNewDocument', { identifier });
  }
}

/** Start a fresh headless Chrome (own profile) and open one tab. */
export async function launch(port) {
  const profile = mkdtempSync(join(tmpdir(), 'flyask-chrome-'));
  const chrome = spawn(CHROME, ['--headless=new', `--remote-debugging-port=${port}`, `--user-data-dir=${profile}`,
    '--no-first-run', '--no-default-browser-check', '--disable-gpu', 'about:blank'], { stdio: 'ignore' });
  let target;
  for (let i = 0; i < 50 && !target; i++) {
    await new Promise((r) => setTimeout(r, 200));
    target = await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: 'PUT' }).then((r) => r.json()).catch(() => null);
  }
  if (!target) throw new Error(`Chrome did not start (${CHROME})`);
  const ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((r) => { ws.onopen = r; });
  const errors = [];
  const page = new Page(ws, errors);
  await page.send('Runtime.enable');
  await page.send('Log.enable');
  await page.send('Page.enable');
  const close = () => {
    chrome.kill();
    try { rmSync(profile, { recursive: true, force: true }); } catch { /* chrome may still hold files */ }
  };
  return { page, errors, close };
}
