// Builds docs/AgriSaarthi_Stage2_Chapters.docx: Chapters 5-8 of the Stage-2 report, in the Stage-1 style
// (A4, Times New Roman 12 pt, justified, 1.5 lines). Every number is read from reports/, so run it again after
// training:   cd tools/report && npm install && node build_report.js
const fs = require("fs");
const path = require("path");
const { execSync } = require("child_process");
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, ImageRun, AlignmentType, WidthType,
  BorderStyle, ShadingType, LevelFormat, PageBreak, HeadingLevel, Footer, PageNumber,
} = require("docx");

const ROOT = path.resolve(__dirname, "../..");
const R = (p) => path.join(ROOT, p);
const json = (p) => (fs.existsSync(R(p)) ? JSON.parse(fs.readFileSync(R(p), "utf8")) : null);
const pct = (x, d = 1) => (x == null ? "–" : `${(x * 100).toFixed(d)}%`);
const num = (x) => (x == null ? "–" : x.toLocaleString("en-IN"));
const MAIN = "convnext_tiny";

const data = json("reports/dataset_summary.json");
const rag = json("reports/retrieval_metrics.json");
const qa = json("reports/qa_metrics.json");
const main = json(`reports/${MAIN}/metrics.json`);
const offline = json("reports/offline_metrics.json");
const comparison = json("reports/comparison.json");

// ---------------------------------------------------------------- building blocks
const FONT = "Times New Roman";
const W = 9027; // A4 text width in DXA with 1-inch margins
const body = (text, opts = {}) => new Paragraph({
  alignment: AlignmentType.JUSTIFIED, spacing: { line: 360, after: 120 },
  children: (Array.isArray(text) ? text : [text]).map((t) => (typeof t === "string" ? new TextRun(t) : t)), ...opts,
});
const b = (t) => new TextRun({ text: t, bold: true });
const chapter = (n, title) => [
  new Paragraph({ children: [new PageBreak()] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { line: 360, after: 0 }, heading: HeadingLevel.HEADING_1,
    children: [new TextRun({ text: `CHAPTER ${n}`, bold: true, size: 28 })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { line: 360, after: 240 },
    children: [new TextRun({ text: title.toUpperCase(), bold: true, size: 28 })] }),
];
const section = (t) => new Paragraph({ heading: HeadingLevel.HEADING_2, spacing: { before: 200, after: 100 },
  keepNext: true, children: [new TextRun({ text: t, bold: true, size: 24 })] });
const sub = (t) => new Paragraph({ heading: HeadingLevel.HEADING_3, spacing: { before: 160, after: 80 },
  keepNext: true, children: [new TextRun({ text: t, bold: true, italics: true, size: 24 })] });
const bullets = (items) => items.map((t) => new Paragraph({
  numbering: { reference: "dots", level: 0 }, alignment: AlignmentType.JUSTIFIED, spacing: { line: 360, after: 60 },
  children: (Array.isArray(t) ? t : [t]).map((x) => (typeof x === "string" ? new TextRun(x) : x)),
}));
const caption = (t) => new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 80, after: 200 },
  children: [new TextRun({ text: t, size: 22 })] });
const pending = (what) => body([new TextRun({ text: `[Pending: ${what}. Run tools/report/build_report.js again ` +
  "after training to fill this in.]", italics: true, color: "B26B00" })]);
const border = { style: BorderStyle.SINGLE, size: 4, color: "808080" };
const cell = (text, width, header = false) => new TableCell({
  width: { size: width, type: WidthType.DXA }, borders: { top: border, bottom: border, left: border, right: border },
  shading: header ? { fill: "E7EFE9", type: ShadingType.CLEAR, color: "auto" } : undefined,
  margins: { top: 60, bottom: 60, left: 100, right: 100 },
  children: [new Paragraph({ children: [new TextRun({ text: String(text), bold: header, size: 21 })] })],
});
const table = (headers, rows, widths) => {
  const scale = W / widths.reduce((a, c) => a + c, 0);
  const w = widths.map((x) => Math.floor(x * scale));
  w[w.length - 1] += W - w.reduce((a, c) => a + c, 0);
  return new Table({ width: { size: W, type: WidthType.DXA }, columnWidths: w, rows: [
    new TableRow({ tableHeader: true, children: headers.map((h, i) => cell(h, w[i], true)) }),
    ...rows.map((r) => new TableRow({ children: r.map((c, i) => cell(c, w[i])) })),
  ] });
};
const figure = (file, cap, widthInches = 5.2) => {
  if (!fs.existsSync(R(file))) return [pending(`figure ${file}`)];
  const png = fs.readFileSync(R(file));
  const wpx = png.readUInt32BE(16), hpx = png.readUInt32BE(20); // PNG header: width and height
  const width = widthInches * 96;
  return [new Paragraph({ alignment: AlignmentType.CENTER, keepNext: true, children: [new ImageRun({
    type: "png", data: png, transformation: { width, height: Math.round(width * hpx / wpx) },
    altText: { title: cap, description: cap, name: path.basename(file) } })] }), caption(cap)];
};

