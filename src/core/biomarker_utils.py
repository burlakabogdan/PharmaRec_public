"""
Biomarker detection utilities for preventing incorrect canonicalization.

This module provides functions to identify biomarkers and clinical endpoints
that should NOT be rewritten to "<Biomarker> Plasma Concentration" form.

The "Plasma Concentration" suffix should ONLY be used for drug exposure targets
(e.g., drug substrates in CYP interactions), NOT for clinical biomarkers.
"""

import re
from typing import Set


# Comprehensive list of common clinical biomarkers and endpoints
# These should NEVER be canonicalized to "Plasma Concentration" form
BIOMARKER_ALLOWLIST: Set[str] = {
    # Glycemic biomarkers
    "hba1c",
    "a1c",
    "hemoglobin a1c",
    "glycated hemoglobin",
    "fasting glucose",
    "blood glucose",
    "glucose",
    "fasting blood sugar",
    "fbs",
    
    # Lipid biomarkers
    "ldl cholesterol",
    "ldl",
    "hdl cholesterol",
    "hdl",
    "total cholesterol",
    "cholesterol",
    "triglycerides",
    "vldl",
    
    # Coagulation biomarkers
    "inr",
    "international normalized ratio",
    "pt",
    "prothrombin time",
    "aptt",
    "activated partial thromboplastin time",
    
    # Renal biomarkers
    "creatinine",
    "serum creatinine",
    "egfr",
    "creatinine clearance",
    "crcl",
    "blood urea nitrogen",
    "bun",
    
    # Liver biomarkers
    "alt",
    "alanine aminotransferase",
    "ast",
    "aspartate aminotransferase",
    "bilirubin",
    "alkaline phosphatase",
    "alp",
    "ggt",
    "gamma-glutamyl transferase",
    
    # Cardiovascular biomarkers
    "blood pressure",
    "bp",
    "systolic blood pressure",
    "systolic bp",
    "diastolic blood pressure",
    "diastolic bp",
    "heart rate",
    "hr",
    "qtc",
    "qt interval",
    
    # Inflammatory biomarkers
    "crp",
    "c-reactive protein",
    "esr",
    "erythrocyte sedimentation rate",
    
    # Hematologic biomarkers
    "hemoglobin",
    "hematocrit",
    "platelet count",
    "white blood cell count",
    "wbc",
    
    # Electrolytes
    "sodium",
    "potassium",
    "calcium",
    "magnesium",
    "chloride",
    "bicarbonate",
    
    # Thyroid biomarkers
    "tsh",
    "thyroid stimulating hormone",
    "t3",
    "t4",
    "free t4",
    
    # Other clinical measurements
    "body weight",
    "weight",
    "bmi",
    "body mass index",
}


def is_biomarker_target(target: str) -> bool:
    """
    Detect if a target is a biomarker/clinical endpoint that should NOT be 
    rewritten to "Plasma Concentration" form.
    
    Args:
        target: Target entity string (e.g., "HbA1c", "HbA1c levels", "INR")
    
    Returns:
        True if target is a biomarker, False otherwise
    
    This function prevents incorrect canonicalization of biomarkers to 
    "<Biomarker> Plasma Concentration" form. Plasma Concentration should 
    only be used for drug exposure targets (e.g., drug substrates in CYP interactions).
    
    Examples:
        >>> is_biomarker_target("HbA1c")
        True
        >>> is_biomarker_target("HbA1c levels")
        True
        >>> is_biomarker_target("HbA1c Plasma Concentration")
        True
        >>> is_biomarker_target("Simvastatin")
        False
        >>> is_biomarker_target("INR")
        True
        >>> is_biomarker_target("LDL Cholesterol")
        True
    """
    if not target:
        return False
    
    # Normalize target: lowercase, strip whitespace
    normalized = target.lower().strip()
    
    # Strip common suffixes that are used with biomarkers
    # This allows "HbA1c levels" to match "HbA1c"
    suffixes_to_strip = [
        " levels",
        " level",
        " concentration",
        " concentrations",
        " plasma concentration",
        " blood level",
        " blood levels",
        " serum level",
        " serum levels",
    ]
    
    for suffix in suffixes_to_strip:
        if normalized.endswith(suffix):
            normalized = normalized[:-len(suffix)].strip()
            break
    
    # Direct match against allowlist
    if normalized in BIOMARKER_ALLOWLIST:
        return True
    
    # Pattern-based detection for common biomarker patterns
    biomarker_patterns = [
        r'\ba1c\b',           # A1C as standalone word
        r'\bhba1c\b',         # HbA1c as standalone word
        r'\binr\b',           # INR as standalone word
        r'\begfr\b',          # eGFR as standalone word
        r'\bldl\b',           # LDL as standalone word
        r'\bhdl\b',           # HDL as standalone word
        r'cholesterol',       # Any cholesterol variant
        r'blood pressure',    # Blood pressure
        r'creatinine',        # Creatinine
        r'glucose',           # Glucose
    ]
    
    for pattern in biomarker_patterns:
        if re.search(pattern, normalized):
            return True
    
    return False


def normalize_biomarker_target(target: str) -> str:
    """
    Normalize biomarker target by removing proxy suffixes like "levels".
    
    Args:
        target: Target entity string (e.g., "HbA1c levels")
    
    Returns:
        Normalized biomarker name (e.g., "HbA1c")
    
    This function is used to canonicalize biomarker names by stripping
    common proxy terms like "levels", "concentration", etc.
    
    Examples:
        >>> normalize_biomarker_target("HbA1c levels")
        "HbA1c"
        >>> normalize_biomarker_target("INR")
        "INR"
        >>> normalize_biomarker_target("LDL Cholesterol concentration")
        "LDL Cholesterol"
    """
    if not target:
        return target
    
    normalized = target.strip()
    
    # Strip common suffixes (case-insensitive)
    suffixes_to_strip = [
        " Plasma Concentration",
        " plasma concentration",
        " Blood Level",
        " blood level",
        " Blood Levels",
        " blood levels",
        " Serum Level",
        " serum level",
        " Serum Levels",
        " serum levels",
        " Concentration",
        " concentration",
        " Concentrations",
        " concentrations",
        " Levels",
        " levels",
        " Level",
        " level",
    ]
    
    for suffix in suffixes_to_strip:
        if normalized.endswith(suffix):
            # Preserve original case for the base entity
            normalized = normalized[:-len(suffix)].strip()
            break
    
    return normalized
