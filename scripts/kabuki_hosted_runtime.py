#!/usr/bin/env python3
"""Inspect public software in the declared native image without installing R packages."""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import shutil
from pathlib import Path
from typing import Any, cast

import kabuki_empirical_enrichment as empirical

ROOT = Path(__file__).resolve().parents[1]
IMAGE = (
    "bioconductor/bioconductor_docker@sha256:"
    "67ab741591c5cd068f8993ca5f0371794c300da9cc5e0b3b2c1c90c9058e4c6f"
)
OUTPUT = "artifacts/verification/kabuki-native-runtime"
SCOPE = "public_software_only_loaded_R_DLLs_and_ldd_dependencies"
MAX_TEXT = 65536
MAX_BINARY = 512 * 1024**2
MAX_DLLS = 128
MAX_DEPENDENCIES = 256
MAX_EVIDENCE_FILES = 512
MAX_LOADER_BYTES = 4096
MAX_LOADER_DIRECTORIES = 64
REQUIRED_EVIDENCE = {"session-info.txt", "compiler-info.txt", "platform.tsv"}
STAGES = {
    "guard",
    "output",
    "contract",
    "runtime",
    "preflight",
    "inputs",
    "functions",
    "libraries",
    "dependencies",
    "recheck",
    "evidence",
    "receipt",
}
FALSE_FLAGS = (
    "image_identity_verified",
    "empirical_inputs_accessed",
    "scientific_admission",
    "replacement",
    "production_adoption",
    "publication",
)
Record = dict[str, Any]


def check(condition: bool) -> None:
    if not condition:
        raise ValueError("public native runtime validation failed")


def absolute_path(value: object) -> Path:
    check(isinstance(value, str))
    text = cast(str, value)
    check(0 < len(text) <= 4096 and not re.search(r"[\s\x00-\x1f\x7f]", text))
    path = Path(text)
    check(path.is_absolute() and not text.startswith("//"))
    check(str(path) == text and ".." not in path.parts)
    return path


def text_file(path: Path) -> str:
    check(path.is_file() and not path.is_symlink() and path.stat().st_size <= MAX_TEXT)
    return path.read_text(encoding="utf-8")


def software_identity(path: Path) -> Record:
    canonical = absolute_path(str(path)).resolve(strict=True)
    check(canonical.is_file() and 0 < canonical.stat().st_size <= MAX_BINARY)
    return {"path": str(canonical), **empirical.inputs.file_pin(canonical)}


def loader_context(path: Path) -> tuple[dict[str, str], Record]:
    """Receive only R's observed search path and bind its original evidence bytes."""
    check(path.is_file() and not path.is_symlink() and path.stat().st_size <= MAX_TEXT)
    with path.open("rb") as stream:
        raw = stream.read(MAX_TEXT + 1)
    check(len(raw) <= MAX_TEXT)
    rows = list(empirical.inputs.qc.tsv_rows(io.StringIO(raw.decode("utf-8")), ["key", "value"]))
    check(len(rows) == 1 and rows[0][0] == "LD_LIBRARY_PATH")
    value = rows[0][1]
    check(0 < len(value.encode("utf-8")) <= MAX_LOADER_BYTES)
    directories = value.split(":")
    check(0 < len(directories) <= MAX_LOADER_DIRECTORIES)
    check(all(absolute_path(directory).is_dir() for directory in directories))
    return {"LD_LIBRARY_PATH": value}, {
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
    }


def ldd_rows(value: str) -> list[tuple[str, str]]:
    """Receive glibc's names and resolved paths through one strict parser."""
    check(0 < len(value.encode("utf-8")) <= MAX_TEXT)
    lines = [line.strip() for line in value.splitlines() if line.strip()]
    check(0 < len(lines) <= 129)
    rows: list[tuple[str, str]] = []
    names: set[str] = set()
    for line in lines:
        if re.fullmatch(r"linux-vdso\.so\.[0-9]+ \(0x[0-9a-fA-F]+\)", line):
            name = line.split()[0]
            check(name not in names)
            names.add(name)
            continue
        match = re.fullmatch(
            r"(?:([A-Za-z0-9_.+-]{1,128}) => )?(/[^\s()]+) \(0x[0-9a-fA-F]+\)", line
        )
        check(match is not None)
        matched = cast(re.Match[str], match)
        path = absolute_path(matched[2])
        name = matched[1] or path.name
        check(name not in names)
        names.add(name)
        rows.append((name, str(path)))
    check(0 < len(rows) <= 128)
    return rows


