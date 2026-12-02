#!/usr/bin/env python3
"""Check that every `hb ...` command in the playbooks is one the runner accepts.

    python3 prototype/bench/test/check-playbooks.py

Placeholders such as <name> or <hdmi or jack> are filled with sample values
first. Exits non-zero, listing the bad commands, if any fail to parse.
"""
import contextlib
import io
import os
import re
import shlex
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BENCH = os.path.dirname(HERE)
sys.path.insert(0, BENCH)
import hrbench  # noqa: E402

SAMPLES = {"<name>": "03-full", "<that run's name>": "03-full", "<its name>": "03-full",
           "<the run with the highest on-time share>": "03-full", "<hdmi or jack>": "hdmi",
           "<feature>": "windows", "<settings>": "lite=1", "<combination>": "ArrowUp+ArrowLeft+KeyZ",
           "<id>": "46", "<NN>": "03", "<answer>": "yes", "<command>": "status"}


def commands(text):
    for code in re.findall(r"`(hb [^`]+)`", text):
        if code.strip() == "hb":
            continue
        for key, val in SAMPLES.items():
            code = code.replace(key, val)
        code = re.sub(r"<[^>]+>", "x", code)
        yield code


def main():
    parser = hrbench.build_parser()
    names = set(next(a for a in parser._actions if a.dest == "cmd").choices)
    bad, count = [], 0
    for name in sorted(os.listdir(BENCH)):
        if not name.endswith(".md"):
            continue
        with open(os.path.join(BENCH, name)) as f:
            text = f.read()
        for cmd in commands(text):
            count += 1
            words = shlex.split(cmd)
            if len(words) == 2 and words[1] in names:
                continue  # a mention in the prose, such as "record it with `hb note`"
            try:
                with contextlib.redirect_stderr(io.StringIO()):
                    parser.parse_args(shlex.split(cmd)[1:])
            except SystemExit:
                bad.append(f"{name}: {cmd}")
    for line in bad:
        print("bad:", line)
    print(f"{count} commands checked, {len(bad)} bad")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
