#!/usr/bin/env python3
"""Run the named comparison only inside the approved private Actions boundary."""

from __future__ import annotations

import argparse
import io
import json
import math
import os
import re
import resource
import shutil
import signal
import subprocess
import time
from pathlib import Path
from types import FrameType
from typing import Any, NoReturn, cast

import kabuki_enrichment_diagnostics as diagnostics
import kabuki_enrichment_inputs as inputs
import performance_profile

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = "research/contracts/kabuki-enrichment-empirical-v1.json"
PROTOCOL = "research/qualification/t07-empirical-consumer-2026-12-30/protocol.md"
COMPANION = (
    "research/qualification/t07-native-reference-attribution-2026-12-20/archive-companion.json"
)
NATIVE = "scripts/tests/kabuki_enrichment_reference.R"
RUST = "tools/sesame-rs/crates/meth-enrichment/examples/qualify_enrichment.rs"
INVENTORY_COLUMNS = ["package", "version", "role", "relative_path", "size_bytes", "sha256"]
COUNTERS = (
    "tested_sets",
    "empty_sets_retained",
    "numeric_comparisons",
    "diagnostic_errors",
    "native_tail_mismatches",
    "precise_tail_mismatches",
    "diagnostic_bh_mismatches",
    "diagnostic_decision_changes",
)
STAGES = {
    "guard",
    "source",
    "contract",
    "inputs",
    "output",
    "runtime",
    "reference",
    "native",
    "identity",
    "rust",
    "assessment",
    "recheck",
    "receipt",
}
IDENTITY_KEYS = ("source_revision", "source_tree", "run_id", "run_attempt", "contract_sha256")
DECISIONS = ("scientific_admission", "replacement", "production_adoption", "publication")
Record = dict[str, Any]
check = inputs.check


def failure_receipt(stage: str, identity: Record | None = None) -> Record:
    """No exception text, row identifier, locator or arbitrary key can escape."""
    check(stage in STAGES)
    return {
        "schema": "kabuki-empirical-enrichment-receipt-v1",
        "status": "failed",
        "failure_stage": stage,
        **{key: (identity or {}).get(key) for key in IDENTITY_KEYS},
        "families": {},
        **dict.fromkeys(DECISIONS, False),
    }


def failed_family(stage: str) -> Record:
    check(stage in STAGES)
    return {
        "status": "failed",
        "failure_stage": stage,
        "native_receiver_match": False,
        "diagnostic_tail_parity": False,
        **dict.fromkeys(COUNTERS, 0),
    }


def validate_public_receipt(value: object) -> None:
    check(isinstance(value, dict))
    receipt = cast(Record, value)
    check(receipt.keys() == failure_receipt("guard").keys())
    check(receipt["schema"] == "kabuki-empirical-enrichment-receipt-v1")
    check(receipt["status"] in {"completed", "failed"})
    for key in IDENTITY_KEYS:
        pattern = (
            r"[1-9][0-9]{0,19}"
            if key.startswith("run_")
            else (r"[0-9a-f]{64}" if key == "contract_sha256" else r"[0-9a-f]{40}")
        )
        check(receipt[key] is None or inputs.matches(receipt[key], pattern))
    check(all(receipt[key] is False for key in DECISIONS))
    check(isinstance(receipt["families"], dict))
    families = cast(Record, receipt["families"])
    check(not families or families.keys() == set(inputs.FAMILIES))
    for family in families.values():
        check(isinstance(family, dict) and family.keys() == failed_family("guard").keys())
        family = cast(Record, family)
        check(family["status"] in {"completed", "failed"})
        check(type(family["native_receiver_match"]) is bool)
        check(type(family["diagnostic_tail_parity"]) is bool)
        for key in COUNTERS:
            check(type(family[key]) is int and 0 <= family[key] <= 1_000_000_000)
        if family["status"] == "completed":
            check(family["failure_stage"] is None and family["native_receiver_match"] is True)
            check(family["tested_sets"] > 0 and family["numeric_comparisons"] > 0)
            if family["diagnostic_tail_parity"]:
                check(not any(family[key] for key in COUNTERS[3:]))
        else:
            check(family == failed_family(family["failure_stage"]))
    if receipt["status"] == "completed":
        check(receipt["failure_stage"] is None)
        check(all(receipt[key] is not None for key in IDENTITY_KEYS))
        check(families.keys() == set(inputs.FAMILIES))
        check(all(family["status"] == "completed" for family in families.values()))
    else:
        check(isinstance(receipt["failure_stage"], str) and receipt["failure_stage"] in STAGES)


