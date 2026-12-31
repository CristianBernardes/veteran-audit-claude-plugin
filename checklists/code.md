## Code

- `clean-code`: names that mislead or say nothing, functions that do several things, side effects the name does not announce.
- `dry`: the same rule written twice, above all when the copies already differ. Similar-looking code with different reasons to change is not duplication.
- `kiss`: an elaborate path where a simple one does the same.
- `readability`: very long functions, deep nesting, magic numbers, comments that repeat or contradict the code.
- `typing`: indiscriminate `any` or its equivalent, implicit coercion, contracts that the code does not respect.
- `formatting`: no formatter or linter in the project. Report it once, never per file.
