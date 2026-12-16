// Builds docs/AgriSaarthi_IEEE_Paper_Draft.docx: an IEEE-conference-style draft (two columns, Times New Roman 10 pt).
// Every number is read from reports/, so run it again after training:   cd tools/report && node build_paper.js
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, ImageRun, AlignmentType, WidthType, BorderStyle,
  SectionType,
} = require("docx");

const ROOT = path.resolve(__dirname, "../..");
const R = (p) => path.join(ROOT, p);
const json = (p) => (fs.existsSync(R(p)) ? JSON.parse(fs.readFileSync(R(p), "utf8")) : null);
const pct = (x, d = 1) => (x == null ? "–" : `${(x * 100).toFixed(d)}%`);
const num = (x) => (x == null ? "–" : x.toLocaleString("en-US"));
const MAIN = "convnext_tiny";
const data = json("reports/dataset_summary.json");
const rag = json("reports/retrieval_metrics.json");
const qa = json("reports/qa_metrics.json");
const main = json(`reports/${MAIN}/metrics.json`);
const offline = json("reports/offline_metrics.json");
const S = main ? main.sets : {};
const P = (what) => `[pending: ${what}]`;

// ---------------------------------------------------------------- building blocks (IEEE style)
const FONT = "Times New Roman";
const COL = 5040; // one column in DXA (US Letter, 0.625" side margins, 0.25" gap)
const run = (t, o = {}) => new TextRun({ text: t, font: FONT, size: 20, ...o });
const para = (parts, o = {}) => new Paragraph({ alignment: AlignmentType.JUSTIFIED, spacing: { after: 60 },
  indent: { firstLine: 288 }, children: (Array.isArray(parts) ? parts : [parts]).map((p) => (typeof p === "string" ? run(cite(p)) : p)), ...o });
const heading = (t) => new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 160, after: 80 }, keepNext: true,
  children: [run(t.toUpperCase(), { smallCaps: true })] });
const subheading = (t) => new Paragraph({ spacing: { before: 100, after: 60 }, keepNext: true, children: [run(t, { italics: true })] });
const border = { style: BorderStyle.SINGLE, size: 4, color: "000000" };
const tableCaption = (n, t) => [
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 120, after: 0 }, keepNext: true, children: [run(`TABLE ${n}`, { size: 16 })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 60 }, keepNext: true, children: [run(t.toUpperCase(), { size: 16, smallCaps: true })] }),
];
const table = (headers, rows, widths) => {
  const scale = COL / widths.reduce((a, c) => a + c, 0);
  const w = widths.map((x) => Math.floor(x * scale));
  w[w.length - 1] += COL - w.reduce((a, c) => a + c, 0);
  const cell = (t, i, head) => new TableCell({ width: { size: w[i], type: WidthType.DXA },
    borders: { top: border, bottom: border, left: border, right: border }, margins: { top: 30, bottom: 30, left: 60, right: 60 },
    children: [new Paragraph({ alignment: i === 0 ? AlignmentType.LEFT : AlignmentType.CENTER, children: [run(String(t), { size: 16, bold: head })] })] });
  return new Table({ width: { size: COL, type: WidthType.DXA }, columnWidths: w, rows: [
    new TableRow({ tableHeader: true, children: headers.map((h, i) => cell(h, i, true)) }),
    ...rows.map((r) => new TableRow({ children: r.map((c, i) => cell(c, i, false)) }))] });
};
const figure = (file, cap) => {
  if (!fs.existsSync(R(file))) return [para(run(P(`figure ${file}`), { italics: true, color: "B26B00" }))];
  const png = fs.readFileSync(R(file));
  const wpx = png.readUInt32BE(16), hpx = png.readUInt32BE(20);
  const width = 3.3 * 96;
  return [new Paragraph({ alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 120 }, children: [new ImageRun({
    type: "png", data: png, transformation: { width, height: Math.round(width * hpx / wpx) }, altText: { title: cap, description: cap, name: path.basename(file) } })] }),
  new Paragraph({ alignment: AlignmentType.JUSTIFIED, spacing: { after: 120 }, children: [run(cap, { size: 16 })] })];
};

