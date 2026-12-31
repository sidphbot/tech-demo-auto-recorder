const fs = require("fs"),
  { createCanvas, GlobalFonts } = require("@napi-rs/canvas");
for (const [f, a] of [
  ["space-grotesk/SpaceGrotesk_700Bold", "Title"],
  ["dm-mono/DMMono_400Regular", "Code"],
  ["inter/Inter_400Regular", "Text"],
  ["inter/Inter_700Bold", "Heavy"],
])
  GlobalFonts.registerFromPath("./fonts/" + f + ".ttf", a);
const d = require("./proof/hotcb.json"),
  W = 1920,
  H = 1080,
  c = createCanvas(W, H),
  g = c.getContext("2d"),
  fps = 24;
const bg = "#f5f4ed",
  ink = "#101e2b",
  dull = "#4e6067",
  blue = "#5bbdff",
  teal = "#00745f",
  mint = "#58eac1",
  red = "#ff8465",
  brick = "#af3920",
  white = "#f6faf8",
  muted = "#aabec8",
  rule = "#3c5060",
  cyan = "#b8e4ff";
const cl = (x) => Math.min(1, Math.max(0, x)),
  ease = (x) => 1 - Math.pow(1 - cl(x), 4),
  smooth = (x) => ((x = cl(x)), x * x * (3 - 2 * x));
function fill(x, y, w, h, col, r = 0) {
  g.beginPath();
  g.roundRect(x, y, w, h, r);
  g.fillStyle = col;
  g.fill();
}
function line(x, y, x1, y1, col, w = 2) {
  g.strokeStyle = col;
  g.lineWidth = w;
  g.beginPath();
  g.moveTo(x, y);
  g.lineTo(x1, y1);
  g.stroke();
}
function circ(x, y, r, col) {
  g.fillStyle = col;
  g.beginPath();
  g.arc(x, y, r, 0, Math.PI * 2);
  g.fill();
}
function txt(
  s,
  x,
  y,
  sz,
  col = ink,
  face = "Text",
  align = "left",
  max = 1950,
) {
  g.font = sz + "px " + face;
  g.textAlign = align;
  g.fillStyle = col;
  g.textBaseline = "alphabetic";
  let w = g.measureText(s).width;
  if (w > max || (align == "left" && x + w > W - 45)) throw Error(s + " " + w);
  g.fillText(s, x, y);
  return w;
}
function lab(s, x, y, col = muted, size = 28, align = "left") {
  return txt(s, x, y, size, col, "Code", align);
}
function show(t, f, dist = 20) {
  let q = ease(t / 0.55);
  if (q <= 0) return;
  g.save();
  g.globalAlpha *= q;
  g.translate(0, (1 - q) * dist);
  f();
  g.restore();
}
const heads = [
  "The replay missed a change.",
  "The export lost the learning rate.",
  "The patch keeps the applied value.",
  "Both rates now match at step 10.",
];
const expl = [
  "At step 10, hotcb lowered the learning rate. Replay kept the old value.",
  "The recipe saved when to apply the change, but left out the new value.",
  "The exporter now copies the settings that actually took effect.",
  "Both runs switched to 0.003 at step 10. The check passed on both branches.",
];
const tags = ["BEFORE", "CAUSE", "LOCAL PATCH", "AFTER"],
  lengths = [6, 6, 6, 7];