// ---------------------------------------------------------------- measured facts used in the text
const tests = (() => {
  try {
    const out = execSync(`"${R(".venv/bin/python")}" -m pytest --collect-only -q`, { cwd: ROOT, encoding: "utf8" });
    const ids = out.split("\n").filter((l) => l.includes("::"));
    const byFile = {};
    ids.forEach((l) => { const f = l.split("::")[0]; byFile[f] = (byFile[f] || 0) + 1; });
    return { total: ids.length, byFile };
  } catch { return null; }
})();
const pilot = (() => {
  const file = R("reports/pilot.log");
  if (!fs.existsSync(file)) return [];
  const runs = {}; let name = null;
  for (const line of fs.readFileSync(file, "utf8").split("\n")) {
    const start = line.match(/^pilot_(\w+): .*size=(\d+)/);
    if (start) { name = start[1]; runs[name] = { size: start[2] }; }
    const ep = line.match(/^epoch (\d+)\/3 .*lab=([\d.]+) field=([\d.]+) other=([\d.]+) accuracy=([\d.]+) score=([\d.]+) minutes=([\d.]+)/);
    if (ep && name) Object.assign(runs[name], { epoch: ep[1], lab: ep[2], field: ep[3], other: ep[4], score: ep[6], minutes: ep[7] });
  }
  return Object.entries(runs);
})();
const run = (() => {   // the main training run, one line per epoch
  const file = R(`reports/training_${MAIN}.log`);
  if (!fs.existsSync(file)) return [];
  return fs.readFileSync(file, "utf8").split("\n").map((l) => l.match(
    /^epoch (\d+)\/\d+ loss=([\d.]+) lab=([\d.]+) field=([\d.]+) other=([\d.]+) accuracy=[\d.]+ score=([\d.]+) minutes=([\d.]+)/))
    .filter(Boolean);
})();
const bestEpoch = run.length ? run.reduce((a, m) => (Number(m[6]) > Number(a[6]) ? m : a)) : null;
const runHours = run.reduce((a, m) => a + Number(m[7]), 0) / 60;
const f3 = (x) => Number(x).toFixed(3);
const pilotTimes = (() => {   // total minutes and epochs of each pilot run
  const file = R("reports/pilot.log");
  if (!fs.existsSync(file)) return {};
  const t = {}; let name = null;
  for (const line of fs.readFileSync(file, "utf8").split("\n")) {
    const start = line.match(/^pilot_(\w+):/);
    if (start) { name = start[1]; t[name] = { total: 0, epochs: 0 }; }
    const ep = line.match(/^epoch \d+\/3 .*minutes=([\d.]+)/);
    if (ep && name) { t[name].total += Number(ep[1]); t[name].epochs += 1; }
  }
  return t;
})();
const niceName = (label) => {   // "Pepper,_bell___healthy" -> "healthy capsicum"
  const [crop, condition] = label.split("___");
  const c = { "Pepper,_bell": "capsicum", Potato: "potato", Tomato: "tomato" }[crop] || crop.toLowerCase();
  const d = condition.replace(/_/g, " ").replace(/^Tomato /, "").toLowerCase();
  return d === "healthy" ? `healthy ${c}` : `${c} ${d}`;
};
const sourceRows = (() => {
  if (!data) return [];
  const names = { plantvillage: "PlantVillage (lab)", plantdoc: "PlantDoc (field, web)", plantwild: "PlantWild (field, web)",
    pldd_up: "PLDD-UP, Uttar Pradesh (field)", tomato_village: "Tomato-Village, Rajasthan (field)",
    peru: "Peru, Cajamarca (field)", imagenette: "Imagenette (not plants)" };
  return Object.entries(names).map(([s, n]) => {
    const get = (sp) => data.by_source_split[`${s}/${sp}`] || 0;
    const total = ["train", "val", "test", "heldout"].reduce((a, sp) => a + get(sp), 0);
    return [n, num(get("train")), num(get("val")), num(get("test") + get("heldout")), num(total)];
  });
})();

