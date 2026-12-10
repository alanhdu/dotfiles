#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pydantic>=2,<3"]
# ///
"""Summarize agent transcripts for a debrief.

    summarize_transcript.py {codex,claude} SESSION.jsonl [CONTINUATION.jsonl...]

Prints one section per user message: the tool calls since the previous user
message (counted, with failed and slow calls listed), the agent's last message
before it, and the user message itself.
"""

import argparse
import difflib
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Literal

from pydantic import (
    AliasChoices,
    AliasPath,
    BaseModel,
    Field,
    JsonValue,
    ValidationError,
    field_validator,
)


class Text(BaseModel):
    text: str


class ToolCall(BaseModel):
    name: str
    call_id: str = Field(validation_alias=AliasChoices("call_id", "id"))
    arguments: JsonValue = Field(validation_alias=AliasChoices("arguments", "input"))


class ToolResult(BaseModel):
    call_id: str = Field(validation_alias=AliasChoices("call_id", "tool_use_id"))
    body: JsonValue = Field(validation_alias=AliasChoices("output", "content"))
    is_error: bool = False


class HiddenContent(BaseModel):
    type: Literal["thinking", "encrypted_content"]


ContentBlock = Text | ToolCall | ToolResult | HiddenContent


class Message(BaseModel):
    role: str
    content: list[ContentBlock]
    channel: str | None = Field(
        default=None, validation_alias=AliasChoices("channel", "phase")
    )

    @field_validator("content", mode="before")
    @classmethod
    def parse_content(
        cls, value: str | list[dict[str, JsonValue]]
    ) -> list[ContentBlock]:
        if isinstance(value, str):
            return [Text(text=value)]
        return [
            content_block(block)
            or Text(text=f"[Non-text content: {block.get('type')}]")
            for block in value
        ]


class ToolOutput(BaseModel):
    body: JsonValue = Field(
        validation_alias=AliasChoices("output", "value", "content", "text")
    )
    exit_code: int | None = Field(
        default=None, validation_alias=AliasChoices("exit_code", "exitCode")
    )
    is_error: bool = Field(
        default=False, validation_alias=AliasChoices("is_error", "isError")
    )


class Record(BaseModel):
    type: str
    payload: dict[str, JsonValue] = Field(
        default_factory=dict,
        validation_alias=AliasChoices("payload", "message", "attachment"),
    )
    origin_kind: str | None = Field(
        default=None, validation_alias=AliasPath("origin", "kind")
    )
    is_meta: bool = Field(default=False, alias="isMeta")
    is_summary: bool = Field(default=False, alias="isCompactSummary")
    timestamp: datetime | None = None
    exit_code: int | None = Field(
        default=None,
        validation_alias=AliasChoices(
            AliasPath("toolUseResult", "exit_code"),
            AliasPath("toolUseResult", "exitCode"),
        ),
    )


class Entry(BaseModel):
    ref: str
    role: str
    text: str = ""
    error: bool = False
    time: datetime | None = None


def content_block(data: dict[str, JsonValue]) -> ContentBlock | None:
    match data.get("type"):
        case "text" | "input_text" | "output_text":
            return Text.model_validate(data)
        case "function_call" | "custom_tool_call" | "tool_use":
            return ToolCall.model_validate(data)
        case "function_call_output" if "call_id" not in data and "id" in data:
            # Codex can inject standalone outputs that have no call to summarize.
            return None
        case "function_call_output" | "custom_tool_call_output" | "tool_result":
            return ToolResult.model_validate(data)
        case "thinking" | "encrypted_content":
            return HiddenContent.model_validate(data)
    return None


def item(data: dict[str, JsonValue]) -> Message | ContentBlock | None:
    match data.get("type", "message"):
        case "message":
            return Message.model_validate(data)
        case "agent_message":
            return Message.model_validate({"role": "agent", "content": data["content"]})
    return content_block(data)


def output_error(value: JsonValue) -> bool:
    """Read error metadata from nested tool-output envelopes."""
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            return False
    if isinstance(value, list):
        return any(output_error(part) for part in value)
    try:
        envelope = ToolOutput.model_validate(value)
    except ValidationError:
        return False
    return (
        envelope.is_error
        or envelope.exit_code not in (None, 0)
        or output_error(envelope.body)
    )