def parse_ldd(value: str) -> list[str]:
    """Receive glibc's resolved paths; retain the original output separately."""
    return [path for _name, path in ldd_rows(value)]


def failure_receipt(stage: str = "guard") -> Record:
    check(stage in STAGES)
    return {
        "schema": "kabuki-native-runtime-probe-v1",
        "scope": SCOPE,
        "status": "failed",
        "failure_stage": stage,
        "declared_image": None,
        "source_revision": None,
        "run_id": None,
        "run_attempt": None,
        "contract_sha256": None,
        "installed_inputs": [],
        "native_functions": [],
        "executables": {},
        "loaded_libraries": [],
        "shared_dependencies": [],
        "evidence": {},
        **dict.fromkeys(FALSE_FLAGS, False),
    }


def validate_pin(value: object, limit: int, *, empty: bool = False) -> None:
    check(isinstance(value, dict))
    item = cast(Record, value)
    check(item.keys() == {"bytes", "sha256"})
    size = item["bytes"]
    check(type(size) is int and (0 if empty else 1) <= size <= limit)
    check(empirical.inputs.matches(item["sha256"], r"[0-9a-f]{64}"))


def validate_identity(value: object, extra: set[str]) -> Record:
    check(isinstance(value, dict))
    row = cast(Record, value)
    check(row.keys() == {"path", "bytes", "sha256"} | extra)
    absolute_path(row["path"])
    validate_pin({key: row[key] for key in ("bytes", "sha256")}, MAX_BINARY)
    return row


