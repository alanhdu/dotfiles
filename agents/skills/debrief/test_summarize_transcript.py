import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SUMMARIZER = Path(__file__).with_name("summarize_transcript.py")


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
        records = [
            {"type": "user", "message": {"role": "user", "content": "Start the job."}},
            {"type": "queue-operation", "operation": "enqueue", "content": steering},
            {"type": "queue-operation", "operation": "remove", "content": steering},
            {"type": "attachment", "attachment": human_command},
            {"type": "attachment", "attachment": background_command},
            background_message,
        ]
        with tempfile.TemporaryDirectory() as directory:
            transcript = Path(directory) / "transcript.jsonl"
            transcript.write_text("\n".join(map(json.dumps, records)))
            summary = subprocess.check_output(
                [sys.executable, str(SUMMARIZER), "claude", str(transcript)], text=True
            )

        self.assertIn("### file1:1 user\n\nStart the job.\n", summary)
        self.assertIn(f"### file1:4 user\n\n{steering}\n", summary)
        self.assertEqual(summary.count(steering), 1)
        self.assertNotIn(notification, summary)
