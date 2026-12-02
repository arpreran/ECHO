# Kannada sentiment: guidelines for the independent second annotator (v0.1)

You will label 100 Kannada sentences. Please work **alone**:
- do not discuss the sentences with anyone until you have exported your labels;
- do not open any other file in this project folder.

Your labels will be compared with an earlier annotation to measure how consistently people apply these rules.
There are no "expected" answers to guess, and disagreeing is useful information.

These are the same rules used for the evaluation set. **All examples below are new sentences that do not appear in
the set you will label.**

## 1. What you judge

- **Unit:** the whole input (one or more sentences) gets **one label**.
- **Perspective:** the stance of the **writer**, not whether the events described are good or bad.
  - "ನದಿ ಉಕ್ಕಿ ಹರಿದು ಹೊಲಗಳು ಜಲಾವೃತವಾಗಿವೆ" ("The river overflowed and the fields are flooded"), reported flatly, is **neutral**.
  - "ಆ ದೃಶ್ಯ ನೋಡಿ ನನ್ನ ಕಣ್ಣಲ್ಲಿ ನೀರು ಬಂತು" ("Seeing that sight brought tears to my eyes") expresses the writer's emotion, so it is **not neutral**.

## 2. Labels

| Label | Definition | Example (not from your set) |
|---|---|---|
| positive | The writer expresses a favourable evaluation, emotion, praise, thanks or good wishes, and no unfavourable one. | ಆ ಪುಸ್ತಕದಂಗಡಿಯ ಮಾಲೀಕರು ತುಂಬಾ ಸಹಾಯ ಮಾಡಿದರು. ("The bookshop owner was very helpful.") |
| negative | The writer expresses an unfavourable evaluation, complaint, anger, sadness or disappointment, and no favourable one. | ಈ ಛತ್ರಿ ಮೊದಲ ಮಳೆಗೇ ಹರಿದುಹೋಯಿತು. ("This umbrella tore in the very first rain.") |
| neutral | No evaluative stance by the writer: facts, schedules, reports, information questions, requests and instructions. Also lukewarm "neither good nor bad" verdicts (rule 4c). | ಅಂಚೆ ಕಚೇರಿ ಸಂಜೆ ಐದು ಗಂಟೆಗೆ ಮುಚ್ಚುತ್ತದೆ. ("The post office closes at five in the evening.") |
| mixed | The writer expresses both a favourable and an unfavourable evaluation, on the same or different aspects, and neither is marked as the overall verdict. | ಸೀರೆಯ ವಿನ್ಯಾಸ ಸುಂದರವಾಗಿದೆ, ಆದರೆ ಬಟ್ಟೆ ತುಂಬಾ ತೆಳು. ("The saree's design is beautiful, but the fabric is very thin.") |
| drop | The sentence is unnatural, ungrammatical or ambiguous beyond repair. Say why in the notes. | – |

**If you think a second label is also defensible**, write it in the notes as `alt: <label>`, for example `alt: mixed`.

## 3. Decision rules (apply in order)

1. **Is there any evaluative stance or emotion from the writer?** If not, the label is **neutral**. This covers:
   - facts, including facts about good or bad events (rule 6);
   - plans and schedules;
   - information questions;
   - requests and instructions.
2. **One polarity only:** label it positive or negative. Intensifiers (ತುಂಬಾ, ಬಹಳ, ಅತ್ಯಂತ) don't change the polarity.
3. **Both polarities present:**
   - **a. Explicit overall verdict:** use the verdict's polarity. Typical verdicts: ಒಟ್ಟಾರೆ ("overall"), "worth buying",
     "don't buy", "I'll come again", "I won't go again".
     - ಸ್ವಲ್ಪ ಸದ್ದು ಮಾಡುತ್ತದೆ, ಆದರೆ ಒಟ್ಟಾರೆ ಈ ಫ್ಯಾನ್ ಖರೀದಿಗೆ ಯೋಗ್ಯ ("It makes a little noise, but overall this fan is
       worth buying") → positive.
   - **b. Otherwise:** label it **mixed**. This includes plain "X is good, but Y is bad"; the clause after "but" does
     not automatically win.
4. **Negation:**
   - **a. Negated positive is negative:** ಶಿಬಿರದ ಊಟದ ವ್ಯವಸ್ಥೆ ಸಮಾಧಾನಕರವಾಗಿರಲಿಲ್ಲ ("the meal arrangements at the camp were not satisfactory").
   - **b. Negated negative is positive** (write `alt: neutral` if it reads only as "acceptable"):
     ಕಾರ್ಯಕ್ರಮದಲ್ಲಿ ಯಾವ ಗೊಂದಲವೂ ಆಗಲಿಲ್ಲ, ಎಲ್ಲವೂ ಅಚ್ಚುಕಟ್ಟಾಗಿ ನಡೆಯಿತು ("there was no confusion at the event;
     everything ran smoothly") → positive.
   - **c. Lukewarm "neither good nor bad" is neutral:** ಹೊಸ ಸಂಚಿಕೆ ಹಿಂದಿನದರಷ್ಟು ಚೆನ್ನಾಗಿಲ್ಲ, ಹಾಗಂತ ಕೆಟ್ಟದ್ದೂ ಅಲ್ಲ
     ("the new episode isn't as good as the last, but it isn't bad either") → neutral.
   - **d. Negating a fact stays neutral:** ಇಂದು ಸಂಜೆ ನೀರು ಸರಬರಾಜು ಇರುವುದಿಲ್ಲ ("there will be no water supply this
     evening").
5. **Questions:**
   - An information question is neutral, even with polarity words: ಈ ಹಾಸಿಗೆ ಮೃದುವಾಗಿದೆಯೇ ಅಥವಾ ಗಟ್ಟಿಯಾಗಿದೆಯೇ?
     ("Is this mattress soft or hard?").
   - A rhetorical or evaluative question takes the polarity it implies: ಇಷ್ಟು ಗದ್ದಲದಲ್ಲಿ ಯಾರಾದರೂ ಓದಲು ಸಾಧ್ಯವೇ?
     ("Could anyone study in this much noise?") → negative.
6. **Reported events with an obvious polarity** (a team won, a price fell, a bridge collapsed) are **neutral** unless
   the writer adds their own reaction. Write `alt: positive` or `alt: negative` if you think the event's polarity is
   also a defensible reading.
7. **The writer's emotional reaction is not neutral:** ನೆಮ್ಮದಿಯಾಯಿತು ("I felt relieved"), ಸಿಟ್ಟು ಬಂತು ("I got
   angry").
8. **Greetings, thanks and good wishes are positive.** A bare acknowledgement such as ಆಯ್ತು ("OK") is neutral.
9. **Spelling and script never change the label.** A romanized or misspelt sentence gets the same label as its
   standard Kannada-script form.

**Out of scope:** sarcasm and irony. If a sentence only makes sense as sarcasm, label what the writer means and
note `sarcasm`.

## 4. How to work

1. **Start the review page:** `E:\ECHO\.venv\Scripts\python tools\kn_eval_review\server.py --task tools\kn_eval_review\tasks\kn_second_annotation_v0.1.json`
   and open http://127.0.0.1:8765.
2. **Label every sentence:** keys `1` positive, `2` negative, `3` neutral, `4` mixed, `5` drop. Add notes for drops,
   for `alt:` labels, and for anything you found hard.
3. **Export** with "Export reviewed CSV" when all 100 are done. Your work is saved continuously, so you can stop and
   continue later.
4. **Do not change** the sentences or this folder's other files.
