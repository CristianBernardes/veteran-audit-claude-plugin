# 1. Vision and scope

## The problem

Anyone who receives a project (inherited, bought, from a colleague or their own) needs an answer: **can I trust this code, and where do I start fixing it?**

Today the answer is scattered. One tool looks for passwords, another for vulnerable dependencies, another reviews SOLID, another reviews only what changed. Each has its own format, and none says what to do first.

## The proposal

One command assesses the whole project against engineering pillars and security, and delivers **one** short document: what is wrong, where, why it matters and what to fix first.

## Who it is for

| Profile | What they want |
|---|---|
| Developer who inherited a system | Understand the risks before touching it |
| Technical lead | Prioritize technical debt with evidence |
| Owner of a small project | Know if there is anything serious, in plain language |
| Anyone about to adopt an open library | Assess the repository by URL before depending on it |

## What already exists and where we fit

We do not reinvent the wheel: we call what is good and combine the results.

| Already exists | What it does well | How we use it |
|---|---|---|
| `claude-security`, Anthropic's official plugin | Deep search for vulnerabilities, with independent verification | Optional partner, only when the person asks |
| Gitleaks, Semgrep, OSV-Scanner, Trivy | Secrets, insecure patterns, dependencies, containers | They run if installed; if not, we suggest installing them |
| Review plugins (SOLID, DRY, architecture) | Each covers part of the pillars | Inspiration for ideas, without copying code or text |

**What sets us apart:** quality and security in the same report, a local project or a URL from any Git server, in the person's language, with clear priorities and controlled token use.

The `claude-security` license is proprietary. We may call it and read its result, but we may **not** copy, adapt or redistribute any part of it. The README must say that we have no affiliation with Anthropic.

## Out of scope

- Fixing the code. The plugin assesses and recommends; the decision belongs to the owner.
- Running the assessed project, installing its dependencies or attacking a live system.
- Guaranteeing that a project is secure. No finding is not proof of security.
- A score from 0 to 100. Models vary between runs, and an exact number would suggest a precision that does not exist.
- CI integration, a web dashboard and pull request comments. They may come later, if someone asks.

## How we will know it worked

1. It finds the defects planted in the test projects, without inventing others.
2. Every finding points to a file and line that exist.
3. The report never appears in the `git status` of the assessed project.
4. Someone who has never seen the plugin installs it and gets their first report using only the README.
