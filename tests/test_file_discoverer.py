import unittest
import tempfile
import os
from pathlib import Path
from unittest.mock import patch
from src.file_discover import FileDiscoverer


class TestFileDiscoverer(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory() # creates a temp directory
        self.root_path = Path(self.temp_dir.name).resolve() # obtain the path
        self.discoverer = FileDiscoverer({".txt", ".md"}) # initialize FileDiscoverer

    def tearDown(self):
        self.temp_dir.cleanup() # clean up the directory

    def test_supported_file(self):
        file_path = self.root_path / "notes.txt"
        file_path.touch()

        stat_info = os.stat(file_path)
        info = (stat_info.st_dev, stat_info.st_ino)

        discover_file = self.discoverer.discover(file_path)
        self.assertEqual(discover_file, {info: [file_path]})

    def test_unsupported_file(self):
        file_path = self.root_path / "photo.png"
        file_path.touch()
        discover_file = self.discoverer.discover(file_path)
        self.assertEqual(discover_file, {})

    def test_uppercase_extension(self):
        file_path = self.root_path / "notes.TXT"
        file_path.touch()

        stat_info = os.stat(file_path)
        info = (stat_info.st_dev, stat_info.st_ino)

        discover_file = self.discoverer.discover(file_path)
        self.assertEqual(discover_file, {info: [file_path]})

    def test_nonexistent_path(self):
        file_path = self.root_path / "missing.txt"

        with self.assertRaises(FileNotFoundError):
            self.discoverer.discover(file_path)

    def test_empty_directory(self):
        discover_file = self.discoverer.discover(self.root_path)
        self.assertEqual(discover_file, {})

    def test_file_without_extension(self):
        file_path = self.root_path / "README"
        file_path.touch()
        discover_file = self.discoverer.discover(file_path)
        self.assertEqual(discover_file, {})

    def test_mixed_extensions_nested(self):
        file_path1 = self.root_path / "notes.txt"
        file_path1.touch()
        file_path2 = self.root_path / "photo.png"
        file_path2.touch()

        directory_path = self.root_path / "Project"
        directory_path.mkdir()
        file_path3 = directory_path / "documentary.md"
        file_path3.touch()
        file_path4 = directory_path / "code.py"
        file_path4.touch()

        stat_info1 = os.stat(file_path1)
        info1 = (stat_info1.st_dev, stat_info1.st_ino)
        stat_info3 = os.stat(file_path3)
        info3 = (stat_info3.st_dev, stat_info3.st_ino)

        self.assertNotEqual(info1, info3)
        expected = {info1: [file_path1], info3: [file_path3]}
        discover_file = self.discoverer.discover(self.root_path)
        self.assertEqual(discover_file, expected)

    def test_hard_link_group_with_supported_extension(self):
        file_path = self.root_path / "notes.txt"
        file_path.touch()
        link1 = self.root_path / "revision.md"
        link2 = self.root_path / "backup.bak"
        os.link(file_path, link1)
        os.link(file_path, link2)

        stat_info = os.stat(file_path)
        info = (stat_info.st_dev, stat_info.st_ino)

        discover_file = self.discoverer.discover(self.root_path)
        self.assertEqual(set(discover_file), {info})
        self.assertCountEqual(discover_file[info], [file_path, link1, link2])

    def test_hard_link_group_without_supported_extension(self):
        file_path = self.root_path / "photo.png"
        file_path.touch()
        link = self.root_path / "backup.bak"
        os.link(file_path, link)

        discover_file = self.discoverer.discover(self.root_path)
        self.assertEqual(discover_file, {})

    def test_symbolic_link_group_with_supported_extension(self):
        file_path = self.root_path / "backup.bak"
        file_path.touch()
        link = self.root_path / "notes.txt"
        link.symlink_to(file_path)

        stat_info = os.stat(file_path)
        info = (stat_info.st_dev, stat_info.st_ino)

        discover_file = self.discoverer.discover(self.root_path)
        self.assertEqual(set(discover_file), {info})
        self.assertCountEqual(discover_file[info], [file_path, link])

    def test_group_filtering_independent_of_path_order(self):
        file_path = self.root_path / "notes.txt"
        file_path.touch()
        link = self.root_path / "backup.bak"
        os.link(file_path, link)
        unsupported_path = self.root_path / "photo.png"
        unsupported_path.touch()
        other_path = self.root_path / "lecture.md"
        other_path.touch()

        stat_info = os.stat(file_path)
        info = (stat_info.st_dev, stat_info.st_ino)
        unsupported_info = os.stat(unsupported_path)
        info2 = (unsupported_info.st_dev, unsupported_info.st_ino)
        other_info = os.stat(other_path)
        info3 = (other_info.st_dev, other_info.st_ino)

        self.assertEqual(len({info, info2, info3}), 3)

        for paths in ([link, file_path], [file_path, link]):
            with self.subTest(paths=paths):
                files = {
                    info: paths,
                    info2: [unsupported_path],
                    info3: [other_path]
                }
                with patch("src.file_discover.DFSTraversal.traverse", return_value=files):
                    discover_file = self.discoverer.discover(self.root_path)

                self.assertEqual(set(discover_file), {info, info3})
                self.assertCountEqual(discover_file[info], [file_path, link])
                self.assertEqual(discover_file[info3], [other_path])

    def test_symbolic_link_as_root(self):
        file_path = self.root_path / "notes.txt"
        file_path.touch()
        link = self.root_path / "shortcut.txt"
        link.symlink_to(file_path)

        discover_file = self.discoverer.discover(link)
        self.assertEqual(discover_file, {})



if __name__ == "__main__":
    unittest.main()