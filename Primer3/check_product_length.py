#!/usr/bin/env python3
"""
Check the product length settings of config.yaml before the pipeline starts.

Usage:
    python3 check_product_length.py config.yaml

psspd runs this before step 0 (and with --check-only), so a wrong setting
stops the run at once instead of after the long BLAST/GMAP steps.
run_extract_hit_regions.py uses the same functions.

Checks:
- extract_hit_regions.min_distance is an integer >= 0 (empty or absent: 0)
  and smaller than max_distance.
- min_distance is smaller than the lower end of
  make_primer3_input.product_size_range (the smallest lower end when several
  ranges are given). A pair counts as a product only when it is longer than
  min_distance, so otherwise the primer's own product is not counted.
  If product_size_range cannot be read, this check is skipped with a warning:
  Primer3 itself decides which values it accepts.
"""

import re
import sys

import yaml

DEFAULT_MAX_DISTANCE = 5000
DEFAULT_MIN_DISTANCE = 0
DEFAULT_PRODUCT_SIZE_RANGE = "300-500"
DEFAULT_PRIMER_MAX_SIZE = 27

_RANGE = re.compile(r"(\d+)-(\d+)")


def product_size_lower_end(value):
    """Smallest lower end of a Primer3 product size range such as "300-500"
    or "100-200 300-500". Returns None if the value cannot be read."""
    if not isinstance(value, str):
        return None
    lows = []
    for part in value.split():
        m = _RANGE.fullmatch(part)
        if not m or int(m.group(1)) > int(m.group(2)):
            return None
        lows.append(int(m.group(1)))
    return min(lows) if lows else None


def product_length_bounds(config):
    """Return (min_distance, max_distance) from extract_hit_regions.

    Raises ValueError if min_distance is not an integer >= 0 or is not
    smaller than max_distance.
    """
    hit_config = config.get("extract_hit_regions") or {}
    max_distance = hit_config.get("max_distance", DEFAULT_MAX_DISTANCE)
    min_distance = hit_config.get("min_distance", DEFAULT_MIN_DISTANCE)
    if min_distance is None:
        min_distance = DEFAULT_MIN_DISTANCE
    if (not isinstance(min_distance, int) or isinstance(min_distance, bool)
            or min_distance < 0):
        raise ValueError(
            "extract_hit_regions.min_distance must be an integer >= 0: "
            f"{min_distance!r}")
    if isinstance(max_distance, int) and min_distance >= max_distance:
        raise ValueError(
            f"extract_hit_regions.min_distance ({min_distance}) must be "
            f"smaller than max_distance ({max_distance})")
    return min_distance, max_distance


def check_config(config):
    """Return (errors, warnings), each a list of messages."""
    try:
        min_distance, _ = product_length_bounds(config)
    except ValueError as e:
        return [str(e)], []
    if min_distance == 0:
        return [], []

    primer3_config = config.get("make_primer3_input") or {}
    size_range = primer3_config.get("product_size_range",
                                    DEFAULT_PRODUCT_SIZE_RANGE)
    lower = product_size_lower_end(size_range)
    if lower is None:
        return [], [(
            "could not read make_primer3_input.product_size_range "
            f"({size_range!r}); skipped the check of min_distance against it")]
    if min_distance < lower:
        return [], []

    primer_max_size = primer3_config.get("primer_max_size",
                                         DEFAULT_PRIMER_MAX_SIZE)
    if not isinstance(primer_max_size, int) or isinstance(primer_max_size, bool):
        primer_max_size = DEFAULT_PRIMER_MAX_SIZE
    return [(
        f"extract_hit_regions.min_distance ({min_distance}) must be smaller "
        "than the lower end of make_primer3_input.product_size_range "
        f"({lower}, from {size_range!r}).\n"
        "  A primer pair counts as a PCR product only when it is longer than "
        "min_distance, so the\n"
        "  primer's own product would not be counted. It is safe to keep "
        "min_distance below the\n"
        "  lower end minus the primer length "
        f"({lower} - {primer_max_size} = {lower - primer_max_size} "
        f"with primer_max_size {primer_max_size}),\n"
        "  because a BLAST hit that covers only part of a primer makes the "
        "product look shorter."
    )], []


def main():
    if len(sys.argv) != 2:
        print("Usage: python3 check_product_length.py <config.yaml>",
              file=sys.stderr)
        sys.exit(1)
    with open(sys.argv[1], encoding="utf-8") as f:
        config = yaml.safe_load(f) or {}
    errors, warnings = check_config(config)
    for message in warnings:
        print(f"Warning: {message}", file=sys.stderr)
    for message in errors:
        print(f"Error: {message}", file=sys.stderr)
    if errors:
        sys.exit(1)


if __name__ == "__main__":
    main()
