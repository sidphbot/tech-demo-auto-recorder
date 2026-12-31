const fs = require("node:fs");
const { createCanvas, loadImage } = require("@napi-rs/canvas");
const c = createCanvas(1920, 1080),
  g = c.getContext("2d");
const { panels, seconds, scope } = JSON.parse(
  fs.readFileSync("panels.json", "utf8"),
);
function text(t, x, y, size, color, w = 1680) {
  g.fillStyle = color;
  g.font = "bold " + size + "px sans-serif";
  g.fillText(String(t), x, y, w);
}
async function run() {
  const pics = await Promise.all(
    panels.map((p, i) => (p.picture ? loadImage("frame" + i + ".png") : null)),
  );
  for (let n = 0; n < seconds * 24; n++) {
    let clock = (n * panels.length) / (seconds * 24),
      i = Math.floor(clock),
      t = clock - i;
    let p = panels[i],
      v = 1 - (1 - Math.min(1, t * 3)) ** 4;
    g.fillStyle = "#f8f6ef";
    g.fillRect(0, 0, 1920, 1080);
    text(scope, 100, 110, 40, "#116a60");
    text(p.title, 96, 245 + 25 * (1 - v), 80, "#111f2a");
    g.fillStyle = "#112334";
    g.fillRect(96, 310, 1728, 610);
    g.fillStyle = "#39d6ac";
    g.fillRect(96, 310, (1728 * clock) / panels.length, 12);
    if (pics[i]) g.drawImage(pics[i], 790, 353, 980, 551);
    p.rows.forEach((s, j) => {
      g.globalAlpha = Math.min(1, Math.max(0, (t - j * 0.07) * 5));
      text(
        s,
        156 + (1 - v) * 32,
        477 + j * 138,
        52,
        j ? "#f8f6ef" : "#55e7bd",
        pics[i] ? 580 : 1570,
      );
    });
    g.globalAlpha = 1;
    text(
      "DemoForge   /   " + (i + 1) + " of " + panels.length,
      98,
      1010,
      36,
      "#116a60",
    );
    const buf = c.data();
    let pos = 0;
    while (pos < buf.length) pos += fs.writeSync(1, buf, pos, buf.length - pos);
  }
}
run().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
