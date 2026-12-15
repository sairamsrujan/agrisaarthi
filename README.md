# AgriSaarthi

A farmer uploads a leaf photo. AgriSaarthi finds the likely disease and explains what to do in
Telugu, Hindi or English. If it is not sure, it gives no treatment and suggests an expert.

Crops: tomato, potato and capsicum (15 classes: 12 problems and 3 healthy).

## How it works

```
leaf photo + crop + language
      |
EfficientNet-B3 (our trained model) -> disease + confidence + Grad-CAM heatmap
      |
confidence 70% or more, and same crop as chosen?
      |-- no  -> no advice, suggest an expert
      |-- yes -> search the knowledge base (RAG) -> LLM writes the advice -> show and read aloud
```

The model finds the disease. RAG finds trusted information. The LLM only explains it in the farmer's language.

## Run it

```bash
source .venv/bin/activate
python -m agrisaarthi.app
```

Open http://localhost:8010. To open it on a phone on the same Wi-Fi, add `--phone` and visit
`http://<your-computer's-IP>:8010`. If another program already uses port 8010, change `port` in `config.yaml`.

### API keys (optional, recommended)

Open `.env` and paste your free keys after the `=` signs. Never share this file.
Get them at https://aistudio.google.com/apikey, https://openrouter.ai/keys and https://build.nvidia.com.

The app tries Google AI Studio (Gemini Flash-Lite), then OpenRouter, then NVIDIA, then a local Ollama model.
All of them are free; the models are set in `config.yaml`.
The chosen OpenRouter model works with OpenRouter's strictest privacy setting (zero data retention). Without any of them it shows
ready-made advice, so it always works. For the local model, run `ollama pull gemma3:4b` once and keep Ollama open.

## Set it up on a new computer

```bash
uv venv --python 3.11 .venv
source .venv/bin/activate
uv pip install -r requirements.txt

git clone --depth 1 https://github.com/spMohanty/PlantVillage-Dataset.git data/plantvillage
# Keep only the Tomato, Potato and Pepper folders inside data/plantvillage/raw/color
git clone --depth 1 https://github.com/pratikkayal/PlantDoc-Dataset.git data/plantdoc

python -m agrisaarthi.prepare_data    # split the lab photos 80/10/10
python -m agrisaarthi.train           # train on lab photos (about 2 hours on an M4 Mac)
python -m agrisaarthi.field split     # remove duplicate field photos, keep 25% for the test
python -m agrisaarthi.field train     # practise on field photos
python -m agrisaarthi.evaluate        # accuracy on lab photos, saved in reports/
python -m agrisaarthi.field test      # accuracy on field photos
python -m agrisaarthi.rag             # build the knowledge search
python -m agrisaarthi.qa test 12      # measure questions and answers (12 real AI answers)
python -m agrisaarthi.offline make    # make the small offline model
pytest -q                             # check everything
```

## Files

| File | What it does |
|---|---|
| `config.yaml` | All settings: threshold, model, LLM order |
| `agrisaarthi/prepare_data.py` | Splits photos so one leaf is never in both train and test |
| `agrisaarthi/model.py`, `train.py` | The disease model and its training |
| `agrisaarthi/evaluate.py` | Accuracy, F1, confusion matrix, calibration |
| `agrisaarthi/field.py` | Practice and testing on real field photos |
| `agrisaarthi/diagnose.py` | Prediction, confidence gate, Grad-CAM, severity |
| `agrisaarthi/rag.py` | Stores and searches the knowledge base; `test` measures the search |
| `agrisaarthi/advisor.py` | LLM with fallbacks, and checks on its reply |
| `agrisaarthi/qa.py` | Farmers' questions answered from the knowledge base, with citations; `test` measures it |
| `agrisaarthi/weather.py` | Weather and simple spraying rules |
| `agrisaarthi/offline.py` | Small 8-bit model that needs no internet |
| `agrisaarthi/app.py`, `static/index.html` | Backend and web page |
| `knowledge_base/` | One file per disease, one general file per crop (`general_*.md`), each with its sources, and the ready-made advice |
| `tests/` | Automatic checks |

## Results

Measured on photos the model never saw in training. Details and charts are in `reports/`.

| | After lab photos only | After field practice (final) |
|---|---|---|
| Lab photos: accuracy | 98.8% | 98.7% |
| Lab photos: macro F1 | 98.4% | 98.7% |
| Field photos: accuracy | 26.4% | 55.1% |
| Field photos: accuracy when advice is given | 55.3% | 73.9% |
| Field photos: sent to an expert | 85.0% | 45.7% |

Test size: 2,315 lab photos and 254 field photos. The 12 MB offline model scores 98.7% on the lab photos.

To measure the model from before field practice, add `lab`: `python -m agrisaarthi.evaluate lab`.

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
- **No advice below 70% confidence,** or when the photo does not match the chosen crop.
- **Questions outside the knowledge base are refused,** in the farmer's language, with the Kisan Call Centre number.
- **LLM replies are checked** for the right language, mixed scripts, length and repetition. A bad reply is dropped and the next model is tried.
- **Each online model is used only in languages where it was tested.** NVIDIA's model once wrote "spray now" in Telugu
  when it meant "do not spray", so it is used only for Hindi and English.
- **Photos stay on this computer.** LLM services only receive the disease, severity, weather and knowledge text.

## Known limits

- On real field photos about 1 in 4 pieces of advice is for the wrong disease. Use one clear leaf per photo.
- It knows only tomato, potato and capsicum (15 classes). It always picks one of these 15, even for a photo of something else.
  In a test with 56 pictures that are not leaves (wallpapers, flowers, balls), each tried with all 3 crops, it refused
  156 of 168 times but gave advice 12 times (7%), for example "tomato leaf curl virus" for a blue wallpaper.
  Leaves of other crops are a bigger problem: of 230 leaves from 11 other crops (apple, corn, grape, soybean and
  others, from PlantVillage), 95 (41%) got a confident wrong diagnosis, such as "healthy capsicum" for a soybean
  leaf. If the farmer picks the crop the model guessed, the app would give advice for these photos.
- The Q&A threshold was chosen and measured on the same 67 questions, so real questions may do a little worse.
  Very short questions score lower and may be refused.
- Severity is a rough estimate from colour. It is not shown for virus diseases and mites.
- Telugu and Hindi text must be checked by a fluent speaker, and the advice by an agriculture expert.
