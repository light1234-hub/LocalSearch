import os
from pathlib import Path
import logging

class DFSTraversal:
    def traverse(self, root_path: Path) -> list[Path]:
        """Discover regular files using iterative DFS."""
        stack = [root_path]
        result = []
        while len(stack) > 0:
            curr = stack.pop()
            try:
                with os.scandir(curr) as entries:
                    for entry in entries:
                        if entry.is_dir(follow_symlinks=False):
                            file_path = Path(entry.path)
                            stack.append(file_path)
                        elif entry.is_file(follow_symlinks=False):
                            file_path = Path(entry.path)
                            result.append(file_path)
            except OSError as error:
                logging.warning("Skipping directory %s\n%s :",curr, error)


        return result

