# How to work on this project, step by step

This is the working method the first account's session used, written so that a session on another account can work the same way. It is for the assistant and for the owner. The live status is in [README.md](README.md); ready-made prompts are in [PROMPTS.md](PROMPTS.md).

## 1. Once, in a new account (the owner does this)

1. Connect GitHub to the new Claude account and give the Claude GitHub App access to the repository.
2. Start a cloud session on the repository. Which branch is newest is in [README.md](README.md), under "Start here in a new account".
3. In the environment's network settings, allow the hosts listed under "Start here in a new account" in [README.md](README.md).
4. Paste the first prompt from [PROMPTS.md](PROMPTS.md).

## 2. At the start of every session (the assistant does this)

1. Read `CLAUDE.md` (loaded automatically), then `SESSION.md`, then `docs/handoff/README.md`, then this file.
2. Look at the repository before believing the notes:

   ```bash
   git status --short
   ```

   ```bash
   git log --oneline | head -15
   ```

   Commits called "Auto-checkpoint" can hold half-finished files. If the notes list something as in flight, read that piece's `PROGRESS.md` first.
3. Set up the tools. Nothing installed in an earlier container survives.

   ```bash
   python3 -m venv --system-site-packages ~/bl && ~/bl/bin/pip install bpy==5.2.6
   ```

   ```bash
   export UE_CHECK_SCRATCH=~/ue-check && tools/compile-check/setup.sh
   ```

   ```bash
   tools/handoff/auto_checkpoint.sh 10 &
   ```

   The first gives Blender as a Python module (run scripts with `~/bl/bin/python script.py -- args`; only the Cycles renderer on CPU works). The second prepares the compile check and takes a while. The third pushes the working tree every ten minutes; start it as a background task.
4. Run the health checks, so the session starts from facts and not from the notes:

   ```bash
   tools/compile-check/check.sh
   ```

   ```bash
   python3 tools/numbers/moves.py validate
   ```

   ```bash
   python3 Art/Arena/check_layout.py
   ```

   ```bash
   python3 -m unittest discover -s Art/Arena/tests && python3 -m unittest discover -s Art/VFX/tests && python3 -m unittest discover -s tools/assets/tests
   ```

   If a check fails that the notes say passed, fix that before anything else and say so.
5. Tell the owner in two or three lines what state you found and what you will do first.

## 3. The working loop

Repeat this for each item of "What to do next" in [README.md](README.md).

1. **Choose one item.** Take them in order unless the owner says otherwise.
2. **Decide who does it.** Do it directly when it is small or needs the whole picture (fixing review findings, updating notes, checking results). Give it to agents when it is substantial, self-contained and can be described completely in a brief.
3. **Write the brief before starting.** A brief that worked had these parts: what the project is, in five lines; what already exists and must be kept; exactly which files and folders the agent may write; the rules in section 4; the deliverables in order of importance; how each must be checked; what to report at the end. Keep briefs as scripts in `docs/handoff/workflows/` or as prompts in [PROMPTS.md](PROMPTS.md), so the next session can re-run them.
4. **Record it as in flight, and push, before launching.** Add a line under "In flight right now" in [README.md](README.md): what is running, which script or prompt started it, and where its progress note is. If the session is cut off a minute later, the next one knows.
5. **Run small batches.** Two or three agents at a time. Give each a different folder. A whole five-hour usage window was once used up by about twenty agents in half an hour.
6. **Check every result yourself before repeating it.** Run its tests and commands. Open its images and look at them. For C++, run the compile check. If an agent says something passed and you did not see it pass, write "reported by the agent, not re-checked".
7. **Update the notes and push.** Change the piece's row in the state table, the "in flight" section and "What to do next". Commit with a message that says what changed and what was checked. Push.
8. **Tell the owner** what is finished, what you checked, what is still unproven, and any decision that is theirs.

## 4. Rules for agents working at the same time

- Each agent writes only inside the paths its brief names.
- Agents never run Git commands that change anything. The main session commits.
- At most one agent uses the system package manager.
- Renders use two threads each and run one at a time per agent.
- Work in small complete steps, in the order the brief gives, and rewrite a `PROGRESS.md` note in the agent's own folder after each step.
- No project name, personal name or e-mail address in any request to an outside service.
- Read a site's terms and its robots file before fetching from it, and obey them. Only CC0 files from the allowed sources, never committed, always in a manifest with a ledger row.
- Everything stays neutral and original until the owner has chosen an identity. Nothing is copied from any existing game.

