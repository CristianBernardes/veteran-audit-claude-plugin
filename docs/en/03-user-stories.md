# 3. User stories

## H1. Assess my project
**As** a developer who inherited a system, **I want** to run one command in its folder, **so that** I know the risks before touching it. *(RF01, RF04, RF07, RF08)*

- **Given** that I am in the project folder, **when** I run the command, **then** I see languages, size, available tools and what will be assessed, before any large expense.
- **When** I confirm, **then** I get the summary in the conversation and the path of the report.
- **When** I refuse, **then** nothing is written.
- **Given** an empty folder or one without code, **then** I am told so and the assessment does not start.

## H2. Assess by URL
**As** someone about to adopt a library, **I want** to give its URL, **so that** I can assess it without downloading anything by hand. *(RF02, RF03, RNF01)*

- **Given** a public HTTPS URL, **then** the project is downloaded to a temporary folder, without submodules and without running anything of its own.
- **Given** a private repository, **then** the plugin asks before using the configuration and credential I already have in Git; it never asks for a token or password.
- **Given** a URL that is invalid, has an embedded credential or uses another protocol, **then** it is refused with the reason.
- **Given** the link to a repository page (after the first version), **then** the branch it names is used.
- **When it ends**, the temporary copy is deleted, even if something failed.

## H3. Not leak the report
**As** the owner of a closed repository, **I want** the report never to go into Git, **so that** I do not hand over my weak points. *(RF13, RN04, RN05)*

- **Given** that there is an ignored notes folder, such as `.docs`, **then** the report goes there.
- **Given** that there is none, **then** the plugin proposes creating `.docs/` already protected and waits for my "yes".
- **Before** writing, Git confirms that the file will be ignored. If not, nothing is written and I am told.
- **Given** that I already have a `SCRATCHPAD.md` there, **then** the text I wrote is preserved.

## H4. Work with what I have
**As** a Windows, macOS or Linux user, **I want** to know what is missing and how to install it, **so that** I get a better result without searching. *(RF05, RF06, RNF05)*

- **Given** that a tool is missing, **then** I see what it is for and the command for my system.
- **When** I do not want to install it, **then** the assessment goes on and the report says what was left uncovered.

## H5. Trust the findings
**As** a technical lead, **I want** evidence in every finding, **so that** I do not spend the team's time on false alarms. *(RF09, RF11, RF12, RN01)*

- Every finding has an existing file and line; a program checks this before writing.
- A critical or high finding went through a second agent. What it refuted does not enter the list.
- The same defect seen by two sources appears once, citing both.

## H6. Use the security partner
**As** a `claude-security` user, **I want** the two to work together, **so that** I have a single report and do not pay twice. *(RF10)*

- **Given** that I did not ask for it, **then** the plugin neither offers it nor suggests installing it: the audit is complete without it.
- **Given** that it is installed and I asked for it, **then** I am warned that it can use up a whole usage limit, it runs in parallel with the pillars and our security auditor does not repeat the search.
- **Given** that it asks for its own cost confirmation, **then** I am the one who answers.
- **Given** that it failed or stopped before the end, **then** the report declares that security was not examined.

## H7. Control the spending
**As** the person who pays for the tokens, **I want** to choose the depth, **so that** I decide how much to spend. *(RF15, RF16, RNF03)*

- I can choose quick, standard or deep, and limit it to a folder or pillar.
- The report says what was read in full, what was sampled and what was left out.

## H8. Read in my language
**As** a speaker of Portuguese, Spanish or another language, **I want** the result in the language of the conversation. *(RF14)*

- The report comes out in the language I wrote in. Code, paths and identifiers (CWE) are not translated.

## H9. See the progress (after the first version)
**As** a maintainer, **I want** to compare with the last assessment, **so that** I see what improved. *(RF17, RF18)*
