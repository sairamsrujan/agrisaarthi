// Builds docs/AgriSaarthi_Viva_Slides.pptx: the Stage-2 viva deck (about 18 slides, 20 minutes).
// Every number is read from reports/, like build_report.js, so run it again after training:
//   cd tools/report && npm install && node build_slides.js
// Screenshots of the app are in docs/slides_assets/ (taken from the running app at phone size, with test photos).
const fs = require("fs");
const path = require("path");
const { execSync } = require("child_process");
const pptxgen = require("pptxgenjs");

const ROOT = path.resolve(__dirname, "../..");
const R = (p) => path.join(ROOT, p);
const json = (p) => JSON.parse(fs.readFileSync(R(p), "utf8"));
const pct = (x, d = 1) => `${(x * 100).toFixed(d)}%`;
const num = (x) => x.toLocaleString("en-IN");

// The charts are pictures drawn by slide_charts.py, so they look the same in every slide program.
execSync(`"${R(".venv/bin/python")}" tools/report/slide_charts.py`, { cwd: R(""), stdio: "inherit" });
const M = json("reports/convnext_tiny/metrics.json");
const S = M.sets;
const NS = M.not_supported;
const D = json("reports/dataset_summary.json");
const RAG = json("reports/retrieval_metrics.json");
const QA = json("reports/qa_metrics.json");
const OFF = json("reports/offline_metrics.json");

const logLines = (file) => fs.readFileSync(R(file), "utf8").split("\n");
const EPOCH = /^epoch (\d+)\/\d+ loss=([\d.]+) lab=([\d.]+) field=([\d.]+) other=([\d.]+) accuracy=[\d.]+ score=([\d.]+) minutes=([\d.]+)/;
const run = logLines("reports/training_convnext_tiny.log").map((l) => l.match(EPOCH)).filter(Boolean);
const hours = run.reduce((a, m) => a + Number(m[7]), 0) / 60;
const pilot = {};
let current = null;
for (const line of logLines("reports/pilot.log")) {
  const start = line.match(/^pilot_(\w+):/);
  if (start) current = start[1];
  const m = line.match(EPOCH);
  if (m && current) {
    const before = pilot[current] || { total: 0 };
    pilot[current] = { epoch: m[1], lab: +m[3], field: +m[4], other: +m[5], score: +m[6], total: before.total + +m[7] };
    pilot[current].minutes = pilot[current].total / Number(m[1]); // average minutes per epoch
  }
}

// ---------------------------------------------------------------- look
const C = { dark: "1F4D2E", green: "2F6B3A", leaf: "7FA35B", amber: "C77D02", red: "A63D2A", ink: "1B2A1F",
  muted: "5F6F62", tint: "EEF3EC", line: "D5DFD2", white: "FFFFFF", pale: "D9E6D3" };
const THEME = { name: "AgriSaarthi", headFontFace: "Cambria", bodyFontFace: "Calibri", colors: {
  dk1: C.ink, lt1: C.white, dk2: C.dark, lt2: C.tint, accent1: C.green, accent2: C.amber, accent3: C.leaf,
  accent4: C.red, accent5: "5E7B8C", accent6: "9DB89A", hlink: C.green, folHlink: "5E7B8C" } };
const HEAD = "Cambria";
const BODY = "Calibri";

const pres = new pptxgen();
pres.layout = "LAYOUT_16x9"; // 10 x 5.625 inches
pres.title = "AgriSaarthi: Project Stage-II viva";
pres.author = "AgriSaarthi project team";
pres.theme = { headFontFace: HEAD, bodyFontFace: BODY };

pres.defineSlideMaster({
  title: "Title", background: { color: C.dark },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 1.05, w: 8.8, h: 1.0, fontFace: HEAD, fontSize: 48,
      bold: true, color: C.white, align: "left", valign: "bottom", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.6, y: 2.15, w: 8.8, h: 0.9, fontFace: BODY, fontSize: 20,
      color: C.pale, valign: "top", margin: 0 }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "Content", background: { color: C.white },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.5, y: 0.28, w: 9.0, h: 0.72, fontFace: HEAD, fontSize: 30,
      bold: true, color: C.dark, align: "left", valign: "middle", margin: 0 }, text: "" } },
    { text: { text: "AgriSaarthi · Project Stage-II · CVR College of Engineering",
      options: { x: 0.5, y: 5.22, w: 6.5, h: 0.25, fontFace: BODY, fontSize: 10, color: C.muted, margin: 0 } } },
  ],
  slideNumber: { x: 9.0, y: 5.22, w: 0.5, h: 0.25, fontFace: BODY, fontSize: 10, color: C.muted, align: "right" },
});
pres.defineSlideMaster({
  title: "Closing", background: { color: C.dark },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 1.6, w: 8.8, h: 1.0, fontFace: HEAD, fontSize: 44,
      bold: true, color: C.white, align: "center", valign: "middle", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 1.0, y: 2.75, w: 8.0, h: 1.2, fontFace: BODY, fontSize: 18,
      color: C.pale, align: "center", valign: "top", margin: 0 }, text: "" } },
  ],
});

