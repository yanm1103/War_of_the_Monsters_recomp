// The mod kit's page (tools/modkit_web.py serves it): the paths and the mod on top, the panes, the tasks and the log.
// window.kit holds what the other parts of the page (and the tests driving it) use: api(), state, onState(), pick(), say(),
// dialog(), confirm(), run(), onTaskDone(). The lists are in disc.js and work.js.
import { initDisc, svg } from './disc.js';
import { initWork } from './work.js';
import { initSkins } from './skins.js';
import { initMonsters } from './monsters.js';
import { makeSplit } from './split.js';

const $ = id => document.getElementById(id);
const listeners = [];
const doneListeners = [];
const onceDone = [];
const kit = window.kit = {
  state: null,
  actions: {},   // newSkin(), newMonster(): set by skins.js and monsters.js (the welcome cards call them)
  async api(path, body) {   // GET when there is no body
    const r = await fetch('api/' + path, body === undefined ? {} : { method: 'POST', body: JSON.stringify(body) });
    return r.json();
  },
  onState(f) { listeners.push(f); if (kit.state) f(kit.state); },
  onTaskDone(f) { doneListeners.push(f); },   // after each task (the lists come again)
  nextDone() { return new Promise(r => onceDone.push(r)); },   // resolves when the running task ends
  setState(s) { kit.state = s; for (const f of listeners) f(s); },
  async pick(kind, title, initial, types) {   // the system's dialog -> a path (or a list for "files"), null when cancelled
    return (await kit.api('do/pick', { kind, title, initial, types })).path;
  },
  say(text, kind) { appendLog(text, kind); },
  // a dialog built by the caller: fill(box, close) puts its content in the box; close(value) ends it (Escape: null)
  modal(fill) {
    return new Promise(resolve => {
      const box = $('modalBox');
      box.innerHTML = '';
      box.onsubmit = e => e.preventDefault();
      const close = v => { $('modal').style.display = 'none'; document.removeEventListener('keydown', esc); resolve(v); };
      const esc = e => { if (e.key === 'Escape') close(null); };
      document.addEventListener('keydown', esc);
      $('modal').style.display = 'flex';
      fill(box, close);
    });
  },
  async confirm(title, text, okText) { return (await kit.dialog({ title, text, okText: okText || 'OK' })) !== null; },
  // a dialog in the page: fields [{key, label, value, hint, pick: {kind, title, types}}] (pick: a "..." button with the system's
  // dialog), ok(values) -> an error text to show (stays open) or nothing (closes);
  // resolves with the values, or null on Cancel / Escape
  dialog({ title, text, fields = [], okText = 'OK', ok, altText }) {   // altText: a third button, which resolves 'alt'
    return new Promise(resolve => {
      const box = $('modalBox');
      box.innerHTML = '';
      const h = document.createElement('h3');
      h.textContent = title;
      box.appendChild(h);
      if (text) { const p = document.createElement('p'); p.textContent = text; box.appendChild(p); }
      const inputs = {};
      for (const f of fields) {
        const l = document.createElement('label');
        l.textContent = f.label || '';
        l.style.display = 'block';
        const i = document.createElement('input');
        i.type = 'text';
        i.value = f.value || '';
        i.placeholder = f.hint || '';
        i.spellcheck = false;
        if (f.pick) {
          const row = document.createElement('div');
          row.className = 'field';
          const b = document.createElement('button');
          b.type = 'button';
          b.textContent = '…';
          b.onclick = async () => { const v = await kit.pick(f.pick.kind || 'file', f.pick.title || '', i.value, f.pick.types); if (v) i.value = v; };
          row.append(i, b);
          if (f.clear) {
            const c = document.createElement('button');
            c.type = 'button';
            c.textContent = 'Clear';
            c.onclick = () => { i.value = ''; };
            row.appendChild(c);
          }
          l.appendChild(row);
        } else l.appendChild(i);
        box.appendChild(l);
        inputs[f.key] = i;
      }
      const msg = document.createElement('div');
      msg.className = 'msg';
      box.appendChild(msg);
      const bs = document.createElement('div');
      bs.className = 'buttons';
      const cancel = document.createElement('button');
      cancel.type = 'button';
      cancel.textContent = 'Cancel';
      const okb = document.createElement('button');
      okb.type = 'submit';
      okb.className = 'primary';
      okb.textContent = okText;
      bs.append(cancel);
      if (altText) {
        const alt = document.createElement('button');
        alt.type = 'button';
        alt.textContent = altText;
        alt.onclick = () => close('alt');
        bs.appendChild(alt);
      }
      bs.appendChild(okb);
      box.appendChild(bs);
      const close = v => { $('modal').style.display = 'none'; document.removeEventListener('keydown', esc); resolve(v); };
      const esc = e => { if (e.key === 'Escape') close(null); };
      document.addEventListener('keydown', esc);
      cancel.onclick = () => close(null);
      box.onsubmit = async e => {
        e.preventDefault();
        const vals = Object.fromEntries(Object.entries(inputs).map(([k, i]) => [k, i.value]));
        okb.disabled = true;
        const err = ok ? await ok(vals) : null;
        okb.disabled = false;
        if (err) { msg.textContent = err; return; }
        close(vals);
      };
      $('modal').style.display = 'flex';
      const first = Object.values(inputs)[0] || okb;
      first.focus();
    });
  },
  async run(action, body) {   // a task: its lines come through the log
    const r = await kit.api('do/' + action, body || {});
    if (r.error) appendLog(r.error + '\n', 'err');
    else if (r.ok === false) appendLog('Still working on the previous task; try again when it finishes.\n', 'warn');
    return r;
  },
};

