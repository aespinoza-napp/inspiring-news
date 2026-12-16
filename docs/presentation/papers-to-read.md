# Must read before the presentation: the papers in the deck

Every paper the slides name, so you can explain each one in your own words. Part 1
is eight papers you will be asked about: read each one's abstract and the part
named under **Read**, about two hours in all. Part 2 is one sentence each.

For every paper: **what it is**, **what we take** from it, **say** (the one
sentence that links it to this work), and **if asked** (the question it may bring,
with an answer). The full references are in `docs/final_document/references.bib`
under the key given.

---

## Part 1: read these eight tonight

### 1. Guo, Schlichtkrull and Vlachos (2022), *A Survey on Automated Fact-Checking*, TACL
Key `guo2022survey`. Slides 4, 7, 13.

- **What it is:** the standard map of the field. Fact-checking is a pipeline that
  mirrors a human fact-checker: claim detection (which sentences are worth
  checking), evidence retrieval, verdict prediction, and justification (why).
- **What we take:** the shape of the CHECK lane (select, search, rank, verify) and
  the idea of measuring each stage separately, because each stage has its own errors.
- **Say:** "Our checking lane follows the survey's pipeline, and we measure it the
  same way, stage by stage."
- **If asked** "what is new, then?": the pipeline is standard on purpose. What is
  new is running it end to end for a real newspaper, in two languages, with no paid
  service, and measuring where it fails.
- **Read:** the abstract and the figure of the pipeline (section 2).

### 2. Thorne et al. (2018), *FEVER: a Large-scale Dataset for Fact Extraction and VERification*, NAACL
Key `thorne2018fever`. Slides 7, 13.

- **What it is:** the first large fact-checking benchmark: 185,445 claims made by
  altering sentences from Wikipedia, labelled Supported, Refuted or Not Enough Info,
  with Wikipedia as the only evidence.
- **What we take:** the **FEVER score**: a verdict counts as right *only if the
  evidence behind it is right too*. That is the basis of "gold substitution" on
  slide 13: judge the evidence, not only the label.
- **Say:** "FEVER counts a verdict right only with the right evidence; that is how
  we want to test the whole pipeline."
- **If asked** "why not evaluate on FEVER?": its claims are artificial (altered
  Wikipedia sentences) and its evidence is a closed Wikipedia dump. Ours are real
  news checked on the open web, which is what AVeriTeC tests.
- **Read:** the abstract, and the definition of the FEVER score in the evaluation
  section.

### 3. Schlichtkrull, Guo and Vlachos (2023), *AVeriTeC: A Dataset for Real-world Claim Verification with Evidence from the Web*, NeurIPS Datasets and Benchmarks
Key `schlichtkrull2023averitec` (and `schlichtkrull2024sharedtask`). Slides 7, 8, 13.

- **What it is:** 4,568 real claims checked by fact-checking organisations. The
  evidence comes from the web and is recorded as question–answer pairs. Four
  labels: Supported, Refuted, Not Enough Evidence, Conflicting Evidence/Cherry-picking.
  Crucially, evidence must be **published before the claim**, so a system cannot
  read the fact-check itself.
- **What we take:** our benchmark since 5 November: 140 balanced claims (35 per
  label), no evidence from the claim's day on. And its scoring idea: the evidence is
  scored *before* the label counts.
- **Say:** "AVeriTeC is real claims, real web evidence and no evidence from after
  the claim, the same conditions our pipeline works under."
- **If asked** "why balanced?": the natural split is dominated by Refuted, so a
  constant answer looks good. Balanced, chance is 25%, and always-Refuted is the
  baseline on the slide. The annotators themselves agree at κ ≈ 0.62 on the label,
  so even people are far from perfect.
- **Read:** the abstract; the section on how evidence is annotated (question–answer
  pairs); and how temporal leakage is avoided.

