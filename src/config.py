"""Central configuration — all parameters live here.

Never hardcode paths, model names, or numeric constants outside this file.
Pin exact model/SDK versions at implementation time and document them here.
"""

from fractions import Fraction
from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent

DATA_RAW = ROOT / "data" / "raw" / "e2e_docs_snapshot"
DATA_PROCESSED = ROOT / "data" / "processed"
DATA_EVAL = ROOT / "data" / "evaluation"
PILOT_DIR = ROOT / "data" / "pilot"  # pilot sets (catalogue.py, scoring_store.py)
PILOT_RUNS_FILE_NAME = "runs.jsonl"  # run log inside each pilot set; other pilot files reuse the
# names of the evaluation artefacts below (QUESTIONS_FILE.name, GROUND_TRUTH_FILE.name, ...)
CHROMA_DIR = ROOT / "chroma_db"
DOCS_DIR = ROOT / "docs"

DOCUMENTS_FILE = DATA_PROCESSED / "documents.jsonl"
SNAPSHOT_INFO_FILE = DOCS_DIR / "corpus_snapshot.txt"  # versioned: commit, dates, SHA-256 per file
SECTIONS_FILE = DATA_PROCESSED / "sections.jsonl"
SECTION_INDEX_FILE = DATA_PROCESSED / "section_index.md"  # lookup list for annotation (D29)
CORPUS_MANIFEST_FILE = DOCS_DIR / "corpus_manifest.csv"
CHUNKS_C1_FILE = DATA_PROCESSED / "chunks_c1.jsonl"
CHUNKS_C2_FILE = DATA_PROCESSED / "chunks_c2.jsonl"
CHUNKS_C3_FILE = DATA_PROCESSED / "chunks_c3.jsonl"

QUESTIONS_FILE = DATA_EVAL / "questions.csv"
GROUND_TRUTH_FILE = DATA_EVAL / "ground_truth.csv"
CATALOGUE_FREEZE_FILE = DATA_EVAL / "catalogue_freeze.json"  # SHA-256 of the frozen catalogue (D30)
CATALOGUE_PLAN_FILE = DATA_EVAL / "catalogue_plan.csv"  # random sampling plan of the slots (D31)
CATALOGUE_OVERLAP_FILE = DATA_EVAL / "catalogue_overlap.csv"  # same-content sections (ADR 0049)
CATALOGUE_REVIEW_FILE = (
    DATA_EVAL / "catalogue_review.csv"
)  # AI review suggestions and decisions (D31)
CLOSED_BOOK_FILE = (
    DATA_EVAL / "closed_book_screen.csv"
)  # answers without context and Jonas' verdicts (D38, D40)
RETRIEVED_RESULTS_FILE = DATA_EVAL / "retrieved_results.csv"
CONTROL_RETRIEVED_FILE = DATA_EVAL / "retrieved_results_control.csv"  # control K1 (D26)
GENERATED_ANSWERS_FILE = DATA_EVAL / "generated_answers.csv"
GENERATED_ANSWERS_CONTROL_FILE = DATA_EVAL / "generated_answers_control.csv"  # control K0 (D41)
GENERATION_RUNS_FILE = DATA_EVAL / "generation_runs.jsonl"  # generation + later steps (D33)
GENERATION_JOURNAL_FILE = DATA_EVAL / "generation_journal.jsonl"  # raw API responses (D50)
SCORES_FILE = DATA_EVAL / "scores.csv"
# Blind rubric scoring (D32): the rater fills the sheet while reading the packet; the key that maps
# each code to its strategy is opened only by `evaluate_answers.py --mode summarise`.
SCORING_SHEET_FILE = DATA_EVAL / "scoring_sheet.csv"
SCORING_PACKET_FILE = DATA_EVAL / "scoring_packet.md"
SCORING_KEY_FILE = DATA_EVAL / "scoring_key.csv"
SCORING_ITEMS_FILE = DATA_EVAL / "scoring_items.jsonl"  # blind items for the scoring page (D34)
KEY_POINTS_FILE = (
    DATA_EVAL / "key_points.csv"
)  # key points per question, frozen before scoring (D35)
SCORING_CHECKS_FILE = DATA_EVAL / "scoring_checks.csv"  # checks behind every derived score (D35)
# Control K0 (D41): own scoring set, scored after C1-C3 with the same frozen key points
SCORING_ITEMS_CONTROL_FILE = DATA_EVAL / "scoring_items_control.jsonl"
SCORING_SHEET_CONTROL_FILE = DATA_EVAL / "scoring_sheet_control.csv"
SCORING_CHECKS_CONTROL_FILE = DATA_EVAL / "scoring_checks_control.csv"
SCORES_CONTROL_FILE = DATA_EVAL / "scores_control.csv"
# Retrieval metrics per question, strategy and relevance rule (src/evaluate_retrieval.py, D12)
RETRIEVAL_SCORES_FILE = DATA_EVAL / "retrieval_scores.csv"
CONTROL_RETRIEVAL_SCORES_FILE = DATA_EVAL / "retrieval_scores_control.csv"  # control K1 (D26)

# ---------------------------------------------------------------------------
# Corpus (D19, D38)
# ---------------------------------------------------------------------------
CORPUS_REPO_URL = "https://github.com/tester-army/e2e.git"
CORPUS_COMMIT = "ef977f4856da009cac26d78d2e9bb14e5991ee41"  # 17.10.2026 (D38)
CORPUS_ROOT = "docs"  # documentation root in the repository; the snapshot mirrors it in DATA_RAW
CORPUS_PAGE_SUFFIX = ".mdx"  # page files below CORPUS_ROOT; they must equal the navigation's pages
CORPUS_NAV_FILE = "docs.json"  # Mintlify navigation: tabs, groups, pages
CORPUS_PROVIDER_SNIPPET = "snippets/model-provider.jsx"  # data of the <ModelProvider> component
CORPUS_SUPPORT_FILES = (CORPUS_NAV_FILE, CORPUS_PROVIDER_SNIPPET)  # copied with the pages
# Areas: the navigation groups in order; pages listed directly under a tab (Examples) form one area
# named after the tab (D38). ingest.py stops if the navigation differs.
CORPUS_AREAS = (
    "Get started",
    "Platforms",
    "Features",
    "Models and agents",
    "Run in CI",
    "Hosted browsers and devices",
    "Extend",
    "Deep dive",
    "Migrate",
    "Test API",
    "Project",
    "Web",
    "Mobile",
    "Engine contract",
    "Examples",
)
TOKEN_ENCODING = "cl100k_base"  # tiktoken 0.13.0, pinned in pyproject.toml
SECTION_MAX_LEVEL = 3  # H1-H3 headings become sections (sections.jsonl, C3 boundaries; D19, D21)

# ---------------------------------------------------------------------------
# Chunking parameters (D5, D6, D21, D26)
# ---------------------------------------------------------------------------

# C1: fixed-size, no overlap
C1_CHUNK_SIZE = 500  # tokens
C1_OVERLAP = 0

# C2: fixed-size, with overlap  — strong baseline (Qu et al. 2025)
C2_CHUNK_SIZE = 500  # tokens
C2_OVERLAP = 100  # tokens

# C3: structure-based (H2/H3 boundaries; every document starts with its H1; D21)
C3_MAX_TOKENS = 800  # hard cap per chunk; oversized sections split by paragraph
C3_MIN_TOKENS = 50  # floor: shorter segments merge into a neighbour first (D21)

# Size-matched control (D26): fixed windows of the rounded mean C3 chunk length, no overlap;
# retrieval only. Not in STRATEGY_IDS: the experiment compares C1-C3 (D5). chunking.py aborts if
# this value no longer equals the rule (round half up of the mean C3 chunk length).
K1_CHUNK_SIZE = 375  # tokens; rounded mean of the C3 chunks at ef977f4, measured 18.10.2026
K1_OVERLAP = 0
CONTROL_STRATEGIES = {"K1": f"fixed_{K1_CHUNK_SIZE}_no_overlap"}
# Control K0 (D38, D41): the same questions answered without retrieval (closed-book prompt, D40).
# Not a chunking strategy: not in STRATEGY_IDS, no chunks; used by generate.py and the K0 scoring.
CONTROL_ANSWER_STRATEGIES = {"K0": "closed_book"}

STRATEGY_IDS = {
    "C1": "fixed_500_no_overlap",
    "C2": "fixed_500_overlap_100",
    "C3": "structure_h2h3",
}

CHUNK_FILES = {
    "C1": CHUNKS_C1_FILE,
    "C2": CHUNKS_C2_FILE,
    "C3": CHUNKS_C3_FILE,
}

