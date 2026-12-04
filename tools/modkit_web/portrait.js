// The Portrait view of a custom monster or a skin: a full-screen page over the kit (openPortrait) that makes the HUD portrait from
// the 3D model. On the left the model in a square box over black, with its animations (pick one and the frame); drag turns it,
// right-drag moves it, the wheel zooms toward the pointer. On the right the portrait as the game will show it, made from what the
// box shows: the model over black with the white outline and its grey glow (as the game's portraits), the normal face on the left
// half and the rage one on the right (a redder copy, or the same). [Use as HUD portrait] stores it, turned upside down as the HUD
// texture is, in place of the one the monster had; [Open in image editor] opens that file to paint the rage details.
// Server side: act_portrait_make (tools/modkit_web_monsters.py).
import { el, button, stage } from './panel.js';
import { viewCanvas, zoomToCursor } from './viewer.js';

const N = 256;   // one half of the portrait, in pixels (the file is 2N x N; the game's own is 128 x 64)

const canvas = (w, h) => { const c = document.createElement('canvas'); c.width = w; c.height = h; return c; };

// the model's square in the 3D canvas -> N x N, transparent where there is no model
function grab(src) {
  const s = Math.min(src.width, src.height);
  const c = canvas(N, N);
  c.getContext('2d').drawImage(src, (src.width - s) / 2, (src.height - s) / 2, s, s, 0, 0, N, N);
  return c;
}

// the shape of m (its alpha) in one color, grown by r pixels
function grown(m, r, color) {
  const shape = canvas(N, N), g = shape.getContext('2d');
  g.drawImage(m, 0, 0);
  g.globalCompositeOperation = 'source-in';
  g.fillStyle = color;
  g.fillRect(0, 0, N, N);
  if (r <= 0) return shape;
  const out = canvas(N, N), o = out.getContext('2d');
  const steps = Math.max(16, Math.ceil(r * 6));
  for (let d = 1; d <= r; d += Math.max(1, r / 6))
    for (let i = 0; i < steps; i++) { const a = 2 * Math.PI * i / steps; o.drawImage(shape, Math.cos(a) * d, Math.sin(a) * d); }
  o.drawImage(shape, 0, 0);
  return out;
}

// one half: black, the glow, the white outline, the model (rage: warmer and brighter)
function half(m0, opt, rage) {
  let m = m0;
  if (opt.light !== 100) {   // the model lighter or darker (the game's portraits are bright)
    m = canvas(N, N);
    const lg = m.getContext('2d');
    lg.filter = 'brightness(' + opt.light / 100 + ')';
    lg.drawImage(m0, 0, 0);
  }
  const c = canvas(N, N), g = c.getContext('2d');
  g.fillStyle = '#000';
  g.fillRect(0, 0, N, N);
  if (opt.glow > 0) {
    g.save();
    g.filter = 'blur(' + opt.glow / 2 + 'px)';
    g.globalAlpha = 0.85;
    g.drawImage(grown(m, opt.outline + opt.glow / 2, '#8c8c8c'), 0, 0);
    g.restore();
  }
  if (opt.outline > 0) g.drawImage(grown(m, opt.outline, '#fff'), 0, 0);
  if (rage && opt.rage === 'red') {
    const t = canvas(N, N), tg = t.getContext('2d');
    tg.filter = 'brightness(1.3) saturate(1.25)';
    tg.drawImage(m, 0, 0);
    tg.filter = 'none';
    tg.globalCompositeOperation = 'source-atop';
    tg.fillStyle = 'rgba(255, 50, 20, .16)';
    tg.fillRect(0, 0, N, N);
    g.drawImage(t, 0, 0);
  } else g.drawImage(m, 0, 0);
  return c;
}

// the whole portrait upright (normal | rage) from the model's square m
function compose(m, opt) {
  const c = canvas(2 * N, N), g = c.getContext('2d');
  g.drawImage(half(m, opt, false), 0, 0);
  g.drawImage(half(m, opt, true), N, 0);
  return c;
}