### 4. Glockner, Hou and Gurevych (2022), *Missing Counter-Evidence Renders NLP Fact-Checking Unrealistic for Misinformation*, EMNLP
Key `glockner2022missing`. Slides 4, 7.

- **What it is:** shows that many fact-checking datasets leak. Their evidence was
  published *after* the claim, often by the fact-checkers themselves, so a system can
  "verify" a claim by reading its verdict. With only the evidence available before
  the claim, performance drops sharply. For new misinformation, the counter-evidence
  often does not exist yet.
- **What we take:** two rules. (1) No evidence from the claim's day on in
  benchmarks. (2) When no source supports a claim, the verdict is **UNVERIFIED, not
  FALSE**: missing evidence is not evidence of falsehood. It matters most for good news:
  in our own set none of the 109 real claims is FALSE, but 34 rest on one source or
  none, so a system that read "no support" as FALSE would call true stories false.
- **Say:** "Following Glockner, a claim no source supports is UNVERIFIED, not FALSE."
- **If asked** "doesn't UNVERIFIED hide failures?": the app separates
  `searchUnavailable` (search failed) from a real UNVERIFIED, and the evaluation
  reports them apart.
- **Read:** the abstract and the introduction (the leaked-evidence argument).

### 5. Tang, Laban and Durrett (2024), *MiniCheck: Efficient Fact-Checking of LLMs on Grounding Documents*, EMNLP
Key `tang2024minicheck`. Slides 3, 8, 9.

- **What it is:** small models trained to answer one question: *does this document
  support this sentence?* Its Flan-T5-Large version (770M parameters) reaches
  GPT-4-level accuracy on that task at about 400 times lower cost. It is trained on
  synthetic data built to need several sentences of the document at once.
- **What we take:** it is used three ways. (1) It checks each sentence of a draft
  against the source it cites (step 11). (2) It judges FActScore and ALCE in the
  writing evaluation. (3) It is one of the six readers on AVeriTeC (the most
  cautious: 96 of 140 UNVERIFIED).
- **Say:** "MiniCheck is a small, local judge of whether a source supports a
  sentence. We use it to check every draft."
- **If asked** "is it reliable as a judge?": not assumed. The protocol has you
  judge 20 cited sentences blind, without seeing its score, and report the
  agreement and κ. **That hand check is not done yet**: say so. Its known weakness
  shows in a live draft of 1 Dec: a wrong figure built from two right ones passed
  at 0.956.
- **Read:** the abstract and the introduction's figure.

### 6. Min et al. (2023), *FActScore* (EMNLP) and Gao et al. (2023), *ALCE: Enabling Large Language Models to Generate Text with Citations* (EMNLP)
Keys `min2023factscore`, `gao2023alce`. Slides 4, 9.

- **What they are:** the two standard ways to measure long generated text against
  its sources.
  - **FActScore** splits a text into *atomic facts* (one fact each) and reports the
    share that a knowledge source supports. In the paper, ChatGPT's biographies
    scored about 58%.
  - **ALCE** scores citations separately from the answer. **Citation recall**: do a
    sentence's citations together support it? **Citation precision**: is each
    citation needed? A sentence with no citation counts as unsupported, so citing
    less cannot raise the score. In the paper, even the best models lacked full
    citation support about half the time.
- **What we take:** the writing evaluation: 20 drafts planned. On the first 3:
  17 of 35 facts supported, citation recall 0.54, precision 0.53, all judged by
  MiniCheck locally. Two deviations, written in the protocol
  (`backend/data/evaluation/experiments/writing/protocol.md`) before the run:
  (1) **a fact is a checkable sentence**, found by the pipeline's own claim
  extractor, not an atomic fact split by an LLM. This is stricter, because a
  sentence with two facts needs all of it supported. (2) "Citations together"
  becomes **the best single citation**, because MiniCheck scores a document by its
  best chunk. Both make the figures **lower bounds**.
- **Say:** "We evaluate the drafts the way the literature evaluates generated text
  with citations: FActScore for facts, ALCE for citations."