let section = "";
const slide = (master, title, notes) => {
  const s = pres.addSlide({ masterName: master, sectionTitle: section });
  s.addText(title, { placeholder: "title" });
  if (notes) s.addNotes(notes);
  return s;
};
const newSection = (title) => { section = title; pres.addSection({ title }); };
const text = (s, t, o) => s.addText(t, { isTextBox: true, fontFace: BODY, fontSize: 14, color: C.ink, margin: 0, valign: "top", ...o });
const card = (s, x, y, w, h, fill = C.tint, name) => s.addShape(pres.shapes.ROUNDED_RECTANGLE,
  { x, y, w, h, fill: { color: fill }, line: { color: fill }, rectRadius: 0.08, objectName: name });
// Largest size at which the big number fits on one line (a bold Cambria character is about 0.55 of the size wide).
const fit = (t, width) => [32, 28, 24, 22, 20, 18].find((pt) => t.length * 0.55 * pt / 72 <= width) || 18;
const stat = (s, x, y, w, big, label, color = C.green, h = 1.35) => {
  card(s, x, y, w, h, C.tint, `stat ${label}`);
  text(s, big, { x: x + 0.2, y: y + 0.12, w: w - 0.4, h: 0.58, fontFace: HEAD, fontSize: fit(big, w - 0.4), bold: true, color,
    valign: "middle", fit: "none", wrap: false });
  text(s, label, { x: x + 0.2, y: y + 0.72, w: w - 0.4, h: h - 0.8, fontSize: 12, color: C.muted });
};
const bullets = (s, items, o) => s.addText(items.map((t, i) => ({ text: t, options: {
  bullet: { indent: 14 }, breakLine: i < items.length - 1, paraSpaceAfter: 6 } })), { isTextBox: true, fontFace: BODY,
  fontSize: 14, color: C.ink, margin: 0, valign: "top", ...o });
const image = (s, file, x, y, w, alt) => {
  const full = R(file);
  const png = fs.readFileSync(full);
  const isPng = png.readUInt32BE(0) === 0x89504e47;
  const [wpx, hpx] = isPng ? [png.readUInt32BE(16), png.readUInt32BE(20)] : jpegSize(png);
  s.addImage({ path: full, x, y, w, h: w * hpx / wpx, altText: alt });
  return w * hpx / wpx;
};
function jpegSize(buf) { // width and height from a JPEG's SOF marker
  let i = 2;
  while (i < buf.length) {
    const marker = buf.readUInt16BE(i);
    const len = buf.readUInt16BE(i + 2);
    if (marker >= 0xffc0 && marker <= 0xffc3) return [buf.readUInt16BE(i + 7), buf.readUInt16BE(i + 5)];
    i += 2 + len;
  }
  throw new Error("not a JPEG");
}
const arrow = (s, x1, y1, x2, y2) => s.addShape(pres.shapes.LINE, { x: x1, y: y1, w: x2 - x1, h: y2 - y1,
  line: { color: C.muted, width: 1.5, endArrowType: "triangle" } });

// ---------------------------------------------------------------- 1. title
newSection("Introduction");
{
  const s = slide("Title", "AgriSaarthi", "Good morning. We are presenting Stage II of AgriSaarthi, a decision support system " +
    "that diagnoses tomato, potato and capsicum leaf diseases from a photo and gives advice in Telugu, Hindi and English.");
  s.addText("A multilingual decision support system for crop disease diagnosis and advisory", { placeholder: "body" });
  text(s, [
    { text: "CH Manjunath (23B81A67F2) · K Raj Kumar (23B81A67G1) · B Uday Anjan Sai (23B81A67J4)", options: { breakLine: true } },
    { text: "Guide: Mrs. M. Nikita, Assistant Professor, CSE (Data Science)", options: { breakLine: true } },
    { text: "CVR College of Engineering · Project Work Stage-II · December 2026" },
  ], { x: 0.6, y: 3.55, w: 8.8, h: 1.2, fontSize: 14, color: C.white, paraSpaceAfter: 4 });
}

// ---------------------------------------------------------------- 2. problem
{
  const s = slide("Content", "Lab accuracy does not survive the field",
    "Our Stage-I model shows the problem. It scored 98.7% on laboratory photos but only 55.1% on real field photos " +
    "from PlantDoc. It could not say 'I don't know': 41% of leaves from other crops got a confident wrong diagnosis. " +
    "And most advisory tools speak only English. Stage II was built to fix these three gaps.");
  stat(s, 0.5, 1.35, 2.85, "98.7% → 55.1%", "Stage-I model: laboratory photos versus real field photos (PlantDoc)", C.red, 1.6);
  stat(s, 3.575, 1.35, 2.85, "41%", "of leaves of other crops got a confident wrong diagnosis (Stage-I)", C.red, 1.6);
  stat(s, 6.65, 1.35, 2.85, "English only", "most advisory systems; Telangana farmers read Telugu", C.red, 1.6);
  text(s, "Stage II goals", { x: 0.5, y: 3.2, w: 9.0, h: 0.35, fontSize: 16, bold: true, color: C.dark });
  [["Work in the field", "trained and tested on farm and web photos"], ["Refuse the unknown", "a 16th answer: not supported"],
    ["Say how sure", "calibrated confidence and a threshold from data"], ["Farmer's language", "Telugu, Hindi, English from trusted guides"]]
    .forEach(([h, d], i) => {
      const x = 0.5 + i * 2.3;
      card(s, x, 3.65, 2.1, 1.2, C.tint, `goal ${h}`);
      text(s, h, { x: x + 0.15, y: 3.75, w: 1.8, h: 0.35, fontSize: 14, bold: true, color: C.green });
      text(s, d, { x: x + 0.15, y: 4.12, w: 1.8, h: 0.65, fontSize: 12, color: C.ink });
    });
}

