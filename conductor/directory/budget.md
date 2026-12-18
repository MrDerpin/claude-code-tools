# Budget modes
For the main agent and Steve: what `conductor budget` reports and how many Workers each mode allows.

`conductor budget` reads the real 5-hour usage window. The caps per mode come from `caps` in `config.json`.
- **CONSERVE** (85%+ used, or weekly limit near): at most 1 Worker, and only if it clearly saves tokens. Prefer doing it yourself or using Haiku.
- **NORMAL**: up to the normal cap of live Workers (`conductor budget` prints it), following the rules in the `spawning` guide.
- **BURN** (the last hour of the window with 25%+ unused): up to the burn cap. Unused allowance is lost at reset, so spend it on useful side work: a second proofread, a voice pass, a fact-check of every number, formatting polish, a deck tidy-up, research for the next step. Only useful work, never busywork.

`conductor spawn` refuses to go over the cap. `--force` overrides the budget cap, but only use that when it's clearly worth it. There's also a hard ceiling of 6 Workers shared by the main agent and Steve (`max_workers`), which nothing overrides. If you hit it, wait for a Worker to finish or kill one.
