"""Asks the system to forget the cached pages of files below the given folders."""
import os, sys
for root in sys.argv[1:]:
    for d, _, files in (os.walk(root) if os.path.isdir(root) else [(os.path.dirname(root), [], [os.path.basename(root)])]):
        for f in files:
            fd = os.open(os.path.join(d, f), os.O_RDONLY); os.fsync(fd)
            os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED); os.close(fd)
