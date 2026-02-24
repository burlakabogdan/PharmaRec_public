import json
import os
import re
import logging
from langchain_core.messages import HumanMessage
from langchain_core.output_parsers import PydanticOutputParser
try:
    from langchain.output_parsers import OutputFixingParser
except ImportError:
    OutputFixingParser = None  # Optional; fallback to base parser if not installed
from langchain_core.prompts import PromptTemplate

from src.core.llm_factory import LLMFactory, pipeline_role_context
from src.core.config import get_settings
from src.core.ontology import RelationType
from src.core.utils import clean_json_output
from src.models.schemas import ExtractionResult
from src.agents.prompts import EXTRACTION_SYSTEM_PROMPT, CRITIC_SYSTEM_PROMPT
from src.evaluation.normalizer import canonicalize_threshold_fact, canonicalize_pathogen_target


logger = logging.getLogger(__name__)


class _RoleWrappedLLM:
    def __init__(self, llm, role: str):
        self._llm = llm
        self._role = role

    def invoke(self, *args, **kwargs):
        with pipeline_role_context(self._role):
            return self._llm.invoke(*args, **kwargs)

    async def ainvoke(self, *args, **kwargs):
        with pipeline_role_context(self._role):
            return await self._llm.ainvoke(*args, **kwargs)

    def batch(self, *args, **kwargs):
        with pipeline_role_context(self._role):
            return self._llm.batch(*args, **kwargs)

    async def abatch(self, *args, **kwargs):
        with pipeline_role_context(self._role):
            return await self._llm.abatch(*args, **kwargs)

    def __getattr__(self, name: str):
        return getattr(self._llm, name)

# NOTE: EXTRACTION_SYSTEM_PROMPT has been moved to src/agents/prompts.py for reuse across scripts.
# Import it via: from src.agents.prompts import EXTRACTION_SYSTEM_PROMPT




def _extract_json_candidate(raw: str) -> str | None:
    raw = (raw or "").strip()
    if not raw:
        return None

    raw = raw.replace("```json", "").replace("```", "").strip()

    # Fast path
    if raw.startswith("{") or raw.startswith("["):
        return raw

    # Fallback: take the broadest bracketed region
    obj_start = raw.find("{")
    obj_end = raw.rfind("}")
    if obj_start != -1 and obj_end != -1 and obj_end > obj_start:
        return raw[obj_start : obj_end + 1]

    arr_start = raw.find("[")
    arr_end = raw.rfind("]")
    if arr_start != -1 and arr_end != -1 and arr_end > arr_start:
        return raw[arr_start : arr_end + 1]

    return None

