
import os
import sys

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.core.llm_factory import LLMFactory, get_cost_tracker, reset_cost_tracker
from langchain_core.messages import HumanMessage
import litellm

def test_cost_tracking():
    print("--- Starting Cost Tracking Test ---")
    print(f"LiteLLM drop_params setting: {getattr(litellm, 'drop_params', 'Not Set')}")
    
    # 1. Reset tracker
    reset_cost_tracker()
    tracker = get_cost_tracker()
    print(f"Initial cost: ${tracker.total_cost}")
    
    # 2. Get LLM (OpenAI)
    try:
        print("\nInitializing OpenAI LLM...")
        llm = LLMFactory.get_llm("openai")
        print(f"Model: {getattr(llm, 'model', 'unknown')}")
        
        print("Sending request: 'Say hello (max 5 words)'...")
        response = llm.invoke([HumanMessage(content="Say hello (max 5 words)")])
        print(f"Response: {response.content}")
        
        # Check if usage is in metadata
        meta = response.response_metadata
        print(f"Token Usage: {meta.get('token_usage') or meta.get('usage')}")
        
    except Exception as e:
        print(f"Error calling LLM: {e}")

    # 3. Check tracker
    print("\n--- Checking Cost Tracker ---")
    summary = tracker.get_summary()
    print(f"Total Cost: ${summary['total_cost_usd']:.6f}")
    print(f"Total Calls: {summary['total_calls']}")
    
    if summary['total_calls'] > 0:
        print("\n[SUCCESS] Cost tracking detected calls!")
        if summary['total_cost_usd'] > 0:
            print("[SUCCESS] Cost calculation worked!")
        else:
            print("[WARNING] Cost is 0.0 (likely missing pricing for model)")
    else:
        print("\n[FAIL] No calls detected by cost tracker.")

if __name__ == "__main__":
    test_cost_tracking()
