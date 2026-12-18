// Capture two trusted local previews in isolated contexts, with matched viewport and DPR.
import { mkdir, writeFile } from 'node:fs/promises'
import { createRequire } from 'node:module'
import { resolve } from 'node:path'

const [output, left, right, ready, settle = '0'] = process.argv.slice(2)
if (!ready || !/^\d+$/.test(settle)) {
  throw new Error('Usage: node compare.mjs NEW_DIR LEFT_URL RIGHT_URL READY_SELECTOR [SETTLE_MS]')
}
const urls = [left, right].map((value) => new URL(value))
for (const url of urls) {
  if (!['http:', 'https:'].includes(url.protocol) || !['localhost', '127.0.0.1', '[::1]'].includes(url.hostname)) {
    throw new Error('Use local HTTP preview URLs')
  }
}
const require = createRequire(resolve('package.json'))
const { chromium } = require(process.env.PLAYWRIGHT_PATH || 'playwright')
await mkdir(output)
const browser = await chromium.launch({ channel: process.env.CHROME_CHANNEL || undefined })
const report = []
try {
  for (const [i, url] of urls.entries()) {
    const name = i ? 'right' : 'left'
    const page = await browser.newPage({ viewport: { width: 960, height: 800 }, deviceScaleFactor: 1 })
    await page.addInitScript(() => performance.setResourceTimingBufferSize(5000))
    const errors = []
    const record = { name, path: url.pathname, errors }
    report.push(record)
    page.on('pageerror', (error) => errors.push(error.message))
    page.on('requestfailed', (request) => errors.push([new URL(request.url()).pathname, request.failure()?.errorText]))
    page.on('response', (response) => {
      if (response.status() >= 400) errors.push([new URL(response.url()).pathname, response.status()])
    })
    const response = await page.goto(url.href, { waitUntil: 'domcontentloaded' })
    if (!response?.ok()) throw new Error('Navigation failed for ' + name)
    await page.locator(ready).first().waitFor({ state: 'visible' })
    if (+settle) await page.waitForTimeout(+settle)
    await page.screenshot({ path: resolve(output, name + '.png') })
    Object.assign(
      record,
      await page.evaluate(() => ({
        marks: performance.getEntriesByType('mark').map(({ name, startTime }) => ({ name, startTime })),
        resources: performance
          .getEntriesByType('resource')
          .filter((r) => /^https?:/.test(r.name))
          .map((r) => ({
            path: new URL(r.name).pathname,
            start: r.startTime,
            end: r.responseEnd,
            transferBytes: r.transferSize,
            encodedBytes: r.encodedBodySize,
          })),
      }))
    )
    await page.close()
  }
  await writeFile(
    resolve(output, 'index.html'),
    `<!doctype html><meta charset="utf-8">
<title>Preview comparison</title><style>body{margin:0;background:#111;color:#fff;display:flex;font:16px system-ui}
figure{width:50%;margin:0}img{width:100%}figcaption{padding:12px}</style>
<figure><figcaption>Left</figcaption><img src="left.png" alt="First capture"></figure>
<figure><figcaption>Right</figcaption><img src="right.png" alt="Second capture"></figure>`
  )
  for (const r of report) console.log(r.name, r.resources.length, 'resources,', r.errors.length, 'errors')
} finally {
  await browser.close()
  await writeFile(resolve(output, 'requests.json'), JSON.stringify(report, null, 2))
}
