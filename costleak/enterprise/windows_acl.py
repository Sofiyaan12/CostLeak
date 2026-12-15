"""Native Windows security for local, single-user CostLeak storage."""
from contextlib import closing
import stat

import ntsecuritycon as rights
import pywintypes
import win32api
import win32con
import win32file
import win32security as security
import winerror

SYSTEM = "S-1-5-18"
ADMINISTRATORS = "S-1-5-32-544"
OWNER_RIGHTS = "S-1-3-4"
INHERITED = 0x10  # INHERITED_ACE in the Windows SDK
CHILDREN = rights.OBJECT_INHERIT_ACE | rights.CONTAINER_INHERIT_ACE


def current_user():
    with closing(security.OpenProcessToken(
        win32api.GetCurrentProcess(), win32con.TOKEN_QUERY
    )) as token:
        sid, _ = security.GetTokenInformation(token, security.TokenUser)
        return security.ConvertSidToStringSid(sid)


def descriptor(user):
    # P disables parent inheritance. Children inherit only the three trusted SIDs.
    grants = "".join(f"(A;OICI;FA;;;{sid})" for sid in (user, SYSTEM, ADMINISTRATORS))
    return security.ConvertStringSecurityDescriptorToSecurityDescriptor(
        f"O:{user}D:P{grants}", 1
    )


def check_path(path):
    # Reject device paths, alternate streams and ambiguous Win32 aliases.
    if (len(path.drive) != 2 or not path.is_absolute()
            or any(":" in p or p.endswith((" ", ".")) for p in path.parts[1:])):
        raise ValueError("Use a local, absolute Windows workspace path")
    for part in reversed(path.parents):
        if win32api.GetFileAttributes(str(part)) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError(f"Reparse point in workspace path: {part}")


def inspect_acl(handle, user, path, directory):
    info = win32file.GetFileInformationByHandle(handle)
    attrs = info[0]
    if (attrs & stat.FILE_ATTRIBUTE_REPARSE_POINT
            or bool(attrs & stat.FILE_ATTRIBUTE_DIRECTORY) != directory
            or (not directory and info[7] != 1)):
        raise ValueError(f"Unexpected file type or link in workspace: {path}")
    sd = security.GetSecurityInfo(
        handle, security.SE_FILE_OBJECT,
        security.OWNER_SECURITY_INFORMATION | security.DACL_SECURITY_INFORMATION,
    )
    owner = security.ConvertSidToStringSid(sd.GetSecurityDescriptorOwner())
    acl = sd.GetSecurityDescriptorDacl()
    if owner not in {user, SYSTEM, ADMINISTRATORS} or acl is None:
        raise ValueError(f"Unsafe owner or missing Windows DACL: {path}")

    protected = bool(sd.GetSecurityDescriptorControl()[0] & security.SE_DACL_PROTECTED)
    inheritable = False
    usable = False
    for i in range(acl.GetAceCount()):
        ace = acl.GetAce(i)
        kind, flags = ace[0]
        # Do not discard denials or reinterpret object/callback/conditional ACEs.
        if kind != security.ACCESS_ALLOWED_ACE_TYPE or len(ace) != 3:
            raise ValueError(f"Unsupported Windows access rule: {path}")
        sid = security.ConvertSidToStringSid(ace[2])
        # CPython mkdir(0700) grants OWNER RIGHTS (OW). Resolve it against
        # this object's verified owner, including on inherited snapshot files.
        # Re-seal managed directories with the explicit user's SID.
        if sid == OWNER_RIGHTS:
            protected = False
            sid = owner
            if owner == ADMINISTRATORS and security.CheckTokenMembership(
                None, sd.GetSecurityDescriptorOwner()
            ):
                sid = user
        if sid not in {user, SYSTEM, ADMINISTRATORS}:
            raise ValueError(f"Workspace grants access to another Windows SID: {path}")
        if flags & INHERITED:
            protected = False
        if sid == user and not flags & rights.INHERIT_ONLY_ACE:
            required = rights.FILE_ALL_ACCESS if directory else rights.FILE_GENERIC_READ
            if ace[1] & required == required:
                usable = True
                if flags == CHILDREN:
                    inheritable = True
    if not usable:
        raise ValueError(f"Missing current-user access to private storage: {path}")
    return protected and inheritable


def open_object(path, *, writable=False):
    access = rights.READ_CONTROL | rights.FILE_READ_ATTRIBUTES
    if writable:
        access |= rights.WRITE_DAC
    return win32file.CreateFile(
        str(path), access, win32con.FILE_SHARE_READ | win32con.FILE_SHARE_WRITE,
        None, win32con.OPEN_EXISTING,
        win32con.FILE_FLAG_BACKUP_SEMANTICS | win32file.FILE_FLAG_OPEN_REPARSE_POINT, None,
    )


def check_key(path):
    check_path(path)
    with closing(open_object(path)) as handle:
        inspect_acl(handle, current_user(), path, False)


def check_contents(path, user):
    # Preflight descendants before any inheritable ACL change. Never follow links.
    for child in path.iterdir():
        with closing(open_object(child)) as handle:
            attrs = win32file.GetFileInformationByHandle(handle)[0]
            directory = bool(attrs & stat.FILE_ATTRIBUTE_DIRECTORY)
            inspect_acl(handle, user, child, directory)
            if directory:
                check_contents(child, user)


def secure_directory(path, *, create):
    check_path(path)
    user = current_user()
    sd = descriptor(user)
    if create:
        attributes = pywintypes.SECURITY_ATTRIBUTES()
        attributes.SECURITY_DESCRIPTOR = sd
        attributes.bInheritHandle = False
        try:
            win32file.CreateDirectory(str(path), attributes)
        except pywintypes.error as exc:
            if exc.winerror != winerror.ERROR_ALREADY_EXISTS:
                raise
    with closing(open_object(path, writable=True)) as handle:
        sealed = inspect_acl(handle, user, path, True)
        check_contents(path, user)
        if not sealed:
            # Only upgrade a previously private directory. Never bless exposed data.
            # WRITE_DAC was checked on this non-following handle. An elevated
            # process may create files with Administrators as their default owner.
            security.SetSecurityInfo(
                handle, security.SE_FILE_OBJECT,
                security.DACL_SECURITY_INFORMATION | security.PROTECTED_DACL_SECURITY_INFORMATION,
                None, None, sd.GetSecurityDescriptorDacl(), None,
            )
            if not inspect_acl(handle, user, path, True):
                raise ValueError(f"Unable to protect Windows workspace: {path}")
