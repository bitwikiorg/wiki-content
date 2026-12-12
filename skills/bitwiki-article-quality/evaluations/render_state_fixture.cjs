// Optional isolated rendering smoke; no wiki runtime or package installs.
const fs = require('fs');
const [fixture, bundle, executablePath, playwright] = process.argv.slice(2);
if (!(fixture && bundle && executablePath && playwright)) {
  console.error('Usage: node render_state_fixture.cjs fixture.json mermaid.min.js chromium playwright-core-module-path');
  process.exit(2);
}
const { chromium } = require(playwright);
(async () => {
  const cases = JSON.parse(fs.readFileSync(fixture, 'utf8'));
  const browser = await chromium.launch({ executablePath, headless: true, args: ['--disable-dev-shm-usage'] });
  try {
    const page = await browser.newPage();
    await page.setContent('<meta charset="utf-8"><div id="cases"></div>');
    await page.addScriptTag({ path: bundle });
    await page.evaluate((source) => {
      const parent = document.querySelector('#cases');
      for (const item of source) {
        const node = document.createElement('div');
        node.classList.add('mermaid');
        node.textContent = item.state_source;
        parent.append(node);
      }
      mermaid.initialize({ startOnLoad: false, securityLevel: 'strict' });
      mermaid.init(undefined, parent.querySelectorAll('.mermaid'));
    }, cases);
    await page.locator('.mermaid svg').nth(cases.length - 1).waitFor({ timeout: 6000 });
    const measurements = await page.locator('.mermaid svg').evaluateAll(nodes => nodes.map(node => ({
      directedMarkers: node.querySelectorAll('g.edgePaths path[marker-end]').length,
      edgeLabels: Array.from(node.querySelectorAll('g.edgeLabels text,g.edgeLabels foreignObject')).map(e => e.textContent).sort()
    })));
    const labels = ['20 percent', '40 percent', '60 percent', '80 percent'];
    if (measurements.length !== 2 || !cases[0].matches_technical || cases[1].matches_technical ||
        measurements.some(m => m.directedMarkers !== 4 || JSON.stringify(m.edgeLabels) !== JSON.stringify(labels))) {
      throw Error('browser fixture or attached fidelity result differed from expectations');
    }
    console.log(JSON.stringify({
      runtime: 'Standalone browser SVG; not MediaWiki runtime',
      caseResults: measurements.map((m, i) => ({ ...m, matchesTechnical: cases[i].matches_technical }))
    }, null, 2));
  } finally {
    await browser.close();
  }
})().catch(err => { console.error(err.message); process.exitCode = 1; });