def extractor_node(state):
    """
    Extracts medical facts from text using the specified LLM.
    """
    text = state.get("text")
    model_override = state.get("model_override")
    
    settings = get_settings()
    provider_str = model_override or settings.ACTIVE_LLM_PROVIDER
    
    # Instantiate LLM with explicit split check
    _temp = float(os.environ.get("PHARMAREC_LLM_TEMPERATURE", "0"))
    if ":" in provider_str:
        provider, model_name = provider_str.split(":", 1)
        llm = LLMFactory.get_llm(provider=provider, model_name=model_name, temperature=_temp)
    else:
        llm = LLMFactory.get_llm(provider=provider_str, temperature=_temp)
    
    # Setup Parser + fixer for broken JSON (optional OutputFixingParser)
    base_parser = PydanticOutputParser(pydantic_object=ExtractionResult)
    parser = (
        OutputFixingParser.from_llm(parser=base_parser, llm=_RoleWrappedLLM(llm, "parser_fix"))
        if OutputFixingParser
        else base_parser
    )

    allowed_relations = ", ".join([r.value for r in RelationType])
    format_instructions = base_parser.get_format_instructions()

    # Build prompt manually (avoid PromptTemplate escaping issues with PydanticOutputParser JSON schema)
    def build_extraction_prompt(input_text: str) -> str:
        return (
            f"{EXTRACTION_SYSTEM_PROMPT}\n"
            f"Use ONLY these relations: {allowed_relations}.\n"
            f"{format_instructions}\n\nText: {input_text}"
        )
    
    # Simple chain: build prompt -> LLM -> parser
    chain = (lambda x: build_extraction_prompt(x["text"])) | llm | parser
    
    try:
        with pipeline_role_context("extractor"):
            result = chain.invoke({"text": text})
        facts = result.facts
    except Exception as e:
        # Fallback: by hand parsing JSON from raw content without OutputFixingParser
        logger.warning("Extraction failed: %s", e)
        facts = []
        try:
            # Get raw content without parser
            prompt_str = build_extraction_prompt(text)
            with pipeline_role_context("extractor"):
                response = llm.invoke(prompt_str)
            raw = getattr(response, "content", str(response))
            candidate = clean_json_output(raw)
            if candidate:
                data = json.loads(candidate)

                # Handle case where model returns list of facts directly instead of {"facts": [...]}
                if isinstance(data, list):
                    data = {"facts": data}

                parsed = ExtractionResult.model_validate(data)
                facts = parsed.facts
        except Exception as e2:
            logger.warning("Extraction fallback failed: %s", e2)
    
    # Apply threshold canonicalization to all extracted facts
    canonicalized_facts = []
    for fact in facts:
        fact_dict = fact.model_dump(mode="json") if hasattr(fact, "model_dump") else fact
        canonical_fact = canonicalize_threshold_fact(fact_dict)
        canonicalized_facts.append(canonical_fact)
        
    return {"extracted_facts": canonicalized_facts, "model_used": provider_str}


def ontology_node(state):
    """
    Standardizes node names (Stub for MVP - Fallback B).
    """
    facts = state.get("extracted_facts", [])
    # In a real scenario, this would query an ontology agent/API.
    # For MVP, we pass them through or mark as non-standardized.
    
    # Using LLM for simple standardization if needed, or just skip for MVP as per 'Fallback B' logic
    # "If unsure or not found -> leave standardized: False"
    
    return {"standardized_facts": facts}