// ---------------------------------------------------------------- the game's pictures (modkit_web_art.py: read from the disc)
let artFor;
function loadArt(disc) {
  if (disc === artFor) return;
  artFor = disc;
  const t = Date.now();
  const logo = $('titleLogo');
  logo.classList.remove('ok');
  logo.onload = () => logo.classList.add('ok');
  logo.onerror = () => logo.classList.remove('ok');
  logo.src = 'api/art?name=title&t=' + t;
  const sky = $('sky');
  const urls = { sky: 'api/art?name=sky&t=' + t, trees: 'api/art?name=trees&t=' + t };
  Promise.all(Object.values(urls).map(u => new Promise(ok => { const i = new Image(); i.onload = () => ok(true); i.onerror = () => ok(false); i.src = u; })))
    .then(([a, b]) => {
      sky.style.setProperty('--sky', 'url("' + urls.sky + '")');
      sky.style.setProperty('--trees', 'url("' + urls.trees + '")');
      sky.classList.toggle('art', a && b);
    });
}

// ---------------------------------------------------------------- setup: the disc and the mods folder
let setupAuto = null;   // what the drawer opened by itself for (it opens once per problem)
function setupOpen(on) { $('setup').classList.toggle('open', on); }
function showSetup(s) {
  const msg = !s.disc_ok ? 'Pick your War of the Monsters disc: the .iso (NTSC-U, SCUS-97197) or the folder it was extracted to.'
            : !s.mods_ok ? 'Pick the mods folder: the "mods" folder next to the game.' : '';
  $('setupMsg').textContent = msg;
  $('setupBtn').classList.toggle('bad', !!msg);
  if (msg && setupAuto !== msg) { setupAuto = msg; setupOpen(true); }
  if (!msg) setupAuto = null;
}
$('setupBtn').onclick = () => setupOpen(!$('setup').classList.contains('open'));
$('setupClose').onclick = () => setupOpen(false);
document.addEventListener('mousedown', e => {
  if ($('setup').classList.contains('open') && !e.target.closest('#setup, #setupBtn, #modal') && !$('setupBtn').classList.contains('bad'))
    setupOpen(false);
});

