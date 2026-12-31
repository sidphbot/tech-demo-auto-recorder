const fs = require("fs");
const {
  frame,
  c,
  g,
  fill,
  line,
  circ,
  txt,
  lab,
  show,
  cl,
  ease,
  smooth,
} = require("./hotcb.cjs");
const api = require("./proof/fastapi.json").events,
  uv = require("./proof/uv.json");
const ink = "#10202c",
  paper = "#f5f4ed",
  white = "#f9fcff",
  muted = "#adc1cc",
  teal = "#096e60",
  green = "#60ebc3",
  orange = "#ff9774",
  slate = "#455f70",
  violet = "#dec4ff",
  purple = "#624498",
  stroke = "#364c5c",
  dull = "#d3e1e4";
const tr = (s, x, y, sz, col = ink, a = "left", max = 1880) =>
  txt(String(s), x, y, sz, col, "Title", a, max);
const co = (s, x, y, sz, col = ink, a = "left", max = 1880) =>
  txt(String(s), x, y, sz, col, "Code", a, max);
const pro = (s, x, y, sz, col = ink, a = "left", max = 1880) =>
  txt(String(s), x, y, sz, col, "Text", a, max);
function header(name, tag, h, detail, i, t, dark) {
  const bg = dark ? "#121623" : paper,
    fg = dark ? white : ink,
    sub = dark ? muted : slate,
    accent = dark ? violet : teal;
  fill(0, 0, 1920, 1080, bg);
  g.lineCap = "round";
  fill(98, 66, 60, 60, dark ? violet : teal, 14);
  if (dark) {
    line(113, 84, 124, 96, ink, 5);
    line(124, 96, 113, 108, ink, 5);
    line(132, 108, 144, 108, ink, 5);
  } else {
    g.fillStyle = white;
    g.beginPath();
    for (let [x, y] of [
      [133, 73],
      [110, 100],
      [125, 100],
      [121, 119],
      [146, 91],
      [131, 91],
    ])
      g.lineTo(x, y);
    g.fill();
  }
  let w = tr(name, 180, 114, 52, fg);
  co("/  " + tag, 215 + w, 109, 30, sub);
  for (let k = 0; k < 4; k++) {
    let x = 1405 + k * 107;
    fill(x, 88, 92, 11, dark ? "#303a4d" : "#d7dcd7", 5);
    let q = k < i ? 1 : k == i ? t / (i === 3 ? 7 : 6) : 0;
    if (q > 0) fill(x, 88, Math.max(10, 92 * q), 11, accent, 5);
  }
  show(t + 0.32, () => tr(h, 94, 248, 83, fg, "left", 1730));
  show(t + 0.17, () => pro(detail, 100, 323, 41, sub, "left", 1730));
}
function tickets(i, t) {
  const a = api[0],
    b = api[1],
    q = i < 2 ? a.input.quantity : b.input.quantity;
  header(
    "FastAPI",
    "REQUEST VALIDATION",
    [
      "Can I order zero tickets?",
      "The API rejects the order.",
      "Change just the quantity.",
      "Two tickets. One order.",
    ][i],
    [
      "This checkout sends the quantity to a local FastAPI endpoint.",
      "The response identifies the field that broke the rule.",
      "The server requires at least one ticket. Let’s try two.",
      "The first request never reached the order handler.",
    ][i],
    i,
    t,
    false,
  );
  fill(96, 383, 1728, 564, ink, 38);
  fill(96, 383, 795, 564, "#fff", 38);
  fill(841, 383, 60, 564, "#fff");
  co("BOX OFFICE   /   TEST EVENT", 155, 461, 29, slate);
  tr("Night Shift", 150, 563, 76);
  for (let k = 0; k < 8; k++) {
    let h = 36 + Math.sin(k * 4 + t * 2.7) * 22;
    line(658 + 21 * k, 537 - h / 2, 658 + 21 * k, 537 + h / 2, teal, 12);
  }
  line(155, 608, 840, 608, dull);
  pro("Ticket quantity", 155, 699, 43);
  let changed = i === 2 && t < 3.96,
    submitted = i === 1 || i === 3 || changed,
    err = i === 1 || changed;
  let v = changed ? 0 : q,
    active = i == 2 && t > 3.1 && t < 5;
  fill(
    648,
    631,
    190,
    103,
    active ? "#cefae9" : err ? "#fff1ea" : "#eaf0ef",
    16,
  );
  co(v, 743, 701, 56, err ? "#a43316" : teal, "center");
  fill(154, 781, 685, 104, i === 3 ? "#d9f6ec" : teal, 16);
  tr(
    i === 3 ? "Order confirmed" : "Place order",
    496,
    848,
    43,
    i === 3 ? teal : white,
    "center",
  );
  co("POST   /orders", 966, 467, 39, white);
  co(
    submitted
      ? err
        ? a.status + "  REJECTED"
        : b.status + "  CREATED"
      : "REQUEST",
    1752,
    467,
    36,
    err ? orange : green,
    "right",
  );
  line(966, 510, 1752, 510, stroke);
  const items = err
    ? [
        ["FIELD", a.body.detail[0].loc.join(".")],
        ["RULE", "quantity >= " + a.body.detail[0].ctx.ge],
      ]
    : i == 3
      ? [
          [
            "RESPONSE BODY",
            JSON.stringify(b.body).replaceAll(":", ": ").replace(",", ", "),
          ],
          ["SAVED ORDERS", b.saved],
        ]
      : [
          ["REQUEST BODY", '{ "quantity": ' + v + " }"],
          ["SAVED ORDERS", a.saved],
        ];
  items.forEach(([label, val], idx) => {
    let y = 593 + idx * 177;
    co(label, 967, y, 29, muted);
    co(
      val,
      965,
      y + 83,
      String(val).length > 22 ? 40 : 54,
      err ? orange : idx ? green : white,
      "left",
      795,
    );
  });
  if (i !== 3) {
    let u =
      i == 0 ? smooth((t - 3.8) / 1.52) : i == 2 ? smooth((t - 4.1) / 1.45) : 1;
    let x = 804 - 150 * u,
      y = 702 + 137 * u;
    if (i == 1) {
      x += smooth(t / 1.35) * 425;
      y -= smooth(t / 1.35) * 152;
    }
    if (i == 2 && t < 3.2) {
      x += 280 * (1 - smooth(t / 2.5));
      y -= 20 * (1 - smooth(t / 2.5));
    }
    if (t > 5.47 || (i == 2 && t > 3.55 && t < 4.2))
      circ(x, y, 36, "#63ebc494");
    g.save();
    g.translate(x, y);
    g.fillStyle = ink;
    g.strokeStyle = white;
    g.lineWidth = 4;
    g.beginPath();
    for (let z of [
      [0, 0],
      [10, 56],
      [21, 40],
      [34, 62],
      [44, 56],
      [31, 34],
      [51, 32],
    ])
      g.lineTo(...z);
    g.closePath();
    g.stroke();
    g.fill();
    g.restore();
  }
  co("Reconstructed view   /   FastAPI TestClient", 99, 1018, 27, slate);
  co("Local example   /   No purchases", 1820, 1018, 27, teal, "right");
}
function lock(i, t) {
  const r = uv.runs,
    fail = r[1],
    z = r[i],
    after = i >= 3 || (i == 2 && t >= 3.65),
    updated = i >= 1 || t > 1.3;
  header(
    "uv",
    "LOCKFILE CHECK",
    [
      "One version bump. Two files.",
      "Catch drift before the build.",
      "Refresh the lockfile.",
      "Run the same check again.",
    ][i],
    [
      "The project version changed. Its lockfile still has the previous value.",
      "Check mode reports the mismatch without rewriting either file.",
      "This command updates the locked project version in place.",
      "The project and its lockfile now agree.",
    ][i],
    i,
    t,
    true,
  );
  for (let k = 0; k < 2; k++) {
    let x = 96 + k * 882;
    fill(x, 389, 846, 211, "#242c40", 28);
    co(k ? "uv.lock" : "pyproject.toml", x + 48, 451, 33, muted);
    let w = k
      ? after
        ? r[2].lock
        : fail.lock
      : updated
        ? fail.project
        : r[0].project;
    let col = k && !after && updated ? orange : after ? green : violet;
    co("version =", x + 48, 549, 48, white);
    co('"' + w + '"', x + 385, 553, 61, col);
    if ((!k && i === 0) || (k && i === 2)) {
      let a = t - (k ? 3.65 : 1.3);
      if (a >= 0 && a < 1) fill(x + 387, 565, 258 * (1 - a), 5, col);
    }
  }
  fill(96, 638, 1728, 305, "#090d18", 28);
  let cmd = i === 0 ? "project version    1.0.0  ->  1.1.0" : z.command;
  let n = Math.floor(cl((t + 0.1) / (i === 0 ? 0.8 : 1.3)) * cmd.length);
  co(i === 0 ? "#" : "$", 150, 727, 46, violet);
  co(cmd.slice(0, n), 211, 727, 46, white);
  if (t < 1.6) fill(211 + n * 27.6, 686, 15, 51, violet);
  let delay = [1.4, 1.8, 3.65, 2.7][i],
    col = i <= 1 ? orange : green;
  show(
    t - delay,
    () => {
      co(
        [
          "The lockfile is still at " + fail.lock + ".",
          "The lockfile needs an update.",
          "Updated demo  v" + fail.lock + " -> v" + z.lock,
          "No changes required.",
        ][i],
        153,
        850,
        46,
        col,
      );
      let badge = i === 0 ? "STALE" : "EXIT  " + z.result;
      fill(1444, 781, 310, 101, i <= 1 ? "#452825" : "#143a32", 17);
      co(badge, 1599, 849, 41, col, "center");
    },
    10,
  );
  co("Offline test   /   " + uv.version.split(" (")[0], 98, 1018, 27, muted);
  co("Local fixture   /   Output summary", 1820, 1018, 27, violet, "right");
}
const render = { hotcb: frame, fastapi: tickets, uv: lock };
let [key, scene] = process.argv.slice(2);
if (!key) {
  for (let [key, fn] of Object.entries(render))
    for (let i = 0; i < 4; i++) {
      fn(i, 5.25);
      fs.writeFileSync("../work/" + key + i + ".png", c.toBuffer("image/png"));
    }
} else {
  let i = Number(scene);
  for (let n = 0; n < (i == 3 ? 7 : 6) * 24; n++) {
    render[key](i, n / 24);
    let b = c.data(),
      o = 0;
    while (o < b.length) o += fs.writeSync(1, b, o, b.length - o);
  }
}