// ---------------------------------------------------------------- 3. pipeline
{
  const s = slide("Content", "From one photo to safe advice",
    "The farmer only takes a photo. The model finds crop and disease by itself among 16 answers; the 16th means " +
    "not supported. The confidence is calibrated and compared with a threshold chosen from data. Only then do we " +
    "show the heatmap and severity and search the government guide for that disease. A language model rewrites it " +
    "in Telugu, Hindi or English, and its reply is checked. If the model is not sure, there is no treatment: the case " +
    "goes to the expert desk or the Kisan Call Centre.");
  const steps = [["Leaf photo", "any phone camera"], ["ConvNeXt-Tiny", "16 answers: 15 + not supported"],
    ["Calibrated gate", `answer only above ${pct(M.threshold, 0)}`], ["Explain", "Grad-CAM heatmap, severity"],
    ["Retrieve", "government guide for this disease"], ["Advise", "Telugu, Hindi, English; checked"]];
  const w = 1.36, gap = 0.168, y = 1.45;
  steps.forEach(([h, d], i) => {
    const x = 0.5 + i * (w + gap);
    card(s, x, y, w, 1.4, i === 2 ? "F6EBD7" : C.tint, `step ${h}`);
    text(s, h, { x: x + 0.1, y: y + 0.12, w: w - 0.2, h: 0.5, fontSize: 13, bold: true, color: C.dark });
    text(s, d, { x: x + 0.1, y: y + 0.66, w: w - 0.2, h: 0.68, fontSize: 11.5, color: C.muted });
    if (i < steps.length - 1) arrow(s, x + w + 0.02, y + 0.7, x + w + gap - 0.02, y + 0.7);
  });
  const gx = 0.5 + 2 * (w + gap);
  arrow(s, gx + w / 2, y + 1.42, gx + w / 2, 3.35);
  card(s, gx - 0.75, 3.4, w + 1.5, 0.95, "F6EBD7", "expert path");
  text(s, [{ text: "Not sure, or not supported", options: { bold: true, breakLine: true } },
    { text: "no treatment · expert desk · Kisan Call Centre 1800-180-1551" }],
    { x: gx - 0.6, y: 3.5, w: w + 1.2, h: 0.8, fontSize: 12, color: C.ink });
  text(s, "The model diagnoses. Retrieval finds trusted text. The language model only explains it.",
    { x: 6.0, y: 3.45, w: 3.5, h: 0.9, fontSize: 14, italic: true, color: C.green });
}

// ---------------------------------------------------------------- 4. architecture
{
  const s = slide("Content", "Four layers, one laptop",
    "The architecture follows the Stage-I design. Everything runs on one laptop, Mac or Windows, started with one " +
    "script. Only the advice writing uses free online models, and it falls back to ready-made advice without internet.");
  const layers = [
    ["Web app", "React + TypeScript PWA: Diagnose, Ask, History, Expert desk, Model report; installs on a phone"],
    ["Backend", "FastAPI: one server for the API and the web app"],
    ["Intelligence", "ConvNeXt-Tiny with Grad-CAM; ChromaDB search; free LLM chain: Gemini → OpenRouter → NVIDIA → local Gemma → ready-made"],
    ["Data", "18 knowledge files (116 sections) from NIPHM/NCIPM and TNAU guides; SQLite history and expert desk; models"],
  ];
  layers.forEach(([h, d], i) => {
    const y = 1.25 + i * 0.93;
    card(s, 0.5, y, 6.0, 0.8, i % 2 ? C.white : C.tint, `layer ${h}`);
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 0.5, y, w: 6.0, h: 0.8, fill: { color: C.white, transparency: 100 },
      line: { color: C.line, width: 1 }, rectRadius: 0.08, objectName: `layer frame ${h}` });
    text(s, h, { x: 0.7, y: y + 0.1, w: 1.5, h: 0.6, fontSize: 15, bold: true, color: C.dark, valign: "middle" });
    text(s, d, { x: 2.2, y: y + 0.08, w: 4.2, h: 0.64, fontSize: 12, color: C.ink, valign: "middle" });
  });
  card(s, 6.8, 1.25, 2.7, 3.6, C.dark, "runs anywhere");
  text(s, [{ text: "Runs anywhere", options: { bold: true, fontSize: 16, breakLine: true } },
    { text: "start_windows.bat or start_mac.sh installs everything on first start and opens the browser.", options: { breakLine: true } },
    { text: " ", options: { breakLine: true } },
    { text: "No internet? The diagnosis still runs, the advice falls back to ready-made text, and an 8-bit model needs neither PyTorch nor internet." }],
    { x: 7.0, y: 1.45, w: 2.3, h: 3.3, fontSize: 12.5, color: C.white });
}

