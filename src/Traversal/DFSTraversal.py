import os
from pathlib import Path


class DFSTraversal:

    def traverse(self, root_path: Path) -> list[Path]:
        """Discover regular files using iterative DFS."""
        stack = [root_path]
        result = []
        while len(stack) > 0:
            curr = stack.pop()
            with os.scandir(curr) as entries:
                for entry in entries:
                    if entry.is_dir(follow_symlinks=False):
                        file_path = Path(entry.path)
                        stack.append(file_path)
                    elif entry.is_file(follow_symlinks=False):
                        file_path = Path(entry.path)
                        result.append(file_path)

        return result

