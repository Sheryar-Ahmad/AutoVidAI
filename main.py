"""Launch the AutoVidAI desktop application."""

import logging
import os
from logging.handlers import RotatingFileHandler
from autovid_ai.paths import DATA, initialize


def lock_instance():
    """Prevent simultaneous desktop processes from recovering each other's jobs."""
    lock = (DATA / "application.lock").open("a+b")
    if lock.tell() == 0:
        lock.write(b"0")
        lock.flush()
    lock.seek(0)
    try:
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        lock.close()
        raise RuntimeError("AutoVidAI is already open. Close the other instance first.")
    return lock


def main():
    initialize()
    instance_lock = lock_instance()
    handler = RotatingFileHandler(DATA / "logs" / "autovid.log", maxBytes=2_000_000, backupCount=3, encoding="utf-8")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s", handlers=[handler])
    from autovid_ai.gui import App
    app = App()
    try:
        app.mainloop()
    finally:
        instance_lock.close()


if __name__ == "__main__":
    main()
