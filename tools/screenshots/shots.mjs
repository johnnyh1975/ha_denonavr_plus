// Every picture of the documentation, in the order they build on each other.
import {spawnSync} from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import {RECEIVER, sleep, until} from './browser.mjs';

const PLAYER = 'media_player.avc_x3700h';
const ENTRY = '/config/integrations/integration/denonavr_plus';

async function choose(b, label, option) {
  await b.field(label).click();
  await sleep(500);
  await b.click(option);
}

async function configure(b, ...menu) {
  // Tall, so that every form shows in full.
  await b.open(ENTRY, 1280, 1700);
  await b.page.getByRole('button', {name: 'Configure'}).first().click();
  await sleep(1200);
  for (const item of menu) await b.click(item);
}

/** Home Assistant's own Python reads the YAML, so that Node needs no library for it. */
function fromYaml(text, python) {
  const run = spawnSync(python, ['-c', 'import json, sys, yaml; print(json.dumps(yaml.safe_load(sys.stdin)))'], {input: text});
  return JSON.parse(run.stdout);
}

/** From the list of integrations to the field for the address. */
async function add(b, shots = false) {
  await b.open('/config/integrations/dashboard');
  await b.click('Add integration');
  await sleep(1500);
  await b.page.keyboard.type('Denon AVR Plus');
  await sleep(1500);
  if (shots) {
    // Narrow, because this dialog takes the whole width.
    await b.page.setViewportSize({width: 600, height: 300});
    await b.dialog('setup-1-search');
    await b.page.setViewportSize({width: 1280, height: 900});
  }
  await b.click('Denon AVR Plus');
  await sleep(1500);
  if (shots) {
    await b.page.locator('input:visible').last().fill('192.0.2.10');
    await b.dialog('setup-2-address');
  }
  await b.page.locator('input:visible').last().fill(RECEIVER);
  await b.click('Submit');
}

/** Adding the receiver, on an instance without it. */
export async function setup(b, api) {
  await until('the start', async () => (await api.ws('get_config')).state === 'RUNNING');
  await add(b, true);
  await b.page.getByText(/finish/i).last().waitFor({timeout: 90000});
  await sleep(1500);
  await b.page.setViewportSize({width: 1280, height: 760});
  await b.dialog('setup-4-done');
}

/** The home as the other pictures show it: rooms, links, activities, dashboards. */
export async function home(b, api) {
  for (const [source, player] of [['DVD', 'media_player.apple_tv'], ['NET', 'media_player.music_player']]) {
    await api.options('playback', 'playback_link', {input: source}, {
      player, follow: false, power: false, ...(source !== 'NET' && {full_volume: false}),
    });
    await sleep(6000);
  }
  for (const [name, source, volume_db] of [['Film', 'DVD', -30], ['Music', 'NET', -40], ['TV', 'TV', -35]]) {
    const form = await api.options('activities');
    const start = form.type === 'menu' ? ['activities', 'activity_new'] : ['activities'];
    await api.options(...start, {name, zone: 'main'}, {source, volume_db, clarity: 'keep', wake_player: false});
    await sleep(6000);
  }
  await until('the activities', () => api.state('select.avc_x3700h_activity'));
  // Last, because a device's room becomes part of the ids of entities added later.
  const areas = await api.ws('config/area_registry/list');
  const devices = await api.ws('config/device_registry/list');
  for (const [device, room] of [['AVC-X3700H', 'Living Room'], ['AVC-X3700H Zone 2', 'Kitchen']]) {
    await api.ws('config/device_registry/update', {
      device_id: devices.find((item) => item.name === device).id,
      area_id: areas.find((area) => area.name === room).area_id,
    });
  }
  // The integration loads once more for these changes.
  await sleep(8000);
}

/** The options menu and its forms, filled in as somebody would. */
export async function options(b) {
  await configure(b);
  await b.dialog('options-menu');
  for (const [entry, name] of [
    ['Volume', 'volume'], ['Fade and turn off', 'turn-off'], ['Quiet mode', 'quiet'],
    ['Zones and power', 'zones'], ['Entities', 'entities'], ['Connection', 'connection'],
  ]) {
    await configure(b, entry);
    await b.dialog(`options-${name}`);
  }
  await configure(b, 'Playback');
  await b.dialog('options-playback');
  await b.click('Link a player to an input');
  await b.click('Submit');
  await b.dialog('options-linked-player');
  await configure(b, 'Activities', 'Change or delete an activity', 'Submit', 'Submit');
  await b.dialog('options-activity');
}