- **If asked** "only three drafts?": yes, preliminary, and said so. Twenty are
  planned (Groq's daily cap slowed it). The evaluation already found a real bug at a
  joint.
- **Read:** FActScore's abstract and its figure 1 (atomic facts); ALCE's definition
  of citation recall and precision.

### 7. Card et al. (2020), *With Little Power Comes Great Responsibility*, EMNLP
Key `card2020littlepower`. With Cohen (1960) and Landis and Koch (1977). Slides 4, 6, 15.

- **What it is:** many NLP experiments are *underpowered*: their test sets are too
  small to detect the differences they claim. The authors ask for power analysis
  before running an experiment.
- **What we take:** the "method before figures" stance. With 140 claims, the 95%
  interval on an accuracy is about ±8 points, so only gaps of about 15 points can
  show. So we compare on the same items (paired), report intervals, and write the
  rule before the run.
- **Cohen's κ (1960):** agreement beyond chance, κ = (observed − expected) / (1 −
  expected). 0 is chance, 1 is perfect.
- **Landis and Koch (1977):** the usual scale: below 0 poor, 0–0.20 slight,
  0.21–0.40 fair, 0.41–0.60 moderate, 0.61–0.80 substantial, 0.81–1 almost perfect.
  Our AI against the editor: κ = 0.19, "slight".
- **Say:** "At our sample sizes only large differences can show, so the method
  matters more than the figure."
- **If asked** "so are your results meaningless?": no. They answer what they can.
  The 3B is level with a constant answer; one hosted model beats it with a paired
  interval above zero; the search equals the annotator's evidence. What they cannot
  do is rank models that differ by a few points.
- **Read:** Card et al.'s abstract and introduction.

### 8. Breck et al. (2017), *The ML Test Score* (IEEE Big Data) and Sculley et al. (2015), *Hidden Technical Debt in Machine Learning Systems* (NeurIPS)
Keys `breck2017mltestscore`, `sculley2015hidden`. Slide 13, the one about the whole.

- **What they are:**
  - **Sculley et al.:** ML systems fail in ways no single model's accuracy shows:
    *entanglement* ("changing anything changes everything"), *glue code*, *pipeline
    jungles*, undeclared consumers of a model's output.
  - **Breck et al.:** a rubric of tests for an ML system in production, in four
    groups: the data, the model, the infrastructure (including the
    **integration test of the whole pipeline**), and monitoring.
- **What we take:** the argument of slide 13. Testing each component does not test
  the whole: errors compound across stages and glue fails between them. Our one real
  break, a draft whose citations no later step could read, was exactly a joint.
- **Say:** "Each part passing its tests does not make the whole right. Sculley calls
  that hidden technical debt, and the ML Test Score asks for tests of the hand-offs."
- **If asked** "which of Breck's tests do you have?": an integration test of the
  real stages with only the network faked, the lineage check and the funnel. Missing:
  tests of the whole against gold, and monitoring of verdict rates over time.
- **Read:** Sculley's sections on entanglement and glue code (2 pages); Breck's list
  of infrastructure tests.

---

## Part 2: one sentence each