EMBEDDING_FILES = {
    "C1": DATA_PROCESSED / "embeddings_c1.npz",
    "C2": DATA_PROCESSED / "embeddings_c2.npz",
    "C3": DATA_PROCESSED / "embeddings_c3.npz",
}
QUERY_EMBEDDINGS_FILE = DATA_EVAL / "query_embeddings.npz"
EMBEDDING_RUNS_FILE = DATA_PROCESSED / "embedding_runs.jsonl"

CHROMA_COLLECTIONS = {
    "C1": "rag_c1",
    "C2": "rag_c2",
    "C3": "rag_c3",
}

# Files and index of the control K1 (D26), kept apart from the experiment mappings above.
CONTROL_CHUNK_FILES = {"K1": DATA_PROCESSED / "chunks_k1.jsonl"}
CONTROL_EMBEDDING_FILES = {"K1": DATA_PROCESSED / "embeddings_k1.npz"}
CONTROL_COLLECTIONS = {"K1": "rag_k1"}

# ---------------------------------------------------------------------------
# Retrieval parameters (D14)
# ---------------------------------------------------------------------------
TOP_K = 5  # constant — do NOT vary; would introduce a second independent variable
SCORE_TOLERANCE = 1e-5  # Chroma vs exact NumPy cosine (float32), D24
# HNSW ef_search and ef_construction = max(collection size, this); >= size: exhaustive search (D24).
HNSW_MIN_BREADTH = 100  # Chroma default for both
# Chroma distance (D24). Results are read as similarity = 1 - distance and checked against exact
# cosine; for unit-length OpenAI vectors that holds for "cosine" (and "ip"), not for "l2".
CHROMA_SPACE = "cosine"
# Model-vintage check (D24): measured 13.10.2026, same model >= 0.99996, different chunks <= 0.84.
CANARY_MIN_COSINE = 0.999
CANARY_PROBE_POSITIONS = (
    0.0,
    0.5,
    1.0,
)  # relative positions of re-embedded texts: first, middle, last
# several IDs in one field of ground_truth.csv and in the sources of generated_answers*.csv
ID_SEPARATOR = ";"

# A chunk counts as relevant if its token span overlaps a relevant section by at least
# this many tokens (D19).
RELEVANCE_MIN_OVERLAP = 1
SENSITIVITY_MIN_OVERLAP = 100  # sensitivity check for the retrieval evaluation

# ---------------------------------------------------------------------------
# Question catalogue (D17, D29, D30)
# ---------------------------------------------------------------------------
# Allowed values of questions.csv `type` and `difficulty` with their quotas; both sum to the
# catalogue size (48). `difficulty` holds the construction class (D29).
QUESTION_TYPES = {
    "factual": 12,
    "procedural": 12,
    "conceptual": 12,
    "comparative": 6,
    "limitation": 6,
}
QUESTION_CLASSES = {"single": 12, "multi-section": 12, "detail": 12, "paraphrase": 12}
# Minimum number of questions with a relevant section in an area; a question counts for every area
# it touches (D29). Equal to the area's slots (ADR 0039).
AREA_MIN_QUESTIONS = {
    "Get started": 2, "Platforms": 2, "Features": 2, "Models and agents": 2, "Run in CI": 2,
    "Hosted browsers and devices": 2, "Extend": 1, "Deep dive": 3, "Migrate": 4, "Test API": 7,
    "Project": 12, "Web": 2, "Mobile": 2, "Engine contract": 4, "Examples": 1,
}  # fmt: skip
DETAIL_MAX_ANSWER_WORDS = 30  # `detail`: reference answer at most this many words (D29)
# Relevant sections per class (D29): `multi-section` at least this many independent sections
# (a section inside another listed one does not count); single/detail/paraphrase exactly this many.
MULTI_SECTION_MIN_SECTIONS = 2
SINGLE_CLASS_SECTIONS = 1
# `check` report only: count multi-section questions whose sections lie on at least this many pages
CATALOGUE_REPORT_MIN_PAGES = 2
CATALOGUE_EXCERPT_CHARS = 60  # `catalogue.py find`: context characters on each side of a match
CATALOGUE_HEADING_SEPARATOR = " › "  # heading path in section_index.md, find and show
# Editor: site-relative doc links ("/ci#mobile-jobs") in the formatted view point to the public docs
CORPUS_SITE_URL = "https://e2e.tester.army/docs"
# Random sampling plan (D31): one starting section per slot, drawn by text length from the
# innermost H2/H3 sections of an area with SHA-256 of "{seed}:{area}:{k}" (version-independent).
CATALOGUE_SEED = 20261014  # fixed on 14.10.2026, the date of the decision; never tuned
# Slots per area (ADR 0039): share of the corpus tokens, every area at least 1, the rest by largest
# remainder; written as literals so a corpus change cannot shift them. Sums to the catalogue size.
CATALOGUE_AREA_SLOTS = {
    "Get started": 2, "Platforms": 2, "Features": 2, "Models and agents": 2, "Run in CI": 2,
    "Hosted browsers and devices": 2, "Extend": 1, "Deep dive": 3, "Migrate": 4, "Test API": 7,
    "Project": 12, "Web": 2, "Mobile": 2, "Engine contract": 4, "Examples": 1,
}  # fmt: skip
CATALOGUE_RESERVE = dict(CATALOGUE_AREA_SLOTS)  # replacement sections per area (ADR 0039)
CATALOGUE_SKIP_REASONS = (
    "code-or-links",
    "too-short",
    "duplicate-topic",
    "no-answerable-content",
    "content-elsewhere",  # ADR 0031, Nachtrag 11.11.2026
)
CATALOGUE_SKIP_MIN_TOKENS = 50  # `too-short`: starting section under this many tokens
CATALOGUE_PLAN_STATUSES = ("open", "used", "skipped", "reserve")
CATALOGUE_SLOT_FORMAT = "S{:02d}"  # slot IDs S01 … S48 in the plan
# AI review log (D31): kinds of suggestions and their decisions
CATALOGUE_REVIEW_KINDS = ("missing_section", "wording", "fact", "class")
CATALOGUE_REVIEW_DECISIONS = ("open", "accepted", "rejected")
# Closed-book screen (D38, D40): "" = not judged, "hit" = the answer without context hits the core
# point of the reference answer (retrieval-independent), "miss" = it does not or only partly.
CLOSED_BOOK_VERDICTS = ("", "hit", "miss")
CLOSED_BOOK_MIN_DEPENDENT_SHARE = Fraction(2, 3)  # at least this share retrieval-dependent (D38)
# Question IDs written by the editor: pattern for existing IDs and format of new ones
QUESTION_ID_PATTERN = r"Q\d+"
QUESTION_ID_FORMAT = "Q{:03d}"
# Word comparison for the paraphrase rule (D29): lowercase words matching the pattern, minus
# stopwords; camelCase identifiers also count by their parts. Words of at least
# CATALOGUE_FOLD_MIN_LENGTH characters also match without a trailing s/es and with ies -> y, and
# two words match if they share a prefix of at least max(CATALOGUE_PREFIX_MIN, length of the
# shorter word - CATALOGUE_PREFIX_SLACK) characters (watch/watchers, mounted/mounting). The rule
# errs towards reporting a shared word.
CATALOGUE_WORD_PATTERN = r"[a-z0-9]+"
CATALOGUE_CAMEL_BOUNDARY = r"(?<=[a-z0-9])(?=[A-Z])"
CATALOGUE_FOLD_MIN_LENGTH = 4
CATALOGUE_PREFIX_MIN = 4
CATALOGUE_PREFIX_SLACK = 3
CATALOGUE_STOPWORDS = (
    "a", "about", "am", "an", "and", "are", "as", "at", "be", "been", "being", "but", "by",
    "can", "could", "did", "do", "does", "done", "e2e", "for", "from", "had", "has", "have", "he",
    "here", "how", "i", "if", "in", "into", "is", "it", "its", "may", "me", "might", "must",
    "my", "no", "not", "of", "on", "onto", "or", "our", "over", "shall", "she", "should", "so",
    "than", "that", "the", "their", "them", "then", "there", "these", "they", "this", "those",
    "to", "under", "was", "we", "were", "what", "when", "where", "which", "who", "whom",
    "whose", "why", "will", "with", "without", "would", "you", "your",
)  # fmt: skip
# Editor aids (ADR 0049). Literal duplicates: another section's own text shares a run of at least
# this many words (lowercase, CATALOGUE_WORD_PATTERN); the excerpt shows at most this many words.
CATALOGUE_DUPLICATE_MIN_WORDS = 8
CATALOGUE_DUPLICATE_EXCERPT_WORDS = 24
# A run found in more sections than this is a template (config snippet, link text), not a duplicate
CATALOGUE_DUPLICATE_MAX_SECTIONS = 8
# Runs entirely inside code blocks of these languages are examples, not duplicate facts (shell
# commands still count)
CATALOGUE_DUPLICATE_SKIP_FENCES = (
    "ts",
    "tsx",
    "js",
    "jsx",
    "mjs",
    "cjs",
    "typescript",
    "javascript",
)
CATALOGUE_DUPLICATE_VISIBLE = 10  # "Also covered elsewhere": rows shown before "Show all"
# Type suggested from the written question: (type, pattern) in order, first match wins; matched
# against the lowercased question with typographic apostrophes straightened. Jonas confirms it.
QUESTION_TYPE_HINTS = (
    ("comparative", r"\b(difference|differ|versus|vs\.?|compared?|instead of)\b"),
    ("limitation", r"\b(can't|cannot|not support\w*|unsupported|limits?|limitations?|fails?)\b"),
    ("procedural", r"\b(how (do|can|should) (i|you|we)|how to)\b"),
    ("conceptual", r"\b(why|purpose|when should)\b"),
    ("factual", r"^(what|which|where|when|who|does|do|is|are|can)\b"),
)
# Guide per construction class (D29), shown above the form: the rule in one sentence and prompts
# that are the same for every section, so they never suggest content.
CATALOGUE_CLASS_GUIDE = {
    "single": {
        "rule": "The answer is the main content of this one section; no other section holds it.",
        "prompts": (
            "What is the one thing this section is mainly about?",
            "What would a developer need it for, in a sentence of your own?",
        ),
    },
    "multi-section": {
        "rule": "The answer needs at least two sections, and every one of them adds a part.",
        "prompts": (
            "Which part of this section only makes sense together with another section?",
            "Which other section completes it? Add it under Relevant sections.",
            "Does your answer contain a part from every listed section?",
        ),
    },
    "detail": {
        "rule": "One section, one single fact; the answer has at most 30 words.",
        "prompts": (
            "Which single value, name, limit or default does this section state?",
            "Is that fact stated only here? Check Also covered elsewhere.",
        ),
    },
    "paraphrase": {
        "rule": "One section; the question shares no content word with its heading or page title.",
        "prompts": (
            "What does this section say, put into your own everyday words?",
            "Which words of the headings must your question avoid? The checks show them.",
        ),
    },
}

