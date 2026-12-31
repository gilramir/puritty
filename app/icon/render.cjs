// Renders NAME.svg (32 px and up) and NAME-small.svg (16 to 24 px), for
// puritty, puritty-ssh and puritty-sftp, to PNGs with transparent backgrounds, by Chromium through Playwright.
// Run from a directory whose node_modules has playwright:
//   node <this> <icon dir>
const { chromium } = require(process.cwd() + "/node_modules/playwright");
const fs = require("fs");
const dir = process.argv[2];
(async () => {
  const b = await chromium.launch();
  const pg = await b.newPage({ deviceScaleFactor: 1 });
  for (const [name, folder] of [["puritty", "png"], ["puritty-ssh", "png/ssh"], ["puritty-sftp", "png/sftp"]])
  for (const size of [16, 20, 24, 30, 32, 36, 40, 48, 64, 72, 96, 256]) {
    const svg = fs.readFileSync(`${dir}/${name}${size <= 24 ? "-small" : ""}.svg`, "utf8");
    await pg.setViewportSize({ width: size, height: size });
    await pg.setContent(`<style>html,body{margin:0;background:transparent}svg{display:block;width:${size}px;height:${size}px}</style>${svg}`);
    await pg.screenshot({ path: `${dir}/${folder}/${size}.png`, omitBackground: true, clip: { x: 0, y: 0, width: size, height: size } });
  }
  // Android's (docs/android.md AN16): the art within the middle of a square whose edges the launcher cuts to a shape of its own
  for (const [name, out] of [["puritty", "one_terminal"], ["puritty-ssh", "two_terminals"]]) {
    const svg = fs.readFileSync(`${dir}/${name}.svg`, "utf8");
    await pg.setViewportSize({ width: 432, height: 432 });
    await pg.setContent(`<style>html,body{margin:0;background:transparent}svg{position:absolute;left:113px;top:113px;width:206px;height:206px}</style>${svg}`);
    await pg.screenshot({ path: `${dir}/../android/shell/res/mipmap-xxxhdpi/${out}_art.png`, omitBackground: true });
  }
  await b.close();
})();
