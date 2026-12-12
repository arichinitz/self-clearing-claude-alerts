#!/usr/bin/python3
"""Mac and iPhone notifications for Claude Code that remove themselves once handled.

Claude Code runs this as a hook and sends the event as JSON on stdin.

  PermissionRequest            -> show "needs your permission"
  PreToolUse(AskUserQuestion)  -> show "has a question"
  Stop                         -> show "finished"
  PostToolUse / ...Failure     -> remove that permission or question
  PostToolBatch, SubagentStop  -> remove leftovers (this covers "deny")
  UserPromptSubmit             -> remove everything from this chat's main agent
  SessionEnd                   -> remove everything from this chat

iPhone alerts go through the free Bark app and stay off until you run, in Terminal:
  /usr/bin/python3 notify.py phone-setup
They say only what happened and the folder name, never the chat's contents.

Each notification has one file in state/<session>/ naming the devices it is on
("mac", "phone"), so a chat can only remove its own. The script never prints (UserPromptSubmit output would be
added to the chat) and always exits 0, so it can never block Claude.
"""
import getpass
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.environ.get("SCN_STATE_DIR") or os.path.join(HERE, "state")
LOG = os.path.join(STATE, "errors.log")
CLAUDE_APP = "com.anthropic.claudefordesktop"
APP_COPIES = ["/Applications/%s.app/Contents/MacOS/terminal-notifier" % name
              for name in ("terminal-notifier",)]

# Works like a password, so it is kept out of this folder and never logged.
PHONE_KEY = os.environ.get("SCN_PHONE_KEY") or os.path.expanduser(
    "~/.config/claude-notifications/bark-key")
CURL = os.environ.get("SCN_CURL") or "/usr/bin/curl"
AWAY_SECONDS = 60  # with Claude in front, the phone alerts only after this long idle


def clean_id(value):
    return re.sub(r"[^A-Za-z0-9-]", "-", str(value or "main"))


def clean_text(value, limit=140):
    """One short line. terminal-notifier misreads text that starts with [ ( { < " or -"""
    text = re.sub(r"[*`#]", "", str(value or ""))
    text = " ".join(text.split()).lstrip("[({<\"'-\\ ")
    return text if len(text) <= limit else text[: limit - 1] + "…"


def find_notifier():
    override = os.environ.get("SCN_NOTIFIER")
    if override:
        return override
    # macOS refused notifications from Homebrew's copy but not from /Applications.
    for path in APP_COPIES:
        if os.access(path, os.X_OK):
            return path
    # Hooks started by the desktop app may not have Homebrew on their PATH.
    path = "/opt/homebrew/bin:/usr/local/bin:" + os.environ.get("PATH", "")
    return shutil.which("terminal-notifier", path=path)


def host_app():
    return os.environ.get("__CFBundleIdentifier") or CLAUDE_APP


def app_is_in_front():
    if "SCN_FRONT_APP" in os.environ:
        return os.environ["SCN_FRONT_APP"] == host_app()
    try:
        front = subprocess.run(["/usr/bin/lsappinfo", "front"], capture_output=True,
                               text=True, timeout=2).stdout.strip()
        info = subprocess.run(["/usr/bin/lsappinfo", "info", "-only", "bundleid", front],
                              capture_output=True, text=True, timeout=2).stdout
        return '"%s"' % host_app() in info
    except (OSError, subprocess.SubprocessError):
        return False  # unsure: better to notify than to stay silent


def idle_seconds():
    """Seconds since the keyboard or mouse was last touched."""
    if "SCN_IDLE" in os.environ:
        return float(os.environ["SCN_IDLE"])
    try:
        out = subprocess.run(["/usr/sbin/ioreg", "-c", "IOHIDSystem", "-d", "4"],
                             capture_output=True, text=True, timeout=2).stdout
        return int(re.search(r'"HIDIdleTime" = (\d+)', out).group(1)) / 1e9
    except (OSError, subprocess.SubprocessError, AttributeError):
        return 0


def phone_key():
    try:
        with open(PHONE_KEY) as f:
            return f.read().strip()
    except OSError:
        return ""


def run_phone(name, wait=False, **fields):
    """Send to Bark in the background, so a slow network never holds Claude up."""
    # Apple allows at most 64 characters in a notification id, so shorten it.
    short_id = hashlib.sha256(name.encode()).hexdigest()[:32]
    body = dict(fields, device_key=phone_key(), id=short_id)
    os.makedirs(STATE, exist_ok=True)
    with open(LOG, "a") as log:
        # The key travels on stdin, so it never shows up in the list of processes.
        curl = subprocess.Popen(
            [CURL, "-sS", "-f", "-m", "10", "--retry", "2", "-o", "/dev/null",
             "-H", "Content-Type: application/json; charset=utf-8",
             "-d", "@-", "https://api.day.app/push"],
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=log,
            start_new_session=True)
        curl.stdin.write(json.dumps(body).encode())
        curl.stdin.close()
    if wait or "SCN_CURL" in os.environ:
        return curl.wait()


def phone_show(group, title, folder, wait=False):
    return run_phone(group, wait, title=title, body=clean_text(folder, 60) or "Claude Code",
                     group="Claude", icon="https://claude.ai/apple-touch-icon.png")


