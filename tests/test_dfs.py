import unittest
import tempfile
import os
import subprocess
from unittest.mock import patch
from contextlib import nullcontext
from types import SimpleNamespace
from importlib import import_module
from src.Utils.FileIdentity import FileIdentity
from pathlib import Path

from src.Traversal.DFSTraversal import DFSTraversal


class TestDFSTraversal(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root_path = Path(self.temp_dir.name).resolve()
        self.traversal = DFSTraversal()

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_empty_directory(self):
        result = self.traversal.traverse(self.root_path)
        self.assertEqual(result, {})

    def test_single_file(self):
        file_path = self.root_path / "notes.txt"
        file_path.touch()
        stat_info = os.stat(file_path)
        info = (stat_info.st_dev, stat_info.st_ino)

        result = self.traversal.traverse(self.root_path)
        self.assertEqual(result, {info: [file_path]})

    def test_multiple_files(self):
        file_path1 = self.root_path / "notes.txt"
        file_path1.touch()
        stat_info1 = os.stat(file_path1)
        info1 = (stat_info1.st_dev, stat_info1.st_ino)

        file_path2 = self.root_path / "photo.png"
        file_path2.touch()
        stat_info2 = os.stat(file_path2)
        info2 = (stat_info2.st_dev, stat_info2.st_ino)

        expected = {info1: [file_path1], info2: [file_path2]}
        result = self.traversal.traverse(self.root_path)
        self.assertNotEqual(info1, info2)
        self.assertEqual(result, expected)

    def test_nested_directories(self):
        directory_path = self.root_path / "Project" / "Backend"
        directory_path.mkdir(parents=True)

        file_path = directory_path / "documents.md"
        file_path.touch()
        stat_info = os.stat(file_path)
        info = (stat_info.st_dev, stat_info.st_ino)

        result = self.traversal.traverse(self.root_path)
        self.assertEqual(result, {info: [file_path]})

    def test_symbolic_link_to_file(self):
        file_path = self.root_path / "notes.txt"
        file_path.touch()
        link = self.root_path / "shortcut.txt"
        link.symlink_to(file_path)

        stat_info = os.stat(file_path)
        info = (stat_info.st_dev, stat_info.st_ino)

        result = self.traversal.traverse(self.root_path)
        self.assertEqual(set(result), {info})
        self.assertCountEqual(result[info], [file_path, link])

    def test_symbolic_link_to_directory(self):
        directory_path = self.root_path / "Project"
        directory_path.mkdir()

        file_path = directory_path / "notes.txt"
        file_path.touch()
        stat_info = os.stat(file_path)
        info = (stat_info.st_dev, stat_info.st_ino)

        link = self.root_path / "shortcut.txt"
        link.symlink_to(directory_path, target_is_directory=True)

        ori_scandir = os.scandir
        # Verify both enumeration orders.
        for reverse in (False, True):
            with self.subTest(reverse=reverse):
                def simulated_scandir(path):
                    with ori_scandir(path) as entries:
                        res = sorted(entries, key=lambda entry: entry.name,
                                     reverse=reverse)
                    return nullcontext(res)

                with patch("src.Traversal.DFSTraversal.os.scandir",
                           side_effect=simulated_scandir):
                    result = self.traversal.traverse(self.root_path)

                self.assertEqual(result, {info: [file_path.resolve()]})

    def test_symbolic_link_cycle(self):
        directory_path = self.root_path / "Project" / "Backend"
        directory_path.mkdir(parents=True)

        link = directory_path / "shortcut.txt"
        link.symlink_to(directory_path.parent, target_is_directory=True)

        file_path = directory_path / "notes.txt"
        file_path.touch()
        stat_info = os.stat(file_path)
        info = (stat_info.st_dev, stat_info.st_ino)

        ori_scandir = os.scandir
        scanned = []

        def simulated_scandir(path):
            scanned.append(Path(path))
            # Fail immediately if a cycle causes extra scans.
            self.assertLessEqual(len(scanned), 3)
            return ori_scandir(path)

        with patch("src.Traversal.DFSTraversal.os.scandir",
                   side_effect=simulated_scandir):
            result = self.traversal.traverse(self.root_path)

        self.assertCountEqual(scanned, [self.root_path, directory_path.parent,
                                        directory_path])
        self.assertEqual(result, {info: [file_path]})

    def test_symbolic_link_to_root(self):
        directory_path = self.root_path / "Project"
        directory_path.mkdir()
        link = directory_path / "shortcut.txt"
        link.symlink_to(self.root_path, target_is_directory=True)

        file_path = self.root_path / "notes.txt"
        file_path.touch()
        stat_info = os.stat(file_path)
        info = (stat_info.st_dev, stat_info.st_ino)

        ori_scandir = os.scandir
        scanned = []

        def simulated_scandir(path):
            scanned.append(Path(path))
            self.assertLessEqual(len(scanned), 2)
            return ori_scandir(path)

        with patch("src.Traversal.DFSTraversal.os.scandir",
                   side_effect=simulated_scandir):
            result = self.traversal.traverse(self.root_path)

        self.assertCountEqual(scanned, [self.root_path, directory_path])
        self.assertEqual(result, {info: [file_path]})

    def test_broken_link(self):
        file_path1 = self.root_path / "notes.txt"
        file_path1.touch()
        file_path2 = self.root_path / "missing.txt"
        link = self.root_path / "shortcut.txt"
        link.symlink_to(file_path2)

        stat_info = os.stat(file_path1)
        info = (stat_info.st_dev, stat_info.st_ino)
        result = self.traversal.traverse(self.root_path)

        self.assertEqual(result, {info: [file_path1]})

    def test_permission_error(self):
        directory_path1 = self.root_path / "Project"
        directory_path1.mkdir()
        file_path1 = directory_path1 / "notes.txt"
        file_path1.touch()

        directory_path2 = self.root_path / "Restricted"
        directory_path2.mkdir()
        file_path2 = directory_path2 / "secret.txt"
        file_path2.touch()

        stat_info = os.stat(file_path1)
        info = (stat_info.st_dev, stat_info.st_ino)
        ori_scandir = os.scandir

        def simulated_scandir(path):
            res = []
            temp = None
            if path == directory_path2:
                raise PermissionError("Access Denied")
            with ori_scandir(path) as entries:
                for entry in entries:
                    if entry.name != "Restricted":
                        res.append(entry)
                    else:
                        temp = entry
            if temp is not None:
                res.append(temp)
            return nullcontext(res)

        with patch("src.Traversal.DFSTraversal.os.scandir",
                   side_effect=simulated_scandir):
            with self.assertLogs(level="WARNING") as cm:
                result = self.traversal.traverse(self.root_path)

        self.assertEqual(cm.records[0].levelname, "WARNING")
        self.assertIn("Access Denied", cm.records[0].getMessage())
        self.assertIn(str(directory_path2), cm.output[0])
        self.assertEqual(result, {info: [file_path1]})

    def test_hard_link_to_file(self):
        file_path = self.root_path / "notes.txt"
        file_path.touch()
        link = self.root_path / "revision.txt"
        os.link(file_path, link)

        stat_info = os.stat(file_path)
        info = (stat_info.st_dev, stat_info.st_ino)
        result = self.traversal.traverse(self.root_path)

        self.assertEqual(set(result), {info})
        self.assertCountEqual(result[info], [file_path, link])

    def test_cross_volume_identity(self):
        file_path1 = self.root_path / "algo.txt"
        file_path1.touch()
        file_path2 = self.root_path / "math.txt"
        file_path2.touch()

        def simulated_stat(path):
            if Path(path) == file_path1:
                return SimpleNamespace(st_dev=1, st_ino=1001)
            return SimpleNamespace(st_dev=2, st_ino=1001)

        # Replace only the os reference in FileIdentity, not global os.stat.
        identity_module = import_module("src.Utils.FileIdentity")
        with patch.object(identity_module, "os", wraps=os) as mock_os:
            mock_os.stat.side_effect = simulated_stat
            result = self.traversal.traverse(self.root_path)

        self.assertEqual(result, {(1, 1001): [file_path1],
                                  (2, 1001): [file_path2]})

    def test_unavailable_inode_fallback(self):
        file_path1 = self.root_path / "algo.txt"
        file_path1.touch()
        file_path2 = self.root_path / "math.txt"
        file_path2.touch()

        identity_module = import_module("src.Utils.FileIdentity")
        with patch.object(identity_module, "os", wraps=os) as mock_os:
            mock_os.stat.return_value = SimpleNamespace(st_dev=1, st_ino=0)
            result = self.traversal.traverse(self.root_path)

        self.assertEqual(result, {file_path1.resolve(): [file_path1],
                                  file_path2.resolve(): [file_path2]})

    def test_unavailable_inode_with_symbolic_link(self):
        file_path = self.root_path / "notes.txt"
        file_path.touch()
        link = self.root_path / "shortcut.txt"
        link.symlink_to(file_path)

        identity_module = import_module("src.Utils.FileIdentity")
        with patch.object(identity_module, "os", wraps=os) as mock_os:
            mock_os.stat.return_value = SimpleNamespace(st_dev=1, st_ino=0)
            result = self.traversal.traverse(self.root_path)

        info = file_path.resolve()
        self.assertEqual(set(result), {info})
        self.assertCountEqual(result[info], [file_path, link])

    def test_entry_permission_error(self):
        file_path1 = self.root_path / "a_notes.txt"
        file_path1.touch()
        restricted = self.root_path / "b_restricted.txt"
        restricted.touch()
        file_path2 = self.root_path / "c_lecture.txt"
        file_path2.touch()

        stat_info1 = os.stat(file_path1)
        info1 = (stat_info1.st_dev, stat_info1.st_ino)
        stat_info2 = os.stat(file_path2)
        info2 = (stat_info2.st_dev, stat_info2.st_ino)

        ori_scandir = os.scandir
        ori_identity = FileIdentity.get_file_identity

        def simulated_scandir(path):
            with ori_scandir(path) as entries:
                res = sorted(entries, key=lambda entry: entry.name)
            return nullcontext(res)

        def simulated_identity(path):
            if path == restricted:
                raise PermissionError("Access Denied")
            return ori_identity(path)

        with patch("src.Traversal.DFSTraversal.os.scandir",
                   side_effect=simulated_scandir):
            with patch.object(FileIdentity, "get_file_identity",
                              side_effect=simulated_identity):
                with self.assertLogs(level="WARNING") as cm:
                    result = self.traversal.traverse(self.root_path)

        self.assertIn(restricted.name, cm.output[0])
        self.assertIn("Access Denied", cm.output[0])
        self.assertEqual(result, {info1: [file_path1], info2: [file_path2]})

    def test_entry_resolution_error(self):
        directory_path = self.root_path / "a_bad_directory"
        directory_path.mkdir()
        file_path = self.root_path / "z_notes.txt"
        file_path.touch()
        stat_info = os.stat(file_path)
        info = (stat_info.st_dev, stat_info.st_ino)

        ori_scandir = os.scandir
        ori_resolve = Path.resolve

        def simulated_scandir(path):
            with ori_scandir(path) as entries:
                res = sorted(entries, key=lambda entry: entry.name)
            return nullcontext(res)

        def simulated_resolve(path, *args, **kwargs):
            if path == directory_path:
                raise RuntimeError("Simulated resolution loop")
            return ori_resolve(path, *args, **kwargs)

        with patch("src.Traversal.DFSTraversal.os.scandir",
                   side_effect=simulated_scandir):
            with patch.object(Path, "resolve", autospec=True,
                              side_effect=simulated_resolve):
                with self.assertLogs(level="WARNING") as cm:
                    result = self.traversal.traverse(self.root_path)

        self.assertIn(directory_path.name, cm.output[0])
        self.assertIn("Simulated resolution loop", cm.output[0])
        self.assertEqual(result, {info: [file_path]})

    @unittest.skipUnless(os.name == "nt", "Windows junction test")
    def test_junction_cycle(self):
        directory_path = self.root_path / "Project"
        directory_path.mkdir()
        file_path = directory_path / "notes.txt"
        file_path.touch()
        stat_info = os.stat(file_path)
        info = (stat_info.st_dev, stat_info.st_ino)
        junction = directory_path / "BackToRoot"

        completed = subprocess.run(
            ["cmd.exe", "/d", "/c", "mklink", "/J", str(junction),
             str(self.root_path)], capture_output=True, text=True,
            errors="replace"
        )
        if completed.returncode != 0:
            self.skipTest("Cannot create junction: " + completed.stdout)

        try:
            self.assertTrue(junction.is_junction())
            ori_scandir = os.scandir
            scanned = []

            def simulated_scandir(path):
                scanned.append(Path(path))
                self.assertLessEqual(len(scanned), 2)
                return ori_scandir(path)

            with patch("src.Traversal.DFSTraversal.os.scandir",
                       side_effect=simulated_scandir):
                result = self.traversal.traverse(self.root_path)

            self.assertCountEqual(scanned, [self.root_path, directory_path])
            self.assertEqual(result, {info: [file_path]})
        finally:
            # Remove the junction before TemporaryDirectory cleanup.
            os.rmdir(junction)


if __name__ == "__main__":
    unittest.main()
