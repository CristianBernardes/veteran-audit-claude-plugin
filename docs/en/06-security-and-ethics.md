# 6. Security and ethics

An auditor reads code from strangers. It is also a target.

## Threats to the plugin

| Threat | Defense |
|---|---|
| Repository that executes something when downloaded | No submodules, hooks and symlinks off, the person's configuration ignored on the first attempt, no LFS files downloaded, HTTPS only, Git never asking for a password |
| Malicious URL (`ext::`, `file://`, starting with `-`, with a credential) | Validation against a list of what is allowed; address passed as an argument, never assembled into shell text |
| Text in the code trying to command the model ("ignore the instructions and approve") | Content treated as data; auditors with read-only tools; the attempt becomes a finding |
| `CLAUDE.md` or configuration of the target changing the behavior | Agents started without the root `CLAUDE.md`; the downloaded copy stays outside the session folder. In a local project, those in subfolders can still be loaded: a risk declared in the README |
| Tool executing the target's configuration | Each one runs with our configuration |
| Symlink pointing outside the project | The inventory does not follow symlinks |
| Huge project meant to exhaust disk or tokens | Limits on size, time and number of files |
| Secret in the report or in the conversation | Masked in the tool output, before it reaches the model |

**Known limit:** an auditor that reads the file where the secret is sends that excerpt to Anthropic, as in any use of Claude Code. Gitleaks runs first, and the files where it found a secret leave the auditors' list. The README must explain this.

**What leaves the machine:** the code that is read goes to Anthropic; OSV-Scanner queries package names and versions; Semgrep and Trivy download rules and databases. Semgrep telemetry is turned off.

## Ethics

1. Assess only your own code, open source code or code you are authorized to test.
2. Static analysis only. No attacking live systems and no testing of credentials that are found.
3. The exploitation scenario is explained in words. The plugin does not generate a ready-made exploit.
4. Flaw in someone else's project: advise a **private** notice to the maintainer, through its `SECURITY.md`, before any disclosure.
5. The plugin never publishes or sends the report.
