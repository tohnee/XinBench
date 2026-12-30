"""Only human ground truths are compared; no model score is inferred."""

import time, json
from bridge import BASE, V, source, sha
from external_run.dram import control


def main():
    folder = BASE / "dram"
    folder.mkdir(exist_ok=True)
    lock = source.load(source.dram.LOCK)
    source.verify_tree(source.dram.check_archive(lock), V / "v20/dram")
    metric = V / "v20/dram/drampyml/algorithms/metrics.py"
    tasks = []
    for i in range(10):
        t = time.monotonic()
        row = control(i, 1)
        row["seconds"] = round(time.monotonic() - t, 3)
        print(i, row, flush=True)
        tasks.append(row)
        (folder / "comparison.json").write_text(
            json.dumps(
                dict(
                    origin=lock["archive"],
                    metric_sha256=sha(metric.read_bytes()),
                    tasks=tasks,
                    depth=1,
                    model_score=None,
                ),
                indent=2,
            )
            + "\n"
        )


if __name__ == "__main__":
    main()
