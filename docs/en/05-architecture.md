# 5. Architecture

## Flow

```text
 folder or URL
      |
 1. Prepare       program  validates the target; if a URL, downloads to a temporary folder
 2. Inventory     program  languages, size, central files, tools
      |
 3. Confirm       person   sees scope and depth, says yes or no
      |
      +-- 4a. Tools              program  Gitleaks, Semgrep, OSV-Scanner, Trivy
      +-- 4b. Auditors A to D    agents   pillars, in parallel
      +-- 4c. Security           auditor E, or claude-security if the person asks
      |
 5. Consolidate   program  checks file and line, combines repeats, masks secrets
 6. Verify        agent    tries to refute critical and high findings
 7. Write         session  SCRATCHPAD.md in the language of the conversation
 8. Protect       program  confirms that Git ignores the file, writes it and deletes the temporary copy
```

When the person asks for `claude-security`, auditors A to D start **before** it, because it occupies the session until it ends. It also asks for its own cost confirmation, and our plugin never answers for the person.

## Who does what

The criterion is the cost of a mistake: a mechanical task goes to a program, reading in volume to the intermediate model, hard judgment to the strongest.

| Step | Performed by | Reason |
|---|---|---|
| Inventory, consolidation, checking, protection | Program | Exact answer, without spending tokens |
| Summarizing manifests, configuration and documentation | `haiku` | High volume, little judgment |
| Auditors A to E | `sonnet` | Reads plenty of code with good judgment |
| Refuting critical and high findings | `opus` | Few items, expensive mistakes |
| Architecture overview, deep only | `fable`; if it fails, `opus` | Long reasoning about the whole |
| Conversation and report | Session model | Already has the context and the language |

- We use the aliases (`haiku`, `sonnet`, `opus`, `fable`), not fixed versions, to follow new releases.
- Fable stays out of the security part: the `claude-security` documentation warns that its safeguards may flag this kind of request and pass it on to Opus.
- `claude-security` chooses its own models: most of it runs on the session model.
- The distribution above is a hypothesis. Phase 4 measures and adjusts it.

## Token savings

1. **Program before model.** The auditor receives the list ready, and does not search for what to read.
2. **Reading priority.** First external inputs, authentication, money, data and the large files that change most. Generated files, minified files and bundled libraries stay out.
3. **Each file goes to few auditors.** Whoever assesses tests does not reread the database layer.
4. **Short, structured answer.** The auditor returns findings, not essays or long excerpts.
5. **Verification only where a mistake is expensive:** critical and high.
6. **No double work:** with `claude-security`, auditor E does not run.
7. **Isolated context.** The auditors do not inherit the conversation.

| Depth | Reading | Agents |
|---|---|---|
| Quick | Tools and central files | One general auditor and the verification |
| Standard | Priority files of each group | Auditors A to E and the verification |
| Deep | As much as possible, in batches | Those of standard, with more batches, and the architecture overview |

## Format of a finding

```json
{
  "pillar": "security",
  "severity": "high",
  "file": "src/orders.php",
  "line": 42,
  "title": "SQL query built with user text",
  "reason": "The 'search' parameter reaches the query untreated",
  "scenario": "Anyone who changes the parameter reads other customers' orders",
  "fix": "Use a bound parameter",
  "cwe": "CWE-89"
}
```

Code and field names are in English, because the project is international. The text follows the language of the conversation. The source is added by the program.

The auditor also sends `quote`, the exact copy of the line. The program looks for the excerpt in the file: if it does not exist near the given line, the finding is refused; if it is on a nearby line, the number is corrected. The text of the findings is written in English and translated only in the report.

### How repeats are combined

| Situation | What the program does |
|---|---|
| Same weakness (CWE), different sources, up to 3 lines apart | Combines them and cites the sources |
| Same line and same title | Combines them |
| Several advisories for the same package | They become one finding, because one update solves them all |
| Same line, different defects | Keeps both and marks the pair for the verifier to read the code |

The last rule exists because a line can have two real defects: in the technical trial, the same call had command injection **and** no time limit.

External tools are read through the SARIF format, which all of them export. From `claude-security` we read the JSONL, because its SARIF does not distinguish critical from high.

## Report

1. **Summary:** what the project is, the verdict in three lines and what to fix first
2. **Pillar table:** state and number of findings
3. **Findings:** by severity, with place, reason and fix
4. **Strengths:** what to preserve, also with evidence
5. **Coverage:** read, sampled, not assessed and missing tools
6. **Identification:** date, commit, depth and versions

## Where the report is written

1. **Project with Git:** looks for an existing, ignored notes folder, starting with `.docs`. Dependency, build and cache folders do not qualify, because they get deleted.
2. **There is no such folder:** proposes creating `.docs/` with an inner `.gitignore` containing `*`. The folder ignores itself, without changing any versioned file of the project.
3. **`.docs` exists and is versioned:** does not use it. Proposes another name.
4. **URL:** the same rule in the folder where the person is, in a subfolder with the repository's name.
5. **Folder without Git:** creates `.docs/` in the same way, so that it is protected from the start.

**Before** writing, it confirms with Git that the file will be ignored. If not, nothing reaches the disk.

**Existing `SCRATCHPAD.md`:** the plugin's part stays between its own markers, and only that part is updated.

## Core and adapters

Veteran Audit works with any AI that can read files and run commands. What is common stays in the core; what changes from one tool to another stays in the adapter.

| Subject | Core | `claude-code` | `any` |
|---|---|---|---|
| Model of each auditor | Asks for a level: light, medium, strong or strongest | Haiku, Sonnet, Opus and Fable | The tool chooses, if it can |
| Auditors | A task file with everything needed | Plugin agents, in parallel | Subagents or the session itself, one at a time |
| Delivery of the answer | Same JSON, same check | The hook saves it by itself | The agent writes the file and calls `check` |
| Reading only the project | Requested in the instructions | Enforced by a hook | Only requested, and the report says so |
| `claude-security` | Does not know it | Only if the person asks for it by name | Does not exist |

The `skills/audit/` folder follows the open Agent Skills standard and works on its own when copied.

For a local model or one with little context, `--small` splits the same amount of code into smaller tasks.

## Any language

The inventory recognizes code by exclusion: any text that is not a document, data, configuration or a key counts as code. This covers old languages, new ones and those that do not exist yet. Files without an extension, common on mainframes, are recognized by their content. Projects with old languages receive an extra list (`checklists/legacy.md`).

External tools do not cover every language. Where they do not, the assessment depends on reading alone.

## Structure

```text
.claude-plugin/     Claude Code manifest
agents/, hooks/     Claude Code adapter
skills/audit/       the core, which works on its own
  SKILL.md          the script to follow
  adapters/         how each tool asks, starts auditors and delivers answers
  instructions/     what the auditor and the verifier must do
  checklists/       what to look for in each group of pillars
  bin/              the program ready to run, one folder for each system
  settings/         configuration of the external tools
src/                the program, in Rust: steps.rs (steps), hooks/, contracts.rs (data format) and one module per subject
samples/            projects with planted defects and one well made
tests/              tests of the program
```

A single command, with arguments, instead of one command per pillar.
