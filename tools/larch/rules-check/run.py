#!/usr/bin/env python3
"""Runs the game's automation tests for its pure sums without Unreal: Combat/LarchRules and Bot/LarchBotRules.

    python3 tools/larch/rules-check/run.py

It compiles the game's own source files and test files, unchanged, against FakeCore.h and runs them.
Left out: "Larch.Bot.Levels", which reads a table through the engine. The real run is
tools/larch/larch.ps1 test on a Windows PC. Needs clang++ or g++ with C++20.
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.join(HERE, "..", "..", "..", "Game", "Larch", "Source", "Larch")
STUBS = ["CoreMinimal.h", "Math/UnrealMathUtility.h", "Misc/AutomationTest.h", "Kismet/GameplayStatics.h", "LarchTypes.generated.h", "Engine/EngineTypes.h"]


def main():
    compiler = os.environ.get("CXX") or shutil.which("clang++") or shutil.which("g++")
    if not compiler:
        sys.exit("rules-check: needs clang++ or g++")
    with tempfile.TemporaryDirectory() as work:
        for name in STUBS:
            path = os.path.join(work, name)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as handle:
                handle.write('#include "FakeCore.h"\n')
        # Of this header only the list of levels is needed; the rest of it is a table row for the engine.
        with open(os.path.join(SOURCE, "Bot", "LarchBotSkill.h")) as handle:
            skill = handle.read()
        os.makedirs(os.path.join(work, "Bot"))
        level = skill.index("enum class ELarchBotLevel")
        with open(os.path.join(work, "Bot", "LarchBotSkill.h"), "w") as handle:
            handle.write('#pragma once\n#include "LarchTypes.h"\n' + skill[level:skill.index("};", level) + 2] + "\n")
        with open(os.path.join(SOURCE, "Bot", "LarchBotRulesTests.cpp")) as handle:
            tests = handle.read()
        start = tests.index("IMPLEMENT_SIMPLE_AUTOMATION_TEST(FLarchBotLevelsTest")
        with open(os.path.join(work, "BotTests.cpp"), "w") as handle:
            handle.write(tests[:start] + "#endif\n")
        with open(os.path.join(work, "Main.cpp"), "w") as handle:
            handle.write('#include "FakeCore.h"\nint main() { int Bad = 0; for (FTest* T : FTest::All()) { T->RunTest(""); Bad += T->Bad > 0; printf("  %s  %s, %d checks\\n", T->Bad ? "FAILED " : "passed ", T->Name, T->Checks); } printf("rules-check: %zu tests, %d failed\\n", FTest::All().size(), Bad); return Bad ? 1 : 0; }\n')
        files = [os.path.join(SOURCE, "Combat", "LarchRules.cpp"), os.path.join(SOURCE, "Combat", "LarchRulesTests.cpp"), os.path.join(SOURCE, "Bot", "LarchBotRules.cpp"), os.path.join(work, "BotTests.cpp"), os.path.join(work, "Main.cpp")]
        program = os.path.join(work, "check")
        # The stubs come first, so that they win over the game's own Bot/LarchBotSkill.h.
        done = subprocess.run([compiler, "-std=c++20", "-O1", "-w", "-I" + work, "-I" + HERE, "-I" + SOURCE, *files, "-o", program])
        if done.returncode:
            sys.exit("rules-check: does not compile")
        sys.exit(subprocess.run([program]).returncode)


if __name__ == "__main__":
    main()