// ---------------------------------------------------------------- 5. dataset
newSection("Data and model");
{
  const s = slide("Content", `${num(D.photos)} photos from seven sources`,
    "Stage I used only PlantVillage, which is lab photos on a plain background. We rebuilt the data from seven public " +
    "sources: PlantVillage for the lab, PlantDoc and PlantWild from the web, PLDD-UP from Uttar Pradesh farms and " +
    "Tomato-Village from Rajasthan, and Imagenette for photos that are not plants. The Peru potato set is never " +
    "used for training: it tests a region and camera the model has never seen.");
  image(s, "docs/slides_assets/chart_sources.png", 0.4, 1.1, 6.0, "Photos per source: PlantVillage, PlantWild, PLDD-UP, Imagenette, PlantDoc, Tomato-Village, Peru");
  stat(s, 6.7, 1.2, 2.8, num(D.by_split.train), "training photos", C.green, 1.15);
  stat(s, 6.7, 2.5, 2.8, num(D.by_split.test + D.by_split.heldout), "test photos, never used for training", C.green, 1.15);
  text(s, "15 classes (12 diseases, 3 healthy) plus a 16th: not supported (other crops, other problems, non-plants).",
    { x: 6.7, y: 3.85, w: 2.8, h: 1.1, fontSize: 12.5, color: C.muted });
}

// ---------------------------------------------------------------- 6. leakage and cleaning
{
  const s = slide("Content", "No test photo was seen in training",
    "A score means nothing if a copy of a test photo was used for training. Four rules prevent it. We also audited " +
    "the data by eye and found three problems: Tomato-Village ships rotated copies across its own train and test split, " +
    "web photos show fruits and drawings, and only PLDD-UP has black bars, which a model could use as a shortcut. " +
    "All are fixed, and pytest checks the rules on the real data.");
  text(s, "Rules", { x: 0.5, y: 1.15, w: 4.3, h: 0.35, fontSize: 16, bold: true, color: C.dark });
  const rules = ["Photos of one leaf share a group; a group is never split",
    "Near-copies across all sources (perceptual hash, ≤ 4 of 64 bits) join one group",
    "The split comes from a hash of the group name, so new datasets never move photos",
    "Six crops and the whole Peru source are never trained on"];
  rules.forEach((r, i) => {
    const y = 1.6 + i * 0.85;
    s.addShape(pres.shapes.OVAL, { x: 0.5, y: y + 0.05, w: 0.42, h: 0.42, fill: { color: C.green }, line: { color: C.green },
      objectName: `rule ${i + 1}` });
    text(s, String(i + 1), { x: 0.5, y: y + 0.05, w: 0.42, h: 0.42, fontSize: 14, bold: true, color: C.white, align: "center", valign: "middle" });
    text(s, r, { x: 1.1, y, w: 3.7, h: 0.75, fontSize: 13.5, valign: "middle" });
  });
  text(s, "Audit found and fixed", { x: 5.3, y: 1.15, w: 4.2, h: 0.35, fontSize: 16, bold: true, color: C.dark });
  const fixes = [["2,422", "rotated copies in Tomato-Village removed; originals only"],
    [num(D.dropped_not_a_leaf), "web photos that are not leaves removed (CLIP leaf score < 0.15)"],
    [num(D.dropped_conflicting_duplicates), "near-copies with conflicting labels dropped"],
    ["Black bars", "trimmed from PLDD-UP, so “black bars = potato” cannot be learned"]];
  fixes.forEach(([b, d], i) => {
    const y = 1.6 + i * 0.85;
    card(s, 5.3, y, 4.2, 0.72, C.tint, `fix ${i + 1}`);
    text(s, b, { x: 5.45, y: y + 0.08, w: 1.25, h: 0.56, fontFace: HEAD, fontSize: 18, bold: true, color: C.amber, valign: "middle" });
    text(s, d, { x: 6.75, y: y + 0.08, w: 2.65, h: 0.56, fontSize: 12, valign: "middle" });
  });
}

// ---------------------------------------------------------------- 7. pilot
{
    const s = slide("Content", "ConvNeXt-Tiny won a fair pilot",
    "Before the long run we compared three modern models with the same photos and the same short budget: 3 epochs " +
    "of 6,000 photos, on an earlier version of the dataset. ConvNeXt-Tiny had the best validation score and the best " +
    "field score, and it trains faster than EfficientNet-B3 on this laptop. EfficientNet-B3, the Stage-I choice, was " +
    "stopped after 2 of 3 epochs to save time, which we state openly. The full comparison is planned for Phase 2.");
  image(s, "docs/slides_assets/chart_pilot.png", 0.4, 1.1, 6.0, `Pilot macro-F1: ConvNeXt-Tiny ${pilot.convnext_tiny.score}, ` +
    `EfficientNet-B3 ${pilot.efficientnet_b3.score}, DINOv2-Small ${pilot.dinov2_small.score}`);
  stat(s, 6.7, 1.2, 2.8, pilot.convnext_tiny.score.toFixed(3), "ConvNeXt-Tiny validation score, the best", C.green, 1.15);
  stat(s, 6.7, 2.5, 2.8, `${Math.round((pilot.efficientnet_b3.minutes / pilot.convnext_tiny.minutes - 1) * 100)}% slower`,
    "EfficientNet-B3, average time per epoch", C.amber, 1.3);
  text(s, "* stopped after 2 of 3 epochs. Pilot: 3 epochs of 6,000 photos each, same photos for all.",
    { x: 6.7, y: 3.95, w: 2.8, h: 0.9, fontSize: 11, color: C.muted });
}

