import os
from pathlib import Path
import runpy

import pytest

pytestmark = pytest.mark.skipif(os.name != "posix", reason="Linux image permissions")


@pytest.mark.parametrize("unsafe", ["mode", "symlink", "hardlink", "fifo"])
def test_container_workspace(tmp_path, unsafe):
    check = runpy.run_path(str(Path(__file__).parents[1] / "docker/entrypoint.py"))["check_tree"]
    folder = tmp_path / "warehouse"
    folder.mkdir(mode=0o700)
    file = folder / "synthetic"
    file.touch(mode=0o600)
    check(tmp_path)
    if unsafe == "mode":
        file.chmod(0o640)
    elif unsafe == "symlink":
        (folder / "link").symlink_to(file)
    elif unsafe == "hardlink":
        (folder / "link").hardlink_to(file)
    else:
        os.mkfifo(folder / "pipe", mode=0o600)
    with pytest.raises(ValueError):
        check(tmp_path)
