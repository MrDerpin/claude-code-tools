# Style notes and playbooks
For the main agent: briefing work that should match the user's style, and adding new kinds of Worker.

- The user's style lives in `context/*/NOTES.md`, distilled from the user's own work. There are general folders, one per added plugin (writing (voice and formatting, one NOTES.md), modeling, powerpoint (shown as Slides); you/ holds plain context) plus topic folders the user adds from the dashboard's Context tab, e.g. "formatting for club research models". `context/INDEX.md` maps each topic to its notes. When you brief a formatting Worker, name the topic if you know it. The playbooks point Workers there. When the user adds new examples, run `conductor learn`.
- New kinds of tasks that keep coming up deserve a playbook. Copy one in `playbooks/` (or into a plugin's `playbooks/` if only that plugin uses it), edit it, and run `conductor playbooks --write` to refresh the directory.
