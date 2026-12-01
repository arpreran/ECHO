# ECHO LID v2 — Gold Evaluation Set: Annotation Guidelines

Version 0.1 (draft for pilot) · 2026-11-30

These guidelines are for the people who label the ECHO language-identification gold set.
The gold set is used **only for evaluation**. Nothing in it may be used for training.

> **No item becomes gold without human annotation.** Every candidate starts as `unverified`.
> Machine predictions are never shown to annotators. The `weak_label` column records what the
> source corpus claims (for example "this comment came from the Kannada collection"). It is a hint
> about where the item came from, **not** an answer. Many weak labels are wrong.

---

## 1. Who annotates

* Each item is labelled independently by **two annotators** (A and B).
* Each annotator must be fluent in the item's candidate language **and** in English. For
  `ambiguous_short_word` items, at least one annotator should also know a second Dravidian language.
* A third person, the **adjudicator**, resolves disagreements (Section 8).
* Annotators work alone. Do not discuss items until both labels are submitted.
* Do not use online translators, language detectors or AI tools. Use your own knowledge. You may
  use a dictionary to check whether a word exists.

## 2. Label sets

### 2.1 Sentence label (`sentence_label`) — one per item

| Label | Use when |
|---|---|
| `en` | The text is English. |
| `kn` | The text is Kannada (any script: Kannada script or Latin letters). |
| `ta` | Tamil (any script). |
| `ml` | Malayalam (any script). |
| `te` | Telugu (any script). |
| `other_indic` | Another South Asian language (Hindi, Marathi, Bengali, Urdu, …). |
| `mixed` | Words from **two or more** of the languages above appear (code-mixing). Also fill `dominant_language`. |
| `ambiguous` | You cannot decide between two or more languages, even with the whole text. Fill `ambiguous_between`. |
| `other_language` | A language outside this list (French, Arabic, …). |
| `not_language` | No words: only emoji, numbers, URLs, punctuation, laughter. |

Named entities (Section 3.3) and `univ` tokens do **not** make a text `mixed`.
"Rashmika super acting" is `mixed` only because "super acting" is English and it is not —
it is `en` with a named entity. "Rashmika acting chennagide" **is** `mixed` (en + kn).

### 2.2 `dominant_language` — required when `sentence_label = mixed`

The language that provides the **grammar** of the sentence (the "matrix language"): the language of
the verb endings, case markers and function words. In "Naanu office ge hogbeku but meeting ide", the
case marker `ge` and verbs `hogbeku`, `ide` are Kannada, so the dominant language is `kn`, even though
English words are frequent. If there is truly no grammatical frame (a list of words), use the language
with the most tokens, and say so in `notes`.

### 2.3 Token label (`token_label`) — one per token

| Label | Use when |
|---|---|
| `en`, `kn`, `ta`, `ml`, `te`, `other_indic` | The token is a word of that language. |
| `ne` | Named entity: a person, place, organisation, film, brand, product, team. |
| `univ` | Punctuation, numbers, emoji, URLs, @mentions, #hashtags, laughter (haha, hehe), pure sounds (hmm, aaah). |
| `mixed` | One token joins two languages: `officege`, `busyaagi`, `lovepannuren`. |
| `ambiguous` | The token belongs to several languages and the context does not decide. Name them in `notes`. |
| `other` | A word of a language outside the list. |

## 3. Decision rules

### 3.1 Script does not decide language
`nanu` in Latin letters and `ನಾನು` in Kannada script are both Kannada. Label the **language**, never
the script. (The script is recorded automatically.)

### 3.2 English words inside Dravidian sentences
* An English word **spelled as English** is `en`: `office`, `meeting`, `super`, `movie`, `bro`.
* A word that was borrowed long ago and is now normally written as a native word is labelled with the
  borrowing language if speakers would not call it English (e.g. `bassu` for bus, `taimu`). If unsure,
  label `en` and write `loanword?` in `notes`.
* An English stem with a Dravidian suffix in **one** token (`officege`, `busyaagi`) is `mixed`.
  If written as two tokens (`office ge`), label each token separately (`en`, `kn`).

