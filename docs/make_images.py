"""Draws the looping flowchart pictures used in the README: python3 docs/make_images.py"""
import os
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "images")
T = 20  # seconds in one loop
HOT, LINE, PANEL, INK, DIM, SOFT = "#d97757", "#4a4741", "#171716", "#f5f3ec", "#b3b0a7", "#dddad0"
SERIF, SANS = "Georgia,serif", "Helvetica,Arial,sans-serif"
CAUSES = [("ask", "Asks a question", "It needs an answer", "Claude has a question"),
          ("allow", "Needs permission", "It wants my OK first", "Claude needs your permission"),
          ("done", "Finishes a task", "The work is ready", "Claude finished")]
PLACES = [("other", "In another app", "Alerts Mac and iPhone"),
          ("away", "Away from my Mac", "Alerts iPhone after 1 min"),
          ("here", "Using Claude", "No alerts")]
Y = {name: 122 + 104 * i for group in (CAUSES, PLACES) for i, (name, *_) in enumerate(group)}
WIRES = {
    "cause": lambda n: f"M254 {Y[n]}C276 {Y[n]} 274 226 298 226",
    "place": lambda n: f"M462 226C486 226 484 {Y[n]} 508 {Y[n]}",
    "mac": lambda n: f"M762 {Y[n]}C792 {Y[n]} 776 228 800 228",
    "phone": lambda n: f"M762 {Y[n]}C790 {Y[n]} 772 112 806 112H1048",
    "mac-reply": lambda n: "M912 384V430", "phone-reply": lambda n: "M1111 384V430",
    "reply": lambda n: "M380 430V308"}


def anim(attr, steps, smooth=.012):
    """steps = [(time from 0 to 1, value)]; each value holds until the next one."""
    times, values = [0], [steps[0][1]]
    for (_, before), (at, value) in zip(steps, steps[1:]):
        times += [at, min(at + smooth, 1)]
        values += [before, value]
    if times[-1] < 1:
        times.append(1), values.append(steps[-1][1])
    return (f'<animate attributeName="{attr}" dur="{T}s" repeatCount="indefinite" '
            f'keyTimes="{";".join("%.3f" % t for t in times)}" values="{";".join(map(str, values))}"/>')


def text(x, y, words, size=19, fill=INK, font=SANS, weight=400, anchor="start", extra=""):
    return (f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}">{words}{extra}</text>')


def phased(x, y, phases, **style):
    """Text that changes: phases = [(start, end, words)]."""
    out = ""
    for start, end, words in phases:
        steps = ([(0, 1)] if start == 0 else [(0, 0), (start, 1)]) + ([(end, 0)] if end < 1 else [])
        out += f'<g opacity="{steps[0][1]}">{anim("opacity", steps, .01)}{text(x, y, words, **style)}</g>'
    return out


