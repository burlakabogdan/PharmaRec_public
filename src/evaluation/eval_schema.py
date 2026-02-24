"""
CSV schema definitions for evaluation results.

Provides unified column definitions and mappings between baseline
and agentic evaluation results.
"""

from typing import Dict, List, Set


class CSVSchemaManager:
    """Manages CSV column ordering and compatibility between experiments."""
    
    # Common columns present in both baseline and agentic results
    COMMON_COLUMNS = [
        "provider",
        "method",
        "case_id",
        "category",
        "expected_facts_count",
        "predicted_facts_count",
        "valid_facts",
        # Main metrics (strict mode)
        "tp_count",
        "fp_count",
        "fn_count",
        "match_mode",
        "graph_precision",
        "graph_recall",
        "graph_f1",
        # Strict mode metrics (explicit)
        "strict_graph_precision",
        "strict_graph_recall",
        "strict_graph_f1",
        "strict_tp_count",
        "strict_fp_count",
        "strict_fn_count",
        "strict_match_mode",
        # Relaxed mode metrics
        "relaxed_1_1_graph_precision",
        "relaxed_1_1_graph_recall",
        "relaxed_1_1_graph_f1",
        "relaxed_1_1_tp_count",
        "relaxed_1_1_fp_count",
        "relaxed_1_1_fn_count",
        "relaxed_1_1_match_mode",
        # Error taxonomy
        "strict_entity_errors",
        "strict_relation_errors",
        "strict_numeric_errors",
        "strict_other_errors",
        "relaxed_entity_errors",
        "relaxed_relation_errors",
        "relaxed_numeric_errors",
        "relaxed_other_errors",
        # Cost and tokens
        "cost_usd",
        "input_tokens",
        "output_tokens",
        "total_tokens",
        "llm_calls",
        "tracked_models",
        # Metadata
        "dataset_sha256",
        "evaluator_version",
    ]
    
    # Baseline-specific columns
    BASELINE_SPECIFIC_COLUMNS = [
        "input_text",
        "predicted_facts_raw_count",
        "dataset_path",
        "evaluator_name",
        "language_normalization_enabled",
        "temperature",
        "seed",
    ]
    
    # Agentic-specific columns
    AGENTIC_SPECIFIC_COLUMNS = [
        "model_used",
        "predicted_facts_raw_count",
        "predicted_facts_final_count",
        "predicted_facts_quarantine_count",
        "quarantine_facts",
        # Raw metrics (before critic)
        "raw_graph_precision",
        "raw_graph_recall",
        "raw_graph_f1",
        "raw_tp",
        "raw_fp",
        "raw_fn",
        # Final metrics (after critic)
        "final_graph_precision",
        "final_graph_recall",
        "final_graph_f1",
        "final_tp",
        "final_fp",
        "final_fn",
        # Relaxed raw metrics
        "raw_relaxed_1_1_graph_precision",
        "raw_relaxed_1_1_graph_recall",
        "raw_relaxed_1_1_graph_f1",
        "raw_relaxed_tp",
        "raw_relaxed_fp",
        "raw_relaxed_fn",
        # Relaxed final metrics
        "final_relaxed_1_1_graph_precision",
        "final_relaxed_1_1_graph_recall",
        "final_relaxed_1_1_graph_f1",
        "final_relaxed_tp",
        "final_relaxed_fp",
        "final_relaxed_fn",
        # Cost breakdown
        "pricing_source",
        # Tokens by role
        "extractor_input_tokens",
        "extractor_output_tokens",
        "extractor_total_tokens",
        "extractor_llm_calls",
        "critic_input_tokens",
        "critic_output_tokens",
        "critic_total_tokens",
        "critic_llm_calls",
        "parser_fix_input_tokens",
        "parser_fix_output_tokens",
        "parser_fix_total_tokens",
        "parser_fix_llm_calls",
        "unknown_input_tokens",
        "unknown_output_tokens",
        "unknown_total_tokens",
        "unknown_llm_calls",
        # Models by role
        "extractor_models",
        "critic_models",
        # Critic configuration
        "critic_model",
        "critic_threshold",
        "graph_config_sha256",
    ]
    
    @classmethod
    def get_baseline_columns(cls) -> List[str]:
        """Get ordered column names for baseline CSV."""
        return cls.COMMON_COLUMNS + cls.BASELINE_SPECIFIC_COLUMNS
    
    @classmethod
    def get_agentic_columns(cls) -> List[str]:
        """Get ordered column names for agentic CSV."""
        return cls.COMMON_COLUMNS + cls.AGENTIC_SPECIFIC_COLUMNS
    
    @classmethod
    def get_common_columns(cls) -> List[str]:
        """Get columns common to both for comparison."""
        return cls.COMMON_COLUMNS.copy()
    
    @classmethod
    def get_column_mapping(cls) -> Dict[str, str]:
        """
        Get mapping from old agentic column names to unified names.
        
        Returns:
            Dictionary mapping old names to new unified names
        """
        return {
            # Map final metrics to main metrics
            "final_tp": "tp_count",
            "final_fp": "fp_count",
            "final_fn": "fn_count",
            "final_graph_precision": "graph_precision",
            "final_graph_recall": "graph_recall",
            "final_graph_f1": "graph_f1",
            "predicted_facts_final_count": "predicted_facts_count",
            # Map final strict to strict
            "final_tp": "strict_tp_count",
            "final_fp": "strict_fp_count",
            "final_fn": "strict_fn_count",
            # Map final relaxed to relaxed
            "final_relaxed_tp": "relaxed_1_1_tp_count",
            "final_relaxed_fp": "relaxed_1_1_fp_count",
            "final_relaxed_fn": "relaxed_1_1_fn_count",
            "final_relaxed_1_1_graph_precision": "relaxed_1_1_graph_precision",
            "final_relaxed_1_1_graph_recall": "relaxed_1_1_graph_recall",
            "final_relaxed_1_1_graph_f1": "relaxed_1_1_graph_f1",
        }


