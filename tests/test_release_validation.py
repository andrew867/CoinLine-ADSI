"""Synthetic release record contract tests, never actual approval evidence."""

import json
from pathlib import Path
import tempfile
import unittest

from deploy import alpha_manifest, validate_release
from test_bootstrap import ROOT, fixture_manifest


class ReleaseValidationTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.namespace = "ghcr.io/example/fixture"
        self.document = fixture_manifest(ROOT)
        self.commit = self.document["source_commit"]
        for name, component in list(self.document["components"].items()):
            self.document["components"][name] = {**component, "repository": f"{self.namespace}/{name}" if name != "postgres" else "postgres",
                                                 "revision": self.commit}
        path = self.root / "fixture.json"
        path.write_text("synthetic test asset only", encoding="utf-8")
        self.asset = {"name": path.name, "sha256": alpha_manifest.sha256(path)}
        for name in ("bundle", "source_bundle"):
            self.document["compose"][name] = self.asset
        chain = self.document["supply_chain"]
        chain.update(sboms=[self.asset], provenance=[self.asset], notices=self.asset, review_report=self.asset)
        self.document["components"]["gateway"]["module_inventory"] = self.asset
        self.report = {"candidate_only": False, "source_commit": self.commit, "cases": self.document["verification"]["cases"],
                       "ci_run": self.document["verification"]["ci_run"],
                       "components": {name: value["digest"] for name, value in self.document["components"].items()}}
        self.manifest = self.root / "coinline-release.json"
        self.review = {"distribution_approved": True, "unresolved": [], "source_commit": self.commit,
                       "components": {name: value["digest"] for name, value in self.document["components"].items()}}

    def write(self):
        review = self.root / "review.json"
        review.write_text(json.dumps(self.review), encoding="utf-8")
        self.document["supply_chain"]["review_report"] = {"name": review.name, "sha256": alpha_manifest.sha256(review)}
        report = self.root / "report.json"
        report.write_text(json.dumps(self.report), encoding="utf-8")
        self.document["verification"]["report"] = {"name": report.name, "sha256": alpha_manifest.sha256(report)}
        self.manifest.write_text(json.dumps(self.document), encoding="utf-8")

    def validate(self):
        self.write()
        return validate_release.validate(self.manifest, ROOT, self.commit, self.document["release_tag"], self.namespace)

    def test_structural_fixture(self):
        self.assertEqual(self.validate(), self.document)

    def test_candidate_and_mismatched_digest_report_rejected(self):
        self.report["candidate_only"] = True
        with self.assertRaisesRegex(ValueError, "Approval report"):
            self.validate()
        self.report["candidate_only"] = False
        self.report["components"]["app"] = "sha256:" + "b" * 64
        with self.assertRaisesRegex(ValueError, "Approval report"):
            self.validate()

    def test_missing_review_asset_and_unlisted_file_rejected(self):
        (self.root / "extra.txt").write_text("unlisted")
        with self.assertRaisesRegex(ValueError, "unlisted"):
            self.validate()
        (self.root / "extra.txt").unlink()
        (self.root / "fixture.json").write_text("changed")
        with self.assertRaisesRegex(ValueError, "mismatched release asset"):
            self.validate()

    def test_wrong_revision_and_missing_mandatory_gate_rejected(self):
        self.document["components"]["gateway"]["revision"] = "b" * 40
        with self.assertRaisesRegex(ValueError, "revision"):
            self.validate()
        self.document["components"]["gateway"]["revision"] = self.commit
        self.document["verification"]["cases"]["AT06"] = "NOT APPLICABLE"
        with self.assertRaisesRegex(ValueError, "schema"):
            self.validate()

    def test_unresolved_distribution_review_rejected(self):
        self.review["distribution_approved"] = False
        self.review["unresolved"] = ["Synthetic unresolved source inventory"]
        with self.assertRaisesRegex(ValueError, "Distribution review"):
            self.validate()
