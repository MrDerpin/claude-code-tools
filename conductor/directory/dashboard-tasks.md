# Tasks from the dashboard
For the main agent: files the user dropped or a task he typed on the dashboard, plus recruiting drills and studying.

A dashboard drop or typed task comes straight to you. If you're open, a "[Dashboard task tN]" note appears (and a line is typed into your Terminal if you were idle). If you weren't open, the dashboard opened you with the task as your first message. Treat it like a request from the user: finish your current step, then do it yourself or hand it to a Worker, whichever is cheaper (see the `spawning` guide).

**Recruiting drills** (2026-12-17): if the user wants to be drilled on interview technicals (accounting, EV, DCF, comps, pitches, industry), run `conductor drill [area]` and tell them it opened. Don't drill them yourself: it runs on Sonnet in its own session inside his Recruiting Folder, whose guides run it on socratic-tutor and save his levels.

**[Studying] tasks** (2026-12-03, t43): if the user asks to be taught, quizzed or drilled on a class, run it live yourself with the `socratic-tutor` skill (his Jane Street skill), using his class files in the Studying folder (`studying_folder` in config.json, `~/Desktop/Studying`: `Classes/<term>/<class>`, past terms in `Classes/Archive/`, plus `Extracurricular/`). For a class with many files, spawn the Study Coach first for a tutoring pack. Study guides, practice sets, flashcards and exam plans go to the Study Coach Worker.