### 3.3 Named entities
Names of people, places, films, brands and so on are `ne`, whatever their language (`Rashmika`,
`Bengaluru`, `Kantara`, `Jio`). Titles and kinship terms used as names (`Anna`, `Akka`, `Sir`) are
words, not names: label them with their language.

### 3.4 Words shared by several Dravidian languages
Many short words exist in several languages (`naan`, `enna`, `illa`, `ide`, `amma`, `super`).
1. Use the rest of the text to decide. `naan` in "naan veetukku poren" is Tamil because `veetukku poren`
   is Tamil.
2. If the item has only that word, or the context does not decide, label the token `ambiguous` and, at
   sentence level, label `ambiguous` with `ambiguous_between` listing **every** language in which the
   form is a normal word (e.g. `kn|ta`).
3. Never guess. "Ambiguous" is a correct, valuable answer.

### 3.5 Spelling
Romanized spelling is not standardised. `hegiddiya`, `hegidiya`, `hengidiyaa` are all Kannada. Spelling
mistakes and typos do not change the language. If a token is too misspelt to recognise, label it
`ambiguous` and write `unreadable` in `notes`.

### 3.6 Other cases
* Text in a native script **plus** Latin letters is labelled as normal. Each token gets its language.
* Hindi, Marathi, Bengali, Urdu and other South Asian words are `other_indic` (sentence or token).
* A comment that is entirely English but posted on a Kannada film's page is still `en`.

## 4. Confidence and notes
* `confidence`: 3 = certain, 2 = fairly sure, 1 = guess. Items with confidence 1 from either annotator
  are always sent to adjudication.
* `notes`: anything unusual (loanword?, unreadable, offensive, contains personal data, wrong tokens).

## 5. Tokens and offsets
Tokens and their character offsets (`start`, `end`, with `end` exclusive, counted in Unicode code points
of the exact `text`) are produced by `gold_tools.py`, using the same tokenizer as ECHO. **Do not edit
tokens or offsets.** If a token boundary is wrong (e.g. a word was split), write `bad_tokenisation` in
the token's `notes` and label the parts as well as you can.

## 6. Elicited items (written by contributors)
Some strata have no suitable public text (notably informal Romanized Telugu). For these, a
**writer** types a message in response to an English scenario prompt, the way they would really type
it to a friend (informal spelling, English words where they would naturally use them).
* The writer fills `text` and `writer_intended_language`. The writer **never annotates their own items**.
* Two other annotators label elicited items exactly like corpus items.
* Writers must not copy text from the internet, and must not include real names, phone numbers or
  other personal information.
* Contributors agree that their written items are released under CC BY 4.0 as part of ECHO.

## 7. Privacy and content
Corpus items come from public YouTube comments (DravidianCodeMix, CC BY 4.0), Wikipedia (Dakshina,
CC BY-SA 4.0) and Tatoeba (CC BY 2.0 FR). If an item contains personal data (phone numbers, addresses)
or is abusive in a way you do not want to annotate, set `notes = exclude` and move on.

## 8. Agreement and adjudication (summary; full procedure in SAMPLING_AND_IAA.md)
1. Pilot: 50 items (10 per language). Compute agreement. Revise these guidelines if κ < 0.80.
2. Main round: both annotators label all items.
3. An item goes to the adjudicator if the sentence labels differ, `dominant_language` differs, any
   token label differs, or either annotator gave confidence 1.
4. The adjudicator sees both labels (not the weak label), decides, and writes a one-line reason.
5. Only agreed or adjudicated items get `status = gold`.

## 9. Worked examples (illustrative only — these sentences are NOT gold items)

| Text | sentence_label | dominant | token labels |
|---|---|---|---|
| `Naanu office ge hogbeku but meeting ide.` | mixed | kn | Naanu=kn office=en ge=kn hogbeku=kn but=en meeting=en ide=kn .=univ |
| `Enna panra?` | ta | – | Enna=ta panra=ta ?=univ |
| `naan` | ambiguous (kn\|ta\|ml\|te …) | – | naan=ambiguous |
| `Rashmika acting super` | en | – | Rashmika=ne acting=en super=en |
| `ಇವತ್ತು class ತುಂಬಾ boring ide` | mixed | kn | ಇವತ್ತು=kn class=en ತುಂಬಾ=kn boring=en ide=kn |
| `😂😂 100%` | not_language | – | all univ |