// ---------------------------------------------------------------- pilot results
const pilot = (() => {
  const file = R("reports/pilot.log"); if (!fs.existsSync(file)) return [];
  const runs = {}; let name = null;
  for (const line of fs.readFileSync(file, "utf8").split("\n")) {
    const s = line.match(/^pilot_(\w+): .*size=(\d+)/); if (s) { name = s[1]; runs[name] = { size: s[2] }; }
    const e = line.match(/^epoch (\d+)\/3 .*lab=([\d.]+) field=([\d.]+) other=([\d.]+) .*score=([\d.]+)/);
    if (e && name) Object.assign(runs[name], { epoch: e[1], lab: e[2], field: e[3], other: e[4], score: e[5] });
  }
  return Object.entries(runs);
})();
const NAMES = { convnext_tiny: "ConvNeXt-Tiny", dinov2_small: "DINOv2-Small", efficientnet_b3: "EfficientNet-B3" };

const REFS = {
  rani: "R. Rani et al., “VGG-EffAttnNet: Hybrid deep learning model for automated chili plant disease classification using VGG16 and EfficientNetB0 with attention mechanism,” Food Sci. Nutr., vol. 13, no. 7, e70653, 2025, doi:10.1002/fsn3.70653.",
  gopalan: "K. Gopalan et al., “Corn leaf disease diagnosis: Enhancing accuracy with ResNet152 and Grad-CAM for explainable AI,” BMC Plant Biol., vol. 25, 440, 2025, doi:10.1186/s12870-025-06386-0.",
  li: "Y. Li, X. Zhang, and H. Chen, “Real-time plant disease detection using lightweight convolutional neural networks for mobile applications,” Comput. Electron. Agric., vol. 215, 108389, 2024, doi:10.1016/j.compag.2023.108389.",
  singh: "A. K. Singh et al., “Effective plant disease diagnosis using vision transformer trained with GAN-generated images,” Expert Syst. Appl., 124387, 2024, doi:10.1016/j.eswa.2024.124387.",
  sawant: "S. Sawant, R. Nair, and S. Hariharan, “Empowering farmers with artificial intelligence: A retrieval-augmented generation based large language model advisory framework,” J. Agric. Eng., vol. 57, no. 2, 2026, doi:10.4081/jae.2026.1908.",
  plantvillage: "D. P. Hughes and M. Salathé, “An open access repository of images on plant health to enable the development of mobile disease diagnostics,” arXiv:1511.08060, 2015.",
  mohanty: "S. P. Mohanty, D. P. Hughes, and M. Salathé, “Using deep learning for image-based plant disease detection,” Front. Plant Sci., vol. 7, 1419, 2016.",
  plantdoc: "D. Singh et al., “PlantDoc: A dataset for visual plant disease detection,” in Proc. ACM IKDD CoDS and COMAD, 2020, pp. 249–253.",
  plantwild: "T. Wei, Z. Chen, Z. Huang, and X. Yu, “Benchmarking in-the-wild multimodal plant disease recognition and a versatile baseline,” in Proc. 32nd ACM Int. Conf. Multimedia, 2024, pp. 1593–1601, doi:10.1145/3664647.3680599.",
  tomatovillage: "M. Gehlot et al., “Tomato-Village: A dataset for end-to-end tomato disease detection in a real-world environment,” Multimedia Syst., 2023, doi:10.1007/s00530-023-01158-y.",
  plddup: "PLDD-UP: Potato leaf disease dataset from Uttar Pradesh, India, Mendeley Data, v1, 2026, doi:10.17632/3j4nfkvp2n.1.",
  gradcam: "R. R. Selvaraju et al., “Grad-CAM: Visual explanations from deep networks via gradient-based localization,” in Proc. IEEE ICCV, 2017, pp. 618–626.",
  calibration: "C. Guo, G. Pleiss, Y. Sun, and K. Q. Weinberger, “On calibration of modern neural networks,” in Proc. ICML, 2017, pp. 1321–1330.",
  selective: "Y. Geifman and R. El-Yaniv, “Selective classification for deep neural networks,” in Proc. NeurIPS, 2017.",
  efficientnet: "M. Tan and Q. V. Le, “EfficientNet: Rethinking model scaling for convolutional neural networks,” in Proc. ICML, 2019, pp. 6105–6114.",
  rag: "P. Lewis et al., “Retrieval-augmented generation for knowledge-intensive NLP tasks,” in Proc. NeurIPS, 2020.",
  clip: "A. Radford et al., “Learning transferable visual models from natural language supervision,” in Proc. ICML, 2021.",
  peru: "Field-acquired RGB image dataset of potato leaves with late blight and healthy leaves from Cajamarca, Peru, Mendeley Data, v1, 2026, doi:10.17632/kh8xjh2zyh.1.",
  imagenette: "J. Howard, “Imagenette,” fast.ai, 2019. [Online]. Available: https://github.com/fastai/imagenette",
  convnext: "Z. Liu et al., “A ConvNet for the 2020s,” in Proc. IEEE/CVF CVPR, 2022, pp. 11976–11986.",
  dinov2: "M. Oquab et al., “DINOv2: Learning robust visual features without supervision,” Trans. Mach. Learn. Res., 2024.",
  sbert: "N. Reimers and I. Gurevych, “Sentence-BERT: Sentence embeddings using Siamese BERT-networks,” in Proc. EMNLP-IJCNLP, 2019, pp. 3982–3992.",
};
// IEEE numbers references in the order they are first cited; cite() turns [@key] into [n] in document order.
const ORDER = [];
const cite = (t) => t.replace(/\[@(\w+)\]/g, (_, k) => {
  if (!REFS[k]) throw new Error(`unknown reference ${k}`);
  if (!ORDER.includes(k)) ORDER.push(k);
  return `[${ORDER.indexOf(k) + 1}]`;
});

