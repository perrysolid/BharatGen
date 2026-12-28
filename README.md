# S Twin

**Photograph your medicine strip and see whether the same medicine costs less, with proof from the official price list.**

**Try it:** https://s-twin.vercel.app

Patram runs on a shared GPU (Hugging Face ZeroGPU). A photo usually takes 10 to 40 seconds, and the first one can take longer. Samples and typed names answer at once.

Built on [Patram 1.5 7B](https://huggingface.co/bharatgenai/Patram1.5-7B) for the Patram Innovision Hackathon, Track 4.

**Result on 69 new photos, labelled before Patram read them and scored once:** S Twin accepted 42 readings and all 42 were right. It found 29 of 35 possible cheaper medicines and refused all 18 packs it should refuse. The same model with one prompt and no checks accepted 12 readings that broke the answer key. See [the write-up](docs/writeup.md).

| What we tested | Result |
|---|---|
| Strips: 69 new photos | 42 of 42 accepted readings right, 18 of 18 bad packs refused |
| Prescriptions in handwriting-style fonts, phone-photo look | 33 of 36 medicines accepted, all right; 6 of 6 unusable lines refused |
| Food packs, front against back | 35 of 35 true claims confirmed, 10 of 10 false claims caught |
| Real doctors' handwriting, 156 names | right salt among the three choices 145 times, up from 121 before we trained on Patram's misreadings |
| Attack tests | 31,156 altered or real medicines, 0 wrong matches |
| Savings | 6,164 brands have an exact twin; the typical twin costs 78% less |

## How it got better
![Wrong answers fell from 19 to 0](docs/charts/journey.png)
![Training on Patram's own mistakes finds more handwritten names](docs/charts/handwriting.png)

What went wrong at each step, what we thought and what we changed: [how we improved](docs/how_we_improved.md).

## How it works
1. Patram reads the strip three ways: the medicine-name line, all the small print word for word, and the fields as JSON.
2. Code accepts a field only if it is also in the word-for-word text and agrees with the name line.
3. The composition is matched against the official Jan Aushadhi list. Drug, strength, slow release and form must all agree.
4. The answer is one of: **same**, **ask your doctor**, **no match**, or **could not read**.

It never tells anyone to switch. Medicines where small changes matter, such as warfarin, always go to a doctor.

## Run it
```
pip install -r requirements.txt
python run_all.py                   # every result, no GPU, about a minute
python -m pytest -q
```
To read photos with Patram you need a 20 GB+ GPU, or two 16 GB GPUs, and `HF_TOKEN`:
```
pip install -r requirements-gpu.txt
python read_photo.py strip.jpg                          # your own photo; also --kind prescription or food
python evaluate.py --split fresh --live bf16            # read the test photos again, then score
```
No GPU? [`kaggle/try_your_photo.ipynb`](kaggle/try_your_photo.ipynb) runs on Kaggle's free T4 x2.

## The app
```
python app/server.py                                  # typed details; no model needed
python app/server.py --patram space                   # photos, read by full-size Patram in our Hugging Face Space (needs HF_TOKEN)
python app/server.py --patram bf16                    # photos, on a GPU
python app/server.py --patram mac --mac-model FOLDER  # photos, on an Apple computer (4-bit community conversion, not yet tested)
```
Then open http://127.0.0.1:8200. Photos are read in memory and never stored.

**Other brands and shops:** type or scan a brand to see others with the same composition, with their March 2025 MRPs, and open a shop's own page for today's price. The app does not scrape shops: Netmeds' terms forbid it, and 1mg, PharmEasy, Netmeds and Apollo ask robots to stay off their search pages. Brands whose release type is unclear are never called the same.

**Printed prescriptions:** Patram reads the page, and a strength, schedule or duration is used only when it is printed beside its own medicine. The person checks every line. On 12 made-up pages (42 lines) read by Patram: 30 of 34 usable medicines accepted, all 8 unusable lines refused, and no wrong medicine, time or duration. Score it with `python evaluate_prescriptions.py`. On 12 harder pages, in handwriting-style fonts and made to look like phone photos, 33 of 36 usable medicines were accepted, all right, and all 6 unusable lines were refused (`--hard`).

**Doctors' handwriting:** `python benchmark_handwriting.py` scores 156 real handwritten names from a [public Kaggle set](https://www.kaggle.com/datasets/mamun1113/doctors-handwritten-prescription-bd-dataset) (Bangladesh, ODbL), two for each of its 78 brands. Patram copies the word exactly 36 times. S Twin therefore offers three names and the person picks. The names are ranked by a small model trained on Patram's misreadings of 192 other words, from the dataset's training part (`python scripts/train_handwriting.py`, no GPU). The right name is among the three 140 times (109 before training) and the right salt 145 times (121 before). Those come from the set's own 78 names. Among 6,136 names, the right one is in the first three 114 times (70 before).

**Phone photos:** 35 strips made to look like quick phone photos (`python evaluate.py --phone`): S Twin accepted 22 and 1 was wrong, against 31 and 5 for one prompt.

**Second test set:** scored with the code at commit 8826147; the first scores are kept in `results/*_fresh_first_scoring_8826147.json`. Later code can print slightly different numbers. Run `python evaluate.py --split fresh`, and add `--precision 4bit` for the compressed model.

| 69 new photos, first scoring | One prompt, full | S Twin, full | One prompt, 4-bit | S Twin, 4-bit |
|---|---|---|---|---|
| Accepted but wrong | 12 of 59 | **0 of 42** | 12 of 59 | 2 of 33 |
| Right offers, of 35 possible | 33 | 29 | 32 | 22 |
| Packs refused, of 18 | 9 | **18** | 9 | **18** |

More than half of the baseline's errors at full precision (7 of 12) took the strength from a brand name such as "Terkey-250". That breaks the answer key's rule, but the guess is probably right. The other 5 are plain mistakes, such as dropping "extended release".

**Each field:** on the 51 readable packs, Patram's one-prompt answers got the drug right 50 times of 50, the strength 49 of 50, slow release 47 of 50 and the form 50 of 50. S Twin's 41 accepted answers were right in every field.

**Attack tests:** `python scripts/stress_match.py` changes every official product (wrong strength, dropped drug, swapped strengths, slow release flipped) and checks 13,309 real brands: 31,156 attempts, 0 wrong matches. `python scripts/stress_reader.py` corrupts Patram's real readings: with one of the three readings wrong, 0 of 685 mistakes are accepted. It was 1 until this test found it. When two readings make the same mistake 56 of 269 are accepted, and when all three do 241 of 287 are. The checks cannot catch a mistake Patram makes the same way every time.

**What it could save:** 6,164 of 11,601 brands have an exact twin on the official list, and the typical twin costs 78% less (`python scripts/savings.py`). Brand prices are from March 2025 and official prices from December 2026. Each brand counts once, however much it sells.

**Public benchmark:** `python benchmark_cord.py` scores Patram's saved 4-bit readings of 95 receipts from [CORD v2](https://huggingface.co/datasets/naver-clova-ix/cord-v2) (NAVER Clova, CC BY 4.0). Cross-checking the total cuts wrong answers from 6 to 1, and right answers from 88 to 61. The first scoring ignored answers given without JSON; it is kept in `results/cord_4bit_first_scoring_29b7565.json`.

**Hindi:** one button switches the page, including the safety reasons, to Hindi, and **Read aloud** speaks the answer. Drug names stay in English so they can be matched against the pack. The Hindi was written by an AI assistant and has not been checked by a fluent reader.

**My medicines:** add several medicines to find the same drug hidden in two packs, total the saving, and add reminders to Google Calendar or download them with alerts. The person copies times and days from their own prescription; the app never suggests a dose and does not check interactions.

**Food packs, front against back:** Patram reads both sides. Code checks the protein figure, net weight and claims such as "No added sugar", "Vegan" or "High protein" against the nutrition table and ingredients, using [FSSAI's 2018 claim limits](https://fssai.gov.in/docs/food-law/regulations/Compendium_Advertising_Claims_Regulations_14_12_2022.pdf). On 12 made-up packs with 45 claims, all 35 true claims were confirmed and all 10 false ones caught (`python evaluate_claims.py`). The test was committed before Patram read it (`fa3fbcd`).

**Protein:** the app checks that a label's own numbers agree, works out the price of 25 g of protein, and ranks only packs with the same kind of protein. It cannot tell how much protein is really in the pack; only a laboratory can.

## Data
- **Prices:** `data/janaushadhi_2026-12-27.csv`, all 2,453 products exported from the [official list](https://www.pmbi.co.in/ProductList.aspx) on 27 December 2026. 1,343 tablets and capsules parse to an exact composition; the rest are skipped, not guessed.
- **Brands:** 13,309 tablets and capsules, built on first run by `scripts/import_brands.py` from a [public Kaggle set](https://www.kaggle.com/datasets/drowsyng/medicines-dataset) listed as Apache 2.0 and originally collected from netmeds.com. The table is not copied into this repository.
- **Prescriptions:** 12 made-up pages with 42 medicines, drawn by `scripts/make_prescriptions.py`.
- **Handwriting:** eight of the public words and the 78 salts are in `eval/handwriting`, under the ODbL.
- **Molecules:** real 3D structures of 747 drugs from [PubChem](https://pubchem.ncbi.nlm.nih.gov), fetched by `scripts/import_molecules.py`. They are pictures only; no answer depends on them.
- **3D:** the site uses [three.js](https://threejs.org) (MIT), stored in `app/static`.
- **Accounts and clicks:** Google sign-in is optional and runs on Neon Auth. A signed-in person can save a medicine list, which only they can read. Clicks are counted by time, site, and phone or computer, with no name or IP address.
- **Photos:** 118 from a [public Kaggle set](https://www.kaggle.com/datasets/amirbr/medicine-strip-dataset) listed as MIT. Many look like shop photos, so they are downloaded and hash-checked, not copied here. 11 are for development, 38 for the first test and 69 for the second.
- **Answers:** `eval/labels.csv` was drafted by an AI assistant from the photos and still needs checking by a person. The set's folder names are not used, because some are wrong.
