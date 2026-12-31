// An evidence-driven camera. All app pixels come from the browser or the new MP4.
const fs = require("fs"),
  { createCanvas, GlobalFonts, loadImage } = require("@napi-rs/canvas");
for (let [name, alias] of [
  ["SpaceGrotesk_700Bold", "Title"],
  ["DMMono_400Regular", "Code"],
  ["Inter_400Regular", "Text"],
  ["Inter_700Bold", "Bold"],
])
  if (!GlobalFonts.registerFromPath(name + ".ttf", alias))
    throw Error("Missing font " + alias);
const { e, shots, seconds } = require("./plan.json"),
  W = 1920,
  H = 1080,
  F = 24,
  c = createCanvas(W, H),
  g = c.getContext("2d"),
  web = e.kind === "web",
  ink = "#0e1828",
  paper = "#f5f4ec",
  accent = web ? "#c5b7ff" : "#69e7c1",
  blue = web ? "#5b43da" : "#006958",
  pale = web ? "#e1ddfa" : "#d2eee6",
  mute = "#596675",
  screens = {},
  clip = {},
  cl = (x) => Math.min(1, Math.max(0, x)),
  ease = (x) => 1 - Math.pow(1 - cl(x), 3),
  smooth = (x) => cl(x) * cl(x) * (3 - 2 * cl(x)),
  mix = (a, b, u) => a + (b - a) * u,
  pad = (n) => String(n).padStart(2, "0"),
  clock = (t) => pad(Math.floor(t / 60)) + ":" + pad(Math.floor(t % 60));
function rect(x, y, w, h, r, color, border, weight = 2) {
  g.beginPath();
  g.roundRect(x, y, w, h, r);
  if (color) {
    g.fillStyle = color;
    g.fill();
  }
  if (border) {
    g.strokeStyle = border;
    g.lineWidth = weight;
    g.stroke();
  }
}
function txt(
  s,
  x,
  y,
  size,
  color = ink,
  f = "Title",
  w = 1800,
  align = "left",
) {
  g.font = size + "px " + f;
  g.fillStyle = color;
  g.textAlign = align;
  g.textBaseline = "alphabetic";
  g.fillText(String(s), x, y, w);
}
function wrap(s, x, y, size, color, width, lines = 3, f = "Title") {
  let a = [],
    l = "";
  g.font = size + "px " + f;
  for (let word of s.split(" ")) {
    let next = (l + " " + word).trim();
    if (l && g.measureText(next).width > width && a.length < lines - 1) {
      a.push(l);
      l = word;
    } else l = next;
  }
  if (l) a.push(l);
  a.forEach((v, i) => txt(v, x, y + i * size * 1.08, size, color, f, width));
  return y + a.length * size * 1.08;
}
function dot(x, y, r, color) {
  g.beginPath();
  g.arc(x, y, r, 0, Math.PI * 2);
  g.fillStyle = color;
  g.fill();
}
function mark(x, y, size, fill) {
  for (let j = 0; j < 3; j++)
    rect(
      x + j * size * 0.29,
      y + size * [0.32, 0, 0.2][j],
      size * 0.195,
      size * [0.5, 0.9, 0.42][j],
      size * 0.1,
      fill,
    );
}
function pointer(x, y, p) {
  if (p > 0 && p < 1) {
    g.save();
    g.globalAlpha = 1 - p;
    dot(x, y, 18 + p * 68, blue);
    g.restore();
  }
  g.save();
  g.translate(x, y);
  g.rotate(-0.16);
  g.scale(1.2, 1.2);
  g.beginPath();
  [
    [0, 0],
    [2, 34],
    [11, 26],
    [18, 40],
    [25, 37],
    [18, 23],
    [30, 22],
  ].forEach(([a, b]) => g.lineTo(a, b));
  g.closePath();
  g.strokeStyle = "white";
  g.lineWidth = 5;
  g.lineJoin = "round";
  g.stroke();
  g.fillStyle = ink;
  g.fill();
  g.restore();
}
function badge(s, x, y, w, dark) {
  rect(x, y, w, 54, 27, dark ? "#27394b" : pale);
  txt(s, x + w / 2, y + 36, 23, dark ? accent : blue, "Code", w - 42, "center");
}
function top(i, dark, t) {
  const fg = dark ? paper : ink,
    sub = dark ? "#aec0cd" : mute,
    main = dark ? accent : blue;
  rect(0, 0, W, H, 0, dark ? ink : paper);
  mark(76, 51, 60, main);
  txt(e.name, 145, 98, 51, fg, "Title", 560);
  txt(
    web ? "APP WALKTHROUGH" : "OFFLINE WORKFLOW",
    1846,
    93,
    26,
    sub,
    "Code",
    510,
    "right",
  );
  for (let j = 0; j < shots.length; j++) {
    const sx = 76 + (1770 * shots[j].start) / seconds,
      sw = (1770 * (shots[j].end - shots[j].start)) / seconds - 8;
    rect(sx, 1016, sw, 7, 3, dark ? "#354454" : "#dadbd6");
    const v = cl((t - shots[j].start) / (shots[j].end - shots[j].start));
    if (v > 0.01) rect(sx, 1016, sw * v, 7, 3, main);
  }
}
function copy(i, u, dark, kicker, main, desc, foot) {
  const h = dark ? paper : ink,
    ac = dark ? accent : blue,
    sub = dark ? "#bbccda" : mute;
  g.save();
  g.translate(0, 28 * (1 - ease(u * 5)));
  g.globalAlpha = 0.35 + 0.65 * ease(u * 7);
  txt(
    pad(i + 1) + "  /  " + kicker.toUpperCase(),
    76,
    312,
    27,
    ac,
    "Code",
    485,
  );
  let y = wrap(main, 72, 448, 91, h, 510);
  if (desc) wrap(desc, 78, Math.max(y + 5, 590), 36, sub, 490, 3, "Text");
  if (foot)
    badge(
      foot,
      76,
      834,
      Math.min(513, Math.max(200, foot.length * 15 + 54)),
      dark,
    );
  g.restore();
}
const bx = 623,
  by = 170,
  bw = 1225,
  bh = 779;
