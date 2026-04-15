#!/usr/bin/env python3
"""Discord wrapper for EXIF Extractor."""

import argparse
import shlex
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import exif_tool

DISCORD_LIMIT = 1900


def parse_message(message: str) -> argparse.Namespace:
    message = message.strip()
    if message.startswith("!exif"):
        payload = message[len("!exif") :].strip()
    else:
        raise ValueError("Message must start with !exif")
    parts = shlex.split(payload)
    if len(parts) < 1:
        raise ValueError("Usage: !exif <image_url_or_path> [--json]")
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("source")
    parser.add_argument("--json", action="store_true")
    return parser.parse_args(parts)


def shorten(text: str, max_len: int = DISCORD_LIMIT) -> str:
    if len(text) <= max_len:
        return text
    clipped = text[: max_len - 80].rstrip()
    return clipped + "\n\n[truncated for Discord]"


def run_from_message(message: str) -> str:
    args = parse_message(message)
    source = args.source

    if source.startswith(("http://", "https://")):
        data = exif_tool.fetch_bytes(source)
    else:
        path = Path(source)
        if path.is_file():
            data = path.read_bytes()
        else:
            return f"Error: file not found: {source}"

    if not data:
        return f"Error: could not fetch image from {source}"

    tags = exif_tool.parse_exif(data)
    if args.json:
        return exif_tool.format_json(tags, source)
    return shorten(exif_tool.format_discord(tags, source if source.startswith(("http://", "https://")) else None))


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: discord_exif_command.py '!exif <url>'")
        return 2
    raw = " ".join(sys.argv[1:])
    try:
        print(run_from_message(raw))
        return 0
    except Exception as e:
        print(f"EXIF error: {e}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
