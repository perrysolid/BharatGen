<p align="center"><a href="https://s-twin.vercel.app"><img src="docs/media/banner.svg" width="100%" alt="S Twin. Same medicine. Less money. With proof."></a></p>

<p align="center">
<a href="https://s-twin.vercel.app"><img alt="Try it live" src="https://img.shields.io/badge/Try_it-s--twin.vercel.app-0a6e4f?style=for-the-badge&logo=vercel&logoColor=white"></a>
<a href="https://youtu.be/tGSRj8s9hoA"><img alt="Watch the 2 minute 24 second video" src="https://img.shields.io/badge/Watch-the_video_(2:24)-c8102e?style=for-the-badge&logo=youtube&logoColor=white"></a>
<a href="docs/deck.pdf"><img alt="Open the technical deck" src="https://img.shields.io/badge/Open-the_deck-1d1857?style=for-the-badge&logo=files&logoColor=white"></a>
<a href="docs/writeup.pdf"><img alt="Read the write-up" src="https://img.shields.io/badge/Read-the_write--up-2a2472?style=for-the-badge&logo=readthedocs&logoColor=white"></a>
<a href="https://huggingface.co/bharatgenai/Patram1.5-7B"><img alt="Built on Patram 1.5 7B" src="https://img.shields.io/badge/Built_on-Patram_1.5_7B-e8890c?style=for-the-badge&logo=huggingface&logoColor=white"></a>
</p>

A heart tablet called Cardivas 6.25 costs ₹8.35. The government sells the same medicine for ₹0.79. The proof is printed on the strip, in small technical words most people cannot use.

**S Twin reads the strip and finds the same medicine for less, with proof from the official price list.** Built by **Team BitStorm** for the Patram Innovision Hackathon, Track 4: Built for Bharat.

## Watch it

<p align="center"><a href="https://youtu.be/tGSRj8s9hoA"><img src="docs/media/video.jpg" width="88%" alt="Play the S Twin video on YouTube"></a></p>

## See it work

<p align="center"><img src="docs/media/read.gif" width="100%" alt="Patram reads a real Cardivas strip three ways, all three agree, and the government price appears"></p>
<p align="center"><b>Patram reads a real strip.</b> Three readings, one answer, only when they agree. The real read took 18 seconds; this clip is sped up.</p>

<table>
<tr>
<td width="50%"><img src="docs/media/store.gif" width="100%" alt="The exact name to ask for and a button that opens nearby stores"><br><b>Find a store.</b> The exact name to ask for, and a map of Jan Aushadhi stores nearby.</td>
<td width="50%"><img src="docs/media/scribble.gif" width="100%" alt="A handwritten word is matched to three possible medicine names"><br><b>Solve the scribble.</b> Three likely names for a doctor's handwriting. The person picks.</td>
</tr>
<tr>
<td width="50%"><img src="docs/media/food.gif" width="100%" alt="Sample food packs whose front claims do not match the ingredients on the back"><br><b>Check a food pack.</b> Does "No Maida" on the front match the ingredients on the back?</td>
<td width="50%"><img src="docs/media/proof.gif" width="100%" alt="On 69 test strips, one prompt gets 12 wrong, and S Twin gets 42 of 42 accepted answers right"><br><b>Prove it.</b> 69 new strips. One prompt got 12 wrong. S Twin's 42 answers were all right.</td>
</tr>
</table>

## Results

| What we tested | Result |
|---|---|
| **Strips:** 69 new photos, labelled before Patram read them and scored once | **42 of 42** accepted readings right, **18 of 18** bad packs refused, 29 of 35 possible cheaper medicines found |
| **The same model, one prompt, no checks** | 12 of 59 accepted readings wrong |
| **Prescriptions** in handwriting-style fonts, phone-photo look | 33 of 36 medicines accepted, all right; 6 of 6 unusable lines refused |
| **Food packs,** front against back, 16 made-up packs | 42 of 42 true claims confirmed, 15 of 15 false claims caught |
| **Real doctors' handwriting,** 156 names | right name among the three choices **140** times, up from 109 before training |
| **Attack tests** | 31,156 altered or real medicines, **0** wrong matches |
| **Savings** | 6,164 of 11,601 brands have an exact twin; the typical twin costs **78% less** |