/** The integration's and the devices' pages. */
export async function pages(b, api) {
  await api.call('select', 'select_option', 'select.avc_x3700h_activity', {option: 'Film'});
  await sleep(2500);
  const MUSIC = ['select.avc_x3700h_music_plays_in', 'switch.avc_x3700h_music'];
  await api.call('select', 'select_option', MUSIC[0], {option: 'zone2'});
  await api.call('switch', 'turn_on', MUSIC[1]);
  const devices = await api.ws('config/device_registry/list');
  const device = async (name, width, height) => {
    await b.open(`/config/devices/device/${devices.find((item) => item.name === name).id}`, width, height);
    await sleep(1500);
  };
  await b.open(ENTRY, 1280, 820);
  await b.part('integration-entry', {x: 0, y: 0, width: 1280, height: 820});
  await device('AVC-X3700H', 1280, 900);
  await b.part('device-page', {x: 256, y: 0, width: 1024, height: 560});
  // Down to the volume of the music; the rest of the card is not what the picture is about.
  const controls = b.page.locator('ha-device-entities-card').first();
  const card = await controls.boundingBox();
  const last = await controls.getByText('Music volume', {exact: true}).first().boundingBox();
  await b.part('music-plays-in', {...card, height: last.y + 34 - card.y});
  await device('AVC-X3700H Zone 2', 960, 900);
  await b.part('zone-in-its-room', {x: 0, y: 56, width: 960, height: 420});
  await device('AVC-X3700H Audio', 1280, 1500);
  await b.part('audio-settings', b.page.locator('ha-device-entities-card').first(), 8);
  await api.call('switch', 'turn_off', MUSIC[1]);
  await api.call('select', 'select_option', MUSIC[0], {option: 'main'});
}

const player = (entity, features) => ({
  type: 'tile', entity, name: 'Receiver', features_position: 'bottom', grid_options: {columns: 'full'},
  features: features.map((type) => ({type: `media-player-${type}`})),
});
const buttons = (entity, name) => ({
  type: 'tile', entity, name, features_position: 'bottom', grid_options: {columns: 'full'},
  features: [{type: 'select-options', style: 'buttons'}],
});

/** Dashboards: examples/dashboard.yaml, the cards to copy in docs/CARDS.md and
 * docs/AUTOMATIONS.md, and the two single cards. */
export async function dashboards(b, api, root, python) {
  const example = fs.readFileSync(path.join(root, 'examples/dashboard.yaml'), 'utf8').replaceAll('avr_x2600h', 'avc_x3700h');
  const heading = {type: 'heading', heading: 'Living room'};
  const activities = [heading, buttons('select.avc_x3700h_activity', 'Activity'), player(PLAYER, ['volume-slider', 'source', 'sound-mode'])];
  const one = [heading, {type: 'media-control', entity: PLAYER}, player(PLAYER, ['volume-slider', 'source', 'sound-mode'])];
  const section = (cards) => ({title: 'Receiver', type: 'sections', max_columns: 1, sections: [{type: 'grid', cards}]});
  // From the page itself, so that the picture shows what is to be copied.
  const copied = (page, start) => {
    const blocks = fs.readFileSync(path.join(root, page), 'utf8').matchAll(/```yaml\n(.*?)```/gs);
    const [, text] = blocks.find(([, block]) => block.startsWith(start));
    return {...fromYaml(text.replaceAll('avr_x2600h', 'avc_x3700h'), python), grid_options: {columns: 'full'}};
  };
  const card = copied('docs/CARDS.md', '');
  const bass = copied('docs/AUTOMATIONS.md', 'type: vertical-stack');
  const views = [
    {...section(activities), path: 'activities'}, {...section(one), path: 'one'}, {...section([heading, card]), path: 'card'},
    {...section([heading, {type: 'custom:denonavr-example-card', entity: PLAYER, grid_options: {columns: 'full'}}]), path: 'custom'},
    {...section([bass]), path: 'bass'},
  ];
  await api.ws('lovelace/resources/create', {res_type: 'module', url: '/local/denonavr-example-card.js'});
  await api.ws('lovelace/dashboards/create', {url_path: 'example-cards', title: 'Cards', mode: 'storage', show_in_sidebar: false});
  await api.ws('lovelace/config/save', {url_path: 'example-cards', config: {views}});
  await api.ws('lovelace/dashboards/create', {
    url_path: 'example-receiver', title: 'Receiver', icon: 'mdi:audio-video', mode: 'storage',
  });
  await api.ws('lovelace/config/save', {url_path: 'example-receiver', config: {views: [fromYaml(example, python)]}});

  await api.call('select', 'select_option', 'select.avc_x3700h_activity', {option: 'Film'});
  await api.call('number', 'set_value', 'number.avc_x3700h_audio_subwoofer_level', {value: 3});
  await sleep(2500);
  await b.open('/example-cards/bass', 520, 600);
  await b.part('volume-subwoofer', b.page.locator('hui-sections-view hui-grid-section').first(), 12);
  await b.open('/example-cards/activities', 520, 700);
  await b.part('activity-buttons', b.page.locator('hui-sections-view hui-grid-section').first(), 12);

  await b.open('/example-cards/card', 520, 900);
  await b.part('card-example', b.page.locator('hui-sections-view hui-grid-section').first(), 12);
  await b.open('/example-cards/custom', 520, 900);
  await b.part('custom-card-example', b.page.locator('hui-sections-view hui-grid-section').first(), 12);

  await b.open('/example-cards/one', 520, 800);
  await b.part('one-player', b.page.locator('hui-sections-view hui-grid-section').first(), 12);
  await api.call('media_player', 'select_source', `${PLAYER}_zone_2`, {source: 'Network'});
  await sleep(3000);
  await b.open('/example-receiver/receiver', 1280, 850);
  // Without the sidebar: the picture opens the README.
  await b.part('dashboard', {x: 256, y: 0, width: 1024, height: 840});
  await api.call('media_player', 'turn_off', `${PLAYER}_zone_2`);
}