# ---------------------------------------------------------------------------
# LLM / Embedding (D15, D16)
# ---------------------------------------------------------------------------
# Embedding model (D23): OpenAI offers only the alias as snapshot, so vectors are stored once (D24).
EMBEDDING_MODEL = "text-embedding-3-large"
EMBEDDING_DIMENSIONS = 3072  # model default
EMBEDDING_BATCH_SIZE = 100  # API: <= 2048 inputs and <= 300,000 tokens per request
EMBEDDING_PRICE_PER_MTOK = 0.13  # USD per 1M input tokens, OpenAI model page, accessed 13.10.2026
# Answer model (D33): pinned 17.10.2026; OpenAI offers only the alias, so answers are generated
# once and the model the API reports is logged per run.
LLM_MODEL = "gpt-6-luna"
LLM_REASONING_EFFORT = "none"  # the only effort at which the API accepts a temperature (D33)
LLM_TEMPERATURE = 0.0  # constant for reproducibility (D14)
LLM_SEED = 20261017  # best-effort deterministic sampling on every request (D33); fixed, never tuned
LLM_MAX_TOKENS = 1024  # an answer cut off at this limit stops the run (D33)
LLM_PRICE_INPUT_PER_MTOK = 0.10  # USD per 1M input tokens, OpenAI model page, accessed 17.10.2026
LLM_PRICE_OUTPUT_PER_MTOK = 0.50  # USD per 1M output tokens, same page and date
# SDK settings of the generation and embedding client (D50). A request that still fails after
# the retries stops the run; the answers received so far stay in the journal and a restart
# continues from them.
OPENAI_MAX_RETRIES = 8  # SDK retries per request with exponential backoff (SDK default 2)
OPENAI_TIMEOUT_S = 120  # per request (SDK default 600)

# Prompt (docs/reference/prompts.md): identical for every strategy (D6); tests compare it with
# the documented text.
SYSTEM_PROMPT = """You are a helpful assistant that answers questions about the e2e testing framework
based solely on the provided documentation excerpts.
Do not use any knowledge outside the provided context.
If the context does not contain sufficient information to answer the question,
state that explicitly."""  # noqa: E501 (verbatim prompt text)
USER_PROMPT_TEMPLATE = """Answer the following question based exclusively on the documentation excerpts below.

Question: {question}

Documentation excerpts:
{context}

Answer:"""  # noqa: E501 (verbatim prompt text)
CONTEXT_SEPARATOR = "\n---\n"  # between the excerpts; each starts with "[Excerpt N]"
# Closed-book prompt (docs/reference/prompts.md): the screen of the catalogue and the control K0
# (D38, D40); the RAG prompt without excerpts, so the model may answer from its own knowledge.
CLOSED_BOOK_SYSTEM_PROMPT = """You are a helpful assistant that answers questions about the e2e testing framework.
If you do not know the answer, state that explicitly."""  # noqa: E501 (verbatim prompt text)
CLOSED_BOOK_USER_TEMPLATE = """Answer the following question.

Question: {question}

Answer:"""

# ---------------------------------------------------------------------------
# RAGAS triangulation (D47)
# ---------------------------------------------------------------------------
# Judge model and settings are pinned; all four metrics use them.
RAGAS_JUDGE_MODEL = "gpt-6-sol"
RAGAS_REASONING_EFFORT = "none"  # the only effort at which the API accepts a temperature (D33)
RAGAS_TEMPERATURE = 0.0
RAGAS_SEED = 20261021  # best-effort deterministic sampling; fixed, never tuned
RAGAS_STRICTNESS = 1  # answer-relevancy questions; more repeat one prompt at temperature 0
RAGAS_METRICS = ("faithfulness", "response_relevancy", "context_precision", "context_recall")
RAGAS_DECIMALS = 6
# float rounding of a cosine similarity at a bound (seen: 1.0000000000000002); within it a value is
# clamped to [0, 1], beyond it the run stops (ADR 0047, Nachtrag 29.11.2026)
RAGAS_RANGE_TOLERANCE = 1e-9
RAGAS_SCORES_FILE = DATA_EVAL / "ragas_scores.csv"
RAGAS_REPEAT_FILE_NAME = "ragas_scores_repeat.csv"
RAGAS_JUDGE_PRICE_INPUT_PER_MTOK = 2.0  # USD per 1M input tokens, ADR 0033, accessed 17.10.2026
RAGAS_JUDGE_PRICE_OUTPUT_PER_MTOK = 10.0  # USD per 1M output tokens, same source and date
RAGAS_TIMEOUT_S = 120  # per request
RAGAS_MAX_RETRIES = 5  # SDK retries per request
RAGAS_CONCURRENCY = 8  # parallel scoring jobs
RAGAS_JOURNAL_SUFFIX = "_journal.jsonl"  # next to the scores file: scores and raw calls (D50)
RAGAS_JOURNAL_BATCH = 8  # samples scored and journaled together; a restart loses at most one batch
RAGAS_DO_NOT_TRACK = True  # ragas telemetry off: no posts (a random local uuid file remains)
RAGAS_MAX_TOKENS = 4096  # max_completion_tokens of a judge call; a truncated output is an error
# Reason stored when RAGAS returns a bare NaN (no reason in the result), per metric. The texts name
# the cases of the pinned ragas 0.4.3 (ADR 0047). response_relevancy returns 0.0 instead of NaN; a
# NaN there is unexpected and has no entry, so the run refuses it.
RAGAS_NAN_REASONS = {
    "faithfulness": (
        "no statements or no verdicts (ragas 0.4.3, faithfulness/metric.py:121,151,161)"
    ),
    "context_recall": "no classifications (ragas 0.4.3, context_recall/metric.py:123)",
    "context_precision": "NaN average precision (ragas 0.4.3, context_precision/metric.py:130)",
}

