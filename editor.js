/* Temporary zone editor. Open the app with ?edit=zones. Pick a stretch, choose Draw or Erase and a brush size, paint on the map.
   Edits are kept on this phone (localStorage) and re-applied on every load. "Send" copies them as text to paste to Claude. */
(function () {
  const { ids, Z, G, WH, EX, map, paint, noclick } = window.__zed, pc = window.polygonClipping, KEY = 'zoneEdits1';
  let ops = []; try { ops = JSON.parse(localStorage.getItem(KEY) || '[]') } catch (e) {}
  const base = {}, orig = {}; for (const id of ids) if (G[id]) { base[id] = JSON.parse(JSON.stringify(WH[id] || G[id])); orig[id] = { g: G[id], w: WH[id], x: EX[id] } }
  const touched = new Set();
  const mp = g => g.type === 'Polygon' ? [g.coordinates] : g.coordinates;
  const toGeom = m => ({ type: 'MultiPolygon', coordinates: m });
  const brush = (lon, lat, rm) => { const dy = rm / 111320, dx = rm / (111320 * Math.cos(lat * Math.PI / 180)), r = [];
    for (let i = 0; i < 20; i++) { const a = i / 20 * 2 * Math.PI; r.push([lon + dx * Math.cos(a), lat + dy * Math.sin(a)]) } r.push(r[0]); return [[r]] };
  const strokeGeom = op => { if (op.g) return mp(op.g); let m = null; const pts = op.p;
    for (let i = 0; i < pts.length; i++) { const stamps = [brush(pts[i][0], pts[i][1], op.r)];
      if (i) { const a = pts[i - 1], b = pts[i], n = Math.max(1, Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) * 111320 / (op.r * .6)));
        for (let k = 1; k < n; k++) stamps.push(brush(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n, op.r)) }
      m = m ? pc.union(m, ...stamps) : pc.union(...stamps) } return m };
  const memo = new WeakMap(), sg = op => { if (!memo.has(op)) memo.set(op, strokeGeom(op)); return memo.get(op) };
  const dm = (a, b) => Math.hypot((a[0] - b[0]) * 111320 * Math.cos(a[1] * Math.PI / 180), (a[1] - b[1]) * 111320);
  const mapRings = (cur, f) => { for (const id in cur) cur[id] = cur[id].map(poly => poly.map(f)) };
  const vertexOp = (cur, op) => {
    if (op.m === 'v') mapRings(cur, r => r.map(p => dm(p, op.f) < .6 ? op.t.slice() : p));
    else if (op.m === 'x') mapRings(cur, r => { const o = r.slice(0, -1).filter(p => dm(p, op.f) >= .6); if (o.length < 3) return r; o.push(o[0].slice()); return o });
    else if (op.m === 'n') mapRings(cur, r => { for (let i = 1; i < r.length; i++) { const a = r[i - 1], b = r[i], k = Math.cos(op.t[1] * Math.PI / 180) * 111320;
        const ax = (a[0] - op.t[0]) * k, ay = (a[1] - op.t[1]) * 111320, bx = (b[0] - op.t[0]) * k, by = (b[1] - op.t[1]) * 111320, vx = bx - ax, vy = by - ay, L = vx * vx + vy * vy;
        const t = L ? Math.max(0, Math.min(1, -(ax * vx + ay * vy) / L)) : 0;
        if (Math.hypot(ax + vx * t, ay + vy * t) < .8 && dm(a, op.t) > .6 && dm(b, op.t) > .6) { r = r.slice(); r.splice(i, 0, op.t.slice()); break } } return r }) };
  const compute = () => { const cur = {}; for (const id in base) cur[id] = mp(base[id]);
    for (const op of ops) { if (op.m === 'v' || op.m === 'x' || op.m === 'n') { vertexOp(cur, op); continue } const s = sg(op); if (!s || !cur[op.z]) continue;
      if (op.m === 'a') { cur[op.z] = pc.union(cur[op.z], s); for (const id in cur) if (id !== op.z && cur[id].length) cur[id] = pc.difference(cur[id], s) }
      else cur[op.z] = cur[op.z].length ? pc.difference(cur[op.z], s) : cur[op.z] }
    return cur };
  const apply = () => { const cur = compute(), hit = new Set();
    ops.forEach(o => { hit.add(o.z); if (o.m !== 'e') for (const id in base) hit.add(id) });
    for (const id of hit) { if (!cur[id]) continue; touched.add(id); G[id] = toGeom(cur[id]); delete WH[id]; delete EX[id] }
    for (const id of [...touched]) if (!hit.has(id)) { const o = orig[id]; G[id] = o.g; if (o.w) WH[id] = o.w; if (o.x) EX[id] = o.x; touched.delete(id) } paint() };
  const save = () => { localStorage.setItem(KEY, JSON.stringify(ops)); apply(); if (window.__hand) window.__hand() };
  const r6 = v => Math.round(v * 1e6) / 1e6;
  const r5 = v => Math.round(v * 1e5) / 1e5;
  /* panel */
  let $hd; const el = document.createElement('div'); el.id = 'zed';
  el.style.cssText = 'position:fixed;left:8px;right:8px;top:8px;z-index:99999;background:#fffdf8;color:#1d2623;border:2px solid #7a4fd0;border-radius:14px;padding:6px 8px;font:13px system-ui,sans-serif;box-shadow:0 4px 18px #0005;max-height:62vh;overflow-y:auto';
  const btn = (t, id) => `<button data-b="${id}" style="padding:7px 9px;margin:2px;border:1px solid #888;border-radius:9px;background:#fff;font:inherit;color:inherit">${t}</button>`;
  el.innerHTML = `<div id="zhd" style="font-weight:700">Zone editor v6 · Tap fill <span style="float:right;padding:0 6px">▾ hide</span></div><div id="zbody">
   <div><select id="zsel" style="font:inherit;padding:7px;max-width:100%">${ids.filter(i => base[i]).map(i => `<option value="${i}">${Z[i].name}</option>`).join('')}</select></div>
   <div>${btn('Move', 'pan')}${btn('Draw', 'a')}${btn('Erase', 'e')}${btn('Points', 'vm')}${btn('+ Point', 'va')}${btn('− Point', 'vd')}</div>
   <div>${btn('S', 's1')}${btn('M', 's2')}${btn('L', 's3')}${btn('XL', 's4')}${btn('Tap fill', 'vt')}${btn('Tap: Auto', 'tm')}${btn('Check', 'chk')}${btn('Undo', 'undo')}${btn('Send', 'send')}${btn('Clear all', 'clear')}</div>
   <div id="zerr" hidden style="border-top:1px solid #ccc;margin-top:4px;padding-top:4px"><div id="zerrt" style="font-weight:600"></div>
    <div>${btn('◀ Prev', 'pv')}${btn('Next ▶', 'nx')}${btn('Fill', 'fill')}${btn('Remove', 'rem')}${btn('Leave', 'leave')}${btn('Show all again', 'again')}</div></div>
   <div id="zmsg" style="font-size:12px;margin-top:4px">Pick a stretch, tap Draw or Erase, then paint. Move lets you pan and zoom.</div></div>`;
  document.body.appendChild(el);
  $hd = el.querySelector('#zhd'); $hd.addEventListener('click', () => { const b = el.querySelector('#zbody'); b.hidden = !b.hidden; $hd.lastElementChild.textContent = b.hidden ? '▸ show' : '▾ hide' });
  const $z = q => el.querySelector(q), msg = t => $z('#zmsg').textContent = t;
  let mode = 'pan', size = 2; const PX = [6, 14, 30, 60];
  const mark = () => { el.querySelectorAll('button').forEach(b => { const k = b.dataset.b; b.style.background = (k === mode || k === 's' + (size + 1)) ? '#d9ccf3' : '#fff' }) };
  const setMode = m => { mode = m; mark(); const on = m === 'a' || m === 'e';
    on ? (map.dragPan.disable(), map.touchZoomRotate.disable(), map.doubleClickZoom.disable()) : (map.dragPan.enable(), map.touchZoomRotate.enable(), map.doubleClickZoom.enable());
    noclick(m !== 'pan' ? Date.now() + 1e10 : 0); map.getCanvas().style.cursor = on ? 'crosshair' : ''; buildHandles(); vis(m === 'vt'); if (m === 'vt') loadPieces().then(updIn);
    msg(m === 'vt' ? 'Tap fill: pick a stretch, zoom in (14+), then tap a piece. Purple pieces are (partly) in the stretch; tapping one removes the whole piece, tapping another adds it. The Tap button switches between Auto, Unfill only and Fill only.' : m === 'vm' ? 'Points: zoom in (14+), drag a white dot to move that corner. Shared corners move with it.' : m === 'va' ? 'Tap on the outline of the picked stretch to add a point, then use Points to drag it.' : m === 'vd' ? 'Tap a white dot to delete that point.' : on ? (m === 'a' ? 'Drawing: adds to the picked stretch (and cuts it out of the others).' : 'Erasing from the picked stretch.') : 'Move: pan and zoom as normal.') };
  map.addSource('zed-stroke', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } });
  map.addLayer({ id: 'zed-stroke', type: 'fill', source: 'zed-stroke', paint: { 'fill-color': '#7a4fd0', 'fill-opacity': .45 } });
  map.addSource('zed-pts', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } });
  map.addSource('zed-prev', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } });
  map.addLayer({ id: 'zed-prev', type: 'line', source: 'zed-prev', paint: { 'line-color': '#7a4fd0', 'line-width': 3, 'line-dasharray': [2, 1] } });
  map.addLayer({ id: 'zed-pts', type: 'circle', source: 'zed-pts', paint: { 'circle-radius': 7, 'circle-color': '#fff', 'circle-stroke-color': '#7a4fd0', 'circle-stroke-width': 2.5 } });
  const hand = [], E0 = { type: 'FeatureCollection', features: [] };
  function buildHandles() { hand.length = 0; const g = G[$z('#zsel').value];
    if (g && (mode === 'vm' || mode === 'va' || mode === 'vd') && map.getZoom() >= 14) { const b = map.getBounds();
      for (const poly of mp(g)) for (const ring of poly) { const n = ring.length - 1; for (let i = 0; i < n; i++) { const p = ring[i];
        if (hand.length < 1500 && p[0] > b.getWest() && p[0] < b.getEast() && p[1] > b.getSouth() && p[1] < b.getNorth()) hand.push({ c: p, pr: ring[(i + n - 1) % n], nx: ring[(i + 1) % n] }) } } }
    map.getSource('zed-pts').setData({ type: 'FeatureCollection', features: hand.map((h, k) => ({ type: 'Feature', properties: { k }, geometry: { type: 'Point', coordinates: h.c } })) }) }
  window.__hand = buildHandles; map.on('moveend', buildHandles);
  /* tap fill: pieces from data/zone-pieces.json (tools/build_zone_pieces.py); tap adds a piece to the picked stretch, or removes it if it is already there */
  map.addSource('zed-pc', { type: 'geojson', data: E0 }); map.addSource('zed-pc-in', { type: 'geojson', data: E0 });
  map.addLayer({ id: 'zed-pc-in', type: 'fill', source: 'zed-pc-in', paint: { 'fill-color': '#7a4fd0', 'fill-opacity': .28 } }, 'zed-prev');
  map.addLayer({ id: 'zed-pc-f', type: 'fill', source: 'zed-pc', paint: { 'fill-color': '#7a4fd0', 'fill-opacity': .01 } }, 'zed-prev');
  map.addLayer({ id: 'zed-pc-l', type: 'line', source: 'zed-pc', paint: { 'line-color': '#7a4fd0', 'line-opacity': .6, 'line-width': 1.4 } }, 'zed-prev');
  let pieces = null; const vis = on => ['zed-pc-in', 'zed-pc-f', 'zed-pc-l'].forEach(l => map.setLayoutProperty(l, 'visibility', on ? 'visible' : 'none')); vis(false);
  const ringA = r => { let s = 0; for (let i = 1; i < r.length; i++) s += r[i - 1][0] * r[i][1] - r[i][0] * r[i - 1][1]; return s / 2 };
  const areaOf = m => m.reduce((a, p) => a + Math.abs(ringA(p[0])) - p.slice(1).reduce((b, h) => b + Math.abs(ringA(h)), 0), 0);
  let inCache = new Map();
  /* share of the piece (the part near the screen) that is already in the stretch; clip = stretch cut to the screen box, bx = the box itself */
  const frac = (f, clip, bx) => { if (inCache.has(f.properties.i)) return inCache.get(f.properties.i); let r = 0;
    try { const pm = mp(f.geometry), den = areaOf(pc.intersection(pm, bx)), x = clip.length ? pc.intersection(pm, clip) : []; r = x.length && den ? Math.min(1, areaOf(x) / den) : 0 } catch (er) {}
    inCache.set(f.properties.i, r); return r };
  const isIn = (f, clip, bx) => frac(f, clip, bx) > .02;
  let tapMode = 'auto'; const TM = { auto: 'Tap: Auto', fill: 'Tap: Fill only', unfill: 'Tap: Unfill only' };
  const updIn = () => { if (mode !== 'vt' || !pieces) return; const b = map.getBounds(), z = $z('#zsel').value, g = G[z];
    if (map.getZoom() < 14 || !g) { map.getSource('zed-pc-in').setData(E0); return }
    const w = b.getWest() - .002, s = b.getSouth() - .002, ea = b.getEast() + .002, n = b.getNorth() + .002;
    const bx = [[[[w, s], [ea, s], [ea, n], [w, n], [w, s]]]]; let clip = []; try { clip = pc.intersection(mp(g), bx) } catch (er) {}
    const inb = pieces.filter(f => f.bb[0] < ea && f.bb[2] > w && f.bb[1] < n && f.bb[3] > s);
    map.getSource('zed-pc-in').setData({ type: 'FeatureCollection', features: inb.filter(f => isIn(f, clip, bx)) }) };
  const resetIn = () => { inCache = new Map(); updIn() };
  const loadPieces = async () => { if (pieces) return; try { pieces = (await (await fetch('data/zone-pieces.json?' + Date.now())).json()).features } catch (er) { pieces = [] }
    for (const f of pieces) { let a = 1e9, b = 1e9, c = -1e9, d = -1e9; for (const p of mp(f.geometry)) for (const q of p[0]) { a = Math.min(a, q[0]); b = Math.min(b, q[1]); c = Math.max(c, q[0]); d = Math.max(d, q[1]) } f.bb = [a, b, c, d] }
    map.getSource('zed-pc').setData({ type: 'FeatureCollection', features: pieces }) };
  map.on('moveend', updIn); $z('#zsel').addEventListener('change', () => { inCache = new Map(); updIn() });
  const why = pt => { const fs = map.queryRenderedFeatures([[pt.x - 3, pt.y - 3], [pt.x + 3, pt.y + 3]]).filter(f => !/^zed-/.test(f.layer.id)), sl = fs.map(f => f.sourceLayer || '');
    if (sl.includes('buildings')) return 'There is a small building here (the map draws it, though it can look like sand), so it is left out. Use Draw to cover it if you want it in.';
    const rd = fs.find(f => f.sourceLayer === 'roads' && /road|bridge|pier|minor|major|highway|other/.test(f.layer.id));
    if (rd) return /pier/.test(rd.layer.id) || (rd.properties && rd.properties.kind === 'pier') ? 'That is a pier, which is left out.' : 'That is a road or path the map draws, which is left out.';
    return 'No piece here. It may be more than about 45 m from any zone, or a tiny leftover. Use Draw for this bit.' };
  const tapFill = e => { if (mode !== 'vt' || !pieces) return;
    if (map.getZoom() < 14) { msg('Zoom in to 14 or closer to tap pieces.'); return }
    const fs = map.queryRenderedFeatures([[e.point.x - 3, e.point.y - 3], [e.point.x + 3, e.point.y + 3]], { layers: ['zed-pc-f'] });
    if (!fs.length) { msg(why(e.point)); return }
    const f = pieces.find(p => p.properties.i === fs[0].properties.i), z = $z('#zsel').value, b = map.getBounds(),
      w = b.getWest() - .002, s = b.getSouth() - .002, ea = b.getEast() + .002, n = b.getNorth() + .002, bx = [[[[w, s], [ea, s], [ea, n], [w, n], [w, s]]]];
    const clip = G[z] ? pc.intersection(mp(G[z]), bx) : [];
    /* Auto: empty -> add; full -> remove; mostly in (over half) -> fill the rest; less than half in -> remove (trims brush overspill) */
    const fr = frac(f, clip, bx), pct = Math.round(fr * 100), rm = tapMode === 'unfill' ? true : tapMode === 'fill' ? false : fr < .001 ? false : fr >= .999 ? true : fr <= .5;
    ops.push({ z, m: rm ? 'e' : 'a', g: f.geometry, ref: 'pc-' + f.properties.i }); save(); resetIn();
    msg((rm ? 'Removed from ' : 'Added to ') + Z[z].name + ': ' + f.properties.a + ' m²' + (fr > .001 && fr < .999 ? ' (' + pct + '% of it was already in)' : '') + '. Undo reverses it.') };
  map.on('click', tapFill);
  const hit = pt => { const fs = map.queryRenderedFeatures([[pt.x - 18, pt.y - 18], [pt.x + 18, pt.y + 18]], { layers: ['zed-pts'] }); let best = null, bd = 1e9;
    for (const f of fs) { const h = hand[f.properties.k]; if (!h) continue; const q = map.project(h.c), d = Math.hypot(q.x - pt.x, q.y - pt.y); if (d < bd) { bd = d; best = h } } return best };
  let drag = null;
  const ptOf = ev => { const t = ev.touches && ev.touches[0] || ev.changedTouches && ev.changedTouches[0] || ev, r = map.getCanvas().getBoundingClientRect(); return { x: t.clientX - r.left, y: t.clientY - r.top } };
  const vmove = ev => { if (!drag) return; ev.preventDefault && ev.preventDefault(); const p = map.unproject(ptOf(ev)); drag.to = [r6(p.lng), r6(p.lat)];
    map.getSource('zed-prev').setData({ type: 'Feature', geometry: { type: 'LineString', coordinates: [drag.h.pr, drag.to, drag.h.nx] } }) };
  const vup = () => { if (!drag) return; window.removeEventListener('mousemove', vmove, true); window.removeEventListener('touchmove', vmove, true); window.removeEventListener('mouseup', vup, true); window.removeEventListener('touchend', vup, true);
    if (drag.to) { ops.push({ z: $z('#zsel').value, m: 'v', f: [r6(drag.h.c[0]), r6(drag.h.c[1])], t: drag.to }); save(); msg(ops.length + ' edit(s) saved on this phone.') }
    drag = null; map.getSource('zed-prev').setData(E0); buildHandles() };
  const vdown = ev => { if (mode !== 'vm' || ev.target.closest && ev.target.closest('#zed')) return; const h = hit(ptOf(ev)); if (!h) return;
    drag = { h, to: null }; ev.stopPropagation(); ev.preventDefault();
    window.addEventListener('mousemove', vmove, true); window.addEventListener('touchmove', vmove, { capture: true, passive: false }); window.addEventListener('mouseup', vup, true); window.addEventListener('touchend', vup, true) };
  map.getContainer().addEventListener('mousedown', vdown, true); map.getContainer().addEventListener('touchstart', vdown, { capture: true, passive: false });
  map.on('click', e => { const z = $z('#zsel').value;
    if (mode === 'vd') { const h = hit(e.point); if (h) { ops.push({ z, m: 'x', f: [r6(h.c[0]), r6(h.c[1])] }); save(); msg('Point deleted. ' + ops.length + ' edit(s).') } }
    else if (mode === 'va' && G[z]) { const P = e.point; let best = 18, bp = null;
      for (const poly of mp(G[z])) for (const ring of poly) for (let i = 1; i < ring.length; i++) { const A = map.project(ring[i - 1]), B = map.project(ring[i]), vx = B.x - A.x, vy = B.y - A.y, L = vx * vx + vy * vy;
        const t = L ? Math.max(0, Math.min(1, ((P.x - A.x) * vx + (P.y - A.y) * vy) / L)) : 0, d = Math.hypot(A.x + vx * t - P.x, A.y + vy * t - P.y);
        if (d < best) { best = d; bp = [r6(ring[i - 1][0] + (ring[i][0] - ring[i - 1][0]) * t), r6(ring[i - 1][1] + (ring[i][1] - ring[i - 1][1]) * t)] } }
      if (bp) { ops.push({ z, m: 'n', t: bp }); save(); msg('Point added. Use Points to drag it.') } else msg('Tap closer to the outline.') } });
  $z('#zsel').addEventListener('change', buildHandles);
  /* error finder: steps through data/zone-errors.json (made by tools/find_zone_errors.py) */
  map.addSource('zed-err', { type: 'geojson', data: E0 });
  map.addLayer({ id: 'zed-err-f', type: 'fill', source: 'zed-err', paint: { 'fill-color': '#ff7a00', 'fill-opacity': .45 } }, 'zed-prev');
  map.addLayer({ id: 'zed-err-l', type: 'line', source: 'zed-err', paint: { 'line-color': '#d85a00', 'line-width': 3 } }, 'zed-prev');
  const LKEY = 'zoneLeave1'; let left = []; try { left = JSON.parse(localStorage.getItem(LKEY) || '[]') } catch (e) {}
  let errs = null, ei = 0, all = [];
  const live = () => all.filter(i => !left.includes(i.id) && !ops.some(o => o.ref === i.id));
  const kindName = { gap: 'Gap between zones', hole: 'Gap inside a zone', sliver: 'Thin sliver', crossing: 'Zone over a road, pier or building' };
  const showErr = () => { errs = live(); const t = $z('#zerrt'), it = errs[ei = Math.max(0, Math.min(ei, errs.length - 1))];
    if (!it) { t.textContent = all.length ? 'No more problems to review. 🎉' : 'No problem list found.'; map.getSource('zed-err').setData(E0); return }
    map.getSource('zed-err').setData({ type: 'Feature', geometry: it.g });
    $z('#zsel').value = it.z; buildHandles();
    t.textContent = (ei + 1) + ' of ' + errs.length + ' · ' + kindName[it.t] + ' · ' + it.a + ' m² · stretch: ' + Z[it.z].name + ' (' + it.why + ')';
    map.fitBounds([[it.bb[0], it.bb[1]], [it.bb[2], it.bb[3]]], { padding: { top: Math.round(el.getBoundingClientRect().bottom) + 12, bottom: 150, left: 30, right: 30 }, maxZoom: 19, duration: 500 }) };
  const openErr = async () => { $z('#zerr').hidden = !$z('#zerr').hidden; if ($z('#zerr').hidden) { map.getSource('zed-err').setData(E0); return }
    if (!all.length) { try { all = (await (await fetch('data/zone-errors.json?' + Date.now())).json()).items } catch (x) { all = [] } }
    ei = 0; showErr() };
  const fixErr = m => { const it = errs && errs[ei]; if (!it) return; const z = $z('#zsel').value;
    ops.push({ z, m, g: it.g, ref: it.id }); save(); msg((m === 'a' ? 'Filled' : 'Removed') + '. Undo reverses the last edit.'); showErr() };
  let cur = null;
  const rM = (pt) => { const c = map.unproject(pt), c2 = map.unproject([pt.x + PX[size], pt.y]); return Math.max(1, Math.hypot((c2.lng - c.lng) * 111320 * Math.cos(c.lat * Math.PI / 180), (c2.lat - c.lat) * 111320)) };
  const show = () => { const s = cur && strokeGeom(cur); map.getSource('zed-stroke').setData(s ? { type: 'Feature', geometry: toGeom(s) } : { type: 'FeatureCollection', features: [] }) };
  const add = e => { if (!cur) return; const l = [r5(e.lngLat.lng), r5(e.lngLat.lat)], last = cur.p[cur.p.length - 1];
    if (!last || Math.hypot(l[0] - last[0], l[1] - last[1]) * 111320 > cur.r * .35) { cur.p.push(l); show() } };
  const down = e => { if (mode === 'pan' || mode[0] === 'v') return; e.preventDefault && e.preventDefault(); cur = { z: $z('#zsel').value, m: mode, r: Math.round(rM(e.point) * 10) / 10, p: [] }; add(e) };
  const up = () => { if (!cur) return; if (cur.p.length) { ops.push(cur); save() } cur = null; show(); msg(ops.length + ' edit(s) saved on this phone.') };
  map.on('mousedown', down); map.on('touchstart', down); map.on('mousemove', add); map.on('touchmove', add); map.on('mouseup', up); map.on('touchend', up);
  el.addEventListener('click', ev => { const b = ev.target.closest('button'); if (!b) return; const k = b.dataset.b;
    if (k === 'tm') { tapMode = tapMode === 'auto' ? 'unfill' : tapMode === 'unfill' ? 'fill' : 'auto'; b.textContent = TM[tapMode]; msg(tapMode === 'auto' ? 'Auto: an empty piece is added; a piece that is over half in gets the rest filled; one that is less than half in is removed (trims overspill).' : tapMode === 'unfill' ? 'Unfill only: tapping always removes the whole piece from the stretch, even if only partly in.' : 'Fill only: tapping always adds the whole piece, even if part is already in.') }
    else if (k === 'pan' || k === 'a' || k === 'e' || k[0] === 'v') setMode(k);
    else if (k[0] === 's' && k.length === 2) { size = +k[1] - 1; mark() }
    else if (k === 'chk') openErr()
    else if (k === 'pv') { ei--; showErr() }
    else if (k === 'nx') { ei++; showErr() }
    else if (k === 'fill') fixErr('a')
    else if (k === 'rem') fixErr('e')
    else if (k === 'leave') { const it = errs && errs[ei]; if (it) { left.push(it.id); localStorage.setItem(LKEY, JSON.stringify(left)); showErr() } }
    else if (k === 'again') { left = []; localStorage.removeItem(LKEY); ei = 0; showErr() }
    else if (k === 'undo') { if (!ops.length) { msg('Nothing to undo.'); return } ops.pop(); save(); if (typeof resetIn === 'function') resetIn(); if (typeof showErr === 'function' && !$z('#zerr').hidden) showErr(); msg('Undone. ' + ops.length + ' edit(s) left.') }
    else if (k === 'clear') { if (confirm('Remove all edits on this phone?')) { localStorage.removeItem(KEY); location.reload() } }
    else if (k === 'send') { const t = JSON.stringify({ zoneEdits: ops }); const done = () => msg('Copied ' + ops.length + ' edit(s). Paste them into the chat.');
      (navigator.clipboard && navigator.clipboard.writeText ? navigator.clipboard.writeText(t).then(done, () => prompt('Copy this text:', t)) : prompt('Copy this text:', t)) } });
  mark(); if (ops.length) { apply(); msg(ops.length + ' earlier edit(s) loaded.') }
})();
