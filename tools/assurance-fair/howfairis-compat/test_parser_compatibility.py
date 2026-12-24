"""Offline acceptance tests for the proposed howfairis compatibility build."""

import importlib.metadata as metadata
import unittest
import warnings

from howfairis.__version__ import __version__
from howfairis.compliance import Compliance
from howfairis.readme import Readme
from howfairis.readme_format import ReadmeFormat


class ParserCompatibilityTests(unittest.TestCase):
    def test_exact_distribution_declares_the_target_dependency(self) -> None:
        self.assertEqual(metadata.version("docutils"), "0.23.1")
        self.assertEqual(metadata.version("howfairis"), "0.14.2+rv.1")
        self.assertEqual(__version__, metadata.version("howfairis"))
        requirements = {
            item.replace(" ", "").lower()
            for item in metadata.requires("howfairis") or ()
        }
        self.assertIn("docutils==0.23.1", requirements)

    def test_rst_visible_text_and_comment_filtering(self) -> None:
        source = (
            "First visible paragraph.\n\n"
            ".. Hidden ordinary comment.\n"
            "   Another hidden line.\n\n"
            "Second visible paragraph.\n"
        )
        with warnings.catch_warnings():
            warnings.simplefilter("error", DeprecationWarning)
            readme = Readme(
                filename="README.rst",
                text=source,
                file_format=ReadmeFormat.RESTRUCTUREDTEXT,
            )
        self.assertIn("First visible paragraph.", readme.text)
        self.assertIn("Second visible paragraph.", readme.text)
        self.assertNotIn("Hidden ordinary comment.", readme.text)
        self.assertNotIn("Another hidden line.", readme.text)

    def test_visible_badge_preserves_all_five_individual_values(self) -> None:
        expected = Compliance(
            repository=True,
            license_=False,
            registry=True,
            citation=False,
            checklist=True,
        )
        for file_format in ReadmeFormat:
            with self.subTest(file_format=file_format):
                readme = Readme(
                    text=expected.calc_badge(file_format),
                    file_format=file_format,
                )
                self.assertEqual(readme.get_compliance(), expected)

    def test_commented_badge_does_not_become_a_recommendation(self) -> None:
        badge = Compliance(
            repository=True,
            license_=True,
            registry=True,
            citation=True,
            checklist=True,
        ).badge_image_url()
        for file_format, source in (
            (ReadmeFormat.MARKDOWN, f"Visible.\n\n<!-- {badge} -->\n"),
            (ReadmeFormat.RESTRUCTUREDTEXT, f"Visible.\n\n.. {badge}\n"),
        ):
            with self.subTest(file_format=file_format):
                readme = Readme(text=source, file_format=file_format)
                self.assertNotIn(badge, readme.text)
                self.assertIsNone(readme.get_compliance())


if __name__ == "__main__":
    unittest.main()