function windowFrame(label, dark, x = bx, y = by, w = bw, h = bh) {
  rect(x + 7, y + 16, w, h, 26, dark ? "#060e1a" : "#d9dbd8");
  rect(
    x,
    y,
    w,
    h,
    26,
    dark ? "#263548" : "#fff",
    dark ? "#46556b" : "#cdd1ce",
    2,
  );
  for (let j = 0; j < 3; j++)
    dot(
      x + 37 + j * 24,
      y + 31,
      7,
      j === 0 ? (dark ? accent : blue) : dark ? "#738298" : "#c5cbd0",
    );
  txt(
    label,
    x + w / 2,
    y + 40,
    23,
    dark ? paper : mute,
    "Code",
    w - 260,
    "center",
  );
}
function viewport(tag, label, dark, area, highlight, mouse) {
  windowFrame(label, dark);
  const [x, y, w] = area,
    dx = bx + 9,
    dy = by + 62,
    dw = bw - 18,
    dh = bh - 71,
    k = dw / w,
    ax = (a) => dx + (a - x) * k,
    ay = (b) => dy + (b - y) * k;
  g.save();
  rect(dx, dy, dw, dh, 17, "#fafafe");
  g.clip();
  g.drawImage(screens[tag], ax(0), ay(0), 1344 * k, 850 * k);
  if (highlight) {
    let [a, b, c, d] = highlight;
    rect(
      ax(a) - 6,
      ay(b) - 6,
      c * k + 12,
      d * k + 12,
      14,
      "rgba(103,69,240,0.055)",
      blue,
      4,
    );
  }
  if (mouse) pointer(ax(mouse[0]), ay(mouse[1]), mouse[2]);
  g.restore();
}
function box(b) {
  return [b.x, b.y, b.width, b.height];
}
function focus(a, w) {
  return [
    Math.max(0, Math.min(1344 - w, a[0] + a[2] * 0.42 - w / 2)),
    Math.max(0, Math.min(850 - w * 0.587, a[1] + a[3] * 0.5 - w * 0.293)),
    w,
  ];
}
function blend(a, b, t) {
  return a.map((v, i) => mix(v, b[i], t));
}
function target(b, u) {
  return [
    b[0] + b[2] * 0.65 + 165 * (1 - ease(u)),
    b[1] + b[3] * 0.65 + 132 * (1 - ease(u)),
    (u - 1) * 2,
  ];
}
function app(s, i, u, dark) {
  const before = e.before.items.length,
    after = e.after.items.length,
    field = e.field.box,
    unit = e.field.label,
    low = unit.toLowerCase(),
    old = e.field.value,
    nums = e.totals.length > 0,
    base = [0, 24, 1344],
    example = e.example,
    tally = (n) => n + " " + (n == 1 ? e.noun.slice(0, -1) : e.noun),
    cap = (v) => (nums ? v + " " + low : unit + " · " + v);
  switch (s.id) {
    case "open": {
      copy(
        i,
        u,
        dark,
        "The challenge",
        nums ? "Only " + e.new + " " + low + "?" : "What stays?",
        nums
          ? cap(e.totals[0]) + " of " + e.noun + ". Which ones fit?"
          : tally(before) + ". One smaller limit.",
        example,
      );
      viewport(
        "before",
        example,
        dark,
        blend(base, [35, 188, 1098], smooth(u)),
        null,
        null,
      );
      break;
    }
    case "choose": {
      copy(
        i,
        u,
        dark,
        "Explore",
        example,
        e.detail,
        e.cards ? e.cards + " examples" : "Local app",
      );
      if (!e.cardBox) {
        viewport("pick", e.name, dark, base);
        break;
      }
      const b = box(e.cardBox);
      if (u < 0.19) viewport("gallery", e.name, dark, base);
      else if (u < 0.85)
        viewport(
          "pick",
          e.name,
          dark,
          blend(focus(b, 1200), focus(b, 660), ease((u - 0.19) * 2.1)),
          u > 0.4 ? b : null,
          target(b, (u - 0.32) * 3.1),
        );
      else viewport("before", example, dark, base);
      break;
    }
    case "baseline": {
      copy(
        i,
        u,
        dark,
        "Starting point",
        cap(old),
        tally(before) +
          (nums ? " with a total of " + cap(e.totals[0]) : " in the list") +
          ".",
        unit + "  /  " + old,
      );
      viewport(
        "before",
        example,
        dark,
        blend(base, [43, 222, 1070], smooth(u)),
        u < 0.52 ? field : null,
      );
      break;
    }
    case "change": {
      const on = u > 0.39;
      copy(
        i,
        u,
        dark,
        "Adjust " + unit,
        old + " → " + e.new,
        tally(on ? after : before) +
          (nums ? " · " + cap(e.totals[on ? 1 : 0]) : " in the list"),
        on ? "Updated" : "Original",
      );
      viewport(
        on ? "after" : u > 0.29 ? "selected" : "before",
        example,
        dark,
        blend(
          blend([43, 222, 1070], focus(field, 624), smooth(u * 3.1)),
          [51, 243, 951],
          smooth((u - 0.39) * 2.3),
        ),
        u < 0.65 ? field : null,
        u < 0.68 ? target(field, u * 3.6) : null,
      );
      break;
    }
    case "reveal": {
      const b = box(e.action);
      copy(
        i,
        u,
        dark,
        e.inside + " view",
        e.graph ? "Code and canvas" : "In the source",
        "The same value appears in the program.",
        e.source_edit.line,
      );
      viewport(
        u > 0.29 ? "inside" : "after",
        u > 0.29 ? e.inside : example,
        dark,
        blend([43, 100, 1240], [44, 157, 1206], smooth(u)),
        u < 0.29 ? b : null,
        u < 0.29 ? target(b, u * 5.2) : null,
      );
      break;
    }
    case "code": {
      const on = u > 0.53,
        code = e.source_edit.line;
      copy(
        i,
        u,
        dark,
        "Edit the source",
        e.new + " → " + old,
        "Change the number directly in the editor.",
        on ? code.replace(/\d+$/, String(old)) : code,
      );
      viewport(
        on ? "edited" : u > 0.24 ? "edit" : "inside",
        e.inside,
        dark,
        blend(
          [44, 157, 1206],
          focus(box(e.source_edit.box), 679),
          ease(u * 2.7),
        ),
        u > 0.25 && e.source_edit.style
          ? [
              e.source_edit.box.x,
              e.source_edit.box.y +
                e.source_edit.style[0] +
                e.source_edit.row * e.source_edit.style[1],
              Math.min(e.source_edit.box.width - 14, 280),
              e.source_edit.style[1],
            ]
          : null,
      );
      break;
    }
    case "return": {
      copy(
        i,
        u,
        dark,
        "Back in the app",
        tally(before) + " back",
        nums
          ? "The total is back to " + cap(e.totals[0]) + "."
          : "The original list is restored.",
        unit + "  /  " + old,
      );
      viewport(
        "restored",
        example,
        dark,
        blend([43, 222, 1070], base, smooth(u)),
        u > 0.67 ? field : null,
      );
    }
  }
}
function timecode(t) {
  return clock(t) + "." + pad(Math.floor(t * 100) % 100);
}
function cmd(i, u, dark) {
  const words = e.command.slice(0, -2),
    lines = [
      words.slice(0, 2).join(" ") + " \\",
      words.slice(2, 4).join(" ") + " \\",
      words.slice(4).join(" "),
    ],
    total = lines.join("").length;
  txt("Run one example", 76, 265, 90, ink, "Title");
  windowFrame("Local terminal", false, 76, 333, 1768, 561);
  rect(86, 395, 1748, 489, 18, ink);
  let count = Math.floor(total * cl(u / 0.68));
  txt("$", 146, 517, 56, accent, "Code");
  for (let j = 0; j < lines.length; j++) {
    const x = j === 0 ? 215 : 278,
      l = lines[j],
      s = l.slice(0, Math.max(0, count));
    txt(s, x, 517 + j * 96, 59, j === 0 ? paper : accent, "Code", 1480);
    if (count >= 0 && count < l.length)
      rect(x + g.measureText(s).width + 8, 461 + j * 96, 25, 66, 2, paper);
    count -= l.length;
  }
  if (u > 0.74) {
    txt("✓", 150, 825, 40, accent, "Bold");
    txt("Exit 0    /    " + e.file, 213, 826, 38, paper, "Code", 1460);
  }
  txt("Documented command     /     Run locally", 77, 968, 25, mute, "Code");
}
function signal(x, y, w, h, t) {
  const n = e.wave.length;
  for (let i = 0; i < n; i++) {
    const a = 3 + h * e.wave[i];
    rect(
      x + (i * w) / n,
      y - a / 2,
      (w / n) * 0.58,
      a,
      2,
      i / n < t / e.meta.seconds ? accent : "#50667a",
    );
  }
}
function player(t, dark, full = false) {
  const w = full ? 1380 : 1208,
    h = (w * 9) / 16,
    x = full ? (W - w) * 0.5 : 640,
    y = full ? 164 : 238,
    id = Math.min(e.frames, Math.max(1, 1 + Math.floor(t * 8)));
  rect(x - 8, y - 8, w + 16, h + 25, 20, dark ? "#263647" : "#d8dfdf");
  g.save();
  rect(x, y, w, h, 14, paper);
  g.clip();
  g.drawImage(clip[id], x, y, w, h);
  g.restore();
  rect(
    x + 10,
    y + h + 3,
    ((w - 20) * t) / e.meta.seconds,
    7,
    3,
    dark ? accent : blue,
  );
  txt(e.file, x, y - 29, 23, dark ? paper : ink, "Code", w - 400);
  txt(
    timecode(t) + "   /   " + clock(e.meta.seconds),
    x + w,
    y - 29,
    23,
    dark ? accent : blue,
    "Code",
    380,
    "right",
  );
}
function media(s, i, u, dark, t) {
  let m = e.meta;
  switch (s.id) {
    case "open":
      copy(
        i,
        u,
        dark,
        "The export",
        "One command.",
        "A narrated demo with synced captions.",
        m.width + " × " + m.height + "    /    " + m.seconds + "s",
      );
      player(e.frames / 8 - t - 0.1 > 0 ? t : 0, dark);
      break;
    case "command":
      cmd(i, u, dark);
      break;
    case "narrate": {
      const n = e.cues.length,
        first = e.cues[0];
      copy(
        i,
        u,
        dark,
        "Narration",
        n + " captions",
        "Recorded audio from the exported file.",
        e.voice,
      );
      windowFrame(e.file, true);
      const l = 675,
        r = 1795;
      signal(l, 338, r - l, 122, u * m.seconds);
      e.cues.slice(0, 4).forEach(([a, b, line], j) => {
        const y = 431 + j * 116,
          active = j === 0;
        rect(l, y, r - l, 106, 13, active ? accent : "#324458");
        txt(clock(a), l + 23, y + 65, 31, active ? ink : paper, "Code");
        wrap(line, l + 155, y + 44, 27, active ? ink : paper, 920, 2, "Text");
      });
      break;
    }
    case "listen": {
      const z = Math.min(s.excerpt[1], s.excerpt[0] + Math.max(0, t - 0.18));
      player(z, dark, true);
      txt("ORIGINAL AUDIO", 77, 974, 22, accent, "Code");
      signal(315, 966, 1285, 50, z);
      txt(m.audio.toUpperCase(), 1845, 974, 24, paper, "Code", 200, "right");
      break;
    }
    case "verify":
      copy(
        i,
        u,
        dark,
        "Playback check",
        m.frames + " frames",
        m.width + " × " + m.height + " pixels. " + m.seconds + " seconds.",
        m.audio.toUpperCase() + "  /  H.264  /  CC",
      );
      player(Math.max(0, e.frames / 8 - (s.end - s.start) + t - 0.06), dark);
      break;
    case "files":
      copy(
        i,
        u,
        dark,
        "Output folder",
        e.files.length + " files",
        "Ready to review, caption and share.",
        e.example + "  /  Exit 0",
      );
      windowFrame("Exported files", dark);
      e.files.forEach(({ name, size }, j) => {
        const y = 263 + j * 132,
          active = j === 0;
        g.save();
        g.globalAlpha = ease(u * 3.5 - j * 0.29);
        g.translate(30 * (1 - g.globalAlpha), 0);
        rect(662, y, 1147, 118, 16, active ? accent : "#334557");
        rect(684, y + 18, 125, 82, 12, ink);
        txt(
          name.split(".").pop().toUpperCase(),
          746,
          y + 70,
          32,
          accent,
          "Code",
          107,
          "center",
        );
        txt(name, 844, y + 73, 41, active ? ink : paper, "Title", 674);
        txt(
          (size / 1024).toFixed(1) + " KB",
          1772,
          y + 70,
          28,
          active ? ink : paper,
          "Code",
          224,
          "right",
        );
        g.restore();
      });
  }
}
function draw(t) {
  let i = shots.findIndex((s) => t < s.end);
  if (i < 0) i = shots.length - 1;
  const s = shots[i],
    local = t - s.start,
    u = local / (s.end - s.start),
    dark = ["open", "reveal", "code", "narrate", "listen", "files"].includes(
      s.id,
    );
  top(i, dark, t);
  if (web) app(s, i, u, dark);
  else media(s, i, u, dark, local);
}
async function run() {
  if (web)
    for (let file of Object.keys(e.screens))
      screens[file.split(".")[0]] = await loadImage("./" + file);
  else
    for (let j = 1; j <= e.frames; j++)
      clip[j] = await loadImage("./clip" + String(j).padStart(3, "0") + ".jpg");
  if (process.argv[2] === "--preview") {
    const sheet = createCanvas(960, 270 * Math.ceil(shots.length / 2)),
      out = sheet.getContext("2d");
    shots.forEach((s, i) => {
      draw(mix(s.start, s.end, 0.72));
      out.drawImage(c, (i % 2) * 480, Math.floor(i / 2) * 270, 480, 270);
    });
    fs.writeFileSync("sheet.png", sheet.toBuffer("image/png"));
    return;
  }
  for (let j = 0; j < seconds * F; j++) {
    draw(j / F);
    const b = c.data();
    for (let o = 0; o < b.length;) o += fs.writeSync(1, b, o, b.length - o);
  }
}
run().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});
