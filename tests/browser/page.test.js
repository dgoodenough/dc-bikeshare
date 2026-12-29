"use strict";
/* Does the page still work? Opens it in Chromium and uses it, on a desktop and a phone screen.

       npm install --no-save playwright@1.63.0 leaflet@1.9.4 && npx playwright install chromium
       node --test tests/browser/*.test.js

   The monthly update runs this before it publishes, and nothing here pins a figure that update changes.
   Any script error, missing file or lost page counter fails the test that saw it. */
const assert = require("node:assert/strict");
const fs = require("node:fs");
const http = require("node:http");
const path = require("node:path");
const { after, before, test } = require("node:test");
const { chromium } = require("playwright");

const SITE = path.join(__dirname, "..", "..");
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css",
                ".json": "application/json", ".svg": "image/svg+xml", ".png": "image/png" };
// Leaflet comes from npm here instead of the CDN the page uses.
const LEAFLET = path.join(path.dirname(require.resolve("leaflet/package.json")), "dist");

let server, base, browser;
before(async () => {
  server = http.createServer((req, res) => {
    let { pathname } = new URL(req.url, "http://x");
    if (pathname.endsWith("/")) pathname += "index.html";
    const file = path.join(SITE, path.normalize(pathname));
    if (!file.startsWith(SITE) || !fs.existsSync(file)) { res.writeHead(404).end(); return; }
    res.writeHead(200, { "content-type": TYPES[path.extname(file)] || "text/plain" });
    fs.createReadStream(file).pipe(res);
  });
  await new Promise(done => server.listen(0, "127.0.0.1", done));
  base = `http://127.0.0.1:${server.address().port}/`;
  browser = await chromium.launch();
});
after(async () => { await browser?.close(); server?.close(); });

const SCREENS = { desktop: { width: 1440, height: 900 }, phone: { width: 390, height: 844 } };
function pageTest(name, body, file = "bikeshare_map.html") {
  for (const [screen, viewport] of Object.entries(SCREENS)) {
    test(`${name} (${screen})`, async () => {
      const context = await browser.newContext({ viewport, locale: "en-US" });
      try {
        const page = await context.newPage();
        page.setDefaultTimeout(10_000);
        const problems = [];
        let counted = 0;
        page.on("pageerror", e => problems.push(e.message));
        page.on("response", r => {
          if (r.url().startsWith(base) && r.status() >= 400 && !r.url().endsWith("/favicon.ico")) {
            problems.push(`${r.status()} ${r.url()}`);
          }
        });
        // Nothing here depends on another site being up, or is counted as a visit.
        await page.route(url => !url.href.startsWith(base) && /^https?:/.test(url.href), route => {
          const url = route.request().url();
          if (url.includes("gc.zgo.at")) counted++;
          const leaflet = url.match(/unpkg\.com\/leaflet@[^/]+\/dist\/(.+)$/);
          if (leaflet) return route.fulfill({ path: path.join(LEAFLET, leaflet[1]) });
          if (url.includes("tile.openstreetmap.org")) return route.abort();
          return route.fulfill({ contentType: "text/javascript", body: "" });
        });
        await page.goto(base + file);
        await body(page, screen);
        assert.deepEqual(problems, [], "the page raised errors");
        assert.equal(counted, 1, "the page counter should load exactly once");
        const spill = await page.evaluate(() =>
          document.documentElement.scrollWidth - document.documentElement.clientWidth);
        assert.ok(spill <= 1, `the page is ${spill}px wider than the screen`);
      } finally { await context.close(); }
    });
  }
}

const text = (page, sel) => page.locator(sel).innerText();
const months = JSON.parse(fs.readFileSync(path.join(SITE, "map_data.json"), "utf8")).months;

pageTest("the map shows the data in map_data.json", async page => {
  await page.waitForFunction(() => document.getElementById("statTotal").textContent !== "0");
  assert.equal(await page.locator("#slider").getAttribute("max"), String(months.length - 1));
  await page.locator("#slider").evaluate((el, last) => {
    el.value = last;
    el.dispatchEvent(new Event("input"));
  }, months.length - 1);
  for (const id of ["statStations", "statTotal", "statElectric", "statClassic"]) {
    assert.match(await text(page, "#" + id), /[1-9]/, `${id} is empty for ${months.at(-1)}`);
  }
});

pageTest("search, rankings and the ridership chart open", async page => {
  await page.fill("#search", "Union Station");
  await page.waitForSelector("#searchResults li");
  await page.keyboard.press("Escape");
  await page.click("#btnRank");
  assert.ok(await page.locator("#rankList li").count() >= 10);
  await page.click("#listClose");
  await page.click("#btnSystem");
  await page.waitForSelector("#chartWrap svg");
});

