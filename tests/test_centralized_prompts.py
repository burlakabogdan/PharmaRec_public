"""
Test script to verify that run_exp_direct_llm.py uses centralized prompts correctly.

This test ensures that run_exp_direct_llm.py imports and uses EXTRACTION_SYSTEM_PROMPT
from src.agents.prompts instead of defining its own prompt.
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


def test_direct_llm_imports_centralized_prompt():
    """Test that run_exp_direct_llm.py imports EXTRACTION_SYSTEM_PROMPT."""
    print("=" * 70)
    print("TEST: run_exp_direct_llm.py uses centralized prompts")
    print("=" * 70)
    
    script_path = project_root / "src" / "evaluation" / "run_exp_direct_llm.py"
    
    with open(script_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    success = True
    
    # Check 1: Imports EXTRACTION_SYSTEM_PROMPT
    if "from src.agents.prompts import EXTRACTION_SYSTEM_PROMPT" in content:
        print("✓ Imports EXTRACTION_SYSTEM_PROMPT from centralized module")
    else:
        print("✗ Does not import EXTRACTION_SYSTEM_PROMPT")
        success = False
    
    # Check 2: Uses EXTRACTION_SYSTEM_PROMPT (not defining own prompt)
    if "EXTRACTION_SYSTEM_PROMPT" in content:
        print("✓ Uses EXTRACTION_SYSTEM_PROMPT variable")
    else:
        print("✗ Does not use EXTRACTION_SYSTEM_PROMPT")
        success = False
    
    # Check 3: Does NOT contain the old baseline prompt text
    # Check for unique string from old prompt
    old_prompt_markers = [
        "You are an expert medical data scientist",
        "Cross-Lingual Extraction",
        "Treatment Relations:**",
    ]
    
    old_prompt_found = False
    for marker in old_prompt_markers:
        if marker in content:
            old_prompt_found = True
            print(f"✗ Still contains old prompt text: '{marker[:50]}...'")
            success = False
    
    if not old_prompt_found:
        print("✓ Old baseline-specific prompt has been removed")
    
    # Check 4: build_extraction_prompt function exists
    if "def build_extraction_prompt" in content:
        print("✓ Defines build_extraction_prompt function (similar to nodes.py)")
    else:
        print("✗ Missing build_extraction_prompt function")
        success = False
    
    # Check 5: Uses RelationType for allowed_relations
    if "from src.core.ontology import RelationType" in content:
        print("✓ Imports RelationType from ontology")
    else:
        print("✗ Does not import RelationType")
        success = False
    
    return success


def test_nodes_uses_centralized_prompt():
    """Test that nodes.py also uses centralized prompts."""
    print("\n" + "=" * 70)
    print("TEST: nodes.py uses centralized prompts")
    print("=" * 70)
    
    nodes_path = project_root / "src" / "agents" / "nodes.py"
    
    with open(nodes_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    success = True
    
    if "from src.agents.prompts import EXTRACTION_SYSTEM_PROMPT, CRITIC_SYSTEM_PROMPT" in content:
        print("✓ Imports both EXTRACTION_SYSTEM_PROMPT and CRITIC_SYSTEM_PROMPT")
    else:
        print("✗ Does not import from centralized prompts module")
        success = False
    
    if "CRITIC_SYSTEM_PROMPT.format(" in content:
        print("✓ Uses CRITIC_SYSTEM_PROMPT.format() for critic node")
    else:
        print("✗ Does not use CRITIC_SYSTEM_PROMPT correctly")
        success = False
    
    return success


def test_no_duplicate_prompts():
    """Test that prompts are only defined in src/agents/prompts.py."""
    print("\n" + "=" * 70)
    print("TEST: No duplicate prompt definitions")
    print("=" * 70)
    
    # Search for large prompt definitions (multi-line strings with medical content)
    files_to_check = [
        project_root / "src" / "agents" / "nodes.py",
        project_root / "src" / "evaluation" / "run_exp_direct_llm.py",
        project_root / "src" / "evaluation" / "run_exp_agent.py",
    ]
    
    success = True
    prompt_indicators = [
        'template="""You are an expert',
        'PROMPT = """You are an expert',
        'system_prompt = """You are',
    ]
    
    for file_path in files_to_check:
        if not file_path.exists():
            continue
            
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        found_prompt_def = False
        for indicator in prompt_indicators:
            if indicator in content:
                found_prompt_def = True
                print(f"✗ {file_path.name} contains prompt definition: '{indicator}'")
                success = False
        
        if not found_prompt_def:
            print(f"✓ {file_path.name} does not define its own prompts")
    
    return success


def main():
    """Run all tests."""
    print("\n" + "=" * 70)
    print("CENTRALIZED PROMPTS INTEGRATION TEST")
    print("=" * 70)
    print("\nVerifying that all scripts use prompts from src/agents/prompts.py")
    
    results = []
    
    # Run all tests
    results.append(("run_exp_direct_llm.py integration", test_direct_llm_imports_centralized_prompt()))
    results.append(("nodes.py integration", test_nodes_uses_centralized_prompt()))
    results.append(("No duplicate prompts", test_no_duplicate_prompts()))
    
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
        print("\n✓ Prompts are centralized in src/agents/prompts.py")
        print("✓ No duplicate prompt definitions found")
        print("=" * 70)
        return 0
    else:
        print("✗ SOME TESTS FAILED")
        print("=" * 70)
        return 1


if __name__ == "__main__":
    exit(main())
