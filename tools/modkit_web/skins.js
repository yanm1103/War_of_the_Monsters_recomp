// Skins (MODS.md, "Skins"): New skin..., Turn into skin... (an extracted costume's PNGs become a skin), the skin's panel in
// place of the preview (the model with its textures, then two tabs: Settings, with the name, base costume with the disc's
// portraits and CPUs; 3D model), and Duplicate / Delete in the right-click menu.
import { meshBlocks, currentModel } from './mesh.js';
import { panelFrame, tabs, block, button, autosave, leftover } from './panel.js';
import { pic } from './disc.js';
import { openPortrait } from './portrait.js';

const $ = id => document.getElementById(id);
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; };
const IMG = [['Images', ['*.png', '*.jpg', '*.jpeg', '*.bmp', '*.tga', '*.gif', '*.tif', '*.tiff', '*.webp']]];

// radio buttons 0..3 with each costume's portrait (only the ones the disc has, or enabled); extra: [text, value, picture url]
// at the end
export function costumeRadios(name, prefix, value, enabled, extra) {
  const box = el('div', 'costumes');
  const ks = [0, 1, 2, 3];
  for (const k of ks) {
    const l = el('label', 'costume');
    const r = el('input');
    r.type = 'radio';
    r.name = name;
    r.value = k;
    r.checked = value === k;
    r.disabled = !enabled.includes(k);
    const face = prefix && enabled.includes(k) ? pic('api/portrait?prefix=' + prefix + '&k=' + k, 'files', 'big') : el('span', 'pic big');
    l.append(face, r, document.createTextNode(' ' + k));
    box.appendChild(l);
  }
  if (extra) {
    const l = el('label', 'costume');
    const r = el('input');
    r.type = 'radio';
    r.name = name;
    r.value = extra[1];
    r.checked = value === extra[1];
    l.append(extra[2] ? pic(extra[2], 'files', 'big') : el('span', 'pic big'), r, document.createTextNode(' ' + extra[0]));
    box.appendChild(l);
  }
  box.value = () => { const c = box.querySelector('input:checked'); return c ? parseInt(c.value, 10) : null; };
  return box;
}

function row(label, ...kids) {
  const r = el('div', 'frow');
  r.append(el('span', 'flabel', label), ...kids);
  return r;
}

