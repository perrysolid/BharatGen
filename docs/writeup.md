# S Twin: same medicine, less money, with proof

Track 4, Built for Bharat. **Draft: items marked PENDING are not finished.**

## Problem
A brand-name strip and a Jan Aushadhi generic can hold the same drug at very different prices. The proof is printed on the strip, but in small technical words: salt, strength, release type. A near miss can harm. S Twin reads the strip and answers only when it can show why.

## Approach
1. **Patram 1.5 reads the photo three ways:** the medicine-name line, all the small print word for word, and the fields as JSON with null for anything not printed.
2. **Code cross-checks the readings.** Drug, strength, release type and form must agree with the word-for-word text and the name line. A strength that appears only inside a brand name is refused. Patram's own confidence is not used.
3. **An exact matcher searches the official list:** 2,453 Jan Aushadhi products, of which 1,343 tablets and capsules parse to an exact composition. There is no fuzzy matching.
4. **Four answers:** same, ask your doctor, no match, or not sure. Medicines where small changes matter, such as warfarin, always go to a doctor.

The app also lists cheaper brands with links to shops, finds the same drug hidden in two packs, reads printed prescriptions into calendar reminders that the person checks, and compares protein packs by the price of 25 g of protein.

We did not fine-tune Patram. The errors we saw could be caught by checks, and we had too few labelled photos to train on without weakening the test.

## Evaluation
The baseline is the same Patram model with one prompt and every answer trusted. The main measure is silent errors: a wrong composition that the app accepted. All photos are public. The 69 photos were labelled and committed to GitHub before Patram read them, then scored once on locked code (commit `8826147`).

| 69 new photos, first scoring | One prompt, full | S Twin, full | One prompt, 4-bit | S Twin, 4-bit |
|---|---|---|---|---|
| Compositions accepted | 59 | 42 | 59 | 33 |
| Accepted but wrong (silent errors) | 12 | **0** | 12 | **2** |
| Correct twins offered, of 35 possible | 33 | 29 | 32 | 22 |
| Packs refused, of 18 that should be | 9 | **18** | 9 | **18** |
| Median seconds a photo (two T4 GPUs) | not timed alone | 84 | not timed alone | 38 |
| Photos a minute | | 0.6 | | 1.4 |
| GPU cost per 1,000 photos | | $18 | | $8 |

**Reading the baseline fairly:** 7 of its 12 errors at full precision took the strength from a brand name, such as "Terkey-250". That breaks our rule, but the guess is probably right. The other 5 are plain mistakes: slow release dropped three times, an animal medicine read as a tablet, and one of two different strengths chosen.

**First test, 38 other photos, full precision (commit `1da81d0`):** silent errors fell from 7 to 1, and twins offered from 17 to 14 of 18. One of its 15 offers was wrong: dabigatran shown as "same" when it should have said "ask your doctor". We added checks after seeing these errors. Later code gives 0 silent errors on all 118 photos at full precision, but that is not a fair test, because we had seen them.

**4-bit** is about twice as fast and finds fewer twins. Its 2 errors were misspelled drug names, which matched nothing. The app now refuses names that are not on its lists.

**Printed prescriptions:** on 12 made-up pages, 30 of 34 usable lines were accepted, all 8 unusable lines were refused, and no medicine, time or duration was wrong.

**Attack tests:** 31,156 altered or real medicines gave no wrong match. With one of Patram's three readings corrupted, 0 of 315 mistakes were accepted. With all three corrupted the same way, 114 of 124 were.

**Public benchmark, CORD v2:** we did not find a public benchmark for Indian medicine strips, so we tested the cross-checking idea on 95 photographed receipts, reading the total at 4-bit. One prompt gave 88 right and 6 wrong. Accepting a total only when the word-for-word text also printed it gave 61 right and 1 wrong. Our first scoring wrongly threw away answers given without JSON (30 right and 2 wrong, against 18 and 0); we fixed that for both methods.

Cost uses average time and Google Cloud's listed $0.35 an hour for each T4, December 2026, without the computer around it.

Re-run: `python evaluate.py --split fresh` scores saved readings without a GPU; add `--live bf16` to read the photos again.

## Limits
- The photos are clear pack shots found online, not phone photos taken at home.
- The answer key was drafted by an AI assistant. PENDING: check by a person.
- The checks cannot catch a mistake that Patram makes the same way every time.
- Handwritten prescriptions are not supported. The prescription pages are clean and made up.
- Brand prices are from March 2025. The protein mode has not been tested on label photos.
- S Twin compares what is printed. It cannot show that two products work equally well.

## Next steps
Phone photos from real homes, a pharmacist's review of the matching rules, and Indian-language output.