// args = {cid} (a custom monster) | {sid} (a skin); group = its work folder group (its model and animations), g = that group;
// restore() puts the 3D view back in the panel. Resolves when it is closed, with true when a portrait was stored.
export async function openPortrait({ args, group, g, restore }) {
  const ov = el('div', 'movesview portraitview');
  const head = el('div', 'mvhead');
  let close;
  const done = new Promise(r => { close = r; });
  let stored = false;
  head.append(el('h3', '', 'HUD portrait' + (g && g.title ? ': ' + g.title : '')), button('Close ✕', () => close()));
  const grid = el('div', 'ptgrid');
  const left = el('div', 'ptleft');
  const v = el('div', 'v3d ptbox'), ab = el('div');
  left.append(v, ab, el('div', 'dim', 'Drag to turn the model, right-drag to move it, the wheel to zoom toward the pointer. ' +
    'Pick an animation and its frame for the pose.'));
  const right = el('div', 'ptright');
  const out = canvas(2 * N, N);
  out.className = 'ptout';
  const labels = el('div', 'ptlabels');
  labels.append(el('span', '', 'Normal'), el('span', '', 'Rage'));
  const small = canvas(128, 64);
  small.className = 'ptsmall';
  const opt = { light: 130, outline: 4, glow: 14, rage: 'red' };
  const slider = (label, key, max, tip) => {
    const r = el('input'); r.type = 'range'; r.min = 0; r.max = max; r.step = 1; r.value = opt[key];
    r.oninput = () => { opt[key] = parseInt(r.value, 10); };
    const l = el('label', 'ptopt'); l.title = tip; l.append(el('span', '', label), r);
    return l;
  };
  const rage = el('select');
  for (const [val, t] of [['red', 'Redder copy of the normal face'], ['same', 'The same as the normal face']]) {
    const o = el('option', '', t); o.value = val; rage.appendChild(o);
  }
  rage.onchange = () => { opt.rage = rage.value; };
  const rageL = el('label', 'ptopt'); rageL.title = 'The right half, shown while the monster is in rage. Paint the details ' +
    '(red eyes, glow) in an image editor after storing it.';
  rageL.append(el('span', '', 'Rage half'), rage);
  const note = el('div', 'dim');
  const use = button('Use as HUD portrait', async () => {
    const pic = canvas(2 * N, N), pg = pic.getContext('2d');
    pg.translate(0, N);
    pg.scale(1, -1);   // rows bottom-up, as the HUD texture
    pg.drawImage(out, 0, 0);
    use.disabled = true;
    kit.keepPreview = true;   // the panel under the view stays; it comes again when the view closes
    const fin = kit.nextDone();
    const r = await kit.api('do/portrait_make', { ...args, png: pic.toDataURL('image/png') });
    if (r.error || r.ok === false) {
      kit.keepPreview = false;
      use.disabled = false;
      note.textContent = r.error || 'Still working on the previous task; try again when it finishes.';
      return;
    }
    await fin;
    use.disabled = false;
    stored = true;
    edit.disabled = false;
    edit.onclick = () => kit.api('do/open_files', { rels: [r.rel] });
    note.textContent = 'Stored: the game shows it in place of the old portrait. To paint the rage details, open it in an image ' +
      'editor (the file is upside down, as the game\'s textures are) and save it; [Build mod] takes the edits to the game.';
  }, 'primary');
  const edit = button('Open in image editor', null);
  edit.disabled = true;
  const btns = el('div', 'btns');
  btns.append(use, edit);
  right.append(el('h5', '', 'As the game shows it'), labels, out, el('div', 'dim', 'At the game\'s size:'), small,
    slider('Light', 'light', 250, 'How bright the model is, in % (100: as the 3D view shows it).'),
    slider('Outline', 'outline', 12, 'The white line around the model, in pixels of the big picture.'),
    slider('Glow', 'glow', 40, 'The soft grey light around the outline.'), rageL, btns, note);
  grid.append(left, right);
  ov.append(head, grid);
  document.body.appendChild(ov);
  const onKey = e => { const md = document.getElementById('modal'); if (e.key === 'Escape' && !(md && md.style.display === 'flex')) close(); };
  document.addEventListener('keydown', onKey);

  // the picture follows the 3D view a few times a second
  let timer = 0;
  const tick = () => {
    const src = viewCanvas();
    if (src && v.contains(src) && src.width > 1) {
      const c = compose(grab(src), opt);
      out.getContext('2d').drawImage(c, 0, 0);
      const s = small.getContext('2d');
      s.imageSmoothingQuality = 'high';
      s.clearRect(0, 0, 128, 64);
      s.drawImage(c, 0, 0, 128, 64);
    }
    timer = setTimeout(tick, 150);
  };
  done.then(() => {
    clearTimeout(timer);
    zoomToCursor(false);
    document.removeEventListener('keydown', onKey);
    ov.remove();
    if (restore) restore();
  });
  await stage(v, ab, group, null);   // no name over the model: the box is what the portrait shows
  zoomToCursor(true);
  tick();
  await done;
  return stored;
}
