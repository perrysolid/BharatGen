# S Twin: same medicine, less money, with proof

Track 4, Built for Bharat. **Live:** https://s-twin.vercel.app  **Code:** https://github.com/perrysolid/BharatGen

## Problem
Two strips can hold the same medicine at very different prices. The proof is printed on the back, in small technical words: salt, strength, release type. We checked 11,601 brands: **6,164 have an exact twin on the government's Jan Aushadhi list, and the typical twin costs 78% less.** But a near miss can harm, so S Twin answers only when it can show why.

## Approach
1. **Patram 1.5 reads the photo three ways:** the name line, all the small print word for word, and the fields as JSON.
2. **Code cross-checks the readings.** Drug, strength, release type and form must agree. A strength that appears only inside a brand name is refused.
3. **An exact matcher** searches 1,343 official tablets and capsules. It never guesses at similar names.
4. **Four answers:** same, ask your doctor, no match, or not sure. Medicines such as warfarin always go to a doctor.

The same idea, read with Patram and prove with code, runs the rest of the app:

- **Prescriptions** become calendar reminders after the person checks each line. The app also spots one drug hidden in two brands.
- **Doctors' handwriting:** Patram reads the word, a model we trained on Patram's own misreadings offers three names, the person picks, and sees the salt and its government price.
- **Food packs, front against back:** claims such as "No added sugar" are checked against the ingredients and nutrition table, using FSSAI limits.
- Hindi and read-aloud, cheaper brands, and links to shops.

## Results
The baseline is the same Patram model with one prompt and every answer trusted. The 69 strip photos were labelled and committed before Patram read them, then scored once (commit `8826147`).

| 69 new strip photos, first scoring | One prompt, full | S Twin, full | One prompt, 4-bit | S Twin, 4-bit |
|---|---|---|---|---|
| Accepted readings that were wrong | 12 of 59 | **0 of 42** | 12 of 59 | 2 of 33 |
| Correct twins offered, of 35 | 33 | 29 | 32 | 22 |
| Packs refused, of 18 that should be | 9 | **18** | 9 | **18** |
| Median seconds a photo; photos a minute (two T4s) | | 84; 0.6 | | 38; 1.4 |
| GPU cost per 1,000 photos | | $18 | | $8 |

In our Hugging Face Space, full-size Patram reads a strip in about 9 GPU seconds, about 15 seconds in all. **Each field, one prompt, full size:** drug 50 of 50, strength 49, slow release 47, form 50. S Twin's accepted answers, current code: 41 of 41 in every field.

| Other tests, full size | Result |
|---|---|
| 12 printed prescriptions, made up | 30 of 34 usable medicines accepted, all right; 8 of 8 unusable lines refused |
| 12 prescriptions in handwriting-style fonts, phone-photo look | 33 of 36 accepted, all right; 6 of 6 refused |
| 16 food packs (12 protein, 4 everyday), front against back, 57 claims, made up | 42 of 42 true claims confirmed, 15 of 15 false ones caught |
| 156 names handwritten by doctors (public benchmark) | right salt among the three choices 145 times (121 before training), right name 140 (109 before) |
| 95 CORD v2 receipts, 4-bit (public benchmark) | cross-checking cuts wrong totals from 6 to 1, and right ones from 88 to 61 |
| Attack tests | 31,156 altered or real medicines, 0 wrong matches; one of three readings corrupted, 0 of 685 accepted |

**One command re-runs every score:** `python run_all.py`, no GPU, about a minute. Add `--live bf16` to an evaluation to read again with Patram.

## How we improved
**1. One question gives no sign of a mistake, so we ask three and compare.** Each past version of our code, on the same 107 strips:

<img src="charts/journey.png" class="wide">

**2. The small print does most of the work.** The same checks help on four different tests:

<img src="charts/checks.png" class="wide">

**3. Patram's handwriting mistakes repeat, so they can be learned.** A small model trained on 192 separate training words, then locked before scoring 156 test words:

<img src="charts/handwriting.png" class="wide">

What we saw, thought and changed at each step: `docs/how_we_improved.md`.

## What we learned from failures
- **A strict "same" needs a doctor's list.** In the first test, 1 of 15 offers (dabigatran) should have said "ask your doctor". We fixed it, then built the 69-photo test to measure the fix.
- **Three readings beat one.** On 35 phone-look photos, wrong answers fell from 5 to 1. The one left is a line Patram read that is not on the pack. Checks catch readings that disagree; a mistake repeated in all three can pass (241 of 287 in our attack test).
- **Refusing is a feature.** S Twin gives 63 right answers on 107 strips where one prompt gives 72, and 0 wrong where it gives 19. Of the 12 wrong on the 69 new photos, 7 took the strength from the brand name, which our rule does not allow, though the guess is probably right.
- **Handwriting needs a person.** The trained model puts the right name in the first three of 6,136 names 114 times of 156, up from 70, and the person picks.

**How we measured:** strip answers were drafted with an AI assistant from public, shop-style photos. The handwriting set may share doctors between its training and test words. Brand prices are from March 2025, official ones from December 2026.

## Next steps
Photos from real homes, a pharmacist's review of the matching rules, and more Indian languages.
