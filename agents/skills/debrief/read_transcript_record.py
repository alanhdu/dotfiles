"""Read a record from the file legend in a summarized transcript."""

import argparse
import json
import re
from collections.abc import Iterator
from itertools import islice
from pathlib import Path

TOOL_RESULTS = ("tool_result", "function_call_output", "custom_tool_call_output")


def record_blocks(raw: str) -> list[dict]:
    try:
        record = json.loads(raw)
    except json.JSONDecodeError:
        return []
    if not isinstance(record, dict):
        return []
    if record.get("type") == "response_item":
        payload = record.get("payload")
        return [payload] if isinstance(payload, dict) else []
    message = record.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    return (
        [block for block in content if isinstance(block, dict)]
        if isinstance(content, list)
        else []
    )


def linked_records(
    files: list[Path], file_number: int, line_number: int, *, follow: bool
) -> Iterator[str]:
    paths = list(dict.fromkeys(path.resolve() for path in files))
    if file_number > len(paths):
        raise ValueError(f"file{file_number} is missing from the file list")
    path = paths[file_number - 1]
    with path.open() as file:
        raw = next(islice(file, line_number - 1, None), None)
    if raw is None:
        raise ValueError(f"file{file_number}:{line_number} is past the end of the file")
    yield f"file{file_number}:{line_number}\n{raw.rstrip()}\n"
    if not follow:
        return

    pending = {
        call_id
        for block in record_blocks(raw)
        if block.get("type") in ("tool_use", "function_call", "custom_tool_call")
        if isinstance(call_id := block.get("call_id", block.get("id")), str)
    }
    if not pending:
        return
    for index, path in enumerate(paths[file_number - 1 :], file_number):
        start = line_number if index == file_number else 0
        with path.open() as file:
            for line, raw in enumerate(islice(file, start, None), start + 1):
                replies = set()
                for block in record_blocks(raw):
                    if block.get("type") in TOOL_RESULTS:
                        call_id = block.get("call_id", block.get("tool_use_id"))
                        if isinstance(call_id, str):
                            replies.add(call_id)
                if pending.intersection(replies):
                    pending.difference_update(replies)
                    yield f"file{index}:{line}\n{raw.rstrip()}\n"
                    if not pending:
                        return
    yield (
        "Matching tool responses were missing for: " + ", ".join(sorted(pending)) + "\n"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ref", help="single record reference such as file1:123")
    parser.add_argument(
        "files", nargs="+", type=Path, help="JSONL files in file legend order"
    )
    parser.add_argument(
        "--follow", action="store_true", help="include matching tool responses"
    )
    parser.add_argument(
        "--max-chars", type=int, default=6000, help="total output cap (default: 6000)"
    )
    args = parser.parse_args()
    location = re.fullmatch(r"file([1-9][0-9]*):([1-9][0-9]*)", args.ref)
    if location is None:
        parser.error("expected a single record reference such as file1:123")
    marker = "\n[truncated]\n"
    if args.max_chars < len(marker):
        parser.error(f"--max-chars must be at least {len(marker)}")
    file_number, line_number = map(int, location.groups())
    try:
        preview = ""
        for record in linked_records(
            args.files, file_number, line_number, follow=args.follow
        ):
            if len(preview) + len(record) > args.max_chars:
                limit = args.max_chars - len(marker)
                print((preview + record[:limit])[:limit] + marker, end="")
                return
            preview += record
        print(preview, end="")
    except (OSError, ValueError) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
