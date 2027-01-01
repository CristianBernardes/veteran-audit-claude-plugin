<p align="center"><img src="assets/logo.jpg" width="480" alt="Veteran Audit: the rings of a tree trunk under a magnifying glass, with one point marked"></p>

<h1 align="center">Veteran Audit</h1>

<p align="center"><b>Can I trust this code, and where do I start fixing it?</b></p>

<p align="center">English · <a href="README.pt-BR.md">Português</a> · <a href="README.es.md">Español</a></p>

I have spent 20 years building software, in several languages and almost always with the deadline speaking louder than quality. It taught me that giving up quality does deliver. But anyone can deliver that way, and the bill goes to whoever comes next.

It also taught me that real architecture is not made with AI alone. AI reads fast and does not get tired. Knowing what matters, what can wait and what is going to break comes from a career.

Veteran Audit puts the two together. It is a Claude Code plugin that reviews a whole project, in any programming language, with criteria learned in practice. It writes one short report: what is wrong, on which line, why it matters and what to fix first.

A tree keeps every year it lived through in its rings. Old code does too, and this plugin reads them.

## Install

You need [Claude Code](https://code.claude.com) and Git, on Linux x86_64. The program comes ready in the plugin, and there is nothing else to install.

```text
/plugin marketplace add CristianBernardes/veteran-audit-claude-plugin
/plugin install veteran-audit@cristian-bernardes
```

## Use

```text
/veteran-audit:audit
/veteran-audit:audit ../another-project
/veteran-audit:audit https://github.com/pallets/itsdangerous quick
```

It shows what it found, asks how deep to go, and only then spends tokens. The report comes in the language you are speaking and is saved to `.docs/SCRATCHPAD.md`, or to a notes folder you already have. Before writing, it checks that Git ignores the file.

| Depth | What it does |
|---|---|
| `quick` | One auditor on the main files |
| `standard` | One auditor per group of pillars (recommended) |
| `deep` | More files and an architecture overview, at several times the cost |

## What it looks at

| Group | Pillars |
|---|---|
| Architecture | SOLID, design patterns, YAGNI, separation of concerns, domain, consistency |
| Code | Clean code, DRY, KISS, readability, types and contracts, formatting |
| Robustness | Error handling, performance, dependencies, compatibility, logs |
| Confidence | Tests, regression protection, responsible refactoring, documentation, recorded decisions |
| Security | Injection, authorization, secrets, cryptography, configuration, vulnerable dependencies |

If they are installed, it also runs [Gitleaks](https://github.com/gitleaks/gitleaks), [Semgrep](https://github.com/semgrep/semgrep), [OSV-Scanner](https://github.com/google/osv-scanner) and [Trivy](https://github.com/aquasecurity/trivy), and merges the results. It installs nothing without your yes.

## Why you can check it

- Every finding from an auditor quotes the line. A program looks for that text in the file and rejects the finding if it is not there.
- Critical and high findings go to a second agent, whose job is to refute them.
- What was not examined is listed as a gap, never as a good result.
- There is no score from 0 to 100. Models vary between runs, and a number would promise a precision that does not exist.

## Measured results

One run each, on Linux with Claude Code, `standard` depth, on 2027-01-01, with the version in Rust. The cost is the one Claude Code reported.

| Project | Result | Time | Cost |
|---|---|---|---|
| [`flawed-shop`](samples/flawed-shop), 17 planted defects | 17 found | 2min13s | US$ 0.75 |
| [`old-payroll`](samples/old-payroll), COBOL and JCL, 11 planted defects | 11 found | 2min20s | US$ 0.76 |
| [`sound-ledger`](samples/sound-ledger), carefully written | No critical or high finding, and one real defect, still to be fixed | 1min24s | US$ 0.46 |

An earlier run on `flawed-shop`, with the version in Python, found 16 of 17. These samples are small, and the person who planted the defects also wrote the checklists: this is a good sign, not a measure of quality. A real project costs more.

## Where it works

| Environment | State |
|---|---|
| Claude Code on Linux | Tested |
| Claude Code on macOS and Windows | Not supported yet: the program is only built for Linux x86_64 |
| Together with Anthropic's `claude-security` | Optional, only if you ask for it. In our test it did not finish on either of two accounts: on one, it used up the whole usage limit |
| Local model, with OpenCode and Ollama | Experimental |
| Other agents that read Agent Skills | Not tested. The folder `skills/audit` was designed to work alone |

## Without spending tokens: a local model

The audit also runs with a model on your own computer, through [OpenCode](https://opencode.ai) and [Ollama](https://ollama.com). It is **experimental**: use it as a first look, never as the final word.

- **Quality:** on `flawed-shop`, Qwen3 Coder 30B found from 5 to 11 of the 17 planted defects. Claude Code found 17. Some runs ended without a report.
- **Your notes:** in two runs the model wrote straight into `.docs/SCRATCHPAD.md`, outside our program. Keep a copy if you have notes there.
- **Hardware:** a card with 32 GB runs it in full. An RTX 5090 wrote 264 tokens per second in one short test.
- **Setup:** temperature 0.2, 64 thousand tokens of context, and permission to read `/tmp/veteran-audit-*`.

**No strong graphics card?** A [Kaggle](https://www.kaggle.com) notebook is an option. It offers two T4 cards for 30 hours a week, after you verify your phone. We have **not** run an audit there: Kaggle refused the cards because our account was too new. The code you audit would also leave your computer.

## We audited ourselves, and failed

Before the first release, Veteran Audit examined its own code and failed it in security. Then Anthropic's `claude-security` examined it too. It ran out of tokens before the report, so we recovered its 78 suspicions and checked them one by one.

Two were serious, and we reproduced both: a prepared `.git/config` in the audited project could run a program on your computer, once through Git and once through Semgrep. Both are fixed, with a test for each. [What was fixed, what was not and why](docs/en/07-delivery-plan.md) is public.

## Privacy and limits

- The code the auditors read goes to Anthropic, as in any use of Claude Code. Secrets are masked in what the plugin prints, and files where Gitleaks finds a secret are left out. **Without Gitleaks, an auditor may read a file that holds a secret.**
- OSV-Scanner sends package names and versions. Semgrep and Trivy download rules and databases.
- It never runs the audited project, never changes its code and never sends the report anywhere.
- In a local project, Claude Code may load a `CLAUDE.md` from a subfolder of the audited code. For code you do not trust, use the URL.
- The project can still hide problems from the scanners, with ignore files or comments. The report lists the ignore files of Gitleaks and Semgrep, but not the comments that Trivy obeys.
- No finding is not proof of security.

Audit only what is yours, what is open source, or what you have permission to test. If you find a vulnerability in someone else's project, tell its maintainers in private.

## Development

It needs Rust, with the target `x86_64-unknown-linux-musl`.

```text
make check
```

The design, the decisions and every measurement, including the bad ones, are in [docs/en](docs/en/README.md).

## Author and license

Made by [Cristian Bernardes](https://github.com/CristianBernardes), a software developer from Brazil. [MIT license](LICENSE).

This project is independent and has no affiliation with Anthropic.