def phone_remove(group, wait=False):
    return run_phone(group, wait, delete="1")


def run_notifier(args):
    subprocess.run([find_notifier()] + args, stdin=subprocess.DEVNULL,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                   timeout=5, check=True)


def group_id(session, name):
    return "claude-%s-%s" % (session, name)


def show(session, name, title, folder, message):
    # Quiet while Claude is in front, whichever chat is open.
    in_front = app_is_in_front()
    devices = []
    if find_notifier() and not in_front:
        devices.append("mac")
    if phone_key() and (not in_front or idle_seconds() >= AWAY_SECONDS):
        devices.append("phone")
    if not devices:
        return
    session_dir = os.path.join(STATE, session)
    os.makedirs(session_dir, exist_ok=True)
    with open(os.path.join(session_dir, name), "w") as f:
        f.write(" ".join(devices))
    group = group_id(session, name)
    if "phone" in devices:
        phone_show(group, title, folder)
    if "mac" in devices:
        run_notifier(["-group", group, "-title", title,
                      "-subtitle", clean_text(folder, 60) or "Claude Code",
                      "-message", clean_text(message) or "Open Claude to see it.",
                      "-sound", "default", "-activate", host_app()])


def clear(session, wanted):
    session_dir = os.path.join(STATE, session)
    if not os.path.isdir(session_dir):
        return
    for name in os.listdir(session_dir):
        if wanted(name):
            path = os.path.join(session_dir, name)
            with open(path) as f:
                devices = f.read().split()
            os.remove(path)
            if "phone" in devices:
                phone_remove(group_id(session, name))
            if "mac" in devices:
                run_notifier(["-remove", group_id(session, name)])
    try:
        os.rmdir(session_dir)
    except OSError:
        pass  # other notifications from this chat are still showing


def permission_key(event):
    raw = json.dumps([event.get("tool_name"), event.get("tool_input")], sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()[:12]


def describe(event):
    data = event.get("tool_input") or {}
    detail = data.get("description") or data.get("command") or data.get("file_path") or ""
    return "%s: %s" % (event.get("tool_name"), detail) if detail else event.get("tool_name")


def handle(event):
    kind = event.get("hook_event_name")
    tool = event.get("tool_name")
    session = clean_id(event.get("session_id"))
    agent = clean_id(event.get("agent_id"))
    folder = os.path.basename(event.get("cwd") or "")
    # Names look like permission_<agent>_<key>, question_<agent> and done_main.
    permission = "permission_%s_%s" % (agent, permission_key(event))
    question = "question_%s" % agent

    def from_this_agent(name):
        return name.split("_")[1] == agent

    if kind == "PermissionRequest" and tool != "AskUserQuestion":
        show(session, permission, "Claude needs your permission", folder, describe(event))
    elif kind == "PreToolUse" and tool == "AskUserQuestion":
        questions = (event.get("tool_input") or {}).get("questions") or [{}]
        show(session, question, "Claude has a question", folder, questions[0].get("question"))
    elif kind in ("PostToolUse", "PostToolUseFailure"):
        done_with = question if tool == "AskUserQuestion" else permission
        clear(session, lambda name: name == done_with)
    elif kind in ("PostToolBatch", "SubagentStop"):
        clear(session, lambda name: from_this_agent(name) and not name.startswith("done"))
    elif kind == "UserPromptSubmit":
        clear(session, from_this_agent)
    elif kind == "Stop":
        clear(session, lambda name: from_this_agent(name) and not name.startswith("done"))
        # Same group as the last "finished", so macOS replaces it, never stacks it.
        show(session, "done_main", "Claude finished", folder,
             event.get("last_assistant_message"))
    elif kind == "SessionEnd":
        clear(session, lambda name: True)


def phone_setup():
    print("In Bark on your iPhone, copy the test address (https://api.day.app/...).")
    pasted = getpass.getpass("Paste it here and press Return (it stays invisible): ").strip()
    found = re.fullmatch(r"(?:https://api\.day\.app/)?([A-Za-z0-9_-]{10,})(?:/.*)?", pasted)
    if not found:
        sys.exit("That doesn't look like a Bark address. Nothing was saved. Please try again.")
    os.makedirs(os.path.dirname(PHONE_KEY), mode=0o700, exist_ok=True)
    with open(os.open(PHONE_KEY, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        f.write(found.group(1))
    if phone_show("setup-test", "Claude phone test", "It works", wait=True) != 0:
        os.remove(PHONE_KEY)
        sys.exit("Bark didn't accept that address, so it was not kept. Please try again.")
    input("Sent! When you see it on your iPhone, press Return here to make it disappear. ")
    if phone_remove("setup-test", wait=True) != 0:
        sys.exit("The alert was sent, but the request to remove it failed. Tell Claude.")
    print("Removal sent. The alert should vanish from your iPhone. Phone alerts are now on.")


def main():
    if sys.argv[1:] == ["phone-setup"]:
        return phone_setup()
    try:
        handle(json.load(sys.stdin))
    except Exception as error:  # a notification problem must never disturb Claude
        try:
            os.makedirs(STATE, exist_ok=True)
            with open(LOG, "a") as log:
                log.write("%s %r\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), error))
        except OSError:
            pass


if __name__ == "__main__":
    main()
