import unittest
import tempfile
import os
import subprocess
from unittest.mock import patch, Mock
from types import SimpleNamespace
from importlib import import_module
from src.Utils.FileIdentity import FileIdentity
from pathlib import Path

from src.Traversal.DFSTraversal import DFSTraversal

class MockScandir:
    def __init__(self, entries):
        self._iterator = iter(entries)
        self.closed = False

    def __iter__(self):
        return self

    def __next__(self):
        if self.closed:
            raise StopIteration

        try:
            return next(self._iterator)
        except StopIteration:
            self.close()
            raise

    def close(self):
        self.closed = True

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
                    return MockScandir(res)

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
                # Encounter the inaccessible child first in the new DFS.
                res.insert(0, temp)
            return MockScandir(res)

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
            return MockScandir(res)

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
            return MockScandir(res)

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

    def test_iterator_backtracking(self):
        directory_a = self.root_path / "A"
        directory_b = self.root_path / "B"
        directory_c = self.root_path / "C"

        directory_a.mkdir()
        directory_b.mkdir()
        directory_c.mkdir()

        nested = directory_a / "A1"
        nested.mkdir()

        file1 = nested / "hello.txt"
        file2 = directory_a / "notes.txt"
        file3 = directory_b / "report.txt"
        file4 = self.root_path / "root.txt"

        expected = {file1, file2, file3, file4}

        for file in expected:
            file.write_text("Test content")

        result = self.traversal.traverse(self.root_path)

        discovered = {
            path
            for paths in result.values()
            for path in paths
        }

        self.assertEqual(
            discovered,
            {path.resolve() for path in expected}
        )

    def test_iterator_enumeration_error(self):
        restricted = self.root_path / "Restricted"
        restricted.mkdir()

        valid_file = self.root_path / "valid.txt"
        valid_file.write_text("Accessible file")

        real_scandir = os.scandir

        def failing_iterator():
            raise PermissionError("Enumeration failed")
            yield  # Makes this function a generator

        failed_iterator = MockScandir(failing_iterator())

        def mock_scandir(path):
            if Path(path).resolve() == restricted.resolve():
                return failed_iterator

            with real_scandir(path) as entries:
                return MockScandir(
                    sorted(entries, key=lambda entry: entry.name)
                )

        with patch("src.Traversal.DFSTraversal.os.scandir",
                   side_effect=mock_scandir):
            with self.assertLogs(level="WARNING") as cm:
                result = self.traversal.traverse(self.root_path)

        discovered = {
            path
            for paths in result.values()
            for path in paths
        }

        self.assertEqual(discovered, {valid_file.resolve()})
        self.assertTrue(failed_iterator.closed)
        self.assertIn(str(restricted.resolve()), cm.output[0])
        self.assertIn("Enumeration failed", cm.output[0])

    def test_iterators_closed_after_traversal(self):
        directory = self.root_path / "A"
        directory.mkdir()

        nested = directory / "A1"
        nested.mkdir()

        file = nested / "hello.txt"
        file.write_text("Test content")

        real_scandir = os.scandir
        opened_iterators = []

        def mock_scandir(path):
            with real_scandir(path) as entries:
                iterator = MockScandir(list(entries))

            opened_iterators.append(iterator)
            return iterator

        with patch("src.Traversal.DFSTraversal.os.scandir",
                   side_effect=mock_scandir):
            result = self.traversal.traverse(self.root_path)

        self.assertEqual(len(opened_iterators), 3)

        for iterator in opened_iterators:
            self.assertTrue(iterator.closed)

    def test_iterator_cleanup_unexpected_exception(self):
        child = self.root_path / "A"
        child.mkdir()

        real_scandir = os.scandir

        with real_scandir(self.root_path) as entries:
            root_iterator = MockScandir(list(entries))

        faulty_entry = Mock()
        faulty_entry.is_dir.side_effect = ValueError(
            "Unexpected failure"
        )

        child_iterator = MockScandir([faulty_entry])

        def mock_scandir(path):
            if Path(path).resolve() == self.root_path.resolve():
                return root_iterator

            if Path(path).resolve() == child.resolve():
                return child_iterator

            raise AssertionError("Unexpected directory")

        with patch("src.Traversal.DFSTraversal.os.scandir",
                   side_effect=mock_scandir):
            with self.assertRaisesRegex(
                    ValueError, "Unexpected failure"
            ):
                self.traversal.traverse(self.root_path)

        self.assertTrue(root_iterator.closed)
        self.assertTrue(child_iterator.closed)

    def test_root_iterator_opening_error(self):
        with patch("src.Traversal.DFSTraversal.os.scandir",
                   side_effect=PermissionError("Root access denied")):
            with self.assertLogs(level="WARNING") as cm:
                result = self.traversal.traverse(self.root_path)

        self.assertEqual(result, {})
        self.assertIn(str(self.root_path), cm.output[0])
        self.assertIn("Root access denied", cm.output[0])








    def test_peak_empty_directory(self):
        self.traversal.traverse(self.root_path)

        self.assertEqual(self.traversal.peak_size_stack, 1)


    def test_peak_files_only(self):
        for i in range(100):
            file_path = self.root_path / f"notes_{i}.txt"
            file_path.touch()

        self.traversal.traverse(self.root_path)

        self.assertEqual(self.traversal.peak_size_stack, 1)


    def test_peak_wide_directory(self):
        for i in range(100):
            directory_path = self.root_path / f"directory_{i}"
            directory_path.mkdir()

        self.traversal.traverse(self.root_path)

        self.assertEqual(self.traversal.peak_size_stack, 2)


    def test_peak_deep_directory(self):
        directory_path = self.root_path

        for i in range(30):
            directory_path = directory_path / "d"
            directory_path.mkdir()

        self.traversal.traverse(self.root_path)

        self.assertEqual(self.traversal.peak_size_stack, 31)


    def test_peak_reset(self):
        directory_path = self.root_path

        for i in range(30):
            directory_path = directory_path / "d"
            directory_path.mkdir()

        self.traversal.traverse(self.root_path)

        self.assertEqual(self.traversal.peak_size_stack, 31)

        # Reuse the same instance to traverse the empty leaf directory.
        self.traversal.traverse(directory_path)

        self.assertEqual(self.traversal.peak_size_stack, 1)


    def test_peak_root_failure(self):
        directory_path = self.root_path / "Project"
        directory_path.mkdir()

        self.traversal.traverse(self.root_path)

        self.assertEqual(self.traversal.peak_size_stack, 2)

        with patch(
                "src.Traversal.DFSTraversal.os.scandir",
                side_effect=PermissionError("Access Denied")
        ):
            with self.assertLogs(level="WARNING"):
                result = self.traversal.traverse(self.root_path)

        self.assertEqual(result, {})
        self.assertEqual(self.traversal.peak_size_stack, 0)


if __name__ == "__main__":
    unittest.main()