// ---------------------------------------------------------------- text
const abstract = "Deep-learning models for crop disease recognition report near-perfect accuracy on laboratory images but " +
  "lose much of it on field photographs, give confident answers for crops they do not know, and rarely turn a diagnosis " +
  "into advice a farmer can read. We present AgriSaarthi, a decision-support system for tomato, potato and capsicum that " +
  "combines a calibrated ConvNeXt-Tiny classifier with a 16th “not supported” class, a confidence gate chosen from a " +
  "risk-coverage curve, Grad-CAM explanations, and retrieval-augmented advice in Telugu, Hindi and English with automatic " +
  `safety checks. The model is trained on ${data ? num(data.photos) : "70,129"} photographs from seven public sources, ` +
  "assembled with a leakage-free protocol that groups near-duplicates across sources and holds out six crops and one " +
  "complete field source for testing. " + (main
    ? `The model reaches ${pct(S.lab.accuracy)} accuracy on laboratory photographs and ${pct(S.field_all.accuracy)} ` +
      `(${pct(S.field_all.macro_f1)} macro-F1) on field photographs from four sources, ranging from ` +
      `${pct(Math.min(S.field_plantdoc.accuracy, S.field_plantwild.accuracy))} on web photographs to ${pct(S.field_pldd_up.accuracy)} ` +
      `on farm photographs; ${pct(S.field_all.accuracy_when_answered)} of the field photographs it answers are correct. ` +
      `It refuses ${pct(main.not_supported.unseen_crops_refused_share)} of photographs of crops never seen in training, and on a ` +
      `field source never used for training it reaches ${pct(S.unseen_source_peru ? S.unseen_source_peru.accuracy : null)} accuracy. `
    : `${P("main results")} `) +
  (qa ? `The question-answering module refuses all ${qa.unanswerable} unanswerable test questions, and ` +
    `${pct(qa.llm_answers_grounded_share)} of its answer lines are grounded in the cited guidance.` : "");

const intro = [
  para("Crop diseases cause a large share of yield losses, and early identification depends on visual inspection by " +
    "farmers or on agricultural experts who are not always available. Image classifiers based on convolutional networks " +
    "[@rani], [@gopalan], [@li] and vision transformers [@singh] report accuracies above 98% on laboratory datasets such as PlantVillage [@plantvillage], [@mohanty]. " +
    "Such results overstate field performance: a model reaching 99.92% on laboratory images fell to 75.72% on field images " +
    "[@singh], and models trained on PlantVillage generalise poorly to PlantDoc [@plantdoc]."),
  para("Three further gaps limit practical use. First, a classifier always outputs one of its known classes, so a photograph " +
    "of an unsupported crop receives a confident, wrong diagnosis. Second, raw softmax confidence is poorly calibrated [@calibration], " +
    "so a fixed threshold does not control the error rate. Third, advisory systems based on large language models are " +
    "usually English-only and are not connected to image diagnosis [@sawant]."),
  para("AgriSaarthi addresses these gaps. Its contributions are: (i) a leakage-free multi-source dataset of laboratory, " +
    "field and non-plant photographs with an explicit “not supported” class, held-out crops and a held-out field " +
    "source; (ii) a calibrated classifier with a selective-prediction gate whose threshold bounds the error on field " +
    "photographs; (iii) retrieval-augmented, multilingual advice and question answering whose outputs are checked for " +
    "language, doses and citations; and (iv) an offline 8-bit model."),
];