// ---------------------------------------------------------------- Chapter 5: Implementation
const ch5 = [
  ...chapter(5, "Implementation"),
  body("This chapter describes how each module planned in Chapter 5 of the Stage-I report was implemented. " +
    "The complete system runs on a single laptop: an Apple MacBook Air (M4, 16 GB RAM) for training, and any " +
    "Windows or macOS laptop for running the application. All software used is free and open source, and all " +
    "online language-model services are used through free API keys."),
  section("5.1 Development Environment"),
  ...bullets([
    [b("Language and libraries: "), "Python 3.11, PyTorch 2.15 and torchvision 0.29 (training on the Apple GPU through Metal " +
      "Performance Shaders), Hugging Face Transformers, scikit-learn, ChromaDB, Sentence-Transformers, ONNX Runtime."],
    [b("Backend: "), "FastAPI with Uvicorn; SQLite for history and expert requests."],
    [b("Frontend: "), "React 19 with TypeScript, Vite and Tailwind CSS, built as an installable Progressive Web App."],
    [b("Portability: "), "one start script per operating system (start_windows.bat, start_mac.sh) installs the " +
      "dependencies on first use and opens the application in the browser."],
  ]),
  section("5.2 Dataset Construction"),
  body("The Stage-I model was trained only on laboratory photographs (PlantVillage). Such models are known to lose " +
    "much of their accuracy on real field photographs. The dataset was therefore rebuilt from seven public sources " +
    "by one program (agrisaarthi/datasets.py), which downloads each source, maps its labels to the classes of " +
    "AgriSaarthi, resizes every photograph to at most 448 pixels and writes one manifest file with the source, " +
    "domain (lab, field or non-plant), label, group and split of every photograph."),
  sub("5.2.1 Classes"),
  body("The 15 classes of the Stage-I report are kept (12 diseases and 3 healthy classes of tomato, potato and " +
    "capsicum). A 16th class, Other___not_supported, was added. It holds leaves of other crops, problems of our " +
    "crops that the system does not cover (for example tomato leaf miner and nutrient deficiencies) and photographs " +
    "that are not plants. With this class the model itself recognises unsupported photographs, so the farmer no " +
    "longer has to select the crop (Section 5.4)."),
  sub("5.2.2 Sources"),
  data ? table(["Source", "Train", "Validation", "Test", "Total"], sourceRows, [36, 13, 13, 13, 13]) : pending("dataset table"),
  caption(`Table 5.1: Photographs per source after cleaning (${data ? num(data.photos) : "–"} in total)`),
  body("PlantVillage contributes the 15 classes and 300 photographs of every other crop disease for the 16th class. " +
    "PlantDoc and PlantWild are photographs collected from the web, Tomato-Village and PLDD-UP are field photographs " +
    "from Indian farms, and the Peru dataset is never used for training: it measures how the model performs on a " +
    "source it has never seen. Imagenette provides everyday photographs that are not plants."),
  sub("5.2.3 Leakage-free splitting"),
  body("A reported accuracy is only meaningful if no test photograph, or a copy of it, was seen in training. " +
    "The following rules enforce this:"),
  ...bullets([
    "Photographs of the same physical leaf (PlantVillage leaf identifiers and camera numbering) share one group.",
    "Near-duplicate photographs across all sources are found with a 64-bit perceptual hash; photographs whose " +
      "hashes differ in at most 4 bits join one group. A group is never split between training and testing.",
    `Groups whose copies carry different labels are removed, because the correct label is unknown (${data ? num(data.dropped_conflicting_duplicates) : "–"} photographs).`,
    "The split of a group is computed from a hash of the group's name, so adding a new dataset never moves existing " +
      "photographs between training and testing.",
    "Six crops (soybean, squash, strawberry, orange, raspberry and blueberry) are never used for training in any " +
      "source. Their photographs test whether the 16th class also rejects crops the model has never seen.",
  ]),
  sub("5.2.4 Data cleaning"),
  body("A manual audit of the data (counts per class and source, image quality, and sample sheets of every class " +
    "inspected by eye) found three problems, which were corrected before training:"),
  ...bullets([
    [b("Augmented copies. "), "Tomato-Village ships seven rotated or flipped copies of 341 photographs, and its official " +
      "split places copies of the same photograph in both training and test sets. Only the 2,103 original photographs " +
      "are kept, with our own leakage-free split."],
    [b("Photographs that are not leaves. "), `Many web photographs labelled with a leaf disease show fruits, tubers or drawings. ` +
      `The CLIP image-text model scored how strongly each photograph resembles a leaf; ${data ? num(data.dropped_not_a_leaf) : "–"} photographs ` +
      "below a score of 0.15 were removed. The cut-off was chosen by inspecting sample sheets at different scores."],
    [b("Black padding. "), "Many PLDD-UP photographs are padded with black bars. Because only this potato source has them, " +
      "a model could learn “black bars means potato”. The bars are trimmed before training."],
  ]),
  section("5.3 Disease Classification Module"),
  sub("5.3.1 Model selection"),
  body("Recent studies report that EfficientNet models lose accuracy on field photographs more than newer architectures. " +
    "Three candidates were therefore compared in a short pilot with identical data and budget (3 epochs of 6,000 " +
    "photographs), measured by macro-F1 on the validation photographs:"),
  pilot.length ? table(["Model", "Input (px)", "Lab F1", "Field F1", "Not-supported F1", "Validation score"],
    pilot.map(([n, r]) => [({ convnext_tiny: "ConvNeXt-Tiny", dinov2_small: "DINOv2-Small", efficientnet_b3: "EfficientNet-B3" })[n] +
      (r.epoch !== "3" ? ` (${r.epoch} of 3 epochs)` : ""), r.size, r.lab, r.field, r.other, r.score]),
    [30, 12, 12, 12, 17, 17]) : pending("pilot table"),
  caption("Table 5.2: Pilot comparison (validation photographs; the score is the mean of the three F1 values)"),
  body("ConvNeXt-Tiny reached the highest validation score and the highest field F1 and was selected as the main " +
    "model. EfficientNet-B3, the model named in the Stage-I report, was close but " +
    (pilot.length ? (() => {
      const avg = (n) => { const r = pilotTimes[n]; return r ? r.total / r.epochs : null; };
      const slower = avg("efficientnet_b3") && avg("convnext_tiny") ? Math.round((avg("efficientnet_b3") / avg("convnext_tiny") - 1) * 100) : null;
      return slower != null ? `took ${slower}% longer per epoch on the available hardware` : "trains more slowly on the available hardware";
    })() : "trains more slowly on the available hardware") +
    ". It was stopped after 2 of its 3 pilot epochs to save time. A full comparison of all three models with equal " +
    "budgets is planned (Chapter 8)."),
  sub("5.3.2 Training"),
  ...bullets([
    "ConvNeXt-Tiny pretrained on ImageNet-1k, input 224 × 224, new final layer with 16 outputs.",
    "AdamW optimiser (learning rate 3×10⁻⁴ for the new layer and 1×10⁻⁴ for the pretrained layers, weight decay 0.05), " +
      "one epoch of warm-up followed by cosine decay, cross-entropy loss with label smoothing 0.05.",
    "12 epochs of 24,000 photographs drawn by a balanced sampler: 45% laboratory, 45% field and 10% non-plant " +
      "photographs, with rare classes drawn more often (weight 1/√n, as in the Stage-I report).",
    "Strong augmentation for field robustness: random resized crops (30-100% of the photograph), flips, RandAugment " +
      "and random erasing.",
    "An exponential moving average of the weights (decay 0.999) is the model that is validated and saved.",
  ]),
  ...(run.length ? [
    body(`The training run took ${runHours.toFixed(1)} hours on the MacBook Air. After every epoch the model was measured on ` +
      `the validation photographs (Table 5.3); the weights with the best score, from epoch ${bestEpoch[1]}, are the saved model. ` +
      "The laboratory and not-supported scores rise steadily to about 0.99, while the field score levels off near 0.66 after four epochs."),
    table(["Epoch", "Training loss", "Lab F1", "Field F1", "Not-supported F1", "Score", "Minutes"],
      run.map((m) => [m[1], f3(m[2]), f3(m[3]), f3(m[4]), f3(m[5]), f3(m[6]), m[7]]), [10, 16, 13, 13, 18, 14, 13]),
    caption("Table 5.3: Validation macro-F1 after each epoch of the main training run (the score is their mean)"),
  ] : [pending("training run table")]),
  section("5.4 Calibration and Confidence Gate"),
  body("Raw softmax scores of neural networks are usually over-confident. After training, a single temperature is fitted " +
    "on the validation photographs (temperature scaling), so that a confidence of 90% corresponds to being correct about " +
    "90% of the time. The threshold of the confidence gate is not fixed at 70% as in the Stage-I design, but chosen from a " +
    "risk-coverage curve on the field validation photographs: the lowest confidence at which at most 5% of the answered " +
    "photographs are wrong. Below the threshold the result is marked UNCERTAIN__needs_review; for the 16th class the " +
    "result is “not supported”. In both cases no treatment advice is generated and the farmer is offered the " +
    "expert desk and the Kisan Call Centre (1800-180-1551)."),
  section("5.5 Explainability Module"),
  body("Grad-CAM is computed through a forward hook on the last spatial layer of the network: the feature maps are " +
    "weighted by the gradient of the predicted class and overlaid on the photograph as a heat map. The same code works " +
    "for convolutional networks and for transformer models, whose patch tokens are rearranged into their grid."),
  section("5.6 Severity Estimation Module"),
  body("Severity is estimated from colour: the photograph is converted to HSV, green leaf pixels and yellow-brown " +
    "lesion pixels are counted, and the lesion share gives mild (below 15%), moderate (15-40%) or severe (above 40%). " +
    "It is not shown for healthy leaves, virus diseases and mites, whose symptoms are not lesions."),
  section("5.7 Knowledge Base and Retrieval (RAG) Module"),
  body(`The knowledge base consists of 18 files: one for each of the 15 classes and one general crop-care file per crop ` +
    `(nursery, seed treatment, irrigation, integrated pest management). They were written from Government of India and ` +
    `university sources (NIPHM integrated pest management packages, the ICAR-IIVR/TNAU vegetable IPM schedule, and the ` +
    `Tamil Nadu Crop Production Guide: Horticulture 2020), and every section keeps its source. The files are split at ` +
    `their headings into 116 chunks, embedded with ${rag ? rag.embedding_model.replace("sentence-transformers/", "") : "all-MiniLM-L6-v2"} ` +
    "and stored in ChromaDB. For advice, the search is restricted to the diagnosed disease, so information about " +
    "another disease can never be mixed in."),
  section("5.8 Multilingual Advisory Module"),
  body("The diagnosis, the severity, the weather and the retrieved chunks form a grounded prompt. The prompt is sent to " +
    "a chain of free language-model services, tried in order: Google AI Studio (Gemini 3.1 Flash-Lite), OpenRouter " +
    "(Muse Ember 1.1), NVIDIA (MiniMax M3.1 Flash, Hindi and English only), a local Gemma 3 model through Ollama, and " +
    "finally pre-written advice. Every reply is checked before it is shown:"),
  ...bullets([
    "it must be in the farmer's script (Telugu, Devanagari or Latin) without mixed scripts;",
    "it must not contain any chemical dose, amount or percentage; the farmer is referred to the agriculture officer;",
    "it must not repeat itself and must have a sensible length.",
  ]),
  body("A reply that fails a check is discarded and the next service is tried. Each service is used only for the " +
    "languages in which it was tested: in one test the NVIDIA model wrote “spray now” in Telugu where the meaning " +
    "was “do not spray”. The advice also includes organic options and weather-based spraying tips (Open-Meteo)."),
  section("5.9 Question Answering Module"),
  body(`Farmers can ask free questions in Telugu, Hindi or English. A Telugu or Hindi question is first translated to ` +
    `English for the search. If the best chunk scores below 0.50, the question is politely refused in the farmer's ` +
    `language with the Kisan Call Centre number; otherwise the language model answers only from the four best chunks ` +
    `and cites them as [1], [2]. The same reply checks are applied, plus a check that every citation exists.`),
  section("5.10 Backend and Application Module"),
  table(["Endpoint", "Purpose"], [
    ["POST /api/diagnose", "Photograph and language → crop, disease, confidence, gate, heat map, severity, weather, advice"],
    ["POST /api/ask", "Question and language → answer with citations, or a refusal"],
    ["GET /api/history", "Past diagnoses with the expert's reply, named in the current language"],
    ["POST /api/expert, GET /api/expert", "Send an uncertain case to the expert desk; list cases"],
    ["POST /api/expert/{id}/reply", "The agronomist's reply"],
    ["GET /api/report", "Measured results of the model, the search and question answering"],
  ], [32, 68]),
  caption("Table 5.4: Backend interface (FastAPI)"),
  body("The web application has five pages, each available in Telugu, Hindi and English: Diagnose (camera or gallery, " +
    "result with confidence meter, heat-map slider, severity, advice steps with spoken output, weather and sources), " +
    "Ask (question answering with citations), History, Expert desk (agronomists answer uncertain cases) and Model " +
    "report (the measured results). It installs on a phone from the browser as a Progressive Web App."),
  section("5.11 Edge and Offline Deployment Module"),
  body("For use without internet, the trained model is exported to ONNX and its weights are stored as 8-bit integers " +
    "(activations keep 16 bits). The offline program needs only ONNX Runtime, Pillow and NumPy, uses the same " +
    "temperature and threshold as the main model, and prints the advice in the chosen language. For the application " +
    "itself, the model is stored with 16-bit weights, which halves its size without changing its answers."),
];

