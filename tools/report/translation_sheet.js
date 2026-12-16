// Writes docs/translation_review.csv: every Telugu and Hindi text the app can show, next to the English, for a
// fluent speaker to check. Opens in Excel.   cd tools/report && node translation_sheet.js
const fs = require("fs");
const path = require("path");
const ROOT = path.resolve(__dirname, "../..");

// 1. Screen words: the TEXT object in frontend/src/i18n.tsx (a plain object literal)
const tsx = fs.readFileSync(path.join(ROOT, "frontend/src/i18n.tsx"), "utf8");
const start = tsx.indexOf("const TEXT = ") + "const TEXT = ".length;
const end = tsx.indexOf("\n} as const;", start) + 2;
const TEXT = new Function(`return ${tsx.slice(start, end)}`)();

// 2. Advice: disease names and advice phrases in knowledge_base/advice.yaml (read with Python's yaml, already installed)
const { execSync } = require("child_process");
const advice = JSON.parse(execSync(`"${path.join(ROOT, ".venv/bin/python")}" -c "import json, yaml; ` +
  `print(json.dumps(yaml.safe_load(open('knowledge_base/advice.yaml', encoding='utf-8'))))"`, { cwd: ROOT, encoding: "utf8" }));

const rows = [["Where", "Key", "English", "Telugu", "Hindi", "Telugu OK? (yes/no)", "Hindi OK? (yes/no)", "Correction"]];
const text = (v) => (Array.isArray(v) ? v.join(" | ") : String(v ?? ""));
for (const key of Object.keys(TEXT.en)) {
  rows.push(["App screen", key, text(TEXT.en[key]), text(TEXT.te[key] ?? "(missing: shows English)"),
    text(TEXT.hi[key] ?? "(missing: shows English)"), "", "", ""]);
}
for (const [label, d] of Object.entries(advice.diseases)) {
  rows.push(["Disease name", label, d.name.en, d.name.te, d.name.hi, "", "", ""]);
}
for (const [key, p] of Object.entries(advice.phrases)) {
  rows.push(["Advice sentence", key, p.en, p.te, p.hi, "", "", ""]);
}
const csv = rows.map((r) => r.map((c) => `"${String(c).replace(/"/g, '""')}"`).join(",")).join("\r\n");
fs.mkdirSync(path.join(ROOT, "docs"), { recursive: true });
fs.writeFileSync(path.join(ROOT, "docs/translation_review.csv"), "﻿" + csv); // BOM: Excel reads Telugu correctly
console.log(`wrote docs/translation_review.csv: ${rows.length - 1} texts`);
