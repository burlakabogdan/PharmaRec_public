"""
Test script to verify that prompts can be imported and used correctly.

This test ensures that:
1. Prompts module can be imported without errors
2. Both EXTRACTION_SYSTEM_PROMPT and CRITIC_SYSTEM_PROMPT are available
3. Prompts have expected content and structure
4. CRITIC_SYSTEM_PROMPT can be formatted with required parameters
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


def test_import_prompts():
    """Test that prompts can be imported successfully."""
    print("=" * 70)
    print("TEST 1: Import prompts module")
    print("=" * 70)
    
    try:
        from src.agents.prompts import EXTRACTION_SYSTEM_PROMPT, CRITIC_SYSTEM_PROMPT
        print("✓ Successfully imported EXTRACTION_SYSTEM_PROMPT")
        print("✓ Successfully imported CRITIC_SYSTEM_PROMPT")
        return True
    except ImportError as e:
        print(f"✗ Import failed: {e}")
        return False


def test_prompt_content():
    """Test that prompts have expected content."""
    print("\n" + "=" * 70)
    print("TEST 2: Verify prompt content")
    print("=" * 70)
    
    from src.agents.prompts import EXTRACTION_SYSTEM_PROMPT, CRITIC_SYSTEM_PROMPT
    
    success = True
    
    # Check EXTRACTION_SYSTEM_PROMPT
    print("\nEXTRACTION_SYSTEM_PROMPT:")
    print(f"  Length: {len(EXTRACTION_SYSTEM_PROMPT)} characters")
    
    required_keywords = [
        "clinical pharmacologist",
        "CRITICAL OUTPUT RULES",
        "FACT RULES",
        "CONTRAINDICATED_WITH",
        "original_quote"
    ]
    
    for keyword in required_keywords:
        if keyword in EXTRACTION_SYSTEM_PROMPT:
            print(f"  ✓ Contains '{keyword}'")
        else:
            print(f"  ✗ Missing '{keyword}'")
            success = False
    
    # Check CRITIC_SYSTEM_PROMPT
    print("\nCRITIC_SYSTEM_PROMPT:")
    print(f"  Length: {len(CRITIC_SYSTEM_PROMPT)} characters")
    
    required_placeholders = ["{allowed_relations}", "{triplet_str}", "{original_quote}"]
    for placeholder in required_placeholders:
        if placeholder in CRITIC_SYSTEM_PROMPT:
            print(f"  ✓ Contains placeholder '{placeholder}'")
        else:
            print(f"  ✗ Missing placeholder '{placeholder}'")
            success = False
    
    return success


def test_critic_prompt_formatting():
    """Test that CRITIC_SYSTEM_PROMPT can be formatted correctly."""
    print("\n" + "=" * 70)
    print("TEST 3: Format CRITIC_SYSTEM_PROMPT")
    print("=" * 70)
    
    from src.agents.prompts import CRITIC_SYSTEM_PROMPT
    
    try:
        # Test formatting with sample data
        formatted = CRITIC_SYSTEM_PROMPT.format(
            allowed_relations="TREATS, CAUSES, CONTRAINDICATED_WITH",
            triplet_str="Aspirin -[TREATS]-> Headache",
            original_quote="Aspirin is effective for treating headache."
        )
        
        print("✓ Successfully formatted CRITIC_SYSTEM_PROMPT")
        print(f"  Formatted length: {len(formatted)} characters")
        
        # Verify placeholders are replaced
        if "{allowed_relations}" not in formatted:
            print("  ✓ Placeholder {allowed_relations} was replaced")
        else:
            print("  ✗ Placeholder {allowed_relations} still present")
            return False
            
        if "Aspirin -[TREATS]-> Headache" in formatted:
            print("  ✓ Triplet inserted correctly")
        else:
            print("  ✗ Triplet not found in formatted prompt")
            return False
        
        return True
        
    except Exception as e:
        print(f"✗ Formatting failed: {e}")
        return False


def test_usage_in_nodes():
    """Test that prompts are used correctly in nodes.py."""
    print("\n" + "=" * 70)
    print("TEST 4: Verify usage in nodes.py")
    print("=" * 70)
    
    try:
        from src.agents.nodes import extractor_node, critic_node
        print("✓ Successfully imported extractor_node")
        print("✓ Successfully imported critic_node")
        
        # Check that the import is in the file
        nodes_file = project_root / "src" / "agents" / "nodes.py"
        with open(nodes_file, 'r', encoding='utf-8') as f:
            content = f.read()
        
        if "from src.agents.prompts import EXTRACTION_SYSTEM_PROMPT, CRITIC_SYSTEM_PROMPT" in content:
            print("✓ nodes.py imports prompts from centralized module")
        else:
            print("✗ nodes.py does not import from prompts module")
            return False
        
        if "CRITIC_SYSTEM_PROMPT.format(" in content:
            print("✓ nodes.py uses CRITIC_SYSTEM_PROMPT.format()")
        else:
            print("✗ nodes.py does not use CRITIC_SYSTEM_PROMPT correctly")
            return False
        
        return True
        
    except Exception as e:
        print(f"✗ Test failed: {e}")
        return False


def main():
    """Run all tests."""
    print("\n" + "=" * 70)
    print("TESTING PROMPTS MODULE")
    print("=" * 70)
    
    results = []
    
    # Run all tests
    results.append(("Import prompts", test_import_prompts()))
    results.append(("Prompt content", test_prompt_content()))
    results.append(("Critic formatting", test_critic_prompt_formatting()))
    results.append(("Usage in nodes", test_usage_in_nodes()))
    
    # Summary
    print("\n" + "=" * 70)
    print("TEST SUMMARY")
    print("=" * 70)
    
    for test_name, passed in results:
        status = "✓ PASSED" if passed else "✗ FAILED"
        print(f"{test_name:.<50} {status}")
    
    all_passed = all(result[1] for result in results)
    
    print("\n" + "=" * 70)
    if all_passed:
        print("✓ ALL TESTS PASSED")
        print("=" * 70)
        return 0
    else:
        print("✗ SOME TESTS FAILED")
        print("=" * 70)
        return 1


if __name__ == "__main__":
    exit(main())
