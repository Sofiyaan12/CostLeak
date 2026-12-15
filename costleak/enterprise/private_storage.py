"""Local workspace boundary. Never resolve an untrusted link before inspecting it."""
from contextlib import contextmanager
import os
from pathlib import Path
import stat


def private_umask():
    if os.name == "posix":
        os.umask(0o077)


def private_directory(path, *, create=True):
    path = Path(path).expanduser().absolute()
    if os.name == "nt":
        from .windows_acl import secure_directory
        secure_directory(path, create=create)
    else:
        if create:
            path.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            info = path.lstat()
        except FileNotFoundError as exc:
            raise ValueError("Use an existing private workspace directory") from exc
        if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid()
                or info.st_mode & 0o077):
            raise ValueError(f"Expected a private, owned directory without links: {path}")
    return path


def prepare_workspace(root=None):
    directory = private_directory(
        Path.home() / ".costleak" if root is None else root, create=root is None
    )
    for name in ("warehouse", "workflow", "audit"):
        private_directory(directory / name)
    return directory


def private_key(path):
    if os.name == "nt":
        from .windows_acl import check_key
        check_key(path.absolute())
    else:
        info = path.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                or info.st_mode & 0o077):
            raise ValueError("Use a private, owned key file")


@contextmanager
def exclusive_lock(path):
    """Hold through server shutdown or restore. Closing releases both lock types."""
    with path.open("a+b") as stream:
        if os.name == "nt":
            import msvcrt
            stream.seek(0)
            # Byte-range locks can extend beyond EOF, including an empty lock file.
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
