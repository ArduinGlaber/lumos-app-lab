# Lumos App Lab agent instructions

Before every development, modification, recovery, or validation task:

1. Read `docs/learning-log.md` for the human-readable incident history.
2. Read `lab/knowledge/lessons.json` and run `python3 lab/knowledge/load_lessons.py --area all` (or the relevant areas) before planning changes.
3. Apply relevant active lessons; treat closed lessons as historical evidence, not active rules unless a regression reopens them.
4. For every new failure or meaningful discovery, investigate the root cause, classify the responsible layer, record evidence and a reusable rule, add or update a regression test where appropriate, and update both the human log and machine-readable catalog.
5. Do not mark a lesson closed until a regression test passes in a run linked from the entry.
6. Keep run evidence, build outcome, test outcome, artifact availability, and validation scope distinct.
7. Never claim Graphify was run unless the tool was actually available and executed.

GitHub Actions must load the relevant machine-readable lessons into the job summary before running the corresponding checks. The catalog is versioned with the repository; it is not ChatGPT account memory and is not automatically injected into unrelated chats.

## Governing mission

Read `docs/mission-charter.md` before making architectural or product-direction decisions. It is the source of truth for Lumos App Lab's mission and permanent constraints.

Keep implementation focused on the actual factory capabilities the charter requires. Prefer the smallest working, reusable solution over extra abstractions, frameworks, process layers, documentation or tests that do not materially advance or protect those capabilities. Do not build scaffolding merely to demonstrate that scaffolding exists.

Do not optimize the lab around Field Notes, Hello Lumos, WhatsApp Messenger or any other client project. Treat reference apps as evidence only; prioritize making the lab independently able to create and modify unrelated applications across supported technology stacks.

For each proposed change, be able to state which real capability gap it closes and how that capability will be verified. If it does not close or protect a material gap, do not add it.
