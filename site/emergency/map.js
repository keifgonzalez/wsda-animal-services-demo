/* The Emergency Response map: a map kind of the shared map (CVI's map.js create, as Infrastructure's facilitymap.js
 * and Premise Lookup's lookupmap.js are), so basemaps, the request gate, contrast, credits, neighboring regions,
 * population context, the fit button and the screenshot are the shared map's; Washington's land and county lines lie
 * under it. Adapted from site/cvi/app/lookupmap.js, v1.1 (its sources and layers, the hover and Pick on map), with
 * the Emergency page's own marks.
 *
 * What it draws (the page gives it, data below): the zones, as rings around the positives (each ring between its
 * distance and the one inside it, in its ring's color) or as a zone file's polygons; the past positives' rings, when
 * asked for, gray and dashed; the sites of the ticked layers outside the zones, small and faded; the sites inside the
 * zones, in their layer's mark; a case outside Washington with a dashed ring around its mark; the positives on top, each in its animal's shape and its status color with a white
 * halo and a dark outline (a past positive hollow and faded, a positive without zones smaller); the spot picked with "Add a point on the map" (a hollow ring);
 * with the tick "CVI movements", the CVI premises with a matched movement's origin or destination in a zone,
 * a ring in the end's color (the map picture's) on a white halo, over the sites (a site at the same spot shows inside it);
 * with "Counties: Shaded by premises", each shaded county's fill over the land and under the rest (its hover names it
 *   and its count, its click gives "Show only this county" and "Add to picked" through the page);
 * the movement lines, under the CVI premises (joined by county pair at the state's view, by positive from LINE_ZOOM
 * in; leaving and arriving side by side; a movement within one place a ring; another state's end named where its
 * lines leave the screen, clear of the legend and of each other);
 * a zone drawn on the map with a dashed outline (a zone file's solid), and the drawing's sketch on top (draw.js:
 * the shape so far faintly filled, its sides, the side to the pointer dashed, the corners and the edit handles; in
 * the kind's sources, so it comes back after a background change). The hover, set as text (file values are never
 * read as HTML), is short: a positive's short line and how many positives share the spot, or a site's or CVI
 * premises' first lines, else a movement line's first lines, else a shaded county's name and count. A click opens a popup that stays, with the full lines (hoverAt): every
 * positive there (the page builds its card, st.onSelect), else the site or CVI premises on top, else the movement
 * lines there (thickest first), else every zone under
 * the point, smallest ring first, under its positive's name (named once, in bold), each with its days since the last
 * positive, then the "as of" line and the population layers. Never wider than the screen; none while drawing or
 * editing (st.drawing, set by draw.js), and a click while picking a spot or drawing does only that. The view fits what is drawn (the zones, the past zones and the positives shown),
 * with the legend's width kept clear, when the page asks.
 *
 * create(container, geo, onReady, onError) -> the map's state (map.js create with this kind)
 * draw(st, data, fit) -> draws data: { zones and pastZones: [GeoJSON Feature with properties { color, label, zid }],
 *   zoneTips: for each zid, [{ km, head, text }] (the hover's lines for that zone, each under its heading head, the
 *   positive's name, or '' for none; faded: true for a zone of a positive not picked), tipFoot (the hover's last line, the "as of" date), positives: [{ lat, lon, label (lines split by "\n"), color, past, withZones, outside (a dashed ring), shape (rules.js animalShapeOf), shapes (rules.js animalShapesOf: a mixed positive's marks side by side; shape when left out), faded (not picked: drawn at 0.3 of its strength) }], inside and outside:
 *   [{ lat, lon, label (lines split by "\n"), shape, color }], cvi: [{ lat, lon, label, color, r (the ring's radius) }], bounds: [west, south, east, north] or null,
 *   shared: { at: { head, lines } } (the cases sharing a map point, for the hover; a positive's shared, how many
 *   cases share its point, draws the badge, and its sharedAt names its entry), lines: [{ level ('county' or 'positive'),
 *   kind, from, to, within, animals, outside, farName, cvis (how many), tip: { head, lines } (the hover's) }] or none,
 *   shade: [GeoJSON Feature with properties { county, color, head, line }] (the shaded counties) or none }; fit: true fits the view to the
 *   bounds
 * viewBounds(zones, pastZones, positives) -> the bounds that take in all of them, or null
 * setPicking(st, on, onPick) -> while on, a click on the map calls onPick(lon, lat), with a crosshair cursor
 * setPick(st, [lon, lat] | null) -> marks the picked spot
 * setSketch(st, features) -> the drawing's sketch: features with properties { kind: 'fill' | 'side' | 'next' | 'mid' |
 *   'corner', color, r (a corner's radius) }
 * shortAt(st, point) -> the short hover there, or null: { head, lines }. selectAt(st, point) -> what a click there
 *   finds, or null: { detail (hoverAt), positives (indexes), cvi ([{ lat, lon }], the CVI premises' points), zones
 *   (the zones' lines there, or null), context (the population lines), county (a shaded county's name, when the click found
 *   only it) }. hoverHtml(hover) -> those lines as HTML.
 * hoverAt(st, point) (as st.hoverAt) -> the full lines at a point of the screen, or null: { items: [{ head, lines }],
 *   foot, points, lines, shared } (foot the "as of" line under the zones, else ''; points true for positives, a site
 *   or lines; lines true for movement lines;
 *   shared, for positives at a point with more than one case, [{ head, lines }], in a gold-edged box)
 * zoneFeatures(sites, rings, n, unit) -> the ring shapes of ring sites (proximity.bandShapes), each with its ring's
 *   color, label, site and ring number; the ring distances in unit ("km" or "mi"), turned into km by rules.js toKm;
 *   polygonFeatures(zones, color) -> zone polygons as features (drawn true for a zone drawn on the map) */