// ---------------------------------------------------------------- setup: sounds (volume, play on click) and editors
// the volume and "play sounds on click" show in Setup and under a sound's preview: every copy follows the same setting
function showSound(s) {
  const v = Math.round((s.volume === undefined ? 1 : s.volume) * 100);
  for (const r of document.querySelectorAll('input.volume')) if (document.activeElement !== r) r.value = v;
  for (const n of document.querySelectorAll('.volnum')) n.textContent = v + '%';
  for (const c of document.querySelectorAll('input.autoplay')) c.checked = s.autoplay !== false;
  $('player').volume = v / 100;
}
document.addEventListener('input', e => {
  if (!e.target.matches('input.volume')) return;
  const v = parseInt(e.target.value, 10);
  for (const r of document.querySelectorAll('input.volume')) if (r !== e.target) r.value = v;
  for (const n of document.querySelectorAll('.volnum')) n.textContent = v + '%';
  $('player').volume = v / 100;
  if (kit.state) kit.state.volume = v / 100;
});
document.addEventListener('change', async e => {
  if (e.target.matches('input.volume')) kit.api('conf', { volume: parseInt(e.target.value, 10) / 100 });
  if (e.target.matches('input.autoplay')) {
    for (const c of document.querySelectorAll('input.autoplay')) c.checked = e.target.checked;
    if (kit.state) kit.state.autoplay = e.target.checked;
    kit.api('conf', { autoplay: e.target.checked });
  }
});
// the program per file type: textures and sounds always, plus any other type picked once with "Open with..."
const EDITOR_NAMES = { '.png': 'Textures (.png)', '.wav': 'Sounds (.wav)' };
let editorsFor = null;
function showEditors(s) {
  const eds = s.editors || {};
  const key = JSON.stringify(eds);
  if (key === editorsFor) return;
  editorsFor = key;
  const box = $('editors');
  box.innerHTML = '';
  const exts = ['.png', '.wav', ...Object.keys(eds).filter(e => e !== '.png' && e !== '.wav').sort()];
  for (const e of exts) {
    const l = document.createElement('label');
    l.textContent = EDITOR_NAMES[e] || e + ' files';
    const row = document.createElement('div');
    row.className = 'field';
    const i = document.createElement('input');
    i.spellcheck = false;
    i.value = eds[e] || '';
    i.placeholder = e === '.wav' ? 'play in the kit' : "the system's default";
    const save = async v => { kit.setState(Object.assign(kit.state, { editors: (await kit.api('do/editors', { set: { [e]: v } })).editors })); };
    i.onchange = () => save(i.value);
    const pick = document.createElement('button');
    pick.className = 'pick';
    pick.textContent = '…';
    pick.title = 'Pick the program for ' + e + ' files';
    pick.onclick = async () => { const v = await kit.pick('file', 'Program to open ' + e + ' files', i.value, [['Programs', ['*.exe']]]); if (v) save(v); };
    const clear = document.createElement('button');
    clear.className = 'pick';
    clear.textContent = 'Clear';
    clear.title = "Back to the system's default";
    clear.onclick = () => save('');
    row.append(i, pick, clear);
    box.append(l, row);
  }
}

