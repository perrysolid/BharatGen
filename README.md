# S Twin

**Photograph your medicine strip and see whether the same medicine costs less, with proof from the official price list.**

Built on [Patram 1.5 7B](https://huggingface.co/bharatgenai/Patram1.5-7B) for the Patram Innovision Hackathon, Track 4.

**Result on 69 new photos, labelled before Patram read them and scored once:** S Twin accepted 42 readings and all 42 were right. It found 29 of 35 possible cheaper medicines and refused all 18 packs it should refuse. The same model with one prompt and no checks accepted 12 readings that broke the answer key. See [the write-up](docs/writeup.md).

## How it works
1. Patram reads the strip three ways: the medicine-name line, all the small print word for word, and the fields as JSON.
2. Code accepts a field only if it is also in the word-for-word text and agrees with the name line.
3. The composition is matched against the official Jan Aushadhi list. Drug, strength, slow release and form must all agree.
4. The answer is one of: **same**, **ask your doctor**, **no match**, or **could not read**.

It never tells anyone to switch. Medicines where small changes matter, such as warfarin, always go to a doctor.

## Run it
```
python -m pytest -q
python evaluate.py --live bf16      # 20 GB+ of GPU memory, or two 16 GB GPUs; needs HF_TOKEN
python evaluate.py                  # score saved readings, no GPU
```
`kaggle/read_strips.ipynb` does the GPU part on Kaggle's free T4 x2.

## The app
```
python app/server.py                                  # typed details; no model needed
python app/server.py --patram bf16                    # photos, on a GPU
python app/server.py --patram mac --mac-model FOLDER  # photos, on an Apple computer (4-bit community conversion, not yet tested)
```
Then open http://127.0.0.1:8200. Photos are read in memory and never stored.

**Other brands and shops:** type or scan a brand to see others with the same composition, with their March 2025 MRPs, and open a shop's own page for today's price. The app does not scrape shops: Netmeds' terms forbid it, and 1mg, PharmEasy, Netmeds and Apollo ask robots to stay off their search pages. Brands whose release type is unclear are never called the same.

**Printed prescriptions:** Patram reads the page, and a strength, schedule or duration is used only when it is printed beside its own medicine. The person checks every line. Handwriting is not supported. On 12 made-up pages (42 lines) read by Patram: 30 of 34 usable medicines accepted, all 8 unusable lines refused, and no wrong medicine, time or duration. Score it with `python evaluate_prescriptions.py`.

**Second test set:** scored with the code at commit 8826147; the first scores are kept in `results/*_fresh_first_scoring_8826147.json`. Later code can print slightly different numbers. Run `python evaluate.py --split fresh`, and add `--precision 4bit` for the compressed model.

| 69 new photos, first scoring | One prompt, full | S Twin, full | One prompt, 4-bit | S Twin, 4-bit |
|---|---|---|---|---|
| Accepted but wrong | 12 of 59 | **0 of 42** | 12 of 59 | 2 of 33 |
| Right offers, of 35 possible | 33 | 29 | 32 | 22 |
| Packs refused, of 18 | 9 | **18** | 9 | **18** |

More than half of the baseline's errors at full precision (7 of 12) took the strength from a brand name such as "Terkey-250". That breaks the answer key's rule, but the guess is probably right. The other 5 are plain mistakes, such as dropping "extended release".

**Attack tests:** `python scripts/stress_match.py` changes every official product (wrong strength, dropped drug, swapped strengths, slow release flipped) and checks 13,309 real brands: 31,156 attempts, 0 wrong matches. `python scripts/stress_reader.py` corrupts Patram's real readings: with one of the three readings wrong, 0 of 315 mistakes are accepted. When two readings make the same mistake 37 of 124 are accepted, and when all three do 114 of 124 are. The checks cannot catch a mistake Patram makes the same way every time.

**Public benchmark:** `python benchmark_cord.py` scores Patram's saved 4-bit readings of 95 receipts from [CORD v2](https://huggingface.co/datasets/naver-clova-ix/cord-v2) (NAVER Clova, CC BY 4.0). Cross-checking the total cuts wrong answers from 6 to 1, and right answers from 88 to 61. The first scoring ignored answers given without JSON; it is kept in `results/cord_4bit_first_scoring_29b7565.json`.

**My medicines:** add several medicines to find the same drug hidden in two packs, total the saving, and add reminders to Google Calendar or download them with alerts. The person copies times and days from their own prescription; the app never suggests a dose and does not check interactions.

**Protein and food:** the app checks that a label's own numbers agree, works out the price of 25 g of protein, and ranks only packs with the same kind of protein. It cannot tell how much protein is really in the pack; only a laboratory can.

## Data
- **Prices:** `data/janaushadhi_2026-12-27.csv`, all 2,453 products exported from the [official list](https://www.pmbi.co.in/ProductList.aspx) on 27 December 2026. 1,343 tablets and capsules parse to an exact composition; the rest are skipped, not guessed.
- **Brands:** 13,309 tablets and capsules, built on first run by `scripts/import_brands.py` from a [public Kaggle set](https://www.kaggle.com/datasets/drowsyng/medicines-dataset) listed as Apache 2.0 and originally collected from netmeds.com. The table is not copied into this repository.
- **Prescriptions:** 12 made-up pages with 42 medicines, drawn by `scripts/make_prescriptions.py`.
- **Photos:** 118 from a [public Kaggle set](https://www.kaggle.com/datasets/amirbr/medicine-strip-dataset) listed as MIT. Many look like shop photos, so they are downloaded and hash-checked, not copied here. 11 are for development, 38 for the first test and 69 for the second.
- **Answers:** `eval/labels.csv` was drafted by an AI assistant from the photos and still needs checking by a person. The set's folder names are not used, because some are wrong.
