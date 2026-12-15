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
| `agrisaarthi/weather.py` | Weather and simple spraying rules |
| `agrisaarthi/offline.py` | Small 8-bit model that needs no internet |
| `agrisaarthi/app.py`, `static/index.html` | Backend and web page |
| `knowledge_base/` | One file per disease with its source, and the ready-made advice |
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

90 chunks from 15 knowledge files. Sources: NIPHM's national IPM packages (Government of India), the IIVR/TNAU
vegetable IPM schedule, Tamil Nadu's state *Crop Production Guide: Horticulture 2020* (Directorate of Horticulture
with TNAU), and two university fact sheets. Measured with 30 farmer-style questions in `tests/retrieval_questions.yaml`
(`python -m agrisaarthi.rag test`):

| | Result |
|---|---|
| Right disease found first | 77% |
| Right disease in the top 5 | 100% |
| Mean reciprocal rank | 0.84 |
| App's search finds "Treatment now", "Prevention" and "Organic options" | 45 of 45 |

The misses are look-alike diseases (early blight and target spot, late blight and leaf mold).
For advice, the app searches only inside the diagnosed disease's file and gives the AI all of it (6-7 sections,
about 250 words), most relevant first. Taking only the top 4 or 5 sections missed "Prevention" or the state guide
for some diseases. A larger search model
(Qwen3-Embedding-0.6B) found the right disease first just as often, but was about 20 times slower, so the small
all-MiniLM-L6-v2 model is kept. Because the app searches inside the diagnosed disease only, these misses cannot
mix up advice between diseases.

## Safety choices

- **No chemical doses.** The official guides are old and some listed products may no longer be allowed.
  The app sends the farmer to the agriculture officer, and rejects any LLM reply that contains a dose.
- **No advice below 70% confidence,** or when the photo does not match the chosen crop.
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
- Severity is a rough estimate from colour. It is not shown for virus diseases and mites.
- Telugu and Hindi text must be checked by a fluent speaker, and the advice by an agriculture expert.