// ---------------------------------------------------------------- paths and mod
function showState(s) {
  showSound(s);
  showEditors(s);
  for (const k of ['disc', 'mods', 'game_exe']) if (document.activeElement !== $(k)) $(k).value = s[k] || '';
  $('disc').classList.toggle('bad', !s.disc_ok);
  $('mods').classList.toggle('bad', !s.mods_ok);
  showSetup(s);
  if (s.disc_ok) loadArt(s.disc);
  const sel = $('mod');
  sel.innerHTML = '';
  const none = document.createElement('option');
  none.value = '';
  none.textContent = s.mod_list.length ? 'Pick a mod...' : 'No mods yet';
  sel.appendChild(none);
  for (const n of s.mod_list) {
    const o = document.createElement('option');
    o.value = o.textContent = n;
    sel.appendChild(o);
  }
  sel.value = s.mod || '';
  for (const b of document.querySelectorAll('.needmod')) b.classList.toggle('nomod', !s.mod);
  busy(s.busy);
}
kit.onState(showState);
async function setConf(d) { kit.setState(await kit.api('conf', d)); }
for (const k of ['disc', 'mods']) $(k).addEventListener('change', () => setConf({ [k]: $(k).value.trim() }));
$('mod').addEventListener('change', () => setConf({ mod: $('mod').value }));
// the logo (and the title beside it) goes back to the start screen: the mod list on the left, New mod on the right
document.querySelector('header .brand').addEventListener('click', () => { if (kit.state && kit.state.mod) setConf({ mod: '' }); });
// ---------------------------------------------------------------- PLAY: the game from its menu, or (the arrow) straight into a fight
async function setGameExe(p, go) {   // the game's executable (Setup or the first PLAY): kept in the kit's config
  const r = await kit.api('do/play', { exe: p, go: !!go });
  if (r.error) { appendLog(r.error + '\n', 'err'); return r; }
  kit.setState(await kit.api('state'));
  return r;
}
async function askGameExe() {   // PLAY with no game set: its path pasted or picked, then it opens
  const v = await kit.dialog({
    title: 'Where is the game?',
    text: 'Paste the path of the game\'s executable (wotm.exe, in the folder you unzipped the game to), or pick it with the button. ' +
      'It is kept: Setup changes it.',
    fields: [{ key: 'exe', label: 'Game executable', value: kit.state.game_exe || '', hint: 'C:\\Games\\WotM\\wotm.exe',
               pick: { kind: 'file', title: 'The game\'s executable (wotm.exe)', types: [['Game', ['*.exe', '*.bat', '*.ps1', '*']]] } }],
    okText: 'Save and play',
    ok: async v => { const r = await kit.api('do/play', { exe: v.exe, go: false }); return r.error || null; },
  });
  return v ? v.exe : null;
}
async function play(match) {
  let r = await kit.api('do/play', match ? { match } : {});
  if (r.need_exe) {
    if (!await askGameExe()) return;
    kit.setState(await kit.api('state'));
    r = await kit.api('do/play', match ? { match } : {});
  }
  if (r.error) appendLog(r.error + '\n', 'err');
}
$('play').onclick = () => play(null);
const pm = { choices: null };
function fillSelect(sel, items, value) {
  sel.innerHTML = '';
  for (const it of items) { const o = document.createElement('option'); o.value = it.value; o.textContent = it.label; sel.appendChild(o); }
  if (value !== undefined && items.some(it => it.value === value)) sel.value = value;
}
function fillSkins(monSel, skinSel, value) {
  const m = pm.choices.monsters.find(x => x.value === monSel.value);
  fillSelect(skinSel, m ? m.skins : [], value);
  skinSel.hidden = !m || !m.skins.length;
}
async function openPlayMenu() {
  const c = pm.choices = await kit.api('do/play_choices', {});
  const last = c.last || {};
  fillSelect($('pmMon'), c.monsters, last.monster);
  fillSkins($('pmMon'), $('pmSkin'), last.skin);
  fillSelect($('pmOpp'), [{ label: 'None (alone in the stage)', value: '' }, ...c.monsters], last.opponent === undefined ? '1' : last.opponent);
  fillSkins($('pmOpp'), $('pmOskin'), last.oskin);
  fillSelect($('pmStage'), c.stages, last.stage);
  $('playMenu').classList.add('open');
}
$('pmMon').onchange = () => fillSkins($('pmMon'), $('pmSkin'));
$('pmOpp').onchange = () => fillSkins($('pmOpp'), $('pmOskin'));
$('playMore').onclick = () => $('playMenu').classList.contains('open') ? $('playMenu').classList.remove('open') : openPlayMenu();
$('pmClose').onclick = () => $('playMenu').classList.remove('open');
$('pmGo').onclick = () => {
  $('playMenu').classList.remove('open');
  play({ monster: $('pmMon').value, skin: $('pmSkin').hidden ? '' : $('pmSkin').value, opponent: $('pmOpp').value,
         oskin: $('pmOskin').hidden ? '' : $('pmOskin').value, stage: $('pmStage').value });
};
document.addEventListener('mousedown', e => {   // a click outside closes the menu (not one in a dialog it opened)
  if ($('playMenu').classList.contains('open') && !e.target.closest('#playMenu, #playMore, #modal')) $('playMenu').classList.remove('open');
});
$('game_exe').addEventListener('change', () => setGameExe($('game_exe').value.trim()));
for (const b of document.querySelectorAll('button[data-pick]')) {
  b.onclick = async () => {
    const k = b.dataset.pick;
    if (k === 'game_exe') {
      const p = await kit.pick('file', 'The game\'s executable (wotm.exe)', kit.state.game_exe, [['Game', ['*.exe', '*.bat', '*.ps1', '*']]]);
      if (p) setGameExe(p);
      return;
    }
    const p = k === 'disc'
      ? await kit.pick('file', 'War of the Monsters ISO (NTSC-U, SCUS-97197)', kit.state.disc, [['Disc image', ['*.iso']]])
      : await kit.pick('dir', 'Mods folder', kit.state.mods);
    if (p) setConf({ [k]: p });
  };
}