def load_contract(root: Path) -> Record:
    value = inputs.acquisition.record(root / CONTRACT)
    check(
        value.keys()
        == {
            "schema",
            "inputs",
            "reference_companion",
            "reactome",
            "families",
            "collections",
            "tolerance",
            "protocol",
            "packages",
            "r_runtime",
            "native_options",
            "diagnostic_recurrence",
            "decisions",
        }
    )
    check(value["schema"] == "kabuki-enrichment-empirical-v1")
    for key, path in (
        ("inputs", inputs.CONTRACT_FILE),
        ("reference_companion", COMPANION),
        ("protocol", PROTOCOL),
    ):
        check(value[key] == {"path": path, "sha256": inputs.qc.digest(root / path)})
    check(value["families"] == inputs.load_contract(root)["families"])
    check(value["collections"] == ["GO", "Reactome"])
    check(
        value["tolerance"]
        == {
            "absolute": 1e-12,
            "relative": 1e-12,
            "rule": "absolute_or_relative",
            "bh_threshold": 0.05,
            "bh_inclusive": True,
        }
    )
    check(
        value["native_options"]
        == {
            "array.type": "450K",
            "genomic.features": "ALL",
            "prior.prob": True,
            "equiv.cpg": True,
            "fract.counts": True,
            "sig.genes": False,
            "plot.bias": False,
        }
    )
    check(
        value["diagnostic_recurrence"]
        == {"max_draws": 1000, "incomplete_family_bh": "unavailable", "replacement": False}
    )
    check(value["r_runtime"] == {"minimum": "4.5.0", "maximum_exclusive": "4.6.0"})
    check(value["decisions"] == dict.fromkeys((*DECISIONS, "clinical_use"), False))
    inputs.pin(value["reactome"])
    return value


def reference_inventory(root: Path, contract: Record) -> tuple[list[dict[str, str]], Record]:
    companion = inputs.acquisition.record(
        root / COMPANION, expected_digest=contract["reference_companion"]["sha256"]
    )
    candidates = [
        row
        for row in companion["later_source_closure"]["received_metadata"]
        if row["path"].endswith("/native-installed-inputs.tsv")
    ]
    check(len(candidates) == 1)
    raw = candidates[0]["raw_utf8"].encode("utf-8")
    check(len(raw) == candidates[0]["size_bytes"])
    check(inputs.acquisition.digest(raw) == candidates[0]["sha256"])
    rows = [
        dict(zip(INVENTORY_COLUMNS, row, strict=True))
        for row in inputs.qc.tsv_rows(io.StringIO(raw.decode("utf-8")), INVENTORY_COLUMNS)
    ]
    check(len(rows) == 13)
    check({row["package"]: row["version"] for row in rows} == contract["packages"])
    functions = {
        Path(row["path"]).name: {
            "bytes": row["original_size_bytes"],
            "sha256": row["original_sha256"],
        }
        for row in companion["original_byte_linkage"]["required_original_members"]
        if Path(row["path"]).name.startswith("native-function-")
        and row["path"].endswith(".R")
        and row["byte_identical"] is True
    }
    check(len(functions) == 8)
    return rows, functions


def verify_reference_exchange(
    folder: Path, inventory: list[dict[str, str]], functions: Record
) -> None:
    path = folder / "native-installed-inputs.tsv"
    check(path.stat().st_size <= 65536)
    with path.open(encoding="utf-8", newline="") as handle:
        actual = [
            dict(zip(INVENTORY_COLUMNS, row, strict=True))
            for row in inputs.qc.tsv_rows(handle, INVENTORY_COLUMNS)
        ]
    check(actual == inventory)
    for name, pin in functions.items():
        inputs.checked_file(folder / name, pin)


def counter(value: object) -> int:
    check(inputs.matches(value, r"0|[1-9][0-9]{0,9}"))
    number = int(cast(str, value))
    check(number <= 1_000_000_000)
    return number


