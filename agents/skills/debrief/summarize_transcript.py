#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pydantic>=2,<3"]
# ///
"""Normalize agent transcripts for a debrief.

    summarize_transcript.py {codex,claude} SESSION.jsonl [CONTINUATION.jsonl...]

Prints the visible conversation with source ranges for tool activity between
messages.
"""

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TextIO

from pydantic import (
    AliasChoices,
    AliasPath,
    BaseModel,
    Field,
    JsonValue,
    ValidationError,
)

CODEX_MESSAGE_METADATA = "internal_chat_message_metadata_passthrough"
CODEX_INJECTED_KINDS = ("agents_md.", "environments.", "skills.", "daemon_recovery.")
QUESTION_TOOLS = ("request_user_input_async", "request_user_input", "AskUserQuestion")


class Text(BaseModel):
    text: str


class Message(BaseModel):
    role: str
    id: str | None = None
    content: str | list[dict[str, JsonValue]]
    channel: str | None = Field(
        default=None, validation_alias=AliasChoices("channel", "phase")
    )
    content_item_kinds: list[str | None] = Field(
        default_factory=list,
        validation_alias=AliasPath(CODEX_MESSAGE_METADATA, "content_item_kinds"),
    )


class QuestionOption(BaseModel):
    label: str
    description: str | None = None


class Question(BaseModel):
    prompt: str = Field(validation_alias=AliasChoices("question", "title"))
    id: str | None = None
    header: str | None = None
    options: list[str | QuestionOption] | None = None
    multi_select: bool = Field(default=False, alias="multiSelect")


class QuestionRequest(BaseModel):
    questions: list[Question]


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
    answers: JsonValue = Field(
        default=None, validation_alias=AliasPath("toolUseResult", "answers")
    )
    exit_code: int | None = Field(
        default=None,
        validation_alias=AliasChoices(
            AliasPath("toolUseResult", "exit_code"),
            AliasPath("toolUseResult", "exitCode"),
        ),
    )


@dataclass
class Entry:
    ref: str
    role: str
    text: str = ""
    message_id: str | None = None
    codex_ui: bool = False


def message_item(data: dict[str, JsonValue]) -> Message | None:
    match data.get("type", "message"):
        case "message":
            return Message.model_validate(data)
        case "agent_message":
            return Message.model_validate(
                {"role": "assistant", "content": data["content"]}
            )
    return None


def read_file(
    source: TextIO,
    provider: str,
    *,
    file_label: str,
    questions: dict[str, tuple[str, QuestionRequest | None]],
) -> list[Entry]:
    entries = []
    wanted = ("response_item",) if provider == "codex" else ("user", "assistant")
    for line, raw in enumerate(source, 1):
        if not raw.strip():
            continue
        ref = f"{file_label}:{line}"
        try:
            record = Record.model_validate_json(raw)
            if record.type in wanted:
                node = message_item(record.payload)
            elif provider == "codex" and record.type == "event_msg":
                match record.payload:
                    case {
                        "type": "item_completed",
                        "item": {"type": "CommandExecution"},
                    }:
                        entries.append(Entry(ref=ref, role="tool"))
                        continue
                    case {
                        "type": "item_completed",
                        "item": {"type": "AgentMessage"} as message,
                    }:
                        node = Message.model_validate({**message, "role": "assistant"})
                    case _:
                        continue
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
            kinds: list[str | None] = []
            blocks = [record.payload]
            if node:
                if node.channel == "analysis":
                    continue
                is_claude_nonhuman_input = (
                    provider == "claude"
                    and node.role == "user"
                    and record.origin_kind not in (None, "human")
                )
                if not (
                    record.is_meta or record.is_summary or is_claude_nonhuman_input
                ):
                    role = node.role
                kinds = node.content_item_kinds
                content = node.content
                blocks = (
                    [{"type": "text", "text": content}]
                    if isinstance(content, str)
                    else content
                )

            for index, block in enumerate(blocks):
                kind = block.get("type")
                if kind in ("tool_use", "function_call", "custom_tool_call"):
                    name = block.get("name")
                    if name not in QUESTION_TOOLS:
                        entries.append(Entry(ref=ref, role="tool"))
                        continue
                    arguments = block.get("arguments", block.get("input"))
                    request = parse_question_request(arguments)
                    call_id = block.get("call_id", block.get("id"))
                    if isinstance(call_id, str) and name != "request_user_input_async":
                        # A repeated outstanding ID cannot identify an answer reliably.
                        questions[call_id] = (
                            ref,
                            None if call_id in questions else request,
                        )
                    prompt = question_prompt(request) if request else ""
                    entries.append(
                        Entry(ref=ref, role="assistant question", text=prompt)
                        if prompt
                        else Entry(ref=ref, role="tool")
                    )
                elif kind in (
                    "tool_result",
                    "function_call_output",
                    "custom_tool_call_output",
                ):
                    call_id = block.get("call_id", block.get("tool_use_id"))
                    if not isinstance(call_id, str) or call_id not in questions:
                        continue
                    call_ref, request = questions.pop(call_id)
                    answer = ""
                    if (
                        request
                        and block.get("is_error") is not True
                        and record.exit_code in (None, 0)
                    ):
                        if provider == "claude":
                            answer = claude_question_reply(request, record.answers)
                        else:
                            body = block.get("output", block.get("content"))
                            answer = codex_question_reply(request, body)
                    entries.append(
                        Entry(
                            ref=ref,
                            role="user",
                            text=f"Question reply (call at {call_ref})\n\n{answer}",
                        )
                        if answer
                        else Entry(ref=ref, role="tool")
                    )
                elif (
                    node
                    and role in ("user", "assistant")
                    and kind not in ("thinking", "encrypted_content")
                ):
                    provenance = kinds[index] if index < len(kinds) else None
                    if (
                        role == "user"
                        and provenance
                        and provenance.startswith(CODEX_INJECTED_KINDS)
                    ):
                        continue
                    if kind in ("text", "input_text", "output_text", "Text"):
                        text = Text.model_validate(block).text
                    else:
                        text = f"[Non-text content: {kind}]"
                    if not text.strip():
                        continue
                    previous = entries[-1] if entries else None
                    if previous and previous.ref == ref and previous.role == role:
                        previous.text += "\n\n" + text
                    else:
                        entry = Entry(
                            ref=ref,
                            role=role,
                            text=text,
                            message_id=node.id,
                            codex_ui=record.type == "event_msg",
                        )
                        entries.append(entry)
        except ValidationError as error:
            if error.errors(include_input=False)[0]["type"] == "json_invalid":
                print(
                    f"{source.name}:{line}: skipping malformed JSON record",
                    file=sys.stderr,
                )
                continue
            raise ValueError(f"{source.name}:{line}: {error}") from error
    return entries