def get_baseline_csv_columns() -> List[str]:
    """
    Get complete ordered list of CSV columns for baseline results.
    
    Returns:
        List of column names in the correct order
    """
    return [
        "provider",
        "method",
        "case_id",
        "category",
        "input_text",
        "expected_facts_count",
        "predicted_facts_count",
        "predicted_facts_raw_count",
        "valid_facts",
        "tp_count",
        "fp_count",
        "fn_count",
        "match_mode",
        "graph_precision",
        "graph_recall",
        "graph_f1",
        "strict_graph_precision",
        "strict_graph_recall",
        "strict_graph_f1",
        "strict_tp_count",
        "strict_fp_count",
        "strict_fn_count",
        "strict_match_mode",
        "relaxed_1_1_graph_precision",
        "relaxed_1_1_graph_recall",
        "relaxed_1_1_graph_f1",
        "relaxed_1_1_tp_count",
        "relaxed_1_1_fp_count",
        "relaxed_1_1_fn_count",
        "relaxed_1_1_match_mode",
        "strict_entity_errors",
        "strict_relation_errors",
        "strict_numeric_errors",
        "strict_other_errors",
        "relaxed_entity_errors",
        "relaxed_relation_errors",
        "relaxed_numeric_errors",
        "relaxed_other_errors",
        "cost_usd",
        "input_tokens",
        "output_tokens",
        "total_tokens",
        "llm_calls",
        "tracked_models",
        "dataset_path",
        "dataset_sha256",
        "evaluator_name",
        "evaluator_version",
        "language_normalization_enabled",
        "temperature",
        "seed",
    ]


def get_agentic_csv_columns() -> List[str]:
    """
    Get complete ordered list of CSV columns for agentic results.
    
    Returns:
        List of column names in the correct order
    """
    return [
        "provider",
        "method",
        "case_id",
        "category",
        "model_used",
        "expected_facts_count",
        "predicted_facts_raw_count",
        "predicted_facts_final_count",
        "predicted_facts_quarantine_count",
        "predicted_facts_count",
        "valid_facts",
        "quarantine_facts",
        "raw_graph_precision",
        "raw_graph_recall",
        "raw_graph_f1",
        "final_graph_precision",
        "final_graph_recall",
        "final_graph_f1",
        "graph_precision",
        "graph_recall",
        "graph_f1",
        "match_mode",
        "raw_relaxed_1_1_graph_precision",
        "raw_relaxed_1_1_graph_recall",
        "raw_relaxed_1_1_graph_f1",
        "final_relaxed_1_1_graph_precision",
        "final_relaxed_1_1_graph_recall",
        "final_relaxed_1_1_graph_f1",
        "relaxed_1_1_graph_precision",
        "relaxed_1_1_graph_recall",
        "relaxed_1_1_graph_f1",
        "relaxed_1_1_match_mode",
        "raw_tp",
        "raw_fp",
        "raw_fn",
        "final_tp",
        "final_fp",
        "final_fn",
        "tp_count",
        "fp_count",
        "fn_count",
        "strict_tp_count",
        "strict_fp_count",
        "strict_fn_count",
        "strict_match_mode",
        "strict_graph_precision",
        "strict_graph_recall",
        "strict_graph_f1",
        "raw_relaxed_tp",
        "raw_relaxed_fp",
        "raw_relaxed_fn",
        "final_relaxed_tp",
        "final_relaxed_fp",
        "final_relaxed_fn",
        "relaxed_1_1_tp_count",
        "relaxed_1_1_fp_count",
        "relaxed_1_1_fn_count",
        "strict_entity_errors",
        "strict_relation_errors",
        "strict_numeric_errors",
        "strict_other_errors",
        "relaxed_entity_errors",
        "relaxed_relation_errors",
        "relaxed_numeric_errors",
        "relaxed_other_errors",
        "cost_usd",
        "pricing_source",
        "input_tokens",
        "output_tokens",
        "total_tokens",
        "extractor_input_tokens",
        "extractor_output_tokens",
        "extractor_total_tokens",
        "extractor_llm_calls",
        "critic_input_tokens",
        "critic_output_tokens",
        "critic_total_tokens",
        "critic_llm_calls",
        "parser_fix_input_tokens",
        "parser_fix_output_tokens",
        "parser_fix_total_tokens",
        "parser_fix_llm_calls",
        "unknown_input_tokens",
        "unknown_output_tokens",
        "unknown_total_tokens",
        "unknown_llm_calls",
        "llm_calls",
        "tracked_models",
        "extractor_models",
        "critic_models",
        "dataset_sha256",
        "evaluator_version",
        "critic_model",
        "critic_threshold",
        "graph_config_sha256",
    ]
