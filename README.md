# AgriSaarthi

A farmer takes a photo of a leaf. AgriSaarthi finds the crop and the disease by itself, says how sure it is,
and explains what to do in Telugu, Hindi or English, with sources. If it is not sure, or the photo is not one of
the leaves it knows, it gives no treatment and offers an expert. Farmers can also ask questions, answered only from
government and university guides.

It knows tomato, potato and capsicum: 15 answers (12 diseases and 3 healthy) plus a 16th answer,
"not supported", for other crops and for photos that are not leaves.

## How it works

```
leaf photo + language (+ town, for the weather)
      |
ConvNeXt-Tiny (our trained model, 16 answers) -> crop + disease + calibrated confidence + Grad-CAM heatmap
      |
"not supported", or confidence below the threshold chosen from data?
      |-- yes -> no treatment; send to the expert desk or call the Kisan Call Centre
      |-- no  -> severity + weather -> search the disease's guide (RAG) -> LLM explains it -> show, read aloud
```

The model finds the disease. RAG finds trusted information. The LLM only explains it in the farmer's language,
and every LLM reply is checked (language, no doses, no repeats) before it is shown.

Four layers, as in the Stage-1 report:
1. **Web app** (`frontend/`, React): Diagnose, Ask, History, Expert desk and Model report pages; installs on a phone.
2. **Backend** (`agrisaarthi/app.py`, FastAPI): one server for the API and the built web app.
3. **Intelligence**: the disease model (`diagnose.py`), knowledge search (`rag.py`), advice and Q&A (`advisor.py`, `qa.py`).
4. **Data**: knowledge files (`knowledge_base/`), history and expert requests (SQLite, `store.py`), trained models (`models/`).

## Run it

**New here, on Windows? Read [START_HERE.md](START_HERE.md)**: clone, start, use, test and train, step by step.

- **Windows:** `git clone` this repository, then double-click `start_windows.bat`. Nothing else has to be installed:
  the first start gets uv (`tools/windows/get_uv.ps1`, checked against its SHA-256), which installs Python 3.11 and
  the exact package versions of the Mac (`requirements-windows.txt`), and it makes `.env` for the API keys.
  `test_windows.bat`, `evaluate_windows.bat` and `train_windows.bat` run the checks, the measurements and the
  training as on the Mac.
- **Mac:** `bash start_mac.sh`

The first start installs everything (10-30 minutes, needs internet) and builds the knowledge search; later starts
take seconds. The browser opens http://localhost:8010 by itself.

The built web app (`frontend/dist`) is committed, so a clone runs without Node.js. After changing `frontend/`,
run `cd frontend && npm run build` and commit `frontend/dist` too.

**The photos are not in git** (about 3 GB, and some sources allow research use only). The app runs without them;
testing, measuring and training need them. They are two files on the private release `data-v1`
(GitHub allows at most 2 GB per file), made by `python tools/pack_data.py release/data`. They hold `data/images`,
`data/manifest.csv`, the base version's photos and lists, the finished full-precision models (`models/runs/*.pt`)
and `test_photos/`. The first start unpacks them from the project folder or Downloads. After changing the data:

```bash
python tools/pack_data.py release/data
gh release upload data-v1 release/data/*.tar --clobber
```

`bash tools/make_zip.sh` still makes a ready-to-run zip for a computer without git (`full` adds the photos).

To open it on a phone on the same Wi-Fi, start it with `python -m agrisaarthi.app --phone` and visit
`http://<your-computer's-IP>:8010`. If another program already uses port 8010, change `port` in `config.yaml`.

### API keys (optional, recommended)

Copy `.env.example` to `.env` and paste your free keys after the `=` signs. Never share this file.
Get them at https://aistudio.google.com/apikey, https://openrouter.ai/keys and https://build.nvidia.com.

The app tries Google AI Studio (Gemini Flash-Lite), then OpenRouter, then NVIDIA, then a local Ollama model.
All of them are free; the models are set in `config.yaml`. Without any of them it shows ready-made advice,
so it always works. For the local model, run `ollama pull gemma3:4b` once and keep Ollama open.

## Data

`python -m agrisaarthi.datasets` downloads the sources, maps their labels to our 16 answers, resizes every photo to
at most 448 px and writes `data/manifest.csv` (one line per photo: file, source, lab/field, label, group, split).

