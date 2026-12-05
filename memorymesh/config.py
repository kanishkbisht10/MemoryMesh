"""Configuration constants and environment-driven deployment settings for MemoryMesh."""

import os
from pathlib import Path


def env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def parse_allowed_origins(raw: str) -> list[str]:
    """Split comma-separated origins and normalize their optional trailing slash."""
    return [origin.strip().rstrip("/") for origin in raw.split(",") if origin.strip().rstrip("/")]


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
ARTIFACTS_DIR = BASE_DIR / "artifacts"

MODEL_CACHE_DIR = os.getenv("MODEL_CACHE_DIR", "").strip()
if MODEL_CACHE_DIR:
    os.environ.setdefault("HF_HOME", MODEL_CACHE_DIR)
    os.environ.setdefault("SENTENCE_TRANSFORMERS_HOME", MODEL_CACHE_DIR)

DB_PATH = Path(os.getenv("DB_PATH", str(DATA_DIR / "memorymesh.db")))
DEMO_DB_PATH = Path(os.getenv("DEMO_DB_PATH", str(DATA_DIR / "demo.db")))
CACHE_PATH = Path(os.getenv("CACHE_PATH", str(DATA_DIR / "extraction_cache.json")))
SCENARIO_PATH = DATA_DIR / "scenario_messages.json"
QUESTIONS_PATH = DATA_DIR / "test_questions.json"
EVAL_RESULTS_PATH = DATA_DIR / "eval_results.json"
CONSTRAINTS_PATH = DATA_DIR / "constraints.json"

EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
NLI_MODEL = "cross-encoder/nli-deberta-v3-base"
RERANKER_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"

# Deployment & operational flags
LITE_MODE = env_bool("LITE_MODE", False)
NO_ML_MODE = env_bool("NO_ML_MODE", False)
DEMO_MODE = env_bool("DEMO_MODE", False)
RATE_LIMIT_RPM = int(os.getenv("RATE_LIMIT_RPM", "60"))
MAX_REQUEST_BYTES = int(os.getenv("MAX_REQUEST_BYTES", str(1024 * 1024)))
ALLOWED_ORIGINS = parse_allowed_origins(
    os.getenv(
        "ALLOWED_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://127.0.0.1:8000,http://localhost:8000",
    )
)


def get_runtime_settings() -> dict:
    """Resolve deployment settings dynamically from environment variables."""
    lite = env_bool("LITE_MODE", LITE_MODE)
    no_ml = env_bool("NO_ML_MODE", NO_ML_MODE)
    demo = env_bool("DEMO_MODE", DEMO_MODE)
    api_key = (os.getenv("API_KEY") or os.getenv("MEMORYMESH_API_KEY") or "").strip()
    raw_origins = os.getenv("ALLOWED_ORIGINS")
    origins = (
        parse_allowed_origins(raw_origins)
        if raw_origins is not None
        else list(ALLOWED_ORIGINS)
    )
    return {
        "lite_mode": lite,
        "no_ml_mode": no_ml,
        "demo_mode": demo,
        "api_key": api_key,
        "allowed_origins": origins or ["http://127.0.0.1:8000"],
        "allowed_origin_regex": os.getenv("ALLOWED_ORIGIN_REGEX", "").strip() or None,
        "db_path": Path(os.getenv("DB_PATH", str(DB_PATH))),
        "demo_db_path": Path(os.getenv("DEMO_DB_PATH", str(DEMO_DB_PATH))),
        "cache_path": Path(os.getenv("CACHE_PATH", str(CACHE_PATH))),
        "rate_limit_rpm": int(os.getenv("RATE_LIMIT_RPM", str(RATE_LIMIT_RPM))),
        "max_request_bytes": int(os.getenv("MAX_REQUEST_BYTES", str(MAX_REQUEST_BYTES))),
        "model_cache_dir": os.getenv("MODEL_CACHE_DIR", MODEL_CACHE_DIR).strip(),
    }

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