// ---------------------------------------------------------------- 8. training
{
  const best = run.reduce((a, m) => (Number(m[6]) > Number(a[6]) ? m : a));
  const s = slide("Content", `Trained in ${hours.toFixed(1)} hours on a MacBook Air`,
    `ConvNeXt-Tiny, pretrained on ImageNet, trained for 12 epochs of 24,000 photos on the M4 MacBook's GPU. Each epoch ` +
    "draws 45% lab, 45% field and 10% non-plant photos, with rare classes drawn more often, and strong augmentation. " +
    `After every epoch we measure macro-F1 on validation photos; the best, epoch ${best[1]}, is the saved model. ` +
    "Lab and not-supported reach about 0.99; field levels off near 0.66 because field photos are much harder.");
  image(s, "docs/slides_assets/chart_training.png", 0.4, 1.1, 6.0, "Validation macro-F1 per epoch for lab, field and not-supported photos");
  stat(s, 6.7, 1.2, 2.8, Number(best[6]).toFixed(3), `best validation score, epoch ${best[1]} of 12`, C.green, 1.3);
  bullets(s, ["AdamW, warm-up and cosine decay", "Label smoothing 0.05", "RandAugment, random crops, erasing",
    "Moving average of weights (0.999)"], { x: 6.7, y: 2.75, w: 2.8, h: 2.1, fontSize: 12.5 });
}

// ---------------------------------------------------------------- 9. calibration and gate
newSection("Results");
{
  const s = slide("Content", "A confidence you can trust",
    `Raw network scores are over-confident. We fit one temperature on validation photos (T = ${M.temperature.toFixed(2)}), ` +
    "so 90% sure means right about 90% of the time. The threshold is read from the risk-coverage curve on field " +
    `validation photos: the lowest confidence where at most 5% of answers are wrong. That gives ${pct(M.threshold, 0)}. ` +
    `Calibration error on lab photos falls from ${S.lab.ece_before_calibration} to ${S.lab.ece}; on field photos it moves from ` +
    `${S.field_all.ece_before_calibration} to ${S.field_all.ece}, because one temperature suits lab photos better. The threshold ` +
    "is chosen on field photos directly, so the gate still controls the error. " +
    `On field test photos the app answers ${pct(S.field_all.answered_share)} and ${pct(S.field_all.accuracy_when_answered)} of ` +
    "those answers are correct; the rest go to an expert.");
  const h = image(s, `reports/convnext_tiny/risk_coverage.png`, 0.5, 1.15, 4.4, "Risk-coverage curves for lab and field test photos");
  text(s, "Share answered (x) against share of answers that are wrong (y); dots mark the threshold.",
    { x: 0.5, y: 1.2 + h, w: 4.4, h: 0.4, fontSize: 10.5, color: C.muted });
  stat(s, 5.3, 1.2, 2.0, pct(M.threshold, 0), "threshold, chosen from data", C.amber, 1.3);
  stat(s, 7.5, 1.2, 2.0, S.field_all.ece.toFixed(3), `calibration error, field (lab ${S.lab.ece.toFixed(3)})`, C.green, 1.3);
  stat(s, 5.3, 2.7, 2.0, pct(S.field_all.answered_share), "of field photos answered", C.green, 1.3);
  stat(s, 7.5, 2.7, 2.0, pct(S.field_all.accuracy_when_answered), "of those answers correct (target 95%)", C.green, 1.3);
  text(s, "Below the threshold: no treatment, the expert desk instead.", { x: 5.3, y: 4.2, w: 4.2, h: 0.6, fontSize: 14, italic: true, color: C.dark });
}

// ---------------------------------------------------------------- 10. results by set
{
  const sets = [["Lab", "lab"], ["PlantDoc", "field_plantdoc"], ["PlantWild", "field_plantwild"], ["PLDD-UP", "field_pldd_up"],
    ["Tomato-Village", "field_tomato_village"], ["Peru (unseen)", "unseen_source_peru"]];
  const s = slide("Content", "Results on photos never used for training",
    `Lab photos: ${pct(S.lab.accuracy)}. Field results depend on the source. PLDD-UP farm photos reach ${pct(S.field_pldd_up.accuracy)}; ` +
    `the web sources PlantDoc and PlantWild are much harder, about ${pct(S.field_plantdoc.accuracy, 0)}, in line with published ` +
    `results on PlantDoc. PLDD-UP is most of the field test set, so overall field accuracy, ${pct(S.field_all.accuracy)}, leans ` +
    `on it; macro-F1 (${pct(S.field_all.macro_f1)}) is the fairer number. Peru, never trained on, is ${pct(S.unseen_source_peru.accuracy)}. ` +
    "The amber bars show accuracy on the photos the gate answers.");
  image(s, "docs/slides_assets/chart_results.png", 0.4, 1.1, 6.4, "Accuracy and accuracy when answered for each test set: " +
    sets.map(([n, k]) => `${n} ${pct(S[k].accuracy, 0)}`).join(", "));
  stat(s, 7.05, 1.2, 2.45, pct(S.field_all.macro_f1), `field macro-F1 over ${num(S.field_all.photos)} photos`, C.green, 1.3);
  text(s, `Test photos: lab ${num(S.lab.photos)}, PlantDoc ${num(S.field_plantdoc.photos)}, PlantWild ${num(S.field_plantwild.photos)}, ` +
    `PLDD-UP ${num(S.field_pldd_up.photos)}, Tomato-Village ${num(S.field_tomato_village.photos)}, Peru ${num(S.unseen_source_peru.photos)}.`,
  { x: 7.05, y: 2.7, w: 2.45, h: 1.2, fontSize: 12, color: C.muted });
  text(s, "Published models score about 30–60% on PlantDoc.", { x: 7.05, y: 4.0, w: 2.45, h: 0.8, fontSize: 12.5, italic: true, color: C.dark });
}

