# S Twin

**Photograph your medicine strip and see whether the same medicine costs less, with proof from the official price list.**

Built on [Patram 1.5 7B](https://huggingface.co/bharatgenai/Patram1.5-7B) for the Patram Innovision Hackathon, Track 4.

**Result on 38 test photos:** checking Patram's readings cut wrong accepted answers from 7 to 1, scored once on locked code. Later fixes bring that to 0 on the same photos, which is not a fair test. See [the write-up](docs/writeup.md).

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

**My medicines:** add several medicines to find the same drug hidden in two packs, total the saving, and download calendar reminders. The person copies times and days from their own prescription; the app never suggests a dose and does not check interactions.

**Protein and food:** the app checks that a label's own numbers agree, works out the price of 25 g of protein, and ranks only packs with the same kind of protein. It cannot tell how much protein is really in the pack; only a laboratory can.

## Data
- **Prices:** `data/janaushadhi_2026-12-27.csv`, all 2,453 products exported from the [official list](https://www.pmbi.co.in/ProductList.aspx) on 27 December 2026. 1,343 tablets and capsules parse to an exact composition; the rest are skipped, not guessed.
- **Photos:** 49 from a [public Kaggle set](https://www.kaggle.com/datasets/amirbr/medicine-strip-dataset) listed as MIT. Many look like shop photos, so they are downloaded and hash-checked, not copied here. 11 are for development and 38 for the test.
- **Answers:** `eval/labels.csv` was drafted by an AI assistant from the photos and still needs checking by a person. The set's folder names are not used, because some are wrong.
