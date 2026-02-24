from enum import Enum

class RelationType(str, Enum):
    # The Therapy
    TREATS = "TREATS"                         # Treats disease
    DOES_NOT_TREAT = "DOES_NOT_TREAT"         # Explicit negation (Hard Negative)
    INDICATED_FOR = "INDICATED_FOR"
    NOT_INDICATED_FOR = "NOT_INDICATED_FOR"
    PREVENTS = "PREVENTS"
    
    # Impact on biomarkers 
    INCREASES = "INCREASES"                   # Increases level
    DECREASES = "DECREASES"                   # Decreases level
    WORSENS = "WORSENS"
    ASSOCIATED_WITH = "ASSOCIATED_WITH"
    INCREASES_RISK_OF = "INCREASES_RISK_OF"
    DECREASES_RISK_OF = "DECREASES_RISK_OF"
    
    # Safety and Dosing
    CONTRAINDICATED_WITH = "CONTRAINDICATED_WITH"  # Cannot be used with condition X
    REQUIRES_DOSE_ADJUSTMENT = "REQUIRES_DOSE_ADJUSTMENT" # Requires adjustment
    REQUIRES_MONITORING = "REQUIRES_MONITORING"
    
    # Side effects
    CAUSES = "CAUSES"                         # Causes side effect
    HAS_SIDE_EFFECT = "HAS_SIDE_EFFECT"
    
    # Metabolism (for Multi-hop)
    INHIBITS = "INHIBITS"                     # Blocks enzyme
    METABOLIZED_BY = "METABOLIZED_BY"         # Metabolized by enzyme
    INTERACTS_WITH = "INTERACTS_WITH"


class IntensityLevel(str, Enum):
    MILD = "MILD"
    MODERATE = "MODERATE"
    SEVERE = "SEVERE"
    UNKNOWN = "UNKNOWN"


class Frequency(str, Enum):
    VERY_COMMON = "VERY_COMMON"
    COMMON = "COMMON"
    UNCOMMON = "UNCOMMON"
    RARE = "RARE"
    UNKNOWN = "UNKNOWN"


class EvidenceType(str, Enum):
    GUIDELINE = "GUIDELINE"
    TRIAL = "TRIAL"
    CASE_STUDY = "CASE_STUDY"
    TEXTBOOK = "TEXTBOOK"
    UNKNOWN = "UNKNOWN"