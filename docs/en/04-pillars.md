# 4. Pillars

Origin: the quality standards that Cristian applies to their own systems, rewritten to apply to any project. Internal rules of those systems were left out.

## State of each pillar

| State | When |
|---|---|
| Meets | It was examined and there is no relevant finding |
| Partly meets | There are localized findings |
| Fails | The problem repeats or reaches the core of the system |
| Not assessed | Reading, a tool or context was missing; the reason is given |

## What we look for

| Group | Pillar | Concrete sign |
|---|---|---|
| **A. Architecture** | SOLID | Class with different reasons to change; rule tied to an infrastructure detail |
| | Design patterns | Pattern with no problem to justify it, or a classic problem solved by improvising |
| | YAGNI | Abstraction with a single use, option nobody uses |
| | Separation of concerns | Database query in the screen, business rule in the controller |
| | Domain | The same business rule scattered over several places |
| | Consistency | Two ways of doing the same thing for no reason |
| **B. Code** | Clean code | Misleading name, function that does several things |
| | DRY | Duplicated rule that has diverged or will diverge |
| | KISS | Complicated path where a simple one exists |
| | Readability | Giant function, nested condition, magic number |
| | Typing and contracts | Indiscriminate `any`, implicit coercion, contract not respected |
| | Formatting | No formatter or automatic check |
| **C. Robustness** | Error handling | Swallowed error, integration failure not handled |
| | Performance | N+1, query without a limit, repeated work |
| | Dependencies | Abandoned, duplicated or unused |
| | Compatibility | Unsupported version, broken public contract |
| | Logs and observability | Failure without a trace, sensitive data in the log |
| **D. Confidence** | Tests | Critical rule without a test, test that checks nothing |
| | Protection against regression | Disabled test, check ignored in the pipeline |
| | Responsible refactoring | Dead code, half-finished migration |
| | Documentation | Install instruction that does not match the code |
| | Recorded decisions | Code that contradicts the written decision |
| **E. Security** | Security | Injection, authorization flaw, exposed secret, weak cryptography, insecure configuration, vulnerable dependency |

## Severity

| Level | Meaning |
|---|---|
| Critical | Exploitable now, or data loss and corruption |
| High | Likely failure in real use, or exploitable under a common condition |
| Medium | Hinders maintenance or fails in a specific case |
| Low | Localized improvement |

A style pillar never goes above **medium**. If the style problem causes a proven defect, the finding goes to the pillar of the defect. This keeps a variable name from competing for space with SQL injection.