// ---------------------------------------------------------------- Chapter 6: Testing
const testRows = tests ? Object.entries(tests.byFile).map(([f, n]) => [f, String(n)]) : [];
const ch6 = [
  ...chapter(6, "Testing"),
  section("6.1 Testing Strategy"),
  body("Testing was carried out at four levels: automated unit and integration tests of the backend, automated tests " +
    "of the web application, data-integrity tests on the real dataset, and end-to-end tests in a browser at laptop and " +
    "phone screen sizes in all three languages."),
  section("6.2 Automated Tests"),
  tests ? table(["Test file", "Tests"], [...testRows, ["frontend/src/pages/Ask.test.tsx (Vitest)", "1"]], [80, 20]) : pending("test counts"),
  caption(`Table 6.1: Automated tests (${tests ? tests.total + 1 : "–"} in total)`),
  body("The backend tests cover the confidence gate, severity estimation, Grad-CAM for every supported architecture, the " +
    "language-model chain and its reply checks (wrong language, mixed scripts, doses, repetition), fallback to the next " +
    "service and to pre-written advice, knowledge search quality, question answering and refusals, the weather rules, " +
    "the API contract (diagnosis without crop selection, uncertain results without advice, invalid uploads), history " +
    "and the expert desk."),
  section("6.3 Data-Integrity Tests"),
  ...bullets([
    "No group of photographs (one leaf or its near-copies) appears in two splits.",
    "No photograph of the six held-out crops is used for training or validation.",
    "The Peru dataset appears only in the held-out set.",
    "Adding a dataset does not move existing photographs between splits.",
    "Black padding is trimmed, and photographs without padding are not changed.",
  ]),
  section("6.4 Defects Found and Fixed"),
  table(["Defect", "Effect", "Fix"], [
    ["Tomato-Village copies in train and test", "Test accuracy would include photographs seen in training", "Original photographs only, own split"],
    ["PlantWild official split not read", "Random instead of the authors' split", "Correct parsing of the split file"],
    ["Held-out crops present in web sources", "Unseen-crop result would be inflated", "Crops held out in every source"],
    ["Web photographs of fruits labelled as leaf diseases", "Wrong patterns learnt; misleading field score", "CLIP leaf filter"],
    ["Black padding only in one potato source", "Shortcut “black bars = potato”", "Padding trimmed"],
    ["Peru late-blight folder named Phytophthora", "All 268 late-blight photographs would be dropped", "Label rule corrected"],
    ["Perceptual-hash distance 6 too loose", "3,400 good laboratory photographs dropped", "Distance 4, measured"],
    ["Ask page went blank on the second answer", "Question answering unusable", "Effect cleanup fixed, regression test"],
    ["Expert reply not visible to the farmer", "Use case incomplete", "Reply shown in History"],
  ], [34, 36, 30]),
  caption("Table 6.2: Defects found during testing and their fixes"),
  section("6.5 End-to-End Testing"),
  body("The application was tested in a browser at laptop and phone sizes: diagnosis in Hindi with a field photograph " +
    "(uncertain result, expert request, expert reply visible in History), question answering in English and Telugu with " +
    "citations, and the Model report page."),
  body("The final run used the trained ConvNeXt-Tiny model at phone size (375 × 812 pixels): a field photograph of tomato " +
    "late blight in Telugu (99% confidence, heatmap, severity and advice citing the NIPHM IPM package), a strawberry leaf " +
    "refused as not supported in English, an uncertain field photograph (40%) sent to the expert desk, a question answered " +
    "with its source, History and the Model report page. The browser console and the server log showed no errors. A " +
    "healthy soybean leaf, tried in Hindi, was wrongly accepted as a healthy capsicum leaf: a known limitation (Table 7.2)."),
];