// the New skin / Turn into skin dialog. lock: {key, prefix, costume, group} (monster and base fixed); preset: a custom's id
export function skinDialog(title, lock, preset) {
  return kit.modal(async (box, close) => {
    box.appendChild(el('h3', '', title));
    const first = await kit.api('do/skin_form', {});
    const choices = first.choices;
    // the monsters as a list (the game's, then the custom ones the mods have), and a last entry to type the id of a custom
    // monster the kit does not find
    const OTHER = '\u0000other';
    const pickMon = el('select');
    const og1 = el('optgroup'), og2 = el('optgroup');
    og1.label = 'Monsters of the game';
    og2.label = 'Custom monsters in the mods';
    for (const c of choices) { const o = el('option', '', c.label); o.value = c.label; (c.game ? og1 : og2).appendChild(o); }
    pickMon.appendChild(og1);
    if (og2.children.length) pickMon.appendChild(og2);
    const oOther = el('option', '', 'Another custom monster (type its id)...');
    oOther.value = OTHER;
    pickMon.appendChild(oOther);
    const otherId = el('input');
    otherId.spellcheck = false;
    otherId.placeholder = 'id of the custom monster (lowercase letters, digits and _)';
    otherId.hidden = true;
    const mon = { get value() { return pickMon.value === OTHER ? otherId.value : pickMon.value; } };
    const dl = el('span');
    dl.append(otherId);
    pickMon.disabled = !!lock;
    const hint = el('div', 'dim');
    const baseBox = el('div');
    const name = el('input'), sid = el('input');
    name.spellcheck = sid.spellcheck = false;
    name.id = 'skinName';
    sid.id = 'skinId';
    const ai = el('input');
    ai.type = 'checkbox';
    const err = el('div', 'msg');
    const ok = el('button', 'primary', 'OK');
    ok.type = 'submit';
    const cancel = el('button', '', 'Cancel');
    cancel.type = 'button';
    cancel.onclick = () => close(null);
    const bs = el('div', 'buttons');
    bs.append(cancel, ok);
    const aiL = el('label', 'check');
    aiL.append(ai, document.createTextNode(' CPUs may pick this skin'));
    const monBox = el('div', 'inline');
    monBox.append(pickMon, dl);
    box.append(row('Monster', monBox), row('', hint), row('Base costume', baseBox), row('Name', name), row('Id', sid),
      row('', el('div', 'dim', 'Folder name and what the save keeps: lowercase letters, digits and _')), row('', aiL), err, bs);
    const st = { res: null, prefix: '?', autoName: true, autoId: true, radios: null, n: 0 };
    sid.value = first.free_id || 'skin1';
    const defaultName = () => ((sid.value + ' ' + (st.res ? st.res.key : '')).trim()).toUpperCase();
    async function check(what) {
      const n = ++st.n;
      const r = await kit.api('do/skin_form', { monster: mon.value, sid: sid.value, name: name.value });
      if (n !== st.n) return;
      st.res = r.res;
      hint.textContent = r.hint || '';
      const prefix = r.res ? r.res.prefix : null;
      if (prefix !== st.prefix) {   // another monster: its costumes and portraits
        st.prefix = prefix;
        baseBox.innerHTML = '';
        st.radios = null;
        if (r.res && r.res.kind !== 'unknown') {
          const v = lock ? lock.costume : r.res.costume;
          st.radios = costumeRadios('skinBase', prefix, v, lock ? [lock.costume] : r.costumes);
          baseBox.appendChild(st.radios);
        } else if (r.res) baseBox.appendChild(el('div', 'dim', '(none: the game uses the custom monster\'s costume)'));
      }
      if (what === 'monster' && st.autoName) name.value = defaultName();
      if (what === 'name' && st.autoId && r.slug !== undefined) { sid.value = r.slug; return check(); }
      if (what === 'id' && st.autoName) name.value = defaultName();
      const r2 = what ? await kit.api('do/skin_form', { monster: mon.value, sid: sid.value, name: name.value }) : r;
      if (n !== st.n) return;
      err.textContent = r2.error || '';
      ok.disabled = !!r2.error;
    }
    pickMon.addEventListener('change', () => {
      otherId.hidden = pickMon.value !== OTHER;
      if (!otherId.hidden) otherId.focus();
      check('monster');
    });
    otherId.addEventListener('input', () => check('monster'));
    name.addEventListener('input', () => { st.autoName = false; check('name'); });
    sid.addEventListener('input', () => { st.autoId = false; check('id'); });
    box.onsubmit = async e => {
      e.preventDefault();
      if (ok.disabled) return;
      const body = { monster: mon.value, sid: sid.value.trim(), name: name.value, ai: ai.checked,
                     base: st.radios ? st.radios.value() : null, from_group: lock ? lock.group : undefined };
      const r = await kit.api('do/skin_new', body);
      if (r.error) { err.textContent = r.error; return; }
      if (r.ok === false) { err.textContent = 'Still working on the previous task; try again when it finishes.'; return; }
      kit.workFocus = r.focus;
      close(body);
    };
    const setMon = (c, id) => {   // a choice of the list, or the "another" entry with that id
      if (c) pickMon.value = c.label;
      else { pickMon.value = OTHER; otherId.value = id; otherId.hidden = false; }
    };
    if (lock) setMon(choices.find(c => c.game && c.key === lock.key), lock.key);
    else if (preset) setMon(choices.find(c => !c.game && c.key === preset), preset);
    else if (choices.length) setMon(choices[0]);
    await check('monster');
    name.focus();
  });
}

async function turnIntoSkin(g) {
  const c = g.costume_info;
  const body = await skinDialog('Turn into skin', { key: c[0], prefix: c[1], costume: c[2], group: g.key });
  if (!body) return;
  kit.afterTask = async () => {   // the mod's files of that costume, built before, keep replacing the original one
    const r = await kit.api('do/packed', { group: g.key });
    if (r.files && r.files.length && await kit.confirm('Turn into skin', 'The mod already has ' + r.files.length + ' file(s) of ' + r.stem + ' in ' + r.where + ', built before; they still replace the original costume.\n\nDelete them from the mod? (the skin keeps its own copies)', 'Delete'))
      await kit.api('do/packed', { group: g.key, delete: true });
  };
}