// ---------------------------------------------------------------- 11. rejection
{
  const s = slide("Content", "It says “not supported” instead of guessing",
    `Of ${num(NS.photos)} test photos that are none of our 15 answers, ${pct(NS.refused_share)} are refused. Crops never ` +
    `seen in training are refused ${pct(NS.unseen_crops_refused_share)} of the time, against 41% confident wrong answers ` +
    "in Stage I. The weak spot: healthy soybean and citrus leaves on a plain lab background often pass as a healthy " +
    "capsicum or potato leaf. About one in ten supported photos is also refused; those go to an expert.");
  stat(s, 0.5, 1.2, 2.2, pct(NS.refused_share), `of ${num(NS.photos)} unsupported photos refused`, C.green, 1.3);
  stat(s, 2.9, 1.2, 2.2, pct(NS.unseen_crops_refused_share), "of crops never trained on refused", C.green, 1.3);
  stat(s, 0.5, 2.7, 2.2, NS.auroc_other_vs_known.toFixed(3), "AUROC, supported versus not", C.green, 1.3);
  stat(s, 2.9, 2.7, 2.2, pct(NS.known_photos_wrongly_refused_share), "of supported photos sent to an expert", C.amber, 1.3);
  text(s, "Stage-I model: 41% of other crops got a confident wrong diagnosis.", { x: 0.5, y: 4.2, w: 4.6, h: 0.6,
    fontSize: 13, italic: true, color: C.dark });
  const crops = NS.unseen_crops_refused_by_crop;
  if (crops) {
    const rows = Object.entries(crops).sort((a, b) => a[1].refused_share - b[1].refused_share);
    const cell = (t, o = {}) => ({ text: t, options: { fontFace: BODY, fontSize: 11.5, color: C.ink, margin: [2, 6, 2, 6], ...o } });
    s.addTable([[cell("Crop never trained on", { bold: true, fill: { color: C.tint } }), cell("Photos", { bold: true, fill: { color: C.tint }, align: "right" }),
      cell("Refused", { bold: true, fill: { color: C.tint }, align: "right" })],
    ...rows.map(([k, v]) => [cell(k), cell(num(v.photos), { align: "right" }),
      cell(pct(v.refused_share, 0), { align: "right", color: v.refused_share < 0.8 ? C.red : C.ink, bold: v.refused_share < 0.8 })])],
    { x: 5.3, y: 1.15, w: 4.2, colW: [2.4, 0.9, 0.9], rowH: 0.24, border: { type: "solid", color: C.line, pt: 0.75 },
      objectName: "unseen crops by crop" });
  }
}

// ---------------------------------------------------------------- 12. the app
newSection("The application");
{
  const s = slide("Content", "What the farmer sees",
    "This is the app on a phone, in Telugu, with a field test photo of tomato early blight. The bar shows the confidence " +
    `and the line the ${pct(M.threshold, 0)} needed for advice. The advice comes as numbered steps with a Listen button. ` +
    "Below, Grad-CAM on another field photo shows where the model looked; we use it as a check, not as proof. The advice: " +
    "numbered steps from the NIPHM IPM package, with the source named and a Listen button. There are no chemical doses: " +
    "the farmer is sent to the agriculture officer for those.");
  const shots = [["docs/slides_assets/telugu_result.jpg", "Diagnosis in Telugu: tomato early blight, 90%, line at 79%", 0.5],
    ["docs/slides_assets/telugu_advice.jpg", "Advice steps in Telugu with a Listen button", 2.85]];
  shots.forEach(([f, alt, x]) => image(s, f, x, 1.15, 2.2, alt));
  image(s, "docs/slides_assets/gradcam_capsicum.jpg", 0.5, 3.62, 4.55, "Grad-CAM heatmap on a capsicum bacterial spot field photo");
  bullets(s, ["Crop and disease found by the model; no crop to choose", "Confidence against the threshold line",
    "Heatmap of where the model looked", "Severity estimate from leaf colour", "Advice steps with the source; Listen button",
    "Telugu, Hindi and English"], { x: 5.45, y: 1.2, w: 4.05, h: 2.3, fontSize: 13 });
  text(s, "Grad-CAM on a capsicum field test photo: the model looked at the spots. On some field photos it also looks at " +
    "other leaves, so the heatmap is a check, not a proof.", { x: 5.45, y: 3.65, w: 4.05, h: 1.2, fontSize: 12, italic: true, color: C.muted });
}

