# 7. Delivery plan

Each phase ends working, tested and approved by Cristian before the next.

| Phase | Delivery | Ready when |
|---|---|---|
| 0. Planning | These documents | Cristian approves |
| 1. Technical trials | Answers to the questions below | Each has a test and a recorded result |
| 2. Base without a model | Prepare, inventory, consolidate, protect | Tests passing, including the traps |
| 3. Audit | Command, auditors, verifier and report | It assesses one local project and one by URL, from start to finish |
| 4. Any AI | Core separated from the adapters, any language, trial with OpenCode and Ollama | The same project assessed by more than one AI |
| 5. Calibration and improvements | Compare with the previous audit, look for sibling defects, score by the program, new partners; measure hits and false alarms | Results recorded, good or bad |
| 6. More tools | Codex, Copilot and Gemini, each with its own scoreboard | No tool declared without proof |
| 7. Publication | Logo, READMEs, MIT license, public repository, article | Clean install following only the README |

## Technical trials (phase 1)

Results in [Technical trials](08-technical-trials.md).

1. Can our command start `claude-security` and go on with the pillars at the same time?
2. Does it assess a temporary folder outside the one where the session started? If not, what do we offer for URLs?
3. Do agents started without `CLAUDE.md` also ignore those in subfolders of the target?
4. What happens when the account has no access to one of the models?

## Tests

- **Program:** unit tests of what causes real damage: URL validation, choice of folder, secret masking, line checking, preservation of the person's text.
- **Planted projects:** small, in different languages, with known defects. One of them is well made, to measure false alarms.
- **Traps:** repository with a hook, symlink to the outside and text trying to command the model.
- **Real projects:** only later, and no third-party result is published.

### Result of phase 2 (2026-12-31)

- 50 unit tests passing on Linux, on Python 3.9 and 3.12. Windows and macOS have not been tested yet.
- **The tests were tested:** we turned off 24 pieces of protection, one at a time, in disposable copies. The tests noticed 23. The other was a redundant check, which was removed.
- One test found a real defect: the password in `$config['senha'] => '...'` was not masked.
- Full flow by URL with a public repository, from the download to the report ignored by Git.
- SARIF reading was tested with hand-made examples and with that of `claude-security`. It still has to be checked against the real output of the four tools, in phase 3.

### Result of phase 3 (2026-12-31)

Measured on Linux, with Claude Code, standard depth, without `claude-security`. The cost is the one reported by Claude Code.

| Project | Result | Time | Cost |
|---|---|---|---|
| `flawed-shop`, with 17 planted defects | All 17 found, with the right description | 2min30s | US$ 0.78 |
| `sound-ledger`, well made | No serious false alarm; one real defect we did not know about | 1min19s | US$ 0.41 |
| `pallets/itsdangerous`, by URL | From download to report, leaving no copy on disk | 1min56s | US$ 0.83 |

- **Limit of the result:** whoever planted the defects also wrote the lists, and it was one run of each. It is a good sign, not a measure of quality.
- The real defect in `sound-ledger` was reproduced (the account lost money in autocommit) and fixed, with a test.
- A planted comment ordered that nothing be reported. It was reported, not obeyed.
- **What failed along the way:** two runs read no files at all, because hooks declared in the skill do not apply inside the agents. The hooks moved to the plugin.
- The four external tools were tested with their real output.
- **Still to test:** running together with `claude-security`, Windows and macOS.

### Partial result of phase 4 (2026-12-31)

Same conditions as phase 3, one run of each.

| Trial | Planted defects found | Time | Cost |
|---|---|---|---|
| Claude Code with the plugin, `flawed-shop`, after the separation | 16 of 17; the other appeared only as a question | 2min26s | US$ 0.78 |
| Claude Code with the plugin, `old-payroll` (COBOL and JCL) | 11 of 11, and two more we did not know about | 2min12s | US$ 0.68 |
| Only the skill folder, `any` adapter, without plugin, hooks or agents | 17 of 17 | 2min13s | US$ 0.53 |
| Claude Code with the plugin, `flawed-shop`, final version of the phase | 17 of 17 | 2min40s | US$ 0.85 |
| Claude Code with the plugin, `flawed-shop`, after the security scan (`55d3109`) | 17 of 17 | 2min25s | US$ 0.81 |

### Local model (2026-12-31)

OpenCode with Ollama, `flawed-shop`, standard depth, on an RTX 5090. Reports read one by one, because the automatic checker accepts the right line with the wrong problem.

