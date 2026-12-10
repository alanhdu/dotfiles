import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SUMMARIZER = Path(__file__).with_name("summarize_transcript.py")


def render_transcript(
    provider: str, records: list[dict], *continuations: list[dict]
) -> str:
    with tempfile.TemporaryDirectory() as directory:
        files = []
        for number, part in enumerate((records, *continuations), 1):
            transcript = Path(directory) / f"transcript{number}.jsonl"
            transcript.write_text("\n".join(map(json.dumps, part)))
            files.append(str(transcript))
        args = [sys.executable, str(SUMMARIZER), provider, *files]
        output = subprocess.check_output(args, text=True)
        legend = "".join(
            f"# file{n}: {Path(file).resolve()}\n\n" for n, file in enumerate(files, 1)
        )
        if not output.startswith(legend):
            raise AssertionError(f"Expected source file legend {legend!r}")
        return output.removeprefix(legend)


def claude_message(role: str, content: str | list[dict]) -> dict:
    return {"type": role, "message": {"role": role, "content": content}}


class SummarizeTranscriptTest(unittest.TestCase):
    def test_claude_mid_turn_steering(self) -> None:
        steering = "Please check this while the job runs."
        notification = "Background job finished."
        human_command = {
            "type": "queued_command",
            "origin": {"kind": "human"},
            "prompt": steering,
        }
        background_command = {
            "type": "queued_command",
            "origin": {"kind": "task-notification"},
            "prompt": notification,
        }
        background_message = {
            "type": "user",
            "origin": {"kind": "task-notification"},
            "message": {"role": "user", "content": notification},
        }
        tool_call = {
            "type": "tool_use",
            "name": "Bash",
            "id": "check-job",
            "input": {"command": "job status"},
        }
        assistant = [{"type": "text", "text": "Checking the job."}, tool_call]
        tool_result = {
            "type": "tool_result",
            "tool_use_id": "check-job",
            "content": "Original error details.",
        }
        records = [
            claude_message("user", "Start the job."),
            {"type": "queue-operation", "operation": "enqueue", "content": steering},
            {"type": "queue-operation", "operation": "remove", "content": steering},
            {"type": "attachment", "attachment": human_command},
            {"type": "attachment", "attachment": background_command},
            background_message,
            claude_message("assistant", assistant),
            claude_message("user", [tool_result]),
            claude_message("assistant", "The check failed."),
        ]
        self.assertEqual(
            render_transcript("claude", records),
            "### file1:1 user\n\nStart the job.\n\n"
            f"### file1:4 user\n\n{steering}\n\n"
            "### file1:7 assistant\n\nChecking the job.\n\n"
            "Tool activity: file1:7\n\n"
            "### file1:9 assistant\n\nThe check failed.\n\n"
            "## End of transcript\n",
        )

    def test_codex_preserves_human_text_alongside_injected_instructions(self) -> None:
        injected = (
            "# AGENTS.md instructions\n\n<INSTRUCTIONS>\nInjected.\n</INSTRUCTIONS>"
        )
        quoted = "<skill>\nUser-authored example.\n</skill>"
        user_content = [
            {"type": "input_text", "text": injected},
            {"type": "input_text", "text": quoted},
        ]
        metadata = {"content_item_kinds": ["agents_md.instructions", "user.text"]}
        user = {
            "role": "user",
            "content": user_content,
            "internal_chat_message_metadata_passthrough": metadata,
        }
        legacy = {"role": "user", "content": quoted}
        hidden = {"role": "assistant", "phase": "analysis", "content": "Hidden."}
        records = [
            {"type": "response_item", "payload": {"type": "message", **message}}
            for message in (user, legacy, hidden)
        ]
        self.assertEqual(
            render_transcript("codex", records),
            f"### file1:1 user\n\n{quoted}\n\n"
            f"### file1:2 user\n\n{quoted}\n\n## End of transcript\n",
        )

    def test_codex_keeps_ui_only_messages_without_duplicating_response_items(
        self,
    ) -> None:
        shared = {"type": "AgentMessage", "id": "shared", "content": "Shared."}
        only_ui = {
            "type": "AgentMessage",
            "id": "ui-only",
            "content": [{"type": "Text", "text": "Visible only in the UI log."}],
        }
        response = {
            "type": "message",
            "id": "shared",
            "role": "assistant",
            "content": "Shared.",
        }
        shared_event = {"type": "item_completed", "item": shared}
        only_ui_event = {"type": "item_completed", "item": only_ui}
        records = [
            {"type": "event_msg", "payload": shared_event},
            {"type": "response_item", "payload": response},
            {"type": "event_msg", "payload": only_ui_event},
        ]

        self.assertEqual(
            render_transcript("codex", records),
            "### file1:2 assistant\n\nShared.\n\n"
            "### file1:3 assistant\n\nVisible only in the UI log.\n\n"
            "## End of transcript\n",
        )

    def test_codex_groups_tool_activity_across_continuations(self) -> None:
        wrapper = {
            "type": "custom_tool_call",
            "name": "exec",
            "call_id": "wrapper",
        }
        execution = {
            "type": "CommandExecution",
            "command": ["/usr/bin/bash", "-lc", "ruff check"],
            "exit_code": 1,
            "aggregated_output": "Original command output.",
        }
        event = {"type": "item_completed", "item": execution}
        result = {
            "type": "custom_tool_call_output",
            "call_id": "wrapper",
            "output": "Original wrapper output.",
        }
        records = [
            {"type": "response_item", "payload": wrapper},
            {"type": "event_msg", "payload": event},
        ]
        continuation = [{"type": "response_item", "payload": result}, records[1]]

        self.assertEqual(
            render_transcript("codex", records, continuation),
            "Tool activity: file1:1–2, file2:2\n\n## End of transcript\n",
        )

    def test_codex_async_question_shows_the_prompt_and_choices(self) -> None:
        questions = [
            {"title": "Which job should run?", "options": ["Quick", "Full"]},
            {"title": "Anything else?"},
        ]
        request = {
            "type": "function_call",
            "name": "request_user_input_async",
            "call_id": "question",
            "arguments": json.dumps({"questions": questions}),
        }
        result = {
            "type": "function_call_output",
            "call_id": "question",
            "output": "Acknowledged.",
        }
        answer = {"type": "message", "role": "user", "content": "Quick, please."}
        records = [
            {"type": "response_item", "payload": payload}
            for payload in (request, result, answer)
        ]

        self.assertEqual(
            render_transcript("codex", records),
            "### file1:1 assistant question\n\n"
            "Which job should run?\n\n- Quick\n- Full\n\nAnything else?\n\n"
            "### file1:3 user\n\nQuick, please.\n\n## End of transcript\n",
        )

    def test_claude_question_includes_choice_descriptions_and_user_answer(self) -> None:
        question = {
            "header": "Checks",
            "question": "Which checks should I run?",
            "options": [{"label": "Lint", "description": "Check source formatting."}],
            "multiSelect": True,
        }
        request = {
            "type": "tool_use",
            "name": "AskUserQuestion",
            "id": "question",
            "input": {"questions": [question]},
        }
        answer = {
            "type": "tool_result",
            "tool_use_id": "question",
            "content": "The user chose Lint. You can now continue.",
        }
        result = claude_message("user", [answer])
        result["toolUseResult"] = {"answers": {"Which checks should I run?": "Lint"}}
        records = [claude_message("assistant", [request]), result]

        self.assertEqual(
            render_transcript("claude", records),
            "### file1:1 assistant question\n\n"
            "Checks\n\nWhich checks should I run?\n\nMultiple choices allowed.\n\n"
            "- Lint — Check source formatting.\n\n"
            "### file1:2 user\n\nQuestion reply (call at file1:1)\n\n"
            "Which checks should I run?\n\nLint\n\n## End of transcript\n",
        )

    def test_codex_synchronous_answer_uses_an_earlier_question_id(self) -> None:
        question = {"id": "check", "question": "Which check?", "options": ["Lint"]}
        call = {
            "type": "function_call",
            "name": "request_user_input",
            "call_id": "ask",
            "arguments": json.dumps({"questions": [question]}),
        }
        result = {
            "type": "function_call_output",
            "call_id": "ask",
            "output": json.dumps({"answers": {"check": {"answers": ["Lint"]}}}),
        }
        records = [
            {"type": "response_item", "payload": item}
            for item in (result, call, result)
        ]

        self.assertEqual(
            render_transcript("codex", records),
            "### file1:2 assistant question\n\nWhich check?\n\n- Lint\n\n"
            "### file1:3 user\n\nQuestion reply (call at file1:2)\n\n"
            "Which check?\n\n- Lint\n\n## End of transcript\n",
        )