| Source | Photos downloaded | Kind | Licence | Used for |
|---|---|---|---|---|
| PlantVillage | 29,662 (our 15 classes + 300 per other crop disease) | lab | see the source | train, val, test |
| PlantDoc | 2,572 | field (web) | CC BY 4.0 | train, val, test |
| PlantWild | 18,542 | field (web) | CC BY-NC-ND 4.0, research only; never put in git | the authors' own split |
| PLDD-UP (Uttar Pradesh, India) | 15,519 potato | field | CC BY 4.0 | train, val, test |
| Tomato-Village (Rajasthan, India) | 2,103 tomato (4,525 files, of which 2,422 are rotated copies) | field | none stated; research only | train, val, test |
| Peru potato (Cajamarca) | 484 | field | CC BY 4.0 | test only: a source never trained on |
| Imagenette | 3,000 | not plants | see the source | the 16th answer |

After removing copies and photos that are not leaves, 70,129 photos remain: 47,387 for training, 6,292 for
validation, 15,965 for testing and 485 held out (Peru), in `reports/dataset_summary.json`.

PLDD-UP and the Peru set are on Mendeley Data, which asks "are you human" before a download, so download
`EB.zip`, `Healthy.zip`, `LB.zip` from https://data.mendeley.com/datasets/3j4nfkvp2n/1 into `data/raw/pldd_up/`
and `dataset.zip` from https://data.mendeley.com/datasets/kh8xjh2zyh/1 into `data/raw/peru/` by hand first.
A zip that the browser has already unzipped (a folder with the same name) works too.
Many PLDD-UP photos are padded with black bars; they are cut off, because only this potato source has them and the
model could learn "black bars = potato".

**No leaks between training and testing:**
- Photos of one leaf (PlantVillage leaf IDs and camera numbers) share a group, and a group is never split.
- Near-copies across all sources are found with a perceptual hash (at most 4 of 64 bits different) and join one
  group. Groups whose copies carry different labels are dropped (1,170 photos). A group that touches a test photo
  goes to test.
- Tomato-Village ships 7 rotated or flipped copies of 341 photos, and its own split puts copies of one photo in
  train and test. Only the original photo is kept, with our own split.
