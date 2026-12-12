# Self-clearing Claude alerts

Mac and iPhone alerts for [Claude Code](https://claude.com/claude-code) that disappear once you've dealt with them.

## See how it works

**I'm in another app:** my Mac and iPhone both alert me, then clear once I answer.

[![Animated flowchart: Claude asks a question, alerts appear on the Mac and iPhone, then both clear after an answer](docs/images/another-app.svg)](https://arichinitz.github.io/self-clearing-claude-alerts/)

**[Open the interactive version](https://arichinitz.github.io/self-clearing-claude-alerts/)** to press the buttons yourself, or click a situation below.

<details>
<summary><b>I'm away from my Mac</b>: only my iPhone alerts me</summary>
<br>

![Animated flowchart: Claude finishes a task, an alert appears on the iPhone only, then clears after a new message](docs/images/away.svg)

</details>

<details>
<summary><b>I'm using Claude</b>: no alerts</summary>
<br>

![Animated flowchart: Claude needs permission while Claude is in front, and no alerts appear](docs/images/using-claude.svg)

</details>

| Alert | Appears when | Clears when |
|---|---|---|
| Claude has a question | Claude asks you to pick an answer | You answer it |
| Claude needs your permission | Claude wants your OK before doing something | The step you allowed finishes, or Claude moves on after you say no |
| Claude finished | Claude finishes a task | You send your next message in that chat |

Where alerts go depends on what you're doing:

| You are | Mac | iPhone |
|---|---|---|
| In another app | Alert | Alert |
| Away, with Claude in front and the Mac untouched for 1 minute | Quiet | Alert |
| Using Claude | Quiet | Quiet |

## Set up the Mac alerts

You need a Mac with Claude Code and [Homebrew](https://brew.sh). It has only been tried on macOS 26, with the Claude desktop app.

1. Install [terminal-notifier](https://github.com/julienXX/terminal-notifier), then copy it to Applications. In testing, macOS refused alerts from Homebrew's own copy.

   ```bash
   brew install terminal-notifier
   cp -R "$(brew --prefix terminal-notifier)/terminal-notifier.app" /Applications/
   ```

2. Send a test alert, and choose Allow if macOS asks.

   ```bash
   /Applications/terminal-notifier.app/Contents/MacOS/terminal-notifier -title Test -message "It works"
   ```

3. Download this project into your Claude folder.

   ```bash
   git clone https://github.com/arichinitz/self-clearing-claude-alerts.git ~/.claude/self-clearing-claude-alerts
   ```

4. Merge the contents of [`hooks.json`](hooks.json) into `~/.claude/settings.json`. If you already have hooks there, add these beside them instead of replacing them.

5. Turn off Claude's own notifications in its settings, so you don't get two of each.

## Add the iPhone alerts (optional)

1. Install [Bark](https://github.com/Finb/Bark) from the App Store, open it and allow notifications.
2. In iPhone Settings > General > Background App Refresh, turn it on for Bark. Alerts can't clear without it.
3. Copy the test address shown in Bark, then run this on the Mac and paste it when asked:

   ```bash
   /usr/bin/python3 ~/.claude/self-clearing-claude-alerts/notify.py phone-setup
   ```

Keep that address private: anyone who has it can send alerts to your phone. To turn phone alerts off, delete `~/.config/claude-notifications/bark-key`.

## Privacy

- iPhone alerts pass through Bark's public server. They contain only the type of alert and the folder name.
- Mac alerts also show a short preview of the question, action or reply. That stays on your Mac.

## Good to know

- The Mac must be awake with Claude open.
- Alerts may stop clearing if you force-close Bark, use Low Power Mode, or iOS delays the background update.
- The script can tell which app is in front, but not which chat is open.

## Run the tests

```bash
/usr/bin/python3 test_notify.py
```

They use stand-ins for both devices, so no real alerts are sent.

Made with Claude. Not affiliated with Anthropic, Bark or terminal-notifier.