def validate_receipt(value: object) -> None:
    check(isinstance(value, dict))
    receipt = cast(Record, value)
    check(receipt.keys() == failure_receipt().keys())
    check(receipt["schema"] == "kabuki-native-runtime-probe-v1" and receipt["scope"] == SCOPE)
    check(receipt["status"] in {"passed", "failed"})
    check(receipt["declared_image"] in (None, IMAGE))
    check(all(receipt[key] is False for key in FALSE_FLAGS))
    for name, pattern in (
        ("source_revision", r"[0-9a-f]{40}"),
        ("contract_sha256", r"[0-9a-f]{64}"),
        ("run_id", r"[1-9][0-9]{0,19}"),
        ("run_attempt", r"[1-9][0-9]{0,19}"),
    ):
        check(receipt[name] is None or empirical.inputs.matches(receipt[name], pattern))
    inventories: tuple[tuple[str, int, set[str], str], ...] = (
        (
            "installed_inputs",
            13,
            {"package", "version", "role", "relative_path", "matches_reference"},
            "path",
        ),
        ("native_functions", 8, {"name", "matches_reference"}, "name"),
        ("loaded_libraries", MAX_DLLS, {"name"}, "name"),
        ("shared_dependencies", MAX_DEPENDENCIES, set(), "path"),
    )
    for field, limit, extra, unique in inventories:
        rows = receipt[field]
        check(isinstance(rows, list))
        rows = cast(list[object], rows)
        check(len(rows) <= limit)
        identities: set[str] = set()
        for value in rows:
            row = validate_identity(value, extra)
            check(isinstance(row[unique], str) and row[unique] not in identities)
            identities.add(row[unique])
            if "name" in extra:
                check(empirical.inputs.matches(row["name"], r"[A-Za-z0-9_.+-]{1,128}"))
            if "matches_reference" in extra:
                check(type(row["matches_reference"]) is bool)
            if field == "installed_inputs":
                check(empirical.inputs.matches(row["package"], r"[A-Za-z0-9_.]{1,128}"))
                check(empirical.inputs.matches(row["version"], r"[0-9]+(?:\.[0-9]+){1,3}"))
                check(row["role"] in {"description", "annotation_data", "annotation_database"})
                check(empirical.inputs.matches(row["relative_path"], r"[A-Za-z0-9_./-]{1,256}"))
                relative = Path(row["relative_path"])
                check(not relative.is_absolute() and ".." not in relative.parts)
    check(isinstance(receipt["executables"], dict))
    check(receipt["executables"].keys() <= {"Rscript", "ldd"})
    for row in receipt["executables"].values():
        validate_identity(row, set())
    evidence = receipt["evidence"]
    check(isinstance(evidence, dict))
    evidence = cast(Record, evidence)
    check(len(evidence) <= MAX_EVIDENCE_FILES)
    for name, identity in evidence.items():
        check(empirical.inputs.matches(name, r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}"))
        validate_pin(identity, MAX_TEXT, empty=True)
    check(len(json.dumps(receipt, allow_nan=False).encode("utf-8")) <= 1024**2)
    if receipt["status"] == "passed":
        check(receipt["failure_stage"] is None and receipt["declared_image"] == IMAGE)
        check(
            all(
                receipt[key] is not None
                for key in ("source_revision", "run_id", "run_attempt", "contract_sha256")
            )
        )
        for field, count in (("installed_inputs", 13), ("native_functions", 8)):
            check(
                len(receipt[field]) == count
                and all(row["matches_reference"] for row in receipt[field])
            )
        check(receipt["executables"].keys() == {"Rscript", "ldd"})
        check(
            {"BiasedUrn", "limma", "libR"} <= {row["name"] for row in receipt["loaded_libraries"]}
        )
        check(0 < len(receipt["shared_dependencies"]) <= MAX_DEPENDENCIES)
        check(REQUIRED_EVIDENCE <= evidence.keys())
        check(all(evidence[name]["bytes"] > 0 for name in REQUIRED_EVIDENCE))
    else:
        check(isinstance(receipt["failure_stage"], str) and receipt["failure_stage"] in STAGES)


# The existing strict preflight is unchanged. Software observations survive a
# missing package; a failed preflight still exits nonzero and cannot be accepted.
R_PROBE = (
    r"""
args <- commandArgs(trailingOnly=TRUE)
spec <- read.delim(args[1],check.names=FALSE,quote="",comment.char="",colClasses="character")
packages <- unique(spec$package)
versions <- vapply(packages,function(package) tryCatch(
    as.character(packageVersion(package)),error=function(error) "MISSING"),character(1))
write.table(data.frame(package=packages,installed_version=unname(versions)),
    file.path(args[3],"installed-package-versions.tsv"),sep="\t",quote=FALSE,row.names=FALSE)
preflight_error <- NULL
tryCatch({
"""
    + empirical.R_PREFLIGHT
    + r"""
},error=function(error) preflight_error <<- conditionMessage(error))
capture.output(sessionInfo(),file=file.path(args[3],"session-info.txt"))
write.table(data.frame(key="LD_LIBRARY_PATH",value=Sys.getenv("LD_LIBRARY_PATH")),
    file.path(args[3],"loader-environment.tsv"),sep="\t",quote=FALSE,row.names=FALSE)
loaded <- getLoadedDLLs()
paths <- vapply(loaded,function(dll) dll[["path"]],character(1))
builtin <- names(paths)=="base" & paths %in% c("","base")
write.table(data.frame(name=names(paths)[builtin],path=unname(paths[builtin])),
    file.path(args[3],"builtin-dlls.tsv"),sep="\t",quote=FALSE,row.names=FALSE)
dll_counts <- c(builtin=sum(builtin),non_builtin=sum(!builtin),
    non_builtin_limit=127L,total_library_limit=128L)
write.table(data.frame(key=names(dll_counts),value=unname(dll_counts)),
    file.path(args[3],"dll-counts.tsv"),sep="\t",quote=FALSE,row.names=FALSE)
paths <- paths[!builtin]
stopifnot(length(paths)>0L,length(paths)<=127L,!anyNA(paths),
    all(grepl("^/",paths)),all(file.exists(paths)))
paths <- vapply(paths,normalizePath,character(1),mustWork=TRUE)
maps <- readLines("/proc/self/maps",n=4097L,warn=FALSE)
stopifnot(length(maps)<=4096L,sum(nchar(maps,type="bytes")+1L)<=1048576L)
libR_maps <- grep("/libR[.]so$",maps,value=TRUE)
libR_paths <- unique(sub("^[^/]+","",libR_maps))
stopifnot(length(libR_paths)==1L)
writeLines(libR_maps,file.path(args[3],"loaded-libR-maps.txt"),useBytes=TRUE)
dlls <- rbind(data.frame(name=names(paths),path=unname(paths)),
    data.frame(name="libR",path=normalizePath(libR_paths,mustWork=TRUE)))
stopifnot(!anyDuplicated(dlls$name))
write.table(dlls,file.path(args[3],"loaded-dlls.tsv"),sep="\t",quote=FALSE,row.names=FALSE)
compiler <- system2(file.path(R.home("bin"),"R"),c("CMD","config","--all"),
    stdout=TRUE,stderr=TRUE,timeout=30)
stopifnot(is.null(attr(compiler,"status")),sum(nchar(compiler,type="bytes")+1L)<=65536)
writeLines(compiler,file.path(args[3],"compiler-info.txt"),useBytes=TRUE)
platform <- c(R_version=as.character(getRversion()),R_platform=R.version$platform,
    R_home=R.home(),Sys.info()[c("sysname","release","version","machine")])
write.table(data.frame(key=names(platform),value=unname(platform)),
    file.path(args[3],"platform.tsv"),sep="\t",quote=FALSE,row.names=FALSE)
if(!is.null(preflight_error)) stop(preflight_error)
"""
)


def collect_evidence(output: Path) -> Record:
    files = sorted(path for path in output.iterdir() if path.name != "receipt.json")
    check(len(files) <= MAX_EVIDENCE_FILES)
    result: Record = {}
    for path in files:
        check(empirical.inputs.matches(path.name, r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}"))
        text_file(path)
        result[path.name] = empirical.inputs.file_pin(path)
    check(REQUIRED_EVIDENCE <= result.keys())
    check(all(result[name]["bytes"] > 0 for name in REQUIRED_EVIDENCE))
    return result


def run(root: Path, output: Path, declared_image: str) -> Record:
    receipt = failure_receipt()
    stage = "guard"
    created = False
    previous_umask: int | None = None
    try:
        check(declared_image == IMAGE)
        expected = {
            "GITHUB_ACTIONS": "true",
            "GITHUB_REPOSITORY": "edithatogo/rare-venomics",
            "GITHUB_REPOSITORY_ID": "1467227964",
            "RUNNER_ENVIRONMENT": "github-hosted",
            "RUNNER_OS": "Linux",
            "RUNNER_ARCH": "X64",
        }
        check(all(os.environ.get(key) == value for key, value in expected.items()))
        check(os.environ.get("GITHUB_EVENT_NAME") in {"pull_request", "push", "workflow_dispatch"})
        for key, variable, pattern in (
            ("source_revision", "GITHUB_SHA", r"[0-9a-f]{40}"),
            ("run_id", "GITHUB_RUN_ID", r"[1-9][0-9]{0,19}"),
            ("run_attempt", "GITHUB_RUN_ATTEMPT", r"[1-9][0-9]{0,19}"),
        ):
            observed = os.environ.get(variable)
            check(empirical.inputs.matches(observed, pattern))
            receipt[key] = observed
        receipt["declared_image"] = declared_image
        stage = "output"
        root = root.resolve(strict=True)
        output = output if output.is_absolute() else root / output
        check(output == root / OUTPUT and output.resolve() == output)
        previous_umask = os.umask(0o077)
        output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        output.mkdir(mode=0o700)
        created = True
        stage = "contract"
        contract = empirical.load_contract(root)
        inventory, functions = empirical.reference_inventory(root, contract)
        sources = {
            root / path: empirical.inputs.file_pin(root / path)
            for path in (
                empirical.CONTRACT,
                empirical.COMPANION,
                empirical.PROTOCOL,
                empirical.inputs.CONTRACT_FILE,
                empirical.inputs.PROTOCOL_FILE,
            )
        }
        receipt["contract_sha256"] = sources[root / empirical.CONTRACT]["sha256"]
        stage = "runtime"
        for name in ("Rscript", "ldd"):
            executable = shutil.which(name)
            check(executable is not None)
            receipt["executables"][name] = software_identity(Path(cast(str, executable)))
        stage = "preflight"
        table = output / "expected-inputs.tsv"
        paths_file = output / "installed-paths.txt"
        empirical.inputs.exchange.write_table(
            table,
            empirical.INVENTORY_COLUMNS,
            [[row[key] for key in empirical.INVENTORY_COLUMNS] for row in inventory],
        )
        empirical.run_private(
            [
                receipt["executables"]["Rscript"]["path"],
                "--vanilla",
                "-e",
                R_PROBE,
                str(table),
                str(paths_file),
                str(output),
            ],
            output,
            "r-preflight",
            180,
        )
        stage = "inputs"
        paths = text_file(paths_file).splitlines()
        check(len(paths) == 13 and len(set(paths)) == 13)
        for path, expected_row in zip(paths, inventory, strict=True):
            identity = software_identity(absolute_path(path))
            expected_pin: Record = {
                "bytes": empirical.counter(expected_row["size_bytes"]),
                "sha256": expected_row["sha256"],
            }
            matched = {key: identity[key] for key in expected_pin} == expected_pin
            receipt["installed_inputs"].append(
                {
                    **{
                        key: expected_row[key]
                        for key in ("package", "version", "role", "relative_path")
                    },
                    **identity,
                    "matches_reference": matched,
                }
            )
            empirical.inputs.checked_file(Path(identity["path"]), expected_pin)
        stage = "functions"
        for name, expected_pin in functions.items():
            identity = software_identity(output / name)
            matched = {key: identity[key] for key in ("bytes", "sha256")} == expected_pin
            receipt["native_functions"].append(
                {"name": name, **identity, "matches_reference": matched}
            )
            empirical.inputs.checked_file(Path(identity["path"]), expected_pin)
        stage = "libraries"
        libraries = list(
            empirical.inputs.qc.tsv_rows(
                io.StringIO(text_file(output / "loaded-dlls.tsv")), ["name", "path"]
            )
        )
        names = [row[0] for row in libraries]
        check(0 < len(libraries) <= MAX_DLLS and len(set(names)) == len(names))
        check({"BiasedUrn", "limma", "libR"} <= set(names))
        for name, path in libraries:
            check(empirical.inputs.matches(name, r"[A-Za-z0-9_.+-]{1,128}"))
            receipt["loaded_libraries"].append(
                {"name": name, **software_identity(absolute_path(path))}
            )
        stage = "dependencies"
        context_file = output / "loader-environment.tsv"
        child_environment, context_pin = loader_context(context_file)
        empirical.inputs.checked_file(context_file, context_pin)
        observed_libr = next(row for row in receipt["loaded_libraries"] if row["name"] == "libR")
        libr_identity = {key: observed_libr[key] for key in ("path", "bytes", "sha256")}
        dependencies: dict[str, Record] = {}
        aliases: dict[str, str] = {}
        targets = [receipt["executables"]["Rscript"], *receipt["loaded_libraries"]]
        for index, target in enumerate(targets):
            label = f"ldd-{index:03d}"
            empirical.run_private(
                [receipt["executables"]["ldd"]["path"], target["path"]],
                output,
                label,
                10,
                child_environment=child_environment,
            )
            for name, path in ldd_rows(text_file(output / f"{label}.stdout")):
                identity = software_identity(absolute_path(path))
                if name == "libR.so":
                    check(identity == libr_identity)
                aliases[path] = identity["path"]
                previous = dependencies.setdefault(identity["path"], identity)
                check(previous == identity and len(dependencies) <= MAX_DEPENDENCIES)
        receipt["shared_dependencies"] = list(dependencies.values())
        stage = "recheck"
        empirical.inputs.checked_file(context_file, context_pin)
        for path, expected_pin in sources.items():
            empirical.inputs.checked_file(path, expected_pin)
        identities = [
            *receipt["executables"].values(),
            *receipt["installed_inputs"],
            *receipt["native_functions"],
            *receipt["loaded_libraries"],
            *receipt["shared_dependencies"],
        ]
        check(sum({row["path"]: row["bytes"] for row in identities}.values()) <= 2 * 1024**3)
        for identity in identities:
            empirical.inputs.checked_file(
                Path(identity["path"]), {key: identity[key] for key in ("bytes", "sha256")}
            )
        check(
            all(str(Path(path).resolve(strict=True)) == target for path, target in aliases.items())
        )
        stage = "evidence"
        receipt["evidence"] = collect_evidence(output)
        receipt.update(status="passed", failure_stage=None)
    except Exception:
        receipt["failure_stage"] = stage
    except BaseException:
        receipt["failure_stage"] = stage
        raise
    finally:
        try:
            if created:
                validate_receipt(receipt)
                empirical.inputs.qc.private_json(output / "receipt.json", receipt)
        except Exception:
            receipt = failure_receipt("receipt")
        finally:
            if previous_umask is not None:
                os.umask(previous_umask)
    return receipt


def main(argv: list[str] | None = None) -> int:
    parser = empirical.inputs.PrivateParser(add_help=False)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--image", required=True)
    try:
        args = parser.parse_args(argv)
        receipt = run(ROOT, args.out, args.image)
        validate_receipt(receipt)
    except Exception:
        receipt = failure_receipt()
    print(json.dumps(receipt, sort_keys=True, allow_nan=False))
    return 0 if receipt["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
