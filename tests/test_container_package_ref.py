import unittest

from scripts.container_package_ref import digest, push_digest, version


class PackageRefTests(unittest.TestCase):
    def test_single_project_version(self):
        self.assertEqual(version("  version: '1.0.0',\n"), "1.0.0")
        for text in ("version: 'dev'", "version: '1.0.0'\nversion: '2.0.0'\n"):
            with self.assertRaises(ValueError):
                version(text)

    def test_exact_registry_digest_only(self):
        sha = "sha256:" + "a" * 64
        self.assertEqual(digest(sha), sha)
        for bad in ("latest", sha + "\n", "sha256:" + "F" * 64):
            with self.assertRaises(ValueError):
                digest(bad)

    def test_push_reports_exactly_one_manifest_digest(self):
        sha = "sha256:" + "a" * 64
        line = f"1.0.0-preview.42.1: digest: {sha} size: 123\n"
        self.assertEqual(push_digest("abc: Layer already exists\n" + line), sha)
        for bad in ("Layer already exists\n", line + line, line.replace(sha, "sha256:deadbeef")):
            with self.assertRaises(ValueError):
                push_digest(bad)
