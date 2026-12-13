"""
The rules from CLAUDE.md, as tests.

Every rule here was already written down in prose and broken anyway -
that is the entire justification for the file. A contributor (or an
agent) can skim past a paragraph; nobody skims past a red test. When one
of these fails, the fix is either to change the code or to change the
declared exception below, deliberately and visibly.

Keep these fast and dependency-free: they are the first thing the check
command runs.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"

PYTHON_FILES = sorted(SRC.rglob("*.py"))


def relative(path: Path) -> str:
    return path.relative_to(SRC).as_posix()


# ----------------------------------------------------------------------
# "Never write MIN_X = settings.MIN_X in a class body"
# ----------------------------------------------------------------------

# Declared exceptions, with the reason. Ranking and confidence *weights*
# are environment-only by decision: each group must sum to 1.0, and
# letting a request set one member alone would silently produce a scoring
# function that no longer normalises. They are still frozen at import,
# which is the accepted cost of that decision.
FROZEN_SETTINGS_EXCEPTIONS = {
    "services/fact_checker/ranking/ranking_retrieval.py",
    "services/fact_checker/verification/confidence_scorer.py",
}

CLASS_ATTRIBUTE_FROM_SETTINGS = re.compile(r"^\s{4}[A-Z_]+\s*=\s*settings\.")


def test_no_settings_are_frozen_into_class_attributes():
    """
    `X = settings.X` in a class body is evaluated once, when the module
    is first imported. That froze the value for the life of the process -
    it is why ClaimSelector.MAX_CLAIMS, ConfidenceScorer.MIN_EVIDENCE and
    DuplicateValidator.DUPLICATE_THRESHOLD could not be overridden at all,
    and why their tests had to reassign the attribute to exercise them.
    """

    offenders = [
        f"{relative(path)}:{number}  {line.strip()}"
        for path in PYTHON_FILES
        if relative(path) not in FROZEN_SETTINGS_EXCEPTIONS
        for number, line in code_lines(path)
        if CLASS_ATTRIBUTE_FROM_SETTINGS.match(line)
    ]

    assert offenders == [], (
        "Read these from the run's PipelineThresholds instead, or add the "
        "file to FROZEN_SETTINGS_EXCEPTIONS with a reason:\n  "
        + "\n  ".join(offenders)
    )


def test_the_frozen_settings_exceptions_are_all_real():
    """
    An exception list that outlives the thing it excuses is how a rule
    quietly stops applying.
    """

    for name in FROZEN_SETTINGS_EXCEPTIONS:

        path = SRC / name

        assert path.exists(), f"{name} is exempted but does not exist"

        assert any(
            CLASS_ATTRIBUTE_FROM_SETTINGS.match(line)
            for _, line in code_lines(path)
        ), f"{name} is exempted but no longer needs to be - remove it"


def test_every_frozen_setting_is_pinned_for_the_suite():
    """
    An exempted class keeps the value `.env` held at import, which
    `pinned_settings` cannot reach through `settings`. It pins the class
    attribute itself, from tests/frozen_settings.py - so an attribute
    missing there runs every test on the local `.env` again.
    """

    from tests.frozen_settings import FROZEN_SETTINGS

    frozen = {}

    for name in FROZEN_SETTINGS_EXCEPTIONS:

        path = SRC / name
        module = "src." + name.removesuffix(".py").replace("/", ".")

        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):

            if not isinstance(node, ast.ClassDef):
                continue

            for statement in node.body:

                if (
                    isinstance(statement, ast.Assign)
                    and isinstance(statement.value, ast.Attribute)
                    and isinstance(statement.value.value, ast.Name)
                    and statement.value.value.id == "settings"
                ):
                    for target in statement.targets:
                        frozen.setdefault(f"{module}.{node.name}", {})[target.id] = statement.value.attr

    assert frozen == FROZEN_SETTINGS


def test_every_weight_belongs_to_a_group_that_sums_to_one():
    """
    Settings refuses to start when a weight group does not sum to 1.0
    (the committed .env-example had ranking at 1.2 for as long as the
    lexical weight has existed). A new *_WEIGHT setting outside every
    group would escape that check.
    """

    from src.config.settings import WEIGHT_GROUPS, Settings

    weights = {name for name in Settings.model_fields if name.endswith("_WEIGHT")}
    grouped = {name for names in WEIGHT_GROUPS.values() for name in names}

    assert weights == grouped


# ----------------------------------------------------------------------
# "Every tunable threshold lives in src/config/thresholds.py"
# ----------------------------------------------------------------------

# Settings that are legitimately read straight from `settings`: they are
# infrastructure (paths, URLs, model names, credentials) or the weights
# above - not per-run tunables.
NON_THRESHOLD_SETTINGS = {
    "CACHE_PATH", "LAKE_PATH", "LAKE_ENABLED", "QDRANT_PATH",
    # Reader accounts: where they are kept, the cookie's Secure flag and
    # how many password hashes run at once - deployment, not a run.
    "USERS_DB_PATH", "ACCOUNT_COOKIE_SECURE", "ACCOUNT_HASH_CONCURRENCY",
    "STORAGE_PATH", "RAW_PATH", "PROCESSED_PATH", "EMBEDDINGS_PATH",
    "FACT_CHECK_PATH", "GRAPH_PATH",
    # Ready-to-post packages (src/services/packages/): where they are kept,
    # the site's public address, and the WordPress site a package may be
    # sent to as a draft. Infrastructure: where and to whom, not how a run
    # judges anything.
    "PACKAGES_PATH", "PUBLIC_SITE_URL",
    # AI photos (src/services/photos/): where they are kept, the Modal
    # account's token, the GPU and model the page starts on, how long to
    # wait, the prompt's model - where and to whom, like the WordPress keys
    # below. What a photo is painted with (GPU, model, size, steps, seed)
    # is per request.
    "PHOTOS_PATH", "MODAL_TOKEN_ID", "MODAL_TOKEN_SECRET", "PHOTO_GPU", "PHOTO_MODEL",
    "PHOTO_TIMEOUT", "PHOTO_LLM_MODEL",
    "WORDPRESS_URL", "WORDPRESS_USER", "WORDPRESS_APP_PASSWORD", "WORDPRESS_TIMEOUT",
    "EMBEDDING_MODEL", "EMBEDDING_DIMENSION", "SENTIMENT_MODEL",
    "LLM_MODEL", "LLM_BASE_URL", "LLM_API_KEY", "LLM_TIMEOUT",
    "LLM_RETRY_BACKOFF_SECONDS",
    # Groq first (src/services/llms.py): which hosted model is asked before
    # the local one, and with what key - where a call goes, like LLM_MODEL.
    "GROQ_API_KEY", "GROQ_BASE_URL", "GROQ_MODEL", "GROQ_MODELS",
    # Whether there is a local model at all (/healthz asks Groq when not):
    # what the machine runs, not how a run judges.
    "LLM_LOCAL",
    # The AI selection's own per-call limit (src/services/selection/):
    # infrastructure, like LLM_TIMEOUT - how long to wait on the model,
    # not how a run judges anything.
    "AI_SELECTION_TIMEOUT",
    # The writing flow's storage and models (docs/decisions/writing.md):
    # infrastructure, like LLM_MODEL and LAKE_PATH.
    "DRAFTS_PATH", "WRITER_LLM_MODEL", "WRITER_LLM_TIMEOUT", "CORRECTOR_LLM_MODEL",
    # Which model restates claims: infrastructure, like LLM_MODEL.
    "RESTATEMENT_LLM_MODEL",
    # How the review asks its model for a correction: the shape of a
    # call, like the model it goes to - not a judgement a run makes.
    "REVIEW_CORRECTION",
    # Which named set of thresholds the environment defaults to: chooses
    # defaults rather than being one, read where they are defined
    # (thresholds.py) and by the harness, to warn that a run is not thorough.
    "FACT_CHECK_PROFILE",
    # How a model is served (thinking off for a hybrid reasoning model),
    # a property of the model, not of a run: infrastructure, like LLM_MODEL.
    "LLM_REASONING_EFFORT",
    # Room for a reasoning model's thinking on top of an answer cap: the
    # same standing.
    "LLM_REASONING_TOKENS",
    "INFERENCE_URL", "INFERENCE_TIMEOUT",
    # How many finished jobs stay in memory beside the journal (JobStore).
    "JOB_STORE_KEEP_FINISHED",
    # How long an analysis stays cached (AnalysisCache).
    "ANALYSIS_CACHE_TTL_HOURS",
    "SEARXNG_URL", "SEARXNG_TIMEOUT", "SEARXNG_MAX_RESULTS",
    "DUCKDUCKGO_FALLBACK_ENABLED", "DUCKDUCKGO_URL", "DUCKDUCKGO_TIMEOUT",
    "NEO4J_URI", "NEO4J_USER", "NEO4J_PASSWORD", "GRAPH_ENABLED",
    # The Devastating edition's graph (docs/decisions/editions.md): where
    # a database is, like NEO4J_URI.
    "NEO4J_DEVASTATING_URI",
    "RANKING_SEMANTIC_WEIGHT", "RANKING_RECENCY_WEIGHT",
    "RANKING_RELIABILITY_WEIGHT", "RANKING_DEFAULT_RELIABILITY",
    "CONFIDENCE_LLM_WEIGHT", "CONFIDENCE_EVIDENCE_WEIGHT",
    "EVIDENCE_RECENCY_HALF_LIFE_DAYS",
    "URL_GUARD_ENABLED", "URL_GUARD_ALLOWED_HOSTS", "STORAGE_API_KEY",
    "LOG_FORMAT",
    # Concurrency ceilings. Infrastructure by decision, not oversight:
    # they cap how hard this *process* leans on SearXNG, inference/, the
    # LLM and other people's web servers, all of which are shared by
    # every concurrent run. A per-request override would let one caller
    # raise the load everyone else is subject to. See
    # src/services/concurrency.py.
    "ANALYSIS_MAX_CONCURRENCY", "CLAIM_MAX_CONCURRENCY",
    "QUERY_MAX_CONCURRENCY", "SEARXNG_MAX_CONCURRENCY",
    "SCRAPE_MAX_CONCURRENCY", "INFERENCE_MAX_CONCURRENCY",
    "LLM_MAX_CONCURRENCY", "BROWSER_MAX_CONCURRENCY",
    "DUCKDUCKGO_MAX_CONCURRENCY",
    # Normalised weight groups - same reasoning as the ranking weights
    # above: a caller setting one member alone de-normalises the score.
    "RANKING_LEXICAL_WEIGHT",
    "PERTINENCE_SEMANTIC_WEIGHT", "PERTINENCE_LEXICAL_WEIGHT",
    # Where the news map reads its articles: deployment, like LAKE_PATH
    # (src/services/news_map/graph_source.py).
    "MAP_SOURCE", "MAP_GRAPH_SOURCE_ID", "MAP_GRAPH_LABELS", "MAP_IMAGES_DIR",
    "MAP_SITE_ONLY", "SITE_PATH", "MAP_SNAPSHOT",
}

# These two files are where the thresholds are defined and defaulted, so
# of course they read settings directly.
THRESHOLD_DEFINITION_FILES = {"config/settings.py", "config/thresholds.py"}

SETTINGS_READ = re.compile(r"\bsettings\.([A-Z][A-Z0-9_]*)")

TRIPLE_QUOTES = ('"' * 3, "'" * 3)


def code_lines(path: Path):
    """
    (number, line) for lines that are actual code. Comment lines and
    docstring bodies are skipped: a rule quoted inside a docstring is
    documentation of the rule, not a violation of it - which is how the
    first run of these tests flagged the comment explaining why frozen
    class attributes are forbidden.
    """

    in_docstring = False

    for number, line in enumerate(
        path.read_text(encoding="utf-8").splitlines(), start=1
    ):
        stripped = line.strip()

        if any(stripped.count(q) == 1 for q in TRIPLE_QUOTES):
            in_docstring = not in_docstring
            continue

        if in_docstring or stripped.startswith("#"):
            continue

        yield number, line.split("  #")[0]


def test_every_per_run_tunable_is_read_through_pipeline_thresholds():
    """
    A threshold read straight from `settings` cannot be overridden for a
    single run, which is exactly how EVIDENCE_FETCH_CANDIDATES ended up
    being the one knob a caller could not tune while the docs claimed
    every threshold was tunable.
    """

    from src.config.thresholds import PipelineThresholds

    known = {name.upper() for name in PipelineThresholds.model_fields}

    offenders = []

    for path in PYTHON_FILES:

        name = relative(path)

        if name in THRESHOLD_DEFINITION_FILES:
            continue

        for number, line in code_lines(path):

            for setting in SETTINGS_READ.findall(line):

                if setting in NON_THRESHOLD_SETTINGS:
                    continue

                # A default on an instance is fine - it is the fallback
                # when no per-run value is supplied.
                if setting in known or "default" in line.lower():
                    continue

                offenders.append(f"{name}:{number}  {line.strip()}")

    assert offenders == [], (
        "Add these to PipelineThresholds, or to NON_THRESHOLD_SETTINGS if "
        "they are infrastructure rather than per-run tunables:\n  "
        + "\n  ".join(offenders)
    )


def test_the_two_threshold_models_expose_the_same_fields():
    """
    ThresholdOverrides is PipelineThresholds with every field optional.
    A knob added to one and forgotten in the other is silently
    un-overridable.
    """

    from src.config.thresholds import (
        PipelineThresholds,
        RewriteTargetOverrides,
        RewriteTargets,
        ThresholdOverrides,
        WriterThresholdOverrides,
        WriterThresholds,
    )

    assert set(ThresholdOverrides.model_fields) == set(
        PipelineThresholds.model_fields
    )

    # The writer's pair, apart from the pipeline's on purpose
    # (WriterThresholds' docstring), held together the same way.
    assert set(WriterThresholdOverrides.model_fields) == set(
        WriterThresholds.model_fields
    )

    # The rewrite stage's targets (RewriteTargets' docstring), apart from
    # both for the same reason, and held together the same way - bounds
    # and aliases too, since a request sends them under the review's
    # metric keys and a target out of 0-100 would be met or failed by
    # every score.
    assert set(RewriteTargetOverrides.model_fields) == set(
        RewriteTargets.model_fields
    )

    for name, field in RewriteTargets.model_fields.items():
        override = RewriteTargetOverrides.model_fields[name]
        assert override.alias == field.alias, name
        assert override.metadata == field.metadata, name


# ----------------------------------------------------------------------
# "Bump SCHEMA_VERSION whenever the analyze() response changes shape"
# ----------------------------------------------------------------------

# The response shape per cache schema version. Change these together or
# the cache serves an old shape forever: it never expires, and a hit
# never rewrites the entry, so a stale one cannot heal on its own.
ANALYZE_RESPONSE_SHAPE = {
    3: {
        "url", "storage", "thresholds", "title", "keywords", "entities",
        "topics", "sentiment", "quality", "claims", "validity",
        "factCheck", "cached",
    },
    # 4 has the same *top-level* keys as 3, and still had to be a new
    # version: the fact-checking restructure added fields inside `claims`
    # (agreements, discrepancies, independentDomains), inside each
    # evidence item (stance, quote, domain, engines and the three ranking
    # factors) and inside `factCheck` (belowAnchorFloor). A v3 entry is
    # missing all of them, and since the cache never expires and a hit
    # never rewrites its entry, it would go on serving a response with no
    # per-source detail in it forever. This test only compares the top
    # level, so it would not have caught that on its own.
    4: {
        "url", "storage", "thresholds", "title", "keywords", "entities",
        "topics", "sentiment", "quality", "claims", "validity",
        "factCheck", "cached",
    },
    # 5 again has the same top-level keys: each evidence item gained
    # `reliabilityKnown` (whether its reliability figure is a real rating
    # or just the default for an unrated domain). A v4 entry lacks it and
    # would show every unrated source as if it had been rated.
    5: {
        "url", "storage", "thresholds", "title", "keywords", "entities",
        "topics", "sentiment", "quality", "claims", "validity",
        "factCheck", "cached",
    },
    # 6 again has the same top-level keys: each entry of `topics` gained
    # `keywords` (the topic's own keywords scored against the article). A
    # v5 entry lacks it, and the page would show no topic keywords for any
    # article already cached - forever, since the cache never expires.
    6: {
        "url", "storage", "thresholds", "title", "keywords", "entities",
        "topics", "sentiment", "quality", "claims", "validity",
        "factCheck", "cached",
    },
    # 7, same top-level keys again. Evidence items gained `foundBy` and
    # `fusionScore` (which of the claim's queries returned this page, and
    # how much they agreed), `lexicalScore` (how much of the claim's own
    # vocabulary the source contains) and `pertinenceScore` (whether it
    # addresses the claim at all). A v6 entry has none of them, so the
    # sources panel could not say why a source was kept or cut - and,
    # worse, a v6 entry was produced *before* the pertinence gate
    # existed, so its evidence set may include sources this version
    # would have refused to show the model at all.
    7: {
        "url", "storage", "thresholds", "title", "keywords", "entities",
        "topics", "sentiment", "quality", "claims", "validity",
        "factCheck", "cached",
    },
    # 8, same top-level keys again. Each entry of `claims` gained
    # `llmUnreachable`: whether the LLM was never actually reached for
    # that claim, as opposed to being asked and finding nothing to
    # confirm it with. A v7 entry lacks it, and would render an
    # infrastructure failure identically to a genuine UNVERIFIED forever.
    8: {
        "url", "storage", "thresholds", "title", "keywords", "entities",
        "topics", "sentiment", "quality", "claims", "validity",
        "factCheck", "cached",
    },    # 9, same keys, and no field added anywhere - bumped for the
    # *values*. Every v8 entry was extracted with `title: None`
    # (trafilatura 2.x drops metadata unless asked), and its claims were
    # checked as lone sentences without the article's subject. That is
    # how an article about aura-farming battles had a claim confirmed
    # TRUE by the Mexico City marathon. A v8 entry would go on serving
    # that verdict forever.
    9: {
        "url", "storage", "thresholds", "title", "keywords", "entities",
        "topics", "sentiment", "quality", "claims", "validity",
        "factCheck", "cached",
    },
    # 10, same top-level keys. Each entry of `claims` gained
    # `searchUnavailable`: whether the web search could not be carried
    # out for that claim, as opposed to running and finding nothing. A v9
    # entry lacks it - and one written during the 2026-09-25 outage holds
    # UNVERIFIED verdicts that were really a dead search, served forever.
    10: {
        "url", "storage", "thresholds", "title", "keywords", "entities",
        "topics", "sentiment", "quality", "claims", "validity",
        "factCheck", "cached",
    },
    # 11, same keys, bumped for the *values*: a definitive verdict that
    # cited only sources the model itself marked "unrelated" is now
    # UNVERIFIED, and such citations no longer raise the confidence. A v10
    # entry may hold a TRUE resting on off-subject pages, served forever.
    11: {
        "url", "storage", "thresholds", "title", "keywords", "entities",
        "topics", "sentiment", "quality", "claims", "validity",
        "factCheck", "cached",
    },
    # 12, same keys: every claim gained `secondLook` (the first verdict,
    # when a second look replaced it - services/fact_checker/second_look.py),
    # and `thresholds` the two second-look fields. A v11 entry has neither.
    12: {
        "url", "storage", "thresholds", "title", "keywords", "entities",
        "topics", "sentiment", "quality", "claims", "validity",
        "factCheck", "cached",
    },
    # 13, same keys: `factCheck` gained foundVerdict, claimsJudged,
    # claimsUnverified and claimsNotChecked - what was found, apart from
    # how much could be checked (Sep 21 audit). A v12 entry has none.
    13: {
        "url", "storage", "thresholds", "title", "keywords", "entities",
        "topics", "sentiment", "quality", "claims", "validity",
        "factCheck", "cached",
    },
    # 14, same keys: each claim gained `restatement` - what the sentence
    # was checked as, when CLAIM_RESTATEMENT restated it (2026-11-03).
    # A v13 entry lacks it.
    14: {
        "url", "storage", "thresholds", "title", "keywords", "entities",
        "topics", "sentiment", "quality", "claims", "validity",
        "factCheck", "cached",
    },
    # 15, same keys: each claim gained `questionPlan` - the questions it
    # was searched by and their answers, under QUERY_PLAN=questions
    # (2026-11-06). A v14 entry lacks it.
    15: {
        "url", "storage", "thresholds", "title", "keywords", "entities",
        "topics", "sentiment", "quality", "claims", "validity",
        "factCheck", "cached",
    },
    # 16: the same keys. `entities` is filled only when the article's own
    # check passed, extracted after it (2026-11-17); a v15 entry has them
    # for an article that did not check out.
    16: {
        "url", "storage", "thresholds", "title", "keywords", "entities",
        "topics", "sentiment", "quality", "claims", "validity",
        "factCheck", "cached",
    },
    # 17: the same keys. `validity` lost hasTopic, impactScore and
    # impactReasons when admission became the duplicate check alone
    # (2026-12-10); a v16 entry still carries the gates' verdicts.
    17: {
        "url", "storage", "thresholds", "title", "keywords", "entities",
        "topics", "sentiment", "quality", "claims", "validity",
        "factCheck", "cached",
    },
}


def test_the_analyze_response_shape_matches_the_cache_schema_version():

    from unittest.mock import Mock

    from src.services.analysis_cache import AnalysisCache
    from src.services.analysis_service import AnalysisService
    from src.models.fact_checker.fact_check_report import FactCheckReport

    from tests.factories import create_article
    from tests.services.test_analysis_service import FakeCache, make_news

    version = AnalysisCache.SCHEMA_VERSION

    assert version in ANALYZE_RESPONSE_SHAPE, (
        f"SCHEMA_VERSION is {version} but ANALYZE_RESPONSE_SHAPE does not "
        "describe it - record the new shape here in the same commit."
    )

    article = create_article()

    extractor = Mock()
    extractor.extract.return_value = make_news(id=article.id)

    enrichment = Mock()
    enrichment.process.return_value = article
    # Since 2026-11-17 the article's entities come after its check.
    enrichment.entities_of.return_value = article.entities if article is not None else {}

    fact_checker = Mock()
    fact_checker.run.return_value = FactCheckReport(
        article_id=article.id, validation_passed=True,
    )

    result = AnalysisService(
        fact_checker=fact_checker,
        extractor=extractor,
        enrichment_pipeline=enrichment,
        cache=FakeCache(),
        lake=None,
    ).analyze("https://example.com/a")

    assert set(result) == ANALYZE_RESPONSE_SHAPE[version], (
        "The analyze() response changed shape. Bump "
        "AnalysisCache.SCHEMA_VERSION and record the new key set above."
    )


# ----------------------------------------------------------------------
# "No test module calls its own test function at module level"
# ----------------------------------------------------------------------

TESTS = Path(__file__).resolve().parent

BARE_TEST_CALL = re.compile(r"^test_[A-Za-z0-9_]*\(\)\s*$")


def test_no_test_module_runs_itself_during_collection():
    """
    A bare `test_x()` at module level runs during *collection*, before
    pytest controls execution. This has bitten three times: live network
    scraping on import, a committed fixture overwritten on every run, and
    - worst - two failing assertions that aborted collection and stopped
    the entire suite of 155 unrelated tests from running at all.
    """

    offenders = [
        f"{path.relative_to(TESTS).as_posix()}:{number}"
        for path in TESTS.rglob("test_*.py")
        for number, line in enumerate(
            path.read_text(encoding="utf-8").splitlines(), start=1
        )
        if BARE_TEST_CALL.match(line)
    ]

    assert offenders == [], (
        "Remove these module-level calls - pytest will run them:\n  "
        + "\n  ".join(offenders)
    )


# ----------------------------------------------------------------------
# "No __init__.py anywhere in src/"
# ----------------------------------------------------------------------


def test_src_stays_a_namespace_package():
    """
    Stated in CLAUDE.md as a consistent convention; also load-bearing,
    since the Docker image never installs the project and imports it from
    the working directory instead.
    """

    found = [relative(p) for p in SRC.rglob("__init__.py")]

    assert found == [], f"src/ must have no __init__.py files: {found}"


# ----------------------------------------------------------------------
# Pipeline stages must report themselves
# ----------------------------------------------------------------------


# Every local name a phase event is emitted through. `report` and
# `phase` were added when the fact-checker started wrapping the raw
# callback - to stamp the claim index onto each event, and to serialise
# calls now that claims run concurrently. Without them the wrapper would
# have been a hole straight through this rule: the literals moved onto
# the wrapper, and only the forwarding call kept the old name.
PHASE_EMITTERS = {"report_phase", "on_phase", "report", "phase"}

# Files allowed to pass a phase name they were *given* rather than one
# they name. These are the forwarding calls inside those wrappers: the
# literal was already checked at the wrapper's own call site, and
# demanding one here would mean no wrapper could exist at all. A file
# earns a place here by forwarding a name, never by computing one - the
# test below holds it to that.
PHASE_FORWARDING_FILES = {
    "services/fact_checker/fact_checker.py",
}

# Files that say again events the pipeline already said: the evaluation
# harness's replay (evaluation/replay.py) keeps a claim's retrieval
# events, names and all, and re-emits them when it replays that claim.
# Every name it passes was a literal at the pipeline's own call site; it
# must never name a phase of its own, which the test below holds it to.
PHASE_REPLAYING_FILES = {
    "evaluation/replay.py",
}


def test_every_on_phase_caller_passes_a_string_literal_phase():
    """
    CLAUDE.md: don't add a pipeline stage without also calling on_phase.
    The weaker thing that can actually be checked automatically is that
    every phase name is a literal - a computed phase name cannot be found
    by grep, and the frontend's PhaseStepper matches on literals.
    """

    offenders = []

    for path in PYTHON_FILES:

        if relative(path) in PHASE_FORWARDING_FILES | PHASE_REPLAYING_FILES:
            continue

        tree = ast.parse(path.read_text(encoding="utf-8"))

        for node in ast.walk(tree):

            if not isinstance(node, ast.Call):
                continue

            name = getattr(node.func, "id", None) or getattr(
                node.func, "attr", None
            )

            if name not in PHASE_EMITTERS:
                continue

            if node.args and not isinstance(node.args[0], ast.Constant):
                offenders.append(f"{relative(path)}:{node.lineno}")

    assert offenders == [], (
        "Phase names must be string literals so they can be grepped and "
        "matched by the frontend:\n  " + "\n  ".join(offenders)
    )


def test_a_phase_forwarding_file_still_names_its_own_phases():
    """
    The exemption above is for forwarding a name, not for inventing one.
    An exempt file must still emit every phase of its own as a literal,
    and its forwarding calls must pass a plain parameter - otherwise the
    exemption quietly becomes "this file is not checked".
    """

    offenders = []

    for name in PHASE_FORWARDING_FILES:

        path = SRC / name

        assert path.exists(), f"{name} is exempted but does not exist"

        tree = ast.parse(path.read_text(encoding="utf-8"))

        literals = 0
        forwarded = 0

        for node in ast.walk(tree):

            if not isinstance(node, ast.Call):
                continue

            called = getattr(node.func, "id", None) or getattr(
                node.func, "attr", None
            )

            if called not in PHASE_EMITTERS or not node.args:
                continue

            if isinstance(node.args[0], ast.Constant):
                literals += 1
            elif isinstance(node.args[0], ast.Name):
                forwarded += 1
            else:
                # Neither a literal nor a name handed in from elsewhere:
                # an expression, which is exactly what cannot be grepped.
                offenders.append(f"{name}:{node.lineno}")

        assert literals > 0, (
            f"{name} is exempted from the literal rule but emits no literal "
            "phases at all - remove it from PHASE_FORWARDING_FILES"
        )

        assert forwarded > 0, (
            f"{name} no longer forwards a phase name - remove it from "
            "PHASE_FORWARDING_FILES"
        )

    assert offenders == [], (
        "A forwarded phase name must be a plain parameter, not a computed "
        "expression:\n  " + "\n  ".join(offenders)
    )


def test_a_phase_replaying_file_names_no_phase_of_its_own():
    """
    The replay exemption covers saying recorded events again, nothing
    else: a literal phase in a replaying file would be a stage the
    pipeline never had, emitted only under replay.
    """

    for name in PHASE_REPLAYING_FILES:

        path = SRC / name

        assert path.exists(), f"{name} is exempted but does not exist"

        tree = ast.parse(path.read_text(encoding="utf-8"))

        literals = [
            node.lineno
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and (getattr(node.func, "id", None) or getattr(node.func, "attr", None)) in PHASE_EMITTERS
            and node.args
            and isinstance(node.args[0], ast.Constant)
        ]

        assert literals == [], f"{name} names phases of its own at lines {literals}"


# ----------------------------------------------------------------------
# Tests must not read settings for expected values
# ----------------------------------------------------------------------

SETTINGS_IN_ASSERT = re.compile(r"^\s*assert\b.*\bsettings\.([A-Z][A-Z0-9_]*)")

# Files whose whole job is to check that a default arrives from settings.
# Asserting "the default equals the configured default" is tautological
# but harmless; asserting a numeric *relationship* against it is the
# hazard this rule exists for, and that is what these files do not do.
SETTINGS_ASSERTION_EXCEPTIONS = {
    "config/test_thresholds.py",
    "api/test_threshold_routes.py",
    "api/test_claim_and_enrich_routes.py",
}


def test_no_test_asserts_against_a_threshold_read_from_settings():
    """
    `.env` is deliberately not in git, so a test that asserts against it
    passes or fails depending on the machine. test_related_article did
    exactly this - it needed 0.80 <= 0.970 < DUPLICATE_THRESHOLD, and
    someone tuning that value locally turned it red for no reason.

    Scoped to *threshold* settings. EMBEDDING_DIMENSION and friends are
    infrastructure contracts: a test asserting the loaded model matches
    the configured dimension is doing exactly its job, and must not be
    swept up by this rule.
    """

    from src.config.thresholds import PipelineThresholds

    threshold_settings = {
        name.upper() for name in PipelineThresholds.model_fields
    }

    offenders = []

    for path in TESTS.rglob("test_*.py"):

        name = path.relative_to(TESTS).as_posix()

        if name in SETTINGS_ASSERTION_EXCEPTIONS:
            continue

        for number, line in enumerate(
            path.read_text(encoding="utf-8").splitlines(), start=1
        ):
            match = SETTINGS_IN_ASSERT.match(line)

            if match and match.group(1) in threshold_settings:
                offenders.append(f"{name}:{number}  {line.strip()}")

    assert offenders == [], (
        "Pass an explicit PipelineThresholds instead of asserting against "
        "whatever .env happens to contain:\n  " + "\n  ".join(offenders)
    )


# ----------------------------------------------------------------------
# Both supported languages stay wired up
# ----------------------------------------------------------------------


# "ca" is a writing language only (drafts), so it is in WRITING_LEXICONS
# and not in LEXICONS, which the language detector reads.
@pytest.mark.parametrize("language", ["en", "es", "ca"])
def test_both_languages_have_a_complete_lexicon(language):
    """
    The pipeline scored every article with English word lists while 7 of
    the 12 configured sources publish in Spanish. A half-filled lexicon
    silently reintroduces that.
    """

    from src.config.lexicons import WRITING_LEXICONS

    lexicon = WRITING_LEXICONS[language]

    empty = [
        field
        for field in lexicon.__dataclass_fields__
        if field != "language" and not getattr(lexicon, field)
    ]

    assert empty == [], f"{language} lexicon has empty sets: {empty}"


def test_every_configured_source_language_has_a_lexicon():
    """
    Adding a source in a third language is a YAML change, which would
    otherwise silently fall back to English scoring.
    """

    import yaml

    from src.config.lexicons import SUPPORTED_LANGUAGES

    sources = Path(__file__).resolve().parents[1] / "data" / "sources"

    languages = {
        yaml.safe_load(path.read_text(encoding="utf-8")).get("language", "en")
        for path in sources.glob("*.yaml")
    }

    unsupported = languages - SUPPORTED_LANGUAGES

    assert unsupported == set(), (
        f"Sources declare {unsupported}, which has no lexicon in "
        "src/config/lexicons.py - those articles would be scored as English."
    )


# ----------------------------------------------------------------------
# Tests must not write over tracked sample data
# ----------------------------------------------------------------------

TRACKED_SAMPLE_PATHS = {"PROCESSED_PATH", "RAW_PATH"}


def _tracked_folder(call: "ast.Call") -> str | None:
    """The tracked settings path a LocalRepository(...) call points at."""

    if getattr(call.func, "id", None) != "LocalRepository":
        return None

    for keyword in call.keywords:

        if keyword.arg != "folder":
            continue

        value = keyword.value

        if (
            isinstance(value, ast.Attribute)
            and getattr(value.value, "id", None) == "settings"
            and value.attr in TRACKED_SAMPLE_PATHS
        ):
            return value.attr

    return None


def test_no_test_saves_into_the_tracked_sample_directories():
    """
    `backend/data/raw` and `backend/data/processed` hold nine committed
    sample files each. A test that saves through a LocalRepository over
    either rewrites tracked files on every run.

    This has happened twice: `tests/processors/nlp/test_pipeline.py` did
    it and was fixed, and `tests/processors/nlp/test_all_news.py` was
    still doing it - invisible
    only because that file sat behind an `--ignore` flag somebody had to
    remember to pass.

    *Reading* from those paths is fine and is what both tests
    legitimately do. AST rather than a line window, so that the
    read-only repository and the tmp_path one a few lines below it are
    told apart - a regex over nearby lines flagged exactly that pair.
    """

    offenders = []

    for path in TESTS.rglob("test_*.py"):

        tree = ast.parse(path.read_text(encoding="utf-8"))

        # Variables bound to a repository over a tracked directory.
        tracked_names: dict[str, int] = {}

        for node in ast.walk(tree):

            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):

                folder = _tracked_folder(node.value)

                if folder:
                    for target in node.targets:
                        if isinstance(target, ast.Name):
                            tracked_names[target.id] = node.lineno

            # LocalRepository(folder=settings.X).save(...) in one go.
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "save"
                and isinstance(node.func.value, ast.Call)
                and _tracked_folder(node.func.value)
            ):
                offenders.append(
                    f"{path.relative_to(TESTS).as_posix()}:{node.lineno}"
                )

        for node in ast.walk(tree):

            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "save"
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id in tracked_names
            ):
                offenders.append(
                    f"{path.relative_to(TESTS).as_posix()}:{node.lineno} "
                    f"({node.func.value.id} is bound to a tracked directory "
                    f"at line {tracked_names[node.func.value.id]})"
                )

    assert offenders == [], (
        "Save through a LocalRepository over tmp_path instead - these "
        "write over committed sample data:\n  " + "\n  ".join(sorted(offenders))
    )


def test_the_slow_marker_is_registered():
    """
    An unregistered marker is silently a no-op under
    `-m 'not slow'`, which would put the slow tests back into every run.
    """

    import tomllib

    pyproject = Path(__file__).resolve().parents[1] / "pyproject.toml"

    config = tomllib.loads(pyproject.read_text(encoding="utf-8"))

    pytest_config = config["tool"]["pytest"]["ini_options"]

    assert any(
        marker.startswith("slow:") for marker in pytest_config["markers"]
    )
    assert "not slow" in pytest_config["addopts"]


# ----------------------------------------------------------------------
# The ML models stay in inference/
# ----------------------------------------------------------------------

ML_LIBRARIES = {"torch", "transformers", "gliner", "sentence_transformers"}


def test_the_backend_does_not_import_a_model_library():
    """
    GLiNER, the sentiment classifier and the embedding model live in
    inference/ and are reached over HTTP (src/services/inference_client.py).
    A local import here doesn't fail loudly - it quietly puts ~2GB of
    wheels back into the backend image and a multi-second model load
    back into the request path, which is exactly what the split removed.

    Checked by AST rather than by grep so a library named inside a
    comment or a docstring (this file's own list, for one) isn't
    mistaken for an import.
    """

    offenders = []

    for path in PYTHON_FILES:

        tree = ast.parse(path.read_text(encoding="utf-8"))

        for node in ast.walk(tree):

            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            else:
                continue

            for name in names:
                if name.split(".")[0] in ML_LIBRARIES:
                    offenders.append(f"{relative(path)}:{node.lineno}  {name}")

    assert offenders == [], (
        "These belong in inference/, reached through InferenceClient:\n  "
        + "\n  ".join(offenders)
    )


def test_the_dependency_list_carries_no_model_library():
    """
    The import check above passes trivially if someone adds the
    dependency back without importing it yet. Both must stay clean, or
    the image regrows quietly.
    """

    import tomllib

    pyproject = Path(__file__).resolve().parents[1] / "pyproject.toml"

    config = tomllib.loads(pyproject.read_text(encoding="utf-8"))

    declared = {
        # "gliner==0.2.28" -> "gliner"; the lock pins the version.
        re.split(r"[=<>!~\[]", dependency)[0].strip().replace("-", "_")
        for dependency in config["project"]["dependencies"]
    }

    assert declared & ML_LIBRARIES == set(), (
        f"backend/pyproject.toml declares {sorted(declared & ML_LIBRARIES)} - "
        "those moved to inference/pyproject.toml."
    )