// ---------------------------------------------------------------- 13. RAG and Q&A
{
  const s = slide("Content", "Answers only from trusted guides",
    "Advice and answers come from 18 knowledge files written from NIPHM/NCIPM (Government of India) and TNAU guides, split into 116 " +
    "sections and searched with a sentence-embedding model. Questions the guides cannot answer are refused: all " +
    `${QA.unanswerable} such test questions were. ${pct(QA.llm_answers_grounded_share, 0)} of the lines in AI answers are found in ` +
    "the sections they cite. Every reply is checked for the right script, no doses and no repetition; if it fails, the " +
    "next model is tried, and in the end the ready-made advice is shown.");
  if (fs.existsSync(R("docs/slides_assets/ask_answer.jpg"))) image(s, "docs/slides_assets/ask_answer.jpg", 0.5, 1.1, 1.85, "Question answered with its source");
  stat(s, 2.65, 1.2, 2.1, pct(RAG.right_disease_first, 0), `right guide first; top 5: ${pct(RAG.right_disease_in_top_5, 0)}`, C.green, 1.3);
  stat(s, 4.95, 1.2, 2.1, `${QA.unanswerable} of ${QA.unanswerable}`, "unanswerable questions refused", C.green, 1.3);
  stat(s, 7.25, 1.2, 2.25, pct(QA.llm_answers_grounded_share, 0), "of AI answer lines found in the cited section", C.green, 1.3);
  text(s, "Checks on every AI reply", { x: 2.65, y: 2.8, w: 6.8, h: 0.35, fontSize: 15, bold: true, color: C.dark });
  bullets(s, ["Only the farmer's script (Telugu or Devanagari), no mixed scripts",
    "No chemical doses: the farmer is sent to the agriculture officer",
    "No repeated lines; citations must point to retrieved sections",
    "Each free model is used only in languages where we tested it"], { x: 2.65, y: 3.25, w: 6.85, h: 1.8, fontSize: 13 });
}

// ---------------------------------------------------------------- 14. offline
{
  const s = slide("Content", "Small enough to run offline",
    "For use without internet we export the model to ONNX and store its weights in 8 bits, keeping 16-bit values " +
    `between layers. The file shrinks from ${OFF.full_precision.megabytes} to ${OFF.int8.megabytes} MB with the same accuracy on ` +
    "the same test photos. It runs with ONNX Runtime only, no PyTorch, and gives the diagnosis and ready-made advice.");
  stat(s, 0.5, 1.2, 2.85, `${OFF.full_precision.megabytes} → ${OFF.int8.megabytes} MB`, "full model versus 8-bit offline model", C.green, 1.3);
  stat(s, 3.575, 1.2, 2.85, `${pct(OFF.int8.lab_accuracy)} · ${pct(OFF.int8.field_accuracy)}`,
    `lab · field accuracy, 8-bit (full: ${pct(OFF.full_precision.lab_accuracy)} · ${pct(OFF.full_precision.field_accuracy)})`, C.green, 1.3);
  stat(s, 6.65, 1.2, 2.85, `${Math.round(M.cpu_ms_per_photo)} ms`, `per photo on the MacBook's CPU (${M.parameters_millions.toFixed(1)}M parameters)`, C.green, 1.3);
  card(s, 0.5, 2.9, 9.0, 1.1, C.dark, "offline command");
  text(s, [{ text: "python -m agrisaarthi.offline leaf.jpg te", options: { fontFace: "Courier New", fontSize: 16, bold: true, breakLine: true } },
    { text: "name of the disease in Telugu, confidence, and the advice steps, or “ask an expert” when unsure", options: { fontSize: 12.5 } }],
  { x: 0.75, y: 3.05, w: 8.5, h: 0.85, color: C.white });
  text(s, "The app's own model is stored in 16 bits for the download (111 → 56 MB): same answer on 60 of 60 test photos.",
    { x: 0.5, y: 4.3, w: 9.0, h: 0.5, fontSize: 13, color: C.muted });
}

// ---------------------------------------------------------------- 15. Stage-I vs Stage-II
newSection("Conclusion");
{
  const s = slide("Content", "Stage I to Stage II",
    "This table sums up what changed in the model. The comparison of numbers with the Stage-I model is indicative, " +
    "because the test photos differ: the new test set is larger, cleaned and leakage-free. The clearest gains are in " +
    "refusing unknown crops, calibrated confidence and a test design that covers several field sources.");
  const rows = [["", "Stage-I model", "Stage-II model"],
    ["Model", "EfficientNet-B3", "ConvNeXt-Tiny, chosen by a pilot"],
    ["Training photos", "PlantVillage lab photos, then PlantDoc practice", `${num(D.by_split.train)} lab, field and non-plant photos`],
    ["Answers", "15; the farmer picks the crop", "16, incl. not supported; no crop to pick"],
    ["PlantDoc field accuracy", "55.1% (254 photos)", `${pct(S.field_plantdoc.accuracy)} (${num(S.field_plantdoc.photos)} cleaned photos)`],
    ["Unseen crops given an answer", "41% confident wrong (230 leaves)", `${pct(1 - NS.unseen_crops_refused_share)} (${num(NS.unseen_crops_refused_by_crop ? Object.values(NS.unseen_crops_refused_by_crop).reduce((a, v) => a + v.photos, 0) : 0)} photos)`],
    ["Confidence", "raw score, fixed threshold 0.70", `calibrated, threshold ${pct(M.threshold, 0)} chosen from data`],
    ["Test design", "one PlantDoc field set", "4 field sources, a never-seen source, never-seen crops"]];
  const cell = (t, i, j) => ({ text: t, options: { fontFace: BODY, fontSize: 12.5, color: j === 2 && i > 0 ? C.dark : C.ink,
    bold: i === 0 || j === 0, fill: { color: i === 0 ? C.tint : C.white }, margin: [3, 8, 3, 8], valign: "middle" } });
  s.addTable(rows.map((r, i) => r.map((t, j) => cell(t, i, j))), { x: 0.5, y: 1.15, w: 9.0, colW: [2.6, 2.6, 3.8],
    rowH: 0.4, border: { type: "solid", color: C.line, pt: 0.75 }, objectName: "stage comparison" });
}