- Web photos (PlantWild, PlantDoc) labelled with a leaf disease sometimes show the fruit or a drawing. CLIP
  (OpenAI's image-text model) scores how much each photo looks like a leaf; 583 photos below 0.15 were dropped.
  The cut-off was chosen by looking at sample sheets: below it almost all were fruits, tubers and drawings.
- Six crops (soybean, squash, strawberry, orange, raspberry, blueberry) are never trained on in any source. Their
  photos test whether "not supported" also works for crops the model has never seen.
- `pytest` checks all of this on the real manifest.

## Train and measure (on a MacBook)

On an M4 MacBook Air with 16 GB, the ConvNeXt-Tiny run (12 epochs of 24,000 photos) took 5.9 hours.

```bash
python -m agrisaarthi.datasets      # about 1 hour the first time (downloads), about a minute later
bash tools/train_on_mac.sh convnext_tiny   # the main model, about 6 hours; safe to stop and start again
python -m agrisaarthi.model publish models/runs/convnext_tiny.pt models/convnext_tiny.pt   # 16-bit copy for the app
python -m agrisaarthi.offline make  # the small 8-bit model, checked on the same test photos
python -m agrisaarthi.rag           # build the knowledge search
python -m agrisaarthi.rag test      # measure the search
python -m agrisaarthi.qa test 12    # measure questions and answers (12 real AI answers)
pytest -q && (cd frontend && npm test)
```

`bash tools/train_on_mac.sh` with no model name trains three candidates with the same photos and budget (12 epochs of 24,000 photos):
ConvNeXt-Tiny, DINOv2-Small and EfficientNet-B3. The one with the best validation score becomes the main model;
the test photos only report results. Then the main model is trained on lab photos only and without the 16th
answer, to show what each choice adds, and MobileNetV3-Large is trained as a small phone model.
`tools/pilot.sh` is the short trial (3 epochs of 6,000 photos) that was run first; it chose ConvNeXt-Tiny
(`reports/pilot.log`), so only ConvNeXt-Tiny has had the full run so far. The full comparison is the next step.
Each is measured by `python -m agrisaarthi.evaluate`, which also
- fits a temperature on the validation photos, so "90% sure" means right about 90% of the time;
- chooses the safety threshold from a risk-coverage curve on field validation photos (at most 5% wrong answers);
- measures each test set on its own (lab, each field source, the unseen source, unseen crops) and writes charts.

`python -m agrisaarthi.evaluate compare` puts all models in one table: `reports/comparison.md`.
A Colab notebook for a GPU is in `notebooks/train_colab.ipynb` (`python tools/make_colab_notebook.py` rewrites it).

Disk space: about 26 GB while building the data (the downloads are 18 GB); about 7 GB once `data/raw/` is deleted.

## Files

| File | What it does |
|---|---|
| `config.yaml` | All settings: model, training, threshold, LLM order |
| `agrisaarthi/datasets.py` | Downloads the sources, maps labels, finds near-copies, makes leak-free splits |
| `agrisaarthi/model.py`, `train.py` | The models and their training (balanced lab/field sampling, EMA) |
| `agrisaarthi/evaluate.py` | Calibration, threshold, accuracy, F1, ECE, AUROC, charts, comparison table |
| `agrisaarthi/diagnose.py` | Prediction, confidence gate, Grad-CAM, severity |
| `agrisaarthi/rag.py` | Stores and searches the knowledge base; `test` measures the search |
| `agrisaarthi/advisor.py` | LLM with fallbacks, and checks on its reply |
| `agrisaarthi/qa.py` | Farmers' questions answered from the knowledge base, with citations; `test` measures it |
| `agrisaarthi/weather.py` | Weather and simple spraying rules |
| `agrisaarthi/store.py` | Diagnosis history and the expert desk (SQLite) |
| `agrisaarthi/offline.py` | Small 8-bit model that needs no internet |
| `agrisaarthi/app.py` | Backend: the API and the web app |
| `frontend/` | The web app (React, TypeScript, Tailwind), installable on a phone |
| `knowledge_base/` | One file per disease, one general file per crop, each with its sources, and the ready-made advice |
| `tools/train_on_mac.sh` | Trains and measures every model, one after another |
| `tests/`, `frontend/src/**/*.test.tsx` | Automatic checks |

## Results

Every number is measured on photos never used in training. Details and charts are in `reports/`.

### Rebuilt model (16 answers, lab + field photos)

ConvNeXt-Tiny, 12 epochs (best validation score at epoch 10), temperature 0.80, threshold 0.79.
From `reports/convnext_tiny/metrics.json`; charts in the same folder and on the app's Model report page.

| Test set | Photos | Accuracy | Macro-F1 | Answered | Correct when answered |
|---|---|---|---|---|---|
| Lab (PlantVillage) | 3,449 | 99.0% | 99.1% | 99.2% | 99.3% |
| All field photos | 2,944 | 88.1% | 65.0% | 86.0% | 95.0% |
| PlantDoc (web) | 163 | 58.9% | 54.1% | 65.6% | 69.2% |
| PlantWild (web) | 438 | 58.7% | 62.2% | 56.6% | 78.6% |
| PLDD-UP (Uttar Pradesh) | 2,284 | 95.9% | 95.8% | 93.3% | 98.1% |
| Tomato-Village (Rajasthan) | 59 | 84.8% | 80.8% | 78.0% | 100.0% |
| Peru (never trained on) | 484 | 52.7% | 57.0% | 53.9% | 72.8% |

- PLDD-UP is most of the field test photos, so "all field photos" leans on it; macro-F1 is the fairer number.
- Not supported: 94.6% of 9,572 photos refused; crops never trained on 91.2% refused (AUROC 0.984). Healthy lab
  leaves of soybean and citrus are the weak spot: they are often taken for a healthy potato or capsicum leaf.
- 9.6% of supported photos are refused, which sends them to an expert instead of giving advice.
- Calibration error on field photos (ECE) 0.049.
- Offline 8-bit model: 28.8 MB instead of 111.4 MB, with the same accuracy (lab 99.0%, field 88.1%).
- Speed on the Mac's CPU: about 190 ms per photo (27.8 million parameters).

### Base version (before the rebuild, for comparison)

Trained on lab photos, then field practice; 15 answers, the farmer chose the crop.

| | After lab photos only | After field practice |
|---|---|---|
| Lab photos: accuracy | 98.8% | 98.7% |
| Lab photos: macro F1 | 98.4% | 98.7% |
| Field photos: accuracy | 26.4% | 55.1% |
| Field photos: accuracy when advice is given | 55.3% | 73.9% |
| Field photos: sent to an expert | 85.0% | 45.7% |

Test size: 2,315 lab photos and 254 field photos (PlantDoc). Other crops were the base version's weak point:
of 230 leaves from 11 other crops, 41% got a confident wrong diagnosis. The 16th answer is the fix.

### Knowledge search (RAG)

116 chunks from 18 knowledge files: 15 disease files and 3 general crop-care files (nursery, seed treatment,
irrigation, IPM basics, whitefly and aphids). Sources: NIPHM's national IPM packages (Government of India), the IIVR/TNAU
vegetable IPM schedule, Tamil Nadu's state *Crop Production Guide: Horticulture 2020* (Directorate of Horticulture
with TNAU), and two university fact sheets. Measured with 50 farmer-style questions in `tests/retrieval_questions.yaml`
(30 about diseases, 20 about general crop care; `python -m agrisaarthi.rag test`):

