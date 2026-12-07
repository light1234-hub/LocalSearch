import os
from pathlib import Path
import logging
from collections import defaultdict
from src.Utils.FileIdentity import FileIdentity



class DFSTraversal:
    def traverse(self, root_path: Path) -> dict[tuple[int,int] | Path ,list[Path]]:
        """Discover regular files using iterative DFS."""
        resolve_root = root_path.resolve()
        stack = [resolve_root]
        seen = {resolve_root}
        seen_file = defaultdict(list)
        while len(stack) > 0:
            curr = stack.pop()
            try:
                with os.scandir(curr) as entries:
                    for entry in entries:
                        try:
                            if entry.is_dir(follow_symlinks=True):
                                directory = Path(entry.path)
                                resolve_path = directory.resolve()
                                if resolve_path not in seen:
                                    seen.add(resolve_path)
                                    stack.append(resolve_path)
                            elif entry.is_file(follow_symlinks=True):
                                file_path = Path(entry.path)
                                file_identity = FileIdentity.get_file_identity(file_path)
                                seen_file[file_identity].append(file_path)
                        except (OSError,RuntimeError) as error:
                            logging.warning("Skipping entry %s\n%s :",entry, error)
            except OSError as error:
                logging.warning("Skipping directory %s\n%s :",curr, error)


        return seen_file