def _parse_critic_response(raw_response: str, original_triplet: dict) -> dict:
    """
    Parse critic JSON response with backward compatibility.
    
    Args:
        raw_response: Raw JSON string from critic LLM
        original_triplet: Original triplet dict (for fallback and defaults)
    
    Returns:
        Dict with keys: score, action, rewrite_triplet, add_triplets, reason
        - New format: {"score": float, "action": "ACCEPT"|"REWRITE"|"REJECT", "rewrite_triplet": dict|null, "add_triplets": [...], "reason": str}
        - Legacy KEEP/DROP: Migrated to ACCEPT/REJECT
        - Legacy DERIVE: Migrated to ACCEPT with derived→add_triplets
        - Invalid JSON: {"score": 0.0, "action": "REJECT", "rewrite_triplet": None, "add_triplets": [], "reason": "invalid critic output"}
    
    This function ensures backward compatibility with legacy formats while supporting
    the new REWRITE capability and add_triplets field. Invalid JSON or missing fields trigger fallback to REJECT.
    """
    try:
        evaluation = json.loads(raw_response)
        
        # Extract score (required in both formats)
        score = float(evaluation.get("score", 0.0))
        reason = evaluation.get("reason", "No reason provided")
        
        # Check if new or legacy format (has "action" field)
        if "action" in evaluation:
            action = evaluation.get("action", "REJECT")
            
            # Backward compatibility: migrate legacy actions
            if action == "KEEP":
                action = "ACCEPT"
            elif action == "DROP":
                action = "REJECT"
            elif action == "DERIVE":
                # Migrate DERIVE to ACCEPT with derived→add_triplets
                action = "ACCEPT"
            
            # Validate action enum
            if action not in ("ACCEPT", "REWRITE", "REJECT"):
                logger.warning(f"Invalid action '{action}' in critic response, defaulting to REJECT")
                action = "REJECT"
            
            # Parse rewrite_triplet (new field name, was "rewrite")
            rewrite_triplet = evaluation.get("rewrite_triplet") or evaluation.get("rewrite")  # Backward compat
            if action == "REWRITE":
                if rewrite_triplet is None or not isinstance(rewrite_triplet, dict):
                    logger.warning("REWRITE action without valid rewrite_triplet dict, defaulting to REJECT")
                    action = "REJECT"
                    rewrite_triplet = None
                else:
                    # Ensure rewrite_triplet has required fields, fill defaults from original if missing
                    rewrite_triplet.setdefault("source", original_triplet.get("source"))
                    rewrite_triplet.setdefault("relation", original_triplet.get("relation"))
                    rewrite_triplet.setdefault("target", original_triplet.get("target"))
                    rewrite_triplet.setdefault("context", original_triplet.get("context", ""))
                    rewrite_triplet.setdefault("quantitative_value", original_triplet.get("quantitative_value"))
                    rewrite_triplet.setdefault("intensity", original_triplet.get("intensity", "UNKNOWN"))
                    rewrite_triplet.setdefault("frequency", original_triplet.get("frequency", "UNKNOWN"))
                    rewrite_triplet.setdefault("evidence_level", original_triplet.get("evidence_level", "UNKNOWN"))
                    # CRITICAL: Always copy original_quote from original triplet
                    rewrite_triplet.setdefault("original_quote", original_triplet.get("original_quote", ""))
            else:
                rewrite_triplet = None
            
            # Parse add_triplets (new field name, was "derived")
            add_triplets = evaluation.get("add_triplets") or evaluation.get("derived")  # Backward compat
            if add_triplets is None or not isinstance(add_triplets, list):
                # add_triplets must ALWAYS be a list (can be empty)
                add_triplets = []
            else:
                # Validate and fill defaults for each triplet in add_triplets
                validated_triplets = []
                for at in add_triplets:
                    if not isinstance(at, dict):
                        logger.warning("Invalid add_triplet (not dict), skipping")
                        continue
                    # Fill defaults
                    at.setdefault("context", "")
                    at.setdefault("quantitative_value", None)
                    at.setdefault("intensity", "UNKNOWN")
                    at.setdefault("frequency", "UNKNOWN")
                    at.setdefault("evidence_level", "UNKNOWN")
                    # CRITICAL: Copy original_quote from original triplet
                    at.setdefault("original_quote", original_triplet.get("original_quote", ""))
                    
                    # Normalize strings for later dedup (basic normalization here)
                    for key in ["source", "relation", "target", "context"]:
                        if key in at and at[key]:
                            at[key] = str(at[key]).strip()
                    
                    validated_triplets.append(at)
                add_triplets = validated_triplets
            
            return {
                "score": score,
                "action": action,
                "rewrite_triplet": rewrite_triplet,
                "add_triplets": add_triplets,
                "reason": reason,
            }
        else:
            # Legacy format: {"score": float, "reason": str}
            # Treat as ACCEPT action
            return {
                "score": score,
                "action": "ACCEPT",
                "rewrite_triplet": None,
                "add_triplets": [],
                "reason": reason,
            }
    
    except json.JSONDecodeError as e:
        logger.warning(f"Failed to parse critic response as JSON: {e}")
        return {
            "score": 0.0,
            "action": "REJECT",
            "rewrite_triplet": None,
            "add_triplets": [],
            "reason": "invalid critic output (JSON parse error)",
        }
    except Exception as e:
        logger.warning(f"Unexpected error parsing critic response: {e}")
        return {
            "score": 0.0,
            "action": "REJECT",
            "rewrite_triplet": None,
            "add_triplets": [],
            "reason": f"invalid critic output ({str(e)})",
        }


