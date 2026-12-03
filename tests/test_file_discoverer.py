import unittest
import tempfile
from pathlib import Path
from src.file_discover import FileDiscoverer


class TestFileDiscoverer(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory() #creates a temp directory
        self.root_path = Path(self.temp_dir.name) #obtain the path
        self.discoverer = FileDiscoverer({".txt",".md"}) #initialize FileDiscoverer

    def tearDown(self):
        self.temp_dir.cleanup() #clean up the directory

    def test_supported_file(self):
        file_path = self.root_path / "notes.txt"
        file_path.touch()
        discover_file = self.discoverer.discover(file_path)
        self.assertEqual(discover_file,[file_path])

    def test_unsupported_file(self):
        file_path = self.root_path / "photo.png"
        file_path.touch()
        discover_file = self.discoverer.discover(file_path)
        self.assertEqual(discover_file,[])

    def test_uppercase_extension(self):
        file_path = self.root_path / "notes.TXT"
        file_path.touch()
        discover_file = self.discoverer.discover(file_path)
        self.assertEqual(discover_file,[file_path])

    def test_nonexistent_path(self):
        file_path = self.root_path / "missing.txt"

        with self.assertRaises(FileNotFoundError):
            self.discoverer.discover(file_path)

    def test_empty_directory(self):
        discover_file = self.discoverer.discover(self.root_path)

        self.assertEqual(discover_file,[])

    def test_file_without_extension(self):
        file_path = self.root_path / "README"
        file_path.touch()
        discover_file = self.discoverer.discover(file_path)
        self.assertEqual(discover_file,[])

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

        expected = [file_path1,file_path3]
        discover_file = self.discoverer.discover(self.root_path)
        self.assertCountEqual(discover_file,expected)



if __name__ == "__main__":
    unittest.main()