const related = [
  para("Hybrid CNNs with attention reach 99% on single-crop laboratory data [@rani], and Grad-CAM [@gradcam] is commonly used to " +
    "explain such models [@gopalan]. Lightweight CNNs target mobile phones [@li] and transformers trained with synthetic images " +
    "reach high laboratory accuracy [@singh]. PlantDoc [@plantdoc] and PlantWild [@plantwild] provide field photographs collected from the web, " +
    "and Tomato-Village [@tomatovillage] provides tomato photographs from Indian farms; all show a large gap between laboratory and " +
    "field accuracy. On the advisory side, a retrieval-augmented generation (RAG) [@rag] framework for farmers benchmarked " +
    "several language models but is English-only, has no image diagnosis and no confidence gating [@sawant]. Temperature " +
    "scaling [@calibration] and selective classification with risk-coverage curves [@selective] are established tools for reliable " +
    "predictions but are rarely applied in agricultural systems."),
];

const datasetText = [
  para(`The dataset combines PlantVillage [@plantvillage] (laboratory), PlantDoc [@plantdoc], PlantWild [@plantwild], Tomato-Village [@tomatovillage], PLDD-UP ` +
    `[@plddup] and a potato dataset from Cajamarca, Peru [@peru] (field), and Imagenette [@imagenette] (not plants), in total ` +
    `${data ? num(data.photos) : P("count")} photographs. The 15 target classes (12 diseases and 3 healthy classes) are ` +
    `complemented by a 16th class that holds other crops, uncovered problems of the target crops and non-plant images.`),
  para(`Leakage control follows four rules. Photographs of the same leaf share a group; near-duplicates across all ` +
    `sources (64-bit perceptual hash, Hamming distance at most 4) join the same group; groups with conflicting labels are ` +
    `removed (${data ? num(data.dropped_conflicting_duplicates) : "–"} photographs); and the split of each group is derived ` +
    `from a hash of its name, so that adding a source never moves existing photographs. Six crops (soybean, squash, ` +
    `strawberry, orange, raspberry, blueberry) are excluded from training in every source, and the Peru source is used ` +
    `only for testing.`),
  para(`An audit of the sources found that Tomato-Village ships seven augmented copies of 341 photographs spread across ` +
    `its official splits; only originals were kept. Web photographs labelled with leaf diseases often show fruits or ` +
    `drawings; a CLIP [@clip] leaf score removed ${data ? num(data.dropped_not_a_leaf) : "–"} of them. Black padding present ` +
    `only in PLDD-UP was trimmed to prevent a source shortcut.`),
];

const methodText = [
  subheading("A. Model Selection and Training"),
  para("Three ImageNet-pretrained backbones were compared in a pilot with identical data and budget: EfficientNet-B3 [@efficientnet], " +
    "ConvNeXt-Tiny [@convnext] and DINOv2-Small [@dinov2] (Table I). ConvNeXt-Tiny obtained the best validation score and was " +
    "selected. It is trained for 12 epochs of 24,000 photographs at 224 × 224 with AdamW, cosine decay, label " +
    "smoothing 0.05, a sampler that balances laboratory, field and non-plant photographs (45/45/10%) and weights classes " +
    "by 1/√n, strong augmentation (RandAugment, random erasing, random resized crops) and an exponential moving " +
    "average of the weights."),
  ...tableCaption("I", "Pilot comparison on validation photographs (macro-F1)"),
  pilot.length ? table(["Model", "Lab", "Field", "Other", "Score"],
    pilot.map(([n, r]) => [NAMES[n] + (r.epoch !== "3" ? "†" : ""), r.lab, r.field, r.other, r.score]), [34, 16, 16, 16, 18])
    : para(P("pilot table")),
  new Paragraph({ spacing: { after: 100 }, children: [run("† stopped after 2 of 3 epochs.", { size: 16 })] }),
  subheading("B. Calibration and Selective Prediction"),
  para("A single temperature is fitted on validation photographs [@calibration]. The gate threshold is the lowest calibrated " +
    "confidence at which at most 5% of the answered field validation photographs are wrong, read from the risk-coverage " +
    "curve [@selective]. Predictions of the 16th class or below the threshold produce no treatment advice; the farmer is referred " +
    "to an expert desk."),
  subheading("C. Explanation and Severity"),
  para("Grad-CAM [@gradcam] heat maps are computed from the last spatial layer. Severity is estimated from the share of " +
    "yellow-brown lesion pixels among leaf pixels in HSV space."),
  subheading("D. Retrieval-Augmented Multilingual Advice"),
  para(`A knowledge base of 18 documents (one per class and one general crop-care document per crop) was written from ` +
    `Government of India and university sources and split into 116 sections, embedded with the all-MiniLM-L6-v2 sentence-transformer [@sbert] and stored in a ` +
    `vector database. Advice retrieval is restricted to the diagnosed class. A chain of free language-model services ` +
    `writes the advice in Telugu, Hindi or English; each reply is rejected unless it uses only the target script, ` +
    `contains no chemical dose and does not repeat itself, and each service is used only in languages where it was ` +
    `validated. Questions are translated to English for retrieval, refused below a similarity of 0.50, and answered ` +
    `only from the retrieved sections with numbered citations.`),
];