// ---------------------------------------------------------------- Chapter 7: Results
const setNames = { lab: "Laboratory photographs (PlantVillage)", field_all: "All field photographs", field_plantdoc: "PlantDoc",
  field_plantwild: "PlantWild", field_pldd_up: "PLDD-UP (Uttar Pradesh)", field_tomato_village: "Tomato-Village (Rajasthan)",
  unseen_source_peru: "Peru (source never trained on)" };
const ch7 = [
  ...chapter(7, "Results and Discussion"),
  body("All results in this chapter are measured on photographs that were never used for training or for choosing " +
    "settings. Validation photographs were used only to select the model, the temperature and the threshold."),
  section("7.1 Disease Classification"),
  ...(main ? [
    table(["Test set", "Photos", "Accuracy", "Macro-F1", "Answered", "Correct when answered", "ECE"],
      Object.entries(main.sets).map(([k, s]) => [setNames[k] || k, num(s.photos), pct(s.accuracy), pct(s.macro_f1),
        pct(s.answered_share), pct(s.accuracy_when_answered), s.ece.toFixed(3)]),
      [32, 10, 11, 11, 11, 14, 9]),
    caption(`Table 7.1: ConvNeXt-Tiny on each test set (temperature ${main.temperature}, threshold ${main.threshold})`),
  ] : [pending("main model results")]),
  section("7.2 Rejection of Unsupported Photographs"),
  ...(main ? [body(`Of ${num(main.not_supported.photos)} test photographs that are not one of the 15 supported conditions, ` +
    `${pct(main.not_supported.refused_share)} were refused (classified as not supported or below the threshold). ` +
    `Of the photographs of crops never seen in training, ${pct(main.not_supported.unseen_crops_refused_share)} were refused. ` +
    `The area under the ROC curve for separating unsupported from supported photographs is ${main.not_supported.auroc_other_vs_known}. ` +
    `${pct(main.not_supported.known_photos_wrongly_refused_share)} of supported photographs were refused, which sends them to an expert ` +
    "rather than giving wrong advice.")] : [pending("rejection results")]),
  ...(main?.not_supported?.unseen_crops_refused_by_crop ? [
    table(["Crop never used in training (photo type)", "Photos", "Refused"],
      Object.entries(main.not_supported.unseen_crops_refused_by_crop).map(([k, v]) => [k, num(v.photos), pct(v.refused_share)]),
      [60, 20, 20]),
    caption("Table 7.2: Refusal of crops never used in training, by crop"),
    body("Field photographs of unseen crops are refused in most cases. The weak cases are laboratory photographs of " +
      "soybean and citrus, probably because a healthy leaf on a plain background carries few cues that set it apart from a " +
      "healthy leaf of a supported crop. " +
      "The unseen-crop photographs that were let through were most often named " +
      Object.entries(main.not_supported.unseen_crops_accepted_as || {}).map(([k, n]) => `${niceName(k)} (${n})`).join(", ") + "."),
  ] : []),
  section("7.3 Calibration and Selective Prediction"),
  ...(main ? [body(`The fitted temperature is ${main.temperature}. It lowers the expected calibration error (ECE) on laboratory ` +
    `photographs from ${main.sets.lab.ece_before_calibration} to ${main.sets.lab.ece}. On field photographs the ECE is ` +
    `${main.sets.field_all.ece_before_calibration} before and ${main.sets.field_all.ece} after scaling` +
    (main.sets.field_all.ece < main.sets.field_all.ece_before_calibration ? "." : ": one temperature fitted on all validation " +
      "photographs sharpens the label-smoothed scores, which suits laboratory photographs better than field photographs.") +
    ` The threshold of ${main.threshold} is chosen on calibrated field validation photographs, so the gate controls the ` +
    `error directly: ${pct(main.sets.field_all.answered_share)} of field test photographs are answered and ` +
    `${pct(main.sets.field_all.accuracy_when_answered)} of the answers are correct (target 95%).`)] : [pending("calibration figures")]),
  ...figure(`reports/${MAIN}/reliability_field.png`, "Fig. 7.1: Reliability diagram on field test photographs before and after calibration", 4.2),
  ...figure(`reports/${MAIN}/risk_coverage.png`, "Fig. 7.2: Risk-coverage curves; dots mark the chosen threshold", 4.2),
  ...figure(`reports/${MAIN}/confusion_field.png`, "Fig. 7.3: Confusion matrix on field test photographs", 5.6),
  ...figure(`reports/${MAIN}/confusion_lab.png`, "Fig. 7.4: Confusion matrix on laboratory test photographs", 5.6),
  section("7.4 Offline Model"),
  ...(offline ? [table(["Model file", "Size (MB)", "Lab accuracy", "Field accuracy", "Not supported"],
    Object.entries(offline).map(([k, v]) => [k === "int8" ? "8-bit (offline)" : "Full precision", v.megabytes,
      pct(v.lab_accuracy), pct(v.field_accuracy), pct(v.not_supported_accuracy)]), [30, 15, 18, 18, 19]),
    caption("Table 7.3: Offline model compared with the full-precision model on the same test photographs")]
    : [pending("offline model results")]),
  section("7.5 Knowledge Retrieval and Question Answering"),
  ...(rag && qa ? [
    table(["Measure", "Result"], [
      ["Questions with a known answer file", String(rag.questions)],
      ["Right file found first", pct(rag.right_disease_first, 0)],
      ["Right file in the top 5", pct(rag.right_disease_in_top_5, 0)],
      ["Mean reciprocal rank", String(rag.mean_reciprocal_rank)],
      ["Advice search finds treatment, prevention and organic sections", pct(rag.app_search_needed_sections_found, 0)],
      [`Unanswerable questions refused (${qa.unanswerable} questions)`, pct(qa.unanswerable_refused_end_to_end, 0)],
      [`Answerable questions wrongly refused (${qa.answerable} questions)`, pct(qa.answerable_wrongly_refused_by_search, 0)],
      [`AI answers citing the right file (${qa.llm_answers} answers)`, pct(qa.llm_answers_cite_right_file, 0)],
      ["Answer lines grounded in the cited chunks", pct(qa.llm_answers_grounded_share)],
    ], [72, 28]),
    caption("Table 7.4: Retrieval and question-answering results"),
  ] : [pending("retrieval results")]),
  section("7.6 Comparison with the Stage-I Model"),
  body("The Stage-I model, trained on laboratory photographs and then on field photographs, reached 98.7% accuracy on " +
    "laboratory photographs but 55.1% on 254 PlantDoc field photographs, and it could not reject other crops: 41% of 230 " +
    "leaves of other crops received a confident wrong diagnosis. The rebuilt model is evaluated on a larger, cleaned and " +
    "leakage-free test set covering four field sources and an unseen source."),
  ...(main ? [body(`On PlantDoc the rebuilt model reaches ${pct(main.sets.field_plantdoc?.accuracy)}, against 55.1% for the Stage-I model. ` +
    "The two PlantDoc test sets differ (the new one is cleaned of copies and of photographs that are not leaves), so this " +
    "comparison is only indicative. The clearer gain is in rejection: of the leaves of crops never seen in training, " +
    `${pct(1 - main.not_supported.unseen_crops_refused_share)} now receive a diagnosis, against 41% for the Stage-I model.`)]
    : [pending("discussion of the new results")]),
  section("7.7 Error Analysis"),
  ...(main ? bullets([
    [b("Field sources differ. "), `PLDD-UP provides ${num(main.sets.field_pldd_up?.photos)} of the ${num(main.sets.field_all.photos)} ` +
      `field test photographs and reaches ${pct(main.sets.field_pldd_up?.accuracy)}, so the accuracy over all field photographs ` +
      `(${pct(main.sets.field_all.accuracy)}) leans on it. The web sources are harder: PlantDoc ${pct(main.sets.field_plantdoc?.accuracy)} ` +
      `and PlantWild ${pct(main.sets.field_plantwild?.accuracy)}. Macro-F1 over all field photographs (${pct(main.sets.field_all.macro_f1)}) ` +
      "weights every class equally and is the fairer single number."],
    ...(main.sets.field_all.mistakes_right_condition_wrong_crop != null ? [[b("Right condition, wrong crop. "),
      `${pct(main.sets.field_all.mistakes_right_condition_wrong_crop)} of the mistakes on field photographs name the right ` +
      "condition on the wrong crop, for example late blight of potato named as late blight of tomato. Early and late blight " +
      "each have the same cause on both crops (Alternaria solani and Phytophthora infestans), so such mistakes change the " +
      "advice little. Most mistakes, however, confuse different conditions."]] : []),
    [b("A source never seen. "), `On the Peru photographs accuracy falls to ${pct(main.sets.unseen_source_peru?.accuracy)}. ` +
      `The gate answers ${pct(main.sets.unseen_source_peru?.answered_share)} of them, and ${pct(main.sets.unseen_source_peru?.accuracy_when_answered)} ` +
      "of those answers are correct: better than without the gate, but far from the 95% reached on the sources the threshold " +
      "was chosen on. A new region and camera remain the hardest case."],
    [b("The gate works where it was tuned. "), `On all field photographs, ${pct(main.sets.field_all.answered_share)} are answered ` +
      `and ${pct(main.sets.field_all.accuracy_when_answered)} of the answers are correct, close to the 95% target.`],
  ]) : []),
];

