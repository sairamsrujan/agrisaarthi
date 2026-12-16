# AgriSaarthi: start here

AgriSaarthi is a final-year project. A farmer takes a photo of a leaf, and AgriSaarthi finds the crop and the
disease by itself, says how sure it is, and explains what to do in **Telugu, Hindi or English**, with the source
of the advice. If it is not sure, or the photo is not a leaf it knows, it gives no treatment and offers an expert
instead. Farmers can also ask questions, which are answered only from government and university guides.

It knows **tomato, potato and capsicum**: 15 answers (12 diseases and 3 healthy) plus a 16th answer,
"not supported", for other crops and for photos that are not leaves.

This repository has the app, the trained model it uses, the knowledge base, the measured results, the documents
(report, paper, viva slides) and the scripts to test, measure and train again. The training and test photos
(about 3 GB) are too big for git: they are two separate downloads (step 5), needed only to test, measure or train.

---

## 1. Run it on Windows

**You need:** Windows 10 or 11, a GitHub account, internet for the first start, and about 12 GB of free disk space.
Nothing else: Python and every package are installed by the first start, inside the project folder.

### Step 1: get access

The repository is private. The owner adds your GitHub account; accept the invitation from the e-mail GitHub sends
you (or at https://github.com/sairamsrujan/agrisaarthi/invitations).

### Step 2: install Git (once)

Download Git for Windows from https://git-scm.com/download/win and install it, keeping every default choice.

### Step 3: get the project

Press the Windows key, type `cmd`, press Enter, and run:

```
git clone https://github.com/sairamsrujan/agrisaarthi.git C:\AgriSaarthi
```

The first time, a window asks you to sign in to GitHub: choose "Sign in with your browser".
You get the folder `C:\AgriSaarthi`. A short place matters, because Windows refuses very long file paths.

### Step 4: start, and put in your own API keys

1. Open `C:\AgriSaarthi` and double-click **`start_windows.bat`**.
2. The first start opens a file called **`.env`** in Notepad. The app uses free online AI models to write the advice
   in the farmer's language; paste your own free keys right after the `=` signs (no spaces, no quotes) and save
   with **Ctrl+S**:

   | Line in .env | Where to get the free key | Needed? |
   |---|---|---|
   | `GOOGLE_API_KEY=` | https://aistudio.google.com/apikey (sign in with Google, "Create API key") | the main one |
   | `OPENROUTER_API_KEY=` | https://openrouter.ai/keys | backup |
   | `NVIDIA_API_KEY=` | https://build.nvidia.com | backup |

   Without any key the app still works fully; the advice is then the ready-made text instead of AI-written text.
   Keep `.env` to yourself: never share it or upload it anywhere (git leaves it out by itself).
3. Meanwhile the first start installs Python 3.11 and the packages, at exactly the versions used on the Mac
   (about 1-2 GB download, 10-30 minutes), then builds the knowledge search (a minute).
   Later starts take a few seconds.
4. The browser opens **http://localhost:8010**. If it says it cannot connect yet, wait a little and press **F5**.
5. To stop AgriSaarthi, close the black window. After changing `.env`, start it again.

### Step 5: the photos (only to test, measure or train)

1. Signed in to GitHub, open https://github.com/sairamsrujan/agrisaarthi/releases/tag/data-v1
2. Download **`agrisaarthi_data_1.tar`** (1.9 GB) and **`agrisaarthi_data_2.tar`** (1.0 GB). Leave them in
   Downloads (or put them in `C:\AgriSaarthi`).
3. Double-click `start_windows.bat` (or any of the scripts in section 3). It unpacks both by itself
   (about 97,000 files, 5-10 minutes, once) and then deletes the downloaded files.

They hold the dataset photos and its list, the demo photos (`test_photos\`) and the full-precision model.

### Getting updates

When the project changes, open `cmd` and run:

```
cd /d C:\AgriSaarthi
git pull
```

Without Git you can also use the green **Code** button on GitHub > **Download ZIP**, but then you have to download
it again for every change.

---

## 2. Use the app

The app has five pages (the menu at the top or bottom of the screen).

- **Diagnose**: press "Choose from gallery" (or take a photo on a phone), pick a leaf photo, press
  "Check this leaf". You do not choose the crop: the model finds it. You get:
  - the crop and disease, and the confidence next to the line "needed for advice" (79%);
  - a heatmap slider that shows where the model looked;
  - a rough severity estimate, the weather (type a town) and simple spraying rules;
  - the advice in numbered steps, with its source and which AI wrote it; "Listen" reads it aloud.
  - Below 79%, or for "not supported", there is no treatment: "Send to expert" and the Kisan Call Centre
    number (1800-180-1551) instead.
- **Ask**: type a question (or press an example). The answer comes only from the guides, with its source.
  Questions the guides cannot answer are politely refused.
- **History**: earlier diagnoses on this computer, and the expert's replies.
- **Expert desk**: the questions sent to an expert; type a reply and send it (it then shows in History).
- **Model report**: the measured accuracy and the charts.

The language buttons switch everything between English, తెలుగు (Telugu) and हिन्दी (Hindi).

**Photos to try:** after step 5, `test_photos\` has photos the model never trained on, sorted by what they show
(lab photos, field photos, "not sure", "not supported", a region never seen, known mistakes).
`test_photos\HOW_TO_TEST.txt` explains each folder, and the right answer is in each file name.
`docs\Demo_Script_and_Checklist.md` is a 10-minute demo, step by step. Before step 5, any leaf photo from a
phone or the internet works too.

**On a phone on the same Wi-Fi:** open a command window in the folder (click the address bar of the
`C:\AgriSaarthi` window, type `cmd`, press Enter) and run:

```
.venv\Scripts\python -m agrisaarthi.app --phone
```

Allow it when Windows Firewall asks, then open `http://<this laptop's IP address>:8010` on the phone
(`ipconfig` shows the IP address, under "IPv4 Address").

**Without internet:** the diagnosis always runs on the laptop. A small 8-bit copy of the model even works
without PyTorch:

```
set PYTHONUTF8=1
.venv\Scripts\python -m agrisaarthi.offline test_photos\2_field_photos\tomato__early_blight__plantdoc_1.jpg te
```

(`te` = Telugu, `hi` = Hindi, `en` = English.)

---

## 3. Test, measure and train again

Double-click these in the `C:\AgriSaarthi` folder. Each opens a black window; read it when it ends.
They need the photos (step 5); if they are missing, the window says where to get them.

| Script | What it does | Time on a laptop |
|---|---|---|
| `test_windows.bat` | The automatic checks (pytest): no photo is in both training and testing, the safety rules, the API | a few minutes |
| `evaluate_windows.bat` | Measures the trained model again on the 15,965 test photos, exactly as on the Mac; results go to `reports\convnext_tiny\` and the Model report page | about 30-60 minutes |
| `train_windows.bat` | Trains the model again from the start, exactly as on the Mac (same photos, same settings in `config.yaml`: 12 epochs of 24,000 photos), then measures it | probably 2-3 days on the processor |

About training:
- It can be stopped (close the window) and started again: it continues after the last finished epoch.
- Keep the laptop plugged in, and set **Sleep: Never** (Settings > System > Power) while it trains.
- **NVIDIA graphics card?** Double-click `tools\windows\use_nvidia_gpu.bat` once first. Training then uses
  the card and takes hours instead of days. If the card cannot be used, it puts everything back as it was.
- The new model replaces `models\runs\convnext_tiny.pt`. The app keeps using its own model until you copy the
  new one over, from a command window in the folder:
  ```
  .venv\Scripts\python -m agrisaarthi.model publish models\runs\convnext_tiny.pt models\convnext_tiny.pt
  .venv\Scripts\python -m agrisaarthi.offline make
  ```
- `train_windows.bat efficientnet_b3` trains another model (also `dinov2_small` or `mobilenet_v3_large`).

**Will the numbers be the same as on the Mac?** Measuring the same model (`evaluate_windows.bat`) gives the
same results, except the speed, and perhaps a photo or two that sit right on the edge. Training again follows
exactly the same steps, but a different computer gives slightly different random choices and rounding, so the
new model's results will be close to the Mac's, not identical to the last decimal.

---

## 4. How the project works

```
leaf photo + language (+ town, for the weather)
      |
ConvNeXt-Tiny (our trained model, 16 answers) -> crop + disease + calibrated confidence + heatmap (Grad-CAM)
      |
"not supported", or confidence below the threshold chosen from data (79%)?
      |-- yes -> no treatment; send to the expert desk or call the Kisan Call Centre
      |-- no  -> severity + weather -> search the disease's guide (RAG) -> AI explains it -> show, read aloud
```

The **model** finds the disease. **RAG** (retrieval-augmented generation: a search over the guides) finds trusted
information. The **AI language model** only explains that information in the farmer's language, and every reply
is checked (right language and script, no chemical doses, no repeats) before it is shown.

Four layers:
1. **Web app** (`frontend\`, React and TypeScript): the five pages; it can be installed on a phone.
2. **Backend** (`agrisaarthi\app.py`, FastAPI): one server for the API and the web app.
3. **Intelligence**: the disease model (`diagnose.py`), the knowledge search (`rag.py`), the advice and
   questions (`advisor.py`, `qa.py`), the weather (`weather.py`).
4. **Data**: the guides (`knowledge_base\`), history and expert requests (SQLite, `store.py`), the trained
   models (`models\`).

**The model.** ConvNeXt-Tiny (27.8 million parameters), pretrained on ImageNet and trained here for 12 epochs
of 24,000 photos on lab and field photos together. Each epoch draws 45% lab photos, 45% field photos and 10%
non-plant photos, and rare classes more often, so the many lab photos do not drown out the field photos. The
saved model is a running average of the weights (EMA). A short trial of three candidates with the same budget
chose ConvNeXt-Tiny over EfficientNet-B3 (the Stage-1 model) and DINOv2-Small (`reports\pilot.log`).

**Honest confidence.** After training, a temperature (0.80) is fitted on validation photos, so "90% sure"
means right about 90% of the time. The threshold (79%) is the lowest confidence at which at most 5% of the
answered field validation photos were wrong.

**The advice.** The app searches only inside the diagnosed disease's guide and gives the AI all of it
(6-7 sections). The free AI services are tried in order: Google AI Studio (Gemini Flash-Lite), OpenRouter,
NVIDIA (Hindi and English only: in a test its Telugu said "spray now" instead of "do not spray"), a local
Ollama model if installed, and finally the ready-made advice, so there is always an answer. The models are
set in `config.yaml`; free models change often, so a different free model may be needed later.

**Safety choices.**
- No chemical doses: the app sends the farmer to the agriculture officer, and rejects any AI reply with a dose.
- No treatment when unsure, or for "not supported".
- Questions outside the guides are refused, in the farmer's language, with the Kisan Call Centre number.
- Photos stay on the laptop; the AI services receive only the disease, severity, weather and guide text.

---

## 5. The data

`data\images\` holds the dataset (every photo resized to at most 448 pixels), and `data\manifest.csv` lists each
photo once: file, source, lab or field, label, group and split (train, val or test). Training and testing read
only these two.

| Source | Photos | Kind | Licence |
|---|---|---|---|
| PlantVillage | 29,662 | lab (one leaf, plain background) | see the source |
| PlantDoc | 2,572 | field (web photos) | CC BY 4.0 |
| PlantWild | 18,542 | field (web photos) | CC BY-NC-ND 4.0, research only |
| PLDD-UP (Uttar Pradesh, India) | 15,519 potato | field | CC BY 4.0 |
| Tomato-Village (Rajasthan, India) | 2,103 tomato | field | none stated; research only |
| Peru potato (Cajamarca) | 484 | field; test only, never trained on | CC BY 4.0 |
| Imagenette | 3,000 | not plants (for the 16th answer) | see the source |

After removing copies and photos that are not leaves, 70,129 photos remain: 47,387 for training, 6,292 for
validation, 15,965 for testing and 485 held out (Peru).

**No photo is in both training and testing:** photos of one leaf share a group that is never split;
near-copies across all sources are found with a perceptual hash and join one group; six crops (soybean, squash,
strawberry, citrus, raspberry, blueberry) and the whole Peru source are never trained on, to test "not
supported" and new regions honestly. `test_windows.bat` checks this on the real manifest.

**Please do not share these photos further or upload them anywhere:** PlantWild and Tomato-Village allow
research use only. They are in the private downloads so the training can be repeated; never add them to git.

Not included: the original downloads (18 GB, in the Mac's `data\raw\`). They are needed only to build the
dataset from nothing (`python -m agrisaarthi.datasets`, see `README.md`); training and testing do not need them.
`data\plantvillage\` is the Stage-1 version's photos, which some checks use. Windows cannot handle very long
file names, so 50 web photos with paths over 140 characters were renamed in the downloads (and in their manifest);
the photos themselves are the same.

---

## 6. Results

Every number is measured on photos never used in training (`reports\convnext_tiny\metrics.json`).

| Test set | Photos | Accuracy | Macro-F1 | Correct when it answers |
|---|---|---|---|---|
| Lab (PlantVillage) | 3,449 | 99.0% | 99.1% | 99.3% |
| All field photos | 2,944 | 88.1% | 65.0% | 95.0% |
| PlantDoc (web) | 163 | 58.9% | 54.1% | 69.2% |
| PlantWild (web) | 438 | 58.7% | 62.2% | 78.6% |
| PLDD-UP (Uttar Pradesh) | 2,284 | 95.9% | 95.8% | 98.1% |
| Tomato-Village (Rajasthan) | 59 | 84.8% | 80.8% | 100.0% |
| Peru (never trained on) | 484 | 52.7% | 57.0% | 72.8% |

- PLDD-UP is most of the field test photos, so "all field photos" leans on it; macro-F1 is the fairer number.
- "Not supported": 94.6% of 9,572 such photos refused; crops never trained on 91.2% refused (AUROC 0.984).
  Weak spot: healthy soybean and citrus lab leaves are often taken for healthy potato or capsicum.
- 9.6% of supported photos are refused, which sends them to an expert instead of giving advice.
- The offline 8-bit model is 28.8 MB instead of 111.4 MB, with the same accuracy.
- Knowledge search: the right guide first for 78% of 50 farmer-style questions, in the top 5 for all of them.
- Questions: all 17 questions the guides cannot answer were refused; 2 of 50 answerable ones were wrongly refused.

**Known limits:** field photos are much harder than lab photos; on a source never trained on (Peru) accuracy
drops to 52.7%; severity is a rough estimate from colour; the Telugu and Hindi texts need checking by fluent
speakers and the advice by an agriculture expert before real use.

---

## 7. What is in this folder

| Folder or file | What it is |
|---|---|
| `start_windows.bat` | Starts the app (first time: installs everything) |
| `test_windows.bat`, `evaluate_windows.bat`, `train_windows.bat` | Check, measure, train again (section 3) |
| `.env` | Your own API keys, made by the first start (section 1); git never uploads it |
| `config.yaml` | All settings: model, training, threshold, the AI services and their order |
| `agrisaarthi\` | The Python code: backend, model, training, evaluation, advice, questions |
| `frontend\` | The web app's code; `frontend\dist\` is the built app that the backend serves |
| `models\` | `convnext_tiny.pt` (the app's model, 16-bit), `convnext_tiny_int8.onnx` (offline), the Stage-1 EfficientNet models, and after step 5 `runs\convnext_tiny.pt` (full precision, used by the measurements) |
| `data\` | After step 5, the dataset (section 5); after you use the app, also your history (`agrisaarthi.db`) |
| `knowledge_base\` | One guide per disease and per crop, with their sources, and the ready-made advice |
| `reports\` | The measured results and charts of every model |
| `docs\` | Stage-2 report, IEEE paper draft, viva slides, demo script, translation review sheet |
| `test_photos\` | After step 5, demo photos the model never trained on |
| `tests\` | The automatic checks |
| `tools\` | Helper scripts (Mac training, packing the photo downloads, report building) and `tools\windows\` (setup, uv, NVIDIA) |
| `README.md` | The full technical description, with every measurement |
| `Project Stage-1.docx` | The Stage-1 report |

---

## 8. If something goes wrong

| Problem | What to do |
|---|---|
| "Windows protected your PC" | More info > Run anyway. |
| `git` is not recognized | Install Git (step 2), then open a new `cmd` window. |
| "Repository not found" when cloning | Accept the invitation first (step 1), and sign in with the GitHub account that was invited. |
| "Installing failed" | Check the internet and start again; it retries from the beginning. Some office or college networks block downloads: try a phone hotspot. |
| Errors about long file names | Move the folder to `C:\AgriSaarthi` and start again. |
| "Unpacking the photos failed" | Free some disk space (10 GB) and start again. If a download was cut off, delete it and download it again. |
| "This needs the photos" although you downloaded them | Both parts are needed. A file renamed by the browser, like `agrisaarthi_data_1 (1).tar`, is fine. |
| The browser cannot connect | Wait a little and press F5; the first start takes longer. Read the black window for errors. |
| "Port 8010 in use" | Another copy is running: close it, or change `port` in `config.yaml` (then open that port in the browser). |
| Advice is always "ready-made" | Check the keys in `.env` (no spaces or quotes), save it, and start the app again. A free AI service can also be busy for a while. |
| Antivirus warns about `uv.exe` | `tools\windows\uv.exe` is uv by Astral (https://github.com/astral-sh/uv), the tool that installs Python and the packages; the first start downloads it from there and checks it. |
| Start everything fresh | Delete the `.venv` folder; the next start installs again. Delete `data\agrisaarthi.db` to clear the history. |
| `git pull` says your changes would be overwritten | You changed a project file. `git stash` puts your change aside, then `git pull` works. |

**On a Mac** instead: clone it the same way, copy `.env.example` to `.env` for the keys, and run `bash start_mac.sh`
(it needs Python 3.11 or uv). With the GitHub CLI, `gh release download data-v1 -R sairamsrujan/agrisaarthi` gets
the photos into the folder.