def _apply_critic_decision(
    original_triplet: dict,
    critic_response: dict,
    threshold: float,
) -> tuple[str, dict, list]:
    """
    Apply critic decision to determine final triplet and destination.
    
    Args:
        original_triplet: Original extracted triplet dict
        critic_response: Parsed critic response with action/rewrite_triplet/add_triplets/score/reason
        threshold: Confidence threshold (e.g., 0.7)
    
    Returns:
        Tuple of (destination, final_triplet, add_triplets) where:
        - destination: "extracted" or "quarantine"
        - final_triplet: The triplet dict to use (original or rewritten)
        - add_triplets: List of additional triplets to add (from multi-hop inference)
    
    Policy (action is PRIMARY routing decision, threshold is safety gate):
        - ACCEPT action -> use original triplet, apply threshold
        - REWRITE action -> use rewrite_triplet, apply threshold (safety gate for low-confidence rewrites)
        - REJECT action -> always quarantine (no threshold check)
        - add_triplets are returned regardless of action (can add facts even if original goes to quarantine)
        - Threshold: score >= threshold -> "extracted", else -> "quarantine"
    
    This function implements the action-based routing with threshold as a safety gate.
    REJECT is terminal (always quarantine). ACCEPT/REWRITE respect threshold for precision control.
    """
    action = critic_response.get("action", "REJECT")
    score = critic_response.get("score", 0.0)
    reason = critic_response.get("reason", "No reason provided")
    add_triplets = critic_response.get("add_triplets", [])
    
    # Determine which triplet to use based on action
    if action == "REJECT":
        # REJECT always goes to quarantine regardless of score
        final_triplet = original_triplet.copy()
        final_triplet["confidence_score"] = score
        final_triplet["reason"] = reason
        return ("quarantine", final_triplet, add_triplets)
    
    elif action == "REWRITE":
        # Use rewritten triplet
        rewrite_triplet = critic_response.get("rewrite_triplet")
        if rewrite_triplet is None:
            # Fallback if rewrite missing (should not happen after _parse_critic_response)
            logger.warning("REWRITE action without rewrite_triplet dict, falling back to quarantine")
            final_triplet = original_triplet.copy()
            final_triplet["confidence_score"] = 0.0
            final_triplet["reason"] = "REWRITE action failed (missing rewrite_triplet)"
            return ("quarantine", final_triplet, add_triplets)
        
        # Use rewritten triplet
        final_triplet = rewrite_triplet.copy()
        final_triplet["confidence_score"] = score
        final_triplet["reason"] = reason
        
        # Apply threshold (safety gate)
        if score >= threshold:
            return ("extracted", final_triplet, add_triplets)
        else:
            return ("quarantine", final_triplet, add_triplets)
    
    else:  # ACCEPT or any other action defaults to ACCEPT
        # Use original triplet
        final_triplet = original_triplet.copy()
        final_triplet["confidence_score"] = score
        final_triplet["reason"] = reason
        
        # Apply threshold
        if score >= threshold:
            return ("extracted", final_triplet, add_triplets)
        else:
            return ("quarantine", final_triplet, add_triplets)