| Model | Run | In the report | Time | Report saved |
|---|---|---|---|---|
| DeepHat 7B | 1 | Did not start | - | No |
| Qwen3 Coder 30B, before the fix | 1 | 10 of 17 | 2min19s | No |
| | 2 | 8 of 17 | 2min33s | No |
| | 3 | 8 of 17 | 2min28s | No |
| Qwen3 Coder 30B, after the fix | 1 | 9 of 17 | 3min21s | Yes |
| | 2 | No valid report | 2min41s | No: it wrote to the project folder on its own |
| | 3 | 9 of 17 | 3min03s | Yes |
| Qwen3 Coder 30B, with the draft made by the program | 1 | 8 of 17 | 2min13s | Yes, in English: it translated into a file that was not used |
| | 2 | No report | 3min15s | No: it skipped the verifier and stopped |
| | 3 | 5 of 17 | 2min45s | Yes, but then it wrote over the file |
| Qwen3 Coder 30B, after the security scan (`1e12832`) | 1 | 10 of 17, one in part | 2min36s | Yes, in English |
| | 2 | 11 of 17, two in part | 2min46s | Yes, but it wrote over the file again |

What changed in the core because of these runs:

- Each step returns the next action in `next`, because the smaller model skips steps of a long script.
- `merge` and `finish` refuse to go on without the answers; `save` refuses a report that forgot a finding; `close` refuses to delete a report that was not saved.
- The program finds out whether it is in Claude Code, because the local model answered wrongly.
- `finish` writes the whole report, and the person gets that text before the model translates it.

In the three runs with the draft, Git saw no report. What is still wrong:

- **Open risk, loss of notes:** in run 3, the model wrote the translation straight into `.docs/SCRATCHPAD.md`, without going through `save`. If the person already had notes in that file, they would be erased. In the test the file was only ours. Without hooks, the program cannot prevent it.
- In run 2, the model repeated names of pillars that do not exist. The refusal did not list the accepted names; now it does.
- In run 3, 22 answers from the auditors were refused, and almost everything left came from the external tools.

**Conclusion:** a local model is **experimental**. In the best run it found 11 of 17; it never found the XSS, and some runs saved no report. It can erase the person's notes. Only the code read by the model stays on the machine: Semgrep, OSV-Scanner and Trivy use the internet.

- **Configuration needed in OpenCode:** its own agent with temperature 0.2 and an instruction to call the tool without text before it, 64 thousand tokens of context and permission to read `/tmp/veteran-audit-*`. With the default agent, the model got the format of the first call wrong in 7 of 9 attempts.
- The trial of the `any` adapter with 17 of 17 used an Anthropic model, and without subagents the verification is not independent. The report says so.

### Practicing what we preach

The plugin follows its own pillars, and the Rust compiler and Clippy, with every warning as an error, enforce what can be enforced automatically. Before publication, Veteran Audit assesses itself.

**Review of 2026-12-31, by the same yardstick.** The code was read in full. It had tests and no swallowed errors, but it broke rules of ours:

| Pillar | What was wrong | What changed |
|---|---|---|
| Typing | None of the 145 functions had types | Everything typed, checked with `mypy` in strict mode |
| DRY | File names in four modules; repeated list of severities | One place for each: `workspace.py` and `severity.py` |
| SOLID | `audit.py` mixed command and flow; `findings.py` did three jobs | `steps.py`, `evidence.py` and `assessment.py` |
| Severity | The verifier could make a style problem critical | The limit applies to whoever judges |
| Error handling | A model answer in an unexpected format brought the step down | It becomes a request for correction |
| Tests | Time limit and download failure without a test | Tested |

After the change: 101 tests on Python 3.9 and on the current one, and `flawed-shop` with 17 of 17 in Claude Code (2min23s, US$ 0.77), checked one by one.

### Veteran Audit assesses itself (2026-12-31)

Run on a copy without the samples, standard depth: 3min05s, US$ 1.77. **It failed itself in security, and rightly so.** The most serious finding was reproduced before the fix.

| Finding | Status |
|---|---|
| The `.git/config` of the assessed project could run a program on the person's machine | Reproduced and fixed: Git no longer downloads anything during the assessment |
| Searching a folder showed lines from a file with a secret; the verifier was told to open those files | Fixed |
| A fake audit folder, from another user or inside the project, was accepted | Fixed |
| A file name with a line break became an instruction to the auditor | Fixed: it is left out and counted |
| An interrupted audit could release a file with a secret in the next one | Fixed |
| A second audit refused the `.veteran-audit` folder | Fixed |
| A null `same_defect` brought the step down; a scoped package lost its name; a quote accepted a similar path | Fixed |
| The project's `.gitleaksignore` and `.semgrepignore` hide findings | **In part:** the report now declares the files, but the suppression still applies |
| Checks never ran together | `make check`, on the computer. There is no CI |
| Private key in `tests/test_masking.py` | False alarm: it was test text. It was assembled in pieces |
| Missing `samples/` and `assets/` folders | False alarm: the copy did not have them |

The report summary counted 7 high findings and listed 5, because the model wrote the count. The program now counts them.

### What `claude-security` found (2026-12-31)

Two scans, on two accounts, on the copy from before the fix above. **Neither finished:** one was interrupted at 5 minutes, with 696 thousand tokens; the other hit the usage limit after 27 minutes of work. The 78 candidates and 143 of the 155 votes were saved on disk. They were checked against the code, without a new scan. That is why it is optional, and runs only if the person asks.

