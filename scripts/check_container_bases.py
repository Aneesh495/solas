"""Require immutable external inputs for Solas's two Dockerfile stages."""
from pathlib import Path
import re
import sys


def main():
    dockerfile = Path(__file__).resolve().parents[1] / "Dockerfile"
    stages = [line.split() for line in dockerfile.read_text().splitlines()
              if line.strip() and line.split()[0].upper() == "FROM"]
    expected = {"builder", "runner"}
    found = set()
    for stage in stages:
        if len(stage) != 4 or stage[2].upper() != "AS" or stage[3] not in expected - found:
            sys.exit("Expected one builder and one runner Dockerfile stage.")
        if not re.fullmatch(r"[^\s@]+@sha256:[0-9a-f]{64}", stage[1]):
            sys.exit(f"Dockerfile stage {stage[3]} must pin its base image by SHA-256 digest.")
        found.add(stage[3])
    if found != expected:
        sys.exit("The Dockerfile is missing a required stage.")
    print("Both Dockerfile base images are pinned by digest.")


if __name__ == "__main__":
    main()