# ---------------------------------------------------------------------------
# Evaluation
# ---------------------------------------------------------------------------
RUBRIC_CRITERIA = ["correctness", "completeness", "groundedness", "no_hallucination", "clarity"]
# criteria K0 and C1-C3 share (D41): groundedness needs excerpts, which K0 does not have
CONTROL_CRITERIA = ["correctness", "completeness", "no_hallucination", "clarity"]
RUBRIC_MAX_SCORE = 2
KEY_POINTS_MAX = 4  # key points per question; point 1 is the core point (D35)
RUBRIC_COMPLETENESS_PARTIAL = 0.5  # share of covered key points for completeness 1 (D35)
RUBRIC_RULES_VERSION = "2026-10-20"  # version of the rules in src/scoring_rules.py (D35, D37, D43)
SCORING_METHOD = "rules"  # mark of a scaffold that must be scored by the rules (D36)
# The checks of D35 as the scoring form asks them (docs/reference/evaluation.md); the app and the
# LLM cross-check (D46) both read this wording, so they ask exactly the same.
RUBRIC_CHECK_QUESTIONS = {
    "declines": "Does the answer say the excerpts do not contain the answer, and give none?",
    "core_wrong": "Does it state the core point wrongly or contradict it?",
    "other_error": "Is any other statement factually wrong?",
    "grounded": "How many of its statements are backed by the excerpts?",
    "hallucination": "Does it contain anything that neither the excerpts nor the reference cover?",
    "answers_question": "Does it address what was asked?",
    "direct": "Does the core point come in the first two sentences?",
    "wordy": "Is it repetitive, padded or confusing?",
}
# K0 (D41) saw no excerpts: these two checks refer to the reference answer instead
RUBRIC_CONTROL_QUESTIONS = RUBRIC_CHECK_QUESTIONS | {
    "declines": "Does the answer say it does not know the answer, and give none?",
    "hallucination": "Does it contain anything the reference does not cover?",
}
# how to apply the checks in borderline cases (D37, D43, docs/reference/evaluation.md)
RUBRIC_POINT_HELP = (
    "Covered: the same meaning, also in other words. A qualifier in brackets, such as a version, "
    "is not required. Stated only partly: missing."
)
RUBRIC_CHECK_HELP = {
    "grounded": "A true statement that the excerpts do not back counts as not backed.",
    "hallucination": (
        "Counts also when the addition is true (minor if it does not change the answer). An "
        "illustrative example name is not a hallucination."
    ),
    "direct": (
        "Yes when the answer's own core point comes in the first two sentences, even if it is "
        "wrong (that counts under the facts checks) or a second part of the question is answered "
        "later."
    ),
    "declines": (
        "No when it gives part of the answer and says the rest is not covered (K0: unknown): the "
        "missing parts count as missing key points."
    ),
}
SCORING_SEED = 20261016  # order of the blinded answers per question (D32); fixed, never tuned

