// Gera logo.png e icon.png a partir dos SVG. Uso: node arte/png.js
const {chromium} = require('playwright'), fs = require('fs'), path = require('path');
(async () => {
  const b = await chromium.launch(), app = path.join(__dirname, '..', 'assis_monitor');
  for (const [src, out, w, h] of [[path.join(__dirname, 'logo.svg'), 'logo.png', 750, 700], [path.join(app, 'web/icon.svg'), 'icon.png', 256, 256]]) {
    const p = await b.newPage({viewport: {width: w, height: h}});
    await p.setContent(`<style>body{margin:0}svg{display:block;width:${w}px;height:${h}px}</style>` + fs.readFileSync(src, 'utf8'));
    await p.screenshot({path: path.join(app, out), omitBackground: true});
  }
  await b.close();
})();
