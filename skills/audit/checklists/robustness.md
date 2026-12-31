## Robustness

- `error-handling`: swallowed errors, integrations without timeout or failure path, invalid states accepted, resources left open.
- `performance`: queries inside loops (N+1), unbounded queries, repeated work, heavy work on a request path.
- `dependencies`: abandoned, duplicated or unused packages, a package for something trivial.
- `compatibility`: runtime or framework versions out of support, a public contract broken without a version change.
- `logging`: failures that leave no trace, personal data or credentials in logs, noise that hides what matters.
