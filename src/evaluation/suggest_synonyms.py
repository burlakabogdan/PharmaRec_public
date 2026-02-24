# src/evaluation/suggest_synonyms.py
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


UNITS_BLACKLIST = {
    "mg", "g", "kg", "ug", "mcg", "iu",
    "ml", "l",
    "mmol", "mol",
    "%", "pct",
    "mmhg", "bpm",
    "cm", "mm", "m", "m2",
    "min", "h", "hr", "day", "days",
}


def _collapse_spaces(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def norm_text(s: Any) -> str:
    s = str(s or "").strip().lower()
    s = re.sub(r"[\"'`“”‘’]", " ", s)
    s = re.sub(r"[()\[\]{}]", " ", s)
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    return _collapse_spaces(s)


def is_garbage_term(s_raw: Any) -> bool:
    s = norm_text(s_raw)
    if len(s) < 3:
        return True
    if re.fullmatch(r"\d+(?:\.\d+)?", s):
        return True
    # single-token unit-like
    if s in UNITS_BLACKLIST:
        return True
    # contains slash with digits: mg/dl, ml/min, etc.
    if re.search(r"\d", s) and "/" in str(s_raw):
        return True
    # mostly numeric-ish tokens
    toks = s.split()
    if toks and all(t in UNITS_BLACKLIST or re.fullmatch(r"\d+(?:\.\d+)?", t) for t in toks):
        return True
    return False


def should_skip_pair(canon_raw: str, var_raw: str) -> bool:
    c = norm_text(canon_raw)
    v = norm_text(var_raw)
    if not c or not v:
        return True
    if c == v:
        return True
    if is_garbage_term(canon_raw) or is_garbage_term(var_raw):
        return True
    # very short variant that is substring of canonical
    if len(v) < 5 and v in c:
        return True
    return False


def load_existing_pairs(existing_path: Optional[Path]) -> set[Tuple[str, str]]:
    if not existing_path:
        return set()
    if not existing_path.exists():
        return set()

    data = json.loads(existing_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        return set()

    pairs: set[Tuple[str, str]] = set()
    for canonical, variants in data.items():
        c_norm = norm_text(canonical)
        if c_norm:
            pairs.add((c_norm, c_norm))
        if isinstance(variants, list):
            for v in variants:
                v_norm = norm_text(v)
                if c_norm and v_norm:
                    pairs.add((c_norm, v_norm))
    return pairs


def extract_taxonomy_pairs(record: Dict[str, Any]) -> Optional[List[Dict[str, Any]]]:
    # Agentic style: taxonomy_pairs_strict / taxonomy_pairs_relaxed_1_1 at top-level
    for k in ("taxonomy_pairs_strict", "taxonomy_pairs_relaxed_1_1", "taxonomy_pairs"):
        v = record.get(k)
        if isinstance(v, list):
            return v

    # Baseline style: strict.taxonomy_pairs / relaxed_1_1.taxonomy_pairs
    strict = record.get("strict")
    if isinstance(strict, dict) and isinstance(strict.get("taxonomy_pairs"), list):
        return strict["taxonomy_pairs"]

    rel = record.get("relaxed_1_1")
    if isinstance(rel, dict) and isinstance(rel.get("taxonomy_pairs"), list):
        return rel["taxonomy_pairs"]

    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="Suggest minimal synonyms from experiment graph JSON.")
    parser.add_argument("--input", required=True, help="Path to results_graph.json or baseline_graph.json")
    parser.add_argument("--top", type=int, default=20, help="Top-N suggestions to display")
    parser.add_argument("--min-count", type=int, default=2, help="Minimum frequency to keep a suggestion")
    parser.add_argument("--write", action="store_true", help="Write synonyms_suggested.json")
    parser.add_argument("--out", default="synonyms_suggested.json", help="Output JSON path (if --write)")
    parser.add_argument(
        "--existing",
        default=None,
        help="Path to existing synonyms_min.json to avoid proposing already-known pairs",
    )
    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        print(f"[ERROR] input not found: {input_path}", file=sys.stderr)
        return 1

    try:
        records = json.loads(input_path.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"[ERROR] invalid JSON: {e}", file=sys.stderr)
        return 1

    if not isinstance(records, list):
        print("[ERROR] expected JSON list at root", file=sys.stderr)
        return 1

    existing_pairs = load_existing_pairs(Path(args.existing)) if args.existing else set()

    # key: (canon_norm, var_norm) -> count
    counts: Counter[Tuple[str, str]] = Counter()
    # keep stable raw forms for display/output
    canon_raw_by_norm: Dict[str, str] = {}
    var_raw_by_norm: Dict[str, str] = {}
    examples: Dict[Tuple[str, str], List[Dict[str, Any]]] = defaultdict(list)

    found_any_pairs = False

    for rec in records:
        if not isinstance(rec, dict):
            continue

        pairs = extract_taxonomy_pairs(rec)
        if not pairs:
            continue
        found_any_pairs = True

        case_id = rec.get("case_id")
        provider = rec.get("provider")

        for pair in pairs:
            if not isinstance(pair, dict):
                continue
            if pair.get("error_type") != "entity_error":
                continue

            exp = pair.get("expected")
            pred = pair.get("predicted")
            if not isinstance(exp, dict) or not isinstance(pred, dict):
                continue

            # Optional safety: skip if relations differ (if present)
            exp_rel = exp.get("relation")
            pred_rel = pred.get("relation")
            if exp_rel is not None and pred_rel is not None:
                if norm_text(exp_rel) != norm_text(pred_rel):
                    continue

            for field in ("source", "target"):
                c_raw = str(exp.get(field) or "").strip()
                v_raw = str(pred.get(field) or "").strip()
                if not c_raw or not v_raw:
                    continue
                if should_skip_pair(c_raw, v_raw):
                    continue

                c_norm = norm_text(c_raw)
                v_norm = norm_text(v_raw)
                if not c_norm or not v_norm:
                    continue

                if (c_norm, v_norm) in existing_pairs:
                    continue

                counts[(c_norm, v_norm)] += 1
                canon_raw_by_norm.setdefault(c_norm, c_raw)
                var_raw_by_norm.setdefault(v_norm, v_raw)

                ex_list = examples[(c_norm, v_norm)]
                if len(ex_list) < 3:
                    ex_list.append(
                        {
                            "case_id": case_id,
                            "provider": provider,
                            "field": field,
                            "expected": c_raw,
                            "predicted": v_raw,
                        }
                    )

    if not found_any_pairs:
        print("[ERROR] taxonomy_pairs not found in input JSON. Export graph JSON with taxonomy_pairs.", file=sys.stderr)
        return 2

    # Filter by min-count and rank
    items = [((c, v), n) for (c, v), n in counts.items() if n >= int(args.min_count)]
    items.sort(key=lambda x: (-x[1], x[0][0], x[0][1]))

    print(f"[OK] loaded records: {len(records)}")
    print(f"[OK] raw suggestions: {len(counts)}; after min-count={args.min_count}: {len(items)}")
    print("=" * 80)
    print(f"TOP-{args.top} suggestions")
    print("=" * 80)

    for i, ((c_norm, v_norm), n) in enumerate(items[: int(args.top)], start=1):
        c_raw = canon_raw_by_norm.get(c_norm, c_norm)
        v_raw = var_raw_by_norm.get(v_norm, v_norm)
        print(f"{i:02d}. count={n} | canonical='{c_raw}' | +variant='{v_raw}'")
        exs = examples.get((c_norm, v_norm), [])[:2]
        if exs:
            ex_str = "; ".join(
                f"{e.get('case_id')}/{e.get('provider')}:{e.get('field')}"
                for e in exs
            )
            print(f"    examples: {ex_str}")

    if args.write:
        out_map: Dict[str, List[str]] = defaultdict(list)
        # group by canonical_norm -> variants_norm
        grouped: Dict[str, set[str]] = defaultdict(set)
        for (c_norm, v_norm), n in items:
            grouped[c_norm].add(v_norm)

        for c_norm, vset in grouped.items():
            c_raw = canon_raw_by_norm.get(c_norm, c_norm)
            variants_raw = []
            for v_norm in sorted(vset):
                v_raw = var_raw_by_norm.get(v_norm, v_norm)
                variants_raw.append(v_raw)
            # de-dup case-insensitive
            uniq = []
            seen = set()
            for v in variants_raw:
                k = norm_text(v)
                if k in seen:
                    continue
                seen.add(k)
                uniq.append(v)
            out_map[c_raw] = uniq

        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(out_map, indent=2, ensure_ascii=False), encoding="utf-8")
        print("=" * 80)
        print(f"[OK] wrote: {out_path} (canonicals={len(out_map)})")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