(function (root) {
  'use strict';
  const M = () => root.CVIWA.map;
  const SRC = { zones: 'em_zones', pastZones: 'em_past_zones', outside: 'em_outside', inside: 'em_inside',
    positives: 'em_positives', pick: 'em_pick', draw: 'em_draw', cvi: 'em_cvi', lines: 'em_lines', lineRings: 'em_line_rings', shade: 'em_shade' };
  // What the hover looks at, topmost first: the positives over the CVI premises over the sites inside over the
  // others; then the zones.
  const POINT_LAYERS = ['em_positives', 'em_cvi', 'em_inside', 'em_outside'];
  const ZONE_LAYERS = ['em_zone_fill', 'em_past_fill'];
  // The shaded counties (the page's "Counties: Shaded by premises"): over the land and under everything else, partly
  // see-through so the county lines and the background's names still show.
  const SHADE_LAYERS = ['em_shade_fill'];
  const SHADE_OPACITY = 0.8;
  // The movement lines: joined by county pair at the state's view, by positive from LINE_ZOOM in (as the county names
  // come and go with the zoom); a movement within one county a ring at its point. Leaving orange, arriving blue (the
  // CVI premises' colors), between two ticked points gray; thicker for more animals, partly see-through, under the
  // CVI premises and the positives.
  const LINE_ZOOM = 8;
  const LINE_LAYERS = ['em_lines_county', 'em_lines_positive', 'em_line_rings_county', 'em_line_rings_positive'];
  const LINE_COLORS = { leaving: '#F0A06E', arriving: '#1C9CD9', between: '#737373' };
  const lineWidth = animals => +(1 + Math.min(5, Math.sqrt(Math.max(0, animals)) / 6)).toFixed(2);
  const PICK = '#c0392b', PAST = '#737373', SKETCH = '#1c5a83';
  const isDrawn = ['==', ['get', 'drawn'], true];
  // With positives picked (the page's picker), the others' marks and zones are drawn faded: a mark at this share of
  // its strength, a zone's fill and line by fade().
  const FADED = 0.3;
  const fade = (normal, faded) => ['case', ['==', ['get', 'faded'], true], faded, normal];
  const sketchKind = k => ['==', ['get', 'kind'], k];
  const empty = () => ({ type: 'FeatureCollection', features: [] });
  const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  const marks = list => ({ type: 'FeatureCollection', features: list.map((p, i) => ({ type: 'Feature', id: i + 1,
    geometry: { type: 'Point', coordinates: [p.lon, p.lat] },
    properties: { label: p.label, mark: M().markId(p.shape || 'circle', p.color) } })) });
  const hollow = list => ({ type: 'FeatureCollection', features: list.map((p, i) => ({ type: 'Feature', id: i + 1,
    geometry: { type: 'Point', coordinates: [p.lon, p.lat] }, properties: { label: p.label, color: p.color, r: p.r || 10, lat: p.lat, lon: p.lon } })) });
  const dots = list => ({ type: 'FeatureCollection', features: list.map((p, i) => ({ type: 'Feature', id: i + 1,
    geometry: { type: 'Point', coordinates: [p.lon, p.lat] },
    properties: { label: p.label, short: p.short || '', index: p.index === undefined ? '' : p.index,
      mark: positiveId(p), opacity: (p.past ? 0.55 : 1) * (p.faded ? FADED : 1), lon: p.lon, lat: p.lat, at: p.sharedAt || '',
      outside: !!p.outside, ring: p.outside ? ringId(p) : '' } })) });

  // A positive's mark: its animal's shape (rules.js animalShapeOf) filled in its status
  // color, with a white halo and a near-black outline, half larger than the circle before (radius 7 with zones, else
  // 5); a past one white inside with an edge in its status color, faded by the layer. A positive naming more than one
  // kind (rules.js animalShapesOf) gets each kind's shape side by side, the row centered on its spot. Drawn at
  // twice the size for sharp edges; made again when a basemap's new style asks for it.
  // a premises detected more than once (cases at the same map point) has a small dark teal badge
  // at the mark's top right with how many cases share the point (9+ past nine), whatever the dates shown.
  const OUTLINE = '#1a1a1a', HALO = 2, LARGER = 1.5, BADGE = '#245566', BADGE_R = 5.5;
  const shapesOf = p => (p.shapes && p.shapes.length ? p.shapes : [p.shape || 'circle']);
  const positiveId = p => 'em-positive:' + shapesOf(p).join('+') + ':' + (p.past ? 'past' : 'now') + ':' +
    (p.withZones ? 'zones' : 'none') + ':' + (p.shared > 1 ? p.shared : 1) + ':' + p.color;
  function positiveImage(shapes, past, withZones, color, shared) {
    // With a badge the picture has room around it on every side, so the mark stays centered on its spot.
    const k = 2, r = (withZones ? 7 : 5) * LARGER, pad = shared > 1 ? BADGE_R + 1 : 0, half = Math.ceil(r + 5 + 2 * HALO + pad);
    const step = 2 * (r + 1.25) + 2;   // one shape's width and a little room before the next
    const c = root.document.createElement('canvas');
    c.width = (2 * half + (shapes.length - 1) * step) * k;
    c.height = 2 * half * k;
    const g = c.getContext('2d');
    g.scale(k, k);
    g.lineJoin = 'round';
    shapes.forEach((shape, i) => {
      const path = new root.Path2D(root.WSDA.facilities.markPath(shape, half + i * step, half, r + 1.25));
      g.strokeStyle = '#ffffff';
      g.lineWidth = 1.6 + 2 * HALO;
      g.stroke(path);
      g.fillStyle = past ? '#ffffff' : color;
      g.fill(path);
      if (past) {
        g.strokeStyle = color;
        g.lineWidth = 3;
        g.stroke(path);
      }
      g.strokeStyle = OUTLINE;
      g.lineWidth = past ? 1 : 1.6;
      g.stroke(path);
    });
    if (shared > 1) {
      const x = half + (shapes.length - 1) * step + r * 0.8, y = half - r * 0.8;
      g.beginPath();
      g.arc(x, y, BADGE_R, 0, 2 * Math.PI);
      g.fillStyle = BADGE;
      g.fill();
      g.strokeStyle = '#ffffff';
      g.lineWidth = 1.2;
      g.stroke();
      g.fillStyle = '#ffffff';
      g.font = '700 ' + (shared > 9 ? 6.5 : 8) + 'px sans-serif';
      g.textAlign = 'center';
      g.textBaseline = 'middle';
      g.fillText(shared > 9 ? '9+' : String(shared), x, y + 0.5);
    }
    return g.getImageData(0, 0, c.width, c.height);
  }
  // a case outside Washington (the page's outside, rules.js placeOf) keeps its mark and gains a dashed ring
  // around it, a dark dash on a white line, drawn under the mark at full strength whether active or closed.
  // A mixed positive's ring is long enough for its row of shapes.
  const RING_DASH = [4, 3];
  const ringId = p => 'em-ring:' + shapesOf(p).length + ':' + (p.withZones ? 'zones' : 'none');
  function ringImage(n, withZones) {
    const k = 2, r = (withZones ? 7 : 5) * LARGER, R = r + 6.5, step = 2 * (r + 1.25) + 2, len = (n - 1) * step;
    const half = Math.ceil(R + 4), c = root.document.createElement('canvas');
    c.width = (2 * half + len) * k;
    c.height = 2 * half * k;
    const g = c.getContext('2d');
    g.scale(k, k);
    const ring = () => {
      g.beginPath();
      g.arc(half + len, half, R, -Math.PI / 2, Math.PI / 2);
      g.arc(half, half, R, Math.PI / 2, 3 * Math.PI / 2);
      g.closePath();
    };
    ring();
    g.strokeStyle = '#ffffff';
    g.lineWidth = 4.5;
    g.stroke();
    g.setLineDash(RING_DASH);
    ring();
    g.strokeStyle = OUTLINE;
    g.lineWidth = 2;
    g.stroke();
    return g.getImageData(0, 0, c.width, c.height);
  }
  function addPositive(map, id) {
    const ring = /^em-ring:(\d+):(zones|none)$/.exec(id);
    if (ring) {
      if (!map.hasImage(id)) map.addImage(id, ringImage(+ring[1], ring[2] === 'zones'), { pixelRatio: 2 });
      return;
    }
    const m = /^em-positive:([a-z+-]+):(past|now):(zones|none):(\d+):(.+)$/.exec(id);
    if (m && !map.hasImage(id)) map.addImage(id, positiveImage(m[1].split('+'), m[2] === 'past', m[3] === 'zones', m[5], +m[4]), { pixelRatio: 2 });
  }

  // The CVI premises' size by the zoom: 0.4 of full at the state's view (zoom 6 and out), full from zoom 10 in.
  const CVI_ZOOM = [6, 0.4, 10, 1];
  const cviSize = full => ['interpolate', ['linear'], ['zoom'], CVI_ZOOM[0], ['*', full, CVI_ZOOM[1]], CVI_ZOOM[2], ['*', full, CVI_ZOOM[3]]];

  const KIND = {
    isOwn: id => /^em_/.test(String(id)),
    scaleCorner: 'bottom-left',   // the legend covers the bottom right
    hoverLayers: () => POINT_LAYERS.concat(ZONE_LAYERS, SHADE_LAYERS),
    sources(st) {
      const d = st.em || {};
      return Object.assign({}, M().WA_KIND.sources(st), {
        [SRC.zones]: { type: 'geojson', data: d.zones || empty() },
        [SRC.pastZones]: { type: 'geojson', data: d.pastZones || empty() },
        [SRC.outside]: { type: 'geojson', data: d.outside || empty() },
        [SRC.inside]: { type: 'geojson', data: d.inside || empty() },
        [SRC.positives]: { type: 'geojson', data: d.positives || empty() },
        [SRC.pick]: { type: 'geojson', data: d.pick || empty() },
        [SRC.draw]: { type: 'geojson', data: d.draw || empty() },
        [SRC.cvi]: { type: 'geojson', data: d.cvi || empty() },
        [SRC.lines]: { type: 'geojson', data: d.lines || empty() },
        [SRC.lineRings]: { type: 'geojson', data: d.lineRings || empty() },
        [SRC.shade]: { type: 'geojson', data: d.shade || empty() }
      });
    },
    layers(st) {
      return M().WA_KIND.layers(st).concat([
        { id: 'em_shade_fill', type: 'fill', source: SRC.shade, paint: { 'fill-color': ['get', 'color'], 'fill-opacity': SHADE_OPACITY } },
        { id: 'em_shade_line', type: 'line', source: SRC.shade, paint: { 'line-color': '#7a7a7a', 'line-width': 0.8 } },
        { id: 'em_zone_fill', type: 'fill', source: SRC.zones,
          paint: { 'fill-color': ['get', 'color'], 'fill-opacity': fade(0.16, 0.04) } },
        { id: 'em_zone_line', type: 'line', source: SRC.zones, filter: ['!', isDrawn],
          paint: { 'line-color': ['get', 'color'], 'line-width': 2, 'line-opacity': fade(1, FADED) } },
        { id: 'em_zone_dash', type: 'line', source: SRC.zones, filter: isDrawn,
          paint: { 'line-color': ['get', 'color'], 'line-width': 2.5, 'line-dasharray': [3, 2], 'line-opacity': fade(1, FADED) } },
        { id: 'em_past_fill', type: 'fill', source: SRC.pastZones, paint: { 'fill-color': PAST, 'fill-opacity': fade(0.05, 0.02) } },
        { id: 'em_past_line', type: 'line', source: SRC.pastZones,
          paint: { 'line-color': PAST, 'line-width': 1.5, 'line-opacity': fade(0.8, 0.8 * FADED), 'line-dasharray': [3, 2] } },
        M().markLayer('em_outside', SRC.outside, ['get', 'mark'], { size: 0.7, opacity: 0.35 }),
        M().markLayer('em_inside', SRC.inside, ['get', 'mark'], { size: 1, opacity: 1 }),
        ...['county', 'positive'].flatMap(level => {
          const zoom = level === 'county' ? { maxzoom: LINE_ZOOM } : { minzoom: LINE_ZOOM }, on = ['==', ['get', 'level'], level];
          return [Object.assign({ id: 'em_lines_' + level, type: 'line', source: SRC.lines, filter: on, layout: { 'line-cap': 'round' },
            paint: { 'line-color': ['get', 'color'], 'line-width': ['get', 'w'], 'line-offset': ['get', 'off'], 'line-opacity': 0.6 } }, zoom),
          Object.assign({ id: 'em_line_rings_' + level, type: 'circle', source: SRC.lineRings, filter: on,
            paint: { 'circle-radius': 7, 'circle-opacity': 0, 'circle-stroke-color': ['get', 'color'], 'circle-stroke-width': ['get', 'w'],
              'circle-stroke-opacity': 0.8 } }, zoom)];
        }),
        // A CVI premises: a ring in its end's color on a white halo, so it shows over a site and the shading; small at
        // the state's view, where many can lie close together, and full size from a county's view in (CVI_ZOOM).
        { id: 'em_cvi_halo', type: 'circle', source: SRC.cvi, paint: { 'circle-radius': cviSize(['get', 'r']), 'circle-opacity': 0,
          'circle-stroke-color': '#ffffff', 'circle-stroke-width': cviSize(6) } },
        { id: 'em_cvi', type: 'circle', source: SRC.cvi, paint: { 'circle-radius': cviSize(['get', 'r']), 'circle-opacity': 0,
          'circle-stroke-color': ['get', 'color'], 'circle-stroke-width': cviSize(3.5) } },
        { id: 'em_ring', type: 'symbol', source: SRC.positives, filter: ['==', ['get', 'outside'], true],
          layout: { 'icon-image': ['get', 'ring'], 'icon-allow-overlap': true, 'icon-ignore-placement': true },
          paint: { 'icon-opacity': ['get', 'opacity'] } },
        M().markLayer('em_positives', SRC.positives, ['get', 'mark'], { size: 1, opacity: ['get', 'opacity'] }),
        { id: 'em_pick', type: 'circle', source: SRC.pick, paint: { 'circle-radius': 9, 'circle-color': '#ffffff',
          'circle-opacity': 0.35, 'circle-stroke-color': PICK, 'circle-stroke-width': 2.5 } },
        { id: 'em_draw_fill', type: 'fill', source: SRC.draw, filter: sketchKind('fill'),
          paint: { 'fill-color': SKETCH, 'fill-opacity': 0.1 } },
        { id: 'em_draw_side', type: 'line', source: SRC.draw, filter: sketchKind('side'),
          paint: { 'line-color': SKETCH, 'line-width': 2.5 } },
        { id: 'em_draw_next', type: 'line', source: SRC.draw, filter: sketchKind('next'),
          paint: { 'line-color': ['get', 'color'], 'line-width': 2, 'line-dasharray': [2, 1.5] } },
        { id: 'em_draw_mid', type: 'circle', source: SRC.draw, filter: sketchKind('mid'), paint: { 'circle-radius': 4,
          'circle-color': '#ffffff', 'circle-opacity': 0.9, 'circle-stroke-color': ['get', 'color'], 'circle-stroke-width': 1.5 } },
        { id: 'em_draw_corner', type: 'circle', source: SRC.draw, filter: sketchKind('corner'), paint: { 'circle-radius': ['get', 'r'],
          'circle-color': '#ffffff', 'circle-stroke-color': ['get', 'color'], 'circle-stroke-width': 2.5 } }
      ]);
    },
    draw: (st, d) => draw(st, d, false),
    attach: st => attach(st)
  };

  // Makes the Emergency map in the container: the shared map with this kind's layers, empty until files are loaded.
  function create(container, geo, onReady, onError) {
    const st = M().create(container, geo, onReady, onError, KIND);
    st.em = { zones: empty(), pastZones: empty(), outside: empty(), inside: empty(), positives: empty(), pick: empty(),
      draw: empty(), cvi: empty(), shade: empty(), tips: [], tipFoot: '' };
    st.onFit = () => fit(st);
    M().setLines(st, true);
    return st;
  }

  // Draws the page's data on the map, or keeps it until the map is ready (or done switching its background).
  function draw(st, d, fitView) {
    if (st.failed) return;
    if (!st.ready || st.switching) { st.pending = { d }; st.fitPending = st.fitPending || !!fitView; return; }
    st.last = { d };
    st.clearHover();
    st.em = {
      zones: { type: 'FeatureCollection', features: d.zones || [] },
      pastZones: { type: 'FeatureCollection', features: d.pastZones || [] },
      outside: marks(d.outside || []),
      inside: marks(d.inside || []),
      positives: dots(d.positives || []),
      cvi: hollow(d.cvi || []),
      lines: lineFeatures(d.lines || [], false),
      lineRings: lineFeatures(d.lines || [], true),
      lineTips: (d.lines || []).map(l => l.tip),
      edges: (d.lines || []).filter(l => l.outside && !l.within),
      shade: { type: 'FeatureCollection', features: d.shade || [] },
      pick: st.em.pick,
      draw: st.em.draw,
      tips: d.zoneTips || [],
      tipFoot: d.tipFoot || '',
      shared: d.shared || {}
    };
    // The marks' pictures first, so the marks show as soon as the map has drawn.
    (d.outside || []).concat(d.inside || []).forEach(p => M().addMark(st.map, p.shape || 'circle', p.color));
    (d.positives || []).forEach(p => {
      addPositive(st.map, positiveId(p));
      if (p.outside) addPositive(st.map, ringId(p));
    });
    Object.keys(SRC).forEach(k => { if (st.map.getSource(SRC[k])) st.map.getSource(SRC[k]).setData(st.em[k]); });
    st.bounds = d.bounds || null;
    st.drawn = { zones: st.em.zones.features.length, pastZones: st.em.pastZones.features.length,
      outside: st.em.outside.features.length,
      inside: st.em.inside.features.length, positives: st.em.positives.features.length, cvi: st.em.cvi.features.length,
      rings: st.em.positives.features.filter(f => f.properties.outside).length,
      lines: st.em.lines.features.length, lineRings: st.em.lineRings.features.length, shade: st.em.shade.features.length };   // test hook
    if (fitView || st.fitPending) { st.fitPending = false; fit(st); }
    placeEdges(st);
  }

  // The lines as features: each line from its end in a zone to its far end (lines) or, both ends at one point, a ring
  // there (rings). Leaving and arriving between the same places side by side: offset to either side of the line.
  function lineFeatures(lines, rings) {
    return { type: 'FeatureCollection', features: lines.map((l, lid) => ({ l, lid })).filter(x => !!x.l.within === rings).map(({ l, lid }) => {
      const w = lineWidth(l.animals);
      return { type: 'Feature', geometry: rings ? { type: 'Point', coordinates: l.from } : { type: 'LineString', coordinates: [l.from, l.to] },
        properties: { level: l.level, kind: l.kind, color: LINE_COLORS[l.kind] || LINE_COLORS.between, w, lid,
          off: l.kind === 'between' ? 0 : +((l.kind === 'leaving' ? 1 : -1) * (w / 2 + 0.6)).toFixed(2) } };
    }) };
  }
  // Another state's end off the map: where its lines leave the view, a label names the state and its CVIs (one label
  // per state, at the mean of those spots, kept clear of the legend and of each other). Placed again at each move.
  function placeEdges(st) {
    const map = st.map, box = map.getContainer();
    box.querySelectorAll('.em-edge').forEach(x => x.remove());
    if (!st.em || !st.em.edges || !st.em.edges.length) return;
    const level = map.getZoom() >= LINE_ZOOM ? 'positive' : 'county';
    const W = box.clientWidth, H = box.clientHeight, PAD = 6, by = new Map();
    for (const l of st.em.edges.filter(x => x.level === level)) {
      const p0 = map.project(l.from), p1 = map.project(l.to);
      if (p1.x >= 0 && p1.x <= W && p1.y >= 0 && p1.y <= H) continue;
      let t = 1;
      const dx = p1.x - p0.x, dy = p1.y - p0.y;
      [[-dx, p0.x - PAD], [dx, W - PAD - p0.x], [-dy, p0.y - PAD], [dy, H - PAD - p0.y]].forEach(([pp, q]) => { if (pp > 0) t = Math.min(t, q / pp); });
      if (t <= 0) continue;
      const s = by.get(l.farName) || { x: 0, y: 0, n: 0, cvis: 0 };
      s.x += p0.x + t * dx; s.y += p0.y + t * dy; s.n++; s.cvis += l.cvis;
      by.set(l.farName, s);
    }
    const lg = st.legendRect ? st.legendRect() : null, cr = box.getBoundingClientRect();
    const legend = lg ? { left: lg.left - cr.left, top: lg.top - cr.top, w: lg.width, h: lg.height } : null;
    const hits = (a, b) => a.left < b.left + b.w && b.left < a.left + a.w && a.top < b.top + b.h && b.top < a.top + a.h;
    const placed = [];
    for (const [name, s] of by) {
      const x = s.x / s.n, y = s.y / s.n, el = document.createElement('div');
      el.className = 'em-edge';
      el.textContent = (y > H - 20 ? '\u2193 ' : x < 20 ? '\u2190 ' : x > W - 20 ? '\u2192 ' : '\u2191 ') + name + ' (' + s.cvis + ' CVI' + (s.cvis === 1 ? '' : 's') + ')';
      box.append(el);
      const w = el.offsetWidth, h = el.offsetHeight;
      const r = { left: Math.max(4, Math.min(W - w - 4, x - w / 2)), top: Math.max(4, Math.min(H - h - 24, y - h / 2)), w, h };
      if (legend && hits(r, legend)) r.left = Math.max(4, legend.left - w - 6);
      for (let i = 0; i < 6 && placed.some(b => hits(r, b)); i++) r.top = Math.max(4, r.top - h - 4);
      placed.push(r);
      el.style.left = r.left + 'px'; el.style.top = r.top + 'px';
    }
  }

  // The view: what is drawn (viewBounds), else Washington. The legend's width is kept clear on the right (st.legendWidth,
  // set by the page: 0 when the legend is not over the map), so no positive sits under it. The edge of 60 pixels keeps
  // a mark at the edge (about 20 pixels from its middle to a square's corner) clear of the map's buttons (about 40).
  const EDGE = 60;
  function fit(st) {
    if (!st.ready || st.failed) return;
    const right = EDGE + (st.legendWidth ? st.legendWidth() : 0);
    if (st.bounds) st.map.fitBounds([[st.bounds[0], st.bounds[1]], [st.bounds[2], st.bounds[3]]],
      { padding: { top: EDGE, bottom: EDGE, left: EDGE, right }, maxZoom: 11, animate: false });
    else M().fitView(st);
  }

  // The box the view takes in: every zone and past zone drawn and every positive shown, as [west, south, east,
  // north], or null when nothing is.
  function viewBounds(zones, pastZones, positives) {
    let b = null;
    const grow = (lon, lat) => {
      b = b ? [Math.min(b[0], lon), Math.min(b[1], lat), Math.max(b[2], lon), Math.max(b[3], lat)] : [lon, lat, lon, lat];
    };
    zones.concat(pastZones).forEach(f => (f.geometry.type === 'Polygon' ? [f.geometry.coordinates] : f.geometry.coordinates)
      .forEach(poly => poly[0].forEach(([lon, lat]) => grow(lon, lat))));
    positives.forEach(p => grow(p.lon, p.lat));
    return b;
  }

  // ── Add a point on the map (Premise Lookup's Pick on map) ──
  function setPicking(st, on, onPick) {
    st.picking = !!on;
    st.onPick = onPick || null;
    st.map.getContainer().classList.toggle('picking', st.picking);
  }
  // Marks the point picked on the map ([lon, lat]), or clears the mark when there is none.
  function setPick(st, lonlat) {
    st.em.pick = lonlat ? { type: 'FeatureCollection', features: [{ type: 'Feature', id: 1,
      geometry: { type: 'Point', coordinates: lonlat }, properties: {} }] } : empty();
    if (st.ready && !st.failed && st.map.getSource(SRC.pick)) st.map.getSource(SRC.pick).setData(st.em.pick);
  }

  // The drawing's sketch (draw.js), kept for a background change.
  function setSketch(st, features) {
    st.em.draw = { type: 'FeatureCollection', features: features || [] };
    if (st.ready && !st.failed && st.map.getSource(SRC.draw)) st.map.getSource(SRC.draw).setData(st.em.draw);
  }

  // The hover under a point of the screen: every positive there; else the site on top; each its label's first line
  // as the heading. Else every zone there, smallest ring first, grouped under their positive's name, then the "as
  // of" line. Null when nothing is there.
  function hoverAt(st, point) {
    const map = st.map;
    const query = ids => {
      const layers = ids.filter(id => map.getLayer(id));
      return layers.length ? map.queryRenderedFeatures(point, { layers }) : [];
    };
    const points = query(POINT_LAYERS);
    const item = label => { const lines = String(label).split('\n'); return { head: lines[0], lines: lines.slice(1) }; };
    if (points.length) {
      // A CVI premises' ring: every end at that spot, then the site under it, so the ring hides no site.
      if (points[0].layer.id === 'em_cvi') {
        const ends = [...new Set(points.filter(f => f.layer.id === 'em_cvi').map(f => String(f.properties.label)))];
        const site = points.find(f => f.layer.id !== 'em_cvi');
        return { items: ends.concat(site ? [String(site.properties.label)] : []).map(item), foot: '', points: true };
      }
      if (points[0].layer.id !== 'em_positives') return { items: [item(points[0].properties.label)], foot: '', points: true };
      const ps = points.filter(f => f.layer.id === 'em_positives');
      const labels = [...new Set(ps.map(f => String(f.properties.label)))];
      // A map point with more than one case: a box naming each case at it, with its dates.
      const shared = [...new Set(ps.map(f => String(f.properties.at || '')).filter(at => st.em.shared[at]))].map(at => st.em.shared[at]);
      return Object.assign({ items: labels.map(item), foot: '', points: true }, shared.length ? { shared } : {});
    }
    const lines = linesAt(st, point);
    if (lines.length) return { items: lines, foot: '', points: true, lines: true };
    const zones = zonesAt(st, point);
    if (!zones) {
      const c = countyAt(st, point);
      return c ? { items: [{ head: c.head, lines: c.lines }], foot: '', points: false, county: c.county } : null;
    }
    const context = pcItems(st, point);
    if (context.length) zones.context = context;
    return zones;
  }
  // The movement lines within a few pixels of a point (a thin line is hard to point at), each line's lines once, the
  // thickest first; a ring by its outline.
  function linesAt(st, point) {
    const map = st.map, layers = LINE_LAYERS.filter(id => map.getLayer(id));
    if (!layers.length || !st.em || !st.em.lineTips) return [];
    const x = Array.isArray(point) ? point[0] : point.x, y = Array.isArray(point) ? point[1] : point.y, R = 4;
    const found = map.queryRenderedFeatures([[x - R, y - R], [x + R, y + R]], { layers });
    const lids = [...new Set(found.sort((a, b) => b.properties.w - a.properties.w).map(f => f.properties.lid))];
    return lids.map(i => st.em.lineTips[i]).filter(Boolean);
  }
  // The shaded county under a point: its name and count, or null.
  function countyAt(st, point) {
    const map = st.map, layers = SHADE_LAYERS.filter(id => map.getLayer(id));
    const f = layers.length ? map.queryRenderedFeatures(point, { layers })[0] : null;
    return f ? { head: String(f.properties.head), lines: [String(f.properties.line)], county: String(f.properties.county) } : null;
  }
  // The zones under a point, smallest ring first, grouped under their positive's name (or the zone's), with the "as of"
  // line; null when none.
  function zonesAt(st, point) {
    const map = st.map, layers = ZONE_LAYERS.filter(id => map.getLayer(id));
    const lines = new Map();
    for (const f of layers.length ? map.queryRenderedFeatures(point, { layers }) : []) {
      for (const t of st.em.tips[f.properties.zid] || []) {
        const key = t.head + '\r' + t.text;
        if (!lines.has(key)) lines.set(key, t);
      }
    }
    if (!lines.size) return null;
    const sorted = [...lines.values()].sort((a, b) => a.km - b.km || (a.text < b.text ? -1 : a.text > b.text ? 1 : 0));
    const groups = new Map();
    for (const t of sorted) {
      if (!groups.has(t.head)) groups.set(t.head, []);
      groups.get(t.head).push(t.text);
    }
    return { items: [...groups].map(([head, rows]) => ({ head, lines: rows })), foot: st.em.tipFoot, points: false };
  }

  // The hover (points on hover, the rest on a click): over positives, the first one's short line ("BP-014 ·
  // active · Yakima"), and how many are there when more than one; over a CVI premises or a site, its first two lines
  // (and how many are there). None over a zone alone: its lines and the population are in the click's popup.
  function shortAt(st, point) {
    const map = st.map, layers = POINT_LAYERS.filter(id => map.getLayer(id));
    const points = layers.length ? map.queryRenderedFeatures(point, { layers }) : [];
    if (!points.length) {
      const l = linesAt(st, point);
      if (l.length) return { head: l[0].head, lines: l[0].lines.concat(l.length > 1 ? [(l.length - 1) + ' more line' + (l.length > 2 ? 's' : '') + ' here: click for more'] : []) };
      const c = countyAt(st, point);
      return c ? { head: c.head, lines: c.lines } : null;
    }
    const distinct = list => [...new Map(list.map(f => [String(f.properties.label), f])).values()];
    if (points[0].layer.id === 'em_positives') {
      const ps = distinct(points.filter(f => f.layer.id === 'em_positives'));
      return { head: String(ps[0].properties.short || String(ps[0].properties.label).split('\n')[0]),
        lines: ps.length > 1 ? [ps.length + ' positives here: click for more'] : [] };
    }
    const lines = String(points[0].properties.label).split('\n'), n = distinct(points).length;
    return { head: lines[0], lines: lines.slice(1, 2).concat(n > 1 ? [n + ' here: click for more'] : []) };
  }
  // What a click finds: the hover's full lines (hoverAt), the positives there (their indexes, topmost first; added
  // points left out), the CVI premises' points (in the order of the CVI items), the zones under it and the population.
  function selectAt(st, point) {
    const detail = hoverAt(st, point);
    if (!detail) return null;
    const map = st.map, layers = POINT_LAYERS.filter(id => map.getLayer(id));
    const points = detail.points && layers.length ? map.queryRenderedFeatures(point, { layers }) : [];
    const positives = [...new Set(points.filter(f => f.layer.id === 'em_positives' && typeof f.properties.index === 'number')
      .map(f => f.properties.index))];
    const seen = new Set(), cvi = [];
    points.filter(f => f.layer.id === 'em_cvi').forEach(f => {
      const label = String(f.properties.label);
      if (!seen.has(label)) { seen.add(label); cvi.push({ lat: f.properties.lat, lon: f.properties.lon }); }
    });
    return { detail, positives, cvi: points.length && points[0].layer.id === 'em_cvi' ? cvi : [],
      zones: detail.lines || detail.county ? null : detail.points ? zonesAt(st, point) : detail, context: detail.lines ? [] : pcItems(st, point),
      county: detail.county || null };
  }

  // The population layers under the pointer, for the zone hover (outside the zones the shared map's own hover shows
  // them): a city's limits or else a place (one outline), and the tract's density; population.js writes the lines.
  const PC_HOVER = [['cities', 'pc-cities-fill'], ['places', 'pc-places-fill'], ['density', 'pc-density']];
  function pcItems(st, point) {
    const PN = root.WSDA && root.WSDA.population, on = st.pc && st.pc.on;
    if (!PN || !on) return [];
    const out = [];
    for (const [layer, id] of PC_HOVER) {
      if (!on[layer] || !st.map.getLayer(id) || (layer === 'places' && out.length)) continue;
      const f = st.map.queryRenderedFeatures(point, { layers: [id] })[0];
      if (!f) continue;
      const lines = PN.hoverLines(layer, f.properties);
      out.push({ head: lines[0], lines: lines.slice(1) });
    }
    return out;
  }

  // The hover as HTML, every value escaped: each item's heading in bold over its lines; the positives and sites
  // apart by a thin line, the zones' groups by a small gap; the "as of" line in gray; the population lines last,
  // under a thin line.
  function hoverHtml(hover) {
    const html = it => '<div class="tip-item">' + (it.head ? '<strong>' + esc(it.head) + '</strong>' +
      (it.lines.length ? '<br>' : '') : '') + it.lines.map(esc).join('<br>') + '</div>';
    return hover.items.map(html).join(hover.points ? '<hr>' : '') +
      (hover.shared ? hover.shared.map(s => '<div class="tip-shared">' + esc(s.head) + '<br>' + s.lines.map(esc).join('<br>') + '</div>').join('') : '') +
      (hover.foot ? '<div class="tip-foot">' + esc(hover.foot) + '</div>' : '') +
      (hover.context ? '<hr>' + hover.context.map(html).join('') : '');
  }

  // The hover's and the popup's lines as one text (the test hooks hoverLabel and popupLabel).
  const textOf = hover => {
    const text = it => [it.head].concat(it.lines).join('\n');
    return hover.items.map(text).concat((hover.shared || []).map(text), hover.foot || [], (hover.context || []).map(text)).join('\n\n');
  };
  // A short tooltip for the point under the pointer; a click opens a popup that stays (until its x, a click on the
  // map off any point or zone, or the next click). While picking a spot ("Pick on map") the click gives the spot to
  // the page, and while drawing or editing a zone draw.js has it: no popup then. Ctrl-click (Cmd-click on a Mac) on
  // a positive calls st.onToggle(index) instead. The popup's content: st.onSelect(info) (a node), else the full lines.
  function attach(st) {
    const map = st.map;
    // Never wider than the screen: on a phone the map is narrower than 320 pixels.
    // The hover lets clicks through to the map (its arrow sits at the pointer).
    const tip = new root.maplibregl.Popup({ closeButton: false, closeOnClick: false, className: 'em-tip', maxWidth: 'min(320px, calc(100vw - 48px))' });
    const pop = new root.maplibregl.Popup({ closeButton: true, closeOnClick: false, className: 'em-pop', focusAfterOpen: false,
      maxWidth: 'min(340px, calc(100vw - 48px))' });
    pop.on('close', () => { st.popupLabel = null; st.popupInfo = null; });
    // A card never runs past the map's edge, which would hide its lower part (the map clips it): at most the room on
    // the roomier side of its point, so MapLibre opens it on that side and a long card scrolls inside.
    const fitPop = () => {
      const box = pop.getElement() && pop.getElement().querySelector('.maplibregl-popup-content');
      if (!box) return;
      const y = map.project(pop.getLngLat()).y, room = Math.max(y, map.getContainer().clientHeight - y) - 28;
      box.style.maxHeight = Math.max(120, Math.min(420, Math.round(root.innerHeight * 0.6), Math.floor(room))) + 'px';
    };
    map.on('move', () => { if (pop.isOpen()) fitPop(); });
    st.clearHover = () => { map.getCanvas().style.cursor = ''; tip.remove(); st.hoverLabel = null; };
    st.closePopup = () => pop.remove();
    st.hoverAt = point => hoverAt(st, point);   // test hook: the lines a click there shows
    map.on('mousemove', e => {
      if (st.switching) return;
      if (st.drawing) { st.clearHover(); return; }
      const hover = shortAt(st, e.point);
      if (!hover) { st.clearHover(); return; }
      map.getCanvas().style.cursor = st.picking ? '' : 'pointer';
      st.hoverLabel = [hover.head].concat(hover.lines).join('\n');   // test hook
      tip.setLngLat(e.lngLat).setHTML('<div class="tip-item"><strong>' + esc(hover.head) + '</strong>' +
        hover.lines.map(l => '<br>' + esc(l)).join('') + '</div>').addTo(map);
    });
    map.getCanvas().addEventListener('mouseleave', () => st.clearHover());
    map.on('styleimagemissing', e => addPositive(map, e.id));
    map.on('moveend', () => placeEdges(st));
    // A map mode on when the button went down keeps the whole click, even when that click ends it (the click that
    // places a circle, or picks the spot).
    const pressed = () => { st.modeAtPress = !!(st.drawing || st.picking); };
    map.on('mousedown', pressed);
    map.on('touchstart', pressed);
    map.on('click', e => {
      if (st.switching) return;
      if (st.picking) { if (st.onPick) st.onPick(e.lngLat.lng, e.lngLat.lat); return; }
      if (st.drawing || st.modeAtPress) { st.modeAtPress = false; return; }
      const info = selectAt(st, e.point);
      const ev = e.originalEvent || {};
      if ((ev.ctrlKey || ev.metaKey) && info && info.positives.length && st.onToggle) { st.onToggle(info.positives[0]); return; }
      if (!info) { pop.remove(); return; }
      info.lngLat = [e.lngLat.lng, e.lngLat.lat];
      const node = st.onSelect ? st.onSelect(info) : null;
      if (node) pop.setDOMContent(node); else pop.setHTML(hoverHtml(info.detail));
      pop.setLngLat(e.lngLat).addTo(map);
      fitPop();
      pop.setLngLat(e.lngLat);   // placed again with its height fitted
      tip.remove();
      st.popupLabel = textOf(info.detail);   // test hook: the full lines found
      st.popupInfo = info;
    });
  }

  // The ring shapes of ring sites, in their ring's color: each ring between its distance and the one inside it.
  // Each feature also says its site (the site's place in sites) and its ring (the ring's place in rings).
  function zoneFeatures(sites, rings, n, unit) {
    const P = root.WSDA.proximity, toKm = root.WSDA.emergencyRules.toKm;
    return sites.flatMap((s, site) => P.bandShapes(s, n || 120).map(f => {
      let ring = rings.findIndex(r => toKm(r.distance, unit) === f.properties.outerKm);
      if (ring < 0) ring = rings.length - 1;
      f.properties = Object.assign({}, f.properties, { color: rings[ring].color, label: rings[ring].label, site, ring });
      return f;
    }));
  }

  // Zone polygons as features in one color; a zone drawn on the map marked drawn, for its dashed outline.
  function polygonFeatures(zones, color) {
    return zones.map((z, i) => ({ type: 'Feature', id: i + 1, geometry: z.geometry,
      properties: { color, label: z.name, drawn: z.source === 'drawn' } }));
  }

  root.WSDA = root.WSDA || {};
  root.WSDA.emergencyMap = { LINE_ZOOM, LINE_COLORS, lineWidth, create, draw, fit, viewBounds, setPicking, setPick, setSketch, hoverAt, shortAt, selectAt, hoverHtml, zoneFeatures, polygonFeatures,
    KIND, SRC };
})(typeof window !== 'undefined' ? window : globalThis);
