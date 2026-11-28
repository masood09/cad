# The printer is a constraint, never a connection

The Bambu Lab P2S appears in this repo as numbers — a 256 × 256 × 256 mm Build Envelope and a
0.4 mm nozzle in `gate.toml` — and not as an integration. We decided against any printer API,
network call or slice automation because the interesting failures are physical (layer adhesion,
warping, a wall that looked fine and snapped), and the human holding the part is a better
instrument than any code we could write about the printer.

## Consequences

Slicing in Bambu Studio is manual. `just print-file <slug>` is the only command that produces a
Print File, it refuses unless the gate passed, and `build/*.3mf` is gitignored — a Print File is
a handoff, not a source file. The P2S's own smart features (automatic flow calibration, PA
residual compensation) stay available in the slicer, which is exactly why no print profile is
encoded here. Print results live in `parts/<slug>/print-log.md`, written by hand.
