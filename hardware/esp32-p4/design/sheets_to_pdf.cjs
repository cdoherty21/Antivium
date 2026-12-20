// Combine the blueprint SVG sheets into one A3-landscape PDF with Chromium (Playwright).
// Usage: node hardware/esp32-p4/design/sheets_to_pdf.cjs
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');
const dir = path.resolve(__dirname, '../drawings');
const sheets = JSON.parse(fs.readFileSync(path.join(dir, '_views', 'sheets.json'), 'utf8'));
const pages = sheets.map(f => '<div class="p">' + fs.readFileSync(path.join(dir, f), 'utf8') + '</div>').join('');
const html = '<!doctype html><style>@page{size:420mm 297mm;margin:0}html,body{margin:0}' +
  '.p{width:420mm;height:297mm;page-break-after:always;overflow:hidden}.p svg{display:block;width:420mm;height:297mm}</style>' + pages;
(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage();
  await page.setContent(html, { waitUntil: 'load' });
  const out = path.join(dir, 'antivium-farm-esp32p4-blueprints.pdf');
  await page.pdf({ path: out, width: '420mm', height: '297mm', printBackground: true, preferCSSPageSize: true });
  await browser.close();
  console.log('wrote', out);
})();