def read_file(path: Path, provider: str, *, file_label: str) -> list[Entry]:
    entries = []
    wanted = ("response_item",) if provider == "codex" else ("user", "assistant")
    for line, raw in enumerate(path.read_text().split("\n"), 1):
        if not raw.strip():
            continue
        ref = f"{file_label}:{line}"
        try:
            record = Record.model_validate_json(raw)
            if record.type in wanted:
                node = item(record.payload)
            elif provider == "claude" and record.type == "attachment":
                # Mid-turn steering is delivered as an attachment. The queue
                # operations also log it, but do not represent a delivery.
                match record.payload:
                    case {
                        "type": "queued_command",
                        "origin": {"kind": "human"},
                        "prompt": prompt,
                    }:
                        node = Message.model_validate(
                            {"role": "user", "content": prompt}
                        )
                    case _:
                        continue
            else:
                continue
            role = ""
            if isinstance(node, Message):
                if node.channel == "analysis":
                    continue
                is_claude_nonhuman_input = (
                    provider == "claude"
                    and node.role == "user"
                    and record.origin_kind not in (None, "human")
                )
                role = (
                    "context"
                    if record.is_meta or record.is_summary or is_claude_nonhuman_input
                    else node.role
                )
                blocks = node.content
            else:
                blocks = [node]
            encrypted_count = 0
            for block in blocks:
                entry = Entry(ref=ref, role=role, time=record.timestamp)
                if isinstance(block, HiddenContent):
                    encrypted_count += block.type == "encrypted_content"
                    continue
                elif isinstance(block, Text):
                    entry.text = block.text
                elif isinstance(block, ToolCall):
                    entry.role = f"call {block.name} {block.call_id}"
                    entry.text = (
                        block.arguments
                        if isinstance(block.arguments, str)
                        else json.dumps(block.arguments, ensure_ascii=False)
                    )
                elif isinstance(block, ToolResult):
                    entry.role = f"result {block.call_id}"
                    if isinstance(block.body, str):
                        entry.text = block.body
                    entry.error = (
                        output_error(block.body)
                        or block.is_error
                        or record.exit_code not in (None, 0)
                    )
                else:
                    continue
                entries.append(entry)
            if encrypted_count:
                unavailable = (
                    f"[Unavailable content: {encrypted_count} encrypted payload(s)]"
                )
                entries.append(Entry(ref=ref, role=role, text=unavailable))
        except ValidationError as error:
            if error.errors(include_input=False)[0]["type"] == "json_invalid":
                print(f"{path}:{line}: skipping malformed JSON record", file=sys.stderr)
                continue
            raise ValueError(f"{path}:{line}: {error}") from error
    return entries


# Calls that fail or take at least this long get their own line; the rest
# only count toward the section's totals.
SLOW = timedelta(seconds=30)


def duration(span: timedelta) -> str:
    seconds = span.total_seconds()
    if seconds < 60:
        return f"{seconds:.1f} s"
    hours, minutes = divmod(round(seconds / 60), 60)
    return f"{hours} h {minutes} min" if hours else f"{minutes} min"


def command(call: Entry) -> str:
    """The shell command of a call, or its raw arguments for other tools."""
    try:
        arguments = json.loads(call.text)
    except json.JSONDecodeError:
        return call.text
    if isinstance(arguments, dict):
        for key in ("command", "cmd"):
            if isinstance(arguments.get(key), str):
                return arguments[key]
    return call.text


def merged(entries: list[Entry]) -> list[Entry]:
    """Join consecutive text blocks of one message into one entry."""
    joined: list[Entry] = []
    for entry in entries:
        previous = joined[-1] if joined else None
        if (
            previous
            and (previous.ref, previous.role) == (entry.ref, entry.role)
            and entry.role in ("user", "assistant", "agent")
        ):
            previous.text += "\n\n" + entry.text
        else:
            joined.append(entry.model_copy())
    return joined