### Version by version, wrong answers fell from 19 to 0
![Wrong answers fell from 19 to 0](docs/charts/journey.png)
![Training on Patram's own mistakes finds more handwritten names](docs/charts/handwriting.png)

What we saw at each step, what we thought and what we changed: [how we improved](docs/how_we_improved.md).

## How it works

```mermaid
flowchart LR
    P([Photo of the strip]) --> A[Name line]
    P --> B[All the small print]
    P --> C[The facts as JSON]
    A --> G{Do all three agree?}
    B --> G
    C --> G
    G -- no --> N[Could not read]
    G -- yes --> M{Match on the official list: drug, strength, release, form}
    M -- exact --> S[Same medicine, government price]
    M -- small changes matter --> D[Ask your doctor]
    M -- none --> X[No match]
    classDef patram fill:#2a2472,color:#fff,stroke:#2a2472
    classDef good fill:#0a6e4f,color:#fff,stroke:#0a6e4f
    classDef care fill:#c8102e,color:#fff,stroke:#c8102e
    class A,B,C patram
    class S good
    class D care
```

Patram does all the reading (blue). Code does all the checking. S Twin never tells anyone to switch, and medicines where small changes matter, such as warfarin, always go to a doctor.

## Run it

```bash
git clone https://github.com/perrysolid/BharatGen.git && cd BharatGen
pip install -r requirements.txt
python run_all.py                   # every result, no GPU, about a minute
python -m pytest -q
```

<details>
<summary><b>Read your own photo with Patram</b></summary>
<br>

You need a 20 GB+ GPU, or two 16 GB GPUs, and `HF_TOKEN`:
```bash
pip install -r requirements-gpu.txt
python read_photo.py strip.jpg                          # your own photo; also --kind prescription or food
python evaluate.py --split fresh --live bf16            # read the test photos again, then score
```
No GPU? [`kaggle/try_your_photo.ipynb`](kaggle/try_your_photo.ipynb) runs on Kaggle's free T4 x2.

</details>

<details>
<summary><b>Run the app on your computer</b></summary>
<br>

```bash
python app/server.py                                  # typed details; no model needed
python app/server.py --patram space                   # photos, read by full-size Patram in our Hugging Face Space (needs HF_TOKEN)
python app/server.py --patram bf16                    # photos, on a GPU
```
Then open http://127.0.0.1:8200. Photos are read in memory and never stored.

The live site runs Patram on a shared GPU (Hugging Face ZeroGPU). A photo usually takes 10 to 40 seconds, and the first one can take longer. Samples and typed names answer at once.

</details>

## The details

<details>
<summary><b>How the strips were tested</b></summary>
<br>

**Second test set:** scored with the code at commit 8826147; the first scores are kept in `results/*_fresh_first_scoring_8826147.json`. Later code can print slightly different numbers. Run `python evaluate.py --split fresh`, and add `--precision 4bit` for the compressed model.

| 69 new photos, first scoring | One prompt, full | S Twin, full | One prompt, 4-bit | S Twin, 4-bit |
|---|---|---|---|---|
| Accepted but wrong | 12 of 59 | **0 of 42** | 12 of 59 | 2 of 33 |
| Right offers, of 35 possible | 33 | 29 | 32 | 22 |
| Packs refused, of 18 | 9 | **18** | 9 | **18** |

The baseline's errors are strengths taken from a brand name such as "Terkey-250" (7 of 12, which our answer key does not allow) and dropped words such as "extended release" (5).

**Each field:** on the 51 readable packs, Patram's one-prompt answers got the drug right 50 times of 50, the strength 49 of 50, slow release 47 of 50 and the form 50 of 50. S Twin's 41 accepted answers were right in every field.

**Phone photos:** on 35 strips made to look like quick phone photos, wrong answers fell from 5 of 31 with one prompt to 1 of 22 with S Twin (`python evaluate.py --phone`).

**Attack tests:** `python scripts/stress_match.py` changes every official product (wrong strength, dropped drug, swapped strengths, slow release flipped) and checks 13,309 real brands: 31,156 attempts, 0 wrong matches. `python scripts/stress_reader.py` corrupts Patram's real readings: with one of the three readings wrong, 0 of 685 mistakes are accepted. Tests where two or all three readings share a mistake are in the script's output and the write-up.

</details>

<details>
<summary><b>Prescriptions and handwriting</b></summary>
<br>

**Printed prescriptions:** Patram reads the page, and a strength, schedule or duration is used only when it is printed beside its own medicine. The person checks every line. On 12 made-up pages, 30 of 34 usable medicines were accepted, all right, and all 8 unusable lines were refused (`python evaluate_prescriptions.py`). On 12 harder pages, in handwriting-style fonts with a phone-photo look, 33 of 36 were accepted, all right, and all 6 unusable lines were refused (`--hard`).

**Doctors' handwriting:** `python benchmark_handwriting.py` scores 156 real handwritten names from a [public Kaggle set](https://www.kaggle.com/datasets/mamun1113/doctors-handwritten-prescription-bd-dataset) (Bangladesh, ODbL), two for each of its 78 brands. S Twin offers three names and the person picks. The names are ranked by a small model trained on Patram's misreadings of 192 other words, from the dataset's training part (`python scripts/train_handwriting.py`, no GPU). The right name is among the three 140 times (109 before training) and the right salt 145 times (121 before). Those come from the set's own 78 names. Among 6,136 names, the right one is in the first three 114 times (70 before).

</details>

<details>
<summary><b>Food packs and protein</b></summary>
<br>

**Food packs, front against back:** Patram reads both sides. Code checks the protein figure, net weight and claims such as "No added sugar", "Vegan" or "High protein" against the nutrition table and ingredients, using [FSSAI's 2018 claim limits](https://fssai.gov.in/docs/food-law/regulations/Compendium_Advertising_Claims_Regulations_14_12_2022.pdf). On 12 made-up packs with 45 claims, all 35 true claims were confirmed and all 10 false ones caught (`python evaluate_claims.py`). The test was committed before Patram read it (`fa3fbcd`). On four made-up everyday packs (biscuits, a mango drink, namkeen and cookies), also committed first (`1b0ad53`), all 7 true claims were confirmed and all 5 false ones caught, such as "No Maida" on biscuits made with maida (`python evaluate_claims.py --everyday`).

**Protein:** the app checks that a label's own numbers agree, works out the price of 25 g of protein, and ranks only packs with the same kind of protein.

</details>

<details>
<summary><b>Prices, savings and shops</b></summary>
<br>

**What it could save:** 6,164 of 11,601 brands have an exact twin on the official list, and the typical twin costs 78% less (`python scripts/savings.py`). Brand prices are from March 2025 and official prices from December 2026. Each brand counts once, however much it sells.

**Other brands and shops:** type or scan a brand to see others with the same composition, with their March 2025 MRPs, and open four online pharmacies for today's price. When there is a government twin, the app shows the exact name to ask for and opens a map of nearby Jan Aushadhi stores.

</details>

<details>
<summary><b>Public benchmark, Hindi and reminders</b></summary>
<br>

**Public benchmark:** `python benchmark_cord.py` scores Patram on 95 receipts from [CORD v2](https://huggingface.co/datasets/naver-clova-ix/cord-v2) (NAVER Clova, CC BY 4.0). Cross-checking the total cuts wrong answers from 6 to 1, with 61 right answers against 88. The first scoring is kept in `results/cord_4bit_first_scoring_29b7565.json`.

**Hindi:** one button switches the page, including the safety reasons, to Hindi, and **Read aloud** speaks the answer. Drug names stay in English so they can be matched against the pack.

**My medicines:** add several medicines to find the same drug hidden in two packs, total the saving, and add reminders to Google Calendar or download them with alerts. The person copies times and days from their own prescription.

</details>

<details>
<summary><b>Data, licences and privacy</b></summary>
<br>

- **Prices:** `data/janaushadhi_2026-12-27.csv`, all 2,453 products exported from the [official list](https://www.pmbi.co.in/ProductList.aspx) on 27 December 2026. 1,343 tablets and capsules parse to an exact composition.
- **Brands:** 13,309 tablets and capsules, built on first run by `scripts/import_brands.py` from a [public Kaggle set](https://www.kaggle.com/datasets/drowsyng/medicines-dataset) listed as Apache 2.0 and originally collected from netmeds.com. The table is not copied into this repository.
- **Prescriptions:** 12 made-up pages with 42 medicines, drawn by `scripts/make_prescriptions.py`.
- **Handwriting:** eight of the public words and the 78 salts are in `eval/handwriting`, under the ODbL.
- **Molecules:** real 3D structures of 747 drugs from [PubChem](https://pubchem.ncbi.nlm.nih.gov), fetched by `scripts/import_molecules.py`.
- **3D:** the site uses [three.js](https://threejs.org) (MIT), stored in `app/static`.
- **Accounts and clicks:** Google sign-in is optional and runs on Neon Auth. A signed-in person can save a medicine list, which only they can read. Clicks are counted by time, site, and phone or computer, with no name or IP address.
- **Photos:** 118 from a [public Kaggle set](https://www.kaggle.com/datasets/amirbr/medicine-strip-dataset) listed as MIT. They are downloaded and hash-checked, not copied here. 11 are for development, 38 for the first test and 69 for the second.
- **Answers:** `eval/labels.csv` was drafted with an AI assistant from the photos.

</details>

<p align="center"><br><b>S Twin. Same medicine. Less money. With proof.</b><br><a href="https://s-twin.vercel.app">Try it</a> &nbsp; <a href="https://youtu.be/tGSRj8s9hoA">Watch it</a> &nbsp; <a href="docs/deck.pdf">See the deck</a> &nbsp; <a href="docs/writeup.md">Read about it</a><br><br><sub>S Twin compares what is printed. It is not medical advice. Ask your doctor or pharmacist before changing any medicine.</sub></p>
