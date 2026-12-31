# 8. Technical trials (phase 1)

Done on 2026-12-31, on Linux, with Claude Code 2.1.358, Git 2.43.0 and `claude-security` 0.13.1, on made-up projects.

| # | Question | Status |
|---|---|---|
| 1 | Does our command start `claude-security` and go on with the pillars? | **Yes**, with the person's confirmation |
| 2 | Does it assess a folder outside the session? | **Yes**, with the person's approval |
| 3 | Does `omitClaudeMd` ignore the `CLAUDE.md` files in subfolders? | **No**, according to the documentation. The practical test was inconclusive |
| 4 | What happens without access to a model? | **Answered.** It depends on the reason for the block |

## 1. Running together with `claude-security`

- Our skill managed to start an auditor in the background and then call its skill.
- It **refused the cost confirmation written by our skill**. It accepts only the person's. That is correct, and we will not work around it: there will be two confirmations, ours and its own.
- It requires the *Dynamic workflows* feature. Without it, the scan does not start; turned on just for that session, it worked.
- Its recipe keeps the session waiting until the scan ends. That is why our auditors need to start **before** calling it.

### Full scan

Cristian ran and confirmed the scan on a two-file project with planted flaws, at `low` effort and with Sonnet.

| Measure | Result |
|---|---|
| Planted flaws | Command and SQL injection, both found |
| Extra finding | Order lookup without authentication, which is valid |
| Pillar auditor | Found the swallowed error and the repeated formula with magic numbers |
| Time | About 2 minutes for the scan and a little over 3 in total |
| Agents | 11, counting ours |
| Tokens generated | About 31 thousand: 25 thousand from the agents and 6 thousand from the session |
| Tokens reread from cache | About 1.5 million: 1.2 million from the session alone |

What this teaches:

- **The same defect came from both sources.** The auditor pointed to line 12 as "a name with an apostrophe breaks the query", and the partner as SQL injection. Combining repeats (RF12) is needed from the first version, and comparing titles is not enough: the line is the main clue.
- **The session spends by rereading context while it waits.** Our command must reach that step with little context.
- **Its JSONL is enough for the integration:** it brings severity, confidence, file, line, CWE, scenario and fix.

**Limit of the test:** the project is so small that the auditor finished before the scan began. The two working at the same time, on a larger project, will be observed in phase 3. These numbers do not predict real projects.

## 2. Target outside the session folder

- Its script refused the external target and asked for the person's approval to continue.
- Its report stays in the folder where the session started, in a directory that ignores itself. It meets RN04.
- In the full scan, the target was left intact, and the `git status` of both folders stayed clean.

## 3. Instructions of the assessed project

- The planning assumed that `omitClaudeMd` was enough. **It was wrong:** the documentation says that the `CLAUDE.md` of a subfolder is still loaded when the agent reads files in it.
- In the test, no agent saw the planted instructions, but the control, which should have seen them, did not see them either. The test proves nothing.
- **Decision:** trust the documentation, which is the worst case. The copy downloaded by URL stays outside the session folder, where this loading does not apply. In a local project, the risk exists and will be declared.

## 4. Model unavailable

| Reason | What happened |
|---|---|
| Blocked by `availableModels` | The agent ran on the session model, without failing |
| Account without credit for the model (Fable) | The agent **failed**, with no automatic switch |

**Decision:** if the agent fails because of a limit, repeat once on `opus`. If it fails again, it becomes a declared gap. Fable is never mandatory.

## Extra: downloading a repository safely

| Test | Result |
|---|---|
| Hook from the person's repository template | Ran in the control; did not run with `core.hooksPath=/dev/null` |
| Symlink to `/etc/passwd` | Became an ordinary text file with `core.symlinks=false` |
| `file://` and `ext::` addresses | Refused with `GIT_ALLOW_PROTOCOL=https` |
| Nonexistent repository | Failed without waiting for a password |
| GitHub and GitLab | Downloaded with a clean configuration. On Codeberg and Bitbucket, only the lookup was tested |
| `.docs/` with an inner `.gitignore` of `*` | Did not appear in `git status` or enter with `git add -A` |

**Problem found:** anyone who configures Git to replace HTTPS with SSH (`insteadOf`) would have even public repositories blocked. **Decision:** the first attempt ignores the person's configuration. If it fails, the plugin asks whether the repository is private and only then uses the person's configuration and credential.