## 5. How work is checked

| Kind of work | Check | What the check cannot show |
| --- | --- | --- |
| Python tools | Unit tests, and running each documented command once | Nothing beyond the tested cases |
| Blender scripts | Run them with the `bpy` module, re-import one exported file, open every render and judge it | Whether a normal Blender program starts them the same way; anything in Unreal |
| C++ in the spike | `tools/compile-check/check.sh` after every change; read the engine source for every behaviour relied on | Linking, running, the Windows compiler, the editor target |
| The practice bot | `tools/bot-bench/bench.py table` before and after the change, and compare | Anything in the engine; it is a model |
| Network and ability logic | A separate review from `docs/handoff/review-brief.md`, by an agent that did not write the code | Anything only a play test shows |
| Design documents | A judge that did not write them, with a stated lens (originality; production and play) | Whether the design is fun |

Whatever can only be confirmed inside Unreal Engine is written down as a checklist for the team, never claimed.

## 6. How to write and keep the notes

Four kinds of file carry the project's memory. Keep each to its job.

| File | Its job | When to change it |
| --- | --- | --- |
| `SESSION.md` | Decisions, rules, and a dated record of what each working period did | At the end of a working period: add a section "What happened on" with the date, and tick or amend the open decisions |
| `docs/handoff/README.md` | The live status | Before a batch starts (in flight), after each result is checked (state table, what to do next), and when stopping |
| `PROGRESS.md` in a piece's folder | One agent's own trail: steps, state of each, known problems, what is next | The agent rewrites it after every finished step |
| `docs/handoff/PROMPTS.md` | Prompts the owner can paste | When a step finishes or changes, rewrite or remove its prompt and add the next one |

Rules for all of them:

- Take the time from the machine, not from memory: `date -u +"%H:%M UTC"`.
- A row of the state table has five cells: the piece, where it is, what exists, what was checked and by whom, what is still to do.
- Say what was checked and what was not. "Finished" without a check is not allowed.
- Plain language for a reader who is not a specialist. Explain a term the first time.
- Never put a person's name or e-mail address in a note.
- A `PROGRESS.md` note has this shape:

  ```
  # Progress note: <piece>
  Updated <date and time> after step <n>.
  | Step | State |
  | 1. ... | Done. How it was checked. |
  | 2. ... | In progress. What is written, what is not. |
  ## Known problems
  ## What the next agent should know
  ```

- A prompt in `PROMPTS.md` must stand alone: it names the files to read, the brief to follow, the paths that may be written, the check that must pass, and ends with "update the notes and push".

## 7. Stopping and handing over

Do this whenever the owner says stop, and before a session ends.

1. Stop every running agent and workflow.
2. Create the file `.git/checkpoint.pause` so the automatic checkpoint does not commit in the middle.
3. Run the health checks of section 2 again and write down the real results. The compile check matters most: say plainly whether the C++ passes as it stands.
4. Update [README.md](README.md): the state table, and replace "In flight right now" with what was stopped and at which step. Update [PROMPTS.md](PROMPTS.md) so its first continuing prompt matches.
5. Commit and push, then confirm nothing is left behind:

   ```bash
   git status --short
   ```

   ```bash
   git fetch origin "$(git branch --show-current)" && git rev-parse HEAD FETCH_HEAD
   ```

   The first must print nothing. The second must print the same value twice.
6. Stop the automatic checkpoint and delete `.git/checkpoint.pause`.
7. Tell the owner: what is on the branch, what was stopped, and which prompt to paste next.

## 8. Usage limits

- A session cannot see how much of the account's usage is left. So it never waits for "nearly full": it pushes after every step and keeps the checkpoint running.
- Rough costs seen on 25 December 2026: one agent finishing one art track or one tool used between 300,000 and 500,000 tokens; a design proposal with web searches about 200,000 to 300,000.
- Prefer fewer agents at high effort over many at maximum effort.
- When the limit is reached mid-step, everything on disk up to the last ten minutes is already on the branch. The next session reads the `PROGRESS.md` notes and continues.
