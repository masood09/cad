# CAD-as-code for Bambu Lab P2S printing

A single context: parts are described in plain words, written as parametric geometry
source, checked against what was asked for, and handed off to a slicer by hand.

## Language

**Part**:
A single printable thing, identified by its **Slug**, made of one **Part script** and one
**Spec**.
_Avoid_: model, object, design, print, component

**Part script**:
The Python source that constructs a **Part**'s geometry from its **Spec**.
_Avoid_: model, script, notebook

**Spec**:
A **Part**'s file of requested numbers, edited directly by a human or an agent. The only
source of expectations for the **Check Gate**.
_Avoid_: params, config, settings, parameters

**Slug**:
A **Part**'s short, stable name. Doubles as its directory name and the stem of every
**Derived Artifact**.
_Avoid_: id, filename, title

**Derived Artifact**:
A regenerable output of a **Part** — a **Print File**, renders, a **Report**, the mesh a
**Preview** shows. Disposable, never hand-edited, and reconstructible by **Regenerate**.
_Avoid_: build output, export, asset

**Regenerate**:
Rebuild every **Derived Artifact** of a **Part** from its **Part script** and **Spec**.
_Avoid_: build, run, export

**Print File**:
The **Derived Artifact** whose destination is a slicer: a 3MF, carrying its own units. The
only artifact that leaves the repo and is held by a machine.
_Avoid_: mesh, model, gcode, STL

**Print Orientation**:
A **Part**'s declared relationship between its own axes and the build plate. The
**Check Gate** and every **Named View** are evaluated against it.
_Avoid_: pose, alignment, rotation

**Check Gate**:
The named set of checks run against a **Part**, comparing measured values against its
**Spec**.
_Avoid_: validation, lint, QA, test

**Print-ready**:
A **Part** whose **Check Gate** passed. Not a claim that its **Print File** will print
well — the **Check Gate** cannot make that claim.
_Avoid_: valid, good, done

**Verdict**:
The outcome of one **Check Gate** run: PASS, FAIL or INCONCLUSIVE. Only PASS makes a **Part**
**Print-ready**, and INCONCLUSIVE is never a pass. A **Report** carries exactly one.
_Avoid_: result, status, outcome

**Report**:
What one **Check Gate** run produces: measured values, pass or fail per check, and which
checks were deliberately not run.
_Avoid_: log, results, summary

**Named View**:
One of a fixed, ordered set of camera angles used to produce renders, so two renders of
the same **Part** are comparable.
_Avoid_: angle, view, screenshot, thumbnail

**Preview**:
A coloured, shaded view of a **Part** that a human can turn and zoom in a browser. For
looking at, never evidence: neither the **Check Gate** nor a **Model**'s review uses it, and
it is not a **Named View**.
_Avoid_: render, viewer, 3D view, visualisation

**Part listing**:
Every **Part** in the repo with its last **Verdict** (or that it has none) and whether it has a
**Preview**: what the **Preview** page reads. Like a **Preview**, never evidence.
_Avoid_: index, manifest, catalogue

**Spec Tolerance**:
How far a measured value may depart from the **Spec** before a **Check Gate** check fails.
_Avoid_: tolerance, slack, accuracy

**Minimum Wall**:
The thinnest solid feature treated as printable on the target printer.
_Avoid_: thickness, thin wall

**Build Envelope**:
The volume the target printer can produce inside, used as a limit. A constraint, not a
connection: nothing in this repo talks to the printer.
_Avoid_: print bed, build plate, printer API

**Dimension**:
A measured length of a **Part**, always in millimetres.
_Avoid_: measurement, size, extent

**Iteration**:
One pass of **Regenerate** then **Check Gate** within the attempt to make a **Part**
**Print-ready**.
_Avoid_: loop, pass, retry, run

**Print Log**:
A **Part**'s record of what happened when its **Print File** was actually printed. The only
evidence this context has about reality.
_Avoid_: notes, history, feedback

**Brief**:
A **Part**'s plain-words statement of what is wanted and why. Authored and maintained by a
**Model**, and accurate only once a human has reviewed it.
_Avoid_: prompt, description, requirements

**Model**:
The LLM driving an **Iteration**. Never the geometry source — that is a **Part script**.
_Avoid_: LLM, AI, agent, bot

**Brief Review**:
A human approving a **Brief** before any **Regenerate** happens. No **Brief Review**, no
geometry.
_Avoid_: sign-off, approval, checkpoint

**Frozen Spec**:
A **Spec** that carries a **Print Log** entry, and whose numbers only a human may change.
Evidence a **Model** does not have outranks its judgement.
_Avoid_: locked, protected

**Interface**:
A **Part**'s named set of **Dimension**s that other **Part**s mate against. A **Part** may
import an **Interface** from another **Slug**; cycles are not allowed.
_Avoid_: connection, shared params, dependency

**Shell**:
A deliberate hollow wall inside a **Part**. **Minimum Wall** applies to a **Shell**,
not only to the outer solid.
_Avoid_: hollow, cavity, infill