# Analysis and report output (D44): statistics in src/stats.py, tables and figures from analyse.py
OUTPUT_DIR = ROOT / "output"
TABLES_DIR = OUTPUT_DIR / "tables"
FIGURES_DIR = OUTPUT_DIR / "figures"
ANALYSIS_FILE = OUTPUT_DIR / "analysis.json"
ANALYSIS_ALPHA = 0.05  # significance level of the confirmatory tests (Holm-adjusted)
ANALYSIS_DIFF_DECIMALS = (
    12  # Wilcoxon differences rounded: float noise is far below, real steps far above
)
# Confirmatory metrics (column in the per-question table -> display name)
ANALYSIS_PRIMARY = {"recall": "R@5", "reciprocal_rank": "MRR", "total_score": "Gesamtwert"}
ANALYSIS_RULE = "main"  # relevance rule of the retrieval metrics used in the analysis
ANALYSIS_BOOTSTRAP_REPS = (
    2000  # bootstrap over questions for the CIs of the paired mean differences
)
ANALYSIS_CI_LEVEL = 0.95  # percentile interval of the mean differences
ANALYSIS_SEED = 20261026  # seed of that bootstrap; fixed before the main run, never tuned
REPORT_DECIMALS = 2  # decimals of scores, metrics, test statistics and effect sizes in the tables
REPORT_P_DECIMALS = 3  # decimals of p-values; smaller ones are shown as "<0,001"
REPORT_W_DECIMALS = 3  # decimals of Kendall's W in the tables (the thesis text gives it to three)
# scripts/reproduce.sh: largest difference of a retrieval score accepted between the versioned
# and a re-run file (another CPU can round the 6th decimal of the vector search differently);
# ranks, chunks and relevance flags must still match exactly
REPRODUCE_SCORE_TOLERANCE = 1.5e-6
REPORT_COST_DECIMALS = 5  # decimals of costs in USD in the efficiency table
# width of the wrapping group column of explore_classes.tex: "mehrere Abschnitte" breaks, the
# longest one-word group name ("Einschränkung") stays on one line, and the table fits the page
REPORT_CLASSES_LABEL_WIDTH_CM = 2.3
BYTES_PER_MB = 1_000_000  # index size in MB (decimal)
JSON_DECIMALS = 6  # floats in analysis.json are rounded to this many decimals
# Figures in final size for the thesis (PaperLab SoT 2, AUD-01 Nr. 13): 17 cm wide, Arial >= 8 pt,
# class palette FigBlue/FigOrange (iupaper.cls) plus a third hue validated for colour-vision
# deficiency (all pairs CVD dE >= 10); controls in neutral greys with hatching, never colour alone.
FIGURE_WIDTH_CM = 17.0
FIGURE_HEIGHT_CM = 6.5  # default height; small multiples and the heatmap grow with their rows
FIGURE_FONT_SIZE = 9
FIGURE_DPI = 300
FIGURE_FONT_FILE = "arial282/Arial282-Regular.ttf"  # below PAPERLAB_FONTS or PaperLab's fonts/
FIGURE_COLORS = {
    "C1": "#184F95",  # FigBlue
    "C2": "#B8461A",  # FigOrange
    "C3": "#11866A",  # validated third hue
    "K1": "#52514E",  # FigInk, control (hatched)
    "K0": "#8E8C87",  # light ink, control (hatched)
}
FIGURE_HATCHES = {"C1": "", "C2": "", "C3": "", "K1": "///", "K0": "xxx"}
FIGURE_MARKERS = {"C1": "o", "C2": "s", "C3": "D", "K1": "v", "K0": "^"}
FIGURE_INK = "#0B0B0B"  # text
FIGURE_MUTED = "#52514E"  # axes, ticks, secondary text
FIGURE_GRID = "#E4E3DF"
FIGURE_SEQUENTIAL = [
    "#F2F7FE",
    "#CDE2FB",
    "#184F95",
]  # one hue, light to dark (FigBlue); 0 stays visible
FIGURE_HISTOGRAM_BINS = 20  # bins of the chunk-length histograms
# sizes of single main-run figures (cm; shares of FIGURE_WIDTH_CM); the others use the defaults
FIGURE_DISTRIBUTION_HEIGHT_CM = 7.5  # answers_distribution.pdf: room for the dot rows and legend
FIGURE_HEATMAP_WIDTH_SHARE = 0.6  # heatmap.pdf: three columns need less than the full width
FIGURE_HEATMAP_BASE_CM = 2.5  # its height beyond the question rows (axis labels)
FIGURE_HEATMAP_ROW_CM = 0.42  # its height per question
FIGURE_COMPOSITION_WIDTH_SHARE = 0.75  # catalogue_composition.pdf: a count table, not full width
FIGURE_COMPOSITION_BASE_CM = 2.5  # its height beyond the type rows (column heads)
FIGURE_COMPOSITION_ROW_CM = 0.9  # its height per question type
FIGURE_HISTOGRAM_BASE_CM = 2.2  # chunk_lengths.pdf: height beyond the panels (x axis)
FIGURE_HISTOGRAM_PANEL_CM = 2.6  # its height per strategy panel
# panels of retrieval.pdf (metric column -> panel title)
FIGURE_RETRIEVAL_METRICS = {"recall": "Recall@5", "reciprocal_rank": "MRR"}
FIGURE_INTERVAL_CAP = 4  # half width of the interval caps in the main-run dot plots (points)
FIGURE_RETRIEVAL_X = (0, 1, 2, 3.4)  # x of C1, C2, C3 and K1 in retrieval.pdf: K1 set apart
FIGURE_RETRIEVAL_X_PAD = (0.5, 0.7)  # x room left of C1 and right of K1 (room for K1's value)
FIGURE_RETRIEVAL_MARKER = 7  # marker size of the means (points)
FIGURE_RETRIEVAL_LINE = 1.2  # width of the interval lines, caps and the hollow K1 edge (points)
FIGURE_RETRIEVAL_VALUE_OFFSET = (7, 0)  # the mean's value right of its marker (points)
FIGURE_MEAN_OFFSET = 0.45  # mean diamond of the answer distribution: right of the dots (x units)
FIGURE_MEDIAN_OFFSET = -FIGURE_MEAN_OFFSET  # median tick: its mirror left of the dots (x units)
FIGURE_MEDIAN_HALF_WIDTH = 0.07  # its half length (x units): beside the dot rows, never across them
FIGURE_MEDIAN_WIDTH = 2.0  # its line width (points)
FIGURE_SCATTER_AREA = 14  # marker area per question in the retrieval-answer scatter (points^2)
# size legend of that scatter (font-size units): room between the largest marker and its label
FIGURE_SCATTER_LEGEND_TEXTPAD = 1.0  # marker to label
FIGURE_SCATTER_LEGEND_SPACING = 1.6  # between the rows
FIGURE_SCATTER_LEGEND_BORDERPAD = 0.8  # inside the legend frame
FIGURE_TOP_LABEL_PAD = 6  # gap between a top axis label and its tick labels (points)
FIGURE_HISTOGRAM_HEADROOM = 1.18  # chunk-length panels: y axis up to this factor of the tallest bar
FIGURE_LINE_WIDTH = 1.5  # line width of the exploratory line and interval plots (D52)
FIGURE_MARKER_SIZE = 5  # marker size of the exploratory line and interval plots (D52)
FIGURE_CONTROL_DASH = (0, (4, 2))  # dash pattern of the control K1 in exploratory line plots (D52)
# Layout of the exploratory figures (D52, src/explore_report.py); sizes in points unless noted
FIGURE_EXPLORE_PANEL_HEIGHT_CM = 6.0  # height of the two-panel figures (equivalence, win/loss)
FIGURE_EXPLORE_KNOCKOUT = "white"  # marker edges, bar separators and digits on coloured fills
FIGURE_EXPLORE_MARKER_EDGE_WIDTH = 0.6  # white edge around the markers
FIGURE_EXPLORE_REFERENCE_WIDTH = 0.8  # dotted reference lines (main-run k, outer TOST margin)
FIGURE_EXPLORE_REFERENCE_DASH = (0, (1, 2))  # dash pattern of those reference lines
FIGURE_EXPLORE_ZERO_WIDTH = 0.6  # zero line of the equivalence figure
FIGURE_EXPLORE_REFERENCE_LABEL_OFFSET = (3, -2)  # label of the main-run k: offset from its line top
FIGURE_EXPLORE_LOG_PAD = 1.12  # log x axes reach this factor beyond the first and last value
FIGURE_EXPLORE_UNIT_TICK = 0.2  # y tick step of the 0-1 metric axes
FIGURE_EXPLORE_AXIS_DECIMALS = 1  # decimals of the tick labels of the exploratory axes
FIGURE_EXPLORE_LEGEND_LOC = "lower right"  # legend of the line figures (Recall@k, budget)
FIGURE_EXPLORE_LEGEND_COLUMNS = 2  # columns of that legend
FIGURE_EXPLORE_DIFF_TICK = 0.1  # x tick step of the equivalence figure (points)
FIGURE_EXPLORE_MARGIN_LABEL_ROOM = 0.15  # rows of room below the last pair for the margin labels
FIGURE_EXPLORE_MARGIN_LABEL_GAP = (0.005, 0.05)  # margin labels: x gap to the margin (points), rise
FIGURE_EXPLORE_FOREST_TOP_PAD = 0.6  # rows of room above the first pair of the equivalence figure
FIGURE_EXPLORE_DIFF_MARKER = "o"  # marker of the mean difference
FIGURE_EXPLORE_VALUE_LABEL_OFFSET = (0, 5)  # mean-difference label above its marker (pt)
FIGURE_EXPLORE_BAR_HEIGHT = 0.62  # bar height of the win/loss figure (rows)
FIGURE_EXPLORE_BAR_EDGE_WIDTH = 1.0  # white separator between its segments
FIGURE_EXPLORE_ROW_PAD = 0.5  # rows of room above the first and below the last bar
FIGURE_EXPLORE_MIN_LABELLED_COUNT = 2  # narrower segments (fewer questions) get no digit
FIGURE_EXPLORE_TOP_LEGEND_LOC = "outside upper center"  # win/loss legend above the panels
FIGURE_EXPLORE_TOP_LEGEND_PAD = 0  # its border and axes padding: flush with the top edge (IU 6 pt)
# Layout of the stress-test figures (D52, explore_report.write_stress_figures)
FIGURE_STRESS_HEAT_HEIGHT_CM = 5.0  # heatmap: one panel per generator, rows C1-C3, columns k
FIGURE_STRESS_HEAT_STEP = 0.1  # its colour range: data range rounded outward to this (points)
FIGURE_STRESS_HEAT_TICK = 0.2  # tick step of its colour bar (points)
FIGURE_STRESS_CELL_GAP = 1.5  # white gap between heatmap cells (points)
FIGURE_STRESS_CELL_DECIMALS = 2  # decimals of the value in each cell
FIGURE_STRESS_COLORBAR = {"shrink": 0.8, "aspect": 15, "pad": 0.02}  # colour bar of the heatmap
FIGURE_STRESS_MARKER_EDGE = 1.2  # edge of a hollow marker in the difference figures (diff_row)
FIGURE_STRESS_NO_LINE = "none"  # legend entries that show only a marker
FIGURE_SIMILARITY_RELEVANT_MARKER = "o"  # explore_similarity: a relevant chunk, open circle
FIGURE_SIMILARITY_LEGEND_LOC = "upper right"  # explore_similarity: legend in the last panel
FIGURE_SIMILARITY_TICK = 0.1  # explore_similarity: y ticks, labelled with one decimal
# paired-difference (forest) figures: equivalence, stress effect, noise, judges, C3tok (30.11.2026)
FIGURE_DIFF_LIMIT = 0.35  # one x range +-this for all of them (points), so they compare by eye
FIGURE_DIFF_VALUE_HALO = 2.5  # stroke (points) in the background colour behind a mean's label
FIGURE_DIFF_ROW_CM = 0.42  # height per row of the grouped forest figures (stress, noise, judges)
FIGURE_DIFF_BASE_CM = 2.0  # their height beyond the rows: titles, x axis, margin labels
FIGURE_DIFF_GROUP_GAP = 0.5  # rows of white between two groups (strategy pairs)
FIGURE_DIFF_LABEL_ROOM = 1.5  # rows below the last row of a grouped forest: the margin labels
FIGURE_MODEL_DATE = r"-\d{4}-\d{2}-\d{2}$"  # snapshot date dropped from model names in figures
# robustness-run figures (ADR 0053, 0054): one style per run and per rater, ink and grey (the
# strategy hues stay reserved for C1-C3); "fill" white = hollow
FIGURE_RUN_STYLES = {
    "main": {"color": FIGURE_INK, "marker": "o", "fill": None},
    "repeat-rate": {"color": FIGURE_INK, "marker": "o", "fill": "white"},
    "repeat-gen": {"color": FIGURE_MUTED, "marker": "s", "fill": None},
}
FIGURE_RATER_STYLES = {
    "human": {"color": FIGURE_INK, "marker": "D", "fill": None},
    "judge1": {"color": FIGURE_INK, "marker": "o", "fill": "white"},
    "judge2": {"color": FIGURE_MUTED, "marker": "s", "fill": None},
}
FIGURE_JUDGE2_WIDTHS = (3, 2)  # explore_judge2: pair differences | RAG minus K0 (width ratio)
FIGURE_K0_TICK = 0.2  # x tick step of the RAG-minus-K0 panel (points)
FIGURE_EFFICIENCY_LIMIT = 0.3  # explore_efficiency: token axis +-this share (30 %)
FIGURE_EFFICIENCY_TICK = 0.1  # its tick step (10 %)
# Layout of the question-class figures (ADR 0052, add. 30.11.2026, explore_classes_report)
# heatmap: diverging per panel, compared strategy's colour (C3 behind) - neutral middle (0) - C3's
# colour (C3 ahead), symmetric; beyond +-limit the colour clips (the digits stay exact). 0.4
# points is a fifth of the 0-2 scale, so +-0.1 shows as a clear but light tint, never dramatic
FIGURE_CLASSES_HEAT_LIMIT = 0.4
FIGURE_CLASSES_HEAT_MIDDLE = FIGURE_GRID  # neutral grey at 0: a missing cell stays white
FIGURE_CLASSES_HEAT_TICK = 0.2  # tick step of the colour bars (points)
FIGURE_CLASSES_CELL_DECIMALS = 2  # decimals of the value in each heatmap cell
FIGURE_CLASSES_HEAT_ROW_CM = 0.42  # heatmap height per row (group level or block heading)
FIGURE_CLASSES_HEAT_BASE_CM = 3.2  # heatmap height beyond its rows: titles, k labels, colour bars
FIGURE_CLASSES_MECH_ROW_CM = 0.7  # mechanism height per row: room for five dodged markers
FIGURE_CLASSES_MECH_BASE_CM = 2.4  # mechanism height beyond its rows: legend, axis labels
FIGURE_CLASSES_MECH_PAD = 1.15  # mechanism x axes reach this factor beyond the largest |value|
FIGURE_CLASSES_MECH_MARKER_SIZE = 5  # markers of the mechanism figure (five share a row)
FIGURE_CLASSES_GENERATOR_GAP = 0.3  # white gap between the generators' column groups (columns)
FIGURE_CLASSES_COLORBAR = {"orientation": "horizontal", "fraction": 0.05, "aspect": 30, "pad": 0.02}
FIGURE_CLASSES_MECH_KS = (1, 5)  # k shown in the retrieval and context panels (one marker each)
FIGURE_CLASSES_K_STYLE = {  # ink and grey, not the strategy hues: the series are k, not strategies
    1: {"color": FIGURE_MUTED, "marker": "o", "fill": "white"},
    5: {"color": FIGURE_INK, "marker": "o", "fill": FIGURE_INK},
}
FIGURE_CLASSES_DODGE = 0.15  # vertical step between the markers of one row (rows), centred
FIGURE_CLASSES_MECH_BINS = 4  # about this many ticks on each mechanism axis
FIGURE_CLASSES_AXIS_DECIMALS = {"recall": 1, "tokens": 0, "criteria": 1}  # mechanism tick labels