| Paper | Slide | The sentence to say |
|---|---|---|
| McIntyre and Gyldensted (2017), *Constructive Journalism*, Journal of Media Innovations (`mcintyre2017constructive`) | 2 | Constructive journalism applies positive psychology to news: progress and solutions, not only problems, while keeping journalism's core functions. It is the newspaper's mission and the basis of the "positive impact" signal. |
| Hassan et al. (2017), *ClaimBuster*, KDD (`hassan2017claimbuster`) | 7 | The classic work on check-worthiness: a classifier that scores sentences as worth checking or not. Our claim selector descends from that idea, but scores by context (headline, shared names, figures). |
| Choi et al. (2021), *Decontextualization*, TACL (`choi2021decontextualization`) | 4, 7 | Rewrite a sentence so it can be read on its own ("the agency" becomes its name). We restate each claim this way before searching. |
| Chen et al. (2024), *Complex Claim Verification with Evidence Retrieved in the Wild*, NAACL (`chen2024wild`) | 7 | Real claims, open-web evidence published before the claim, the same constraint as ours. They find retrieved evidence usually covers some parts of a claim and rarely all. |
| Rothermel et al. (2024), *InFact*, FEVER workshop (`rothermel2024infact`) | 7 | The best system of the 2024 AVeriTeC shared task: it asks ten questions about a claim and lets the model write the search queries. It retrieves and re-ranks before verifying, as we do. |
| Yoon et al. (2024), *HerO*, FEVER workshop (`yoon2024hero`) | 7 | A top AVeriTeC system built only on open models (questions by an 8B Llama 3): evidence that open models can compete. |
| Zaratiana et al. (2024), *GLiNER*, NAACL (`zaratiana2024gliner`) | 11 | A small encoder that finds entities of any type you name, with no training. It beats ChatGPT on zero-shot NER in the paper; on CoNLL it is level with spaCy for us, and it also finds products and events. |
| Chen et al. (2024), *BGE M3-Embedding*, arXiv / Findings of ACL (`chen2024bgem3`) | 5, 11 | One embedding model for 100+ languages, long texts, and dense or lexical retrieval. We use it for ranking, search, duplicates and topics, so the topics cost no extra memory. |
| Tjong Kim Sang (2002) and Tjong Kim Sang and De Meulder (2003), *CoNLL NER shared tasks* (`tjongkimsang2002conll`, `tjongkimsang2003conll`) | 11 | The standard NER test sets: Spanish (2002) and English (2003), with persons, organisations, places and miscellaneous. Our 300 test sentences each come from them. |
| Petukhova and Fachada (2023), *MN-DS*, Data (`petukhova2023mnds`) | 11 | A published, hand-labelled news set with IPTC topics. A classifier trained on it got the group right on only 30 of 56 of our articles, so it was not adopted: its taxonomy sends any research story to "science". |
| Ravat and Zhao (2019), *Data Lakes: Trends and Perspectives*, DEXA; Giebler et al. (2020), *A Zone Reference Model*, EDOC (`ravat2019datalakes`, `giebler2020zone`) | 10 | Data lakes keep data in zones, from raw to ready-to-use (industry says bronze, silver, gold). Our raw, processed and exploitation layers are those zones. |
| Haveliwala (2002), *Topic-Sensitive PageRank*, WWW (`haveliwala2002topic`) | 12 | PageRank ranks a page by how often a random walk over links is on it; this version restarts the walk from a chosen set. For you does the same over shared names and topics, restarting from the reader's own stories 15% of the time. |
| LeCun (2022), *A Path Towards Autonomous Machine Intelligence*; Assran et al. (2023), *I-JEPA*, CVPR (`lecun2022path`, `assran2023ijepa`) | 16 | A JEPA predicts the *representation* of the answer in embedding space instead of generating text, so a decision is one deterministic pass. It is the "next" verifier, once there are enough checked claims to train it. |
| Rocchio (1971), relevance feedback | 5 (notes) | Move the query towards what the user marked relevant and away from what they rejected. That is what "the editor's rejections lower similar stories" does. **Not in the thesis bibliography:** add it, or drop it from slide 5's notes. |

---

## Not in the bibliography yet, but useful for slide 13

If the committee asks how to test the whole without labels, the classic reference
for "change the input in a known way and check the output changes as it must" is
**metamorphic testing**, and for NLP models **CheckList** (Ribeiro, Wu, Guestrin and
Singh, *Beyond Accuracy: Behavioral Testing of NLP Models with CheckList*, ACL
2020). CheckList's three test types are minimum-functionality tests, invariance
tests (same story in Spanish and English → same verdict) and directional tests (one
figure changed → the verdict must turn FALSE). The slide says "metamorphic" and
cites neither. Add CheckList to the thesis before you cite it out loud.