def codex_messages_once(entries: list[Entry]) -> list[Entry]:
    # Some visible messages exist only as UI events. When both forms exist,
    # prefer the response item, which carries the original content provenance.
    response_ids = {
        entry.message_id for entry in entries if not entry.codex_ui and entry.message_id
    }
    return [
        entry
        for entry in entries
        if not entry.codex_ui or entry.message_id not in response_ids
    ]


def parse_question_request(arguments: JsonValue) -> QuestionRequest | None:
    try:
        if isinstance(arguments, str):
            return QuestionRequest.model_validate_json(arguments)
        return QuestionRequest.model_validate(arguments)
    except ValidationError:
        return None


def codex_question_reply(request: QuestionRequest, body: JsonValue) -> str:
    if isinstance(body, str):
        try:
            body = json.loads(body)
        except json.JSONDecodeError:
            return ""
    answers = body.get("answers") if isinstance(body, dict) else None
    if not isinstance(answers, dict):
        return ""
    prompts = {question.id: question.prompt for question in request.questions}
    replies = []
    for question_id, answer in answers.items():
        choices = answer.get("answers") if isinstance(answer, dict) else None
        if (
            question_id in prompts
            and isinstance(choices, list)
            and choices
            and all(isinstance(choice, str) for choice in choices)
        ):
            replies.append(
                prompts[question_id]
                + "\n\n"
                + "\n".join(f"- {choice}" for choice in choices)
            )
    return "\n\n".join(replies)


def claude_question_reply(request: QuestionRequest, answers: JsonValue) -> str:
    if not isinstance(answers, dict):
        return ""
    prompts = {question.prompt for question in request.questions}
    return "\n\n".join(
        f"{prompt}\n\n{answer}"
        for prompt, answer in answers.items()
        if prompt in prompts and isinstance(answer, str)
    )


def question_prompt(request: QuestionRequest) -> str:
    prompts = []
    for question in request.questions:
        parts = (
            [question.header, question.prompt] if question.header else [question.prompt]
        )
        if question.multi_select:
            parts.append("Multiple choices allowed.")
        if question.options:
            options = []
            for option in question.options:
                if isinstance(option, str):
                    options.append(f"- {option}")
                elif option.description:
                    description = option.description.replace("\n", "\n  ")
                    options.append(f"- {option.label} — {description}")
                else:
                    options.append(f"- {option.label}")
            parts.append("\n".join(options))
        prompts.append("\n\n".join(parts))
    return "\n\n".join(prompts)


def print_tool_activity(refs: list[str]) -> None:
    if not refs:
        return
    ranges = {}
    for ref in refs:
        file_label, line = ref.split(":", 1)
        first, _ = ranges.get(file_label, (line, line))
        ranges[file_label] = (first, line)
    locations = [
        f"{file_label}:{first}–{last}" if first != last else f"{file_label}:{first}"
        for file_label, (first, last) in ranges.items()
    ]
    print(f"Tool activity: {', '.join(locations)}\n")


def print_transcript(entries: list[Entry]) -> None:
    tool_refs = []
    for entry in entries:
        if entry.role == "tool":
            tool_refs.append(entry.ref)
            continue
        print_tool_activity(tool_refs)
        tool_refs.clear()
        print(f"### {entry.ref} {entry.role}\n\n{entry.text}\n")
    print_tool_activity(tool_refs)
    print("## End of transcript")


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
        questions: dict[str, tuple[str, QuestionRequest | None]] = {}
        for number, path in enumerate(files, 1):
            print(f"# file{number}: {path}\n")
            with path.open() as lines:
                entries += read_file(
                    lines,
                    args.provider,
                    file_label=f"file{number}",
                    questions=questions,
                )
        if args.provider == "codex":
            entries = codex_messages_once(entries)
        print_transcript(entries)
    except (OSError, ValueError) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
