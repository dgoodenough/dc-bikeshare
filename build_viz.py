"""
Build the bikeshare map visualization.
Reads map_data.json and produces bikeshare_map.html with the data embedded.

Usage (in notebook or terminal):
    %run build_viz.py
    # or: python build_viz.py
"""

import json
from pathlib import Path

DATA_PATH = "map_data.json"
OUT_PATH = "bikeshare_map.html"

print("Reading map data...")
with open(DATA_PATH, encoding="utf-8") as f:
    json_data = f.read().strip()

# Validate it parses
d = json.loads(json_data)
print(f"  Stations: {len(d['stations'])}, Dockless cells: {len(d['dockless'])}, Months: {len(d['months'])}")

HTML_TEMPLATE = r'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Capital Bikeshare — Station Usage Map</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>
  * { margin: 0; padding: 0; box-sizing: border-box; }
  body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', system-ui, sans-serif; background: #1a1a2e; color: #e0e0e0; display: flex; flex-direction: column; height: 100vh; height: 100dvh; }
  .map-wrap { position: relative; flex: 1; min-height: 0; }
  #map { width: 100%; height: 100%; }
  .controls {
    height: 120px; background: #16213e; padding: 12px 24px;
    display: flex; flex-direction: column; justify-content: center; gap: 8px;
    border-top: 1px solid #0f3460;
  }
  .controls-top {
    display: flex; align-items: center; justify-content: space-between; gap: 16px;
  }
  .month-label {
    font-size: 28px; font-weight: 700; color: #e94560;
    min-width: 140px; text-align: center; font-variant-numeric: tabular-nums;
  }
  .stats {
    display: flex; gap: 24px; font-size: 13px; color: #a0a0b8;
  }
  .stats span { font-weight: 600; }
  .stats em { font-style: normal; }
  .stat-electric { color: #00d4aa; }
  .stat-classic { color: #4a9eff; }
  .stat-dockless { color: #ff9f43; }
  .stat-total { color: #e0e0e0; }
  .slider-row {
    display: flex; align-items: center; gap: 12px;
  }
  input[type=range] {
    flex: 1; height: 6px; -webkit-appearance: none; appearance: none;
    background: #0f3460; border-radius: 3px; outline: none;
  }
  input[type=range]::-webkit-slider-thumb {
    -webkit-appearance: none; width: 18px; height: 18px;
    background: #e94560; border-radius: 50%; cursor: pointer;
    border: 2px solid #fff;
  }
  input[type=range]::-moz-range-thumb {
    width: 18px; height: 18px; background: #e94560;
    border-radius: 50%; cursor: pointer; border: 2px solid #fff;
  }
  .btn {
    background: #0f3460; border: 1px solid #1a4080; color: #e0e0e0;
    padding: 6px 14px; border-radius: 4px; cursor: pointer; font-size: 13px;
    white-space: nowrap;
  }
  .btn:hover { background: #1a4080; }
  .btn.active { background: #e94560; border-color: #e94560; }

  .legend {
    background: rgba(22, 33, 62, 0.92); padding: 10px 14px; border-radius: 8px;
    font-size: 12px; line-height: 1.8; border: 1px solid #0f3460;
    box-shadow: 0 2px 8px rgba(0,0,0,0.4);
  }
  .legend-item { display: flex; align-items: center; gap: 8px; }
  .legend-swatch {
    width: 14px; height: 14px; border-radius: 50%; flex-shrink: 0;
  }

  .legend-title { font-weight: 700; }
  .legend-note { font-size: 11px; color: #a0a0b8; line-height: 1.5; }
  .legend-ramp { display: flex; margin-top: 4px; }
  .legend-ramp i { flex: 1; height: 12px; }
  .legend-ends { display: flex; justify-content: space-between; gap: 16px; }
  .legend-options { display: flex; gap: 6px; margin-top: 6px; }
  .legend-options .btn { flex: 1; padding: 3px 8px; font-size: 12px; }

  .station-tooltip {
    background: rgba(22, 33, 62, 0.95) !important;
    border: 1px solid #0f3460 !important;
    color: #e0e0e0 !important;
    border-radius: 6px !important;
    padding: 8px 12px !important;
    font-size: 13px !important;
    box-shadow: 0 2px 8px rgba(0,0,0,0.5) !important;
  }
  .station-tooltip .tip-name { font-weight: 700; margin-bottom: 4px; font-size: 14px; }
  .station-tooltip .tip-row { display: flex; justify-content: space-between; gap: 16px; }
  .station-tooltip .tip-electric { color: #00d4aa; }
  .station-tooltip .tip-classic { color: #4a9eff; }
  .leaflet-popup-tip { display: none !important; }

  .chart-panel {
    position: absolute; left: 16px; bottom: 16px; z-index: 1000;
    width: min(560px, calc(100vw - 32px));
    background: rgba(22, 33, 62, 0.97); border: 1px solid #0f3460; border-radius: 8px;
    box-shadow: 0 4px 16px rgba(0,0,0,0.5); padding: 12px 14px 10px;
    display: none;
  }
  .chart-panel.open { display: flex; flex-direction: column; }
  .chart-panel.expanded { top: 16px; right: 16px; width: auto; z-index: 1200; }
  .chart-wrap { height: 190px; }
  .chart-panel.expanded .chart-wrap { flex: 1; height: auto; min-height: 0; }
  .chart-panel.expanded svg { position: absolute; }
  .chart-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; }
  .chart-title { font-size: 15px; font-weight: 700; }
  .chart-sub { font-size: 12px; color: #a0a0b8; margin-top: 2px; }
  .chart-stats { font-size: 12px; color: #a0a0b8; margin-top: 2px; }
  .chart-stats:empty { display: none; }
  .icon-btn {
    background: none; border: none; color: #a0a0b8; font-size: 20px; line-height: 1;
    cursor: pointer; padding: 0 4px;
  }
  .icon-btn:hover { color: #e0e0e0; }
  .chart-buttons { display: flex; gap: 6px; flex-shrink: 0; }
  .chart-legend { display: flex; gap: 14px; font-size: 12px; color: #a0a0b8; margin: 8px 0 4px; }
  .chart-legend span { display: inline-flex; align-items: center; gap: 6px; }
  .chart-legend i { width: 10px; height: 10px; border-radius: 2px; display: inline-block; }
  .chart-wrap { position: relative; overflow: visible; }
  .chart-wrap svg { display: block; }
  .chart-wrap .axis { fill: #8a8aa3; font-size: 10px; font-variant-numeric: tabular-nums; }
  .chart-wrap .grid { stroke: #2a3558; stroke-width: 1; }
  .chart-wrap .hit { fill: transparent; cursor: pointer; }
  .chart-wrap .hit:hover, .chart-wrap .hit.hover { fill: rgba(255,255,255,0.06); }
  .chart-wrap .current { fill: none; stroke: #e94560; stroke-width: 1.5; }
  .chart-tip {
    position: absolute; pointer-events: none; display: none; white-space: nowrap;
    background: #0f1830; border: 1px solid #1a4080; border-radius: 6px;
    padding: 6px 10px; font-size: 12px; line-height: 1.5; color: #e0e0e0;
    box-shadow: 0 2px 8px rgba(0,0,0,0.5); transform: translate(-50%, calc(-100% - 8px));
  }
  .chart-panel.expanded .chart-tip { transform: none; }
  .chart-tip b { font-weight: 700; }
  .chart-tip .row { display: flex; justify-content: space-between; gap: 14px; }
  .chart-tip .sw { display: inline-block; width: 8px; height: 8px; border-radius: 2px; margin-right: 6px; }
  .chart-hint { font-size: 11px; color: #8a8aa3; margin-top: 4px; }

  .toolbar {
    display: flex; align-items: center; gap: 8px; flex-wrap: wrap; padding: 8px 12px;
    background: #16213e; border-bottom: 1px solid #0f3460; position: relative; z-index: 1300;
  }
  .modes { display: flex; border: 1px solid #1a4080; border-radius: 6px; overflow: hidden; margin-right: 8px; }
  .modes button {
    display: flex; align-items: center; justify-content: center; gap: 7px; background: #0f1830; border: none;
    color: #a0a0b8; font: inherit; font-size: 14px; font-weight: 600; padding: 7px 16px; cursor: pointer; white-space: nowrap;
  }
  .modes button:hover { color: #e0e0e0; }
  .modes button[aria-pressed=true] { background: #e94560; color: #fff; }
  .modes button:focus-visible { outline: 2px solid #4a9eff; outline-offset: -3px; }
  .live-dot { width: 8px; height: 8px; border-radius: 50%; background: #e94560; }
  .live .live-dot { background: #fff; animation: pulse 2s infinite; }
  @keyframes pulse { 50% { opacity: 0.35; } }
  @media (prefers-reduced-motion: reduce) { .live .live-dot { animation: none; } }
  .play-buttons { display: flex; gap: 8px; }
  .live .history-only, body:not(.live) .live-status { display: none; }
  .live .controls { height: 76px; }
  .live .month-label { text-align: left; font-size: 24px; }
  .live-status { font-size: 12px; color: #a0a0b8; }
  .live-panel { width: min(300px, calc(100vw - 32px)); gap: 10px; }
  .live-panel .btn { align-self: flex-start; }
  .live-counts { display: flex; gap: 22px; font-size: 12px; color: #a0a0b8; }
  .live-counts b { display: block; font-size: 24px; line-height: 1.2; color: #e0e0e0; font-variant-numeric: tabular-nums; }
  .live-counts .tip-electric { color: #00d4aa; }
  .live-counts .tip-classic { color: #4a9eff; }

  .search { position: relative; flex: 0 1 340px; }
  .search input {
    width: 100%; background: #0f1830; border: 1px solid #1a4080; border-radius: 4px;
    color: #e0e0e0; font: inherit; font-size: 13px; padding: 7px 10px;
  }
  .search input::placeholder { color: #8a8aa3; }
  .search-results {
    position: absolute; top: calc(100% + 4px); left: 0; right: 0; list-style: none; display: none;
    background: #16213e; border: 1px solid #1a4080; border-radius: 6px; overflow: hidden;
    box-shadow: 0 4px 16px rgba(0,0,0,0.5);
  }
  .search-results.open { display: block; }
  .search-results li { padding: 7px 10px; font-size: 13px; cursor: pointer; }
  .search-results li[aria-selected=true], .search-results li:hover { background: #1a4080; }
  .search-results .none { color: #a0a0b8; cursor: default; background: none !important; }
  .muted { color: #a0a0b8; font-size: 12px; }
  .btn:focus-visible, .icon-btn:focus-visible, .rank-row:focus-visible, .search input:focus-visible {
    outline: 2px solid #4a9eff; outline-offset: 1px;
  }

  .list-panel {
    position: absolute; top: 12px; right: 12px; z-index: 1100; display: none; flex-direction: column;
    width: min(360px, calc(100vw - 24px)); max-height: calc(100% - 24px);
    background: rgba(22, 33, 62, 0.97); border: 1px solid #0f3460; border-radius: 8px;
    box-shadow: 0 4px 16px rgba(0,0,0,0.5); padding: 12px 0 0;
  }
  .list-panel.open { display: flex; }
  .list-panel > :not(.rank-list) { margin-left: 14px; margin-right: 14px; }
  .tabs { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; }
  .tabs .btn { padding: 4px 9px; font-size: 12px; }
  .list-note { font-size: 12px; color: #a0a0b8; margin-top: 8px; padding-bottom: 8px; }
  .rank-list { list-style: none; overflow-y: auto; border-top: 1px solid #2a3558; }
  .rank-row {
    display: flex; gap: 10px; width: 100%; text-align: left; background: none; border: none;
    border-bottom: 1px solid #22305a; color: #e0e0e0; font: inherit; font-size: 13px;
    padding: 7px 14px; cursor: pointer;
  }
  .rank-row:hover { background: #1a4080; }
  .rank-row .num { color: #8a8aa3; min-width: 22px; font-variant-numeric: tabular-nums; }
  .rank-row .who { flex: 1; min-width: 0; }
  .rank-row .who div { font-size: 11px; color: #a0a0b8; }
  .rank-row .val { white-space: nowrap; font-variant-numeric: tabular-nums; }

  .lasso-layer { position: absolute; inset: 0; z-index: 1050; display: none; cursor: crosshair; touch-action: none; }
  .lasso-layer.open { display: block; }
  .lasso-layer svg { width: 100%; height: 100%; }
  .lasso-layer path { fill: rgba(233, 69, 96, 0.15); stroke: #e94560; stroke-width: 2.5; }
  .lasso-hint {
    position: absolute; top: 12px; left: 50%; transform: translateX(-50%); pointer-events: none;
    background: #16213e; border: 1px solid #e94560; border-radius: 6px; padding: 6px 12px; font-size: 13px;
    text-align: center; width: max-content; max-width: calc(100% - 32px);
  }

  @media (max-width: 760px) {
    .modes { flex: 1 0 100%; margin-right: 0; }
    .modes button { flex: 1; }
    .search { flex: 1 0 100%; }
    .toolbar { gap: 6px; }
    .toolbar .btn { flex: 1 1 auto; padding: 6px 3px; font-size: 12px; }
    .list-panel { top: auto; bottom: 16px; left: 16px; right: 16px; width: auto; max-height: 65%; }
    .controls, .live .controls { height: auto; padding: 10px 16px 14px; }
    .controls-top { flex-wrap: wrap; gap: 6px 12px; }
    .month-label, .live .month-label { font-size: 22px; min-width: 0; }
    .stats { order: 1; width: 100%; flex-wrap: wrap; gap: 2px 14px; font-size: 12px; }
  }
</style>
<!-- GoatCounter: pageview counts only, no cookies and no cross-site identifiers. -->
<script data-goatcounter="https://dgoodenough.goatcounter.com/count"
        async src="https://gc.zgo.at/count.js"></script>
</head>
<body>

<div class="toolbar">
  <div class="modes" role="group" aria-label="What the map shows">
    <button id="btnHistory" aria-pressed="true">Ride history</button>
    <button id="btnLive" aria-pressed="false"><i class="live-dot"></i>Live now</button>
  </div>
  <div class="search">
    <input id="search" type="text" placeholder="Search stations" aria-label="Search stations" autocomplete="off"
      role="combobox" aria-expanded="false" aria-controls="searchResults" aria-autocomplete="list">
    <ul class="search-results" id="searchResults" role="listbox" aria-label="Matching stations"></ul>
  </div>
  <button class="btn history-only" id="btnSystem">System ridership</button>
  <button class="btn history-only" id="btnRank" aria-expanded="false">Rankings</button>
  <button class="btn history-only" id="btnArea">Select area</button>
  <button class="btn history-only" id="btnHeat" aria-pressed="false">Heatmap</button>
</div>

<div class="map-wrap">
<div id="map"></div>

<div class="lasso-layer" id="lassoLayer">
  <svg><path id="lassoPath" d=""/></svg>
  <div class="lasso-hint" id="lassoHint"></div>
</div>

<div class="list-panel" id="listPanel" role="region" aria-labelledby="listTitle">
  <div class="chart-head">
    <div class="chart-title" id="listTitle"></div>
    <button class="icon-btn" id="listClose" aria-label="Close rankings">&times;</button>
  </div>
  <div class="tabs" id="listTabs"></div>
  <div class="list-note" id="listNote"></div>
  <ol class="rank-list" id="rankList"></ol>
</div>

<div class="chart-panel live-panel" id="livePanel" role="region" aria-labelledby="liveTitle">
  <div class="chart-head">
    <div class="chart-title" id="liveTitle"></div>
    <button class="icon-btn" id="liveClose" aria-label="Close station">&times;</button>
  </div>
  <div class="live-counts" id="liveCounts"></div>
  <button class="btn" id="liveHistory">See ride history</button>
  <div class="chart-hint" id="liveNew">New station, no ride history yet</div>
</div>

<div class="chart-panel" id="chartPanel" role="dialog" aria-labelledby="chartTitle">
  <div class="chart-head">
    <div>
      <div class="chart-title" id="chartTitle"></div>
      <div class="chart-sub" id="chartSub"></div>
      <div class="chart-stats" id="chartStats"></div>
    </div>
    <div class="chart-buttons">
      <button class="icon-btn" id="chartExpand" aria-label="Expand chart" title="Expand">&#x2922;</button>
      <button class="icon-btn" id="chartClose" aria-label="Close chart">&times;</button>
    </div>
  </div>
  <div class="chart-legend" id="chartLegend"></div>
  <div class="chart-wrap" id="chartWrap"><div class="chart-tip" id="chartTip"></div></div>
  <div class="chart-hint" id="chartHint"></div>
</div>
</div>

<div class="controls">
  <div class="controls-top">
    <div>
      <div class="month-label" id="monthLabel"></div>
      <div class="live-status" id="liveStatus" role="status"></div>
    </div>
    <div class="stats">
      <div>Stations: <span class="stat-total" id="statStations">0</span></div>
      <div><em id="statTotalLabel">Rides</em>: <span class="stat-total" id="statTotal">0</span></div>
      <div>Electric: <span class="stat-electric" id="statElectric">0</span></div>
      <div>Classic: <span class="stat-classic" id="statClassic">0</span></div>
      <div>Dockless: <span class="stat-dockless" id="statDockless">0</span></div>
    </div>
    <div class="play-buttons history-only">
      <button class="btn" id="btnPlay">&#9654; Play</button>
      <button class="btn" id="btnSpeed">1x</button>
    </div>
  </div>
  <div class="slider-row history-only">
    <input type="range" id="slider" min="0" max="70" value="0">
  </div>
</div>

<script>
const DATA = __JSON_DATA__;

const MONTHS = DATA.months;
const STATIONS = DATA.stations;
const DOCKLESS = DATA.dockless;

// Compute bounds from station data
let minLat = 90, maxLat = -90, minLng = 180, maxLng = -180;
for (const info of Object.values(STATIONS)) {
  if (info.lat < minLat) minLat = info.lat;
  if (info.lat > maxLat) maxLat = info.lat;
  if (info.lng < minLng) minLng = info.lng;
  if (info.lng > maxLng) maxLng = info.lng;
}

const map = L.map('map', { zoomControl: true });
map.fitBounds([[minLat - 0.01, minLng - 0.01], [maxLat + 0.01, maxLng + 0.01]]);

L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
  attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
  maxZoom: 19
}).addTo(map);

// Legend
const legend = L.control({ position: 'topright' });
const legendBox = L.DomUtil.create('div', 'legend');
legend.onAdd = () => {
  L.DomEvent.disableClickPropagation(legendBox);
  return legendBox;
};
legend.addTo(map);

function showBubbleLegend() {
  legendBox.innerHTML = `
    <div class="legend-item"><div class="legend-swatch" style="background:#00d4aa"></div> Electric</div>
    <div class="legend-item"><div class="legend-swatch" style="background:#4a9eff"></div> Classic</div>
    <div class="legend-item"><div class="legend-swatch" style="background:#ff9f43;opacity:0.6"></div> Dockless e-bike</div>
    <div style="margin-top:6px;font-size:11px;color:#888">Circle size = ride volume</div>
  `;
}
showBubbleLegend();

// Flat lists for fast iteration
const stationList = Object.entries(STATIONS).map(([name, info]) => ({
  name, lat: info.lat, lng: info.lng, months: info.months
}));
const docklessList = Object.entries(DOCKLESS).map(([key, info]) => ({
  key, lat: info.lat, lng: info.lng, months: info.months
}));

// Global max for sizing
let globalMax = 0;
for (const s of stationList) {
  for (const vals of Object.values(s.months)) {
    const total = vals.e + vals.c;
    if (total > globalMax) globalMax = total;
  }
}

let view = null;  // null for the monthly bubbles, 'heat' or 'live'
let stationMarkers = [];
let docklessMarkers = [];

function pieRadius(total) {
  if (total === 0) return 0;
  return 5 + 30 * Math.sqrt(total / globalMax);
}

function createPieSVG(electric, classic, radius) {
  const total = electric + classic;
  if (total === 0) return '';
  const size = radius * 2;
  const cx = radius, cy = radius, r = radius - 1;

  if (electric === 0)
    return `<svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}"><circle cx="${cx}" cy="${cy}" r="${r}" fill="#4a9eff" stroke="#16213e" stroke-width="1.5"/></svg>`;
  if (classic === 0)
    return `<svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}"><circle cx="${cx}" cy="${cy}" r="${r}" fill="#00d4aa" stroke="#16213e" stroke-width="1.5"/></svg>`;

  const eAngle = (electric / total) * 2 * Math.PI;
  const start = -Math.PI / 2;
  const x1 = cx + r * Math.cos(start), y1 = cy + r * Math.sin(start);
  const end = start + eAngle;
  const x2 = cx + r * Math.cos(end), y2 = cy + r * Math.sin(end);
  const la1 = eAngle > Math.PI ? 1 : 0;
  const la2 = (2 * Math.PI - eAngle) > Math.PI ? 1 : 0;

  return `<svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}">
    <path d="M${cx},${cy} L${x1},${y1} A${r},${r} 0 ${la1},1 ${x2},${y2} Z" fill="#00d4aa" stroke="#16213e" stroke-width="0.5"/>
    <path d="M${cx},${cy} L${x2},${y2} A${r},${r} 0 ${la2},1 ${x1},${y1} Z" fill="#4a9eff" stroke="#16213e" stroke-width="0.5"/>
    <circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="#16213e" stroke-width="1.5"/>
  </svg>`;
}

function tooltipContent(name, electric, classic) {
  const total = electric + classic;
  const ePct = total > 0 ? Math.round(100 * electric / total) : 0;
  return `<div class="tip-name">${name}</div>
    <div class="tip-row"><span>Total:</span> <span>${total}</span></div>
    <div class="tip-row"><span class="tip-electric">Electric:</span> <span class="tip-electric">${electric} (${ePct}%)</span></div>
    <div class="tip-row"><span class="tip-classic">Classic:</span> <span class="tip-classic">${classic} (${100-ePct}%)</span></div>`;
}

function clearMarkers() {
  for (const m of [...stationMarkers, ...docklessMarkers]) map.removeLayer(m);
  stationMarkers = [];
  docklessMarkers = [];
}

function renderMonth(monthIdx) {
  const ym = MONTHS[monthIdx];

  clearMarkers();

  let totalRides = 0, totalElectric = 0, totalClassic = 0, totalDockless = 0, activeStations = 0;

  for (const s of stationList) {
    const d = s.months[ym];
    if (!d) continue;
    const e = d.e, c = d.c, total = e + c;
    if (total === 0) continue;

    activeStations++;
    totalRides += total;
    totalElectric += e;
    totalClassic += c;

    if (view === 'heat') {
      if (map.getZoom() < HEAT_DOT_ZOOM) continue;
      stationMarkers.push(L.circleMarker([s.lat, s.lng], {
        radius: 4, color: '#222', weight: 1, fillColor: '#fff', fillOpacity: 0.9
      }).bindTooltip(tooltipContent(s.name, e, c), { className: 'station-tooltip', direction: 'top' })
        .on('click', () => openStation(s)).addTo(map));
      continue;
    }

    const r = pieRadius(total);
    const icon = L.divIcon({
      html: createPieSVG(e, c, r),
      className: '',
      iconSize: [r * 2, r * 2],
      iconAnchor: [r, r]
    });

    const marker = L.marker([s.lat, s.lng], { icon })
      .bindTooltip(tooltipContent(s.name, e, c), {
        className: 'station-tooltip', direction: 'top', offset: [0, -r]
      })
      .on('click', () => openStation(s));
    marker.addTo(map);
    stationMarkers.push(marker);
  }

  for (const dk of docklessList) {
    const cnt = dk.months[ym];
    if (!cnt) continue;
    totalDockless += cnt;
    if (view === 'heat') continue;

    const r = pieRadius(cnt);
    const circle = L.circleMarker([dk.lat, dk.lng], {
      radius: r, color: '#ff9f43', weight: 1, opacity: 0.7,
      fillColor: '#ff9f43', fillOpacity: 0.35
    }).bindTooltip(`<div class="tip-name">Dockless e-bikes</div><div>Rides: ${cnt}</div>`, {
      className: 'station-tooltip', direction: 'top'
    }).on('click', () => openDockless(dk));
    circle.addTo(map);
    docklessMarkers.push(circle);
  }

  if (view === 'heat') drawHeat(ym);

  document.getElementById('monthLabel').textContent = ym;
  document.getElementById('statStations').textContent = activeStations.toLocaleString();
  document.getElementById('statTotalLabel').textContent = 'Rides';
  document.getElementById('statTotal').textContent = totalRides.toLocaleString();
  document.getElementById('statElectric').textContent = totalElectric.toLocaleString();
  document.getElementById('statClassic').textContent = totalClassic.toLocaleString();
  document.getElementById('statDockless').textContent = totalDockless.toLocaleString();
  markChartMonth(monthIdx);
}

// Heatmap: rides per km2 for the month, blurred, then ranked and cut into ten bands that
// each hold 10% of rides. Worked out here rather than in map_data.json, so it always
// matches the month on screen.
const HEAT_CELL_M = 100;
const HEAT_REACH_M = 3250;  // how far the sparsest band extends from a station
const HEAT_DOT_ZOOM = 13;   // station dots would hide the bands when zoomed further out
const HEAT_BLURS = [{ label: 'Detailed', m: 400 }, { label: 'Smooth', m: 1400 }];
const HEAT_COLORS = ['#c4001d', '#e3341f', '#f4682c', '#fb9a33', '#fdc93a', '#f3e63c', '#c3dc3e', '#8bcb45', '#4fb548', '#1f9a48'];
const HEAT_RGB = HEAT_COLORS.map(h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)));
let heatBlur = HEAT_BLURS[0], heat = null;

// The grid is laid out in the map's own projection, so the image lines up at every zoom
function setUpHeat() {
  const merc = L.Projection.SphericalMercator;
  const cell = HEAT_CELL_M / Math.cos((minLat + maxLat) / 2 * Math.PI / 180);
  const pad = (HEAT_REACH_M / HEAT_CELL_M + 2) * cell;
  const sw = merc.project(L.latLng(minLat, minLng)), ne = merc.project(L.latLng(maxLat, maxLng));
  const x0 = sw.x - pad, y1 = ne.y + pad;
  const w = Math.ceil((ne.x + pad - x0) / cell), h = Math.ceil((y1 - sw.y + pad) / cell);
  const at = (lat, lng) => {
    const p = merc.project(L.latLng(lat, lng));
    return [(p.x - x0) / cell, (y1 - p.y) / cell];
  };
  const canvas = el('canvas', { width: w, height: h });
  const pane = map.createPane('heat');
  pane.style.zIndex = 350;
  pane.style.pointerEvents = 'none';
  heat = {
    w, h, canvas,
    stations: stationList.map(s => {
      const [x, y] = at(s.lat, s.lng);
      return { months: s.months, x: Math.floor(x), y: Math.floor(y) };
    }),
    // The source rounds dockless rides to 0.01 degrees, so spread them over that square
    dockless: docklessList.map(dk => {
      const [xa, ya] = at(dk.lat + 0.005, dk.lng - 0.005), [xb, yb] = at(dk.lat - 0.005, dk.lng + 0.005);
      return { months: dk.months, xa: Math.max(0, Math.round(xa)), xb: Math.min(w, Math.round(xb)),
        ya: Math.max(0, Math.round(ya)), yb: Math.min(h, Math.round(yb)) };
    }).filter(b => b.xb > b.xa && b.yb > b.ya),
    // svgOverlay places any element, a canvas included
    layer: L.svgOverlay(canvas, [merc.unproject(L.point(x0, y1 - h * cell)), merc.unproject(L.point(x0 + w * cell, y1))],
      { pane: 'heat', opacity: 0.55 })
  };
}

function gaussianBlur(src, w, h, sigma) {
  const reach = Math.ceil(sigma * 3), kernel = [];
  for (let i = -reach; i <= reach; i++) kernel.push(Math.exp(-i * i / (2 * sigma * sigma)));
  const sum = kernel.reduce((a, k) => a + k, 0);
  // Each cell with rides spreads its share along the row, then along the column
  const pass = (from, step, lineStep, length, lines) => {
    const to = new Float32Array(from.length);
    for (let line = 0; line < lines; line++) {
      for (let i = 0; i < length; i++) {
        const v = from[line * lineStep + i * step] / sum;
        if (v === 0) continue;
        const a = Math.max(0, i - reach), b = Math.min(length - 1, i + reach);
        for (let j = a; j <= b; j++) to[line * lineStep + j * step] += v * kernel[j - i + reach];
      }
    }
    return to;
  };
  return pass(pass(src, 1, w, w, h), w, 1, h, w);
}

// Returns the band (0 densest to 9 sparsest, 255 none) of every grid cell
function heatBands(ym, blurM) {
  const { w, h, stations, dockless } = heat;
  const rides = new Float32Array(w * h), near = new Uint8Array(w * h);
  const reach = HEAT_REACH_M / HEAT_CELL_M;
  for (const s of stations) {
    const v = s.months[ym];
    if (!v || v.e + v.c === 0) continue;
    rides[s.y * w + s.x] += v.e + v.c;
    for (let dy = -Math.floor(reach); dy <= reach; dy++) {
      const dx = Math.floor(Math.sqrt(reach * reach - dy * dy)), row = (s.y + dy) * w + s.x;
      near.fill(1, row - dx, row + dx + 1);
    }
  }
  for (const b of dockless) {
    const share = (b.months[ym] || 0) / ((b.xb - b.xa) * (b.yb - b.ya));
    if (share) for (let y = b.ya; y < b.yb; y++) for (let x = b.xa; x < b.xb; x++) rides[y * w + x] += share;
  }

  const density = gaussianBlur(rides, w, h, blurM / HEAT_CELL_M);
  const ranked = density.filter(v => v > 0).sort();
  const total = ranked.reduce((a, v) => a + v, 0);
  const cuts = [];
  for (let i = ranked.length - 1, seen = 0; i >= 0 && cuts.length < 9; i--) {
    seen += ranked[i];
    if (seen >= total * (cuts.length + 1) / 10) cuts.push(ranked[i]);
  }
  return Uint8Array.from(density, (v, i) => {
    let band = 0;
    while (band < 9 && v < cuts[band]) band++;
    return band < 9 || near[i] ? band : 255;
  });
}

function drawHeat(ym) {
  const bands = heatBands(ym, heatBlur.m);
  const ctx = heat.canvas.getContext('2d'), img = ctx.createImageData(heat.w, heat.h);
  let half = 0;
  bands.forEach((band, i) => {
    if (band === 255) return;
    if (band < 5) half++;
    img.data.set(HEAT_RGB[band], i * 4);
    img.data[i * 4 + 3] = 255 - band * 10;  // the outer bands cover the most map, so fade them a little
  });
  ctx.putImageData(img, 0, 0);
  document.getElementById('heatHalf').textContent =
    `Half of this month's rides start in ${(half * (HEAT_CELL_M / 1000) ** 2).toFixed(1)} km²`;
}

function showHeatLegend() {
  const options = HEAT_BLURS.map(blur => {
    const button = el('button', { class: blur === heatBlur ? 'btn active' : 'btn', 'aria-pressed': blur === heatBlur,
      title: `Blurred over about ${blur.m} m` }, blur.label);
    button.addEventListener('click', () => {
      heatBlur = blur;
      showHeatLegend();
      renderMonth(parseInt(slider.value));
      legendBox.querySelector('.btn.active').focus();
    });
    return button;
  });
  legendBox.replaceChildren(
    el('div', { class: 'legend-title' }, 'Each color = 10% of rides'),
    el('div', { class: 'legend-ramp' }, ...HEAT_COLORS.map(c => el('i', { style: `background:${c}` }))),
    el('div', { class: 'legend-note legend-ends' }, el('span', {}, 'Densest'), el('span', {}, 'Sparsest')),
    el('div', { class: 'legend-note', id: 'heatHalf' }),
    el('div', { class: 'legend-options' }, ...options));
}

function toggleHeat() {
  view = view === 'heat' ? null : 'heat';
  showHistory();
}
document.getElementById('btnHeat').addEventListener('click', toggleHeat);

// Draws the ride history as bubbles or as a heatmap
function showHistory() {
  const button = document.getElementById('btnHeat');
  button.classList.toggle('active', view === 'heat');
  button.setAttribute('aria-pressed', view === 'heat');
  if (view === 'heat') {
    if (!heat) setUpHeat();
    showHeatLegend();
    heat.layer.addTo(map);
    zoomToCity();
  } else {
    if (heat) heat.layer.remove();
    showBubbleLegend();
  }
  renderMonth(parseInt(slider.value));
}

// Too much overlaps at the opening zoom
function zoomToCity() {
  if (map.getZoom() < 12) map.setView([38.905, -77.03], 12);
}

// The page has two parts, ride history and live. Each shows only its own controls, and
// the history comes back as it was left.
function setLive(on) {
  if (on === (view === 'live')) return;
  document.body.classList.toggle('live', on);
  document.getElementById('btnLive').setAttribute('aria-pressed', on);
  document.getElementById('btnHistory').setAttribute('aria-pressed', !on);
  search.placeholder = on ? 'Search live stations' : 'Search stations';
  // So a reload or a shared link opens the same part
  history.replaceState(null, '', on ? '#live' : location.pathname + location.search);
  if (on) {
    if (playing) togglePlay();
    stopLasso();
    closeChart();
    closeList();
    if (area) area.shape.remove();
    if (heat) heat.layer.remove();
    historyView = view;
    view = 'live';
    zoomToCity();
    startLive();
  } else {
    stopLive();
    view = historyView;
    if (area) area.shape.addTo(map).bringToBack();
    showHistory();
  }
  map.invalidateSize();  // the bar below the map changes height
}
let historyView = null;
document.getElementById('btnLive').addEventListener('click', () => setLive(true));
document.getElementById('btnHistory').addEventListener('click', () => setLive(false));

// Live view: what is at each station now, straight from Capital Bikeshare's public feed
const LIVE_FEED = 'https://gbfs.lyft.com/gbfs/2.3/dca-cabi/en/';
const LIVE_REFRESH_MS = 60000;  // the feed itself updates about once a minute
let liveTimer = null, liveAsOf = null, liveLoaded = 0;
let liveStations = [], livePicked = null;  // livePicked is the station_id the card shows

function startLive() {
  clearMarkers();
  liveAsOf = null;
  document.getElementById('monthLabel').textContent = 'Live now';
  document.getElementById('liveStatus').textContent = 'Loading…';
  document.getElementById('statTotalLabel').textContent = 'Without an e-bike';
  for (const id of ['statStations', 'statTotal', 'statElectric', 'statClassic', 'statDockless']) {
    document.getElementById(id).textContent = '–';
  }
  legendBox.replaceChildren(
    el('div', { class: 'legend-title' }, 'Available now'),
    ...[['#00d4aa', 'E-bikes'], ['#4a9eff', 'Classic bikes'], ['#ff9f43', 'Dockless e-bike'], ['transparent', 'No bikes']]
      .map(([color, label]) => el('div', { class: 'legend-item' }, el('div', { class: 'legend-swatch',
        style: `background:${color}${color === 'transparent' ? ';border:2px solid #a0a0b8' : ''}` }), label)),
    el('div', { class: 'legend-note' }, 'Circle size = bikes at the station'));
  loadLive();
  liveTimer = setInterval(() => { if (!document.hidden) loadLive(); }, LIVE_REFRESH_MS);
}

function stopLive() {
  clearInterval(liveTimer);
  liveTimer = null;
  liveStations = [];
  closeLiveCard();
}

// Coming back to a tab that was in the background
document.addEventListener('visibilitychange', () => {
  if (view === 'live' && !document.hidden && Date.now() - liveLoaded > LIVE_REFRESH_MS) loadLive();
});

async function loadLive() {
  const session = liveTimer;
  const get = async name => {
    const response = await fetch(`${LIVE_FEED}${name}.json`, { cache: 'no-store' });
    if (!response.ok) throw new Error(`${name}: ${response.status}`);
    return response.json();
  };
  let status = null;
  try {
    const [info, now, free] = await Promise.all(['station_information', 'station_status', 'free_bike_status'].map(get));
    // Switched away, or away and back, while this was loading
    if (view !== 'live' || (session && session !== liveTimer)) return;
    drawLive(info.data.stations, now.data.stations, free.data.bikes);
    liveLoaded = Date.now();
    liveAsOf = new Date(now.last_updated * 1000).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
    status = `As of ${liveAsOf}, updates every minute`;
  } catch (error) {
    if (view !== 'live') return;
    status = `Can’t reach the live feed${liveAsOf ? `. Showing ${liveAsOf}` : ''}. Trying again in a minute`;
  }
  document.getElementById('liveStatus').textContent = status;
}

// The same station in the ride history. Newly opened ones have none.
function historyOf(station) {
  return stationList.find(s => s.name === station.name.trim()) ||
    stationList.find(s => !s.closed && map.distance([s.lat, s.lng], [station.lat, station.lon]) < 10);
}

function liveTip(name, rows) {
  return el('div', {}, el('div', { class: 'tip-name' }, name), ...rows.map(([label, value, kind]) =>
    el('div', { class: `tip-row ${kind || ''}` }, el('span', {}, label), el('span', {}, `${value}`))));
}

function drawLive(stations, statuses, bikes) {
  clearMarkers();
  liveStations = [];
  const byId = new Map(stations.map(s => [s.station_id, s]));
  let count = 0, without = 0, electric = 0, classic = 0;

  for (const now of statuses) {
    const station = byId.get(now.station_id);
    if (!station || !now.is_installed) continue;
    const e = now.is_renting ? now.num_ebikes_available : 0;
    const c = now.is_renting ? now.num_bikes_available - now.num_ebikes_available : 0;
    count++;
    electric += e;
    classic += c;
    if (!e) without++;

    const r = e + c ? 5 + 2.2 * Math.sqrt(e + c) : 5;
    const html = e + c ? createPieSVG(e, c, r) : `<svg width="10" height="10"><circle cx="5" cy="5" r="3.5" fill="#fff" fill-opacity="0.6" stroke="#4b5068" stroke-width="2"/></svg>`;
    const rows = now.is_renting
      ? [['E-bikes', e, 'tip-electric'], ['Classic', c, 'tip-classic'], ['Empty docks', now.num_docks_available]]
      : [['Not renting right now', '']];
    const past = historyOf(station);
    const live = { id: station.station_id, name: station.name, lat: station.lat, lng: station.lon, rows, past,
      renting: now.is_renting, closed: false, recent: past ? past.recent : 0 };
    liveStations.push(live);
    stationMarkers.push(L.marker([station.lat, station.lon], {
      icon: L.divIcon({ html, className: '', iconSize: [r * 2, r * 2], iconAnchor: [r, r] }),
      zIndexOffset: e + c ? 0 : -1000
    }).bindTooltip(liveTip(station.name, rows), { className: 'station-tooltip', direction: 'top', offset: [0, -r] })
      .on('click', () => openLiveCard(live)).addTo(map));
  }

  // Keep an open card current
  if (livePicked) {
    const again = liveStations.find(s => s.id === livePicked);
    if (again) openLiveCard(again);
    else closeLiveCard();
  }

  for (const bike of bikes) {
    if (bike.is_disabled || bike.is_reserved) continue;
    const miles = Math.round(bike.current_range_meters / 1609);
    docklessMarkers.push(L.circleMarker([bike.lat, bike.lon], {
      radius: 4, color: '#7a3d00', weight: 1, fillColor: '#ff9f43', fillOpacity: 0.9
    }).bindTooltip(liveTip('Dockless e-bike', [['Range left:', `${miles} mi`]]),
      { className: 'station-tooltip', direction: 'top' }).addTo(map));
  }

  for (const [id, n] of [['statStations', count], ['statTotal', without], ['statElectric', electric],
    ['statClassic', classic], ['statDockless', docklessMarkers.length]]) {
    document.getElementById(id).textContent = n.toLocaleString();
  }
}

function openLiveCard(live) {
  livePicked = live.id;
  document.getElementById('liveTitle').textContent = live.name;
  document.getElementById('liveCounts').replaceChildren(...(live.renting
    ? live.rows.map(([label, n, kind]) => el('div', {}, el('b', { class: kind || '' }, `${n}`), label))
    : ['Not renting right now']));
  const button = document.getElementById('liveHistory');
  button.style.display = live.past ? '' : 'none';
  button.onclick = () => { setLive(false); goToStation(live.past); };
  document.getElementById('liveNew').style.display = live.past ? 'none' : '';
  document.getElementById('livePanel').classList.add('open');
  ringAt(live);
}

function closeLiveCard() {
  livePicked = null;
  document.getElementById('livePanel').classList.remove('open');
  ringAt(null);
}
document.getElementById('liveClose').addEventListener('click', closeLiveCard);

let zoomBefore = map.getZoom();
map.on('zoomend', () => {
  const crossed = (zoomBefore < HEAT_DOT_ZOOM) !== (map.getZoom() < HEAT_DOT_ZOOM);
  zoomBefore = map.getZoom();
  if (view === 'heat' && crossed) renderMonth(parseInt(slider.value));
});

// Chart panel: stacked monthly rides for a station, a dockless cell, a selected area or
// the whole system. Every source becomes one {e, c, d} per month.
const SVG_NS = 'http://www.w3.org/2000/svg';
const chartPanel = document.getElementById('chartPanel');
const chartWrap = document.getElementById('chartWrap');
const chartTip = document.getElementById('chartTip');
const chartExpand = document.getElementById('chartExpand');
const CL = 44, CR = 6, CT = 8, CB = 20;
// Bottom to top of the stack; same colors as the map
const SERIES = [
  { key: 'c', label: 'Classic', color: '#4a9eff' },
  { key: 'e', label: 'Electric', color: '#00d4aa' },
  { key: 'd', label: 'Dockless e-bike', color: '#ff9f43' }
];
let chart = null, chartCurrent = null, chartW = 0, chartH = 0, ring = null;
const isNarrow = () => window.innerWidth <= 760;

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  node.append(...children);
  return node;
}

function svgEl(tag, attrs) {
  const el = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  return el;
}

// Axis top as 4 whole-number gridline steps (rides are counts, so no 12.5)
function niceMax(v) {
  const raw = Math.max(v / 4, 1);
  const pow = Math.pow(10, Math.floor(Math.log10(raw)));
  for (const m of [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10]) {
    const step = m * pow;
    if (step >= raw && Number.isInteger(step)) return step * 4;
  }
  return 40 * pow;
}

// The source files only record bike type from here on; earlier rides are all under classic
const TYPES_FROM = Math.max(0, MONTHS.indexOf('2020-04'));
const monthTotal = v => v.c + v.e + v.d;
const sumMonths = vals => vals.reduce((a, v) => a + monthTotal(v), 0);

// Monthly {e, c, d} for any mix of stations and dockless cells
function monthlyRides(stations, cells) {
  return MONTHS.map(ym => {
    const v = { e: 0, c: 0, d: 0 };
    for (const s of stations) if (s.months[ym]) { v.e += s.months[ym].e; v.c += s.months[ym].c; }
    for (const dk of cells) v.d += dk.months[ym] || 0;
    return v;
  });
}

function openStation(s) {
  openChart({ title: s.name, keys: ['c', 'e'], vals: monthlyRides([s], []), at: s });
}

function openDockless(dk) {
  openChart({ title: 'Dockless e-bikes', lead: `~1 km area at ${dk.lat.toFixed(2)}, ${dk.lng.toFixed(2)}`,
    keys: ['d'], vals: monthlyRides([], [dk]) });
}

function openSystem() {
  openChart({ title: 'System ridership', lead: 'All stations and dockless e-bikes',
    keys: ['c', 'e', 'd'], vals: monthlyRides(stationList, docklessList) });
}

// Circles the station a panel is about
function ringAt(at) {
  if (ring) ring.remove();
  ring = at ? L.circleMarker([at.lat, at.lng],
    { radius: 24, color: '#e94560', weight: 3, fill: false, interactive: false }).addTo(map) : null;
}

function openChart(source) {
  const { title, lead, keys, vals, at, hint } = source;
  const active = MONTHS.filter((ym, i) => monthTotal(vals[i]) > 0);
  const tot = sumMonths(vals);
  const typed = vals.slice(TYPES_FROM), typedRides = sumMonths(typed);
  const ebike = typed.reduce((a, v) => a + v.e + v.d, 0);
  const untyped = keys.includes('e') && sumMonths(vals.slice(0, TYPES_FROM)) > 0;

  chart = { title, vals, series: SERIES.filter(x => keys.includes(x.key)) };
  document.getElementById('chartTitle').textContent = title;
  document.getElementById('chartSub').textContent = [
    lead,
    tot ? `${tot.toLocaleString()} rides` : 'No rides',
    typedRides && keys.length > 1 && `${Math.round(100 * ebike / typedRides)}% electric${untyped ? ' since April 2020' : ''}`,
    tot && `active ${active[0]} to ${active[active.length - 1]}`
  ].filter(Boolean).join(' · ');

  const recent = sumMonths(vals.slice(-12)), before = sumMonths(vals.slice(-24, -12));
  const peak = vals.reduce((best, v, i) => monthTotal(v) > monthTotal(vals[best]) ? i : best, 0);
  const change = before ? Math.round(100 * (recent - before) / before) : 0;
  // Only compare years when both are complete
  const comparable = vals.slice(-24).every(v => monthTotal(v) > 0);
  document.getElementById('chartStats').textContent = !tot ? '' : [
    recent && `Last 12 months: ${recent.toLocaleString()}` +
      (comparable ? ` (${change > 0 ? '+' : ''}${change}% on the year before)` : ''),
    `Busiest month: ${MONTHS[peak]} (${monthTotal(vals[peak]).toLocaleString()})`
  ].filter(Boolean).join(' · ');

  // A single series needs no legend; the title names it
  const legendItems = chart.series.length < 2 ? [] : chart.series.map(x =>
    el('span', {}, el('i', { style: `background:${x.color}` }), x.label));
  document.getElementById('chartLegend').replaceChildren(...legendItems);
  document.getElementById('chartHint').textContent = ['Click a bar to jump the map to that month.',
    untyped && 'Bike type wasn’t recorded before April 2020, so earlier rides all show as classic.', hint]
    .filter(Boolean).join(' ');

  ringAt(at);

  if (isNarrow()) closeList();
  chartPanel.classList.add('open');
  drawChart();
}

function drawChart() {
  if (!chart) return;
  const { title, vals, series } = chart;
  const CW = chartW = Math.max(240, chartWrap.clientWidth);
  const CH = chartH = Math.max(120, chartWrap.clientHeight);
  const yMax = niceMax(Math.max(...vals.map(monthTotal)));
  const plotH = CH - CT - CB;
  const step = chartStep();
  const barW = Math.max(1, step - Math.min(2, step * 0.25));
  const y = v => CT + plotH - (v / yMax) * plotH;

  const svg = svgEl('svg', { width: CW, height: CH, role: 'img', 'aria-label':
    `Monthly rides, ${title}: ${series.map(x => x.label).join(', ')}, ${MONTHS[0]} to ${MONTHS[MONTHS.length - 1]}` });

  for (let i = 0; i <= 4; i++) {
    const v = yMax * i / 4, gy = y(v);
    svg.appendChild(svgEl('line', { class: 'grid', x1: CL, x2: CW - CR, y1: gy, y2: gy }));
    const t = svgEl('text', { class: 'axis', x: CL - 6, y: gy + 3, 'text-anchor': 'end' });
    t.textContent = v >= 1000 ? (v / 1000).toLocaleString() + 'k' : v.toLocaleString();
    svg.appendChild(t);
  }

  // Years that fit, counting back from the latest so that one is always labelled
  const labelled = new Set();
  for (let i = MONTHS.length - 1, last = Infinity; i >= 0; i--) {
    if (MONTHS[i].endsWith('-01') && (last - i) * step >= 38) labelled.add(last = i);
  }

  MONTHS.forEach((ym, i) => {
    const x = CL + i * step + (step - barW) / 2;
    let below = 0;
    for (const { key, color } of series) {
      const n = vals[i][key];
      if (!n) continue;
      // 1px surface gap between stacked segments
      const top = y(below + n), bottom = y(below) - (below > 0 ? 1 : 0);
      svg.appendChild(svgEl('rect', { x, y: top, width: barW, height: Math.max(0.5, bottom - top),
        fill: color, rx: Math.min(1.5, barW / 3) }));
      below += n;
    }
    if (labelled.has(i)) {
      const t = svgEl('text', { class: 'axis', x: CL + i * step + step / 2, y: CH - 6, 'text-anchor': 'middle' });
      t.textContent = ym.slice(0, 4);
      svg.appendChild(t);
    }
  });

  chartCurrent = svgEl('rect', { class: 'current', y: CT - 2, width: step, height: plotH + 4, rx: 2 });
  svg.appendChild(chartCurrent);

  // Full-height hit targets, wider than the bars, for hover and click
  MONTHS.forEach((ym, i) => {
    const hit = svgEl('rect', { class: 'hit', x: CL + i * step, y: CT, width: step, height: plotH });
    hit.addEventListener('mouseenter', () => showChartTip(i));
    hit.addEventListener('mouseleave', () => { chartTip.style.display = 'none'; });
    hit.addEventListener('click', () => { slider.value = i; renderMonth(i); });
    svg.appendChild(hit);
  });

  chartTip.style.display = 'none';
  chartWrap.querySelector('svg')?.remove();
  chartWrap.insertBefore(svg, chartTip);
  markChartMonth(parseInt(slider.value));
}

const chartStep = () => (chartW - CL - CR) / MONTHS.length;

new ResizeObserver(() => {
  if (chart && (chartWrap.clientWidth !== chartW || chartWrap.clientHeight !== chartH)) drawChart();
}).observe(chartWrap);

function setExpanded(on) {
  chartPanel.classList.toggle('expanded', on);
  chartExpand.setAttribute('aria-label', on ? 'Shrink chart' : 'Expand chart');
  chartExpand.title = on ? 'Shrink' : 'Expand';
  drawChart();
}
chartExpand.addEventListener('click', () => setExpanded(!chartPanel.classList.contains('expanded')));

function showChartTip(i) {
  const v = chart.vals[i], total = monthTotal(v), many = chart.series.length > 1;
  const row = (label, n, color) => el('div', { class: 'row' },
    el('span', {}, ...(color ? [el('i', { class: 'sw', style: `background:${color}` })] : []), label),
    el('span', {}, n.toLocaleString() + (color && many && total ? ` (${Math.round(100 * n / total)}%)` : '')));
  chartTip.replaceChildren(el('b', {}, MONTHS[i]), ...(many ? [row('Total', total)] : []),
    ...[...chart.series].reverse().map(x => row(x.label, v[x.key], x.color)));
  chartTip.style.display = 'block';
  const cx = CL + (i + 0.5) * chartStep(), w = chartTip.offsetWidth;
  if (chartPanel.classList.contains('expanded')) {
    // Room to sit beside the bar instead of covering the header
    const gap = chartStep() / 2 + 8;
    chartTip.style.left = Math.max(0, cx + gap + w > chartW ? cx - gap - w : cx + gap) + 'px';
  } else {
    chartTip.style.left = Math.min(Math.max(cx, w / 2), chartWrap.clientWidth - w / 2) + 'px';
  }
  chartTip.style.top = CT + 'px';
}

function markChartMonth(i) {
  if (!chartCurrent) return;
  chartCurrent.setAttribute('x', CL + i * chartStep());
}

function closeChart() {
  chartPanel.classList.remove('open', 'expanded');
  setExpanded(false);
  chart = null; chartCurrent = null;
  ringAt(null);
}
document.getElementById('chartClose').addEventListener('click', closeChart);
document.getElementById('btnSystem').addEventListener('click', openSystem);

// Per-station figures for search and rankings
const RECENT = MONTHS.slice(-12);
const LATEST = MONTHS.length - 1;
for (const s of stationList) {
  const rides = i => { const v = s.months[MONTHS[i]]; return v ? v.e + v.c : 0; };
  const active = MONTHS.map((_, i) => i).filter(i => rides(i) > 0);
  s.first = active[0];
  s.last = active[active.length - 1];
  s.recent = RECENT.reduce((a, ym) => a + (s.months[ym] ? s.months[ym].e + s.months[ym].c : 0), 0);
  s.recentE = RECENT.reduce((a, ym) => a + (s.months[ym] ? s.months[ym].e : 0), 0);
  s.perMonth = active.reduce((a, i) => a + rides(i), 0) / active.length;
  s.rides = rides;
  // A quiet station can miss a month or two, so only call it closed after three
  s.closed = s.last <= LATEST - 3;
}

// The nearest open station to a closed one, and whether it took over when this one shut
function successor(s) {
  let best = null, bestDist = Infinity;
  for (const o of stationList) {
    if (o.closed) continue;
    const dist = map.distance([s.lat, s.lng], [o.lat, o.lng]);
    const tookOver = o.rides(Math.max(0, s.last - 3)) === 0 &&
      [0, 1, 2].some(k => o.rides(Math.min(LATEST, s.last + k)) > 0);
    // Someone taking over within 250 m beats a closer station that was there all along
    const score = dist - (tookOver && dist <= 250 ? 1000 : 0);
    if (score < bestDist) { bestDist = score; best = { station: o, dist: Math.round(dist), moved: tookOver && dist <= 250 }; }
  }
  return best;
}

const perMonth = n => `${n < 10 ? n.toFixed(1) : Math.round(n).toLocaleString()} / mo`;
const period = `${RECENT[0]} to ${RECENT[11]}`;
const RANKINGS = [
  { id: 'low', label: 'Fewest rides',
    note: `Average rides per month, ${period}. Open stations that are at least a year old.`,
    pick: s => !s.closed && s.first <= LATEST - 11, order: (a, b) => a.recent - b.recent,
    value: s => perMonth(s.recent / 12) },
  { id: 'gone', label: 'Closed',
    note: 'No rides in the last three months, most recent first. “Likely moved” means another station within 250 m started up as this one stopped.',
    pick: s => s.closed, order: (a, b) => b.last - a.last || b.perMonth - a.perMonth,
    value: s => MONTHS[s.last],
    detail: s => {
      const n = s.near ||= successor(s);
      return `${perMonth(s.perMonth)} while open · ${n.moved ? 'Likely moved to' : 'Nearest open:'} ${n.station.name}, ` +
        (n.dist < 10 ? 'same spot' : n.dist < 1000 ? `${n.dist} m` : `${(n.dist / 1000).toFixed(1)} km`);
    } },
  { id: 'ebike', label: 'Fewest e-bikes',
    note: `Electric share of rides, ${period}. Open stations with at least 100 rides.`,
    pick: s => !s.closed && s.recent >= 100, order: (a, b) => a.recentE / a.recent - b.recentE / b.recent,
    value: s => `${Math.round(100 * s.recentE / s.recent)}%`,
    detail: s => `${s.recentE.toLocaleString()} of ${s.recent.toLocaleString()} rides` },
  { id: 'top', label: 'Most rides', note: `Rides, ${period}.`,
    pick: s => !s.closed, order: (a, b) => b.recent - a.recent, value: s => s.recent.toLocaleString() }
];
const RANK_LIMIT = 100;
const listPanel = document.getElementById('listPanel');
const btnRank = document.getElementById('btnRank');
let ranking = RANKINGS[0], area = null;

function goToStation(s) {
  map.setView([s.lat, s.lng], Math.max(map.getZoom(), 15));
  if (view === 'live') openLiveCard(s);
  else openStation(s);
}

function renderList() {
  const rows = (area ? area.stations : stationList).filter(ranking.pick).sort(ranking.order);
  document.getElementById('listTitle').textContent = area ? 'Rankings in selected area' : 'Station rankings';
  document.getElementById('listTabs').replaceChildren(...RANKINGS.map(r => {
    const tab = el('button', { class: r === ranking ? 'btn active' : 'btn', 'aria-pressed': r === ranking }, r.label);
    tab.addEventListener('click', () => { ranking = r; renderList(); });
    return tab;
  }));
  const count = rows.length > RANK_LIMIT ? `First ${RANK_LIMIT} of ${rows.length}.` : `${rows.length} station${rows.length === 1 ? '' : 's'}.`;
  document.getElementById('listNote').textContent = `${ranking.note} ${count}`;
  const list = document.getElementById('rankList');
  list.replaceChildren(...rows.slice(0, RANK_LIMIT).map((s, i) => {
    const row = el('button', { class: 'rank-row' }, el('span', { class: 'num' }, `${i + 1}`),
      el('span', { class: 'who' }, s.name, ...(ranking.detail ? [el('div', {}, ranking.detail(s))] : [])),
      el('span', { class: 'val' }, ranking.value(s)));
    row.addEventListener('click', () => goToStation(s));
    return el('li', {}, row);
  }));
  list.scrollTop = 0;
}

function openList() {
  if (isNarrow()) closeChart();
  listPanel.classList.add('open');
  btnRank.setAttribute('aria-expanded', 'true');
  renderList();
}
function closeList() {
  listPanel.classList.remove('open');
  btnRank.setAttribute('aria-expanded', 'false');
}
btnRank.addEventListener('click', () => listPanel.classList.contains('open') ? closeList() : openList());
document.getElementById('listClose').addEventListener('click', closeList);

// Area selection: draw a freehand loop, then total everything inside it
const btnArea = document.getElementById('btnArea');
const lassoLayer = document.getElementById('lassoLayer');
const lassoPath = document.getElementById('lassoPath');
const lassoHint = document.getElementById('lassoHint');
let lasso = null;

function startLasso() {
  closeChart();
  closeList();
  lassoHint.textContent = 'Drag a loop around an area';
  lassoLayer.classList.add('open');
  btnArea.textContent = 'Cancel';
  btnArea.classList.add('active');
}

function stopLasso() {
  lasso = null;
  lassoPath.setAttribute('d', '');
  lassoLayer.classList.remove('open');
  btnArea.classList.remove('active');
  btnArea.textContent = area ? 'Clear area' : 'Select area';
}

function inside(lat, lng, loop) {
  let hit = false;
  for (let i = 0, j = loop.length - 1; i < loop.length; j = i++) {
    const a = loop[i], b = loop[j];
    if ((a.lat > lat) !== (b.lat > lat) &&
        lng < (b.lng - a.lng) * (lat - a.lat) / (b.lat - a.lat) + a.lng) hit = !hit;
  }
  return hit;
}

function setArea(points) {
  const within = o => inside(o.lat, o.lng, points);
  area = {
    stations: stationList.filter(within),
    cells: docklessList.filter(within),
    shape: L.polygon(points, { color: '#e94560', weight: 2.5, fillOpacity: 0.08 }).on('click', openArea).addTo(map).bringToBack()
  };
  stopLasso();
  openArea();
}

function openArea() {
  const open = area.stations.filter(s => !s.closed).length;
  const closed = area.stations.length - open;
  openChart({
    title: 'Selected area',
    lead: `${open} open station${open === 1 ? '' : 's'}${closed ? `, ${closed} closed` : ''}`,
    keys: ['c', 'e', 'd'], vals: monthlyRides(area.stations, area.cells),
    hint: 'Dockless rides are only located to ~1 km, so they are approximate here. Rankings now cover just this area.'
  });
  if (listPanel.classList.contains('open')) renderList();
}

function clearArea() {
  area.shape.remove();
  area = null;
  closeChart();
  stopLasso();
  if (listPanel.classList.contains('open')) renderList();
}

btnArea.addEventListener('click', () => {
  if (lassoLayer.classList.contains('open')) stopLasso();
  else if (area) clearArea();
  else startLasso();
});

const lassoPoint = e => {
  const box = lassoLayer.getBoundingClientRect();
  return [e.clientX - box.left, e.clientY - box.top];
};
lassoLayer.addEventListener('pointerdown', e => {
  if (lasso || !e.isPrimary) return;
  lasso = [lassoPoint(e)];
  lassoLayer.setPointerCapture(e.pointerId);
});
lassoLayer.addEventListener('pointermove', e => {
  if (!lasso || !e.isPrimary) return;
  const p = lassoPoint(e), q = lasso[lasso.length - 1];
  if (Math.hypot(p[0] - q[0], p[1] - q[1]) < 3) return;
  lasso.push(p);
  lassoPath.setAttribute('d', 'M' + lasso.map(xy => xy.join(',')).join('L') + 'Z');
});
lassoLayer.addEventListener('pointerup', e => {
  if (!lasso || !e.isPrimary) return;
  const xs = lasso.map(p => p[0]), ys = lasso.map(p => p[1]);
  const size = Math.min(Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys));
  if (lasso.length < 3 || size < 10) {
    lasso = null;
    lassoPath.setAttribute('d', '');
    lassoHint.textContent = 'Too small. Hold and drag a loop around an area';
    return;
  }
  setArea(lasso.map(p => map.containerPointToLatLng(p)));
});
lassoLayer.addEventListener('pointercancel', () => { lasso = null; lassoPath.setAttribute('d', ''); });

// Search
const search = document.getElementById('search');
const searchResults = document.getElementById('searchResults');
let matches = [], picked = 0;
const plain = t => t.toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();

function closeSearch() {
  matches = [];
  searchResults.classList.remove('open');
  search.setAttribute('aria-expanded', 'false');
  search.removeAttribute('aria-activedescendant');
}

function runSearch() {
  const words = plain(search.value).split(' ').filter(Boolean);
  if (!words.length) return closeSearch();
  // Every typed word has to start a word of the name; open and busy stations come first
  matches = (view === 'live' ? liveStations : stationList).filter(s => {
    const name = ' ' + plain(s.name);
    return words.every(w => name.includes(' ' + w));
  }).sort((a, b) => a.closed - b.closed || b.recent - a.recent).slice(0, 8);
  picked = 0;
  searchResults.classList.add('open');
  search.setAttribute('aria-expanded', 'true');
  showMatches();
}

function showMatches() {
  searchResults.replaceChildren(...(matches.length ? matches.map((s, i) => {
    const li = el('li', { id: `match${i}`, role: 'option', 'aria-selected': i === picked }, s.name,
      ...(s.closed ? [el('span', { class: 'muted' }, ` closed ${MONTHS[s.last]}`)] : []));
    // mousedown, so it lands before the input loses focus
    li.addEventListener('mousedown', e => { e.preventDefault(); chooseMatch(s); });
    return li;
  }) : [el('li', { class: 'none' }, 'No matching stations')]));
  if (matches.length) search.setAttribute('aria-activedescendant', `match${picked}`);
  else search.removeAttribute('aria-activedescendant');
}

function chooseMatch(s) {
  search.blur();
  goToStation(s);
}

search.addEventListener('input', runSearch);
search.addEventListener('blur', () => { closeSearch(); search.value = ''; });
search.addEventListener('keydown', e => {
  if (e.key === 'Escape') search.blur();
  else if (!matches.length) return;
  else if (e.key === 'Enter') chooseMatch(matches[picked]);
  else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
    e.preventDefault();
    picked = (picked + (e.key === 'ArrowDown' ? 1 : matches.length - 1)) % matches.length;
    showMatches();
  }
});

// Controls
const slider = document.getElementById('slider');
const btnPlay = document.getElementById('btnPlay');
const btnSpeed = document.getElementById('btnSpeed');
slider.max = MONTHS.length - 1;

slider.addEventListener('input', () => renderMonth(parseInt(slider.value)));

document.addEventListener('keydown', (e) => {
  if (e.target === search) return;
  // A focused slider or button already handles these keys itself
  if (e.target === slider && e.key.startsWith('Arrow')) return;
  if (e.target.tagName === 'BUTTON' && e.key === ' ') return;
  if (view === 'live') {
    if (e.key === 'Escape') closeLiveCard();
    return;
  }
  if (e.key === 'ArrowLeft' && slider.value > 0) {
    slider.value = parseInt(slider.value) - 1;
    renderMonth(parseInt(slider.value));
  } else if (e.key === 'ArrowRight' && slider.value < MONTHS.length - 1) {
    slider.value = parseInt(slider.value) + 1;
    renderMonth(parseInt(slider.value));
  } else if (e.key === 'Escape') {
    if (lassoLayer.classList.contains('open')) stopLasso();
    else if (chartPanel.classList.contains('expanded')) setExpanded(false);
    else if (chart) closeChart();
    else closeList();
  } else if (e.key === ' ') {
    e.preventDefault();
    togglePlay();
  }
});

let playing = false, playInterval = null, speedMs = 800;
const speeds = [{ label: '1x', ms: 800 }, { label: '2x', ms: 400 }, { label: '4x', ms: 200 }];
let speedIdx = 0;

function togglePlay() {
  playing = !playing;
  btnPlay.innerHTML = playing ? '&#9646;&#9646; Pause' : '&#9654; Play';
  btnPlay.classList.toggle('active', playing);
  if (playing) {
    playInterval = setInterval(() => {
      let next = parseInt(slider.value) + 1;
      if (next >= MONTHS.length) next = 0;
      slider.value = next;
      renderMonth(next);
    }, speedMs);
  } else clearInterval(playInterval);
}

btnPlay.addEventListener('click', togglePlay);
btnSpeed.addEventListener('click', () => {
  speedIdx = (speedIdx + 1) % speeds.length;
  speedMs = speeds[speedIdx].ms;
  btnSpeed.textContent = speeds[speedIdx].label;
  if (playing) {
    clearInterval(playInterval);
    playInterval = setInterval(() => {
      let next = parseInt(slider.value) + 1;
      if (next >= MONTHS.length) next = 0;
      slider.value = next;
      renderMonth(next);
    }, speedMs);
  }
});

// Open on the latest month; Play wraps around to the first
slider.value = MONTHS.length - 1;
renderMonth(MONTHS.length - 1);
if (location.hash === '#live') setLive(true);
</script>
</body>
</html>
'''

html = HTML_TEMPLATE.replace('__JSON_DATA__', json_data)

with open(OUT_PATH, "w", encoding="utf-8") as f:
    f.write(html)

import os
size_kb = os.path.getsize(OUT_PATH) / 1024
print(f"\nWrote {OUT_PATH} ({size_kb:.0f} KB)")
print("Open it in your browser!")