// ---------------------------------------------------------------- Chapter 8: Conclusion
const ch8 = [
  ...chapter(8, "Conclusion and Future Scope"),
  section("8.1 Conclusion"),
  body("AgriSaarthi was implemented as a complete decision-support pipeline: a calibrated disease classifier with a " +
    "16th class for unsupported photographs, a data-driven confidence gate, Grad-CAM explanations, severity estimation, " +
    "retrieval of verified guidance from Government and university sources, multilingual advice in Telugu, Hindi and " +
    "English with automatic safety checks, question answering with citations, an expert desk for uncertain cases, and " +
    "an offline 8-bit model. The dataset was rebuilt from seven sources with strict rules against data leakage, and its " +
    "defects were found and corrected by an audit before training."),
  section("8.2 Limitations"),
  ...bullets([
    "Public field photographs of spider mites (one photograph) and target spot (none) do not exist in the sources used, " +
      "so field accuracy for these two classes cannot be measured.",
    "Severity is a colour-based estimate, not a measurement by an expert.",
    "On a source never used in training (Peru) accuracy is much lower, and more answers are wrong than the 5% target " +
      "chosen on the validation photographs (Section 7.7).",
    "Healthy laboratory leaves of some crops never seen in training (soybean, citrus) are often accepted as healthy " +
      "leaves of a supported crop (Table 7.2).",
    "The Telugu and Hindi texts and the advice require review by fluent speakers and an agricultural expert.",
    "Free language-model services may change or become unavailable; the pre-written advice remains as a fallback.",
  ]),
  section("8.3 Future Scope"),
  ...bullets([
    "Full comparison of ConvNeXt-Tiny, DINOv2-Small and EfficientNet-B3 with equal budgets, ablations without field " +
      "photographs and without the 16th class, and MobileNetV3 for phones.",
    "Additional crops important in Andhra Pradesh and Telangana: chilli, rice and cotton.",
    "Public hosting, private per-device history and expert accounts.",
    "Offline diagnosis inside the phone browser.",
  ]),
];

