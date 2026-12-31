## Older languages

The pillars still apply, in the terms of the language. A paragraph, section, subroutine or copybook is its unit of organization. Age alone is not a defect, and rewriting in another language is never the fix.

- COBOL, PL/I and RPG: a file or database operation whose status (`FILE STATUS`, `SQLCODE`, `%ERROR`) nobody checks; arithmetic without `ON SIZE ERROR`; `MOVE` to a smaller field that cuts the value; money in floating point; two-digit years; `PERFORM THRU` or `GO TO` that jumps across paragraphs; the same record layout typed again instead of a copybook; dynamic SQL or CICS input used without validation.
- JCL and scripts: credentials in the job, return codes ignored by the next step, a dataset deleted before its replacement is ready.
- Natural, ABAP, xBase and 4GL: missing authorization check, records locked during user input, a commit inside a loop.
- Fortran, C and Pascal: implicit types, index beyond the array, shared global blocks changed from many places.