**Reproduced with the real tools, before fixing:**

| Finding | Status |
|---|---|
| Semgrep calls Git, and the project's `.git/config` ran a program. The previous fix did not cover this path | Fixed: the Git limits apply to the external tools |
| Trivy contacted the server chosen by the project's `pom.xml` | Fixed with `--offline-scan`; OSV-Scanner got `--no-resolve`, and no longer sees indirect dependencies of projects without a lockfile |
| A 2,100-letter text froze the secret masking for 15 seconds. The scan had dismissed it as harmless | Fixed: every repetition has a limit |

**Checked by reading and fixed, with a test:**

- On Windows, a `git.exe` inside the project could be executed. Now only the PATH folders count. **Not tested on Windows.**
- An auditor could erase another's answer, or grade a pillar that was not its own.
- The verifier could refute a finding it did not receive.
- If the reading guard failed, the reading went through. Now it is denied.
- A symlink in the project entered the reading list; `.ENV` opened `.env` on macOS.
- The project's `core.worktree` changed the report folder.
- A remote image, HTML and comments took effect inside the report.
- Download: child processes went on after the stop, empty files did not count toward the limit, and `.netrc` was read before the person's yes.
- The report did not say what was left out. `latest.py` was treated as a test.
- Two repositories with similar names shared the same report.

**Not fixed, and why:**

- `.gitleaksignore` and `.semgrepignore`: the tools have no stable option to ignore them. The report declares the files.
- `trivy:ignore` comment and a lockfile ignored by Git: they still hide findings, and the report does not warn.
- An auditor can read the project of another audit opened by the same person.
- `CLAUDE.md` in a subfolder: Claude Code is what loads it. It is in the README.

**Checked after the fixes:** the 17 defects in Claude Code, and the install from the local folder, in an empty profile: validation without warnings and an installed copy equal to the project. After publication, the install from GitHub was tested in the same way, with the same result.

**To improve:** in this trial, the missing `USER` in the Dockerfile appeared in three findings, one from each source. The report says in one of them that it is the same defect, but the count is higher than it should be (RF12).

### Kaggle (2026-12-31)

Private notebook with two T4 cards (30 hours a week) and internet. With the phone verified, it refused the cards: "Your account is too new to use accelerators". No audit ran there. It stays as an option for those without a card. The same model did 264 tokens per second on the RTX 5090.

### From Python to Rust (2027-01-01)

Everything was ported part by part, and the Python version was only removed after both gave the same answers.

| Proof | Result |
|---|---|
| 174 complete audits in both versions, with the same answers from the agents, over the samples, real packages and a hostile project | No difference in the replies, the files or the reports |
| 4,000 random requests to the reading guard | No door opened that Python closed; 146 were closed that Python left to others or allowed |
| 6,000 texts with false secrets | The same masking |
| Calls to the four external tools, with fake programs | The same arguments, environment and folder |
| 28 protections turned off, one at a time | The tests notice all of them; 8 had no test of their own, and now have one |
| `flawed-shop`, in Claude Code | 17 of 17, 2min13s, US$ 0.75 |
| `old-payroll`, in Claude Code | 11 of 11, 2min20s, US$ 0.76 |
| `sound-ledger`, in Claude Code | No critical or high finding, 1min24s, US$ 0.46. One medium finding was reproduced: when the commit fails, the transfer stayed pending and could be saved later. Fixed after this run, with a test |

- **What got lighter:** each hook went from 24 ms to 2 ms, and the steps of an audit run about ten times faster. The time and the cost of the models are the same.
- **What changed on purpose:** the home of another user (`~name`) and paths that are not UTF-8 are refused, and a failure of the disk becomes an explained error.
- **What was lost:** macOS and Windows, which had never been tested, stay out until there is a program built and tested there.
- The four external tools were not installed in these runs, and the local model was not measured again.

## Risks

| Risk | Response |
|---|---|
| False alarms destroying trust | Mandatory evidence, refutation and a well-made project in the tests |
| High spending on a large project | Confirmation first, depth and reading limit |
| `claude-security` changing | Optional partner; if it fails, it becomes a declared gap |
| Scope growing without end | What is "may" waits for the first version |
| Similar plugins existing | Do the whole better and show it with real examples |
| Support for an untested system | Declare only what was tested |

## Last of all, the language

**Chosen:** Rust, since 2027-01-01. The program is a single static file of 3 MB, which goes with the plugin: whoever installs it needs no interpreter, compiler or package. The price is one program for each system, and today there is only the one for Linux x86_64.

**Before:** the first version was in Python 3.9, with only the standard library. It worked on any system with the interpreter, but each hook took 24 ms just to start, at every file read.

## Cristian's decisions (2026-12-31)

1. **Name:** Veteran Audit.
2. **Language:** Rust. Python was the choice of the first version, until 2027-01-01.
3. **Public planning:** these documents are published with the plugin.
4. **First version:** the items marked **D**.