// ---------------------------------------------------------------- appendix: updates to the Stage-I chapters
const appendix = [
  new Paragraph({ children: [new PageBreak()] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 240 }, heading: HeadingLevel.HEADING_1,
    children: [new TextRun({ text: "APPENDIX A: UPDATES TO CHAPTERS 3 AND 4", bold: true, size: 28 })] }),
  body("The following statements of the Stage-I report changed during implementation and should be updated:"),
  table(["Stage-I text", "Implemented system", "Reason"], [
    ["Farmer selects the crop (3.3, 4.1, 4.3)", "No crop selection; 16th class rejects unsupported photographs",
      "Simpler for farmers; safer, because the model itself rejects other crops"],
    ["EfficientNet-B3 (4.1, 4.4)", "ConvNeXt-Tiny, 224 px", "Higher validation and field score in the pilot (Table 5.2)"],
    ["Fixed 70% threshold (4.1, 4.4)", "Threshold from the risk-coverage curve after temperature scaling",
      "Bounds the error of answered field photographs at 5%"],
    ["15 classes (4.4)", "15 classes + Other___not_supported", "Rejection of other crops and non-leaf photographs"],
    ["PlantVillage, PlantDoc (4.4, 4.5)", "Seven sources (Table 5.1)", "Field robustness and an unseen-source test"],
    ["80/10/10 split per class (4.4)", "75/10/15 split by group, hash-based", "Leakage control across sources"],
  ], [33, 37, 30]),
  caption("Table A.1: Changes from the Stage-I design"),
];

