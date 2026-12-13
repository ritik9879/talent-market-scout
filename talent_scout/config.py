"""Central tunables. Every threshold the agent uses lives here so it can be justified in one place."""
import os

from dotenv import load_dotenv

load_dotenv()

# --- routing limits ---
MAX_CLARIFY_ROUNDS = 2      # re-ask at most twice, then proceed with stated assumptions
MAX_RETRIES = 2             # "broaden and fetch again" at most twice (per spec)
MIN_RELEVANT = int(os.getenv("MIN_RELEVANT_POSTINGS", "30"))  # below this -> "too few postings"

# --- fetching ---
MAX_TOOL_ROUNDS = 4         # LLM<->tool turns per fetch pass
MAX_TOOL_CALLS_PER_FETCH = 8
MAX_ANALYSED = int(os.getenv("MAX_ANALYSED_POSTINGS", "600"))  # hard cap on postings sent to the LLM

# --- analysis ---
BATCH_SIZE = int(os.getenv("BATCH_SIZE", "40"))  # postings per LLM call (parallelised with Send)
DESC_CHARS = 600                                  # description chars per posting sent to the LLM

# --- confidence thresholds (number of postings behind an insight) ---
CONF_HIGH_N = 30            # >=30 postings: strong evidence
CONF_MED_N = 10             # 10-29: partial; <10: directional only
SALARY_MAX_SPREAD = 0.6     # (p75-p25)/median above this => pay evidence is mixed -> cap at Medium
SALARY_MIN_DISCLOSURE = 0.2  # <20% of postings disclose pay => sample may be biased -> cap at Medium
