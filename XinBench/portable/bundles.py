"""Read-only receipt import. Submitted source remains JSON text, separate from every test environment."""

import json
import re
import sys
from pathlib import Path, PurePosixPath

H = Path(__file__).resolve().parent
sys.path.insert(0, str(H))
from replay import check, sha, verify

ANS = H / "code_answers.json"


def unique(pairs):
    obj = dict(pairs)
    check(len(obj) == len(pairs), "duplicate answer path")
    return obj


def relative(name):
    p = PurePosixPath(name)
    check(
        not p.is_absolute()
        and ".." not in p.parts
        and p.as_posix() == name
        and re.fullmatch(r"[a-zA-Z0-9_./-]+", name)
        and name != ".",
        "bad path",
    )
    return p


def records(freeze=False):
    lock = verify()
    answers = {} if freeze else json.loads(ANS.read_bytes(), object_pairs_hook=unique)
    out = {}
    for k, v in lock["records"].items():
        if v["kind"] == "qa":
            continue
        row = json.loads((H / "dataset" / (k + ".jsonl")).read_bytes())
        live = H.parent / "results" / v["stage"] / k / "receipt.json"
        if freeze or live.exists():
            receipt = json.loads(live.read_bytes())
            check(
                receipt["status"] == "complete"
                and receipt["answer_sha256"] == v["answer_sha256"],
                k + " receipt",
            )
            if freeze:
                answers[k] = receipt["answer"]
            check(answers[k] == receipt["answer"], k + " live")
        answer = answers[k]
        check(sha(answer.encode()) == v["answer_sha256"], k + " answer")
        if "patch" in row:
            expected = sorted(row["patch"])
            files = json.loads(answer, object_pairs_hook=unique)
        else:
            (target,) = row["output"]["context"]
            expected = [target]
            files = {target: answer}
        check(
            isinstance(files, dict)
            and files
            and all(
                relative(n).suffix == ".sv" and isinstance(s, str)
                for n, s in files.items()
            ),
            k + " sv",
        )
        out[k] = (row, files, expected, v["kind"])
    check(len(out) == 6 and set(out) == set(answers), "six frozen responses required")
    if freeze:
        data = (
            json.dumps(answers, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
        ).encode()
        if ANS.exists():
            check(ANS.read_bytes() == data, "existing submissions differ")
        else:
            ANS.write_bytes(data)
    return out


if __name__ == "__main__":
    check(sys.argv[1:] == ["--freeze"], "only --freeze supported")
    print("Pinned submissions:", len(records(True)))