async function skinPanel(g, body, label) {
  const sid = g.key.slice(6);
  label.textContent = '';
  const form = panelFrame(body, g.key, g);
  const p = await kit.api('do/skin_props', { sid });
  if (p.missing) { form.appendChild(leftover('skin', sid, p.missing, () => kit.run('skin_delete', { sid }))); return; }
  const d = p.data;
  const name = el('input');
  name.value = d.name || '';
  const b0 = Number.isInteger(d.base) && d.base >= 0 && d.base <= 3 ? d.base : -1;
  // a custom's skin: the last choice is "as the custom" (no base in skin.json: the custom's own costume), with its portrait
  const radios = costumeRadios('panelBase', p.prefix, p.game && b0 < 0 ? 0 : b0, p.costumes,
    p.game ? null : ['As ' + (p.custom_name || d.monster || 'the monster'), -1, p.custom_pic]);
  const baseHint = el('div', 'dim', p.own_model
    ? 'This skin has its own 3D model and textures: the base costume only gives the sounds the skin does not replace.'
    : 'The disc costume whose model, textures and sounds this skin starts from; its PNGs go over them.');
  const baseBox = el('div');
  baseBox.append(radios, baseHint);
  const ai = el('input');
  ai.type = 'checkbox';
  ai.checked = !!d.ai;
  const aiL = el('label', 'check');
  aiL.append(ai, document.createTextNode(' CPUs may pick this skin'));
  // the Portrait tab is not a page: it opens the full-screen Portrait view (portrait.js), and closing it goes back to the last tab
  let lastTab = null, opening = false, ready = false;
  const pages = tabs(form, ['Settings', 'Portrait', '3D model'], 'wotm.skinTab', async t => {
    if (t !== 'Portrait') { lastTab = t; return; }
    if (!ready) { queueMicrotask(() => pages.show('Settings')); return; }   // remembered from the last session: not by itself
    if (opening) return;
    opening = true;
    const made = await openPortrait({ args: { sid }, group: g.key, g, restore: () => form.restore3d() });
    opening = false;
    pages.show(lastTab || 'Settings');
    if (made) kit.work.reload(['skins/' + sid]);   // the new portrait in Settings
  });
  const [tSet, , tModel] = pages;
  ready = true;
  const baseRow = row('Base costume', baseBox);
  baseRow.title = 'The disc costume the skin is made on: whatever its folder does not bring (model, textures) and its sounds.';
  let savedBase = radios.value();
  tSet.append(row('Monster', el('span', '', (d.monster || '?') + '  (' + p.kind + ')')), row('Name', name), baseRow, row('', aiL),
    row('', autosave([name, radios, ai], async () => {
      const r = await kit.api('do/skin_save', { sid, name: name.value, base: radios.value(), ai: ai.checked });
      if (r.error) return r.error;
      if (radios.value() !== savedBase && !p.own_model) kit.work.reload(['skins/' + sid]);   // another base: another model
      else kit.work.refreshList();
      savedBase = radios.value();
      return null;
    })));
  // HUD portrait (the portrait texture of the skin's folder) and name logo ("logo" of skin.json), as a custom monster has
  const runSkin = (action, b) => { kit.workFocus = ['skins/' + sid]; return kit.run(action, b); };
  const hud = el('div', 'inline');
  if (p.portrait_pic) { const im = el('img', 'hud'); im.src = p.portrait_pic; hud.appendChild(im); }
  else hud.appendChild(el('span', 'dim', "the base costume's"));
  hud.appendChild(button('Set...', async () => {
    const f = await kit.pick('file', 'HUD portrait of ' + sid + ' (2:1, e.g. 128x64 or 512x256)', '', IMG);
    if (f) runSkin('skin_portrait', { sid, path: f });
  }));
  if (p.portrait_pic) {
    const hudEdit = button('Edit...', () => kit.api('do/portrait_open', { sid }));
    hudEdit.title = 'Opens the portrait in the image editor of Setup, to paint the rage details (red eyes...) on the right half. ' +
      'The file is upside down, as the game\'s textures are. [Build mod] takes the edits to the game.';
    hud.appendChild(hudEdit);
  }
  const logo = el('div', 'inline');
  if (p.logo_ok) { const im = el('img', 'hud logo'); im.src = 'api/hud?logo=1&sid=' + encodeURIComponent(sid) + '&t=' + Date.now(); logo.appendChild(im); }
  else logo.appendChild(el('span', 'dim', p.custom ? "none: the custom monster's" : "none: the monster's"));
  logo.appendChild(button('Set...', async () => {
    const f = await kit.pick('file', 'Name logo of ' + sid + ' (2:1, e.g. 256x128 or 512x256; transparent around the letters)', '', IMG);
    if (f) runSkin('skin_logo', { sid, path: f });
  }));
  if (p.logo_ok) logo.appendChild(button('Remove', () => runSkin('skin_logo', { sid, remove: true })));
  const logoRow = row('Name logo', logo);
  logoRow.title = 'The name drawn as a picture, shown under the model in the select screen and in the save list in place of the ' +
    'monster\'s logo when this skin is chosen.';
  const hudMake = button('or create it from the model →', () => pages.show('Portrait'), 'hudmake');
  hudMake.title = 'Frame the 3D model as you want it: the portrait is made from it, over black with the white outline.';
  const snd = el('div', 'inline');
  snd.append(el('span', 'dim', p.sounds || (p.custom ? "the custom monster's" : "the monster's")),
    button('Extract sounds', () => runSkin('skin_sounds', { sid })));
  const sndRow = row('Sounds', snd);
  sndRow.title = 'Extracts the monster\'s sound bank as WAVs to this skin\'s files. The replaced ones make a bank of its own with ' +
    '[Build mod], heard only with this skin.';
  tSet.append(row('HUD portrait', hud), row('', hudMake), logoRow, sndRow);
  if (p.custom && p.custom_model && !p.own_model) {   // a custom with a model of its own, a skin without: the game shows the base's
    tSet.prepend(el('div', 'warnbox', 'This skin has no 3D model of its own, so in the game it shows the base type\'s disc ' +
      'costume, not ' + (p.custom_name || 'the custom monster') + '. Copy its model to start from it (the skin\'s PNGs are replaced).'));
    tSet.children[0].appendChild(button('Copy ' + (p.custom_name || 'its') + '\'s model', async () => {
      kit.workFocus = ['skins/' + sid];
      kit.run('skin_copy_model', { sid });
    }));
  }
  const mb = meshBlocks('skin', sid);
  tModel.append(currentModel(p.mesh), mb.check);
  {   // a skin can have a body of its own, as a custom can
    const rigged = [button('Import rigged model...', async () => {
      const f = await kit.pick('file', 'Model with a skeleton for skin ' + sid, '', [['Rigged model', ['*.glb', '*.gltf', '*.dae', '*.GLB', '*.GLTF', '*.DAE']]]);
      if (f) mb.run('rigged', { kind: 'skin', cid: sid, path: f });
    })];
    if (p.mesh.rigged) rigged.push(button('Adjust bones...', () => mb.run('rigged', { kind: 'skin', cid: sid, adjust: true })));
    tModel.append(
      block('Replace with an already rigged model',
        'Formats: .glb, .gltf or .dae, with bones and weights (e.g. a model from another game or a 3D site). Its bones are ' +
        'fitted to the base type\'s, so it plays the base\'s animations; only this skin uses the new body. After the import, ' +
        '[Adjust bones...] reopens the bones page to fix the fit and imports it again.',
        rigged, p.mesh.rigged ? 'Imported from ' + p.mesh.rigged : null),
      mb.blender,
      block('Import an entirely new character',
        'A .glb or .gltf with its own armature, a weighted mesh and actions named by animation id (e.g. a090 = idle), for this skin ' +
        'only. The fight data stays ' + (p.custom ? 'the custom monster\'s.' : 'the monster\'s.'),
        [button('Import character with animations...', async () => {
          const start = (await kit.api('do/rig_start', { kind: 'skin', cid: sid })).path;
          const f = await kit.pick('file', 'Character of skin ' + sid + ': .glb or .gltf with armature, mesh and actions', start, [['glTF', ['*.glb', '*.gltf', '*.GLB', '*.GLTF']]]);
          if (f) mb.run('rig_import', { kind: 'skin', cid: sid, path: f });
        })]));
  }
}