def make_private_output(root: Path, output: Path) -> Path:
    output = inputs.private_path(root, output)
    output.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    output.mkdir(mode=0o700)
    return output


def run_private(
    command: list[str],
    folder: Path,
    label: str,
    seconds: int,
    *,
    termination_grace_seconds: int = 5,
    child_environment: dict[str, str] | None = None,
) -> None:
    """Bound and reap this process group; retain commands and outcomes privately."""

    def interrupt(_signum: int, _frame: FrameType | None) -> NoReturn:
        raise KeyboardInterrupt

    check(1 <= termination_grace_seconds <= 30)
    environment = dict(os.environ)
    if child_environment is not None:
        check(type(child_environment) is dict)
        check(child_environment.keys() == {"LD_LIBRARY_PATH"})
        value = cast(object, child_environment["LD_LIBRARY_PATH"])
        check(isinstance(value, str))
        value = cast(str, value)
        check(0 < len(value.encode("utf-8")) <= 4096)
        check(re.search(r"[\x00-\x1f\x7f]", value) is None)
        environment["LD_LIBRARY_PATH"] = value
    environment["RUSTUP_AUTO_INSTALL"] = "0"
    before_usage: resource.struct_rusage | None = None
    try:
        before_usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    except Exception:
        pass
    started = time.monotonic()
    outcome = "not_started"
    returncode: int | None = None
    handlers = {sig: signal.signal(sig, interrupt) for sig in (signal.SIGINT, signal.SIGTERM)}
    try:
        with (
            inputs.exchange.private_stream(folder / f"{label}.stdout") as stdout,
            inputs.exchange.private_stream(folder / f"{label}.stderr") as stderr,
        ):
            process = subprocess.Popen(
                command,
                cwd=ROOT,
                stdin=subprocess.DEVNULL,
                stdout=stdout,
                stderr=stderr,
                start_new_session=True,
                env=environment,
            )
            try:
                returncode = process.wait(timeout=seconds)
                outcome = "succeeded" if returncode == 0 else "failed"
            except subprocess.TimeoutExpired:
                outcome = "timed_out"
                raise
            except BaseException:
                outcome = "interrupted"
                raise
            finally:
                # Repeated cancellation must not interrupt bounded group cleanup.
                for sig in handlers:
                    signal.signal(sig, signal.SIG_IGN)
                for sig in (signal.SIGTERM, signal.SIGKILL):
                    try:
                        os.killpg(process.pid, sig)
                    except ProcessLookupError:
                        pass
                    try:
                        process.wait(timeout=termination_grace_seconds)
                    except subprocess.TimeoutExpired:
                        if sig == signal.SIGKILL:
                            raise
                returncode = process.returncode
        check(returncode == 0)
    finally:
        elapsed = time.monotonic() - started
        observation: Record | None = None
        if returncode is not None:
            try:
                observation = performance_profile.waited_child_observation(
                    before_usage, resource.getrusage(resource.RUSAGE_CHILDREN)
                )
            except Exception:
                # Descriptive accounting cannot replace a command's original outcome.
                pass
        try:
            inputs.qc.private_json(
                folder / f"{label}-execution.json",
                {
                    "command": command,
                    "status": outcome,
                    "exit_code": returncode,
                    "timeout_seconds": seconds,
                    "termination_grace_seconds": termination_grace_seconds,
                    "elapsed_seconds": elapsed,
                    "resource_observation": observation,
                    "resource_unavailable_reason": None
                    if observation is not None
                    else "unavailable",
                },
            )
        finally:
            for sig, handler in handlers.items():
                signal.signal(sig, handler)


def source_identity(root: Path) -> Record:
    source = inputs.source_identity(root)
    check(not inputs.git_value(root, "status", "--porcelain", "--untracked-files=all"))
    source["empirical_files"] = {
        path: inputs.qc.digest(root / path)
        for path in (
            CONTRACT,
            PROTOCOL,
            COMPANION,
            NATIVE,
            RUST,
            "scripts/kabuki_empirical_enrichment.py",
            "scripts/kabuki_enrichment_diagnostics.py",
            "scripts/performance_profile.py",
            "tools/sesame-rs/Cargo.lock",
            ".github/workflows/kabuki-private-inputs.yml",
        )
    }
    return source


