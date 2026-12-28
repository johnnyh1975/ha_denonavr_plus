// The browser side of take.mjs: pages, dialogs, and pictures cut to size.
import {createRequire} from 'node:module';
import {execSync} from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import {RECEIVER, URL_, sleep, until} from './lib.mjs';

function playwright() {
  try {
    return createRequire(import.meta.url)('playwright');
  } catch {
    // Installed globally.
    return createRequire(`${execSync('npm root -g').toString().trim()}/`)('playwright');
  }
}

const SCALE = 1.5;

export class Browser {
  constructor(api, out) {
    this.api = api;
    this.out = out;
  }

  async start() {
    this.browser = await playwright().chromium.launch();
    this.context = await this.browser.newContext({
      viewport: {width: 1280, height: 900}, deviceScaleFactor: SCALE, reducedMotion: 'reduce',
      timezoneId: 'Europe/Berlin', locale: 'en-US',
    });
    await this.context.addInitScript(([token, url]) => {
      localStorage.setItem('hassTokens', JSON.stringify({
        ...token, hassUrl: url, clientId: `${url}/`, expires: Date.now() + 1.7e6,
      }));
    }, [this.api.token, URL_]);
    this.page = await this.context.newPage();
    this.page.setDefaultTimeout(8000);
    // A second page that only cuts pictures.
    this.cutter = await this.browser.newPage();
  }

  async open(where, width = 1280, height = 900) {
    await this.page.setViewportSize({width, height});
    await this.page.goto(URL_ + where);
    await this.page.waitForLoadState('networkidle').catch(() => {});
    await sleep(1500);
  }

  text(words, exact = true) {
    return this.page.getByText(words, {exact}).last();
  }

  async click(words, exact = true) {
    await this.text(words, exact).click();
    await sleep(900);
  }

  /** A field of a form, by the start of its label. */
  field(label) {
    return this.page.getByLabel(label).last();
  }

  /** The open dialog, as a picture with its own round corners and nothing behind it. */
  async dialog(name) {
    await sleep(700);
    await this.settle();
    const box = await this.page.evaluate(() => {
      let found = null;
      const walk = (root) => {
        for (const element of root.querySelectorAll('*')) {
          if (element.localName === 'dialog' && element.getBoundingClientRect().height > 40) found = element;
          if (element.shadowRoot) walk(element.shadowRoot);
        }
      };
      walk(document);
      if (!found) return null;
      const {x, y, width, height} = found.getBoundingClientRect();
      return {x, y, width, height, radius: parseFloat(getComputedStyle(found).borderTopLeftRadius) || 0};
    });
    if (!box) throw new Error(`${name}: no dialog is open`);
    await this.save(name, box, box.radius);
  }

  /** Part of the page: a rectangle, or a locator with some space around it. */
  async part(name, target, space = 0, radius = 0) {
    const box = target.boundingBox ? await target.boundingBox() : target;
    await this.settle();
    await this.save(name, {
      x: box.x - space, y: box.y - space, width: box.width + 2 * space, height: box.height + 2 * space,
    }, radius);
  }

  /** No focus ring, no caret, no tooltip, no toast. */
  async settle() {
    await this.page.mouse.move(1, 1);
    await this.page.evaluate(() => {
      let element = document.activeElement;
      while (element?.shadowRoot?.activeElement) element = element.shadowRoot.activeElement;
      element?.blur();
    });
    await sleep(300);
  }

  async save(name, box, radius) {
    const picture = await this.page.screenshot({clip: box});
    const cut = await this.cutter.evaluate(async ([data, round]) => {
      const image = new Image();
      image.src = `data:image/png;base64,${data}`;
      await image.decode();
      const canvas = document.createElement('canvas');
      [canvas.width, canvas.height] = [image.width, image.height];
      const pen = canvas.getContext('2d');
      pen.beginPath();
      pen.roundRect(0, 0, image.width, image.height, round);
      pen.clip();
      pen.drawImage(image, 0, 0);
      // A thin edge, so that a white dialog shows on a white page.
      pen.lineWidth = 4;
      pen.strokeStyle = '#c4c7cc';
      pen.stroke();
      return canvas.toDataURL('image/png').split(',')[1];
    }, [picture.toString('base64'), radius * SCALE]);
    fs.writeFileSync(path.join(this.out, `${name}.png`), Buffer.from(cut, 'base64'));
    console.log(`  ${name}.png`);
  }
}

export {RECEIVER, sleep, until};
