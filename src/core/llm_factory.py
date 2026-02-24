"""
LLM Factory with LiteLLM integration for unified provider access and cost tracking.
"""
import os
import logging
import contextvars
from dataclasses import dataclass, field
from contextlib import contextmanager
from typing import Optional, Dict, Any, List
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_litellm import ChatLiteLLM
import litellm
from src.core.config import get_settings


logger = logging.getLogger(__name__)


# Disable LiteLLM telemetry for faster startup
litellm.telemetry = False
# Drop unsupported params (fixes issues with gpt-5/o1 models)
litellm.drop_params = True


_pipeline_role_var: contextvars.ContextVar[str] = contextvars.ContextVar("pipeline_role", default="unknown")


@contextmanager
def pipeline_role_context(role: str):
    token = _pipeline_role_var.set(role)
    try:
        yield
    finally:
        _pipeline_role_var.reset(token)


def _get_pipeline_role() -> str:
    return _pipeline_role_var.get()

def custom_cost_callback(kwargs, completion_response, start_time, end_time):
    """
    Custom callback for LiteLLM to track costs automatically.
    """
    try:
        # Extract model and cost info
        model = kwargs.get("model", "unknown")
        pipeline_role = _get_pipeline_role()
        
        response_cost = 0.0
        input_tokens = 0
        output_tokens = 0
        
        # LiteLLM attaches these usually
        if hasattr(completion_response, "usage"):
            usage = completion_response.usage
            if isinstance(usage, dict):
                input_tokens = int(usage.get("prompt_tokens", usage.get("input_tokens", 0)) or 0)
                output_tokens = int(usage.get("completion_tokens", usage.get("output_tokens", 0)) or 0)
            else:
                input_tokens = int(getattr(usage, "prompt_tokens", getattr(usage, "input_tokens", 0)) or 0)
                output_tokens = int(getattr(usage, "completion_tokens", getattr(usage, "output_tokens", 0)) or 0)
        
        # Try to use LiteLLM's internal cost calculation
        pricing_method = "litellm"
        try:
            # Pass custom_llm_provider so LiteLLM can resolve pricing for
            # providers like groq where the model name alone is ambiguous.
            custom_provider = kwargs.get("custom_llm_provider") or ""
            if custom_provider:
                qualified_model = f"{custom_provider}/{model}"
            else:
                qualified_model = model
            response_cost = litellm.completion_cost(
                completion_response=completion_response,
                model=qualified_model,
            )
        except Exception as e:
            pricing_method = "none"
            response_cost = 0.0
            logger.warning("[WARN] LiteLLM pricing unavailable for model %s; cost set to 0.0 (%s)", model, e)

        cost_tracker.add_call(
            provider=kwargs.get("custom_llm_provider", "openai"), 
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost=response_cost,
            pricing_method=pricing_method,
            pipeline_role=pipeline_role,
        )
            
    except Exception as e:
        logger.warning("Cost tracking callback error: %s", e)

# Register the callback
litellm.success_callback = [custom_cost_callback]


@dataclass
class CostTracker:
    """Thread-safe cost tracking for LLM API calls."""
    
    total_cost: float = 0.0
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    calls: List[Dict[str, Any]] = field(default_factory=list)
    
    def add_call(
        self,
        provider: str,
        model: str,
        input_tokens: int,
        output_tokens: int,
        cost: float,
        pricing_method: str = "litellm",
        pipeline_role: str = "unknown",
    ) -> None:
        """Record a single API call."""
        self.total_cost += cost
        self.total_input_tokens += input_tokens
        self.total_output_tokens += output_tokens
        self.calls.append({
            "provider": provider,
            "model": model,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cost": cost,
            "pricing_method": pricing_method,
            "pipeline_role": pipeline_role,
        })
    
    def get_summary(self) -> Dict[str, Any]:
        """Get summary of all tracked costs."""
        return {
            "total_cost_usd": round(self.total_cost, 6),
            "total_input_tokens": self.total_input_tokens,
            "total_output_tokens": self.total_output_tokens,
            "total_calls": len(self.calls),
            "calls": self.calls,
        }
    
    def get_cost_by_provider(self) -> Dict[str, float]:
        """Get cost breakdown by provider."""
        costs: Dict[str, float] = {}
        for call in self.calls:
            provider = call["provider"]
            costs[provider] = costs.get(provider, 0.0) + call["cost"]
        return {k: round(v, 6) for k, v in costs.items()}
    
    def reset(self) -> None:
        """Reset all tracking data."""
        self.total_cost = 0.0
        self.total_input_tokens = 0
        self.total_output_tokens = 0
        self.calls.clear()


# Global cost tracker instance
cost_tracker = CostTracker()