def picture(cause, place, act, did, label):
    devices = {"other": ["mac", "phone"], "away": ["phone"], "here": []}[place]
    title = next(c[3] for c in CAUSES if c[0] == cause)
    runs = [("cause", .04, .12), ("place", .16, .24)]
    runs += [(d, .24, .34) for d in devices] + [(d + "-reply", .38, .43) for d in devices]
    back = [("reply", .64, .71), ("place", .75, .81)] + [(d, .81, .89) for d in devices]
    if not devices:
        back = []
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 540" role="img" aria-label="{label}">'
         '<defs><pattern id="d" width="26" height="26" patternUnits="userSpaceOnUse"><circle cx="13" cy="13" r="1" fill="#2b2925"/></pattern>'
         '<linearGradient id="s" x2=".7" y2="1"><stop stop-color="#4a2a21"/><stop offset=".6" stop-color="#1b1513"/><stop offset="1" stop-color="#25201c"/></linearGradient>'
         f'<radialGradient id="g"><stop stop-color="#ffd9c8"/><stop offset=".35" stop-color="{HOT}" stop-opacity=".6"/><stop offset="1" stop-color="{HOT}" stop-opacity="0"/></radialGradient></defs>'
         '<rect width="1200" height="540" rx="20" fill="#0e0e0d"/><rect width="1200" height="540" rx="20" fill="url(#d)"/>']
    for kind, names in (("cause", CAUSES), ("place", PLACES)):
        o += [f'<path d="{WIRES[kind](n[0])}" fill="none" stroke="{LINE}" stroke-width="2"/>' for n in names]
    for d, p in (("mac", "other"), ("phone", "other"), ("phone", "away"), ("mac-reply", ""), ("phone-reply", ""), ("reply", "")):
        o.append(f'<path d="{WIRES[d](p)}" fill="none" stroke="{LINE}" stroke-width="2"/>')
    for name, start, end in runs + back:
        off = .97 if (name, start, end) in back or not back else .62
        d = WIRES[name](cause if name == "cause" else place)
        o.append(f'<path d="{d}" fill="none" stroke="{HOT}" stroke-width="3" opacity="0">{anim("opacity", [(0, 0), (start, 1), (off, 0)])}</path>')

    o += [text(34, 62, "What Claude does", 18, DIM), text(512, 62, "Where I am", 18, DIM)]
    for x, w, names, chosen, at in ((30, 224, CAUSES, cause, 0), (508, 254, PLACES, place, .23)):
        for name, head, hint, *_ in names:
            y, on = Y[name] - 42, name == chosen
            o.append(f'<rect x="{x}" y="{y}" width="{w}" height="84" rx="15" fill="{PANEL}" stroke="{LINE}" stroke-width="2"/>')
            if on:
                steps = [(0, 1)] if at == 0 else [(0, 0), (at, 1), (.97, 0)]
                o.append(f'<rect x="{x}" y="{y}" width="{w}" height="84" rx="15" fill="#2b1c15" stroke="{HOT}" stroke-width="2.5" opacity="{steps[0][1]}">{anim("opacity", steps)}</rect>')
            o += [text(x + 18, y + 37, head, 21, weight=700), text(x + 18, y + 63, hint, 17, DIM)]

    beats = [(0, "#1d1612"), (.12, "#8a4329"), (.16, "#1d1612")] + ([(.71, "#8a4329"), (.75, "#1d1612")] if back else [])
    o.append(f'<circle cx="380" cy="226" r="82" fill="#1d1612" stroke="{HOT}" stroke-width="2.5">{anim("fill", beats)}</circle>')
    o += [text(380, 222, "My script", 26, font=SERIF, anchor="middle"), text(380, 248, "checks where I am", 16, "#e9b9a5", anchor="middle")]

    o.append('<rect x="800" y="150" width="224" height="158" rx="11" fill="#050505" stroke="#67625a" stroke-width="2"/><rect x="808" y="158" width="208" height="142" rx="4" fill="url(#s)"/><path d="M788 309h248v4q0 8-9 8h-230q-9 0-9-8z" fill="#8a847a"/>')
    o.append('<rect x="1048" y="58" width="126" height="263" rx="25" fill="#050505" stroke="#67625a" stroke-width="2"/><rect x="1055" y="65" width="112" height="249" rx="19" fill="url(#s)"/><rect x="1092" y="72" width="38" height="10" rx="5" fill="#050505"/>')
    o += [text(912, 284, "9:41", 27, "#c9c3ba", anchor="middle"), text(1111, 126, "9:41", 30, "#c9c3ba", anchor="middle")]
    frame = {"mac": '<rect x="800" y="150" width="224" height="158" rx="11"', "phone": '<rect x="1048" y="58" width="126" height="263" rx="25"'}
    for d in devices:
        show = anim("opacity", [(0, 0), (.34, 1), (.89, 0)])
        o.append(f'<g opacity="0">{show}{frame[d]} fill="none" stroke="#ff9d78" stroke-width="4"/>')
        words = title.split()
        if d == "mac":
            o.append('<rect x="818" y="168" width="188" height="66" rx="10" fill="#f5f3ec"/>')
            lines = [" ".join(words[:3]), " ".join(words[3:])] if len(title) > 18 else [title]
            x, y, size = 830, 190, 16
        else:
            o.append('<rect x="1060" y="156" width="102" height="88" rx="11" fill="#f5f3ec"/>')
            lines = [" ".join(words[:2]), " ".join(words[2:])] if len(words) > 2 else words
            x, y, size = 1069, 180, 14
        lines = [l for l in lines if l]
        for i, l in enumerate(lines):
            o.append(text(x, y + 19 * i, l, size, "#24211d", weight=700))
        o.append(text(x, y + 19 * len(lines), "my-project", size - 1, "#55504a") + "</g>")
    for d, x, name in (("mac", 912, "Mac"), ("phone", 1111, "iPhone")):
        o.append(text(x, 350, name, 19, weight=700, anchor="middle"))
        phases = [(0, .34, "Waiting"), (.34, .89, "Alert showing"), (.89, 1, "Cleared")] if d in devices else [(0, 1, "Stays quiet")]
        o.append(phased(x, 374, phases, size=17, fill=DIM, anchor="middle"))

    o.append(f'<rect x="298" y="430" width="876" height="78" rx="15" fill="{PANEL}" stroke="{LINE}" stroke-width="2"/>')
    if devices:
        o.append(phased(324, 477, [(0, .34, "Claude keeps working while I do something else."),
                                   (.34, .64, "My turn. I deal with it in Claude."),
                                   (.64, .89, did), (.89, 1, "All clear. No old alerts to swipe away.")], size=22, fill=SOFT))
        pressed = [(0, "#33312c"), (.34, HOT), (.62, "#ffc2a8"), (.66, "#33312c")]
        o.append(f'<rect x="970" y="446" width="184" height="46" rx="23" fill="#33312c">{anim("fill", pressed)}</rect>')
        o.append(phased(1062, 476, [(0, .34, act), (.64, 1, act)], size=19, fill=DIM, weight=700, anchor="middle"))
        o.append(phased(1062, 476, [(.34, .64, act)], size=19, fill="#1b0d07", weight=700, anchor="middle"))
    else:
        o.append(phased(324, 477, [(0, .24, "I have Claude open in front of me."),
                                   (.24, 1, "Nothing interrupts me. I can see it in Claude already.")], size=22, fill=SOFT))
    for name, start, end in runs + back:
        d = WIRES[name](cause if name == "cause" else place)
        o.append(f'<g opacity="0">{anim("opacity", [(0, 0), (start, 1), (end, 0)], .004)}<circle r="17" fill="url(#g)"/><circle r="6" fill="#fff3ec"/>'
                 f'<animateMotion dur="{T}s" repeatCount="indefinite" calcMode="linear" path="{d}" keyPoints="0;0;1;1" keyTimes="0;{start};{end};1"/></g>')
    return "".join(o) + "</svg>\n"


os.makedirs(OUT, exist_ok=True)
for name, args in {
    "another-app": ("ask", "other", "Answer it", "I answered, so the alerts are being removed.", "Claude asks a question while I am in another app. The Mac and iPhone both show an alert. When I answer, both alerts clear."),
    "away": ("done", "away", "Send message", "I replied, so the alert is being removed.", "Claude finishes a task while I am away from my Mac. Only the iPhone shows an alert. When I send a message, it clears."),
    "using-claude": ("allow", "here", "", "", "Claude needs permission while I am using Claude. No alerts appear."),
}.items():
    with open(os.path.join(OUT, name + ".svg"), "w") as f:
        f.write(picture(*args))