# ---------------------------------------------------------------------------
# Exploratory analysis and stress test (D52): after the main run, never replaces the
# confirmatory tests; TOP_K, LLM_MODEL, prompt and main-run files stay untouched
# ---------------------------------------------------------------------------
EXPLORE_DIR = ROOT / "data" / "explore"  # one set folder per stress-test condition (D52)
EXPLORE_OUTPUT_DIR = OUTPUT_DIR / "explore"  # exploratory tables, figures, explore.json (D52)
EXPLORE_FILE = EXPLORE_OUTPUT_DIR / "explore.json"  # results of src/explore.py (D52)
EXPLORE_KS = (1, 2, 3, 5, 8, 10, 15, 20)  # k of the retrieval curves; contains TOP_K (D52)
EXPLORE_TOKEN_BUDGETS = (500, 1000, 2000, 4000)  # context budgets in tokens of src/tokens.py (D52)
# budget rules: "whole" takes whole chunks only, "truncate" cuts the first chunk that no longer
# fits to the remaining budget (ADR 0052, add. 30.11.2026); the budget figure shows the fair one
EXPLORE_BUDGET_RULES = ("whole", "truncate")
EXPLORE_BUDGET_FIGURE_RULE = "truncate"
EXPLORE_TOST_MARGINS = (0.2, 0.25)  # equivalence margins in points (0-2), chosen post hoc (D52)
EXPLORE_TOST_LEVEL = 0.90  # CI level of TOST: two one-sided tests at ANALYSIS_ALPHA (D52)
EXPLORE_POWER = 0.80  # power of the minimum detectable difference (D52)
EXPLORE_CASES = 8  # case questions: largest range of the total score over C1-C3 (D52)
# similarity figure (illustration in 4.5): per strategy of the pair the question where its
# reciprocal rank@TOP_K leads the other's most (rule, ties: lower ID), with the cosine of the first
# EXPLORE_SIMILARITY_DEPTH chunks of both strategies
EXPLORE_SIMILARITY_PAIR = ("C1", "C3")
EXPLORE_SIMILARITY_DEPTH = 40
# fixed similarity threshold instead of the top k (explorative, `explore_threshold`): a question
# with more chunks than this above the threshold counts as getting "many"
EXPLORE_THRESHOLD_MANY = 2 * TOP_K
# efficiency (ADR 0054, add. 30.11.2026): context tokens of the top TOP_K per question against the
# answer quality; pairs as a - b, the strategy that saves first; quality from this score set
EXPLORE_EFFICIENCY_PAIRS = (("C3", "C1"), ("C3", "C2"), ("C1", "C2"))
EXPLORE_EFFICIENCY_SET = "hybrid"
# smallest equivalence margin in its table: rounded down to this many decimals, so the shown value
# agrees with every verdict and with the interval printed with fewer decimals (D52)
EXPLORE_MARGIN_DECIMALS = 3
EXPLORE_PARAM_DECIMALS = 2  # decimals of margins, power and alpha in the exploratory tables (D52)
EXPLORE_LEVEL_DECIMALS = 0  # decimals of the TOST level in percent ("90-%-Intervall") (D52)
EXPLORE_PCT_DECIMALS = 0  # decimals of shares in percent (efficiency: "-16 %")
STRESS_TOP_KS = (1, 3)  # new k of the stress test: prefixes of the main top-5 ranking (D52)
STRESS_WEAK_MODEL = "gpt-4o-mini-2024-07-18"  # weaker generator, dated snapshot, no reasoning (D52)
STRESS_WEAK_MODEL_FALLBACK = "gpt-4.1-mini-2025-04-14"  # named in advance, only if primary absent
STRESS_WEAK_PRICE_INPUT_PER_MTOK = 0.15  # USD per 1M input tokens, OpenAI pricing, acc. 29.11.2026
STRESS_WEAK_PRICE_OUTPUT_PER_MTOK = 0.60  # USD per 1M output tokens, same page and date
STRESS_WEAK_FALLBACK_PRICE_INPUT_PER_MTOK = 0.40  # USD per 1M input tokens, same page and date
STRESS_WEAK_FALLBACK_PRICE_OUTPUT_PER_MTOK = 1.60  # USD per 1M output tokens, same page and date
STRESS_SEED = 20261129  # sampling seed of the weak model; fixed, never tuned (D52)
# surcharge on every cost estimate of the stress test (preflight and the re-estimate before
# generate, rate, ragas; D52): covers what the estimates capture only on average, e.g. longer
# answers of the weak model that lengthen the rater and RAGAS prompts
STRESS_COST_MARGIN = 1.25
# spending limit of the stress test (D52, ~30 USD credits): before generation and before any judge
# spend (LLM rater, RAGAS) the estimate (x STRESS_COST_MARGIN) plus what the sets spent must fit
STRESS_BUDGET_USD = 30.0
# planned order in which conditions are dropped when the preflight estimate exceeds the budget
# (D52, `--mode preflight --drop N` drops the first N, recorded in preflight.json): never luna-k1,
# mini-k5 or a re-rated k = TOP_K cell (luna-k5, main-k5), which carry the core comparisons
STRESS_DROP_ORDER = ("mini-k3", "luna-k3", "mini-k1")
# how the analysis notes a condition dropped for the budget (D52)
STRESS_DROPPED_NOTE = "nicht durchgeführt (Budget)"
# folder below EXPLORE_DIR for stale sets moved aside (e.g. generated with an earlier model
# snapshot): never read by the analysis, but their records still count toward the spent budget
STRESS_SUPERSEDED_DIR_NAME = "superseded"
# set of the re-rated main k = TOP_K cell (D52): only when the preflight finds the judge changed
# since the main run; byte copies of the main answers (C1-C3 and K0), rated by the current judge
STRESS_MAIN_K5_CONDITION = "main-k5"
# result of the preflight (weak model incl. fallback, flags, estimate); generate refuses without it
STRESS_PREFLIGHT_FILE = EXPLORE_DIR / "preflight.json"
# RAGAS scope (D52): answer metrics in every new condition; context metrics depend only on the
# retrieval, so they run once per new k (with LLM_MODEL), never twice for the same contexts
STRESS_RAGAS_ANSWER_METRICS = ("faithfulness", "response_relevancy")
STRESS_RAGAS_CONTEXT_METRICS = ("context_precision", "context_recall")
# reason of an empty cell in a set's ragas_scores.csv for a metric the condition does not measure
# (stored as "<metric>: <reason>" in nan_reasons, like a NaN the metric gives with its reason)
STRESS_RAGAS_NOT_MEASURED = "nicht gemessen (ADR 0052)"
# H3 by question class (ADR 0052, addendum 30.11.2026): exploratory, after seeing the data
EXPLORE_CLASS_DIMENSIONS = ("type", "difficulty")  # groupings (ADR 0052, add. 30.11.2026)
EXPLORE_CLASS_COMPARISONS = (("C3", "C1"), ("C3", "C2"))  # a - b (ADR 0052, add. 30.11.2026)
EXPLORE_CLASS_PERMUTATIONS = 10000  # label permutations, global test (ADR 0052, add. 30.11.2026)
EXPLORE_CLASS_SEED = 20261130  # seed of the permutations, never tuned (ADR 0052, add. 30.11.2026)
EXPLORE_CLASS_RECALL_KS = (1, 3, 5)  # Recall@k, prefixes of the top 5 (ADR 0052, add. 30.11.2026)
EXPLORE_CLASS_TOKEN_KS = (1, 5)  # tokens of the first k chunks (ADR 0052, add. 30.11.2026)
# decimals of the judge effect (explore_classes.judge_effect, LLM minus author on the author's
# questions) in the source line of explore_classes.tex (ADR 0052, add. 30.11.2026)
EXPLORE_CLASS_JUDGE_DECIMALS = 3

