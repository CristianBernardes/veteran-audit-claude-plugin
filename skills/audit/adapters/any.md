## Confirm

Ask in one message and wait for the answer. If nobody can answer, use the depth `standard`, and create the folder only if the request already allowed it.

If your model runs on the person's own machine, or has less than 100 thousand tokens of context, add `--small` to `AUDIT plan`. It makes more assignments, each one shorter.

## Audit

Every step prints `next`, the exact thing to do after it. `scan` can take minutes, so give it a long timeout.

Each assignment is one job. Its file explains everything, including how to deliver the answer:

- if you can start sub-agents, start one for each, with the prompt `Read <file> and do exactly what it says.` Use a cheaper model for the level `light` and your usual one for `medium`, if you can choose. With a model on the person's own machine, run one at a time;
- otherwise do them yourself, one at a time. Finish and deliver one before you read the next.

A job is done when `AUDIT check` prints `saved`. If one fails twice, go on.

## Verify

`verify_file` is one more job, done the same way. Use your strongest model if you can choose. If you verify your own findings, start again from the code, not from your memory of it.
