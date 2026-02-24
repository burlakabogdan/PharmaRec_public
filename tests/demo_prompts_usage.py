"""
Demo script showing how to use centralized prompts in other scripts.

This demonstrates two approaches:
1. Using EXTRACTION_SYSTEM_PROMPT directly
2. Using prompts as templates for custom implementations
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.agents.prompts import EXTRACTION_SYSTEM_PROMPT, CRITIC_SYSTEM_PROMPT
from src.core.ontology import RelationType


def demo_extraction_prompt_usage():
    """
    Demo 1: Using EXTRACTION_SYSTEM_PROMPT in a direct LLM call.
    
    This shows how run_exp_direct_llm.py or similar scripts can use
    the centralized extraction prompt instead of defining their own.
    """
    print("=" * 70)
    print("DEMO 1: Using EXTRACTION_SYSTEM_PROMPT")
    print("=" * 70)
    
    # Get allowed relations from ontology
    allowed_relations = ", ".join([r.value for r in RelationType])
    
    # Sample input text (Ukrainian)
    sample_text = "Розувастатин ефективно знижує холестерин."
    
    # Build the complete prompt by adding relations and input text
    # This is similar to how it's done in nodes.py extractor_node
    complete_prompt = (
        f"{EXTRACTION_SYSTEM_PROMPT}\n"
        f"Use ONLY these relations: {allowed_relations}.\n\n"
        f"Text: {sample_text}"
    )
    
    print(f"\n✓ Built extraction prompt")
    print(f"  Prompt length: {len(complete_prompt)} characters")
    print(f"  Input text: {sample_text}")
    print(f"\nFirst 200 chars of prompt:\n{complete_prompt[:200]}...")
    
    return complete_prompt


def demo_critic_prompt_usage():
    """
    Demo 2: Using CRITIC_SYSTEM_PROMPT with formatting.
    
    This shows how the critic node uses the centralized prompt
    with .format() to inject specific triplet data.
    """
    print("\n" + "=" * 70)
    print("DEMO 2: Using CRITIC_SYSTEM_PROMPT with formatting")
    print("=" * 70)
    
    # Get allowed relations
    allowed_relations = ", ".join([r.value for r in RelationType])
    
    # Sample triplet data
    sample_triplet = "Rosuvastatin -[DECREASES]-> Cholesterol"
    sample_quote = "Rosuvastatin effectively reduces cholesterol levels."
    
    # Format the critic prompt (as done in nodes.py critic_node)
    formatted_prompt = CRITIC_SYSTEM_PROMPT.format(
        allowed_relations=allowed_relations,
        triplet_str=sample_triplet,
        original_quote=sample_quote
    )
    
    print(f"\n✓ Formatted critic prompt")
    print(f"  Prompt length: {len(formatted_prompt)} characters")
    print(f"  Triplet: {sample_triplet}")
    print(f"  Quote: {sample_quote}")
    print(f"\nFirst 300 chars of formatted prompt:\n{formatted_prompt[:300]}...")
    
    return formatted_prompt


def demo_custom_extension():
    """
    Demo 3: Using centralized prompts as a base for custom extensions.
    
    This shows how you can build on top of the centralized prompts
    while adding script-specific instructions.
    """
    print("\n" + "=" * 70)
    print("DEMO 3: Extending centralized prompts")
    print("=" * 70)
    
    # You can build on top of the centralized prompt
    custom_addition = """

ADDITIONAL INSTRUCTIONS FOR THIS EXPERIMENT:
- Focus on cardiovascular drug interactions only
- Include original text language tag in metadata
- Use conservative scoring (favor false negatives over false positives)
"""
    
    extended_prompt = EXTRACTION_SYSTEM_PROMPT + custom_addition
    
    print(f"\n✓ Extended extraction prompt with custom instructions")
    print(f"  Base prompt: {len(EXTRACTION_SYSTEM_PROMPT)} chars")
    print(f"  Custom addition: {len(custom_addition)} chars")
    print(f"  Total: {len(extended_prompt)} chars")
    print(f"\nCustom addition:\n{custom_addition}")
    
    return extended_prompt


def main():
    """Run all demos."""
    print("\n" + "=" * 70)
    print("CENTRALIZED PROMPTS USAGE DEMO")
    print("=" * 70)
    print("\nThis demo shows how to use prompts from src/agents/prompts.py")
    print("in different scripts (e.g., run_exp_direct_llm.py, custom experiments)")
    
    # Run demos
    demo_extraction_prompt_usage()
    demo_critic_prompt_usage()
    demo_custom_extension()
    
    # Summary
    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)
    print("\n✓ Prompts are now centralized in src/agents/prompts.py")
    print("✓ Can be imported with: from src.agents.prompts import EXTRACTION_SYSTEM_PROMPT")
    print("✓ Used in src/agents/nodes.py for agent pipeline")
    print("✓ Can be reused in run_exp_direct_llm.py and other scripts")
    print("✓ Can be extended for custom experiments\n")


if __name__ == "__main__":
    main()