# ---------------------------------------------------------------------------
# Corpus selection probe (D38): a diagnostic run once to choose the corpus, not part of the
# experiment; scripts/corpus_probe/, method in docs/reference/corpus-selection.md
# ---------------------------------------------------------------------------
CORPUS_PROBE_DIR = ROOT / "data" / "corpus_probe"
CORPUS_PROBE_SEED = 20261018  # order of the candidate sentences per page; fixed, never tuned
CORPUS_PROBE_PER_PAGE = 12  # probes per page at most, so long pages do not dominate
CORPUS_PROBE_SPAN_CHARS = (2, 40)  # length of a maskable inline code span
CORPUS_PROBE_SENTENCE_CHARS = (40, 400)  # length of a usable prose sentence
CORPUS_PROBE_CONTEXT_CHARS = 6000  # section text shown in the open-book run
CORPUS_PROBE_WORKERS = 8  # parallel API requests
CORPUS_PROBE_GUESS_CHARS = 120  # closed-book reply kept in misses/<name>.json
# Preregistered score (data/corpus_probe/preregistration.md): weights sum to 100, each criterion
# rated 0-4; the rating bands are in scripts/corpus_probe/summarise.py.
CORPUS_PROBE_WEIGHTS = {
    "unknown": 35,
    "clean": 15,
    "struct": 15,
    "quality": 15,
    "stable": 10,
    "fit": 10,
}
CORPUS_PROBE_SENSITIVITY = {  # alternative weightings; the ranking is reported for each
    "preregistered": CORPUS_PROBE_WEIGHTS,
    "equal": dict.fromkeys(CORPUS_PROBE_WEIGHTS, 1),
    "unknown50": {"unknown": 50, "clean": 10, "struct": 10, "quality": 10, "stable": 10, "fit": 10},
    "no_stability_fit": {
        "unknown": 35,
        "clean": 20,
        "struct": 20,
        "quality": 25,
        "stable": 0,
        "fit": 0,
    },
    "quality_heavy": {
        "unknown": 25,
        "clean": 15,
        "struct": 20,
        "quality": 25,
        "stable": 5,
        "fit": 10,
    },
}
CORPUS_PROBE_MIN_TOKENS = 80_000  # exclusion criterion 5, lower bound (sensitivity pool)
CORPUS_PROBE_TOP = 5  # candidates listed per weighting
CORPUS_PROBE_AI_RATING = {
    "low": 4,
    "medium": 3,
    "medium-high": 2,
    "high": 1,
}  # fit by AI-text share
CORPUS_PROBE_FEW_STARS = 100  # fewer GitHub stars lower the fit rating by one
# Question-level closed-book check of the candidates (D38): sections drawn with CORPUS_PROBE_SEED
CORPUS_QUESTIONS_PER_CORPUS = 20  # diagnostic questions per corpus, one per drawn section
CORPUS_QUESTIONS_MIN_WORDS = 60  # prose words (3+ letters, outside code) a drawn section needs
CORPUS_QUESTIONS_PER_PAGE = 2  # drawn sections per page at most
CORPUS_QUESTIONS_SECTION_CHARS = 5000  # section text shown to the question writer and open-book run
CORPUS_QUESTIONS_JUDGE_SEEDS = {1: 7, 2: 8}  # order of the blinded answers per judge batch

# ---------------------------------------------------------------------------
# Second rating (D46)
# ---------------------------------------------------------------------------
AGREEMENT_BOOTSTRAP_REPS = 2000  # cluster bootstrap over questions for the agreement CIs
AGREEMENT_CI_LEVEL = 0.95  # percentile interval
AGREEMENT_SEED = 20261022  # seed of the agreement bootstrap
SECOND_RATER_QUESTIONS = (
    12  # questions the second rater scores (x C1-C3); a quarter of the catalogue
)
SECOND_RATER_DISAGREEMENTS_FILE_NAME = (
    "second_rater_disagreements.csv"  # list for discussion, in output/
)
SECOND_RATER_SEED = 20261022  # seed of the stratified draw
SECOND_RATER_MAX_DRAWS = 100_000  # rejection-sampling attempts before the draw aborts
SECOND_RATER_PSEUDONYM = "R2"  # the only name of the second rater in files, run records and output
SECOND_RATER_DIR_NAME = "second_rater"  # folder of R2's set (inside data/evaluation or a pilot set)
SECOND_RATER_DIR = DATA_EVAL / SECOND_RATER_DIR_NAME
SECOND_RATER_SAMPLE_FILE = DATA_EVAL / "second_rater_sample.csv"  # the drawn questions
SECOND_RATER_ENV = "SCORING_RATER"  # environment variable that starts the app in R2 mode
# Hybrid scoring (D51): Jonas scores the R2 sample plus HYBRID_EXTRA_QUESTIONS more questions
HYBRID_EXTRA_QUESTIONS = 12  # drawn from the questions outside the R2 sample, stratified like it
HYBRID_SEED = 20261126  # seed of that draw
HYBRID_EXTRA_SAMPLE_FILE = DATA_EVAL / "hybrid_extra_sample.csv"  # the extra questions drawn
INTRA_RATER_PSEUDONYM = (
    "R1W"  # Jonas' repeat rating (ADR 0046 fallback); also the SCORING_RATER value
)
INTRA_RATER_DIR_NAME = (
    "intra_rater"  # folder of the repeat set (inside data/evaluation or a pilot set)
)
INTRA_RATER_DIR = DATA_EVAL / INTRA_RATER_DIR_NAME
INTRA_RATER_MIN_DAYS = 14  # days between the first rating of the sample (mark) and the repeat set
INTRA_RATER_SEED = 20261117  # seed of the relabelling (question order and letters)
INTRA_RATER_KEY_FILE_NAME = (
    "intra_rater_key.csv"  # new code -> original code; read by analysis only
)
INTRA_RATER_DISAGREEMENTS_FILE_NAME = "intra_rater_disagreements.csv"  # list for review, in output/
# LLM cross-check (D46 fallback): the RAGAS judge answers the rubric checks of C1-C3, blind, once,
# with Jonas' frozen key points and the app's wording (src/llm_rater.py, journal per D50)
LLM_RATER_MODEL = RAGAS_JUDGE_MODEL  # not the answer model; priced at RAGAS_JUDGE_PRICE_*
LLM_RATER_REASONING_EFFORT = "none"  # the only effort at which the API accepts a temperature (D33)
LLM_RATER_TEMPERATURE = 0.0
LLM_RATER_SEED = 20261117  # best-effort deterministic sampling; fixed, never tuned
LLM_RATER_MAX_TOKENS = 1024  # max_completion_tokens; a cut-off answer stops the run
LLM_RATER_SCOPE = "all"  # "all" = every C1-C3 answer; "sample" = the questions of the R2 draw
LLM_RATER_DIR_NAME = "llm_rater"  # folder of its checks and sheet (inside data/evaluation or a set)
LLM_RATER_DIR = DATA_EVAL / LLM_RATER_DIR_NAME
LLM_RATER_SCORES_FILE = LLM_RATER_DIR / SCORES_FILE.name  # LLM-only values (ADR 0051)
LLM_RATER_DISAGREEMENTS_FILE_NAME = "llm_rater_disagreements.csv"  # list for review, in output/
LLM_RATER_JOURNAL_FILE_NAME = "llm_rater_journal.jsonl"  # raw API results (D50), in that folder
LLM_RATER_SCHEMA_NAME = "rubric_checks"  # name of the structured-output schema sent to the API
LLM_RATER_SYSTEM_PROMPT = "\n".join(
    [
        "You score one answer of a RAG system against fixed checks. Answer only from the "
        "question, the reference answer, the key points and the excerpts shown.",
        "",
        "Answer every check with one of its options:",
        f"- declines: {RUBRIC_CHECK_QUESTIONS['declines']} {RUBRIC_CHECK_HELP['declines']}",
        "- points: one mark per key point, in their order (point 1 is the core point). "
        + RUBRIC_POINT_HELP,
        *(
            f"- {check}: {question}"
            + (f" {RUBRIC_CHECK_HELP[check]}" if check in RUBRIC_CHECK_HELP else "")
            for check, question in RUBRIC_CHECK_QUESTIONS.items()
            if check != "declines"
        ),
        "- reason: one or two short sentences on the decisive checks.",
        "",
        "If declines is yes, the key points and the checks core_wrong, other_error, grounded and "
        "hallucination are not asked: mark every key point missing and answer no, no, all, none.",
    ]
)
LLM_RATER_USER_TEMPLATE = (
    "## Question\n{question}\n\n"
    "## Reference answer\n{reference_answer}\n\n"
    "## Key points\n{key_points}\n\n"
    "## Excerpts\n{excerpts}\n\n"
    "## Answer\n{answer}"
)
# K0 (D41, D51): the same judge and settings rate the closed-book answers; no excerpts, no grounded
LLM_RATER_CONTROL_JOURNAL_FILE_NAME = "llm_rater_control_journal.jsonl"  # raw API results, K0
LLM_RATER_CONTROL_SYSTEM_PROMPT = "\n".join(
    [
        "You score one answer of a language model given without any excerpts against fixed "
        "checks. Answer only from the question, the reference answer and the key points shown.",
        "",
        "Answer every check with one of its options:",
        f"- declines: {RUBRIC_CONTROL_QUESTIONS['declines']} {RUBRIC_CHECK_HELP['declines']}",
        "- points: one mark per key point, in their order (point 1 is the core point). "
        + RUBRIC_POINT_HELP,
        *(
            f"- {check}: {question}"
            + (f" {RUBRIC_CHECK_HELP[check]}" if check in RUBRIC_CHECK_HELP else "")
            for check, question in RUBRIC_CONTROL_QUESTIONS.items()
            if check not in ("declines", "grounded")
        ),
        "- reason: one or two short sentences on the decisive checks.",
        "",
        "If declines is yes, the key points and the checks core_wrong, other_error and "
        "hallucination are not asked: mark every key point missing and answer no, no, none.",
    ]
)
LLM_RATER_CONTROL_USER_TEMPLATE = (
    "## Question\n{question}\n\n"
    "## Reference answer\n{reference_answer}\n\n"
    "## Key points\n{key_points}\n\n"
    "## Answer\n{answer}"
)
LLM_RATER_POINT_TEMPLATE = "{n}. {text}"  # one line per key point in the user message
LLM_RATER_EXCERPT_TEMPLATE = "### Excerpt {n}\n{text}"  # excerpts 1-5 in rank order