| | Result |
|---|---|
| Right file found first (all 50) | 78% |
| Right file found first: disease questions / general questions | 73% / 85% |
| Right file in the top 5 | 100% |
| Mean reciprocal rank | 0.86 |
| App's search finds "Treatment now", "Prevention" and "Organic options" | 45 of 45 |

The misses are look-alike diseases (early blight and target spot, late blight and leaf mold). Before the general
files were added, disease questions found the right file first 77% of the time; the general files now sometimes
come first because they share words like "whitefly" or "nursery".
For advice, the app searches only inside the diagnosed disease's file and gives the AI all of it (6-7 sections,
about 250 words), most relevant first. Taking only the top 4 or 5 sections missed "Prevention" or the state guide
for some diseases. A larger search model
(Qwen3-Embedding-0.6B) found the right disease first just as often, but was about 20 times slower, so the small
all-MiniLM-L6-v2 model is kept. Because the app searches inside the diagnosed disease only, these misses cannot
mix up advice between diseases.

### Questions and answers (RAG Q&A)

`qa.answer(question, language, label=None)` answers a farmer's question in Telugu, Hindi or English.
A Telugu or Hindi question is first translated to English by the AI, because the search model knows English.
If even the best chunk scores below `qa.min_score` (0.50), the farmer is politely sent to the Kisan Call Centre
(1800-180-1551) and the AI is not asked. Otherwise the AI answers from the 4 best chunks only, cites them as
[1], [2], and its reply gets the same checks as the advice plus a citation check. It may also answer NO_ANSWER.

The threshold was chosen from data: 67 questions, of which 17 are not in the knowledge base (rice, cotton, wheat,
mango, loans, prices, weather). Answerable questions scored 0.45 to 0.79, unanswerable ones 0.20 to 0.48.
`python -m agrisaarthi.qa test 12` (12 real AI answers in English, saved in `reports/qa_metrics.json`):

| | Result |
|---|---|
| Unanswerable questions refused | 17 of 17 (100%) |
| Answerable questions wrongly refused | 2 of 50 (4%): the short "What is IPM?" and "neem for whitefly" |
| AI answers that cite a chunk from the right file | 12 of 12 |
| Answer lines grounded in the chunks they cite | 94% |

Grounding is checked with a simple rule: a line counts as grounded when it cites a chunk, at least 60% of its
important words appear in that chunk, and every number in it appears there too. It is strict: one of the two
lines it flagged was a fair paraphrase; the other added "hot weather" from the question, not the guide.

## Safety choices

- **No chemical doses.** The official guides are old and some listed products may no longer be allowed.
  The app sends the farmer to the agriculture officer, and rejects any LLM reply that contains a dose.
- **No treatment when unsure.** Below the threshold chosen from data (at most 5% wrong answers on field validation
  photos), or for "not supported", the app gives no advice and offers the expert desk and the Kisan Call Centre.
- **Questions outside the knowledge base are refused,** in the farmer's language, with the Kisan Call Centre number.
- **LLM replies are checked** for the right language, mixed scripts, length, repetition and citations. A bad reply is
  dropped and the next model is tried.
- **Each online model is used only in languages where it was tested.** NVIDIA's model once wrote "spray now" in Telugu
  when it meant "do not spray", so it is used only for Hindi and English.
- **Photos stay on this computer.** LLM services only receive the disease, severity, weather and knowledge text.

## Known limits

- Field photos are much harder than lab photos; published models score about 30-60% on PlantDoc. Our results are
  reported per field source so that one easy source cannot hide a hard one.
- On a source never trained on (Peru) accuracy drops to 52.7%, and 27% of the answers given there are wrong, above
  the 5% target: the threshold holds only for photos like those it was chosen on.
- No field dataset has target spot, so field accuracy for it cannot be measured.
- The Q&A threshold was chosen and measured on the same 67 questions, so real questions may do a little worse.
  Very short questions score lower and may be refused.
- Severity is a rough estimate from colour. It is not shown for virus diseases and mites.
- Telugu and Hindi text must be checked by a fluent speaker, and the advice by an agriculture expert.
