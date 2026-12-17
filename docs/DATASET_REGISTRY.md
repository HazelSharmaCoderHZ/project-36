# Vibly dataset registry

**Research verified:** 2026-12-17. No candidate corpus was downloaded or installed as part of this review. Counts and formats below refer to the cited publisher/maintainer version; mirrors can use different packaging. A dataset being downloadable, a repository being Apache-licensed, or a research paper being open access does not by itself grant rights to all underlying user-authored text or authorize commercial use.

## Recommendations

- **Candidate three-class sentiment benchmark: TweetEval, sentiment task (acquisition currently blocked).** It has an explicit negative/neutral/positive label set and fixed train/validation/test splits (45,615 / 2,000 / 12,284). Its 2,000-example validation split would be a small development set if written usage clearance is obtained. The source-specific and current platform terms have not been reconciled for this prototype, so do not download/process it yet.
- **Large binary comparison only: Sentiment140.** It is valuable for scale and classic social-media text, but its 1.6M training rows are automatically labelled positive/negative; neutral occurs only in the small test set. It is not a three-class training dataset. Its source has no explicit open-data license, so it is not selected as the initial training corpus.
- **Emotion: GoEmotions.** Appropriate for a separate multi-label emotion task after privacy and source-rights review. Train only from the simplified text/label view and discard IDs and author metadata when not needed.
- **Toxicity: Civil Comments.** Strongest candidate for a toxicity experiment at this scale: its publisher documents CC0, seven crowd-aggregated labels and roughly 2.0M examples. The full archive is sizable and contains sensitive/harmful text; begin with a controlled, redacted sample only after approving use and safe handling.
- **Opinion/aspect extraction: MAMS, with SemEval-2014 Task 4 as a historical baseline.** MAMS explicitly includes sentences with multiple aspects and different polarities. SemEval is clearly non-commercial and non-redistributable, so it is for academic evaluation only unless the rightsholder grants broader terms.

These are research recommendations, not legal advice or a commercial-use clearance. Unresolved rights are a stop condition: do not download or train on that candidate until the specific terms and project use are approved.

## Day 10 - TweetEval sentiment permissions review (2026-12-17)

### Finding: not cleared for this prototype

The current public sources do not establish a complete permission path for this project's intended local acquisition, Spark preprocessing, and later sentiment-model research. Accordingly, **no TweetEval data was downloaded, mirrored, or processed**. This is a conservative project decision, not a legal conclusion that the dataset can never be used.

