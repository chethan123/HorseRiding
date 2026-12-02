#!/usr/bin/env python3
"""Check the playbooks against the runner, and keep their shared rules in sync.

    python3 prototype/bench/test/check-playbooks.py         # check
    python3 prototype/bench/test/check-playbooks.py --fix   # copy playbook-rules.md into each playbook first

It checks that:
- every test the runner knows has a playbook, and every playbook is a known test
- each playbook's title, test name and `hb begin` step match the runner's list
- each playbook's shared rules are an exact copy of playbook-rules.md
- every `hb ...` command in the docs is one the runner accepts

Placeholders such as <name> are filled with sample values before parsing.
"""
import contextlib
import io
import os
import re
import shlex
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BENCH = os.path.dirname(HERE)
PLAYBOOKS = os.path.join(BENCH, "playbooks")
RULES = os.path.join(BENCH, "playbook-rules.md")
sys.path.insert(0, BENCH)
import hrbench  # noqa: E402

BEGIN = "<!-- BEGIN SHARED RULES: edit ../playbook-rules.md, then run ../test/check-playbooks.py --fix -->"
END = "<!-- END SHARED RULES -->"
SAMPLES = {"<name>": "full", "<that run's name>": "full", "<its name>": "full",
           "<the run with the highest share of frames on time>": "full", "<hdmi or jack>": "hdmi",
           "<feature>": "windows", "<settings>": "lite=1", "<combination>": "ArrowUp+ArrowLeft+KeyZ",
           "<id>": "46", "<test name>": "detail-and-resolution", "<command>": "status"}


def commands(text):
    for code in re.findall(r"`(hb [^`]+)`", text):
        for key, val in SAMPLES.items():
            code = code.replace(key, val)
        yield re.sub(r"<[^>]+>", "x", code)


def with_rules(text, rules):
    start, end = text.find(BEGIN), text.find(END)
    if start < 0 or end < start:
        return None
    return text[:start + len(BEGIN)] + "\n" + rules.rstrip("\n") + "\n" + text[end:]


def main():
    fix = "--fix" in sys.argv[1:]
    with open(RULES) as f:
        rules = f.read()
    parser = hrbench.build_parser()
    names = set(next(a for a in parser._actions if a.dest == "cmd").choices)
    problems, count = [], 0
    files = sorted(f for f in os.listdir(PLAYBOOKS) if f.endswith(".md"))
    tests = {f[:-3] for f in files}
    problems += [f"no playbook for the test {t}" for t in hrbench.TESTS if t not in tests]
    problems += [f"playbooks/{t}.md isn't a test the runner knows" for t in sorted(tests - set(hrbench.TESTS))]
    for name in files:
        path, test = os.path.join(PLAYBOOKS, name), name[:-3]
        with open(path) as f:
            text = f.read()
        synced = with_rules(text, rules)
        if synced is None:
            problems.append(f"{name}: no shared-rules markers")
            continue
        if synced != text:
            if fix:
                with open(path, "w") as f:
                    f.write(synced)
                text = synced
                print(f"copied the shared rules into {name}")
            else:
                problems.append(f"{name}: shared rules differ from playbook-rules.md (run with --fix)")
        if test in hrbench.TESTS:
            title = hrbench.TESTS[test][0]
            if not text.startswith(f"# {title}\n"):
                problems.append(f"{name}: the title should be '# {title}'")
            if f"**Test name: `{test}`.**" not in text:
                problems.append(f"{name}: no 'Test name: `{test}`' line")
            if f"`hb begin {test}`" not in text:
                problems.append(f"{name}: no `hb begin {test}` step")
    docs = [os.path.join(PLAYBOOKS, f) for f in files] + [RULES, os.path.join(BENCH, "README.md")]
    for path in docs:
        with open(path) as f:
            text = f.read()
        for cmd in commands(text):
            count += 1
            words = shlex.split(cmd)
            if len(words) == 2 and words[1] in names:
                continue  # a mention in the prose, such as "record it with `hb note`"
            args = None
            for attempt in (words[1:], words[1:] + ["x"]):  # the second allows "record it with `hb note --agent`"
                try:
                    with contextlib.redirect_stderr(io.StringIO()):
                        args = parser.parse_args(attempt)
                    break
                except SystemExit:
                    pass
            if args is None:
                problems.append(f"{os.path.basename(path)}: the runner rejects `{cmd}`")
                continue
            if "--" in (getattr(args, "name", "") or ""):
                problems.append(f"{os.path.basename(path)}: run names can't contain '--': `{cmd}`")
    for p in problems:
        print("problem:", p)
    print(f"{len(files)} playbooks and {count} commands checked, {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
