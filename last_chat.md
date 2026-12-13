# Last chat: the presentation and the thesis, 13 Dec 2026

## The request

> modify everywhere that the part of enrichemnt is done at after reviewing inserting it on the graph and the universe.. NEO4j thing ... important to mention everywhere of the slides and on the final document also in the application of automating the things. Mention that mostly they post an article once a day monday-friday.i like slide 4 relate it to the architecture followed of raw, processed, exploitation data. In the slide 7 about benchmark of the different entities recognition and glinner it would be usefull to also say self-hosted and not and how many resources it implies. I believe it is save it. About the four measured signals it would be useful to know how the ranks are decided and that also the user could modify it as he or she want in the sense that there is a filter to require if you want to discover more positive or more of that certain topic. But the ranking is base on what and also is important to justify or at least give me a way to justify it. Also mention about the kohein's kappa that would be important. I tried Laya in that direction the only problem is that we could not verify it with data such as the one we are going to use in production/reality. I do not find clearly how the writting is reviewd or evaluate it. It is the final documment available in order to review it.? I would like a final way as pending task the full verification of the pipelines base it on some of the literature.

## The answer

I've updated both the slides and the thesis. The deck is republished at https://claude.ai/artifact/4afRG1yzFR2sAfZdXJjzWU, and the thesis rebuilds cleanly: 201 pages, no LaTeX warnings.

**Your question:** yes, the final document is available. The PDF is at `docs/final_document/main.pdf`, rebuilt with these changes. It still has 17 `\pending` placeholders left to write. To rebuild it after any edit, run `./scripts/build_thesis.sh`, which takes about 10 seconds.

### Slides

All 12 were checked in a browser; nothing runs past the margin.

- **Enrichment after publication, on every slide where it fits:**
  - **Pipeline:** a new fourth lane, PUBLISH: approve and post → enrich the post → lake and Neo4j → universe. It's now "Sixteen steps".
  - **Others:** it also appears on the starting point, storage, writing and closing slides, and in the cover's notes.
- **Publishing pace:** "1 a day, mostly, Monday to Friday: 205 of the 206 came out on a weekday."
- **Slide 4 (storage):** titled "Data architecture: raw → processed → exploitation". It cites the two papers behind this three-zone design (Ravat & Zhao 2019; Giebler et al. 2020). Neo4j and Qdrant are shown as views built from the lake. The notes say industry calls the same idea bronze, silver and gold.
- **Slide 5 (ranking):** shows the formula, `score = 0.6 × [(1 − e)·impact + e·topic] + 0.25·record + 0.15·reliability`.
  - `e` is the editor's slider: towards 0 for more positive stories, towards 1 for more of the chosen topic.
  - A table says what each signal is read from.
  - A box gives three ways to justify it: from the newspaper's mission, by measurement (AUC 0.78, against 0.65 when the 3B model chooses), and because every score splits into its named parts.
- **Slide 6:** Cohen's κ explained: agreement beyond chance, where 0 is chance and 1 is full agreement. 0.19 counts as "slight" on the usual scale (Landis & Koch 1977).
- **Slide 7:** each model now shows whether it runs on your own machine and its memory at peak. Claude is marked "No: hosted"; bge-m3 costs nothing extra because it is already loaded for search.
- **Slide 9:** now split in two:
  - **Reviewed in the app, every draft:** MiniCheck, a reviewer model scoring nine metrics against targets (85/85/80/70…), checks without a model, and rewriting.
  - **Evaluated for the thesis, 20 drafts:** FActScore and ALCE.
- **Slide 12:** "Pending: verify the whole pipeline", plus the Laya caveat: it could not be checked on data like production's.

### Thesis

- **Abstract and introduction:** name Inspiring News and its weekday pace, and add the publish → enrich → graph → universe step.
- **Data architecture:**
  - the zone architecture, with citations;
  - a new paragraph, "Published stories, enriched after review";
  - `WRITTEN_FROM` added to the graph schema figure.
- **Writing flow:** a new paragraph, "Enriched after publication".
- **News map:** a new paragraph, "Only what the newspaper publishes", with the first run's figures (69 posts brought in, none failed).
- **Laya results:** the caveat that it could not be verified on production-like data.
- **Future work:**
  - "Verifying the whole pipeline", presented as the main pending task. It follows Guo 2022, FEVER, AVeriTeC, FActScore/ALCE, Sculley 2015, the ML Test Score and Card 2020: swap in one stage's gold output at a time, check every hand-off, then run it on the newspaper's own weekday posts with two blind labellers.
  - "A trained, deterministic verifier", with the Laya caveat.
- **Scope lists:** updated to match.

### Check these

- **The four new references** (Ravat & Zhao, Giebler et al., LeCun 2022, Assran et al. 2023) were written by hand. The two data-lake papers were checked online but their page numbers were left out. Check all four against the publishers' pages.
- **"KEV model based on JEV structure":** read as JEPA. If something else was meant, the close slide and the future-work paragraph need a different name.

Sources:
- [Giebler et al., A Zone Reference Model for Enterprise-Grade Data Lake Management (preprint)](https://www.ipvs.uni-stuttgart.de/departments/as/publications/giebleca/20_zoneReferenceModel_EDOC_Preprint.pdf)
- [Ravat & Zhao, Data Lakes: Trends and Perspectives (Springer)](https://link.springer.com/doi/10.1007/978-3-030-27615-7_23)
