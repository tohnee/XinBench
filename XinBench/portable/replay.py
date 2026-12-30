"""Offline replay. Only pinned NVIDIA and NLTK code is executable. Responses are plain strings."""

import ast
import collections
import contextlib
import hashlib
import itertools
import json
import platform
import sys
import tarfile
import tempfile
import time
import types
import zipfile
from pathlib import Path

H = Path(__file__).resolve().parent
ANCHOR = "1d790929490bb4e00708fe601e7366be90283b5826a578a626aceb5f7a4608e4"


def check(x, msg):
    if not x:
        raise ValueError(msg)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def seal(v):
    return sha(
        json.dumps(
            v,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ).encode()
    )


def verify():
    blob = (H / "lock.json").read_bytes()
    check(sha(blob) == ANCHOR, "lock mismatch")
    lock = json.loads(blob)
    for path, want in lock["files"].items():
        p = H / path
        check(
            not p.is_symlink() and sha(p.read_bytes()) == want,
            "frozen input mismatch " + path,
        )
    for k, v in lock["records"].items():
        x = json.loads((H / "dataset" / (k + ".jsonl")).read_bytes())
        check(
            x["id"] == k
            and seal(x) == v["record_sha256"]
            and seal(x["harness"]) == v["harness"],
            k,
        )
    return lock


def unpack(vendor, dest, runner_only=False):
    """Extract only regular files from digest-verified vendor archives, never model content."""
    with tarfile.open(vendor / "cvdp_benchmark.tar.gz") as archive:
        for x in archive:
            if not x.isfile():
                continue
            path = Path(x.name)
            check(
                not path.is_absolute()
                and ".." not in path.parts
                and len(path.parts) >= 2,
                "tar names",
            )
            p = dest / "nv" / Path(*path.parts[1:])
            p.parent.mkdir(parents=True, exist_ok=True)
            with p.open("xb") as f:
                f.write(archive.extractfile(x).read())
            if x.mode & 0o111:
                p.chmod(0o755)
    if not runner_only:
        with zipfile.ZipFile(vendor / "mac-arm64-cpython312.zip") as archive:
            for x in archive.infolist():
                path = Path(x.filename)
                check(not path.is_absolute() and ".." not in path.parts, "zip names")
                p = dest / "deps" / path
                p.parent.mkdir(parents=True, exist_ok=True)
                with p.open("xb") as f:
                    f.write(archive.read(x))


def full(root):
    check(sys.flags.no_site and sys.flags.isolated, "run with python3.12 -I -B -S")
    check(
        sys.version_info[:2] == (3, 12)
        and platform.system() == "Darwin"
        and platform.machine() == "arm64",
        "requires arm64 macOS CPython 3.12; --lexical for direct method replay",
    )
    unpack(H / "vendor", root)
    sys.path[:0] = [str(root / "nv"), str(root / "deps")]
    from src import subjective
    from src.repository import Repository

    return Repository(
        str(root / "run"), 1, {}, {}, {}, manage_network=False
    ), subjective


def lexical():
    # Keep NVIDIA's actual method and NLTK's actual functions. Only the import graph changes.
    def module(name):
        m = types.ModuleType(name)
        sys.modules[name] = m
        return m

    def read(path):
        return (H / "vendor" / path).read_bytes()

    def execute(src, m):
        exec(compile(src, m.__name__, "exec"), m.__dict__)  # noqa: S102 - pinned upstream code only

    n = module("nltk")
    n.translate = module("nltk.translate")
    n.util = module("nltk.util")
    n.util.__dict__.update(
        chain=itertools.chain, islice=itertools.islice, deque=collections.deque
    )
    funcs = [
        x
        for x in ast.parse(read("nltk/util.py")).body
        if isinstance(x, ast.FunctionDef) and x.name in ("ngrams", "pad_sequence")
    ]
    check(len(funcs) == 2, "NLTK imports")
    execute(ast.Module(body=funcs, type_ignores=[]), n.util)
    n.translate.bleu_score = module("nltk.translate.bleu_score")
    execute(read("nltk/translate/bleu_score.py"), n.translate.bleu_score)
    sub = module("subjective")
    execute(read("nvidia/src/subjective.py"), sub)
    config = module("constants")
    execute(read("nvidia/src/constants.py"), config)
    (cls,) = [
        x
        for x in ast.parse(read("nvidia/src/repository.py")).body
        if isinstance(x, ast.ClassDef) and x.name == "Repository"
    ]
    (method,) = [
        x for x in cls.body if isinstance(x, ast.FunctionDef) and x.name == "sbj"
    ]
    repo = module("qa_method")
    repo.__dict__.update(
        time=time,
        subjective=sub,
        BLEU_SCORING_CATEGORIES=config.BLEU_SCORING_CATEGORIES,
    )
    execute(ast.Module(body=[method], type_ignores=[]), repo)
    settings = config.SCORING_CONFIG
    inst = types.SimpleNamespace(
        logfile=None,
        sbj_llm_model=None,
        n_gram=settings["N_GRAM_DEFAULT"],
        bleu_th=settings["BLEU_THRESHOLD"],
        rouge_th=settings["ROUGE_THRESHOLD"],
    )
    inst.sbj = types.MethodType(repo.sbj, inst)
    return inst, sub


