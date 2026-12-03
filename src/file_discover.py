import os
from pathlib import Path
from src.Traversal.DFSTraversal import DFSTraversal

class FileDiscoverer:

    def __init__(self, supported_extensions: set[str]):
        self._supported_extensions = supported_extensions

    def _is_supported(self, file_path: Path) -> bool:
        """Determine whether a file has a supported extension."""
        return file_path.suffix.lower() in self._supported_extensions


    def discover(self, root_path: Path) -> list[Path]:
        """Discover supported files using iterative DFS."""

        if root_path.is_symlink():
            return []

        if not root_path.exists():
            raise FileNotFoundError(f"Not a valid file: {root_path}")

        if root_path.is_file() and self._is_supported(root_path):
            return [root_path]

        if root_path.is_dir():
            dfs = DFSTraversal()
            files = dfs.traverse(root_path)
            result = []
            for file in files:
                if self._is_supported(file):
                    result.append(file)
            return result

        return []






