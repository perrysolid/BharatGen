# How S Twin got better

Patram 1.5 reads the photo in every version. What changed is how we question it, check it and learn from its mistakes.

![Wrong answers fell version by version](charts/journey.png)

| What we saw | What we thought | What we changed | What happened |
|---|---|---|---|
| With one prompt, Patram gave 19 wrong answers on 107 strips. It took "250" from a brand name as the strength, or dropped "extended release" | A single answer gives no sign of when it is wrong. Three different questions about one photo rarely fail in the same way | Patram reads the name line, all the small print, and the facts. Code compares them | 19 wrong to 2 |
| In a two-drug tablet, one drug's strength was copied onto the other | Two equal strengths are suspicious unless the name line shows both | Refuse a repeated strength that the name line does not confirm | 2 wrong to 1 |
| Our own attack test showed that "omeprazole" is found inside "esomeprazole", and that a form could pass without being printed | A near match is the dangerous kind | Match whole words and numbers only, and accept tablet or capsule only if the pack says so | 1 wrong to 0: an animal medicine, a "bolus", is no longer passed as a tablet |
| Compressed Patram read "varfarin" and "amloclodipine" the same way twice | Agreement is not proof when both readings share a mistake | Refuse any drug name that is on no known list | 4-bit Patram: 2 wrong to 0 |
| An attack test passed a tablet as a capsule, because "cap" was printed elsewhere | The name line should decide the form | Refuse if the name line shows another form | 1 of 685 single mistakes accepted, down to 0 |
| Doctors' handwriting: the closest spelling was often the wrong name | Patram's mistakes follow patterns, so they can be learned | A small model trained on Patram's own misreadings | Right name in the three shown: 109 to 140 of 156 |

The second set of 69 photos was labelled and locked before Patram read it. The first three versions above were written before we saw its results. The fourth version, which refuses unknown drugs, came after.

## Which check does the work?
![Wrong answers as each check is switched on](charts/checks.png)

Comparing with the small print removes most mistakes on every set, at full size and compressed. The price is fewer answers: 63 right answers instead of 72. For medicine, we think no answer is better than a wrong one.

## Teaching it doctors' handwriting
![Trained ranker against closest spelling](charts/handwriting.png)

Patram's handwriting mistakes repeat: it swaps the same letters and drops the same endings. We asked Patram to read 192 words from the dataset's **training** part, then trained a small ranking model on those misreadings. It scores a name by how likely Patram is to have misread it that way, using both of Patram's readings. It trains in under a minute without a GPU.

| 156 test words, never used for training | Closest spelling | Trained |
|---|---|---|
| Right name in the three shown, from 78 names | 109 | **140** |
| Right salt in the three shown | 121 | **145** |
| Right name first, from 6,136 names | 58 | **103** |
| Right name in the three shown, from 6,136 names | 70 | **114** |

The settings were chosen by hiding a fifth of the names at a time. On those hidden names the right one came first 118 times of 192, up from 75, so the model did not just memorise names. The model was committed before the test words were scored. The dataset may have the same doctors in both parts, so a new doctor's writing could score lower. A person still picks the name.

## Draw these again
```
python scripts/replay_versions.py     # runs our past versions on the same readings
python scripts/train_handwriting.py   # trains the handwriting model, no GPU
python benchmark_handwriting.py       # scores it on the test words
python scripts/make_charts.py
```
