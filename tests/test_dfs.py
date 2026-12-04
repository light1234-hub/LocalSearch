import unittest
import tempfile
import os
from unittest.mock import patch
from contextlib import nullcontext
from pathlib import Path


from src.Traversal.DFSTraversal import DFSTraversal

class TestDFSTraversal(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root_path = Path(self.temp_dir.name)
        self.traversal = DFSTraversal()

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_empty_directory(self):
        result = self.traversal.traverse(self.root_path)
        self.assertEqual(result,[])

    def test_single_file(self):
        directory_path = self.root_path / "notes.txt"
        directory_path.touch()
        result = self.traversal.traverse(self.root_path)
        self.assertEqual(result,[directory_path])

    def test_multiple_files(self):
        directory_path1 = self.root_path/ "notes.txt"
        directory_path1.touch()

        directory_path2 = self.root_path/ "photo.png"
        directory_path2.touch()

        expected = [directory_path1,directory_path2]

        result = self.traversal.traverse(self.root_path)
        self.assertCountEqual(result,expected)


    def test_nested_directories(self):
        directory_path = self.root_path / "Project" / "Backend"
        directory_path.mkdir(parents=True)

        file_path = directory_path / "documents.md"
        file_path.touch()

        result = self.traversal.traverse(self.root_path)
        self.assertEqual(result,[file_path])

    def test_symbolic_link_to_file(self):
        file_path = self.root_path / "notes.txt"
        file_path.touch()
        link = self.root_path / "shortcut.txt"
        link.symlink_to(file_path)

        result = self.traversal.traverse(self.root_path)

        self.assertEqual(result,[file_path])

    def test_symbolic_link_to_directory(self):
        directory_path = self.root_path / "Project"
        directory_path.mkdir()

        file_path = directory_path / "notes.txt"
        file_path.touch()

        link = self.root_path / "shortcut.txt"
        link.symlink_to(directory_path,target_is_directory=True)

        result = self.traversal.traverse(self.root_path)

        self.assertEqual(result,[file_path])

    def test_symbolic_link_cycle(self):
        directory_path = self.root_path / "Project"
        directory_path.mkdir()

        link = directory_path / "shortcut.txt"
        link.symlink_to(self.root_path, target_is_directory=True)

        file_path = self.root_path / "notes.txt"
        file_path.touch()

        result = self.traversal.traverse(self.root_path)

        self.assertEqual(result,[file_path])

    def test_broken_link(self):
        file_path1 = self.root_path / "notes.txt"
        file_path1.touch()

        file_path2 = self.root_path / "missing.txt"

        link = self.root_path / "shortcut.txt"
        link.symlink_to(file_path2)

        result = self.traversal.traverse(self.root_path)

        self.assertEqual(result,[file_path1])

    def test_permission_error(self):
        directory_path1 = self.root_path / "Project"
        directory_path1.mkdir()

        file_path1 = directory_path1 / "notes.txt"
        file_path1.touch()

        directory_path2 = self.root_path / "Restricted"
        directory_path2.mkdir()

        file_path2 = directory_path2 / "secret.txt"
        file_path2.touch()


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



        with patch("src.Traversal.DFSTraversal.os.scandir", side_effect = simulated_scandir):
            with self.assertLogs() as cm:
                result = self.traversal.traverse(self.root_path)

            self.assertEqual(cm.records[0].levelname,"WARNING")
            self.assertIn("Access Denied",cm.records[0].getMessage())
            self.assertIn(str(directory_path2),cm.output[0])
        self.assertEqual(result,[file_path1])

if __name__ == "__main__":
    unittest.main()