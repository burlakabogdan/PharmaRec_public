"""
Script to check LiteLLM pricing data for models.
"""
import litellm

models_to_check = [
    "claude-opus-4-5-20251101",
    "anthropic/claude-opus-4-5-20251101",
    "gpt-4o-mini-2024-07-18",
    "gpt-5-mini-2025-08-07",
    "claude-3-5-sonnet-20241022",
]

print("=" * 60)
print("LiteLLM Pricing Check")
print("=" * 60)

# Get the full cost map
cost_map = litellm.model_cost

for model in models_to_check:
    print(f"\n--- {model} ---")
    if model in cost_map:
        info = cost_map[model]
        print(f"  input_cost_per_token: {info.get('input_cost_per_token')}")
        print(f"  output_cost_per_token: {info.get('output_cost_per_token')}")
        
        # Calculate per 1M tokens
        input_per_m = info.get('input_cost_per_token', 0) * 1_000_000
        output_per_m = info.get('output_cost_per_token', 0) * 1_000_000
        print(f"  -> Per 1M tokens: ${input_per_m:.2f} input, ${output_per_m:.2f} output")
    else:
        print(f"  NOT FOUND in cost_map!")
        # Try to find similar
        similar = [k for k in cost_map.keys() if "opus" in k.lower() or "claude-4" in k.lower()]
        if similar:
            print(f"  Similar models: {similar[:5]}")

# Test actual cost calculation
print("\n" + "=" * 60)
print("Test Cost Calculation")
print("=" * 60)

# Simulate the data from results
test_cases = [
    {"model": "claude-opus-4-5-20251101", "input_tokens": 6028, "output_tokens": 271},
    {"model": "gpt-4o-mini-2024-07-18", "input_tokens": 2950, "output_tokens": 76},
]

for tc in test_cases:
    model = tc["model"]
    input_tok = tc["input_tokens"]
    output_tok = tc["output_tokens"]
    
    print(f"\n{model}: {input_tok} in, {output_tok} out")
    
    try:
        # Method 1: Using cost_per_token
        if model in cost_map:
            info = cost_map[model]
            in_cost = input_tok * info.get('input_cost_per_token', 0)
            out_cost = output_tok * info.get('output_cost_per_token', 0)
            total = in_cost + out_cost
            print(f"  Manual calc: ${total:.6f}")
    except Exception as e:
        print(f"  Error: {e}")
