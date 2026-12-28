#!/usr/bin/env node
// Takes the screenshots of the documentation, so that they can be renewed for
// every version instead of being made by hand.
//
//   node tools/screenshots/take.mjs --python <python of a Home Assistant> [--out <folder>] [step ...]
//
// It starts a throwaway Home Assistant with the integration of this checkout,
// the simulated receiver (tools/simulate_receiver.py), and an example home of
// made-up players, clicks through them, and writes the pictures to
// docs/images/guide. Look at each one before you commit it.
//
// Needed: Node 22, Playwright with Chromium, root for port 23 (Linux), and a
// Python with homeassistant and home-assistant-frontend, for example
//   uv venv --python 3.14 /tmp/ha
//   uv pip install --python /tmp/ha/bin/python homeassistant home-assistant-frontend \
//     hassil home-assistant-intents
// The port 8123 has to be free. All steps take about 15 minutes, of which the
// receiver test alone takes six. `setup` and `home` always run, because the
// others build on them; `move` removes the receiver again, so it goes last.
//
// Two pictures stay by hand, because the simulator has no setup interface:
// power-on-level.png and video-sensors.png.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {parseArgs} from 'node:util';
import {Browser} from './browser.mjs';
import {Api, Process, RECEIVER, makeConfig} from './lib.mjs';
import * as shots from './shots.mjs';

const ALWAYS = ['setup', 'home'];
const STEPS = ['options', 'pages', 'dashboards', 'players', 'helpers', 'test', 'move'];
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');

const {values, positionals} = parseArgs({
  allowPositionals: true,
  options: {python: {type: 'string', default: 'python3'}, out: {type: 'string'}},
});
const unknown = positionals.filter((step) => !STEPS.includes(step));
if (unknown.length) throw new Error(`no step ${unknown.join(', ')}; there are ${STEPS.join(', ')}`);
const steps = STEPS.filter((step) => !positionals.length || positionals.includes(step));
const out = path.resolve(values.out ?? path.join(root, 'docs/images/guide'));
fs.mkdirSync(out, {recursive: true});

const work = fs.mkdtempSync(path.join(os.tmpdir(), 'denonavr-screenshots-'));
const config = path.join(work, 'config');
makeConfig(config, root);
// This recording has names for all inputs, quick selects, and zones.
const check = path.join(root, 'tests/fixtures/capability_check/AVC-X4700H-3.139.175.json');
const running = [
  new Process(values.python, [path.join(root, 'tools/simulate_receiver.py'), '--host', RECEIVER, '--check', check], path.join(work, 'receiver.log')),
  new Process(values.python, ['-m', 'homeassistant', '-c', config], path.join(work, 'home-assistant.log'), {
    // Not in the checkout, whose custom_components would hide the one in `config`.
    cwd: config,
    env: {...process.env, PYTHONDONTWRITEBYTECODE: '1'},
  }),
];
const api = new Api();
let browser;
try {
  await api.onboard();
  await api.connect();
  browser = new Browser(api, out);
  await browser.start();
  for (const step of [...ALWAYS, ...steps]) {
    console.log(step);
    await shots[step](browser, api, root, values.python);
  }
  fs.rmSync(work, {recursive: true, force: true});
} catch (error) {
  await browser?.page.screenshot({path: path.join(work, 'failed.png')}).catch(() => {});
  console.error(`${error.stack}\nLogs, and the page as it was: ${work}`);
  process.exitCode = 1;
} finally {
  await browser?.browser.close();
  for (const one of running.reverse()) await one.stop();
}
process.exit();
