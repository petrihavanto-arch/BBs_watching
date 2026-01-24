import os
from pathlib import Path
import logging

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)


def cleanup_ramdisk(directory_path: str, keep_count: int = 10) -> None:
    # 1. Path object for the directory
    logging.debug(f'Siivotaan: {directory_path}')
    path = Path(directory_path)

    # 2. Get all .jpg and .jpeg files
    # Using rglob if you want subdirectories, or glob for just the folder
    files = list(path.glob('*_nohit.jp*g'))

    # 3. Sort files by modification time (newest first)
    # os.path.getmtime returns a timestamp; we sort descending
    files.sort(key=os.path.getmtime, reverse=True)

    # 4. Identify files to delete (everything after index 9)
    to_delete = files[keep_count:]

    # 5. Remove the files
    for file in to_delete:
        try:
            file.unlink()
            print(f"Deleted: {file.name}")
        except Exception as e:
            print(f"Error deleting {file.name}: {e}")


    files = list(path.glob('*_hit.jp*g'))

    # 3. Sort files by modification time (newest first)
    # os.path.getmtime returns a timestamp; we sort descending
    files.sort(key=os.path.getmtime, reverse=True)

    # 4. Identify files to delete (everything after index 9)
    to_delete = files[keep_count:]

    # 5. Remove the files
    for file in to_delete:
        try:
            file.unlink()
            print(f"Deleted: {file.name}")
        except Exception as e:
            print(f"Error deleting {file.name}: {e}")