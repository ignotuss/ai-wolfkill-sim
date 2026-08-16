/* 雾隐钟鸣网页验证：版型切换、钟鸣芯片、桌面与移动端截图。 */
const { chromium } = require("playwright");

const SHOTS = process.env.SHOT_DIR || ".";
const BASE = process.env.BASE_URL || "http://127.0.0.1:8787";

(async () => {
  const browser = await chromium.launch({ channel: "msedge", headless: true });
  const errors = [];

  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  page.on("console", (m) => {
    if (m.type() === "error") errors.push("[console] " + m.text());
  });
  page.on("pageerror", (e) => errors.push("[pageerror] " + e.message));

  await page.goto(BASE, { waitUntil: "networkidle" });
  await page.selectOption("#board", "fog_bell_12");
  await page.click("#btnStart");
  await page.waitForSelector(".seat");
  console.log("CENTER TITLE:", await page.textContent(".center-title"));
  await page.waitForFunction(() => !document.getElementById("btnStep").disabled);
  await page.click("#btnAuto");
  await page.waitForFunction(
    () => document.getElementById("statusStrip").textContent.includes("胜方"),
    null,
    { timeout: 120000 }
  );
  await page.waitForTimeout(300);
  console.log("FINAL BELL:", await page.textContent("#chipBell"));
  await page.screenshot({ path: `${SHOTS}/fog_desktop_final.png`, fullPage: true });

  await page.click('.tab[data-tab="runs"]');
  await page.waitForSelector(".run-item");
  await page.click(".run-item .run-load");
  await page.waitForFunction(() =>
    document.getElementById("phaseMeta").textContent.startsWith("回放")
  );
  console.log("REPLAY LOAD OK");

  const mobile = await browser.newPage({ viewport: { width: 390, height: 844 } });
  mobile.on("console", (m) => {
    if (m.type() === "error") errors.push("[mobile-console] " + m.text());
  });
  mobile.on("pageerror", (e) => errors.push("[mobile-pageerror] " + e.message));
  await mobile.goto(BASE, { waitUntil: "networkidle" });
  await mobile.selectOption("#board", "fog_bell_12");
  await mobile.click("#btnStart");
  await mobile.waitForSelector(".seat");
  await mobile.waitForFunction(() => !document.getElementById("btnStep").disabled);
  for (let i = 0; i < 6; i++) {
    await mobile.click("#btnStep");
    await mobile.waitForTimeout(100);
  }
  await mobile.screenshot({ path: `${SHOTS}/fog_mobile_mid.png`, fullPage: true });

  await browser.close();
  console.log("ERRORS:", errors.length);
  errors.forEach((e) => console.log(e));
  console.log("DONE");
})().catch((e) => {
  console.error("FAIL", e);
  process.exit(1);
});
