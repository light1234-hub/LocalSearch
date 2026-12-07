import os
from pathlib import Path
import logging

class DFSTraversal:
    def traverse(self, root_path: Path) -> list[Path]:
        """Discover regular files using iterative DFS."""
        stack = [root_path]
        result = []
        seen = {root_path.resolve()}
        seen_file = set()
        while len(stack) > 0:
            curr = stack.pop()
            try:
                with os.scandir(curr) as entries:
                    for entry in entries:
                        if entry.is_dir(follow_symlinks=True):
                            directory = Path(entry.path)
                            resolve_path = directory.resolve()
                            if resolve_path not in seen:
                                seen.add(resolve_path)
                                stack.append(directory)
                        elif entry.is_file(follow_symlinks=True):
                            file_path = Path(entry.path)
                            resolve_file = file_path.resolve()
                            if resolve_file not in seen_file:
                                seen_file.add(resolve_file)
                                result.append(resolve_file)
            except OSError as error:
                logging.warning("Skipping directory %s\n%s :",curr, error)


        return result

