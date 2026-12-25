#!/usr/bin/env python3
"""Run the compiler front end over the game module's translation units.

Called by check.sh after the engine's build tool has written compile_commands.json.
For every source file of the module (its own .cpp files and the reflection code the
header tool generated) it takes the exact command the build tool would use, removes the
parts that write output, adds -fsyntax-only, and runs it. Nothing is linked.

Usage: syntax_check.py <compile_commands.json> <module name> <diagnostics dir>
                       <llvm prefix> <jobs> <work copy root> <label for that root> [only]
"""
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor


def main():
    db_path, module, diag_dir, llvm, jobs, work_root, label = sys.argv[1:8]
    only = sys.argv[8] if len(sys.argv) > 8 else ""
    jobs = max(1, min(3, int(jobs)))
    os.makedirs(diag_dir, exist_ok=True)

    with open(db_path) as handle:
        database = json.load(handle)

    # The build tool puts each module's object files in a folder named after the module.
    marker = "/Development/" + module + "/"
    entries = [e for e in database if marker in e.get("output", "")]
    if only:
        entries = [e for e in entries if only in e["file"]]
    if not entries:
        print("no translation units found for module " + module + (" matching " + only if only else ""))
        return 2

    sysroot_arg = '--sysroot="' + llvm + '"'

    def rewrite(text):
        # The build tool treats the compiler prefix as a sysroot. With a system compiler the
        # system headers are under /, so point the sysroot there.
        return text.replace(sysroot_arg, "--sysroot=/")

    def run(entry):
        match = re.search(r'@"([^"]+)"', entry["command"])
        response_file = match.group(1)
        kept = []
        with open(response_file) as handle:
            lines = handle.read().split("\n")
        for line in lines:
            arg = line.strip()
            if not arg or arg == "-c":
                continue
            if arg.startswith("-MD") or arg.startswith("-o "):
                continue
            arg = rewrite(arg)
            if arg.startswith('@"'):
                # A shared response file: copy it with the same changes.
                shared_path = arg[2:-1]
                with open(shared_path) as handle:
                    shared = rewrite(handle.read())
                shared = "\n".join(x for x in shared.split("\n") if x.strip() != "-c")
                copy_path = os.path.join(diag_dir, os.path.basename(shared_path))
                with open(copy_path, "w") as handle:
                    handle.write(shared)
                arg = '@"%s"' % copy_path
            kept.append(arg)
        kept += ["-fsyntax-only", "-fno-color-diagnostics", "-ferror-limit=0",
                 "-Wno-unused-command-line-argument"]

        name = os.path.basename(response_file).replace(".o.rsp", "")
        own_response = os.path.join(diag_dir, name + ".rsp")
        with open(own_response, "w") as handle:
            handle.write("\n".join(kept) + "\n")

        started = time.time()
        result = subprocess.run(["nice", "-n", "10", os.path.join(llvm, "bin", "clang++"), "@" + own_response],
                                cwd=entry["directory"], capture_output=True, text=True)
        text = (result.stderr + result.stdout).replace(work_root.rstrip("/") + "/", label.rstrip("/") + "/")
        with open(os.path.join(diag_dir, name + ".log"), "w") as handle:
            handle.write(text)
        return name, result.returncode, time.time() - started, text

    total_errors = 0
    total_warnings = 0
    failed = []
    with ThreadPoolExecutor(jobs) as pool:
        for name, code, seconds, text in pool.map(run, entries):
            errors = len(re.findall(r": (?:fatal )?error: ", text))
            warnings = len(re.findall(r": warning: ", text))
            total_errors += errors
            total_warnings += warnings
            state = "ok" if code == 0 and errors == 0 else "FAILED"
            print("  %-46s %-6s %5.1fs  errors=%d warnings=%d" % (name, state, seconds, errors, warnings), flush=True)
            if state != "ok":
                failed.append((name, text))

    for name, text in failed:
        print("\n--- " + name + " ---")
        print(text.rstrip())

    print("\n%d translation units checked: %d errors, %d warnings" % (len(entries), total_errors, total_warnings))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