// ---------------------------------------------------------------- tasks and log
function busy(on) {   // tasks wait for the one running; the buttons of a mod wait for a mod
  for (const b of document.querySelectorAll('button.task, button.needmod'))
    b.disabled = (b.classList.contains('task') && !!on) || b.classList.contains('nomod');
}
const log = $('log');
function appendLog(text, kind) {
  if (!text) return;
  const stick = log.scrollTop + log.clientHeight >= log.scrollHeight - 4;
  const sp = document.createElement('span');
  if (kind && kind !== 'out') sp.className = kind;
  sp.textContent = text;
  log.appendChild(sp);
  while (log.childNodes.length > 4000) log.removeChild(log.firstChild);
  if (stick) log.scrollTop = log.scrollHeight;
}
const events = new EventSource('api/log');   // also what tells the server this tab is open
// a page of a task (the bones page of Import rigged model / Adjust bones) shows over the kit until the task ends; closing it
// cancels the import (the page sends "cancel" as it goes away)
function showTaskPage(url) {
  let o = $('taskPage');
  if (!o) {
    o = document.createElement('div');
    o.id = 'taskPage';
    const bar = document.createElement('div');
    bar.className = 'bar';
    const t = document.createElement('span');
    t.textContent = 'Set up the model, then OK in the page.';
    const x = document.createElement('button');
    x.textContent = 'Close (cancels the import)';
    x.onclick = () => hideTaskPage();
    const g = document.createElement('span');
    g.className = 'grow';
    bar.append(t, g, x);
    const f = document.createElement('iframe');
    o.append(bar, f);
    document.body.appendChild(o);
  }
  o.querySelector('iframe').src = url;
  o.style.display = 'flex';
}
// OK or Cancel in the page: back to the kit at once (the task goes on, its lines in Messages)
window.addEventListener('message', ev => { if (ev.data && ev.data.wotmTaskPage) hideTaskPage(); });
function hideTaskPage() {
  const o = $('taskPage');
  if (!o) return;
  o.querySelector('iframe').src = 'about:blank';
  o.style.display = 'none';
}
events.onmessage = ev => {
  const it = JSON.parse(ev.data);
  if (it.kind === 'page') { showTaskPage(it.text); return; }
  if (it.kind === 'head' || it.kind === 'done') hideTaskPage();
  appendLog(it.text, it.kind);
  if (kit.state && (it.kind === 'head' || it.kind === 'done')) {
    kit.state.busy = it.busy;
    busy(it.busy);
    if (it.kind === 'done') { refresh(); for (const f of doneListeners) f(); onceDone.splice(0).forEach(f => f()); }
  }
};
events.onerror = async () => {   // the server went away (Quit, or closed): say so instead of a dead page
  try { await fetch('api/hello'); } catch (e) { $('gone').style.display = 'flex'; events.close(); }
};
$('check').onclick = () => kit.run('check');
$('build').onclick = () => kit.run('build');
$('openMods').onclick = () => kit.run('open', { what: 'mods' });
$('openWork').onclick = () => kit.run('open', { what: 'work' });
kit.newMod = async () => {
  let left = null;   // the work folder of a mod of that name deleted by hand: asked once this dialog is closed
  const v = await kit.dialog({
    title: 'New mod',
    text: "A mod is a folder the game loads over the disc: skins, monsters, textures and sounds. Its name is the folder's name (e.g. Green Togera or Robo47-skins): it cannot start with '_' or '.' nor have \\ / : * ? \" < > |.",
    fields: [{ key: 'name', label: 'Name of the new mod' }],
    okText: 'Create',
    ok: async v => {
      const r = await kit.api('do/new_mod', { name: v.name.trim() });
      if (r.error) return r.error;
      if (r.leftover) { left = r; return null; }
      kit.setState(r.state);
      return null;
    },
  });
  if (!v || !left) return;
  const a = await kit.dialog({
    title: 'Files left from an old mod',
    text: 'A mod named ' + v.name.trim() + ' existed before and was deleted, but its work folder stayed, with ' + left.leftover +
      ' file(s) (' + left.work + '). Start the new mod empty, deleting them, or keep them in it?',
    okText: 'Delete them', altText: 'Keep them',
  });
  if (a === null) return;
  const r = await kit.api('do/new_mod', { name: v.name.trim(), leftover: a === 'alt' ? 'keep' : 'delete' });
  if (r.error) { appendLog(r.error + '\n', 'err'); return; }
  kit.setState(r.state);
};
$('newMod').onclick = () => kit.newMod();
$('splashNew').onclick = () => kit.newMod();

