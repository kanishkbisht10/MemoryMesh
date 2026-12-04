"""Configuration constants for MemoryMesh."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
ARTIFACTS_DIR = BASE_DIR / "artifacts"

DB_PATH = DATA_DIR / "memorymesh.db"
CACHE_PATH = DATA_DIR / "extraction_cache.json"
SCENARIO_PATH = DATA_DIR / "scenario_messages.json"
QUESTIONS_PATH = DATA_DIR / "test_questions.json"
EVAL_RESULTS_PATH = DATA_DIR / "eval_results.json"
CONSTRAINTS_PATH = DATA_DIR / "constraints.json"

EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
NLI_MODEL = "cross-encoder/nli-deberta-v3-base"
RERANKER_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"

# v3 Ablation & Feature Flags
RETRIEVAL_MODE = "hybrid_rerank"  # vector | bm25 | hybrid | hybrid_rerank
ENTITY_GUARD = "token_diff"       # suffix | token_diff
ENABLE_MULTI_CLAIM = True
ENABLE_CANONICALIZER = True
ENABLE_PER_ATTRIBUTE_POLICY = True
ENABLE_CONSENSUS = True
ENABLE_ANSWER_SYNTHESIS = True
ENABLE_RELIABILITY_LEARNING = False

ENTITY_QUALIFIER_TOKENS = {
    "east", "west", "north", "south", "central",
    "alpha", "beta", "gamma", "delta",
    "primary", "secondary", "backup", "prime", "spare", "replica", "main",
    "prod", "staging", "dev", "archive", "sandbox",
    "us", "eu", "apac",
    "a", "b", "c", "d", "v1", "v2", "v3",
}

GEMINI_MODEL = "gemini-2.0-flash"
GROQ_MODEL = "llama-3.1-8b-instant"
LLM_ROUTER_CACHE_PATH = DATA_DIR / "llm_router_cache.json"

# Free-tier provider quotas & router tuning (check dashboards before large runs)
LLM_PROVIDER_LIMITS = {
    "gemini": {"rpm": 14, "rpd": 1400, "model": GEMINI_MODEL},
    "groq": {"rpm": 28, "rpd": 14000, "model": GROQ_MODEL},
}
LLM_MAX_RETRIES = 3
LLM_RETRY_BASE_SEC = 1.5
EXTRACTION_BATCH_SIZE = 8
ENABLE_ENTITY_LLM_ADJUDICATION = True
ABSTENTION_MIN_CONFIDENCE = 0.25
BORDERLINE_ENTITY_LOW = 0.72
BORDERLINE_ENTITY_HIGH = 0.88

# Source reliability weights (0.0 - 1.0)
SOURCE_RELIABILITY = {
    "official_doc": 0.95,
    "terraform_config": 0.95,
    "runbook": 0.92,
    "incident_postmortem": 0.91,
    "ci_cd_log": 0.90,
    "jira_ticket": 0.82,
    "engineering_email": 0.80,
    "github_pr": 0.78,
    "manual_input": 0.78,
    "slack_lead": 0.75,
    "meeting_notes": 0.72,
    "slack_message": 0.45,
    "slack_rumor": 0.35,
}

DEFAULT_SOURCE_RELIABILITY = 0.60

# Normalization thresholds
ENTITY_SIMILARITY_THRESHOLD = 0.86
ATTRIBUTE_SIMILARITY_THRESHOLD = 0.80
FUZZY_MATCH_THRESHOLD = 90

# Confidence scoring parameters
TIME_DECAY_HALF_LIFE_DAYS = 365.0
MIN_TIME_DECAY = 0.55
CORROBORATION_BOOST_PER_SOURCE = 0.04
MAX_CORROBORATION_BOOST = 0.12
DISPUTED_CONFIDENCE_PENALTY = 0.65
RELIABILITY_TIE_EPSILON = 0.10
TIME_TIE_HOURS = 48.0

# Consolidation parameters (Phase 6)
CONSOLIDATION_MIN_CHAIN = 2
CONSOLIDATION_MIN_AGE_DAYS = 30
