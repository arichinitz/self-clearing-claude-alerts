#!/usr/bin/python3
"""Simulated Mac and iPhone tests. Stand-ins record what would be on each screen.

Run: /usr/bin/python3 test_notify.py
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
FAKE = """#!/usr/bin/python3
import os, sys
a = sys.argv[1:]; d = os.environ["FAKE_SCREEN"]
if a[0] == "-remove":
    p = os.path.join(d, a[1])
    if os.path.exists(p): os.remove(p)
else:
    o = dict(zip(a[::2], a[1::2]))
    open(os.path.join(d, o["-group"]), "w").write(o["-title"] + "|" + o["-message"])
"""
FAKE_CURL = """#!/usr/bin/python3
import json, os, sys
m = json.load(sys.stdin); p = os.path.join(os.environ["FAKE_PHONE"], m["id"])
assert len(m["id"]) <= 64 and m["device_key"] == "testkey12345"
assert "testkey12345" not in " ".join(sys.argv)
if m.get("delete") == "1":
    if os.path.exists(p): os.remove(p)
else:
    open(p, "w").write(m["title"] + "|" + m["body"])
"""
BASH = {"tool_name": "Bash", "tool_input": {"command": "ls"}}
ASK = {"tool_name": "AskUserQuestion", "tool_input": {"questions": [{"question": "Red or blue?"}]}}


class Mac(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.screen = os.path.join(self.tmp.name, "screen")
        os.mkdir(self.screen)
        fake = os.path.join(self.tmp.name, "fake-notifier")
        with open(fake, "w") as f:
            f.write(FAKE)
        os.chmod(fake, 0o755)
        self.env = dict(os.environ, SCN_NOTIFIER=fake, FAKE_SCREEN=self.screen,
                        SCN_STATE_DIR=os.path.join(self.tmp.name, "state"),
                        SCN_FRONT_APP="com.apple.finder", SCN_IDLE="0",
                        SCN_PHONE_KEY=os.path.join(self.tmp.name, "no-key"),
                        __CFBundleIdentifier="com.anthropic.claudefordesktop")

    def tearDown(self):
        log = os.path.join(self.env["SCN_STATE_DIR"], "errors.log")
        errors = ""
        if os.path.exists(log):
            with open(log) as f:
                errors = f.read()
        self.tmp.cleanup()
        self.assertEqual(errors, "")

    def send(self, kind, chat="A", **extra):
        event = dict({"hook_event_name": kind, "session_id": chat, "cwd": "/x/Claude"}, **extra)
        r = subprocess.run([sys.executable, os.path.join(HERE, "notify.py")],
                           input=json.dumps(event), env=self.env, capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))

    def showing(self):
        titles = []
        for name in os.listdir(self.screen):
            with open(os.path.join(self.screen, name)) as f:
                titles.append(f.read().split("|")[0])
        return sorted(titles)

    def test_permission_approved_clears(self):
        self.send("PermissionRequest", **BASH)
        self.assertEqual(self.showing(), ["Claude needs your permission"])
        self.send("PostToolUse", **BASH)
        self.assertEqual(self.showing(), [])

    def test_permission_denied_clears_at_next_step(self):
        self.send("PermissionRequest", **BASH)
        self.send("PostToolBatch")
        self.assertEqual(self.showing(), [])

    def test_permission_denied_clears_on_next_message(self):
        self.send("PermissionRequest", **BASH)
        self.send("UserPromptSubmit")
        self.assertEqual(self.showing(), [])

    def test_other_action_does_not_clear_a_waiting_permission(self):
        self.send("PermissionRequest", **BASH)
        self.send("PostToolUse", tool_name="Read", tool_input={"file_path": "/a"})
        self.assertEqual(self.showing(), ["Claude needs your permission"])

    def test_question_answered_clears(self):
        self.send("PreToolUse", **ASK)
        self.send("PermissionRequest", **ASK)  # must not add a second one
        self.assertEqual(self.showing(), ["Claude has a question"])
        answered = dict(ASK["tool_input"], answers={"Red or blue?": "Red"})
        self.send("PostToolUse", tool_name="AskUserQuestion", tool_input=answered)
        self.assertEqual(self.showing(), [])

    def test_finished_clears_on_new_message(self):
        self.send("Stop", last_assistant_message="[All done](x)")
        self.assertEqual(self.showing(), ["Claude finished"])
        self.send("UserPromptSubmit")
        self.assertEqual(self.showing(), [])

    def test_second_finish_never_stacks(self):
        self.send("Stop")
        self.send("Stop")
        self.assertEqual(self.showing(), ["Claude finished"])

    def test_chats_do_not_clear_each_other(self):
        self.send("Stop", chat="A")
        self.send("Stop", chat="B")
        self.send("UserPromptSubmit", chat="B")
        self.assertEqual(os.listdir(self.screen), ["claude-A-done_main"])

    def test_helper_agent_permission_survives_main_step(self):
        self.send("PermissionRequest", agent_id="helper_1", **BASH)
        self.send("PostToolBatch")
        self.assertEqual(self.showing(), ["Claude needs your permission"])
        self.send("SubagentStop", agent_id="helper_1")
        self.assertEqual(self.showing(), [])

    def test_everything_is_silent_while_claude_is_in_front(self):
        self.env["SCN_FRONT_APP"] = "com.anthropic.claudefordesktop"
        self.send("Stop")
        self.send("PreToolUse", **ASK)
        self.send("PermissionRequest", **BASH)
        self.assertEqual(self.showing(), [])

    def test_closing_chat_clears_everything(self):
        self.send("Stop")
        self.send("PermissionRequest", agent_id="helper_1", **BASH)
        self.send("SessionEnd")
        self.assertEqual(self.showing(), [])


class Phone(Mac):
    """Repeats every Mac test with the phone on, then adds the phone's own."""

    def setUp(self):
        super().setUp()
        self.phone = os.path.join(self.tmp.name, "phone")
        os.mkdir(self.phone)
        curl = os.path.join(self.tmp.name, "fake-curl")
        with open(curl, "w") as f:
            f.write(FAKE_CURL)
        os.chmod(curl, 0o755)
        key = os.path.join(self.tmp.name, "key")
        with open(key, "w") as f:
            f.write("testkey12345")
        self.env.update(SCN_PHONE_KEY=key, SCN_CURL=curl, FAKE_PHONE=self.phone)

    def on_phone(self):
        found = []
        for name in os.listdir(self.phone):
            with open(os.path.join(self.phone, name)) as f:
                found.append(f.read())
        return sorted(found)

    def showing(self):
        mac = super().showing()
        self.assertEqual([text.split("|")[0] for text in self.on_phone()], mac)
        return mac

    def test_phone_never_gets_chat_contents(self):
        self.send("Stop", last_assistant_message="private words")
        self.send("PermissionRequest", **BASH)
        self.assertEqual(self.on_phone(), ["Claude finished|Claude",
                                           "Claude needs your permission|Claude"])

    def test_phone_alerts_when_you_left_claude_open_and_walked_away(self):
        self.env.update(SCN_FRONT_APP="com.anthropic.claudefordesktop", SCN_IDLE="61")
        self.send("Stop")
        self.assertEqual(self.on_phone(), ["Claude finished|Claude"])
        self.assertEqual(os.listdir(self.screen), [])
        self.send("UserPromptSubmit")
        self.assertEqual(self.on_phone(), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