// ---------------------------------------------------------------- the start screen: no mod picked yet (the mods on the left,
// Create new mod on the right); picking "Pick a mod..." in the header's list comes back here
let splashFor, splashOn = false, modKinds = {};
// what a mod changes (modkit.mod_kinds) -> [icon, label]; the first kind is the mod's icon, the others go after its name
const MOD_KIND = {
  map: ['mountain', 'Map'], monster: ['claw', 'Custom monster'], skin: ['shirt', 'Skin'], model: ['cube', '3D model'],
  texture: ['image', 'Textures'], sound: ['note', 'Sounds'],
};
function kindIcon(k, cls) {
  const s = document.createElement('span');
  s.className = cls + ' k-' + k;
  s.innerHTML = svg(MOD_KIND[k][0]);
  s.title = MOD_KIND[k][1];
  return s;
}
async function showSplash(s) {
  const on = !s.mod && !!s.mods_ok;
  document.body.classList.toggle('nomod', on);
  const back = on && !splashOn;   // the screen shows again: a mod may have changed meanwhile (Build)
  splashOn = on;
  const key = s.mod_list.join('\n');
  if (key === splashFor && !back) return;
  splashFor = key;
  if (on) {
    try { modKinds = (await kit.api('do/mod_kinds', {})).kinds || {}; } catch (e) { modKinds = {}; }
    if (splashFor !== key) return;   // a newer state came while asking
  }
  const box = $('splashList');
  box.innerHTML = '';
  if (!s.mod_list.length) {
    const e = document.createElement('div');
    e.className = 'empty';
    e.textContent = 'No mods yet. Create the first one on the right.';
    box.appendChild(e);
    return;
  }
  for (const n of s.mod_list) {
    const r = document.createElement('div');
    r.className = 'row modrow';
    r.tabIndex = 0;
    const kinds = modKinds[n] || [];
    let g;
    if (kinds.length) g = kindIcon(kinds[0], 'ico');
    else {
      g = document.createElement('span');
      g.className = 'ico';
      g.innerHTML = svg('file');
      g.title = 'Empty mod';
    }
    const l = document.createElement('span');
    l.className = 'lbl';
    l.textContent = n;
    const more = document.createElement('span');
    more.className = 'kinds';
    for (const k of kinds.slice(1)) more.appendChild(kindIcon(k, 'kind'));
    const act = (glyph, tip, f) => {
      const b = document.createElement('button');
      b.className = 'modact';
      b.type = 'button';
      b.tabIndex = -1;
      b.textContent = glyph;
      b.title = tip;
      b.onclick = e => { e.stopPropagation(); f(); };
      return b;
    };
    r.append(g, l, more, act('✎', 'Rename ' + n + '... (F2)', () => renameMod(n)), act('🗑', 'Delete ' + n + '... (Delete)', () => deleteMod(n)));
    const go = () => setConf({ mod: n });
    r.onclick = go;
    r.onkeydown = e => {
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); go(); }
      else if (e.key === 'F2') { e.preventDefault(); renameMod(n); }
      else if (e.key === 'Delete') { e.preventDefault(); deleteMod(n); }
    };
    r.oncontextmenu = e => {
      e.preventDefault();
      showSplashMenu(e.clientX, e.clientY, [['Open', go], ['Rename...', () => renameMod(n)], ['Delete...', () => deleteMod(n)]]);
    };
    box.appendChild(r);
  }
}
kit.onState(showSplash);
function showSplashMenu(x, y, items) {   // the same #menu as the work list's right-click menu
  const m = $('menu');
  m.innerHTML = '';
  for (const [label, f] of items) {
    const d = document.createElement('div');
    d.textContent = label;
    d.onclick = () => { m.style.display = 'none'; f(); };
    m.appendChild(d);
  }
  m.style.display = 'block';
  m.style.left = Math.min(x, window.innerWidth - m.offsetWidth - 4) + 'px';
  m.style.top = Math.min(y, window.innerHeight - m.offsetHeight - 4) + 'px';
}
async function renameMod(n) {
  await kit.dialog({
    title: 'Rename mod',
    text: "The name cannot start with '_' or '.' nor have \\ / : * ? \" < > |. The mod's work folder takes the new name too.",
    fields: [{ key: 'to', label: 'New name of ' + n, value: n }],
    okText: 'Rename',
    ok: async v => {
      const r = await kit.api('do/rename_mod', { name: n, to: v.to.trim() });
      if (r.error) return r.error;
      kit.setState(r.state);
      return null;
    },
  });
}
async function deleteMod(n) {
  if (!await kit.confirm('Delete mod', 'Delete the mod ' + n + '? Its folder and its work folder (everything made for it) go to the ' +
    'Recycle Bin.', 'Delete')) return;
  const r = await kit.api('do/delete_mod', { name: n });
  if (r.error) { kit.say(r.error + '\n', 'err'); return; }
  kit.setState(r.state);
}

