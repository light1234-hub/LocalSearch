from pathlib import Path
from src.file_discover import FileDiscoverer
from src.Traversal.DFSTraversal import DFSTraversal
import logging

def main():
    logging.basicConfig(level = logging.INFO, format = "%(asctime)s [%(levelname)s] %(message)s")
    discoverer = FileDiscoverer({".txt",".md"})

    files = discoverer.discover(Path("sample_data"))

    for file in files:
        print(file)

    assert len(files) == 4

    print("Integration test passed.")

   # root_path = Path(input("Enter a Path: "))

    #files = discoverer.discover(root_path)

    #for file in files:
        #print(file)

    #print(f"Total files discovered: {len(files)}")


if __name__ == "__main__":
    main()
