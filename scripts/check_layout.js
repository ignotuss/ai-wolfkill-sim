/* 布局与像素校验：溢出、座位重叠、表格边界、截图非空白。 */
const fs = require("fs");
const { chromium } = require("playwright");
const { PNG } = require("pngjs");

const BASE = process.env.BASE_URL || "http://127.0.0.1:8787";

async function metrics(page, label) {
  const m = await page.evaluate(() => {
    const seats = [...document.querySelectorAll(".seat")].map((s) => {
      const r = s.getBoundingClientRect();
      return { left: r.left, top: r.top, right: r.right, bottom: r.bottom, cx: r.left + r.width / 2, cy: r.top + r.height / 2 };
    });
    const table = document.querySelector(".table").getBoundingClientRect();
    let minDist = Infinity;
    for (let i = 0; i < seats.length; i++) {
      for (let j = i + 1; j < seats.length; j++) {
        const d = Math.hypot(seats[i].cx - seats[j].cx, seats[i].cy - seats[j].cy);
        if (d < minDist) minDist = d;
      }
    }
    const avgSeat = seats.length ? seats.reduce((a, s) => a + (s.right - s.left), 0) / seats.length : 0;
    return {
      overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
      seatCount: seats.length,
      minSeatDist: Math.round(minDist * 100) / 100,
      avgSeatWidth: Math.round(avgSeat * 100) / 100,
      tableWidth: Math.round(table.width),
      seatsOutsideTable: seats.filter(
        (s) => s.left < table.left - 1 || s.top < table.top - 1 || s.right > table.right + 1 || s.bottom > table.bottom + 1
      ).length,
    };
  });
  console.log(label, JSON.stringify(m));
}

function nonblankColors(pngPath) {
  const data = PNG.sync.read(fs.readFileSync(pngPath));
  const colors = new Set();
  for (let i = 0; i < data.data.length; i += 16) {
    colors.add(data.data.readUInt32BE(i));
    if (colors.size > 200) break;
  }
  return colors.size;
}

(async () => {
  const browser = await chromium.launch({ channel: "msedge", headless: true });

  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await page.goto(BASE, { waitUntil: "networkidle" });
  await page.click("#btnStart");
  await page.waitForSelector(".seat");
  for (let i = 0; i < 8; i++) {
    await page.click("#btnStep");
    await page.waitForTimeout(100);
  }
  await metrics(page, "desktop");

  const mobile = await browser.newPage({ viewport: { width: 390, height: 844 } });
  await mobile.goto(BASE, { waitUntil: "networkidle" });
  await mobile.click("#btnStart");
  await mobile.waitForSelector(".seat");
  for (let i = 0; i < 6; i++) {
    await mobile.click("#btnStep");
    await mobile.waitForTimeout(100);
  }
  await metrics(mobile, "mobile");

  await browser.close();

  ["werewolf_desktop_initial.png", "werewolf_desktop_final.png", "werewolf_mobile_mid.png"].forEach((name) => {
    const p = `${process.env.SHOT_DIR || "."}/${name}`;
    console.log(name, "distinctColorsSample:", nonblankColors(p));
  });
  console.log("DONE");
})().catch((e) => {
  console.error("FAIL", e);
  process.exit(1);
});
