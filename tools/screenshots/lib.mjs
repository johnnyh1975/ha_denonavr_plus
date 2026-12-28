// What take.mjs needs to run Home Assistant with the simulated receiver.
import {spawn} from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

export const URL_ = 'http://localhost:8123';
export const RECEIVER = '127.0.0.10';
export const sleep = (ms) => new Promise((done) => setTimeout(done, ms));

export async function until(what, check, seconds = 90) {
  for (const end = Date.now() + seconds * 1000; Date.now() < end; await sleep(400)) {
    try {
      const found = await check();
      if (found) return found;
    } catch {
      // Not there yet.
    }
  }
  throw new Error(`waited ${seconds} s for ${what}`);
}

/** A new, empty configuration with the integration and the example home in it. */
export function makeConfig(dir, root) {
  fs.rmSync(dir, {recursive: true, force: true});
  fs.mkdirSync(path.join(dir, 'custom_components'), {recursive: true});
  fs.mkdirSync(path.join(dir, 'blueprints/automation'), {recursive: true});
  const link = (from, to) => fs.symlinkSync(path.join(root, from), path.join(dir, to));
  link('custom_components/denonavr_plus', 'custom_components/denonavr_plus');
  fs.cpSync(path.join(root, 'tools/screenshots/example_home'), path.join(dir, 'custom_components/example_home'), {recursive: true});
  // A copy, because Home Assistant looks for blueprints in real folders only.
  fs.cpSync(path.join(root, 'blueprints/automation/denonavr_plus'), path.join(dir, 'blueprints/automation/denonavr_plus'), {recursive: true});
  // The sentences for Assist, as the documentation gives them.
  const voice = fs.readFileSync(path.join(root, 'docs/VOICE.md'), 'utf8');
  fs.mkdirSync(path.join(dir, 'custom_sentences/en'), {recursive: true});
  fs.writeFileSync(path.join(dir, 'custom_sentences/en/denonavr_plus.yaml'), voice.match(/```yaml\n(language: "en"\n[^]*?)```/)[1]);
  fs.mkdirSync(path.join(dir, 'www'));
  fs.copyFileSync(path.join(root, 'examples/denonavr-example-card.js'), path.join(dir, 'www/denonavr-example-card.js'));
  fs.copyFileSync(path.join(root, 'tools/screenshots/configuration.yaml'), path.join(dir, 'configuration.yaml'));
  fs.copyFileSync(path.join(root, 'tools/screenshots/automations.yaml'), path.join(dir, 'automations.yaml'));
}

export class Process {
  constructor(command, args, log, options = {}) {
    const out = fs.openSync(log, 'a');
    this.child = spawn(command, args, {stdio: ['ignore', out, out], ...options});
    this.ended = new Promise((done) => this.child.once('exit', done));
  }

  async stop() {
    this.child.kill('SIGTERM');
    await this.ended;
  }
}

/** The REST and WebSocket API of the running instance. */
export class Api {
  async post(where, data, form = false) {
    const response = await fetch(URL_ + where, {
      method: 'POST',
      headers: {
        ...(this.token && {Authorization: `Bearer ${this.token.access_token}`}),
        'Content-Type': form ? 'application/x-www-form-urlencoded' : 'application/json',
      },
      body: form ? new URLSearchParams(data) : JSON.stringify(data),
    });
    const text = await response.text();
    if (!response.ok) throw new Error(`${where}: ${response.status} ${text.slice(0, 300)}`);
    return text ? JSON.parse(text) : null;
  }

  /** The first user of a new instance; the password is only for this throwaway one. */
  async onboard() {
    const client = `${URL_}/`;
    const user = await until('Home Assistant', () => this.post('/api/onboarding/users', {
      client_id: client, name: 'Alex', username: 'alex', password: 'example-only', language: 'en',
    }), 180);
    this.token = await this.post('/auth/token', {
      client_id: client, grant_type: 'authorization_code', code: user.auth_code,
    }, true);
    for (const step of ['core_config', 'analytics']) await this.post(`/api/onboarding/${step}`, {});
    await this.post('/api/onboarding/integration', {client_id: client, redirect_uri: client});
  }

  async connect() {
    this.socket = new WebSocket(`${URL_.replace('http', 'ws')}/api/websocket`);
    this.waiting = new Map();
    this.next = 1;
    await new Promise((done, fail) => {
      this.socket.onmessage = (event) => {
        const message = JSON.parse(event.data);
        if (message.type === 'auth_required') {
          this.socket.send(JSON.stringify({type: 'auth', access_token: this.token.access_token}));
        } else if (message.type === 'auth_ok') {
          done();
        } else if (this.waiting.has(message.id) && message.type === 'result') {
          const [ok, bad] = this.waiting.get(message.id);
          this.waiting.delete(message.id);
          if (message.success) ok(message.result);
          else bad(new Error(JSON.stringify(message.error)));
        }
      };
      this.socket.onerror = fail;
    });
  }

  ws(type, data = {}) {
    const id = this.next++;
    this.socket.send(JSON.stringify({id, type, ...data}));
    return new Promise((ok, bad) => {
      this.waiting.set(id, [ok, bad]);
      setTimeout(() => bad(new Error(`${type}: no answer`)), 60000).unref();
    });
  }

  call(domain, service, entity_id, service_data = {}) {
    return this.ws('call_service', {domain, service, service_data, target: {entity_id}});
  }

  async state(entity_id) {
    return (await this.ws('get_states')).find((state) => state.entity_id === entity_id);
  }

  async entry(domain = 'denonavr_plus') {
    return (await this.ws('config_entries/get', {domain}))[0];
  }

  async remove(entry_id) {
    const response = await fetch(`${URL_}/api/config/config_entries/entry/${entry_id}`, {
      method: 'DELETE', headers: {Authorization: `Bearer ${this.token.access_token}`},
    });
    if (!response.ok) throw new Error(`removing ${entry_id}: ${response.status}`);
  }

  /** Run through the options flow: menu steps as strings, forms as objects. */
  async options(...steps) {
    const flow = '/api/config/config_entries/options/flow';
    let step = await this.post(flow, {handler: (await this.entry()).entry_id});
    for (const next of steps) {
      step = await this.post(`${flow}/${step.flow_id}`, typeof next === 'string' ? {next_step_id: next} : next);
      if (step.errors && Object.keys(step.errors).length) throw new Error(JSON.stringify(step.errors));
    }
    return step;
  }
}