def verify_inputs(root: Path, folder: Path, identity: Record, contract: Record) -> Record:
    folder = inputs.private_path(root, folder)
    original = inputs.load_contract(root)
    private = inputs.acquisition.record(folder / "receipt.json")
    check(
        private.keys()
        == {
            "public",
            "source_sha256",
            "member_pins",
            "accepted_source_revision",
            "protocol_sha256",
            "n1_sha256",
            "admission_sha256",
        }
    )
    public = private["public"]
    inputs.validate_public_receipt(public)
    check(public["status"] == "received")
    for key in ("source_revision", "source_tree", "run_id", "run_attempt"):
        check(public[key] == identity[key])
    check(public["contract_sha256"] == contract["inputs"]["sha256"])
    check(public["archive_sha256"] == original["archive"]["sha256"])
    check(public["families"] == original["families"] == contract["families"])
    for key in ("accepted_source_revision", "protocol_sha256", "n1_sha256", "admission_sha256"):
        check(private[key] == original[key])
    check(
        private["source_sha256"]
        == {name: inputs.qc.digest(root / name) for name in inputs.SOURCE_FILES}
    )
    check(private["member_pins"] == original["members"])
    inputs.checked_file(folder / "accepted.zip", original["archive"])
    members = {suffix: folder / "members" / name for suffix, name in inputs.MEMBERS.items()}
    for suffix, path in members.items():
        inputs.checked_file(path, original["members"][suffix])
    inputs.verify_receipts(members, original)
    for name, pin in public["outputs"].items():
        inputs.checked_file(folder / name, pin)
    return {"receipt": inputs.file_pin(folder / "receipt.json"), "outputs": public["outputs"]}


R_PREFLIGHT = r"""
args <- commandArgs(trailingOnly=TRUE)
spec <- read.delim(args[1],check.names=FALSE,quote="",comment.char="",colClasses="character")
stopifnot(getRversion()>="4.5.0",getRversion()<"4.6.0")
for(package in unique(spec$package)) {
    stopifnot(requireNamespace(package,quietly=TRUE),
        identical(as.character(packageVersion(package)),unique(spec$version[spec$package==package])))
}
paths <- vapply(seq_len(nrow(spec)),function(i)
    normalizePath(system.file(spec$relative_path[i],package=spec$package[i],mustWork=TRUE),
                  mustWork=TRUE),character(1))
writeLines(paths,args[2],useBytes=TRUE)
functions <- list(getMappedEntrezIDs=missMethyl::getMappedEntrezIDs,
    getFlatAnnotation=getFromNamespace(".getFlatAnnotation","missMethyl"),
    estimatePWF=getFromNamespace(".estimatePWF","missMethyl"),
    tricubeMovingAverage=limma::tricubeMovingAverage,
    gometh=missMethyl::gometh,gsameth=missMethyl::gsameth,
    pWNCHypergeo=BiasedUrn::pWNCHypergeo,dWNCHypergeo=BiasedUrn::dWNCHypergeo)
for(name in names(functions)) writeLines(deparse(functions[[name]],control="all"),
    file.path(args[3],paste0("native-function-",name,".R")),useBytes=TRUE)
capture.output(sessionInfo(),file=file.path(args[3],"session-info.txt"))
"""