export function initSkins() {
  const tools = $('workTools');
  const bNew = el('button', 'needmod', '+ New skin');
  bNew.title = 'New colors and textures for a monster';
  kit.actions.newSkin = () => skinDialog('New skin');
  const bTurn = el('button', 'needmod', 'Turn into skin...');
  bNew.onclick = () => skinDialog('New skin');
  bTurn.onclick = () => {
    const g = kit.work.selectedGroup();
    if (g && g.costume) turnIntoSkin(g);
    else kit.say('Select a monster costume group in the list first (e.g. MON/SHOGUN3).\n', 'warn');
  };
  tools.append(bTurn, bNew);
  const turnState = g => { bTurn.disabled = !(g && g.costume) || !kit.state || !kit.state.mod; };
  kit.work.onSelect(turnState);
  kit.onState(() => turnState(kit.work.selectedGroup()));
  kit.work.panels.skin = skinPanel;
  kit.work.menus.push((ctx, add, sep) => {
    const g = ctx.group;
    if (g && g.kind === 'skin') {
      const sid = g.key.slice(6);
      add('Duplicate skin...', () => kit.dialog({
        title: 'Duplicate skin', fields: [{ key: 'new', label: 'Id of the copy of ' + sid + ' (lowercase letters, digits and _)', value: sid + '_copy' }],
        ok: async v => { const r = await kit.api('do/skin_duplicate', { sid, new: v.new }); if (r.error) return r.error; kit.workFocus = r.focus; return null; },
      }));
      add('Delete skin', async () => {
        if (await kit.confirm('Delete skin', 'Delete skin ' + sid + '? Its folder in the mod and its PNGs in the work folder are deleted, edited or not.', 'Delete'))
          kit.run('skin_delete', { sid });
      });
      sep();
    } else if (g && g.costume) {
      add('Turn into skin...', () => turnIntoSkin(g));
      sep();
    }
  });
  kit.onTaskDone(() => { const f = kit.afterTask; kit.afterTask = null; if (f) f(); });
}