/** The dialog of an entity. */
async function moreInfo(b, entity) {
  await b.open('/lovelace', 1280, 1100);
  await b.page.evaluate((entityId) => {
    document.querySelector('home-assistant').dispatchEvent(
      new CustomEvent('hass-more-info', {detail: {entityId}, bubbles: true, composed: true}),
    );
  }, entity);
  await sleep(2500);
}

export async function players(b, api) {
  const show = async (source, name) => {
    await api.call('media_player', 'select_source', PLAYER, {source});
    await sleep(2500);
    // From the start of the title again.
    await api.call('media_player', 'media_play', ['media_player.apple_tv', 'media_player.music_player']);
    await moreInfo(b, PLAYER);
    await b.dialog(name);
  };
  await show('Apple TV', 'more-info-linked');
  await show('Blu-ray', 'more-info-player');
  await show('Network', 'more-info-music-assistant');
}

/** Why no sound?, Assist, and the blueprint. */
export async function helpers(b, api) {
  await api.call('media_player', 'volume_mute', PLAYER, {is_volume_muted: true});
  await sleep(1500);
  await api.call('button', 'press', 'button.avc_x3700h_why_no_sound');
  await sleep(4000);
  await b.open('/lovelace', 1280, 900);
  await b.page.locator('#sidebar-notifications').click();
  await sleep(1000);
  await b.part('why-no-sound', b.page.locator('persistent-notification-item').first(), 0, 12);

  await api.call('media_player', 'select_source', PLAYER, {source: 'Apple TV'});
  await sleep(2500);
  await b.open('/lovelace?conversation=1', 1280, 560);
  await b.page.locator('ha-voice-command-dialog input').last().fill('What is playing on the receiver');
  await b.page.keyboard.press('Enter');
  await sleep(3000);
  await b.dialog('assist-what-is-playing');

  await b.open('/config/blueprint/dashboard', 1280, 1400);
  await b.page.getByText(/wake up with the radio/).first().click();
  await sleep(2500);
  await b.page.getByText('Select an entity', {exact: false}).first().click();
  await sleep(800);
  await b.page.getByText('AVC-X3700H', {exact: true}).last().click();
  await sleep(800);
  await b.part('wake-up-blueprint', {x: 256, y: 0, width: 1024, height: 900});
}

/** The receiver test; the audible part is skipped. */
export async function test(b) {
  await configure(b, 'Test the receiver');
  await b.page.setViewportSize({width: 1280, height: 900});
  await b.dialog('test-1-start');
  await b.click('Start');
  await b.text('Step 2 of 3').waitFor({timeout: 240000});
  await sleep(20000);
  await b.dialog('test-3-quiet');
  await b.text('Skip').waitFor({timeout: 480000});
  await b.dialog('test-4-ask');
  await b.click('Skip');
  await b.text('Submit').waitFor({timeout: 60000});
  await b.dialog('test-5-done');
  await b.click('Submit');
}

/** Moving from a built-in integration; the receiver's own entry goes first. */
export async function move(b, api) {
  const remove = async (domain) => {
    const {entry_id} = await api.entry(domain);
    await api.remove(entry_id);
    await sleep(1500);
  };
  await remove('denonavr_plus');
  await api.ws('call_service', {domain: 'example_home', service: 'add_old', service_data: {domain: 'heos', host: RECEIVER}});
  await add(b);
  await b.text('Take over', false).waitFor({timeout: 90000});
  await b.dialog('move-heos-offer');
  // Closing it ends the setup; otherwise the next one is refused.
  await b.page.getByRole('button', {name: 'Close'}).last().click();
  await sleep(1500);
  await remove('heos');

  await api.ws('call_service', {domain: 'example_home', service: 'add_old', service_data: {domain: 'denonavr', host: RECEIVER}});
  await add(b);
  await b.text('Take over', false).waitFor({timeout: 90000});
  await b.dialog('move-1-offer');
  await b.page.getByText('Take over', {exact: true}).last().click();
  await b.page.getByText(/finish/i).last().waitFor({timeout: 90000});
  await b.click('Finish');
  await until('the repair', async () => (await api.ws('repairs/list_issues')).issues.some((issue) => issue.translation_key === 'move_check'));
  await b.open('/config/repairs', 1280, 900);
  // The row takes the click, not its words.
  await b.text('Automations', false).click({force: true});
  await sleep(1500);
  await b.dialog('move-3-check');
  await configure(b, 'Undo the move');
  await b.dialog('move-5-undo');
}