pageTest("the heatmap draws, follows the month slider and turns off", async page => {
  const bandAreas = () => page.evaluate(() => {
    const bands = heatBands(MONTHS[slider.value], heatBlur.m), count = Array(10).fill(0);
    for (const b of bands) if (b < 10) count[b]++;
    return count;
  });
  const setMonth = i => page.locator("#slider").evaluate((el, i) => {
    el.value = i;
    el.dispatchEvent(new Event("input"));
  }, i);
  const image = () => page.evaluate(() => heat.canvas.toDataURL());
  await page.click("#btnHeat");
  assert.equal(await page.locator(".leaflet-heat-pane canvas").count(), 1);
  assert.match(await text(page, "#heatHalf"), /[1-9]/);
  await setMonth(0);
  const first = await image();
  await setMonth(months.length - 1);
  const latest = await image();
  assert.notEqual(latest, first, "the heatmap did not change with the month");
  const areas = await bandAreas();
  assert.ok(areas.every((n, i) => n > 0 && (i === 0 || n >= areas[i - 1])),
    `denser bands should cover less ground: ${areas}`);
  await page.click(".legend-options .btn:not(.active)");
  assert.notEqual(await image(), latest, "smoothing did not change the heatmap");
  await page.click("#btnHeat");
  assert.equal(await page.locator(".leaflet-heat-pane canvas").count(), 0);
  assert.ok(await page.locator(".leaflet-marker-icon").count() > 100);
});

const FEED = {
  station_information: { data: { stations: [
    { station_id: "a", name: "Columbus Circle / Union Station", lat: 38.89696, lon: -77.00493 },
    { station_id: "b", name: "Just <b>opened</b>", lat: 38.91, lon: -77.04 },
    { station_id: "c", name: "Out of service", lat: 38.92, lon: -77.03 }] } },
  station_status: { last_updated: 1798576780, data: { stations: [
    { station_id: "a", is_installed: 1, is_renting: 1, num_bikes_available: 9, num_ebikes_available: 4, num_docks_available: 3 },
    { station_id: "b", is_installed: 1, is_renting: 1, num_bikes_available: 2, num_ebikes_available: 0, num_docks_available: 8 },
    { station_id: "c", is_installed: 1, is_renting: 0, num_bikes_available: 5, num_ebikes_available: 5, num_docks_available: 0 }] } },
  free_bike_status: { data: { bikes: [
    { bike_id: "x", lat: 38.9, lon: -77.03, is_reserved: 0, is_disabled: 0, current_range_meters: 16090 }] } }
};

pageTest("the live part shows the feed and only its own controls", async page => {
  await page.route(/gbfs\.lyft\.com/, route =>
    route.fulfill({ json: FEED[route.request().url().match(/(\w+)\.json/)[1]] }));
  await page.click("#btnLive");
  await page.waitForFunction(() => /As of/.test(document.getElementById("liveStatus").textContent));
  assert.equal(await text(page, "#monthLabel"), "Live now");
  const shown = sel => page.locator(sel).isVisible();
  for (const id of ["#btnPlay", "#btnSpeed", "#slider", "#btnHeat", "#btnRank", "#btnArea", "#btnSystem"]) {
    assert.equal(await shown(id), false, id);
  }
  const stats = {};
  for (const id of ["statStations", "statTotal", "statElectric", "statClassic", "statDockless"]) stats[id] = await text(page, "#" + id);
  // Bikes at a station that isn't renting don't count as available
  assert.deepEqual(stats, { statStations: "3", statTotal: "2", statElectric: "4", statClassic: "7", statDockless: "1" });
  for (const [i, title, counts] of [[0, "Columbus Circle / Union Station", "4 E-bikes 5 Classic 3 Empty docks"],
                                    [1, "Just <b>opened</b>", "0 E-bikes 2 Classic 8 Empty docks"]]) {
    await page.evaluate(i => stationMarkers[i].fire("click"), i);
    assert.equal(await text(page, "#liveTitle"), title);
    assert.equal((await text(page, "#liveCounts")).replace(/\s*\n\s*/g, " "), counts);
    assert.equal(await shown("#liveHistory"), i === 0);
  }
  // The keys that move the months do nothing here
  await page.keyboard.press("ArrowLeft");
  assert.equal(await text(page, "#monthLabel"), "Live now");

  await page.fill("#search", "union station");
  await page.keyboard.press("Enter");
  assert.equal(await text(page, "#liveTitle"), "Columbus Circle / Union Station");
  await page.click("#liveHistory");
  assert.equal(await text(page, "#chartTitle"), "Columbus Circle / Union Station");
  assert.equal(await text(page, "#monthLabel"), months.at(-1));
  assert.equal(await text(page, "#statTotalLabel"), "Rides");
  assert.equal(await shown("#livePanel"), false);
  assert.equal(await shown("#btnPlay"), true);
});

pageTest("the live view says so when the feed is down", async page => {
  await page.route(/gbfs\.lyft\.com/, route => route.abort());
  await page.click("#btnLive");
  await page.waitForFunction(() => /reach the live feed/.test(document.getElementById("liveStatus").textContent));
  await page.click("#btnHistory");
  await page.click("#btnHeat");
  // The history comes back as it was left
  await page.click("#btnLive");
  await page.click("#btnHistory");
  assert.match(await text(page, "#heatHalf"), /[1-9]/);
});

test("the address people share leads to the map", () => {
  assert.match(fs.readFileSync(path.join(SITE, "index.html"), "utf8"), /url=bikeshare_map\.html/);
});