# ---------------------------------------------------------------------------
# Exploratory robustness runs (ADR 0053, spec 2026-11-30): noise (repeat the rating and the
# generation), C3 with as many tokens as C1, a second judge, a smaller embedding. Own folder and
# own budget; never conditions of the stress test (explore_sets.CONDITIONS)
# ---------------------------------------------------------------------------
ROBUST_DIR = EXPLORE_DIR / "robust"  # one set folder per run; only these count for its budget
ROBUST_BUDGET_USD = 9.0  # spending limit (credit 9.57 USD on 30.11.2026), margin STRESS_COST_MARGIN
ROBUST_PREFLIGHT_FILE = ROBUST_DIR / "preflight.json"  # result of the robustness preflight
ROBUST_EMBED_RUN = "embed-small"  # folder of the embedding check E below ROBUST_DIR (no answers)
# append-only spending ledger below ROBUST_DIR: one line per paid step (run, step, USD, hashes);
# spent_usd reads it besides the set records, so a set moved or deleted keeps counting (ADR 0053)
ROBUST_LEDGER_FILE_NAME = "spending.jsonl"
# second judge (C): dated snapshot of the same provider, no reasoning model (no reasoning_effort)
JUDGE2_MODEL = "gpt-4.1-2025-04-14"
JUDGE2_PRICE_INPUT_PER_MTOK = 2.0  # USD per 1M input tokens, OpenAI model page, checked 01.12.2026
JUDGE2_PRICE_OUTPUT_PER_MTOK = 8.0  # USD per 1M output tokens, same page and date
# embedding check (E): smaller model, local exact retrieval with the main relevance rule
EMBED_SMALL_MODEL = "text-embedding-3-small"
EMBED_SMALL_DIMENSIONS = 1536  # model default
EMBED_SMALL_PRICE_PER_MTOK = 0.02  # USD per 1M input tokens, OpenAI model page, checked 01.12.2026
# characters of an unusable answer (cut off, empty, not the schema) shown when a robustness step
# stops on it (ADR 0053)
UNUSABLE_SHOWN_CHARS = 80
REASK_LIMIT = (
    2  # paid answers per item at most: the first and one re-ask of an unusable one (ADR 0053)
)
# usage of every embedding call of the check (D50), in its folder below ROBUST_DIR
EMBED_SMALL_JOURNAL_FILE_NAME = "embedding_journal.jsonl"
# C3 token-matched (B): per question the k of C3 (1..C3TOK_MAX_K, full ranking) whose token sum
# is closest to the top-TOP_K token sum of C3TOK_REFERENCE (ties: smaller k)
C3TOK_STRATEGY = "C3"
C3TOK_REFERENCE = "C1"
C3TOK_MAX_K = max(EXPLORE_KS)
C3TOK_CONTEXT_FILE_NAME = "c3tok_context.csv"  # per question k_q and both token sums, in the set
ROBUST_CONTEXT_MAIN = "main-top5"  # context of a generated run: the main top-TOP_K ranking
ROBUST_CONTEXT_C3TOK = "c3tok"  # context of a generated run: C3 token-matched (k_q chunks)
# analysis of the runs (explore_runs_report): the main run's LLM-only values under this name; the
# noise band compares (x, y) = x minus y: judge only, generation and judge, generation only
ROBUST_MAIN_RUN = "main"
ROBUST_NOISE_COMPARISONS = (
    ("repeat-rate", ROBUST_MAIN_RUN),
    ("repeat-gen", ROBUST_MAIN_RUN),
    ("repeat-gen", "repeat-rate"),
)
ROBUST_EMBED_METRICS = ("recall", "hit", "reciprocal_rank")  # E: the metrics of the spec
# the runs: "rate" re-rates the main answers, "generate" writes new answers of `strategies` with
# `generator` (context: main top-TOP_K or C3 token-matched) that `judge` then rates; with_control
# adds the main K0 answers to the rating
ROBUST_RUNS = {
    "repeat-rate": {  # A2: the main answers C1-C3 rated again by the same judge
        "kind": "rate",
        "strategies": tuple(STRATEGY_IDS),
        "generator": None,
        "judge": LLM_RATER_MODEL,
        "with_control": False,
        "context": None,
    },
    "repeat-gen": {  # A1: the main answers C1-C3 generated again, rated by the same judge
        "kind": "generate",
        "strategies": tuple(STRATEGY_IDS),
        "generator": LLM_MODEL,
        "judge": LLM_RATER_MODEL,
        "with_control": False,
        "context": ROBUST_CONTEXT_MAIN,
    },
    "c3tok-luna": {  # B: C3 with C1's tokens, answer model of the main run
        "kind": "generate",
        "strategies": (C3TOK_STRATEGY,),
        "generator": LLM_MODEL,
        "judge": LLM_RATER_MODEL,
        "with_control": False,
        "context": ROBUST_CONTEXT_C3TOK,
    },
    "c3tok-mini": {  # B: C3 with C1's tokens, weak model of the stress test
        "kind": "generate",
        "strategies": (C3TOK_STRATEGY,),
        "generator": STRESS_WEAK_MODEL,
        "judge": LLM_RATER_MODEL,
        "with_control": False,
        "context": ROBUST_CONTEXT_C3TOK,
    },
    "judge2-main": {  # C: the main answers C1-C3 and K0 rated by the second judge
        "kind": "rate",
        "strategies": tuple(STRATEGY_IDS),
        "generator": None,
        "judge": JUDGE2_MODEL,
        "with_control": True,
        "context": None,
    },
}
# order in which runs are dropped when the estimate exceeds the budget (`--drop N`): C, B mini,
# B luna, A1, A2; E (a few cents) is never dropped
ROBUST_DROP_ORDER = ("judge2-main", "c3tok-mini", "c3tok-luna", "repeat-gen", "repeat-rate")
