from pathlib import Path
from src.file_discover import FileDiscoverer
from src.Traversal.DFSTraversal import DFSTraversal

def main():
    discoverer = FileDiscoverer({".txt",".md"})

    assert discoverer._is_supported(Path("notes.txt"))
    assert discoverer._is_supported(Path("notes.TXT"))
    assert discoverer._is_supported(Path("readme.md"))
    assert not discoverer._is_supported(Path("image.png"))
    assert not discoverer._is_supported(Path("README"))

    print("All extension tests passed.")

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
