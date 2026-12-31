## Confirm

Use one AskUserQuestion call. Add this question only if the skill `claude-security:claude-security` is available: run it too, for a deeper security search that spends more tokens and asks its own confirmation. If it is not available, mention once that `/plugin install claude-security@claude-plugins-official` adds it, and go on.

## Audit

If claude-security will run, add `--partner` to `AUDIT plan`.

Run `AUDIT scan "<run>"` in the background, with a timeout of 10 minutes. Then start one `veteran-audit:auditor` for each assignment, all in a single message, with its `model` and the prompt `Assignment: <file>`:

- without claude-security, use `run_in_background: false`. They still work at the same time, and the audit stays in one turn, which keeps its permissions;
- with claude-security, use `run_in_background: true` and call its skill right after, asking for a scan of the whole project at that path. Never answer its confirmation for the person.

The agents' answers are saved by themselves, so do not repeat them. If an agent fails because of a limit or because its model is not available, start it once more with the model `opus`. If it fails again, go on.

When claude-security ran, add `--partner-results "<file>"` with its `.jsonl` to `AUDIT merge`.

## Verify

Start one `veteran-audit:verifier` with the prompt `Assignment: <verify_file>`.