def prepare_runtime(
    root: Path, output: Path, inventory: list[dict[str, str]], functions: Record
) -> tuple[str, Path]:
    """Use an already approved offline runtime; never install on or register a host."""
    rscript = shutil.which("Rscript")
    check(rscript is not None and shutil.which("cargo") is not None)
    preflight = output / "runtime"
    preflight.mkdir(mode=0o700)
    table = preflight / "expected-inputs.tsv"
    inputs.exchange.write_table(
        table, INVENTORY_COLUMNS, [[row[key] for key in INVENTORY_COLUMNS] for row in inventory]
    )
    paths = preflight / "installed-paths.txt"
    run_private(
        [
            cast(str, rscript),
            "--vanilla",
            "-e",
            R_PREFLIGHT,
            str(table),
            str(paths),
            str(preflight),
        ],
        preflight,
        "r-preflight",
        180,
    )
    check(paths.stat().st_size <= 65536)
    installed = paths.read_text(encoding="utf-8").splitlines()
    check(len(installed) == len(inventory))
    for path, row in zip(installed, inventory, strict=True):
        actual = Path(path)
        check(actual.is_absolute())
        inputs.checked_file(actual, {"bytes": counter(row["size_bytes"]), "sha256": row["sha256"]})
    for name, pin in functions.items():
        inputs.checked_file(preflight / name, pin)
    run_private(
        [
            "cargo",
            "+1.95.0",
            "build",
            "--locked",
            "--offline",
            "--release",
            "--manifest-path",
            str(root / "tools/sesame-rs/Cargo.toml"),
            "-p",
            "meth-enrichment",
            "--example",
            "qualify_enrichment",
        ],
        preflight,
        "rust-build",
        600,
    )
    binary = root / "tools/sesame-rs/target/release/examples/qualify_enrichment"
    check(binary.is_file() and not binary.is_symlink())
    inputs.qc.private_json(
        preflight / "executables.json",
        {
            "Rscript": inputs.file_pin(Path(cast(str, rscript)).resolve(strict=True)),
            "candidate": inputs.file_pin(binary),
        },
    )
    return cast(str, rscript), binary


def assess_summary(folder: Path, family: str) -> Record:
    value = inputs.acquisition.record(folder / "summary.json")
    extra_counters = (
        "diagnostic_terms",
        "native_exact_zero_fallbacks",
        "native_urn_cases",
        "native_urn_mismatches",
        "native_urn_errors",
    )
    check(
        value.keys()
        == {
            "schema",
            "input_family",
            "native_mapping_pwf_family_receiver",
            "qualified_fixture",
            "maximum_absolute_error",
            "diagnostic_native_tail_parity",
            "standalone_native_replacement_qualified",
            "scientific_admission",
            *COUNTERS,
            *extra_counters,
        }
    )
    check(value["schema"] == "kabuki-enrichment-comparison-summary-v1")
    check(value["input_family"] == family and value["qualified_fixture"] == f"Kabuki_{family}")
    check(value["native_mapping_pwf_family_receiver"] == "passed")
    check(value["standalone_native_replacement_qualified"] is False)
    check(value["scientific_admission"] is False)
    error = value["maximum_absolute_error"]
    check(type(error) in (float, int) and math.isfinite(error) and error >= 0)
    for key in (*COUNTERS, *extra_counters):
        check(type(value[key]) is int and 0 <= value[key] <= 1_000_000_000)
    check(value["diagnostic_terms"] == value["tested_sets"])
    check(type(value["diagnostic_native_tail_parity"]) is bool)
    return {
        "status": "completed",
        "failure_stage": None,
        "native_receiver_match": True,
        "diagnostic_tail_parity": value["diagnostic_native_tail_parity"],
        **{key: value[key] for key in COUNTERS},
    }


def run_family(
    root: Path,
    folder: Path,
    reference: Path,
    output: Path,
    family: str,
    rscript: str,
    binary: Path,
    inventory: list[dict[str, str]],
    functions: Record,
    received: Record,
) -> Record:
    stage = "output"
    try:
        attempt = output / family
        attempt.mkdir(mode=0o700)
        exchange = attempt / "exchange"
        stage = "native"
        run_private(
            [
                rscript,
                "--vanilla",
                str(root / NATIVE),
                "--kabuki-family",
                family,
                str(folder / f"{family}-universe.tsv"),
                str(folder / f"{family}-foreground.tsv"),
                str(reference),
                str(exchange),
            ],
            attempt,
            "native",
            540,
        )
        stage = "identity"
        verify_reference_exchange(exchange, inventory, functions)
        metadata = inputs.inference.read_kv(exchange / "metadata.tsv")
        for field, path in (
            ("universe_sha256", f"{family}-universe.tsv"),
            ("foreground_sha256", f"{family}-foreground.tsv"),
        ):
            check(metadata[field] == received["outputs"][path]["sha256"])
        check(metadata["generator_sha256"] == inputs.qc.digest(root / NATIVE))
        stage = "rust"
        run_private([str(binary), "--kabuki-family", family, str(exchange)], attempt, "rust", 180)
        stage = "assessment"
        result = assess_summary(exchange, family)
        verify_reference_exchange(exchange, inventory, functions)
        return result
    except Exception:
        return failed_family(stage)


