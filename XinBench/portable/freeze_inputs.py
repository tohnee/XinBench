"""Optional builder only. Replaying the frozen inputs requires no adjacent benchmark repository."""

import base64
import csv
import hashlib
import io
import json
import sys
import tarfile
import zipfile
from pathlib import Path

H = Path(__file__).resolve().parent
X = H.parent


def check(val):
    if not val:
        raise ValueError("input changed")


def sha(data):
    return hashlib.sha256(data).hexdigest()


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


def build(db):
    V = db / "vault"
    dataset = V / "v5/cvdp/nvidia/cvdp-benchmark-dataset"
    deps = V / "v20/deps"
    lock = json.loads((db / "data/v5/cvdp-lock.json").read_bytes())
    data = next(
        x for x in lock["sources"] if x["dataset"] == "nvidia/cvdp-benchmark-dataset"
    )
    check(data["revision"] == "5b807d945f6a99aa645f7e43a64a2115e281b4bf")
    bench = (V / "v5/cvdp/benchmark.tar.gz").read_bytes()
    check(
        sha(bench) == "ed2f46b2b7c24a28576b4c159d9f13f02e5833f3fd10bb6e952d5c3bcac0009c"
    )
    out = {
        "dataset_revision": data["revision"],
        "dataset_version": "1.1.0",
        "runner_commit": "b78edfa428e055dfd9795bb81e8e53792f603588",
        "files": {},
        "splits": {},
        "records": {},
        "qa_runtime": {},
    }

    def put(name, b):
        p = H / name
        p.parent.mkdir(parents=True, exist_ok=True)
        if p.exists():
            check(p.read_bytes() == b)
        else:
            p.write_bytes(b)
        out["files"][name] = sha(b)

    def dump(x):
        return (
            json.dumps(x, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        ).encode()

    def official(n):
        b = (dataset / n).read_bytes()
        check(data["files"][n] == [len(b), sha(b)])
        return b

    for n in ("LICENSE", "NOTICE"):
        put("dataset/" + n, official(n))
    put("vendor/cvdp_benchmark.tar.gz", bench)
    with tarfile.open(fileobj=io.BytesIO(bench)) as tar:
        for n in (
            "LICENSE",
            "NOTICE",
            "requirements.txt",
            "requirements-harbor.txt",
            "src/repository.py",
            "src/constants.py",
            "src/subjective.py",
        ):
            b = tar.extractfile(
                "cvdp_benchmark-" + out["runner_commit"] + "/" + n
            ).read()
            check((V / "v20/nv" / n).read_bytes() == b)
            put("vendor/nvidia/" + n, b)
    libs = {
        "nltk": "nltk-3.9.1",
        "yaml": "PyYAML-6.0.2",
        "dotenv": "python_dotenv-1.0.1",
        "psutil": "psutil-6.0.0",
        "regex": "regex-2026.12.19",
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for lib, version in libs.items():
            meta = deps / (version + ".dist-info")
            expected = {
                p: h
                for p, h, s in csv.reader((meta / "RECORD").read_text().splitlines())
            }
            out["qa_runtime"][lib] = version
            for root in [deps / lib, meta]:
                for p in sorted(root.rglob("*")):
                    if (
                        not p.is_file()
                        or "__pycache__" in p.parts
                        or p.suffix in (".pyc", ".pyo")
                        or p.name
                        in ("INSTALLER", "REQUESTED", "RECORD", "direct_url.json")
                    ):
                        continue
                    name = p.relative_to(deps).as_posix()
                    b = p.read_bytes()
                    check(
                        expected[name]
                        == "sha256="
                        + base64.urlsafe_b64encode(hashlib.sha256(b).digest())
                        .decode()
                        .rstrip("=")
                    )
                    info = zipfile.ZipInfo(name)
                    info.compress_type = zipfile.ZIP_DEFLATED
                    z.writestr(info, b)
                    if p.name.lower().startswith(("license", "notice", "authors")):
                        put("vendor/licenses/" + version + "/" + p.name, b)
                    if name in ("nltk/translate/bleu_score.py", "nltk/util.py"):
                        put("vendor/" + name, b)
    put("vendor/mac-arm64-cpython312.zip", buf.getvalue())
    records = {}
    for row in map(
        json.loads, (X / "original/dispatch.jsonl").read_text().splitlines()
    ):
        k = row["id"]
        if not k.startswith("cvdp_"):
            continue
        split = row["url"].split("/")[-1]
        if split not in records:
            b = official(split)
            out["splits"][split] = data["files"][split]
            records[split] = {
                json.loads(s)["id"]: s for s in b.splitlines(keepends=True)
            }
        raw = records[split][k]
        obj = json.loads(raw)
        check(
            seal(obj) == row["record_sha256"] and seal(obj["harness"]) == row["harness"]
        )
        check(sha(row["prompt"].encode()) == row["prompt_sha256"])
        put("dataset/" + k + ".jsonl", raw)
        stage = {"qa": "00-qa", "commercial": "00-commercial", "code": "00-rtl"}[
            row["kind"]
        ]
        receipt = json.loads((X / "results" / stage / k / "receipt.json").read_bytes())
        check(
            receipt["status"] == "complete"
            and sha(receipt["answer"].encode()) == receipt["answer_sha256"]
        )
        record = {
            "split": split,
            "kind": row["kind"],
            "prompt_sha256": row["prompt_sha256"],
            "record_sha256": row["record_sha256"],
            "harness": row["harness"],
            "answer_sha256": receipt["answer_sha256"],
            "stage": stage,
        }
        if row["kind"] == "qa":
            put("qa/" + k + ".answer.txt", receipt["answer"].encode())
            put(
                "qa/" + k + ".native.json",
                (X / "results" / stage / k / "native.json").read_bytes(),
            )
            put(
                "qa/" + k + ".controls.json",
                (X / "original/controls" / (k + ".json")).read_bytes(),
            )
            record["reference_sha256"] = sha(obj["output"]["response"].encode())
        out["records"][k] = record
    check(len(out["records"]) == 8)
    put("lock.json", dump(out))
    print("lock", sha((H / "lock.json").read_bytes()))


if __name__ == "__main__":
    build(Path(sys.argv[1]).resolve())