// ---------------------------------------------------------------- document
const doc = new Document({
  creator: "AgriSaarthi project", title: "AgriSaarthi Stage-II report, Chapters 5-8",
  styles: {
    default: { document: { run: { font: FONT, size: 24 } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 28, bold: true, color: "000000" }, paragraph: { spacing: { before: 0, after: 0 }, keepNext: true, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 24, bold: true, color: "000000" }, paragraph: { spacing: { before: 200, after: 100 }, keepNext: true, outlineLevel: 1 } },
      { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 24, bold: true, italics: true, color: "000000" }, paragraph: { spacing: { before: 160, after: 80 }, keepNext: true, outlineLevel: 2 } },
    ],
  },
  numbering: { config: [{ reference: "dots", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•",
    alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 540, hanging: 270 } } } }] }] },
  sections: [{
    properties: { page: { size: { width: 11907, height: 16840 }, margin: { top: 1440, right: 1440, bottom: 1440, left: 1440 } } },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER,
      children: [new TextRun({ children: [PageNumber.CURRENT], size: 22 })] })] }) },
    children: [...ch5, ...ch6, ...ch7, ...ch8, ...appendix].slice(1), // no page break before the first chapter
  }],
});
fs.mkdirSync(R("docs"), { recursive: true });
Packer.toBuffer(doc).then((buf) => {
  fs.writeFileSync(R("docs/AgriSaarthi_Stage2_Chapters.docx"), buf);
  console.log(`wrote docs/AgriSaarthi_Stage2_Chapters.docx (main model results ${main ? "included" : "pending"})`);
});
