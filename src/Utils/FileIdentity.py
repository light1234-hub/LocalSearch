import os
from pathlib import Path

class FileIdentity:

    @staticmethod
    def get_file_identity(root_path: Path) -> tuple[int,int] | Path:

        stat_info = os.stat(root_path)
        if stat_info.st_ino > 0:
            file_identity = (stat_info.st_dev, stat_info.st_ino)
            return file_identity
        else:
            return root_path.resolve()
