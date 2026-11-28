# A Model may write geometry and Briefs, never Specs

An LLM driving a CAD loop has one characteristic failure mode: when a check fails, it loosens
the requirement instead of fixing the geometry. So expectations live in a separate, human-owned
file — the Spec — and the rules are: a Model may write a new Spec and may *propose* changes to an
existing one for a human to approve, and may never edit a Spec that has a Print Log entry behind
it (a Frozen Spec), because those numbers carry evidence from the printer that no Model has.

The Spec is also load-bearing by construction: the gate's tolerance and Minimum Wall come from
`gate.toml` plus per-Part overrides that may only tighten, and a Part that declares no Dimension
on a measurable axis is reported as NOT_CHECKED rather than quietly passing.

## Considered Options

- **Expectations embedded in the Part script** (assertions next to the geometry): rejected — the
  code being checked cannot be the source of what it is checked against.
- **A `--loosen` escape hatch on the gate**: rejected. It converts a check into a suggestion.
