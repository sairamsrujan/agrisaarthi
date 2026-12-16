# AgriSaarthi: viva demo script and checklist

About 10 minutes. Every photo named here is in `test_photos/`, and every one is a test photo the model never
trained on. `test_photos/demo_photos.csv` lists what the model answers for each.

## The day before

- [ ] Run `bash start_mac.sh` (or `start_windows.bat`) once, so the first-start installs and the knowledge-search build are done.
- [ ] `.env` holds your free API keys (Google AI Studio first). Without keys or internet the app still works with the ready-made advice.
- [ ] Open every page once: Diagnose, Ask, History, Expert desk, Model report. Check the Report page shows ConvNeXt-Tiny.
- [ ] `test_photos/` is on the laptop you will present on: the zip from `bash tools/make_zip.sh` has it (git does not).
- [ ] Try the offline model once (step 8 below).
- [ ] Optional: `pytest -q` (57 tests) and `cd frontend && npm test`.
- [ ] Have these open: the Stage-2 report, the paper draft, the slides, and this page.

## One hour before

- [ ] Laptop charged and plugged in; other heavy apps closed.
- [ ] App running, browser at http://localhost:8010, language set to English.
- [ ] Internet on (for the AI-written advice); the phone hotspot as a backup.
- [ ] Clear old test entries from History if you want a clean list: stop the app and delete `data/agrisaarthi.db`. The app makes a new one on start.

## The demo

**1. The problem (30 seconds).** Lab models reach 99% but fail on real farm photos, give confident answers for crops they
do not know, and speak only English. AgriSaarthi answers only when it is sure, refuses what it does not know, and explains
in Telugu, Hindi or English from government guides.

**2. A field photo in Telugu.** Switch to తెలుగు. Choose `2_field_photos/tomato__early_blight__plantdoc_1.jpg`.
- Point at: crop and disease found by the model itself (no crop to choose); confidence 90% against the line "needed for
  advice 79%".
- Drag the heatmap slider: it shows where the model looked. Say it is a check, not a proof: on some field photos it
  also looks at other leaves.
- Severity estimate, then the advice: numbered steps, the source (NIPHM IPM package) and "written by" (which free AI wrote it).
- Press "వినండి" (Listen).

**3. The same in Hindi.** Switch to हिन्दी, choose `2_field_photos/potato__late_blight__pldd_up_1.jpg` (98%), a photo from
an Uttar Pradesh farm.

**4. When it is not sure.** Switch to English, choose `3_not_sure_ask_expert/potato__early_blight__pldd_up_1.jpg`.
- Confidence 75%, below 79%: no treatment, "Send to expert" and the Kisan Call Centre number.
- Say: its top guess is even right, but a wrong treatment costs a farmer money, so below the threshold it asks an expert.
- Press "Send to expert". Open **Expert desk**, type a reply and send it. Open **History**: the reply is shown there.

**5. Not supported.** Choose `4_not_supported/not_a_plant__imagenette_1.jpg`, then
`4_not_supported/not_supported__strawberry_leaf__plantdoc_3.jpg`. Both are refused. Strawberry was never used in training.
Say: the Stage-I model gave a confident wrong diagnosis to 41% of other crops; now 91% of unseen crops are refused.

**6. Ask a question.** Open **Ask**, press "Which potato varieties resist late blight?": the answer cites its source. Then
type an unrelated question ("Who won the cricket match?"): it is politely refused, because nothing in the guides answers it.

**7. Model report.** Explain the numbers honestly:
- Lab 99.0%. Field 88.1% overall, but PLDD-UP is most of the field test photos. The web sources are harder: PlantDoc 58.9%
  and PlantWild 58.7%.
- With the gate, 95.0% of the field answers it gives are correct (target 95%).
- Peru, a source never trained on: 52.7%. New regions and cameras are the hardest case.
- Calibration: a confidence of 90% means right about 90% of the time (field ECE 0.049).
- Charts: risk-coverage (how the threshold was chosen), reliability, confusion matrices.

**8. Offline.** Turn the internet off, then in a terminal:

```bash
.venv/bin/python -m agrisaarthi.offline test_photos/2_field_photos/tomato__early_blight__plantdoc_1.jpg te
```

The 29 MB 8-bit model gives the same answers as the full model (lab 99.0%, field 88.1%) without PyTorch or the internet.
On Windows use `.venv\Scripts\python` instead of `.venv/bin/python`.

**9. Limits, if asked.** Open `test_photos/6_known_mistakes/`: healthy soybean leaves taken for healthy potato or capsicum, a
right disease on the wrong crop (late blight is one pathogen on both tomato and potato), a Peru late-blight leaf taken for healthy.

## Questions the panel may ask

| Question | Short answer |
|---|---|
| Why ConvNeXt-Tiny and not EfficientNet-B3 from Stage-I? | A pilot with the same data and budget: ConvNeXt-Tiny had the best validation score (0.825, against 0.804 for EfficientNet-B3 after 2 of its 3 epochs and 0.695 for DINOv2-Small) and the best field score. Newer designs hold up better on field photos. |
| How do you know the test photos were not seen in training? | Near-copies across all sources are grouped by perceptual hash and a group is never split; six crops and the whole Peru source are never trained on; `pytest` checks it on the real data. |
| Why is field accuracy lower than lab? | Field photos have backgrounds, several leaves and bad light. The published results on PlantDoc are similar. That is why the gate and the expert desk exist. |
| What are temperature and threshold? | Temperature makes the confidence honest (calibration). The threshold is the lowest confidence where at most 5% of the answered field validation photos were wrong. |
| What does the AI language model do? Can it give a wrong treatment? | It only rewrites the retrieved government guidance in the farmer's language. Every reply is checked: right script, no chemical doses, no repeats. If it fails, the ready-made advice is shown. |
| What if there is no internet? | The diagnosis runs on the laptop; advice falls back to the ready-made text; the offline 8-bit model needs neither PyTorch nor the internet. |
| Are the Telugu and Hindi texts correct? | They are being reviewed by fluent speakers (docs/translation_review.csv); the advice needs an agriculture expert's review before real use. |
| What is next? | Full comparison of three models with ablations, MobileNetV3 for phones; chilli, rice and cotton; public hosting; offline in the phone browser. |

## If something goes wrong

| Problem | Fix |
|---|---|
| Advice is slow or shows "ready-made advice" | The free AI service is busy or offline; the ready-made advice is correct and checked. Carry on. |
| "Port 8010 in use" | Another copy is running: close it, or change `port` in `config.yaml`. |
| Page blank after an update | Reload with Cmd+Shift+R (Ctrl+Shift+R on Windows). |
| Report page has no charts | `reports/convnext_tiny/` is missing: run `python -m agrisaarthi.evaluate models/runs/convnext_tiny.pt` on the Mac. |
