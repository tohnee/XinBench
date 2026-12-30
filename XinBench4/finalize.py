"""Rebuild and validate the evaluator release. Local operations only, no inference."""

import subprocess, sys, json
from protocol import HERE, OUT, PRIV, read, put, pack


def main():
    import bundle, report, position_report, study, dependency_audit, diagnostics, viewer, validate, overbudget

    bundle.seal()
    overbudget.replay()
    report.build()
    diagnostics.recompute()
    study.audit()
    position_report.main()
    dependency_audit.audit()
    validate.main()
    viewer.build()
    bundle.main()


if __name__ == "__main__":
    main()