- Cardiff NLP's [TweetEval README](https://github.com/cardiffnlp/tweeteval#license) says the aggregate benchmark is released without restrictions, but individual tasks derive from existing datasets and can carry their own terms; users must follow the original licenses and Twitter rules. It asks users to cite Barbieri et al. (2020) and the sentiment source paper, Rosenthal et al. (2017).
- The [TweetEval dataset card](https://huggingface.co/datasets/cardiffnlp/tweet_eval) describes each task as separately licensed, says all subsets require compliance with Twitter Terms of Service and Twitter API Terms, marks the collection-level license as unknown, and lists the sentiment task as **CC BY 3.0**. Under the [CC BY 3.0 deed](https://creativecommons.org/licenses/by/3.0/), reuse requires appropriate credit (including supplied creator/title/copyright/license/disclaimer notices), a link to the material and license, and an indication of changes when creating a derivative. That license permits sharing/adaptation, including commercial, at the license level; the deed explicitly warns that it may not grant all rights needed and that privacy/publicity/moral rights may require additional permission. It does not resolve separate platform or source-task conditions.
- The official [SemEval-2017 Task 4 full-data page](https://alt.qcri.org/semeval2017/task4/index.php?id=download-the-full-training-data-for-semeval-2017-task-4) offers full text without requiring users to fetch it from Twitter, but says recipients remain responsible for Twitter's terms and must delete tweets that are no longer public. It does not explain how a downstream academic prototype should establish deletion status for this historical text corpus.
- The current [X Developer Policy](https://docs.x.com/developer-terms/policy) says researcher access may be applied for, restricts redistribution of X content, and requires written X approval for specified academic distribution of IDs/content. The [X Developer Agreement](https://docs.x.com/developer-terms/agreement) limits authorized API/content uses, includes restrictions on training foundation/frontier models, and makes access subject to incorporated policy. These pages do not explicitly resolve whether processing the Cardiff/SemEval archived derivative in this standalone project is permitted without X researcher approval. The dataset-card/API language also leaves unclear how those current rules apply to this non-API mirror.
- Academic citation and public availability are established; a complete permission to acquire and process the underlying text for this academic prototype is **not**. CC BY 3.0's commercial reuse permission is conditional on its attribution requirements and does not override the unresolved platform/source-task terms, so no commercial use is cleared. Do not interpret the CC BY label as blanket permission for model training.

### Permitted project activity pending clarification

The project may cite the papers, document the public source metadata, and develop/test source-agnostic ingestion code with original synthetic fixtures. It must not fetch TweetEval text, commit or locally retain raw Tweets, create processed derivatives, train on TweetEval, or redistribute its text until the project obtains written clarification from the appropriate dataset/task organizers and, if required, X. Do not use scraping, mirrors, or credentials to bypass the restriction. A later approval should be recorded with scope, date, institution/account, permitted processing, retention/deletion duties, output/redistribution limits, and model-training rights before acquisition.

### Suitable alternatives

- **Immediate engineering substitute:** the original Vibly synthetic JSONL fixtures. They are not empirical data and must not be reported as benchmark/model results; they are safe for ingestion, Spark and report tests.
- **UCI Sentiment Labelled Sentences:** candidate only; do not acquire until source-text rights are clarified in the Day 11 review below.
- **Another candidate, not currently cleared:** Stanford SST-2 is binary movie-review sentiment, and its current Hugging Face dataset card lists the license as unknown. Do not select it without separate rights clarification.

**Day 10 decision:** no external acquisition script is provided, and the TweetEval download task is blocked pending written rights clarification. The new Spark pipeline accepts a local, normalized JSONL envelope only; synthetic regression tests verify it without downloading or using outside text. A source-specific adapter for TweetEval's paired text/label files and checksum-verified acquisition can be added after clearance.

## Day 11 - UCI Sentiment Labelled Sentences rights review (2026-12-17)

### Finding: source-text rights are unresolved; acquisition and training paused

The [UCI record for dataset 331](https://archive.ics.uci.edu/dataset/331/sentiment+labelled+sentences) identifies the 3,000-row compilation as **CC BY 4.0** and says it may be shared/adapted for any purpose with appropriate credit. The license requires creator/source attribution, a link to the license, and an indication of changes. Its deed warns the license may not grant every permission needed for third-party privacy, publicity, moral or other rights. UCI and the dataset README identify the source text as extracted from IMDb, Amazon, and Yelp review corpora. Current source-layer terms do not provide a clear, consistent grant covering this copied mixed-source corpus and downstream model training:

- [IMDb's current official data-use policy](https://help.imdb.com/article/imdb/general-information/can-i-use-imdb-data-in-my-software/G5JTRESSHJBBHTGX) limits its datasets to personal/non-commercial use and requires its supplied acknowledgment. This is not a commercial grant for review text.
- [Yelp's Dataset Terms of Use](https://s3-media3.fl.yelpcdn.com/assets/srv0/engineering_pages/bea5c1e92bf3/assets/vendor/yelp-dataset-agreement.pdf) describe access for academic/non-commercial work under a separate agreement, give a revocable, non-transferable license, restrict distribution, and impose conditions on public presentation of results. This project has not accepted that agreement for these extracted UCI sentences.
- The [McAuley Lab's Amazon review source page](https://mcauleylab.ucsd.edu/public_datasets/data/amazon_v2/) says the lab does not own the source data or offer a license and requests research use. That request does not itself settle downstream rights.
- The dataset's [UCI format/provenance README](https://github.com/practical-nlp/practical-nlp-code/blob/master/Ch4/Data/sentiment%20labelled%20sentences/readme.txt) traces the three portions to those source collections. The [Kotzias et al. KDD 2015 paper](https://doi.org/10.1145/2783258.2783380) describes the larger source corpora and sentence task. The publisher's CC BY entry is affirmative for the compilation, but the available record does not explain how source-specific restrictions were cleared or whether they cover retention and model training.

**Project decision:** do not download or train on UCI dataset 331 until written clarification establishes that this project's intended academic acquisition, local processing, model training, retention, and result publication are permitted for all included source text. We did not download it. No external files, mirrors, credentials, or scraper were used. This conservative stop is about the unresolved source-text scope, not a rejection of UCI's listed CC BY license.

**Academic use:** UCI's published license and citation are documented, but academic use of this mixed-source copy is not yet cleared because the source-layer requirements above are not reconciled with UCI redistribution. Obtain written source/rights-holder or institutional clarification before acquisition. Yelp's agreement may also require an authorized institutional user and approval of public results.

**Future product/commercial use:** **not cleared**. CC BY 4.0 allows commercial reuse at the UCI compilation-license layer with attribution and change notices, but it cannot waive IMDb's non-commercial limit or grant source permissions not held by the licensor. Do not include source text or a model trained on this corpus in a commercial Vibly product without written commercial clearance from all relevant rights holders/platforms.

If later cleared, attribution should identify Kotzias (2015), *From Group to Individual Labels Using Deep Features* (KDD 2015), the UCI dataset title and DOI `10.24432/C57604`, link CC BY 4.0, retain supplied notices, describe preprocessing/splitting, and include applicable IMDb/Amazon/Yelp provenance and terms. Proposed use remains binary: source labels `0=negative`, `1=positive`; no neutral class is inferred.

The analysis code was therefore exercised only on authored synthetic fixtures. Fixture metrics and plots are labeled synthetic and must not be described as UCI results or real-world accuracy.

### UCI dataset 331 registry record

- **Official source:** [UCI dataset 331 page and download](https://archive.ics.uci.edu/dataset/331/sentiment+labelled+sentences).
- **Citation:** Kotzias, D. (2015). *Sentiment Labelled Sentences* [Dataset]. UCI Machine Learning Repository. DOI [10.24432/C57604](https://doi.org/10.24432/C57604). Cite Kotzias, Denil, De Freitas & Smyth, *From Group to Individual Labels Using Deep Features* (KDD 2015) and applicable source datasets/terms.
- **License and attribution:** UCI lists CC BY 4.0 for the compilation. Give appropriate credit, link the license and identify modifications; retain notices if supplied. Source-text permission is unresolved as described above.
- **Records and format:** 3,000 total; 1,000 each from IMDb, Amazon and Yelp, with 500 positive and 500 negative per source. Three UTF-8 tab-separated files with sentence and binary score; no missing values according to UCI. These are publisher-listed properties, not observed local acquisition counts.
- **Labels:** `0=negative`, `1=positive`; do not infer a neutral class.
- **Intended Vibly feature:** academic CPU binary sentiment baseline and source-domain robustness exercise, only after rights clearance. It is not social-media data and must not be represented as the production model.
- **Download requirements:** official UCI archive only after written clarification of source-text terms and academic processing/model-training scope. No mirror, third-party copy, or scraper.
- **Known limitations:** English product/movie/restaurant review sentences, balanced artificial sampling, strongly polar examples selected to omit neutral, no representation of natural class prevalence, and domain shift from short social-media comments.
- **Academic suitability:** not cleared for this project until IMDb/Amazon/Yelp provenance and obligations are resolved; see the Day 11 decision.
- **Commercial suitability:** not cleared. UCI's CC BY 4.0 permission alone does not settle source-provider restrictions.
- **Verification date:** 2026-12-17; official page and publisher/source terms reviewed, but no files downloaded.

## Dataset records

### TweetEval - sentiment

- **Official source:** [Cardiff NLP TweetEval repository](https://github.com/cardiffnlp/tweeteval); [TweetEval dataset card and subset license metadata](https://huggingface.co/datasets/cardiffnlp/tweet_eval); [official text/label format](https://github.com/cardiffnlp/tweeteval/blob/main/datasets/README.txt); underlying [SemEval-2017 Task 4 data page](https://alt.qcri.org/semeval2017/task4/?id=download-the-full-training-data-for-semeval-2017-task-4).
- **Citation:** Barbieri, Camacho-Collados, Espinosa-Anke & Neves (2020), [“TweetEval: Unified Benchmark and Comparative Evaluation for Tweet Classification”](https://aclanthology.org/2020.findings-emnlp.148/). Also cite Rosenthal, Farra & Nakov (2017), [“SemEval-2017 Task 4: Sentiment Analysis in Twitter”](https://aclanthology.org/S17-2088/).
- **License / restrictions:** TweetEval says licenses apply per source task and all data use is subject to X/Twitter terms. The Cardiff NLP dataset card identifies the sentiment subset as **CC BY 3.0**; the SemEval task page separately says users receiving its full data must maintain Twitter's terms and delete tweets that are no longer public. Attribute both papers and the source. Dataset-level CC BY is not blanket permission to ignore platform/content rights.
- **Number of records:** 45,615 train + 2,000 validation + 12,284 test = **59,899** for sentiment.
- **Format:** one UTF-8 tweet per line and one integer label per line in corresponding `train_text.txt`, `train_labels.txt`, `val_*`, and `test_*` files; label mapping is documented by the benchmark. The upstream repository also has mapping files.
- **Labels:** `0=negative`, `1=neutral`, `2=positive`.
- **Intended Vibly feature:** three-class text sentiment baseline and later offline evaluation for BeforePost/CommentPilot research. Do not display predictions as live product analysis in this phase.
- **Download requirements:** Cardiff NLP is the benchmark distribution source, but Vibly acquisition is blocked pending written clarification of applicable task/platform terms. Do not download it through Cardiff, SemEval, a mirror, or another route until clearance is recorded. The SemEval full-text distribution notice requires continued compliance with X terms, including deleting tweets no longer public.
- **Known biases / limitations:** English and platform-specific; topical and temporal distribution reflects the 2016-2017 collection; sarcasm, slang, shifting meanings and class imbalance remain difficult. Dataset-card fields about collection and annotation are incomplete. Test data is a fixed benchmark and must not be used for tuning.
- **Academic suitability:** designed for cited academic benchmarking, but **not cleared for this Vibly prototype** until applicable source-task/X terms and retention obligations are resolved in writing.
- **Commercial suitability:** **not cleared**. CC BY 3.0 is permissive with attribution, but current platform terms, provenance and model-training rights need review before a commercial product use.
- **Verification date:** 2026-12-17.

### Sentiment140

- **Official source:** [Sentiment140 / Stanford project page](https://help.sentiment140.com/for-students/); legacy [Stanford archive](https://cs.stanford.edu/people/alecmgo/trainingandtestdata.zip); [TensorFlow Datasets catalog](https://www.tensorflow.org/datasets/catalog/sentiment140) used to cross-check fields and counts. The legacy project page currently redirects and may require Google sign-in; availability is not assumed from mirrors.
- **Citation:** Go, Bhayani & Huang (2009), [“Twitter Sentiment Classification using Distant Supervision”](https://cs.stanford.edu/people/alecmgo/papers/TwitterDistantSupervision09.pdf).
- **License / restrictions:** no explicit open-source/open-data license is attached to the corpus in the current dataset card; the authors made it freely available for research. Follow the applicable X/Twitter developer/content policy. “Free for research” is not commercial-use permission.
- **Number of records:** **1,600,000 train** and **498 test**. The classic six-column archive is about 77.6 MiB compressed / about 305 MiB in the TFDS representation; mirrors and conversions report different byte counts.
- **Format:** CSV without a header in the original archive: polarity, tweet ID, date, query, username, text. TFDS presents corresponding named fields.
- **Labels:** train polarity `0=negative`, `4=positive`; the small test includes manually annotated neutral `2`. Training has no neutral examples.
- **Intended Vibly feature:** separate large-scale binary benchmark / ETL scalability exercise only, if terms are approved. Not the three-class sentiment training source.
- **Download requirements:** legacy Stanford ZIP or a documented TFDS route; do not use a third-party repackaging to bypass source terms. Review handling of tweet IDs/usernames and current platform terms first.
- **Known biases / limitations:** emoticon-derived noisy labels, query/topic selection bias, English-only, 2009-era text, user identifiers in raw columns, and a 498-row test set. It does not supply neutral training examples.
- **Academic suitability:** historically used in research; use only with citation and applicable platform/source terms.
- **Commercial suitability:** **not cleared** because there is no explicit corpus license.
- **Verification date:** 2026-12-15.

### GoEmotions

- **Official source:** [Google Research GoEmotions repository](https://github.com/google-research/google-research/tree/master/goemotions); [dataset card / Apache license declaration](https://huggingface.co/datasets/google-research-datasets/go_emotions); [Google Research paper](https://aclanthology.org/2020.acl-main.372/).
- **Citation:** Demszky et al. (2020), “GoEmotions: A Dataset of Fine-Grained Emotions,” ACL 2020.
- **License / restrictions:** the repository and dataset card declare **Apache License 2.0** for the released corpus/compilation. The examples are Reddit user comments; the project should not assume that the compilation license resolves all rights in user-authored comments or Reddit's terms. Cite the paper and preserve the license/notice. Commercial use of the underlying text is **not cleared by this registry**.
- **Number of records:** **58,009 unique comments** with multiple rater annotations. The author-provided agreement-filtered split contains 43,410 train + 5,426 validation + 5,427 test = **54,263** examples.
- **Format:** three CSV files for raw annotations, with one row per rater/comment, comment ID, Reddit author/subreddit/link/parent/time metadata, and binary emotion columns; a simplified split is also supplied. Review the README/data directory before choosing the subset.
- **Labels:** 27 non-exclusive emotion categories plus Neutral; multi-label, not a three-class sentiment corpus.
- **Intended Vibly feature:** offline emotion classification research, separate from sentiment and toxicity outputs.
- **Download requirements:** small CSVs are linked from the official repository and hosted by Google Research. Before access, confirm source terms. Prefer the simplified split; remove username, comment IDs, subreddit, timestamps and other unneeded metadata before storage. Keep text out of logs.
- **Known biases / limitations:** Reddit and subreddit selection bias; English only; comments are short; annotation was by English-speaking crowdworkers in India; class frequencies are highly uneven; the authors flag potentially problematic content and annotation bias. The dataset can contain profanity or other harmful content.
- **Academic suitability:** suitable for cited academic experiments with privacy-aware handling and acknowledgment of its declared license and data provenance.
- **Commercial suitability:** **conditional / not cleared** for user-authored Reddit text; obtain rights/platform review before product training even though the repository declares Apache 2.0.
- **Verification date:** 2026-12-15.

### Civil Comments / Jigsaw Unintended Bias in Toxicity Classification

- **Official source:** [TensorFlow Datasets Civil Comments catalog](https://www.tensorflow.org/datasets/catalog/civil_comments) and its [Jigsaw Kaggle data page](https://www.kaggle.com/c/jigsaw-unintended-bias-in-toxicity-classification/data); original paper: [Borkan et al. (2019)](https://arxiv.org/abs/1903.04561).
- **Citation:** Borkan, Dixon, Sorensen, Thain & Vasserman (2019), “Nuanced Metrics for Measuring Unintended Bias with Real Data for Text Classification,” Companion Proceedings of The Web Conference 2019.
- **License / restrictions:** TFDS states the dataset and underlying Civil Comments text are **CC0**. The underlying source includes public comments from third-party news sites; CC0 does not erase privacy, personality, platform, or other third-party rights. Cite the original authors and review source policies before product use.
- **Number of records:** TFDS default config: 1,804,874 train + 97,320 validation + 97,320 test = **1,999,514**. TFDS reports about 427 MiB download and 1.54 GiB expanded dataset.
- **Format:** original Kaggle challenge files are CSV; TFDS exposes split records with text, metadata, parent text where available and floating-point label fractions.
- **Labels:** seven crowd-aggregated scores in [0,1]: toxicity, severe toxicity, obscene, threat, insult, identity attack, sexual explicit. They are annotator proportions, not universally calibrated probabilities. Identity-mention annotations are available only on a smaller subset.
- **Intended Vibly feature:** offline toxicity-signal research and fairness/error analysis. Not automatic moderation or an account penalty system.
- **Download requirements:** Kaggle competition access/terms or TFDS download route. A complete download needs hundreds of MiB plus more than a GiB extracted; use a documented, approved sample for development. Treat raw text as sensitive and suppress it in logs/reports.
- **Known biases / limitations:** annotator disagreement and thresholds; demographic identity mentions can correlate spuriously with toxicity labels; the source is English news-site comments from 2015-2017, not Vibly comments; comments may contain hateful, abusive or sexual content. Parent-text split leakage is documented for context features. Do not use protected-identity labels as a substitute for auditing.
- **Academic suitability:** suitable for research under CC0 with citation, careful content handling and bias evaluation.
- **Commercial suitability:** CC0 is commercially permissive at the dataset-license level, but this is **not a blanket clearance** for residual privacy/personality, source-site terms, or harmful-content handling. Review before product use.
- **Verification date:** 2026-12-15.

### TweetEval toxicity subsets (HateEval and OffensEval)

- **Official source:** [TweetEval repository and license notice](https://github.com/cardiffnlp/tweeteval), with underlying [SemEval-2019 Task 5](https://competitions.codalab.org/competitions/19935) and [SemEval-2019 Task 6](https://alt.qcri.org/semeval2019/task6/) task sources.
- **Citation:** cite TweetEval (Barbieri et al., 2020) and the original task paper for each subset.
- **License / restrictions:** HateEval is marked “permission required” by the TweetEval dataset card; the Offensive subset's license is undefined there. X/Twitter terms also apply. Do not download/use until the relevant permission is obtained and documented.
- **Number of records:** HateEval 9,000 train / 1,000 validation / 2,970 test (**12,970**); OffensEval 11,916 / 1,324 / 860 (**14,100**).
- **Format:** newline-separated text and integer labels in TweetEval task format.
- **Labels:** binary non-hate/hate and non-offensive/offensive, respectively.
- **Intended Vibly feature:** possible toxicity/offensive-language benchmark comparison, not moderation ground truth.
- **Download requirements:** repository access does not remove the source-task permission requirement; obtain permission first.
- **Known biases / limitations:** English Twitter data, narrow binary definitions, task and annotation bias, and platform/time drift.
- **Academic suitability:** only after following the task-specific permission and citation conditions.
- **Commercial suitability:** not cleared; do not use for product training without written permission and terms review.
- **Verification date:** 2026-12-15.

### SemEval-2014 Task 4 ABSA (Restaurants and Laptops)

- **Official source:** [SemEval-2014 Task 4 data and tools](https://alt.qcri.org/semeval2014/task4/index.php?id=data-and-tools); downloads are linked through META-SHARE. [Task paper](https://aclanthology.org/S14-2004/).
- **Citation:** Pontiki et al. (2014), “SemEval-2014 Task 4: Aspect Based Sentiment Analysis,” SemEval 2014, pp. 27-35.
- **License / restrictions:** the task paper identifies the XML data as **non-commercial, no redistribution** through META-SHARE and says the data were collected under fair use and source-provider terms. The official task page links source terms. Academic use must follow those terms; commercial use is not permitted by the identified terms absent separate permission.
- **Number of records:** restaurant: 3,041 train + 800 test = 3,841 sentences; laptop: 3,045 + 800 = 3,845; **7,686 sentences total**. Aspect annotations are more numerous than sentences.
- **Format:** XML sentence records with aspect-term spans/offsets and polarity; aspect-category annotations are provided for supported subtasks.
- **Labels:** positive, negative, neutral, conflict. Restaurant categories include food, price, service, ambience and miscellaneous.
- **Intended Vibly feature:** academic aspect/opinion target extraction and per-aspect polarity baseline; useful as a small controlled evaluation set, not as social-network text.
- **Download requirements:** obtain via the official SemEval page/META-SHARE and accept the displayed data license. Do not redistribute the XML or place raw files in Git.
- **Known biases / limitations:** small, English, review-domain-specific, old, and not social-media text; aspect terms/categories are domain-specific. Conflict can represent mixed polarity and should not be silently folded into a three-class task.
- **Academic suitability:** yes for non-commercial research under the dataset license and proper citation.
- **Commercial suitability:** no under the identified non-commercial license unless the rights holder grants other terms.
- **Verification date:** 2026-12-15.

### MAMS (Multi-Aspect Multi-Sentiment)

- **Official source:** [SIAT NLP MAMS repository](https://github.com/siat-nlp/MAMS-for-ABSA) and [EMNLP-IJCNLP paper](https://aclanthology.org/D19-1654/).
- **Citation:** Jiang et al. (2019), “A Challenge Dataset and Effective Models for Aspect-Based Sentiment Analysis,” EMNLP-IJCNLP 2019.
- **License / restrictions:** the public repository declares **Apache License 2.0**. Confirm the license covers the specific XML data files and the underlying review text before use; repository software license alone may not resolve source-review rights. Treat commercial use as **unresolved pending rights review**.
- **Number of records:** ATSA: 11,186 train + 1,332 validation + 1,336 test = **13,854 aspect annotations**. ACSA: 7,090 + 888 + 901 = **8,879 category annotations**. These are annotation counts; sentences may yield multiple aspect records. The paper selects examples with multiple aspects and differing polarities.
- **Format:** XML `train.xml`, `val.xml`, `test.xml` for each ATSA/ACSA task, hosted in the repository's `data/MAMS-*/raw/` folders.
- **Labels:** positive, negative, neutral, conflict; ATSA includes aspect term and offsets, ACSA uses aspect categories. MAMS is designed to challenge models with multiple aspects and different polarities in a sentence.
- **Intended Vibly feature:** aspect/opinion mining experiments and multi-aspect robustness evaluation.
- **Download requirements:** repository clone/archive provides the files. Check the repository and source-review terms at time of acquisition; do not include its XML in this repository.
- **Known biases / limitations:** small English restaurant-review domain, not social media; task-specific review vocabulary; multiple aspect annotations per sentence mean row-level random splits can leak the same sentence across partitions. Split/group by sentence ID.
- **Academic suitability:** suitable for cited academic research subject to source review terms.
- **Commercial suitability:** **not cleared** until rights in the review text and dataset scope of Apache 2.0 are confirmed.
- **Verification date:** 2026-12-15.

## Safe data handling and provenance

- Store manually acquired corpora under `data/raw/<dataset>/`; store cleaned/derived features under `data/processed/<dataset>/`; keep only approved synthetic or irreversibly redacted tiny examples in `data/samples/`; keep aggregate-only charts/tables in `data/reports/`.
- The `.gitignore` excludes all contents of those data directories except `.gitkeep` and specifically authored synthetic source fixtures, including `data/samples/day11_synthetic_reviews.jsonl`, `data/samples/day11_synthetic_social_comments.jsonl`, and `data/samples/day12_vader_evaluation.jsonl`; it also excludes generated model/checkpoint paths and common model binaries. Do not force-add corpora, model weights, personal test data, user-uploaded content, or Vibly comments.
- Keep a local-only manifest with source URL, access date, exact license/version, checksum, split counts, transformation code version, and citation. Do not put raw comments, usernames, tweet IDs, or account identifiers in console output, test failures, screenshots, reports, or logs.
- Remove identity/account metadata when it is not necessary for the experiment. For toxic/emotional corpora, use aggregate statistics and non-content identifiers in logs; do not print or paste harmful text.
- Only public benchmark data with documented permission can enter offline experiments. Never train/evaluate on private Vibly posts or comments, and do not send dataset or Vibly text to external APIs.

## Day 12 - VADER engine and authored evaluation (2026-12-17)

- **Official project/package:** [cjhutto/vaderSentiment](https://github.com/cjhutto/vaderSentiment) and [PyPI vaderSentiment](https://pypi.org/project/vaderSentiment/). The pinned dependency is `vaderSentiment==3.3.2` in the isolated `.venv-ml` environment. The PyPI release is a universal wheel; it was installed and imported successfully on Python 3.11.9. No Java, Spark, or external service is needed by the standalone service.
- **License and bundled resources:** The project/package repository declares the MIT License; the package includes the VADER sentiment lexicon and emoji lexicon. Vibly pins and uses that package and records the project attribution. Retain the MIT notice and cite the VADER paper when distributing derivative software or results. The upstream README also acknowledges George Berry, Ewan Klein, and Pierpaolo Pantone for contributions; Vibly records those credits. The Git repository also contains supplementary research resources/datasets; Vibly did not clone/download those or any optional corpus.
- **Citation:** C.J. Hutto and Eric Gilbert (2014), “VADER: A Parsimonious Rule-based Model for Sentiment Analysis of Social Media Text,” *Proceedings of the Eighth International AAAI Conference on Weblogs and Social Media*, 216–225, [DOI: 10.1609/icwsm.v8i1.14550](https://doi.org/10.1609/icwsm.v8i1.14550). Attribute the Python package to C.J. Hutto and retain the upstream MIT license and notices.
- **Method:** VADER is a lexicon-and-rule-based sentiment analyzer, not a trained ML classifier. The `compound` value is a normalized sentiment score in [-1, 1], not a probability or confidence. Vibly maps `compound >= 0.05` to positive, `compound <= -0.05` to negative, and intermediate values to neutral, as documented upstream. It returns the positive/neutral/negative component scores. Input case, negation, punctuation, and emoji are passed through; private input is not logged.
- **Authored evaluation data:** `data/samples/day12_vader_evaluation.jsonl` is a 36-example synthetic English fixture (12 per human-assigned class), with a checksum and label freeze declaration in `docs/day12_vader_evaluation_manifest.json`. Labels were authored before model evaluation and are never VADER-generated ground truth. Categories include negation, emoji, mixed opinion, sarcasm, informal language, neutral facts, and ambiguous statements. The data is illustrative only; one author's judgments and tiny size do not establish production or real social-media quality.
- **Experimental ML comparison:** Day 11's TF-IDF + Logistic Regression remains separate. On the 24 positive/negative fixture rows only, the binary ML classifier is retrained from the authored Day 11 training split and configuration is selected on its validation split. No neutral ground-truth label is invented. For VADER's neutral prediction on this binary subset, the evaluator uses an explicit abstention column; it is wrong for accuracy and a missed true class for recall.
- **Usage suitability:** MIT permits use, modification, distribution, and commercial use subject to its conditions and notice obligations. This clears use of the VADER software/package at the license layer, not all third-party rights, brand claims, or separate dataset rights. The VADER engine does not clear TweetEval, UCI review text, or any other corpus. Follow upstream notices and retain citation/attribution. Verification date: 2026-12-17.
- **Local scale test:** The separate, incremental workload generator creates fictional records with unique synthetic IDs and explicit `is_synthetic=true`. The Spark benchmark executed 1,000 and 10,000 rows only. Larger configurable sizes (100,000 and 1,000,000) remain unexecuted. Detailed local timings live in the ignored report `data/reports/day12_spark_benchmark.json` and are summarized in PROJECT_PROGRESS.md; generated data is not committed.
