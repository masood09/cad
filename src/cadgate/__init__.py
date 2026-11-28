"""The Check Gate: regenerate a Part, measure it, and decide whether it is Print-ready.

A Part is parts/<slug>/{part.py, spec.toml, brief.md, print-log.md}. Everything this
package writes lands in build/<slug>/ and is a Derived Artifact: regenerable, disposable,
never hand-edited. `cadgate check` exits 0 only when the gate passed — that exit code is
the definition of Print-ready (GLOSSARY.md).
"""

__all__ = ["__version__"]

__version__ = "0.1.0"
