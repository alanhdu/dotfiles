import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("read_transcript_record.py")


class ReadTranscriptRecordTest(unittest.TestCase):
    def test_follow_matches_tool_replies_across_files_and_caps_output(self) -> None:
        codex_call = {"type": "custom_tool_call", "call_id": "tool-1"}
        codex_reply = {
            "type": "custom_tool_call_output",
            "call_id": "tool-1",
            "output": "ok",
        }
        claude_call = {"type": "tool_use", "id": "tool-1"}
        claude_reply = {"type": "tool_result", "tool_use_id": "tool-1", "content": "ok"}
        codex = (
            {"type": "response_item", "payload": codex_call},
            {"type": "response_item", "payload": codex_reply},
        )
        claude = (
            {"message": {"content": [claude_call]}},
            {"message": {"content": [claude_reply]}},
        )
        for call, reply in (codex, claude):
            with self.subTest(call=call), tempfile.TemporaryDirectory() as directory:
                first = Path(directory, "first.jsonl")
                second = Path(directory, "second.jsonl")
                call_json = json.dumps(call)
                reply_json = json.dumps(reply)
                first.write_text(call_json + "\n{}\n")
                records = ["{}", reply_json.replace("tool-1", "tool-2"), reply_json]
                second.write_text("\n".join(records))
                command = [
                    sys.executable,
                    str(SCRIPT),
                    "file1:1",
                    str(first),
                    str(second),
                ]

                record = subprocess.check_output(command, text=True)
                self.assertEqual(record.splitlines(), ["file1:1", call_json])

                linked = subprocess.check_output([*command, "--follow"], text=True)
                self.assertEqual(
                    linked.splitlines(), ["file1:1", call_json, "file2:3", reply_json]
                )

                bounded = [*command, "--follow", "--max-chars", "25"]
                preview = subprocess.check_output(bounded, text=True)
                self.assertEqual(len(preview), 25)
                self.assertTrue(preview.endswith("[truncated]\n"))