def run(root: Path, folder: Path, reference: Path, output: Path) -> Record:
    stage = "guard"
    identity: Record = {}
    previous_umask: int | None = None
    try:
        identity.update(inputs.execution_guard())
        check(os.environ.get("KABUKI_EMPIRICAL_ENRICHMENT_ENABLED") == "true")
        root = root.resolve(strict=True)
        stage = "source"
        source = source_identity(root)
        identity.update({key: source[key] for key in ("source_revision", "source_tree")})
        stage = "contract"
        contract = load_contract(root)
        identity["contract_sha256"] = inputs.qc.digest(root / CONTRACT)
        inventory, functions = reference_inventory(root, contract)
        stage = "output"
        previous_umask = os.umask(0o077)
        folder = inputs.private_path(root, folder)
        output = make_private_output(root, output)
        check(not output.is_relative_to(folder) and not folder.is_relative_to(output))
        stage = "reference"
        reference = reference.absolute()
        inputs.checked_file(reference, contract["reactome"])
        stage = "runtime"
        rscript, binary = prepare_runtime(root, output, inventory, functions)
        stage = "inputs"
        received = verify_inputs(root, folder, identity, contract)
        families = {
            family: run_family(
                root,
                folder,
                reference,
                output,
                family,
                rscript,
                binary,
                inventory,
                functions,
                received,
            )
            for family in inputs.FAMILIES
        }
        stage = "recheck"
        check(verify_inputs(root, folder, identity, contract) == received)
        check(source_identity(root) == source)
        inputs.checked_file(reference, contract["reactome"])
        receipt = failure_receipt("assessment", identity)
        receipt["families"] = families
        diagnostic_pin: Record | None = None
        if all(family["status"] == "completed" for family in families.values()):
            stage = "assessment"
            exchanges = {family: output / family / "exchange" for family in inputs.FAMILIES}
            expected: Record = {}
            total_bytes = 0
            try:
                for family, exchange in exchanges.items():
                    pins: Record = {}
                    for name in diagnostics.FILES:
                        path = exchange / name
                        check(path.is_file() and not path.is_symlink())
                        size = path.stat().st_size
                        total_bytes += size
                        check(0 < size <= diagnostics.MAX_FILE_BYTES)
                        check(total_bytes <= diagnostics.MAX_TOTAL_BYTES)
                        pins[name] = inputs.file_pin(path)
                    expected[family] = {
                        **contract["families"][family],
                        "generator_sha256": source["empirical_files"][NATIVE],
                        "universe_sha256": received["outputs"][f"{family}-universe.tsv"]["sha256"],
                        "foreground_sha256": received["outputs"][f"{family}-foreground.tsv"][
                            "sha256"
                        ],
                        "files": pins,
                    }
                diagnostic_path = output / "diagnostics.json"
                diagnostics.write_diagnostics(
                    exchanges, diagnostic_path, identity=identity, expected=expected
                )
                diagnostic_pin = inputs.file_pin(diagnostic_path)
            except Exception as error:
                inputs.qc.private_json(
                    output / "diagnostics-failure.json",
                    {
                        "stage": stage,
                        "error_type": type(error).__name__,
                        "error": str(error)[:16384],
                    },
                )
                raise
            receipt.update(status="completed", failure_stage=None)
        stage = "receipt"
        validate_public_receipt(receipt)
        inputs.qc.private_json(
            output / "receipt.json",
            {
                "public": receipt,
                "input_receiving": received,
                "source": source,
                "diagnostics": diagnostic_pin,
            },
        )
        return receipt
    except Exception:
        return failure_receipt(stage, identity)
    finally:
        if previous_umask is not None:
            os.umask(previous_umask)


def main(argv: list[str] | None = None) -> int:
    parser = inputs.PrivateParser(add_help=False)
    for name in ("inputs", "reactome", "out"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    try:
        args: argparse.Namespace = parser.parse_args(argv)
        receipt = run(ROOT, args.inputs.absolute(), args.reactome.absolute(), args.out.absolute())
        validate_public_receipt(receipt)
    except Exception:
        receipt = failure_receipt("guard")
    print(json.dumps(receipt, sort_keys=True, allow_nan=False))
    return 0 if receipt["status"] == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
