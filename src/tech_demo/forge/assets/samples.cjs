const fs = require("fs"),
  { createCanvas, GlobalFonts } = require("@napi-rs/canvas");
for (const [f, a] of [
  ["space-grotesk/SpaceGrotesk_700Bold", "Title"],
  ["dm-mono/DMMono_400Regular", "Code"],
  ["inter/Inter_400Regular", "Text"],
  ["inter/Inter_700Bold", "Heavy"],
])
  GlobalFonts.registerFromPath("./fonts/" + f + ".ttf", a);
let ideas = require("./ideas.json"),
  c = createCanvas(1280, 720),
  g = c.getContext("2d");
const bg = "#101923",
  muted = "#a9bdcc",
  plain = "#eaf2f8",
  slate = "#253542",
  pale = "#f4f3ed",
  lime = "#7ce8c0",
  bad = "#ff987c",
  linecol = "#3d5161",
  gray = "#5c6e7c";
let a, t, i, x, clock;
let cap = (v) => Math.min(1, Math.max(0, v)),
  ease = (v) => 1 - (1 - cap(v)) ** 4,
  sm = (v) => ((v = cap(v)), v * v * (3 - 2 * v));
function box(x, y, w, h, color, r = 16) {
  g.beginPath();
  g.roundRect(x, y, w, h, r);
  g.fillStyle = color;
  g.fill();
}
function dot(x, y, r, color) {
  g.fillStyle = color;
  g.beginPath();
  g.arc(x, y, r, 0, Math.PI * 2);
  g.fill();
}
function line(x1, y1, x2, y2, w = 3, col = linecol) {
  g.strokeStyle = col;
  g.lineWidth = w;
  g.lineCap = "round";
  g.beginPath();
  g.moveTo(x1, y1);
  g.lineTo(x2, y2);
  g.stroke();
}
function label(
  s,
  x,
  y,
  size,
  color = plain,
  face = "Code",
  align = "center",
  max = 1180,
) {
  s = String(s);
  g.font = size + "px " + face;
  g.textAlign = align;
  g.fillStyle = color;
  g.textBaseline = "middle";
  let w = g.measureText(s).width;
  if (w > max) {
    size *= max / w;
    g.font = size + "px " + face;
    w = g.measureText(s).width;
  }
  if (
    size < 15 ||
    x - (align == "center" ? w / 2 : align == "right" ? w : 0) < -1 ||
    x + (align == "center" ? w / 2 : align == "left" ? w : 0) > 1281
  )
    throw Error([s, x, size, w]);
  g.fillText(s, x, y);
  return w;
}
function big(s, x, y, sz, col = plain, max = 400) {
  return label(s, x, y, sz, col, "Title", "center", max);
}
function code(s, x, y, sz = 23, col = muted, m = 490) {
  return label(s, x, y, sz, col, "Code", "center", m);
}
function pop(d, f, dist = 16) {
  let q = ease((t - d) / 0.66);
  if (q <= 0) return;
  g.save();
  g.globalAlpha *= q;
  g.translate(0, (1 - q) * dist);
  f();
  g.restore();
}
function path(x0, x1, y, start = 0, sec = 1.5, col = a) {
  line(x0, y, x1, y, 3, linecol);
  line(x1 - 10, y - 9, x1, y, 3, muted);
  line(x1 - 10, y + 9, x1, y, 3, muted);
  let u = sm((t - start) / sec),
    x = x0 + (x1 - x0) * u;
  if (u > 0 && u < 1) {
    line(x0, y, x, y, 4, col);
    dot(x, y, 19, col + "2a");
    dot(x, y, 8, col);
  }
}
function tick(x, y, col = lime) {
  dot(x, y, 21, col);
  line(x - 9, y, x - 2, y + 7, 4, bg);
  line(x - 2, y + 7, x + 10, y - 7, 4, bg);
}
function tile(x, y, w, top, main, bottom, col = a) {
  box(x - w / 2, y - 108, w, 216, slate, 20);
  code(top, x, y - 66, 21, muted, w - 40);
  big(main, x, y + 1, 51, col, w - 34);
  code(bottom, x, y + 68, 21, plain, w - 38);
}
function tag(s, x, y, w, col = a) {
  box(x - w / 2, y - 23, w, 46, col, 10);
  code(s, x, y + 1, 21, bg, w - 24);
}
function mail(x, y, col) {
  box(x - 56, y - 37, 112, 74, col, 11);
  line(x - 48, y - 29, x, y + 6, 5, bg);
  line(x, y + 6, x + 48, y - 29, 5, bg);
}
function ring(x, y, r, u, col) {
  g.beginPath();
  g.arc(x, y, r, -Math.PI / 2, Math.PI * (u * 2 - 0.5));
  g.strokeStyle = col;
  g.lineWidth = 12;
  g.stroke();
}
const scenes = {
  resend() {
    const n = i === 0 ? 1 : 2;
    for (let j = 0; j < n; j++)
      pop(j === 1 ? 0.26 : -1, () => {
        let y = 350 + j * 116;
        box(117, y - 45, 441, 90, slate);
        label(j ? "RETRY" : "SEND", 149, y, 22, j ? a : plain, "Code", "left");
        label("receipt/481", 515, y, 26, a, "Code", "right");
        path(574, 811, y, 0.4 + j * 0.25, 1.25);
      });
    code("Idempotency-Key", 336, 262, 23);
    code("SENT MAIL", 1003, 262, 23);
    box(836, 296, 331, 225, "#1c2b38");
    mail(1001, 381, a);
    big("1 receipt", 1002, 469, 38, plain);
    if (i === 0) {
      pop(1.7, () => tag("Response lost", 337, 463, 320, bad));
    } else if (i === 1) {
      pop(1.8, () => code("same request body", 339, 540, 21, lime));
    } else {
      pop(0.25, () => tick(1064, 346));
      pop(0.64, () => code("same email ID", 697, 411, 21, lime, 210));
    }
  },
  knock() {
    let n = i === 0 ? Math.min(5, 1 + Math.floor(t / 0.69)) : 5;
    code("THREAD  42", 320, 260, 22);
    code("TO  /  LEE", 967, 260, 22);
    for (let j = 0; j < n; j++) {
      let q = i === 0 ? ease((t - j * 0.69 + 0.17) / 0.5) : 1,
        u = i == 2 ? sm((t - 0.1 - j * 0.17) / 1.15) : 0;
      let y = (315 + j * 51) * (1 - u) + 404 * u,
        x = 318 + (1 - q) * 65 + u * 635;
      g.save();
      g.globalAlpha = q * (1 - u);
      box(x - 190, y - 21, 380, 43, slate, 9);
      dot(x - 157, y, 13, [a, lime, "#c7abff", bad, "#a2dbff"][j]);
      label(
        [
          "New draft?",
          "Page 2 looks good",
          "One more note",
          "Fixed the typo",
          "Ready to go",
        ][j],
        x - 128,
        y,
        22,
        plain,
        "Text",
        "left",
      );
      g.restore();
    }
    if (i < 2) {
      ring(953, 406, 88, 1, linecol);
      ring(
        953,
        406,
        88,
        i == 1 ? 0.2 + 0.8 * cap(t / 4.7) : 0.2 * cap(t / 3.5),
        a,
      );
      big(
        i === 0 ? n + "/5" : Math.min(5, 1 + Math.floor(t / 1.16)) + " min",
        953,
        406,
        41,
        a,
      );
      path(548, 784, 406, 0.2, 2);
      if (i == 1) code("time compressed", 952, 540, 20);
    } else {
      pop(1.35, () => {
        big("5 comments", 363, 392, 49, a);
        code("1 thread", 363, 452, 23);
        path(548, 755, 411, 1, 1);
      });
      box(806, 300, 314, 223, slate);
      mail(963, 382, a);
      big("1 summary", 962, 466, 37);
      pop(1.78, () => tick(1023, 354));
    }
  },
  trigger() {
    let ok = i == 2,
      wait = i == 1;
    tile(
      285,
      406,
      329,
      "RUN  72",
      "Refund",
      i === 0 ? "proposed" : wait ? "waiting" : "resumed",
      ok ? lime : a,
    );
    if (ok) {
      g.save();
      g.translate(1208, 0);
      g.scale(-1, 1);
      path(470, 738, 407, 0.45, 1.45);
      g.restore();
    } else path(470, 738, 407, 0.45, 1.45);
    if (i === 0) {
      tile(950, 406, 370, "WAITPOINT", "Token", "wait.createToken");
      pop(1.95, () => code("created", 604, 457, 22, lime));
    } else if (wait) {
      box(759, 298, 388, 216, slate);
      code("REVIEWER", 953, 344);
      tag("Approve", 873, 432, 164, lime);
      tag("Decline", 1044, 432, 136, bad);
      let v = sm((t - 2.2) / 2.2);
      dot(1000 - 95 * v, 502 - 54 * v, 12, plain);
      pop(4.28, () => tick(910, 420));
      code("wait.forToken", 605, 467, 22, a);
    } else {
      tile(950, 406, 385, "DECISION", "Approved", "approved = true", lime);
      pop(0.29, () => tick(1102, 338));
      code("result.output", 599, 457, 22, lime);
    }
  },
  inngest() {
    let ok = i === 2 && t > 1.8;
    code("STEP  01", 316, 269);
    code("STEP  02", 962, 269);
    tile(
      316,
      411,
      396,
      "RENDER REPORT",
      i ? "Saved" : "Ready",
      "1 render",
      lime,
    );
    tick(471, 341);
    path(538, 740, 410, 0.4, 1.28);
    tile(
      962,
      411,
      395,
      "SEND EMAIL",
      ok ? "Sent" : i === 1 ? "Retry" : i === 0 ? "Timeout" : "Sending",
      ok ? "2 attempts" : "1 attempt",
      ok ? lime : i == 0 ? bad : a,
    );
    if (i == 1) pop(0.7, () => tag("reuse", 640, 470, 128));
    if (ok) pop(1.8, () => tick(1115, 339));
  },
  firecrawl() {
    let showPage = i >= 1 && clock > 5.6;
    tile(332, 392, 439, "API REQUEST", "200", "success = true", lime);
    path(579, 703, 392, 0.2, 1.3);
    tile(
      951,
      392,
      442,
      "TARGET PAGE",
      showPage ? "404" : "? ",
      showPage ? "page missing" : "inspect metadata",
      showPage ? bad : muted,
    );
    if (i == 2) {
      tag("Do not index", 635, 537, 247, bad);
      code("data.metadata.statusCode", 948, 536, 21, plain, 332);
    } else if (i == 1)
      pop(0.7, () => code("data.metadata.statusCode", 948, 537, 21, plain));
  },
  hookdeck() {
    let ok = i == 2 || (i === 1 && t >= 3.65);
    code("EVENT   /   order.created", 644, 269);
    line(242, 390, 1042, 390, 5, linecol);
    [
      [238, bad, "503", "Failed"],
      [
        642,
        i ? (ok ? lime : a) : linecol,
        i ? (ok ? "200" : "Retry") : "...",
        "Manual",
      ],
      [1042, ok ? linecol : a, "Auto", ok ? "Canceled" : "Scheduled"],
    ].forEach(([x, col, v, s], j) => {
      dot(x, 390, 74, col);
      big(v, x, 390, 39, col === linecol ? muted : bg, 125);
      code(s, x, 509, 24, plain);
      if (j === 2 && ok) {
        line(x - 53, 443, x + 53, 337, 6, bad);
      }
    });
    if (i === 1) path(326, 553, 390, 1.5, 2.1);
    if (ok) pop(i == 2 ? 0 : 3.72, () => tick(710, 343));
  },
  dub() {
    box(245, 266, 283, 248, slate, 30);
    box(753, 266, 283, 248, slate, 30);
    for (let k = 0; k < 2; k++) {
      let x = 386 + 508 * k;
      box(x - 38, 279, 76, 8, linecol, 4);
      code(k ? "Android" : "iOS", x, 329, 25, plain);
      pop(k * 0.62 - 0.15, () => {
        tag(
          i < 2 ? "go.example/app" : k ? "Google Play" : "App Store",
          x,
          403,
          246,
          i === 2 ? lime : a,
        );
        if (i === 1)
          code(k ? "Play Store URL" : "App Store URL", x, 468, 20, plain);
        if (i === 2) tick(x, 470);
      });
    }
    if (i === 0) {
      code("same", 640, 374, 24, a);
      code("link", 640, 410, 24, a);
    } else {
      line(639, 317, 639, 471, 2, linecol);
      dot(639, 317 + 154 * sm(t / 2), 8, a);
    }
  },
  mintlify() {
    box(119, 276, 456, 246, slate);
    code("openapi.yaml", 347, 318, 24, muted);
    label("paths", 157, 378, 25, plain, "Code", "left");
    if (i)
      pop(0.3, () => {
        label("/orders/{id}", 183, 430, 31, a, "Code", "left");
        label("get", 210, 481, 25, lime, "Code", "left");
      });
    else {
      tag("+ GET /orders/{id}", 348, 445, 374, a);
    }
    path(597, 701, 398, 0.55, 1.4);
    box(722, 276, 445, 246, "#ebf1ef");
    label("API reference", 758, 325, 31, bg, "Heavy", "left");
    line(757, 352, 1131, 352, 2, "#c6d1d1");
    if (i === 2)
      pop(0.03, () => {
        label("GET /orders/{id}", 758, 403, 28, teal, "Code", "left");
        tag("Try it", 840, 468, 159, lime);
        label("Example", 1019, 468, 22, bg, "Code", "left");
      });
    else {
      for (let j = 0; j < 3; j++)
        box(760, 384 + j * 38, [250, 331, 142][j], 14, "#bbcaca", 6);
    }
  },
  browserbase() {
    let p = i === 0 ? 0 : 1;
    box(158, 253, 966, 293, slate, 21);
    for (let n = 0; n < 2; n++) {
      box(179 + 242 * n, 271, 232, 55, n === p ? a : linecol, 9);
      code(
        n ? "02  Form" : "01  Home",
        295 + n * 242,
        299,
        23,
        n === p ? bg : plain,
      );
    }
    if (!p) {
      big("Welcome back", 643, 405, 48);
      tick(854, 404);
    } else {
      label("Work email", 239, 398, 27, plain, "Heavy", "left");
      box(427, 364, 366, 68, plain, 10);
      tag("Continue", 950, 397, 221, a);
      if (i === 2)
        pop(0.05, () =>
          label("This field is required", 429, 469, 23, bad, "Code", "left"),
        );
      else {
        let u = sm(t / 3.6);
        dot(600 + 408 * u, 460 - 54 * u, 11, plain);
      }
    }
    let u = i == 0 ? sm(t / 5) : 0.9 * sm((clock - 5) / 5);
    line(215, 512, 1060, 512, 6, linecol);
    line(215, 512, 215 + 845 * u, 512, 6, a);
    dot(215 + 845 * u, 512, 10, a);
  },
  checkly() {
    let u = cap((clock - 5) / 5);
    tile(287, 405, 313, "FIRST CHECK", "503", "unavailable", bad);
    ring(640, 404, 76, 1, linecol);
    if (u > 0) ring(640, 404, 76, u, a);
    big(
      i == 1 ? Math.ceil(5 - t) + " s" : i === 2 ? "0 s" : "5 s",
      640,
      405,
      45,
      a,
    );
    tile(
      991,
      405,
      313,
      "ONE RETRY",
      i === 2 ? "200" : "... ",
      i === 2 ? "passed" : "pending",
      i === 2 ? lime : muted,
    );
    if (i == 2) pop(0.07, () => tick(1106, 331));
  },
};
const teal = "#076758";
function frame(idea, seconds) {
  clock = seconds;
  x = idea;
  i = Math.floor(clock / 5);
  t = clock - i * 5;
  a = x.color;
  let [h, s] = x.beats[i];
  box(0, 0, 1280, 720, pale, 0);
  label(x.name, 63, 59, 39, bg, "Title", "left");
  label(x.feature.toUpperCase(), 1216, 61, 23, gray, "Code", "right");
  pop(-0.26, () => label(h, 60, 143, 58, bg, "Title", "left", 1160));
  box(56, 205, 1168, 376, bg, 28);
  for (let k = 0; k < 3; k++) {
    let x0 = 80 + k * 377;
    box(x0, 222, 364, 5, slate, 3);
    let u = cap((seconds - 5 * k) / 5);
    if (u > 0) box(x0, 222, 364 * u, 5, a, 3);
  }
  scenes[x.id]();
  pop(-0.24, () => label(s, 62, 626, 32, bg, "Text", "left", 1160));
  label(
    "DEMOFORGE    /    INDEPENDENT CONCEPT",
    64,
    684,
    18,
    gray,
    "Code",
    "left",
  );
  label(
    "ILLUSTRATION    /    SAMPLE DATA",
    1216,
    684,
    18,
    gray,
    "Code",
    "right",
  );
}
let key = process.argv[2];
if (key) {
  let z = ideas.find((t) => t.id === key);
  for (let f = 0; f < 300; f++) {
    frame(z, f / 20);
    let b = c.data(),
      o = 0;
    while (o < b.length) o += fs.writeSync(1, b, o, b.length - o);
  }
} else {
  for (let z of ideas)
    for (let f of [4, 9, 14]) {
      frame(z, f);
      fs.writeFileSync("../work/" + z.id + f + ".png", c.toBuffer("image/png"));
    }
}
