/* Temporary zone editor. Open the app with ?edit=zones. Pick a stretch, choose Draw or Erase and a brush size, paint on the map.
   Edits are kept on this phone (localStorage) and re-applied on every load. "Send" copies them as text to paste to Claude. */
(function () {
  const { ids, Z, G, WH, EX, map, paint, noclick } = window.__zed, pc = window.polygonClipping, KEY = 'zoneEdits1';
  let ops = []; try { ops = JSON.parse(localStorage.getItem(KEY) || '[]') } catch (e) {}
  const base = {}; for (const id of ids) if (G[id]) base[id] = JSON.parse(JSON.stringify(WH[id] || G[id]));
  const mp = g => g.type === 'Polygon' ? [g.coordinates] : g.coordinates;
  const toGeom = m => ({ type: 'MultiPolygon', coordinates: m });
  const brush = (lon, lat, rm) => { const dy = rm / 111320, dx = rm / (111320 * Math.cos(lat * Math.PI / 180)), r = [];
    for (let i = 0; i < 20; i++) { const a = i / 20 * 2 * Math.PI; r.push([lon + dx * Math.cos(a), lat + dy * Math.sin(a)]) } r.push(r[0]); return [[r]] };
  const strokeGeom = op => { let m = null; const pts = op.p;
    for (let i = 0; i < pts.length; i++) { const stamps = [brush(pts[i][0], pts[i][1], op.r)];
      if (i) { const a = pts[i - 1], b = pts[i], n = Math.max(1, Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) * 111320 / (op.r * .6)));
        for (let k = 1; k < n; k++) stamps.push(brush(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n, op.r)) }
      m = m ? pc.union(m, ...stamps) : pc.union(...stamps) } return m };
  const compute = () => { const cur = {}; for (const id in base) cur[id] = mp(base[id]);
    for (const op of ops) { const s = strokeGeom(op); if (!s || !cur[op.z]) continue;
      if (op.m === 'a') { cur[op.z] = pc.union(cur[op.z], s); for (const id in cur) if (id !== op.z && cur[id].length) cur[id] = pc.difference(cur[id], s) }
      else cur[op.z] = cur[op.z].length ? pc.difference(cur[op.z], s) : cur[op.z] }
    return cur };
  const apply = () => { const cur = compute(), hit = new Set();
    ops.forEach(o => { hit.add(o.z); if (o.m === 'a') for (const id in base) hit.add(id) });
    for (const id of hit) { if (!cur[id]) continue; G[id] = toGeom(cur[id]); delete WH[id]; delete EX[id] } paint() };
  const save = () => { localStorage.setItem(KEY, JSON.stringify(ops)); apply() };
  const r5 = v => Math.round(v * 1e5) / 1e5;
  /* panel */
  let $hd; const el = document.createElement('div'); el.id = 'zed';
  el.style.cssText = 'position:fixed;left:8px;right:8px;top:8px;z-index:99999;background:#fffdf8;color:#1d2623;border:2px solid #7a4fd0;border-radius:14px;padding:6px 8px;font:13px system-ui,sans-serif;box-shadow:0 4px 18px #0005';
  const btn = (t, id) => `<button data-b="${id}" style="padding:7px 9px;margin:2px;border:1px solid #888;border-radius:9px;background:#fff;font:inherit;color:inherit">${t}</button>`;
  el.innerHTML = `<div id="zhd" style="font-weight:700">Zone editor (temporary) <span style="float:right;padding:0 6px">▾ hide</span></div><div id="zbody">
   <div><select id="zsel" style="font:inherit;padding:7px;max-width:100%">${ids.filter(i => base[i]).map(i => `<option value="${i}">${Z[i].name}</option>`).join('')}</select></div>
   <div>${btn('Move', 'pan')}${btn('Draw', 'a')}${btn('Erase', 'e')}</div>
   <div>${btn('S', 's1')}${btn('M', 's2')}${btn('L', 's3')}${btn('XL', 's4')}${btn('Undo', 'undo')}${btn('Send', 'send')}${btn('Clear all', 'clear')}</div>
   <div id="zmsg" style="font-size:12px;margin-top:4px">Pick a stretch, tap Draw or Erase, then paint. Move lets you pan and zoom.</div></div>`;
  document.body.appendChild(el);
  $hd = el.querySelector('#zhd'); $hd.addEventListener('click', () => { const b = el.querySelector('#zbody'); b.hidden = !b.hidden; $hd.lastElementChild.textContent = b.hidden ? '▸ show' : '▾ hide' });
  const $z = q => el.querySelector(q), msg = t => $z('#zmsg').textContent = t;
  let mode = 'pan', size = 2; const PX = [6, 14, 30, 60];
  const mark = () => { el.querySelectorAll('button').forEach(b => { const k = b.dataset.b; b.style.background = (k === mode || k === 's' + (size + 1)) ? '#d9ccf3' : '#fff' }) };
  const setMode = m => { mode = m; mark(); const on = m !== 'pan';
    on ? (map.dragPan.disable(), map.touchZoomRotate.disable(), map.doubleClickZoom.disable()) : (map.dragPan.enable(), map.touchZoomRotate.enable(), map.doubleClickZoom.enable());
    noclick(on ? Date.now() + 1e10 : 0); map.getCanvas().style.cursor = on ? 'crosshair' : '';
    msg(on ? (m === 'a' ? 'Drawing: adds to the picked stretch (and cuts it out of the others).' : 'Erasing from the picked stretch.') : 'Move: pan and zoom as normal.') };
  map.addSource('zed-stroke', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } });
  map.addLayer({ id: 'zed-stroke', type: 'fill', source: 'zed-stroke', paint: { 'fill-color': '#7a4fd0', 'fill-opacity': .45 } });
  let cur = null;
  const rM = (pt) => { const c = map.unproject(pt), c2 = map.unproject([pt.x + PX[size], pt.y]); return Math.max(1, Math.hypot((c2.lng - c.lng) * 111320 * Math.cos(c.lat * Math.PI / 180), (c2.lat - c.lat) * 111320)) };
  const show = () => { const s = cur && strokeGeom(cur); map.getSource('zed-stroke').setData(s ? { type: 'Feature', geometry: toGeom(s) } : { type: 'FeatureCollection', features: [] }) };
  const add = e => { if (!cur) return; const l = [r5(e.lngLat.lng), r5(e.lngLat.lat)], last = cur.p[cur.p.length - 1];
    if (!last || Math.hypot(l[0] - last[0], l[1] - last[1]) * 111320 > cur.r * .35) { cur.p.push(l); show() } };
  const down = e => { if (mode === 'pan') return; e.preventDefault && e.preventDefault(); cur = { z: $z('#zsel').value, m: mode, r: Math.round(rM(e.point) * 10) / 10, p: [] }; add(e) };
  const up = () => { if (!cur) return; if (cur.p.length) { ops.push(cur); save() } cur = null; show(); msg(ops.length + ' edit(s) saved on this phone.') };
  map.on('mousedown', down); map.on('touchstart', down); map.on('mousemove', add); map.on('touchmove', add); map.on('mouseup', up); map.on('touchend', up);
  el.addEventListener('click', ev => { const b = ev.target.closest('button'); if (!b) return; const k = b.dataset.b;
    if (k === 'pan' || k === 'a' || k === 'e') setMode(k);
    else if (k[0] === 's' && k.length === 2) { size = +k[1] - 1; mark() }
    else if (k === 'undo') { ops.pop(); localStorage.setItem(KEY, JSON.stringify(ops)); location.reload() }
    else if (k === 'clear') { if (confirm('Remove all edits on this phone?')) { localStorage.removeItem(KEY); location.reload() } }
    else if (k === 'send') { const t = JSON.stringify({ zoneEdits: ops }); const done = () => msg('Copied ' + ops.length + ' edit(s). Paste them into the chat.');
      (navigator.clipboard && navigator.clipboard.writeText ? navigator.clipboard.writeText(t).then(done, () => prompt('Copy this text:', t)) : prompt('Copy this text:', t)) } });
  mark(); if (ops.length) { apply(); msg(ops.length + ' earlier edit(s) loaded.') }
})();
