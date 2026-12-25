# Gemini adapter

Follow [AGENTS.md](AGENTS.md), [Conductor](conductor/index.md) and the selected
work package. Load the relevant source and evidence through the existing context
resolver; a generated packet does not grant authority or prove execution.

The official Conductor plugin source is pinned at `.agents/plugins/conductor`.
Ponytail is pinned at `.agents/plugins/ponytail`. In an existing checkout, run
`git submodule update --init -- .agents/plugins/conductor .agents/plugins/ponytail`.
Your client controls plugin activation.

Keep one policy and readiness authority. Do not create a separate Gemini plan,
scheduler or completion ledger.
