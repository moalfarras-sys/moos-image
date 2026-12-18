"""Private bare-repository regression for scripts/review/ostree-origin.py."""
import importlib.util
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

TOOL = Path(__file__).resolve().parents[1] / "scripts/review/ostree-origin.py"
spec = importlib.util.spec_from_file_location("origin_review", TOOL)
review = importlib.util.module_from_spec(spec)
try:
    spec.loader.exec_module(review)
except (ImportError, ValueError):
    review = None
else:
    Gio, GLib, OSTree = review.Gio, review.GLib, review.OSTree


def commit_fixture(base):
    """Feed explicit metadata as an importer does. A directory commit drops origin."""
    directory = base / "tree"
    directory.mkdir()
    source = base / "source"
    source.write_bytes(b"known payload")
    repo = OSTree.Repo.new(Gio.File.new_for_path(str(base / "repo")))
    repo.create(OSTree.RepoMode.BARE, None)
    file = Gio.File.new_for_path(str(source))
    info = file.query_info("standard::*,unix::*", Gio.FileQueryInfoFlags.NOFOLLOW_SYMLINKS, None)
    attrs = {key: os.getxattr(source, key) for key in os.listxattr(source)}
    attrs["user.overlay.origin"] = b""
    pairs = [(os.fsencode(key) + b"\0", value) for key, value in sorted(attrs.items())]
    _, stream, size = OSTree.raw_file_to_content_stream(
        file.read(None), info, GLib.Variant("a(ayay)", pairs), None
    )
    _, digest = repo.write_content(None, stream, size, None)
    key = OSTree.checksum_from_bytes(digest)
    tree = OSTree.MutableTree.new()
    repo.write_directory_to_mtree(Gio.File.new_for_path(str(directory)), tree, None, None)
    tree.replace_file("attribute", key)
    _, root = repo.write_mtree(tree, None)
    _, commit = repo.write_commit(None, "origin fixture", None, None, root, None)
    repo.set_ref_immediate(None, "test", commit, None)
    return key


@unittest.skipIf(review is None, "native OSTree introspection bindings required")
class OriginReview(unittest.TestCase):
    def test_only_the_intact_object_reproduces_both_checksums(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            key = commit_fixture(base)
            path = base / "repo/objects" / key[:2] / (key[2:] + ".file")
            self.assertEqual(path.read_bytes(), b"known payload")
            self.assertEqual(os.getxattr(path, review.ORIGIN), b"")
            self.assertFalse(path.is_symlink())
            self.assertEqual(path.stat().st_nlink, 1)
            for intact in (True, False):
                if not intact:
                    path.write_bytes(b"changed payload")
                result = subprocess.run(
                    ["ostree", "--repo=repo", "fsck", "--all"], cwd=base,
                    env={**os.environ, "LC_ALL": "C"}, stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT, text=True, timeout=30
                )
                if intact and result.returncode == 0:
                    # A newer reader may include the attribute. Still require real damage detection.
                    continue
                self.assertNotEqual(result.returncode, 0)
                pairs = [review.PAIR.search(line).groups() for line in result.stdout.splitlines()
                         if "Corrupted file object" in line]
                self.assertEqual(len(pairs), 1, result.stdout)
                obj, expected, actual = pairs[0]
                self.assertEqual((obj, expected), (key, key))
                self.assertEqual(review.reproduce(path, expected, actual), intact)
                self.assertEqual(os.getxattr(path, review.ORIGIN), b"")


if __name__ == "__main__":
    unittest.main()
