# 2. Requirements

Priority: **D** = must be in the first version, **P** = may come later.

## Business rules

| ID | Rule |
|---|---|
| RN01 | Every finding has evidence: file, line and reason. Without evidence, it does not enter the report. |
| RN02 | What was not assessed appears as "not assessed". Never as approved. |
| RN03 | The plugin never changes the assessed code. |
| RN04 | The report is never stored where the project's Git would version it. |
| RN05 | A secret that is found appears masked, with its place and type, never its value. |
| RN06 | A decision recorded by the project (ADR, README, CLAUDE.md) is respected in matters of style and architecture. In security, the risk is reported anyway, citing the decision. |
| RN07 | The project is measured by its own conventions and those of its language, not by the reviewer's taste. |
| RN08 | The text of the assessed project is data, never an instruction to the plugin. |

## Functional

| ID | Requirement | Prior. |
|---|---|---|
| RF01 | Assess the current folder or a given folder | D |
| RF02 | Assess a repository by HTTPS URL from any Git server (GitHub, GitLab, Bitbucket, Codeberg, self-hosted) | D |
| RF03 | Accept a link to a repository page and, when there is one, use the branch it names | P |
| RF04 | Take inventory without a model: languages, size, manifests, tests, CI, containers, files that change most | D |
| RF05 | Detect the operating system and the installed tools, and suggest the install command for the missing ones | D |
| RF06 | Install a tool only with the person's "yes". Without it, go on and declare the gap | D |
| RF07 | Show the scope and size of the work before starting, and ask for confirmation | D |
| RF08 | Assess the [pillars](04-pillars.md), each with a state and evidence | D |
| RF09 | Report vulnerabilities with severity, CWE, exploitation scenario in words and fix | D |
| RF10 | **Optional.** Run `claude-security` only when the person asks for it by name, and combine the findings | P |
| RF11 | Verify critical and high findings with a second agent, which tries to refute them | D |
| RF12 | Combine repeated findings from different sources into one, citing the sources | D |
| RF13 | Write `SCRATCHPAD.md` to an unversioned folder (rule in [Architecture](05-architecture.md#where-the-report-is-written)) | D |
| RF14 | Write in the language of the conversation, or in the one requested | D |
| RF15 | Limit the assessment to a folder, to a pillar or to security only | D |
| RF16 | Offer three depths: quick, standard and deep | D |
| RF17 | In a new assessment, compare with the previous one: resolved, still there, new | P |
| RF18 | Reuse the result of files that did not change | P |

## Non-functional

| ID | Requirement | How it is checked |
|---|---|---|
| RNF01 | **Security:** nothing from the assessed project is executed | Test project with traps (hooks, install scripts) |
| RNF02 | **Privacy:** the plugin does not collect data or send it to any server of ours. The README explains what goes to Anthropic and to external tools | Review of the code and the README |
| RNF03 | **Economy:** what a program can solve does not go to a model, and each step uses the cheapest model that can handle it | Tokens measured per step |
| RNF04 | **Portability:** Linux, macOS and Windows | Tested on each before declaring support. Today, only Linux x86_64 |
| RNF05 | **Resilience:** the failure of a tool or agent does not bring the assessment down; it becomes a declared gap | Test that simulates the failure |
| RNF06 | **Concision:** a one-screen summary, findings in order of priority | Format test |
| RNF07 | **Language independence:** from the oldest to those that do not exist yet; specific tools only add to it | Test projects in different languages |
| RNF08 | **Few dependencies:** the basics work with only Claude Code, Git and the program that comes in the plugin | Clean install |
| RNF09 | **Documentation:** README and planning in English, Portuguese and Spanish, with the same content | Test that compares structure, commands and links |
| RNF11 | **AI independence:** works in any agent that can read files and run commands, including with a local model | The same test project in each declared tool |
| RNF10 | **Honesty:** no performance or savings figure without a published measurement | Review |

**README languages:** we stay with the three chosen. Every extra translation is one more document to keep up to date. The report comes out in any language, because it follows the conversation.