def score(env, answer, ref, cat):
    engine, m = env
    check(
        cat in (6, 8)
        and not engine.sbj_llm_model
        and engine.n_gram == 2
        and engine.bleu_th == engine.rouge_th == 0.4,
        "unexpected scoring mode",
    )
    entries, errors = engine.sbj(answer, ref, cat)
    check(len(entries) == 2 and errors in (0, 1, 2), "metric unavailable")
    bleu = m.calculate_BLEU(answer, ref, engine.n_gram)
    rouge = m.calculate_ROUGE(answer, ref, engine.n_gram)
    check(
        entries[1]["bleu_score"] == bleu
        and errors == (bleu <= engine.bleu_th) + (rouge <= engine.rouge_th),
        "inconsistent metric",
    )
    return {
        "passed": errors == 0,
        "score": float(errors == 0),
        "status": "metric",
        "metric": "BLEU-2",
        "value": bleu,
        "rouge2": rouge,
        "dual_pass": errors == 0,
        "category": cat,
        "mode": "lexical",
        "score_type": "lexical_dual_pass",
        "bleu2": bleu,
        "threshold": "BLEU-2 > 0.40 AND ROUGE-2 > 0.40",
    }


def replay(lock, env):
    result = []
    for k, v in lock["records"].items():
        if v["kind"] != "qa":
            continue
        r = json.loads((H / "dataset" / (k + ".jsonl")).read_bytes())
        cat = int(r["categories"][0][3:])
        ref = r["output"]["response"]
        response = (H / "qa" / (k + ".answer.txt")).read_bytes()
        ctrl = (H / "qa" / (k + ".controls.json")).read_bytes()
        native = json.loads((H / "qa" / (k + ".native.json")).read_bytes())
        check(
            sha(ref.encode()) == v["reference_sha256"]
            and sha(response) == v["answer_sha256"] == native["answer"]
            and sha(ctrl) == native["ctrl"],
            k + " digests",
        )
        c = json.loads(ctrl)
        check(
            c["ok"]
            and c["prompt_sha256"] == v["prompt_sha256"]
            and len(c["controls"]) == 3,
            "bad controls",
        )
        for x in c["controls"]:
            val = {"identity": ref, "empty": "", "wrong": "no matching tokens"}[
                x["mode"]
            ]
            test = score(env, val, ref, cat)
            check(
                seal(val) == x["answer_sha256"]
                and all(
                    test[q] == x[q]
                    for q in (
                        "value",
                        "rouge2",
                        "dual_pass",
                        "status",
                        "metric",
                        "category",
                    )
                )
                and test["passed"] == (x["mode"] == "identity"),
                k + " controls",
            )
        got = score(env, response.decode("utf8"), ref, cat)
        got.update(
            id=k,
            answer_sha256=sha(response),
            prompt_sha256=v["prompt_sha256"],
            control_sha256=sha(ctrl),
        )
        expected = dict(native["result"])
        expected.pop("seconds")
        check(got == expected, "different native metrics " + k)
        live = H.parent / "results" / v["stage"] / k
        check_current = live.exists()
        if check_current:
            check(
                native == json.loads((live / "native.json").read_bytes()),
                k + " current native changed",
            )
            check(
                response
                == json.loads((live / "receipt.json").read_bytes())["answer"].encode(),
                k + " current receipt changed",
            )
        result.append(
            {
                "id": k,
                "native_match": True,
                "live_crosscheck": check_current,
                "control_matches": 3,
                "result": got,
            }
        )
    check(len(result) == 2, "missing tasks")
    return result


def main():
    mode = sys.argv[1:]
    check(mode in [[], ["--lexical"]], "optional --lexical")
    lock = verify()
    if mode:
        results = replay(lock, lexical())
    else:
        with tempfile.TemporaryDirectory(dir=H) as tmp, contextlib.chdir(tmp):
            results = replay(lock, full(Path(tmp)))
    print(
        json.dumps(
            {
                "mode": "method_only" if mode else "original_repository",
                "python": sys.version.split()[0],
                "lock": ANCHOR,
                "rows": results,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
