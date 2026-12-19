"""Parse release identifiers without guessing an image's published digest."""
import argparse
from pathlib import Path
import re


def version(text):
    matches = re.findall(r"^\s*version:\s*'([0-9]+\.[0-9]+\.[0-9]+)'\s*,?\s*$", text, re.M)
    if len(matches) != 1:
        raise ValueError("expected exactly one MAJOR.MINOR.PATCH project version")
    return matches[0]


def digest(text):
    if re.fullmatch(r"sha256:[0-9a-f]{64}", text) is None:
        raise ValueError("expected a full lowercase sha256 registry digest")
    return text


def push_digest(text):
    matches = re.findall(r"^\S+: digest: (sha256:[0-9a-f]{64}) size: [0-9]+$", text, re.M)
    if len(matches) != 1:
        raise ValueError("expected exactly one registry digest from docker push")
    return digest(matches[0])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["version", "validate-digest", "read-push-digest"])
    parser.add_argument("argument")
    args = parser.parse_args()
    try:
        if args.command == "validate-digest":
            result = digest(args.argument)
        else:
            parser_fn = version if args.command == "version" else push_digest
            result = parser_fn(Path(args.argument).read_text())
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(result)


if __name__ == "__main__":
    main()