def _get_litellm_model_name(provider: str, model_name: Optional[str] = None) -> str:
    """Convert provider + model to LiteLLM model format."""
    settings = get_settings()
    
    model_mapping = {
        "openai": model_name or settings.MODEL_OPENAI,
        "openai_reasoner": model_name or settings.MODEL_OPENAI_REASONER,
        "anthropic": model_name or settings.MODEL_ANTHROPIC,
        "google": model_name or settings.MODEL_GOOGLE,
        "groq": model_name or settings.MODEL_GROQ,
    }
    
    base_model = model_mapping.get(provider)
    if not base_model:
        raise ValueError(f"Unknown provider: {provider}")
    
    # LiteLLM format: provider/model (for non-OpenAI)
    prefix_mapping = {
        "openai": "",           # OpenAI doesn't need prefix
        "openai_reasoner": "",  # Also OpenAI
        "anthropic": "anthropic/",
        "google": "gemini/",    # LiteLLM uses 'gemini/' for Google
        "groq": "groq/",
    }
    
    prefix = prefix_mapping.get(provider, "")
    
    # Universal Fix: Remove 'models/' prefix if present (common user error or internal Google naming)
    if base_model.startswith("models/"):
        base_model = base_model.replace("models/", "")
        
    return f"{prefix}{base_model}"


def _set_api_keys() -> None:
    """Set API keys in environment for LiteLLM."""
    settings = get_settings()
    
    if settings.OPENAI_API_KEY:
        os.environ["OPENAI_API_KEY"] = settings.OPENAI_API_KEY
    if settings.ANTHROPIC_API_KEY:
        os.environ["ANTHROPIC_API_KEY"] = settings.ANTHROPIC_API_KEY
    if settings.GOOGLE_API_KEY:
        os.environ["GEMINI_API_KEY"] = settings.GOOGLE_API_KEY
    if settings.GROQ_API_KEY:
        os.environ["GROQ_API_KEY"] = settings.GROQ_API_KEY


class LLMFactory:
    """Factory for creating LLM instances with unified interface and cost tracking."""
    
    @staticmethod
    def get_llm(
        provider: str,
        model_name: Optional[str] = None,
        temperature: float = 0,
        seed: int = 42
    ) -> BaseChatModel:
        """Get a LangChain-compatible LLM via LiteLLM."""
        _set_api_keys()
        
        settings = get_settings()
        
        # Support "provider:model" syntax
        if ":" in provider:
            parts = provider.split(":", 1)
            provider = parts[0]
            if not model_name:
                model_name = parts[1]
                
        provider = provider.lower().strip()
        
        # Validate API key exists
        key_mapping = {
            "openai": settings.OPENAI_API_KEY,
            "openai_reasoner": settings.OPENAI_API_KEY,
            "anthropic": settings.ANTHROPIC_API_KEY,
            "google": settings.GOOGLE_API_KEY,
            "groq": settings.GROQ_API_KEY,
        }
        
        if not key_mapping.get(provider):
            raise ValueError(f"{provider.upper()}_API_KEY not found in settings")
        
        # Get LiteLLM model name
        litellm_model = _get_litellm_model_name(provider, model_name)
        
        # Special handling for reasoner models (no temperature/seed)
        if provider == "openai_reasoner":
            return ChatLiteLLM(
                model=litellm_model,
                max_retries=3,
            )
        
        # Standard models
        model_kwargs = {"seed": seed} if provider in ["openai", "google", "groq", "anthropic"] else {}
        
        # Disable Safety Filters for Google (Gemini)
        if provider == "google":
            model_kwargs["safety_settings"] = [
                {"category": "HARM_CATEGORY_HARASSMENT", "threshold": "BLOCK_NONE"},
                {"category": "HARM_CATEGORY_HATE_SPEECH", "threshold": "BLOCK_NONE"},
                {"category": "HARM_CATEGORY_SEXUALLY_EXPLICIT", "threshold": "BLOCK_NONE"},
                {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "threshold": "BLOCK_NONE"},
            ]
            # Gemini 3 models require temperature=1.0 to avoid infinite loops
            if model_name and "gemini-3" in model_name:
                temperature = 1.0

        return ChatLiteLLM(
            model=litellm_model,
            temperature=temperature,
            max_retries=3,
            model_kwargs=model_kwargs,
        )


def track_completion_cost(
    response: Any,
    provider: str,
    model: str
) -> float:
    """
    Extract and track cost from a LiteLLM/LangChain response.
    """
    cost = 0.0
    input_tokens = 0
    output_tokens = 0
    
    # Try to get usage from response
    if hasattr(response, 'response_metadata'):
        metadata = response.response_metadata
        if 'token_usage' in metadata:
            usage = metadata['token_usage']
            input_tokens = usage.get('prompt_tokens', 0)
            output_tokens = usage.get('completion_tokens', 0)
        elif 'usage' in metadata:
            usage = metadata['usage']
            input_tokens = usage.get('input_tokens', usage.get('prompt_tokens', 0))
            output_tokens = usage.get('output_tokens', usage.get('completion_tokens', 0))
    
    # Calculate cost using LiteLLM's cost calculator
    try:
        cost = litellm.completion_cost(
            model=model,
            prompt=str(input_tokens),  # LiteLLM can calculate from token counts
            completion=str(output_tokens),
        )
    except Exception:
        cost = 0.0
    
    # Track the cost
    cost_tracker.add_call(provider, model, input_tokens, output_tokens, cost, pipeline_role=_get_pipeline_role())
    
    return cost


def get_cost_tracker() -> CostTracker:
    """Get the global cost tracker instance."""
    return cost_tracker


def reset_cost_tracker() -> None:
    """Reset the global cost tracker."""
    cost_tracker.reset()
