import os
from pathlib import Path
from src.Traversal.DFSTraversal import DFSTraversal
from src.Utils.FileIdentity import FileIdentity
class FileDiscoverer:

    def __init__(self, supported_extensions: set[str]):
        self._supported_extensions = supported_extensions

    def _is_supported(self, file_path: Path) -> bool:
        """Determine whether a file has a supported extension."""
        return file_path.suffix.lower() in self._supported_extensions


    def discover(self, root_path: Path) ->  dict[tuple[int, int] | Path, list[Path]]:
        """Discover supported files using iterative DFS."""

        if root_path.is_symlink():
            return []

        if not root_path.exists():
            raise FileNotFoundError(f"Not a valid file: {root_path}")

        if root_path.is_file() and self._is_supported(root_path):
            file_identity = FileIdentity.get_file_identity(root_path)
            return {file_identity:[root_path]}

        if root_path.is_dir():
            dfs = DFSTraversal()
            files = dfs.traverse(root_path)
            result = {}

            for file_identity,path in files.items():
                for paths in path:
                    if self._is_supported(paths):
                        result[file_identity] = path
                        break
            return result

        return {}






