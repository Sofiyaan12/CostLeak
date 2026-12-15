"""Run on native filesystems, including the installed wheel in the compatibility gate."""
import os
import stat
import subprocess

import pytest

from costleak.enterprise.private_storage import exclusive_lock, prepare_workspace, private_directory

windows = pytest.mark.skipif(os.name != "nt", reason="native Windows ACLs")
posix = pytest.mark.skipif(os.name != "posix", reason="POSIX modes")


def test_workspace_restart(tmp_path, monkeypatch):
    home = tmp_path / "Finance år 会社"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    root = prepare_workspace()
    assert root == home / ".costleak"
    for p in (root, root / "warehouse", root / "workflow", root / "audit"):
        if os.name == "nt":
            # v1.0.0 rejected this private directory because Windows synthesizes rwx.
            assert p.stat().st_mode & 0o077
            assert_sealed(p)
        else:
            assert stat.S_IMODE(p.stat().st_mode) == 0o700
        (p / "existing.bin").write_bytes(b"preserve")
    assert prepare_workspace(root) == root
    assert [p.read_bytes() for p in root.rglob("existing.bin")] == [b"preserve"] * 4


def test_lock_releases_after_exception(tmp_path):
    path = tmp_path / "workspace.lock"
    with pytest.raises(RuntimeError):
        with exclusive_lock(path):
            with pytest.raises(OSError):
                with exclusive_lock(path):
                    pytest.fail("second lock succeeded")
            raise RuntimeError()
    with exclusive_lock(path):
        pass
    path.unlink()


@pytest.mark.parametrize("child", ["", "warehouse", "workflow", "audit"])
def test_redirected_directory_rejected(tmp_path, child):
    target = tmp_path / "outside"
    target.mkdir(mode=0o700)
    base = tmp_path / "workspace"
    link = private_directory(base) / child if child else base
    if os.name == "nt":
        subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", str(link), str(target)], check=True)
    else:
        link.symlink_to(target, target_is_directory=True)
    with pytest.raises((ValueError, OSError)):
        prepare_workspace(base)
    assert not list(target.iterdir())


@posix
@pytest.mark.parametrize("child", ["", "warehouse", "workflow", "audit"])
def test_reject_exposed_posix(tmp_path, child):
    root = prepare_workspace(private_directory(tmp_path / "workspace"))
    exposed = root / child
    exposed.chmod(0o750)
    with pytest.raises(ValueError):
        prepare_workspace(root)
    assert stat.S_IMODE(exposed.stat().st_mode) == 0o750


def assert_sealed(path):
    import win32security as sec
    from costleak.enterprise.windows_acl import current_user
    sd = sec.GetNamedSecurityInfo(str(path), sec.SE_FILE_OBJECT, sec.DACL_SECURITY_INFORMATION)
    assert sd.GetSecurityDescriptorControl()[0] & sec.SE_DACL_PROTECTED
    acl = sd.GetSecurityDescriptorDacl()
    entries = [acl.GetAce(i) for i in range(acl.GetAceCount())]
    assert {sec.ConvertSidToStringSid(a[2]) for a in entries} == {
        current_user(), "S-1-5-18", "S-1-5-32-544"
    }
    assert all(a[0] == (sec.ACCESS_ALLOWED_ACE_TYPE, 3) for a in entries)


@windows
def test_reopen_python_private_snapshot(tmp_path):
    root = prepare_workspace(private_directory(tmp_path / "workspace"))
    old = root / "warehouse" / "old snapshot"
    old.mkdir(mode=0o700)
    ledger = old / "data.parquet"
    ledger.write_bytes(b"unchanged")
    prepare_workspace(root)
    assert ledger.read_bytes() == b"unchanged"
    private_directory(old, create=False)
    assert_sealed(old)


@windows
def test_upgrade_private_inherited_directory(tmp_path):
    import win32file
    import win32security as sec
    parent = private_directory(tmp_path / "parent")
    old = parent / "legacy"
    win32file.CreateDirectory(str(old), None)
    info = sec.GetNamedSecurityInfo(str(old), sec.SE_FILE_OBJECT, sec.DACL_SECURITY_INFORMATION)
    assert not info.GetSecurityDescriptorControl()[0] & sec.SE_DACL_PROTECTED
    (old / "ledger").write_bytes(b"unchanged")
    prepare_workspace(old)
    assert_sealed(old)
    assert (old / "ledger").read_bytes() == b"unchanged"


@windows
@pytest.mark.parametrize("child", ["", "warehouse", "audit", "workflow", "workflow/existing.db"])
def test_reject_windows_foreign_ace_without_repair(tmp_path, child):
    import win32security as sec
    root = prepare_workspace(private_directory(tmp_path / "workspace"))
    exposed = root / child
    if exposed.suffix:
        exposed.write_bytes(b"unchanged")
    flags = sec.DACL_SECURITY_INFORMATION
    acl = sec.GetNamedSecurityInfo(str(exposed), sec.SE_FILE_OBJECT, flags).GetSecurityDescriptorDacl()
    acl.AddAccessAllowedAce(sec.ACL_REVISION, 0x120089, sec.ConvertStringSidToSid("S-1-1-0"))
    sec.SetNamedSecurityInfo(str(exposed), sec.SE_FILE_OBJECT, flags, None, None, acl, None)
    with pytest.raises(ValueError, match="another Windows SID"):
        prepare_workspace(root)
    after = sec.GetNamedSecurityInfo(str(exposed), sec.SE_FILE_OBJECT, flags).GetSecurityDescriptorDacl()
    assert any(sec.ConvertSidToStringSid(after.GetAce(i)[2]) == "S-1-1-0"
               for i in range(after.GetAceCount()))


@windows
def test_junction_ancestor(tmp_path):
    target = private_directory(tmp_path / "outside")
    link = tmp_path / "junction"
    subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", str(link), str(target)], check=True)
    with pytest.raises(ValueError, match="Reparse"):
        private_directory(link / "store")
    assert not list(target.iterdir())


@windows
def test_creation_blocks_parent_grants_and_rejects_inherited_legacy(tmp_path):
    import win32file
    import win32security as sec
    parent = private_directory(tmp_path / "profile")
    flags = sec.DACL_SECURITY_INFORMATION
    acl = sec.GetNamedSecurityInfo(str(parent), sec.SE_FILE_OBJECT, flags).GetSecurityDescriptorDacl()
    acl.AddAccessAllowedAceEx(sec.ACL_REVISION, 3, 0x120089, sec.ConvertStringSidToSid("S-1-1-0"))
    sec.SetNamedSecurityInfo(str(parent), sec.SE_FILE_OBJECT, flags, None, None, acl, None)
    assert_sealed(private_directory(parent / "new"))
    old = parent / "legacy"
    win32file.CreateDirectory(str(old), None)
    with pytest.raises(ValueError, match="another Windows SID"):
        prepare_workspace(old)
    assert not list(old.iterdir())