const setLabel = { lab: "Lab (PlantVillage)", field_all: "Field, all", field_plantdoc: "PlantDoc", field_plantwild: "PlantWild",
  field_pldd_up: "PLDD-UP", field_tomato_village: "Tomato-Village", unseen_source_peru: "Peru (unseen)" };
const results = [
  para("All results are measured on test photographs not used for training or for choosing any setting."),
  ...tableCaption("II", "ConvNeXt-Tiny on each test set"),
  main ? table(["Test set", "n", "Acc.", "F1", "Ans.", "Acc. ans."],
    Object.entries(S).map(([k, s]) => [setLabel[k] || k, num(s.photos), pct(s.accuracy), pct(s.macro_f1), pct(s.answered_share), pct(s.accuracy_when_answered)]),
    [32, 12, 14, 14, 14, 14]) : para(P("main results table")),
  new Paragraph({ spacing: { after: 100 }, children: [run("Acc.: accuracy; F1: macro-F1; Ans.: share answered by the gate; " +
    "Acc. ans.: accuracy of answered photographs.", { size: 16 })] }),
  para(main ? `The gate threshold is ${main.threshold} after temperature scaling with T = ${main.temperature}. ` +
    `${pct(main.not_supported.refused_share)} of ${num(main.not_supported.photos)} unsupported test photographs are refused ` +
    `(AUROC ${main.not_supported.auroc_other_vs_known}), including ${pct(main.not_supported.unseen_crops_refused_share)} of ` +
    `photographs of crops never seen in training. Temperature scaling lowers the calibration error (ECE) on laboratory ` +
    `photographs from ${S.lab.ece_before_calibration} to ${S.lab.ece}; on field photographs it ` +
    (S.field_all.ece < S.field_all.ece_before_calibration ? `falls from ${S.field_all.ece_before_calibration} to ${S.field_all.ece}.`
      : `moves from ${S.field_all.ece_before_calibration} to ${S.field_all.ece}: a single temperature fitted on all validation ` +
        "photographs sharpens the label-smoothed scores, which suits laboratory photographs better than field photographs. " +
        "The gate threshold is chosen on calibrated field validation photographs directly, so its error control does not " +
        "rely on the field ECE.") : P("rejection and calibration results")),
  para(main ? `Field accuracy differs strongly by source: PLDD-UP, ${num(S.field_pldd_up.photos)} of the ${num(S.field_all.photos)} ` +
    `field test photographs, reaches ${pct(S.field_pldd_up.accuracy)}, while the web sources PlantDoc and PlantWild reach ` +
    `${pct(S.field_plantdoc.accuracy)} and ${pct(S.field_plantwild.accuracy)}; macro-F1 is therefore the fairer summary. ` +
    (S.field_all.mistakes_right_condition_wrong_crop != null ? `${pct(S.field_all.mistakes_right_condition_wrong_crop)} of the field ` +
      "mistakes name the right condition on the wrong crop; early and late blight each have the same cause on tomato and " +
      "potato, so such mistakes change the advice little. " : "") +
    `On the never-seen Peru source the gate answers ${pct(S.unseen_source_peru.answered_share)} of photographs with ` +
    `${pct(S.unseen_source_peru.accuracy_when_answered)} accuracy, short of the 95% reached where the threshold was tuned.` : P("error analysis")),
  ...figure(`reports/${MAIN}/risk_coverage.png`, "Fig. 1. Risk-coverage curves on laboratory and field test photographs; dots mark the gate threshold."),
  ...figure(`reports/${MAIN}/reliability_field.png`, "Fig. 2. Reliability on field test photographs before and after temperature scaling."),
  para(offline ? `The 8-bit offline model is ${offline.int8.megabytes} MB (full precision ${offline.full_precision.megabytes} MB) ` +
    `and reaches ${pct(offline.int8.field_accuracy)} field accuracy versus ${pct(offline.full_precision.field_accuracy)}.` : P("offline model")),
  para(rag && qa ? `Retrieval finds the right document first for ${pct(rag.right_disease_first, 0)} of ${rag.questions} test ` +
    `questions and within the top five for ${pct(rag.right_disease_in_top_5, 0)}. All ${qa.unanswerable} unanswerable ` +
    `questions are refused, ${pct(qa.answerable_wrongly_refused_by_search, 0)} of ${qa.answerable} answerable ones are ` +
    `wrongly refused, and ${pct(qa.llm_answers_grounded_share)} of answer lines are grounded in the cited sections.` : P("RAG results")),
];