def codex_question_reply(call: Entry, result: Entry) -> str | None:
    """Pair the selected answers with the prompts using their question IDs."""
    try:
        response = json.loads(result.text)
        request = json.loads(call.text)
    except json.JSONDecodeError:
        return None
    if not isinstance(response, dict) or not isinstance(response.get("answers"), dict):
        return None

    questions = request.get("questions") if isinstance(request, dict) else None
    prompts = {
        question["id"]: question["question"]
        for question in (questions if isinstance(questions, list) else [])
        if isinstance(question, dict)
        and isinstance(question.get("id"), str)
        and isinstance(question.get("question"), str)
    }
    replies = []
    for question_id, answer in response["answers"].items():
        choices = answer.get("answers") if isinstance(answer, dict) else None
        if (
            isinstance(choices, list)
            and choices
            and all(isinstance(choice, str) for choice in choices)
        ):
            prompt = prompts.get(question_id, question_id)
            answers = "\n".join(f"- {choice}" for choice in choices)
            replies.append(f"{prompt}\n\n{answers}")
    if replies:
        call_id = call.role.split()[2]
        return "\n\n".join([f"Question reply (call ID `{call_id}`)", *replies])
    return None


def summary(entries: list[Entry]) -> None:
    entries = merged(entries)
    results = {
        entry.role.split()[1]: entry
        for entry in entries
        if entry.role.startswith("result ")
    }
    # Answers to a question dialog arrive as tool results but are the user's
    # steering, so they get their own section like any other user message.
    asked = {
        entry.role.split()[2]: entry
        for entry in entries
        if entry.role.startswith(("call AskUserQuestion ", "call request_user_input "))
    }
    # Codex repeats the AGENTS.md instructions in user messages; show changes.
    instructions: dict[str, tuple[str, str]] = {}
    calls: list[Entry] = []
    reply = previous = None
    for entry in [*entries, None]:
        if entry and entry.role.startswith("call "):
            calls.append(entry)
            continue
        if entry and entry.role in ("assistant", "agent"):
            reply = entry
            continue
        if entry and entry.role.startswith("result "):
            question_call = asked.get(entry.role.split()[1])
            if question_call:
                body = entry.text
                if question_call.role.startswith("call request_user_input "):
                    body = codex_question_reply(question_call, entry)
                if body is not None:
                    entry = entry.model_copy(update={"role": "user", "text": body})
        if entry and entry.role != "user":
            continue
        header = f"## {entry.ref}" if entry else "## End of transcript"
        if entry and previous and entry.time and previous.time:
            header += f" · {duration(entry.time - previous.time)} after {previous.ref}"
        print(header + "\n")
        if calls:
            listed, failures, total = [], 0, timedelta()
            for call in calls:
                result = results.get(call.role.split()[2])
                span = (
                    result.time - call.time
                    if result and result.time and call.time
                    else None
                )
                total += span or timedelta()
                outcome = (
                    "missing result"
                    if result is None
                    else "failed"
                    if result.error
                    else "ok"
                )
                failures += outcome == "failed"
                if outcome != "ok" or (span is not None and span >= SLOW):
                    took = duration(span) if span is not None else "?"
                    preview = " ".join(command(call).split())[:160]
                    listed.append(
                        f"  {call.ref}  {call.role.split()[1]}  {outcome}  {took}  {preview}"
                    )
            print(
                f"tools: {len(calls)} calls, {failures} failed, "
                f"{duration(total)} in calls"
            )
            print("\n".join(listed) + "\n")
        if reply:
            print(f"### {reply.ref} {reply.role}\n\n{reply.text}\n")
        if entry:
            body = entry.text
            if body.startswith("# AGENTS.md instructions"):
                heading = body.splitlines()[0]
                if heading in instructions:
                    old_ref, old = instructions[heading]
                    diff = difflib.unified_diff(
                        old.splitlines(True),
                        body.splitlines(True),
                        fromfile=old_ref,
                        tofile=entry.ref,
                        n=2,
                    )
                    body = "".join(diff) or f"Identical instructions to {old_ref}."
                instructions[heading] = (entry.ref, entry.text)
            print(f"### {entry.ref} user\n\n{body}\n")
        calls, reply, previous = [], None, entry


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("provider", choices=("codex", "claude"))
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args()
    entries = []
    try:
        files = dict.fromkeys(p.resolve() for p in args.files)
        for number, path in enumerate(files, 1):
            print(f"# file{number}: {path}\n")
            entries.extend(read_file(path, args.provider, file_label=f"file{number}"))
        summary(entries)
    except (OSError, ValueError) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
