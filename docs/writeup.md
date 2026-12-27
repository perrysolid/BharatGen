# S Twin: same medicine, less money, with proof

Track 4, Built for Bharat. **Draft: every result marked PENDING is waiting for the Patram run.**

## Problem
A brand-name strip and a Jan Aushadhi generic can hold the same drug at very different prices. The proof is printed on the strip, but in small technical words: salt, strength, release type. A patient cannot easily tell a true match from a near miss, and a near miss can harm. S Twin reads the strip and answers only when it can show why.

## Approach
1. **Patram 1.5 reads the photo three ways:** the medicine-name line, all the small print word for word, and the fields as JSON with null for anything not printed.
2. **Code cross-checks the readings.** A drug name or strength must also appear in the word-for-word text and must not contradict the name line. A strength that appears only inside a brand name is refused. Patram's own confidence is not used.
3. **An exact matcher searches the official list** of 2,453 Jan Aushadhi products, of which 1,343 tablets and capsules parse to an exact composition. There is no fuzzy matching.
4. **Four answers:** same, ask your doctor, no match, or not sure enough to answer. Medicines where small changes matter, such as warfarin, always go to a doctor.

The app also checks a list of medicines for the same drug in two packs, makes calendar reminders from times the person enters, and compares protein packs by the price of 25 g of protein after checking that the label agrees with itself.

## Evaluation
- **Test set:** 49 public photos of real packs. 11 were used for development and 38 kept for the test. 11 of the 49 should be refused.
- **Main measure:** silent errors, meaning a wrong composition that the app accepted.
- **Baseline:** the same Patram model with one prompt and every answer trusted.
- **Re-run it:** `python evaluate.py` scores saved readings without a GPU; `--live bf16` reads every photo again.

| 38 test photos | One prompt, trusted | S Twin |
|---|---|---|
| Compositions accepted, and right | PENDING | PENDING |
| Silent errors | PENDING | PENDING |
| Unreadable photos refused | PENDING | PENDING |
| Seconds per photo, full / 4-bit | PENDING | PENDING |

Public benchmark: PENDING.

## Limits
- The photos are clear pack shots found online, not phone photos taken at home.
- The answer key was drafted by an AI assistant. PENDING: check by a person.
- Only tablets and capsules are covered. The list shows official prices, not stock at a nearby store.
- The protein mode has been tested on numbers, not yet on label photos.
- S Twin compares what is printed. It cannot show that two products work equally well, or that a pack contains what it claims.

## Next steps
Phone photos from real homes, a pharmacist's review of the matching rules, and Indian-language output.
