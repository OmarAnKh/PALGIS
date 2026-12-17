import { chromium } from 'playwright';
import fs from 'fs';
fs.mkdirSync('frames', { recursive: true });
const b = await chromium.launch({ executablePath: '/usr/bin/google-chrome', args:['--allow-file-access-from-files'] });
const p = await b.newPage({ viewport: { width: 1920, height: 1080 } });
p.on('pageerror', e => console.log('ERR', e.message));
await p.goto('file://' + process.cwd() + '/video.html'); await p.evaluate(() => window.ready);
const FPS = 30, N = 720;
for (let i = 0; i < N; i++) {
  await p.evaluate(t => render(t), i / FPS);
  await p.screenshot({ path: `frames/f${String(i).padStart(4, '0')}.jpg`, type: 'jpeg', quality: 95 });
}
await b.close(); console.log('frames done');
