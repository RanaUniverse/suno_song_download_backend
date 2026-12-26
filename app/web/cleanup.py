"""
app/web/cleanup.py

This will help to cleanup the old files in the disk
"""

import asyncio
import os
import time

DOWNLOADS_DIR = os.path.abspath("downloads")
os.makedirs(DOWNLOADS_DIR, exist_ok=True)

FILE_TTL = 600


def touch(path: str) -> None:
    try:
        os.utime(path)
    except OSError:
        pass


def cleanup_old_files(max_age_seconds: int = 300, max_folder_mb: int = 150):
    """
    Removes files from DOWNLOADS_DIR:
    1. Files older than max_age_seconds (5 minutes / 300s by default).
    2. If the total folder size exceeds max_folder_mb (150 MB), removes the oldest files
       until it reaches a safe size (< 80 MB), avoiding exhaustion of Render's 512 MB limit.
    """
    try:
        if not os.path.exists(DOWNLOADS_DIR):
            return
        now = time.time()
        file_list = []
        total_size = 0
        for f in os.listdir(DOWNLOADS_DIR):
            full_path = os.path.join(DOWNLOADS_DIR, f)
            if os.path.isfile(full_path):
                try:
                    stat = os.stat(full_path)
                    age = now - stat.st_mtime
                    size = stat.st_size
                    if age > max_age_seconds:
                        try:
                            os.remove(full_path)
                            continue
                        except Exception:
                            pass
                    file_list.append((stat.st_mtime, size, full_path))
                    total_size += size
                except Exception:
                    pass

        max_bytes = max_folder_mb * 1024 * 1024
        target_bytes = 80 * 1024 * 1024
        if total_size > max_bytes:
            file_list.sort(key=lambda x: x[0])
            for _, size, path in file_list:
                try:
                    if os.path.exists(path):
                        os.remove(path)
                        total_size -= size
                        if total_size <= target_bytes:
                            break
                except Exception:
                    pass
    except Exception:
        pass


async def periodic_cleanup():
    while True:
        await asyncio.to_thread(cleanup_old_files, FILE_TTL)
        await asyncio.sleep(60)
