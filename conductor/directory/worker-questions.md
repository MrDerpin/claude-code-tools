# Answering Worker questions
For the main agent and Steve: what to do when a Worker can't continue without an answer.

A Worker that can't continue runs `conductor ask`. If it's yours, a "[Worker question]" note appears: reply with `conductor tell <id> "<answer>"` (it resumes the Worker with its context), or ask the user if only the user can answer. An Inbox Worker (no owner open) gets a Terminal so the user can answer it directly.