// ---------------------------------------------------------------- 16. limits
{
  const s = slide("Content", "Honest limits",
    "We report the limits openly. A new region and camera are still hard: Peru is 53%, and more answers there are wrong " +
    "than the 5% target. Healthy leaves of some unseen crops pass as supported ones. Two classes have almost no public " +
    "field photos. Severity is only a colour estimate. And the Telugu and Hindi texts and the advice need review by " +
    "fluent speakers and an agriculture expert before real use. The free AI services may change, so the ready-made advice stays.");
  const items = [
    [`Peru ${pct(S.unseen_source_peru.accuracy, 0)}`, `A never-seen region and camera: ${pct(S.unseen_source_peru.accuracy_when_answered, 0)} of the given answers are right, short of 95%.`],
    ["Healthy unseen leaves", "Healthy soybean and citrus lab leaves are often taken for healthy potato or capsicum."],
    ["Missing field data", "Spider mites (one field photo) and target spot (none) cannot be measured in the field."],
    ["Severity", "A colour-based estimate, not a measurement by an expert."],
    ["Language review", "Telugu and Hindi texts and the advice need review by fluent speakers and an expert."],
    ["Free AI services", "They may change or stop; the ready-made advice remains as a fallback."],
  ];
  items.forEach(([h, d], i) => {
    const col = i % 2, row = Math.floor(i / 2);
    const x = 0.5 + col * 4.6, y = 1.15 + row * 1.25;
    card(s, x, y, 4.4, 1.1, C.tint, `limit ${h}`);
    text(s, h, { x: x + 0.2, y: y + 0.12, w: 4.0, h: 0.35, fontSize: 15, bold: true, color: C.red });
    text(s, d, { x: x + 0.2, y: y + 0.5, w: 4.0, h: 0.55, fontSize: 12.5 });
  });
}

// ---------------------------------------------------------------- 17. next
{
  const s = slide("Content", "Next: Phase 2",
    "Phase 2 completes the research comparison and widens the reach: the three candidate models trained in full with " +
    "equal budgets, two ablations that show what the field photos and the 16th class add, and MobileNetV3 for phones. " +
    "Then three crops that matter in Telangana and Andhra Pradesh, public hosting with expert accounts and private " +
    "history, and offline diagnosis inside the phone browser.");
  const steps = [["Fair comparison", "ConvNeXt-Tiny, DINOv2-Small, EfficientNet-B3 in full; lab-only and no-16th ablations; MobileNetV3 for phones"],
    ["More crops", "Chilli, rice and cotton, important in Telangana and Andhra Pradesh"],
    ["Public and private", "Hosted website, expert login, history private to each phone"],
    ["Offline on the phone", "The 8-bit model inside the phone browser"]];
  steps.forEach(([h, d], i) => {
    const x = 0.5 + i * 2.3;
    s.addShape(pres.shapes.OVAL, { x: x + 0.75, y: 1.3, w: 0.6, h: 0.6, fill: { color: i === 0 ? C.green : C.leaf },
      line: { color: i === 0 ? C.green : C.leaf }, objectName: `phase step ${i + 1}` });
    text(s, String(i + 1), { x: x + 0.75, y: 1.3, w: 0.6, h: 0.6, fontSize: 18, bold: true, color: C.white, align: "center", valign: "middle" });
    if (i < steps.length - 1) s.addShape(pres.shapes.LINE, { x: x + 1.4, y: 1.6, w: 1.65, h: 0, line: { color: C.line, width: 2 } });
    text(s, h, { x, y: 2.1, w: 2.1, h: 0.4, fontSize: 15, bold: true, color: C.dark, align: "center" });
    text(s, d, { x, y: 2.55, w: 2.1, h: 1.2, fontSize: 12.5, color: C.ink, align: "center" });
  });
  card(s, 0.5, 3.9, 9.0, 0.95, C.tint, "phase 1 now");
  text(s, [{ text: "Now (Phase 1): ", options: { bold: true, color: C.dark } },
    { text: `ConvNeXt-Tiny, three crops, the app on Mac and Windows laptops, the ${OFF.int8.megabytes} MB offline model, ` +
      "and this report, paper and demo." }], { x: 0.75, y: 4.0, w: 8.5, h: 0.75, fontSize: 14, valign: "middle" });
}

// ---------------------------------------------------------------- 18. close
{
  const s = slide("Closing", "Thank you", "We are happy to show the app live and to take questions.");
  s.addText("Questions and live demo", { placeholder: "body" });
}

pres.writeFile({ fileName: R("docs/AgriSaarthi_Viva_Slides.pptx") }).then(async (file) => {
  const skill = process.env.PPTX_SKILL_DIR; // optional: writes THEME's colours into the deck's theme for later editing
  if (skill && fs.existsSync(path.join(skill, "scripts/apply_theme.js"))) {
    await require(path.join(skill, "scripts/apply_theme.js")).applyTheme(file, THEME);
  }
  console.log(`wrote ${path.relative(ROOT, file)}`);
});