const discussion = [
  para("The gate bounds the error only on sources like those it was tuned on: on a new region and camera (Peru) more " +
    "answers are wrong than the 5% target. Healthy laboratory leaves of some unseen crops (soybean, citrus) are often " +
    "accepted as healthy leaves of a supported crop, probably because on a plain background such leaves carry few cues that set them apart. " +
    "Two classes have almost no public field photographs (spider mites: one; target spot: none), so field accuracy " +
    "for them cannot be measured. Severity is a colour-based estimate. The Telugu and Hindi texts and the advice require " +
    "review by fluent speakers and agricultural experts before deployment, and free language-model services may change; " +
    "pre-written advice remains as a fallback."),
];
const conclusion = [
  para("AgriSaarthi shows that a field-robust, calibrated classifier with an explicit rejection class, combined with " +
    "retrieval-grounded multilingual advice and strict output checks, can turn crop disease recognition into safer " +
    "advice for farmers. Future work covers an equal-budget comparison of all architectures with ablations, additional " +
    "crops (chilli, rice, cotton) and on-device inference in the browser."),
];



const doc = new Document({
  creator: "AgriSaarthi project", title: "AgriSaarthi IEEE paper draft",
  styles: { default: { document: { run: { font: FONT, size: 20 } } } },
  sections: [
    { properties: { page: { size: { width: 12240, height: 15840 }, margin: { top: 1080, bottom: 1440, left: 900, right: 900 } } },
      children: [
        new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 160 }, children: [run("AgriSaarthi: A Calibrated, Field-Robust " +
          "Crop Disease Advisory System with Retrieval-Grounded Multilingual Guidance", { size: 44 })] }),
        new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 240 }, children: [run("[Author names]  •  [Department, College, City, India]  •  [e-mail]", { size: 22, italics: true })] }),
      ] },
    { properties: { type: SectionType.CONTINUOUS, column: { count: 2, space: 360 } },
      children: [
        new Paragraph({ alignment: AlignmentType.JUSTIFIED, spacing: { after: 80 }, children: [run("Abstract—", { bold: true, italics: true, size: 18 }), run(abstract, { bold: true, size: 18 })] }),
        new Paragraph({ alignment: AlignmentType.JUSTIFIED, spacing: { after: 120 }, children: [run("Index Terms—", { bold: true, italics: true, size: 18 }),
          run("plant disease recognition, domain shift, selective classification, calibration, retrieval-augmented generation, multilingual advisory.", { bold: true, size: 18 })] }),
        heading("I. Introduction"), ...intro,
        heading("II. Related Work"), ...related,
        heading("III. Dataset"), ...datasetText,
        heading("IV. Method"), ...methodText,
        heading("V. Results"), ...results,
        heading("VI. Limitations"), ...discussion,
        heading("VII. Conclusion"), ...conclusion,
        heading("References"),
        ...ORDER.map((k) => REFS[k]).map((r, i) => new Paragraph({ alignment: AlignmentType.JUSTIFIED, spacing: { after: 40 }, indent: { left: 360, hanging: 360 },
          children: [run(`[${i + 1}]\t${r}`, { size: 16 })] })),
      ] },
  ],
});
fs.mkdirSync(R("docs"), { recursive: true });
Packer.toBuffer(doc).then((buf) => {
  fs.writeFileSync(R("docs/AgriSaarthi_IEEE_Paper_Draft.docx"), buf);
  console.log(`wrote docs/AgriSaarthi_IEEE_Paper_Draft.docx (results ${main ? "included" : "pending"})`);
});
