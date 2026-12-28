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
| 12 food packs, front against back, 45 claims, made up | 35 of 35 true claims confirmed, 10 of 10 false ones caught |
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

## Failures and what we learned
- **The first strip test, 38 photos, went wrong once in 15 offers:** dabigatran was shown as "same" instead of "ask your doctor". We added checks, then wrote the 69-photo test to measure them fairly.
- **Phone-look photos are harder.** On 35 of them, S Twin accepted 22 and 1 was wrong: Patram wrote a line that is not on the pack. One prompt accepted 31 and got 5 wrong.
- **Real handwriting is too risky to trust,** so S Twin never picks the name. Among 6,136 names the right one is in the first three 114 times of 156 (70 before training). The dataset may have the same doctors in its training and test parts.
- **The baseline deserves fairness:** 7 of its 12 errors took the strength from a brand name, which breaks our rule but is probably right.
- **The checks cannot catch a mistake Patram makes the same way every time:** with all three readings corrupted alike, 241 of 287 were accepted.
- The strip answer key was drafted by an AI assistant from the photos. Strip photos are public shop-style pictures. Brand prices are from March 2025, official ones from December 2026.
- We did not fine-tune Patram itself. We trained a small ranking model on its misreadings of 192 separate training words.

## Next steps
Photos from real homes, a pharmacist's review of the matching rules, and more Indian languages.