def critic_node(state):
    """
    Evaluates confidence of triples and applies multi-hop canonicalization.
    
    Uses case_context_facts (all extractor outputs for this case) to enable
    strict multi-hop inference when EXACTLY ONE substrate matches.
    """
    facts = state.get("standardized_facts", [])
    text = state.get("text")
    settings = get_settings()
    
    # We use a strict model for critique, e.g., GPT-4o or the active one
    _temp = float(os.environ.get("PHARMAREC_LLM_TEMPERATURE", "0"))
    llm = LLMFactory.get_llm(provider=settings.CRITIC_LLM, temperature=_temp)
    
    scored_facts = []
    quarantine = []

    # Handle both Pydantic models and dicts (after canonicalization, facts are dicts)
    raw_facts = []
    for fact in facts:
        if hasattr(fact, "model_dump"):
            raw_facts.append(fact.model_dump(mode="json"))
        elif isinstance(fact, dict):
            raw_facts.append(fact)
        else:
            raw_facts.append(dict(fact))
    
    allowed_relations = ", ".join([r.value for r in RelationType])
    
    # Build case_context_facts from raw_facts (all extractor outputs for this case, before critic)
    case_context_facts_str = ""
    if raw_facts:
        case_context_facts_str = "\n\nCase Context Facts (from extractor for this case):\n"
        for cf in raw_facts:
            cf_src = cf.get("source", "")
            cf_rel = cf.get("relation", "")
            # Handle RelationType enum
            if hasattr(cf_rel, "value"):
                cf_rel = cf_rel.value
            cf_tgt = cf.get("target", "")
            cf_ctx = cf.get("context", "")
            case_context_facts_str += f"  - {cf_src} -[{cf_rel}]-> {cf_tgt}"
            if cf_ctx:
                case_context_facts_str += f" (context: {cf_ctx})"
            case_context_facts_str += "\n"


    for fact in facts:
        # Handle both Pydantic models and dicts
        if hasattr(fact, "relation"):
            # Pydantic model
            rel = fact.relation.value if hasattr(fact.relation, "value") else str(fact.relation)
            triplet_str = f"{fact.source} -[{rel}]-> {fact.target}"
            original_quote = fact.original_quote
        else:
            # Dict (after canonicalization)
            rel_val = fact.get("relation", "")
            if hasattr(rel_val, "value"):
                rel = rel_val.value
            else:
                rel = str(rel_val or "")
            triplet_str = f"{fact.get('source', '')} -[{rel}]-> {fact.get('target', '')}"
            original_quote = fact.get("original_quote", "")
        ## TODO remove this prompt
        # prompt = (
        #     "You are a strict clinical safety critic. "
        #     "Score only the evidence in context. "
        #     f"Allowed relations: {allowed_relations}. "
        #     "If unsure, be conservative.\n"
        #     f"Triplet: {triplet_str}\n"
        #     f"Context: {fact.original_quote}\n"
        #     "Return JSON: {\"score\": 0.0-1.0, \"reason\": \"brief rationale\"}"
        # )
        # prompt = (
        #     "You are a strict clinical safety critic for a medical ontology extraction system.\n"
        #     "Your job is to (1) score whether the GIVEN triplet is CANONICAL for the quote, and (2) when possible, REWRITE it into the best canonical triplet supported by the quote.\n"
        #     "Focus ONLY on evidence in the provided quote (no external medical knowledge).\n"
        #     f"Allowed relations: {allowed_relations}.\n\n"

        #     "OUTPUT CONTRACT (JSON ONLY):\n"
        #     "{"
        #     "\"score\": 0.0-1.0, "
        #     "\"reason\": \"brief rationale\", "
        #     "\"action\": \"KEEP|REWRITE|DROP\", "
        #     "\"rewrite\": {\"source\": str, \"relation\": str, \"target\": str, \"context\": str, \"quantitative_value\": str|null} | null"
        #     "}\n\n"

        #     "GENERAL PRINCIPLES:\n"
        #     "- Penalize wrong relation choice more than minor wording differences.\n"
        #     "- If you can deterministically rewrite to a canonical relation using ONLY quote text, prefer REWRITE over DROP.\n"
        #     "- If key constraint (numeric threshold / named condition) is missing or altered, use DROP or low score.\n\n"

        #     "CANONICAL ONTOLOGY RULES (highest priority):\n"

        #     "RULE A: Start/initiation restriction + constraint => MUST be CONTRAINDICATED_WITH\n"
        #     "Detect start/initiation restriction if the quote contains explicit initiation language:\n"
        #     "  - initiation, initiate, do not initiate, should not be initiated,\n"
        #     "  - not recommended to initiate, initiation is not recommended,\n"
        #     "  - do not start [drug], should not start [drug]\n"
        #     "OR initiation is IMPLICIT ONLY WHEN a restriction phrase is directly attached to a measurable cutoff/constraint:\n"
        #     "  - not recommended / avoid / do not use / should not be used + (numeric cutoff OR named condition)\n\n"

        #     "Detect constraint/threshold if the quote contains ANY of:\n"
        #     "  - comparator: <, >, ≤, ≥, less than, greater than, below, above\n"
        #     "  - numeric value + parameter/unit (e.g., eGFR/CrCl + mL/min, 1.73 m2, mmol/L, mg, QTc, etc.)\n"
        #     "  - explicit named clinical condition (e.g., severe hepatic impairment, pregnancy)\n\n"

        #     "If RULE A matches:\n"
        #     "  - Canonical relation is CONTRAINDICATED_WITH.\n"
        #     "  - If the given triplet is not CONTRAINDICATED_WITH: action=REWRITE (if you can copy the same constraint from quote).\n"
        #     "  - rewrite.target MUST be the constraint phrase from the quote (preserve comparator/value/unit/parameter).\n"
        #     "  - rewrite.context MUST be 'initiation' ONLY if the quote explicitly refers to starting/initiating.\n"
        #     "  - rewrite.quantitative_value MUST be the verbatim numeric fragment if present.\n"
        #     "Scoring under RULE A:\n"
        #     "  - If triplet is canonical and constraint preserved => score in [0.85, 1.00], action=KEEP\n"
        #     "  - If triplet is non-canonical but rewrite is possible => score in [0.40, 0.70], action=REWRITE\n"
        #     "  - If constraint is missing/altered and cannot be recovered => score <= 0.30, action=DROP\n\n"

        #     "RULE B: NOT_INDICATED_FOR is ONLY for general indication exclusions\n"
        #     "If the quote is about indication/population in general AND not tied to initiation/start AND not tied to thresholds:\n"
        #     "  - NOT_INDICATED_FOR can be canonical.\n"
        #     "If threshold/cutoff/condition restriction exists:\n"
        #     "  - NOT_INDICATED_FOR is non-canonical (prefer RULE A/C).\n\n"

        #     "RULE C: Numeric/constraint fidelity (hard)\n"
        #     "If the quote contains an explicit numeric threshold or named constraint, the triplet MUST preserve it.\n"
        #     "Non-fidelity: missing comparator, changed value/unit, changed parameter (eGFR vs CrCl), or vague target when quote is specific.\n"
        #     "If non-fidelity occurs and you cannot reconstruct from quote => action=DROP, score <= 0.30.\n\n"

        #     "RULE D: Mechanism specificity (universal)\n"
        #     "If the quote contains explicit mechanism triggers (inhibits/inhibitor/metabolized by/substrate/increases exposure/levels),\n"
        #     "generic INTERACTS_WITH is non-canonical.\n"
        #     "If mechanism is explicit and the triplet uses the specific mechanistic RelationType aligned with the trigger => KEEP with score >= 0.80.\n"
        #     "If mechanism is explicit and triplet uses INTERACTS_WITH => REWRITE to the specific mechanism if quote supports it; else DROP.\n\n"

        #     "REWRITE GUIDELINES (when action=REWRITE):\n"
        #     "- rewrite.source: keep the same drug/substance if present in the triplet; do NOT invent new entities.\n"
        #     "- rewrite.target: copy the constraint/condition/mechanism target directly from quote when possible.\n"
        #     "- rewrite.quantitative_value: copy verbatim numeric fragment from quote if present; else null.\n"
        #     "- rewrite must be fully supported by the quote text.\n\n"

        #     f"Triplet: {triplet_str}\n"
        #     f"Quote: {fact.original_quote}\n\n"
        #     "Return JSON ONLY following the OUTPUT CONTRACT."
        # )

        # Use centralized critic prompt from prompts module
        critic_prompt = CRITIC_SYSTEM_PROMPT.format(
            allowed_relations=allowed_relations,
            triplet_str=triplet_str,
            original_quote=original_quote,
            case_context_facts=case_context_facts_str  # Pass case context for multi-hop
        )


        
        try:
            # Call critic LLM
            with pipeline_role_context("critic"):
                response = llm.invoke([HumanMessage(content=critic_prompt)])
            
            # Parse critic response (supports both new REWRITE format and legacy format)
            raw_content = clean_json_output(getattr(response, "content", str(response)))
            
            # Handle both Pydantic models and dicts
            if hasattr(fact, "model_dump"):
                fact_dict = fact.model_dump(mode="json")
            elif isinstance(fact, dict):
                fact_dict = fact
            else:
                fact_dict = dict(fact)
            
            critic_response = _parse_critic_response(raw_content, fact_dict)
            
            # Apply critic decision to determine final triplet and destination
            destination, final_triplet, add_triplets = _apply_critic_decision(
                original_triplet=fact_dict,
                critic_response=critic_response,
                threshold=settings.CRITIC_THRESHOLD,
            )
            
            # Route original triplet to appropriate list based on destination
            if destination == "extracted":
                scored_facts.append(final_triplet)
            else:  # quarantine
                quarantine.append(final_triplet)
            
            # Process add_triplets with deduplication and normalization
            if add_triplets:
                # Helper function for deduplication with normalization
                def normalize_string(s):
                    """Normalize string for dedup: strip, collapse whitespace, remove trailing dots."""
                    if not s:
                        return ""
                    s = str(s).strip()
                    s = re.sub(r'\s+', ' ', s)  # Collapse whitespace
                    s = s.rstrip('.')  # Remove trailing dots
                    return s
                
                def dedup_key(triplet):
                    """Generate dedup key from triplet."""
                    return (
                        normalize_string(triplet.get("source", "")),
                        normalize_string(triplet.get("relation", "")),
                        normalize_string(triplet.get("target", "")),
                        normalize_string(triplet.get("context", "")),
                        normalize_string(triplet.get("quantitative_value") or "")
                    )
                
                # Track seen keys from scored_facts
                seen_keys = {dedup_key(f) for f in scored_facts}
                
                # Add add_triplets with dedup
                for at in add_triplets:
                    key = dedup_key(at)
                    if key not in seen_keys:
                        at["added_by_critic"] = True  # Mark as added by critic
                        at.setdefault("confidence_score", critic_response.get("score", 0.7))
                        at.setdefault("reason", f"Added via multi-hop reasoning: {critic_response.get('reason', '')}")
                        scored_facts.append(at)
                        seen_keys.add(key)
                
        except Exception as e:
            # Fallback if LLM call fails
            logger.warning(f"Critic LLM call failed for fact: {e}")
            
            # Handle both Pydantic models and dicts
            if hasattr(fact, "model_dump"):
                fact_dict = fact.model_dump(mode="json")
            elif isinstance(fact, dict):
                fact_dict = fact.copy()
            else:
                fact_dict = dict(fact)
                
            fact_dict["confidence_score"] = 0.0
            fact_dict["reason"] = f"Critic call failed: {str(e)}"
            quarantine.append(fact_dict)
    
    # Apply threshold canonicalization to all scored and quarantined facts
    # Apply threshold and pathogen canonicalization to all scored and quarantined facts
    scored_facts = [canonicalize_pathogen_target(canonicalize_threshold_fact(f)) for f in scored_facts]
    quarantine = [canonicalize_pathogen_target(canonicalize_threshold_fact(f)) for f in quarantine]
            
    return {"raw_facts": raw_facts, "valid_facts": scored_facts, "quarantine_facts": quarantine}

