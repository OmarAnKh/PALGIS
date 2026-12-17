import { chromium } from 'playwright';
import fs from 'fs';
const d = JSON.parse(fs.readFileSync('mapdata.json'));
const S = 0.5; const w = Math.round(d.W*S), h = Math.round(d.H*S);
const themes = {
  dark: { bg: 'transparent', bld: '#2a5aa0', minor: '#3f74c4', major: '#85ade6' },
  light: { bg: '#eef2f6', bld: '#d6dde8', minor: '#ffffff', major: '#fdfdfd', majorCase: '#c9d3e1', minorCase:'#dfe5ee' },
};
const b = await chromium.launch({ executablePath: '/usr/bin/google-chrome' });
for (const [name, c] of Object.entries(themes)) {
  const p = await b.newPage({ viewport: { width: w, height: h } });
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${d.W} ${d.H}">
  <rect width="100%" height="100%" fill="${c.bg}"/>
  <path d="${d.bld}" fill="${c.bld}" fill-opacity="${name==='dark'?0.55:1}"/>
  ${c.minorCase?`<path d="${d.roadMinor}" fill="none" stroke="${c.minorCase}" stroke-width="16" stroke-linecap="round" stroke-linejoin="round"/>`:''}
  ${c.majorCase?`<path d="${d.roadMajor}" fill="none" stroke="${c.majorCase}" stroke-width="30" stroke-linecap="round" stroke-linejoin="round"/>`:''}
  <path d="${d.roadMinor}" fill="none" stroke="${c.minor}" stroke-width="${name==='dark'?5:10}" stroke-opacity="${name==='dark'?0.6:1}" stroke-linecap="round" stroke-linejoin="round"/>
  <path d="${d.roadMajor}" fill="none" stroke="${c.major}" stroke-width="${name==='dark'?9:20}" stroke-linecap="round" stroke-linejoin="round" ${name==='dark'?'stroke-opacity="0"':''}/>
  </svg>`;
  await p.setContent(`<html><body style="margin:0;background:transparent">${svg}</body></html>`);
  await p.screenshot({ path: `base_${name}.png`, omitBackground: true });
}
await b.close();
