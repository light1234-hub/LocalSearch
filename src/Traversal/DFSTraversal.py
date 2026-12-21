import os
from pathlib import Path
import logging
from collections import defaultdict
from src.Utils.FileIdentity import FileIdentity



class DFSTraversal:
    def __init__(self):
        self.peak_size_stack = 0

    def traverse(self, root_path: Path) -> dict[tuple[int,int] | Path ,list[Path]]:
        """Discover regular files using iterative DFS."""
        self.peak_size_stack = 0
        resolve_root = root_path.resolve()
        seen_file = defaultdict(list)
        try:
            entries = os.scandir(resolve_root)
        except OSError as error:
            logging.warning("Error %s\n%s :",resolve_root, error)
            return seen_file

        stack = [(resolve_root,entries)]
        seen = {resolve_root}
        self.peak_size_stack = 1

        try:
            while len(stack) > 0:
                curr = stack[-1][0]
                curr_diritr = stack[-1][1]
                try:
                    entry = next(curr_diritr)
                except StopIteration:
                    curr_diritr.close()
                    stack.pop()
                    continue

                except OSError as error:
                    logging.warning("Skipping directory %s\n%s :",curr, error)
                    curr_diritr.close()
                    stack.pop()
                    continue

                try:
                    if entry.is_dir(follow_symlinks=True):
                        directory = Path(entry.path)
                        resolve_path = directory.resolve()
                        if resolve_path not in seen:
                            child_itr = os.scandir(resolve_path)
                            seen.add(resolve_path)
                            stack.append((resolve_path,child_itr))
                            if len(stack) > self.peak_size_stack:
                                self.peak_size_stack = len(stack)
                    elif entry.is_file(follow_symlinks=True):
                        file_path = Path(entry.path)
                        file_identity = FileIdentity.get_file_identity(file_path)
                        seen_file[file_identity].append(file_path)
                except (OSError,RuntimeError) as error:
                    logging.warning("Skipping entry %s\n%s :",entry, error)
        finally:
            for dir in stack:
                dir[1].close()

        return seen_file

