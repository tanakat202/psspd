#!/usr/bin/env python3
"""
Script to run extract_hit_regions.py and make_possiblePair.py

Usage:
    python3 run_extract_hit_regions.py config.yaml

Reads settings from the extract_hit_regions section of the config file
and runs Python scripts for each species.

Processing:
1. extract_hit_regions.py: Extract hit regions from BLASTN output
2. make_possiblePair.py: Extract primer pair candidates
"""

import subprocess
import sys
import os
import shutil
import yaml

# Make the repository-root shared module importable regardless of CWD.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import species_config

# Directory this script is installed in. The helper scripts it launches are
# bundled next to it, so they are resolved here rather than from the working
# directory (which holds the user's data, not the PSSPD scripts).
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))


def resolve_bundled_script(name):
    """Resolve a helper script bundled next to this one.

    A path configured explicitly still wins if it exists relative to the
    working directory; otherwise the bundled copy is used.
    """
    if os.path.exists(name):
        return name
    if not os.path.isabs(name):
        bundled = os.path.join(SCRIPT_DIR, name)
        if os.path.exists(bundled):
            return bundled
    return name


def load_config(config_path: str) -> dict:
    """Load config file"""
    with open(config_path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)


def get_executable(config, name, fallback=None):
    """
    Get executable path

    Priority:
    1. config['executables'][name]
    2. fallback (if specified)
    3. Search from PATH
    4. name itself
    """
    executables = config.get('executables') or {}
    if name in executables and executables[name]:
        return executables[name]
    if fallback:
        return fallback
    # Search from PATH
    path = shutil.which(name)
    if path:
        return path
    return name


def run_python_script(python_exec: str, script: str, prefix: str, *extra_args: str) -> None:
    """Run a Python script"""
    cmd = [python_exec, script, prefix, *extra_args]
    print(f"  Command: {' '.join(cmd)}")

    result = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )

    if result.stdout:
        print(result.stdout)

    if result.returncode != 0:
        print(f"Error: {script} execution failed", file=sys.stderr)
        if result.stderr:
            print(f"stderr: {result.stderr}", file=sys.stderr)
        sys.exit(result.returncode)


def run_extract_hit_regions(config: dict) -> None:
    """Run extract_hit_regions.py and make_possiblePair.py"""
    hit_config = config.get('extract_hit_regions', {})

    # Python executable path (executables section takes priority)
    python_exec = get_executable(config, 'python3')

    # Script paths
    extract_script = resolve_bundled_script(
        hit_config.get('extract_script', 'extract_hit_regions.py')
    )
    pair_script = resolve_bundled_script(
        hit_config.get('pair_script', 'make_possiblePair.py')
    )

    # Allowed product length (bp) of a primer pair:
    # min_distance < length < max_distance (defaults: 0 and 5000)
    max_distance = hit_config.get('max_distance', 5000)
    min_distance = hit_config.get('min_distance', 0)
    if min_distance is None:
        min_distance = 0
    if (not isinstance(min_distance, int) or isinstance(min_distance, bool)
            or min_distance < 0):
        print("Error: extract_hit_regions.min_distance must be an integer >= 0: "
              f"{min_distance!r}", file=sys.stderr)
        sys.exit(1)
    if isinstance(max_distance, int) and min_distance >= max_distance:
        print(f"Error: extract_hit_regions.min_distance ({min_distance}) must be "
              f"smaller than max_distance ({max_distance})", file=sys.stderr)
        sys.exit(1)

    # Species to process (all species) are derived from the species list.
    try:
        targets = [{'prefix': p} for p in species_config.extract_hit_regions_targets(config)]
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    if not targets:
        print("Error: No targets specified", file=sys.stderr)
        sys.exit(1)

    # Check script existence
    if not os.path.exists(extract_script):
        print(f"Error: Script not found: {extract_script}", file=sys.stderr)
        sys.exit(1)

    if not os.path.exists(pair_script):
        print(f"Error: Script not found: {pair_script}", file=sys.stderr)
        sys.exit(1)

    print(f"Python: {python_exec}")
    print(f"extract_hit_regions script: {extract_script}")
    print(f"make_possiblePair script: {pair_script}")
    print(f"Targets: {len(targets)} species")
    print(f"Product length: {min_distance} < length < {max_distance}")
    print()

    for target in targets:
        prefix = target.get('prefix')

        if not prefix:
            print(f"Warning: Skipping entry with missing prefix", file=sys.stderr)
            continue

        # Check input file existence
        input_file = f"{prefix}.out"
        if not os.path.exists(input_file):
            print(f"Error: Input file not found: {input_file}", file=sys.stderr)
            sys.exit(1)

        print(f"Processing: {prefix}")

        # Run extract_hit_regions.py
        print(f"  1. Running extract_hit_regions.py")
        run_python_script(python_exec, extract_script, prefix)
        print(f"     Output: {prefix}.out.tab")

        # Run make_possiblePair.py
        print(f"  2. Running make_possiblePair.py")
        run_python_script(python_exec, pair_script, prefix, str(max_distance),
                          str(min_distance))
        print(f"     Output: {prefix}_possiblePair.tab")

        print()

    print("All processing completed")


def main():
    if len(sys.argv) != 2:
        print("Usage: python3 run_extract_hit_regions.py <config.yaml>", file=sys.stderr)
        sys.exit(1)

    config_path = sys.argv[1]

    if not os.path.exists(config_path):
        print(f"Error: Config file not found: {config_path}", file=sys.stderr)
        sys.exit(1)

    config = load_config(config_path)
    run_extract_hit_regions(config)


if __name__ == '__main__':
    main()