function frame(j, t) {
  const ok = j > 1,
    ac = ok ? mint : red,
    deep = ok ? teal : brick,
    z = ok ? d.after : d.before,
    lr = z.bound.final;
  fill(0, 0, W, H, bg);
  g.lineCap = "round";
  fill(98, 66, 60, 60, ink, 14);
  line(112, 86, 123, 96, mint, 5);
  line(123, 96, 112, 106, mint, 5);
  line(130, 106, 144, 106, mint, 5);
  txt("hotcb", 180, 114, 52, ink, "Title");
  lab("/  RECIPE REPLAY", 356, 109, dull, 30);
  for (let k = 0; k < 4; k++) {
    let x = 1405 + k * 107;
    fill(x, 88, 92, 11, "#d7dcd7", 5);
    let q = k < j ? 1 : k == j ? t / lengths[j] : 0;
    if (q > 0) fill(x, 88, Math.max(10, 92 * q), 11, k >= 2 ? teal : brick, 5);
  }
  show(t + 0.35, () => txt(heads[j], 94, 255, 91, ink, "Title", "left", 1730));
  show(t + 0.18, () => txt(expl[j], 100, 333, 42, dull, "Text", "left", 1735));
  fill(96, 402, 1728, 540, ink, 34);
  lab("0" + (j + 1) + "   /   " + tags[j], 154, 478, ac, 30);
  lab(
    j == 0 || j == 3
      ? "LEARNING RATE    /    20 STEPS"
      : "hotcb.recipe.jsonl    /    selected fields",
    1764,
    478,
    muted,
    28,
    "right",
  );
  line(156, 515, 1764, 515, rule, 2);
  if (j == 0 || j == 3) {
    const u = smooth((t - 0.05) / 3.35),
      xa = 445,
      xb = 1326,
      x = (f) => xa + (xb - xa) * f,
      mid = (z.bound.step - 1) / 19,
      q = x(mid),
      sx = x(u);
    for (let k = 0; k < 20; k++) {
      let a = x(k / 19);
      line(a, 562, a, 848, k === 9 ? muted : "#223747", k === 9 ? 2 : 1);
    }
    lab("01", xa, 899, muted, 26, "center");
    lab("STEP 10", q, 899, white, 26, "center");
    lab("20", xb, 899, muted, 26, "center");
    [z.bound, z.export_replay].forEach((a, i) => {
      let yy = i ? 756 : 583,
        y2 = a.final !== a.initial ? yy + 66 : yy,
        col = i ? ac : blue;
      txt(i ? "Replay" : "Live", 156, yy + 50, 48, white, "Title");
      g.strokeStyle = col;
      g.beginPath();
      g.moveTo(xa, yy);
      g.lineTo(Math.min(sx, q), yy);
      if (sx >= q) {
        g.lineTo(q, y2);
        g.lineTo(sx, y2);
      }
      g.lineWidth = 8;
      g.lineJoin = "round";
      g.stroke();
      let cy = u >= mid ? y2 : yy;
      circ(sx, cy, 20, col + "33");
      circ(sx, cy, 10, col);
      circ(sx, cy, 4, ink);
      txt(
        u >= mid ? a.final : a.initial,
        1758,
        yy + 63,
        87,
        col,
        "Code",
        "right",
      );
      if (i === 1 && t > 3.4)
        show(
          t - 3.4,
          () => {
            let m = ok ? "PASS" : "FAIL";
            fill(151, yy + 68, 129, 46, ok ? "#1a4d44" : "#552f2c", 9);
            lab(m, 215, yy + 101, col, 28, "center");
          },
          4,
        );
    });
    show(
      t - 1.6,
      () => {
        fill(q - 83, 690, 166, 45, "#2b4052", 9);
        lab(ok ? "APPLIED" : "MISSED", q, 722, ac, 26, "center");
      },
      0,
    );
  } else {
    let a = z.recipe;
    const rows = [
      ['"at.step"', String(a.at.step)],
      ['"module"', '"' + a.module + '"'],
      ['"op"', '"' + a.op + '"'],
      ['"params"', ok ? '{ "lr": ' + a.params.lr + " }" : "missing"],
    ];
    line(1010, 570, 1010, 881, rule);
    for (let k = 0; k < 4; k++) {
      let y = 603 + k * 83;
      show(
        t - k * 0.24,
        () => {
          if (k == 3)
            fill(141, y - 55, 813, 77, ok ? "#174840" : "#512f2d", 13);
          lab("0" + (k + 1), 167, y, "#8fa6b6", 26);
          lab(rows[k][0], 252, y, cyan, 41);
          lab(rows[k][1], 560, y, k === 3 ? ac : white, 41);
        },
        14,
      );
    }
    show(t - 0.65, () => {
      lab(ok ? "APPLIED PAYLOAD" : "REPLAY AT STEP 10", 1081, 607, muted, 29);
      txt(
        ok ? "lr = " + lr : z.export_replay.error,
        1078,
        707,
        70,
        ac,
        "Code",
        "left",
        680,
      );
    });
    show(t - 1.7, () => {
      if (ok) {
        txt("The saved recipe includes", 1080, 801, 40, white);
        txt("the new learning rate.", 1080, 858, 40, white);
      } else {
        txt("No value to apply.", 1080, 801, 40, white);
        txt("The rate stays at 0.01.", 1080, 858, 40, white);
      }
    });
  }
  lab("Optimizer stand-in   /   CLI test logs", 100, 1017, dull, 27);
  lab(
    j == 3 ? "master  +  autopilot-spec-v1" : "sidphbot/hotcb",
    1818,
    1017,
    deep,
    27,
    "right",
  );
}
module.exports = {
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
};