// ---------------------------------------------------------------- the step numbers hide their section (more room for the others)
// 1 and 2 shrink to a thin bar at the side, 3 to its title line; at least one of 1 and 2 stays open. Kept in this browser.
const FOLD_KEY = 'wotm.folded';
const folded = new Set(JSON.parse(localStorage.getItem(FOLD_KEY) || '[]'));
const foldTarget = id => id === 's3' ? $('foot') : document.querySelector('section.step.' + id);
function applyFolds() {
  for (const id of ['s1', 's2', 's3']) {
    const t = foldTarget(id);
    const on = folded.has(id);
    t.classList.toggle('collapsed', on);
    const n = t.querySelector('.num');
    if (n) n.title = on ? 'Show this section' : 'Hide this section';
  }
  localStorage.setItem(FOLD_KEY, JSON.stringify([...folded]));
  window.dispatchEvent(new Event('resize'));   // the 3D views follow their box
}
kit.fold = (id, on) => {   // on: true hides, false shows, undefined flips
  if (on === undefined) on = !folded.has(id);
  if (on) { folded.add(id); if (id === 's1') folded.delete('s2'); if (id === 's2') folded.delete('s1'); } else folded.delete(id);
  applyFolds();
};
for (const n of document.querySelectorAll('section.step .num')) {
  const id = ['s1', 's2', 's3'].find(c => n.closest('section').classList.contains(c));
  n.tabIndex = 0;
  n.setAttribute('role', 'button');
  n.onclick = () => kit.fold(id);
  n.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); kit.fold(id); } };
}
applyFolds();
$('quit').onclick = async () => {
  try { await kit.api('quit', {}); } catch (e) { /* already gone */ }
  events.close();
  $('gone').style.display = 'flex';
};

// the log's height: dragging the line above it (kept in this browser)
const foot = $('foot');
const savedH = parseInt(localStorage.getItem('wotm.logH') || '', 10);
if (savedH) document.documentElement.style.setProperty('--log-h', savedH + 'px');
$('split').addEventListener('pointerdown', ev => {
  const y0 = ev.clientY, h0 = foot.offsetHeight;
  const move = e => {
    const h = Math.max(60, Math.min(window.innerHeight - 260, h0 - (e.clientY - y0)));
    document.documentElement.style.setProperty('--log-h', h + 'px');
  };
  const up = () => {
    window.removeEventListener('pointermove', move);
    window.removeEventListener('pointerup', up);
    localStorage.setItem('wotm.logH', foot.offsetHeight);
  };
  window.addEventListener('pointermove', move);
  window.addEventListener('pointerup', up);
});

// the column dividers: the disc list's width, and the work list's width next to the preview
makeSplit($('splitMain'), $('discPane'), { key: 'wotm.discW', min: 220, max: () => $('main').clientWidth - 28 - 10 - 420 });
makeSplit($('splitWork'), $('workTree'), { key: 'wotm.workTreeW', min: 160,
                                            max: () => $('workTree').parentElement.clientWidth - 7 - 240 });

async function refresh() { kit.setState(await kit.api('state')); }
initDisc();
initWork();
initSkins();
initMonsters();
refresh();
