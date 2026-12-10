from __future__ import annotations

import hashlib
import io
import os
import sys
import tarfile
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bootstrap


class HostedBootstrapTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.destination = self.root / "bin"
        self.payloads = {}
        self.pins = {}
        for name, version in bootstrap.CARGO_TOOLS.items():
            member = f"package/{name}"
            url = f"https://example.invalid/{name}"
            data = self.archive(member, name.encode())
            self.payloads[url] = data
            self.pins[name] = (version, url, member, len(data), hashlib.sha256(data).hexdigest())

    @staticmethod
    def archive(member, contents, link=False):
        payload = io.BytesIO()
        with tarfile.open(fileobj=payload, mode="w:gz") as tar:
            info = tarfile.TarInfo(member)
            if link:
                info.type = tarfile.SYMTYPE
                info.linkname = "elsewhere"
                tar.addfile(info)
            else:
                info.size = len(contents)
                tar.addfile(info, io.BytesIO(contents))
        return payload.getvalue()

    def install(self, system="Linux", machine="x86_64"):
        with (
            patch.object(bootstrap.platform, "system", return_value=system),
            patch.object(bootstrap.platform, "machine", return_value=machine),
            patch.object(bootstrap, "HOSTED_CARGO_TOOLS", self.pins),
            patch.object(bootstrap, "download", side_effect=self.payloads.__getitem__),
            redirect_stdout(io.StringIO()),
        ):
            bootstrap.install_hosted_cargo(self.destination)

    def test_installs_only_reviewed_members_and_replaces_existing_binary(self):
        self.destination.mkdir()
        target = self.destination / "cargo-llvm-cov"
        target.write_bytes(b"old")
        self.install()
        self.assertEqual(set(p.name for p in self.destination.iterdir()), set(self.pins))
        for name in self.pins:
            target = self.destination / name
            self.assertEqual(target.read_bytes(), name.encode())
            self.assertTrue(target.stat().st_mode & 0o100)

    def test_rejects_unsupported_platform_and_stale_pin(self):
        for system, machine in (("Darwin", "x86_64"), ("Linux", "aarch64")):
            with self.subTest(system=system, machine=machine), self.assertRaises(ValueError):
                self.install(system, machine)
            self.assertFalse(self.destination.exists())
        name = "cargo-llvm-cov"
        self.pins[name] = ("0.0.0", *self.pins[name][1:])
        with self.assertRaises(ValueError):
            self.install()
        self.assertFalse(self.destination.exists())

    def test_bad_archive_is_not_installed(self):
        name = "cargo-llvm-cov"
        version, url, member, _, _ = self.pins[name]
        original = self.payloads[url]
        self.payloads[url] = original + b"extra"
        with self.assertRaises(ValueError):
            self.install()
        self.assertFalse((self.destination / name).exists())
        self.payloads[url] = bytes([original[0] ^ 1]) + original[1:]
        with self.assertRaises(ValueError):
            self.install()
        self.assertFalse((self.destination / name).exists())
        for archive, error in (
            (self.archive(member, b"", link=True), ValueError),
            (self.archive("unexpected", b"data"), KeyError),
        ):
            with self.subTest(error=error):
                self.payloads[url] = archive
                self.pins[name] = (
                    version,
                    url,
                    member,
                    len(archive),
                    hashlib.sha256(archive).hexdigest(),
                )
                with self.assertRaises(error):
                    self.install()
                self.assertFalse((self.destination / name).exists())

    def test_hosted_route_retains_rustup_and_native_checks(self):
        arguments = ["bootstrap.py", "--hosted-prebuilt", "--bin-dir", str(self.root)]
        with (
            patch.object(sys, "argv", arguments),
            patch.dict(os.environ, {"CARGO_HOME": str(self.root / "cargo")}),
            patch.object(bootstrap.subprocess, "run") as execute,
            patch.object(bootstrap, "install_hosted_cargo") as hosted,
            patch.object(bootstrap, "install_native") as native,
            patch.object(bootstrap, "install_engine") as context_engine,
            redirect_stdout(io.StringIO()),
        ):
            bootstrap.main()
        self.assertEqual(execute.call_count, 1)
        self.assertEqual(
            execute.call_args.args[0][:4], ["rustup", "toolchain", "install", bootstrap.RUST]
        )
        hosted.assert_called_once_with(self.root / "cargo/bin")
        native.assert_called_once_with(self.root)
        context_engine.assert_called_once()

    def test_default_and_native_only_preserve_original_commands(self):
        for native_only in (False, True):
            arguments = ["bootstrap.py", "--bin-dir", str(self.root)]
            if native_only:
                arguments.append("--native-only")
            with (
                self.subTest(native_only=native_only),
                patch.object(sys, "argv", arguments),
                patch.object(bootstrap.subprocess, "run") as execute,
                patch.object(bootstrap, "install_hosted_cargo") as hosted,
                patch.object(bootstrap, "install_native") as native,
                patch.object(bootstrap, "install_engine") as context_engine,
                redirect_stdout(io.StringIO()),
            ):
                bootstrap.main()
                hosted.assert_not_called()
                native.assert_called_once_with(self.root)
                context_engine.assert_called_once()
                if native_only:
                    execute.assert_not_called()
                else:
                    self.assertEqual(execute.call_count, 1 + len(bootstrap.CARGO_TOOLS))
                    for name, version in bootstrap.CARGO_TOOLS.items():
                        execute.assert_any_call(
                            [
                                "cargo",
                                f"+{bootstrap.RUST}",
                                "install",
                                name,
                                "--locked",
                                "--version",
                                version,
                            ],
                            check=True,
                        )

    def test_replacement_does_not_follow_symlink(self):
        self.destination.mkdir()
        outside = self.root / "outside"
        outside.write_bytes(b"must remain unchanged")
        target = self.destination / "cargo-audit"
        target.symlink_to(outside)
        self.install()
        self.assertFalse(target.is_symlink())
        self.assertEqual(target.read_bytes(), b"cargo-audit")
        self.assertEqual(outside.read_bytes(), b"must remain unchanged")
