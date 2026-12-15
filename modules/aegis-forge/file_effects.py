# Copyright 2026 Dylan A. Mordaunt and Aegis Workbench contributors
# SPDX-License-Identifier: Apache-2.0
"""Read-only, bounded state observations for one explicit local-file destination."""
import hashlib
import os
from pathlib import Path
import re
import stat
import sys
import unicodedata

MAX_FILE = 512 * 1024 * 1024


class FileEffectError(ValueError):
    """The destination is unsupported or its state cannot be established."""


def sha256(value):
    return isinstance(value, str) and bool(re.fullmatch(r'[a-f0-9]{64}', value))


def path_key(value):
    # Conservatively group case and canonical-Unicode aliases even on hosts
    # where these happen to name different files. This avoids treating common
    # aliases on case-insensitive filesystems as independent destinations.
    return unicodedata.normalize('NFD', os.path.normcase(os.path.normpath(value))).casefold()


def path_digest(value):
    return hashlib.sha256(os.fsencode(path_key(value))).hexdigest()


def target_path(value, workspace):
    path = Path(value)
    if not path.is_absolute() or '..' in path.parts or path.name in {'', '.', '..'}:
        raise FileEffectError('absolute_file_destination_required')
    path = path.absolute()
    if path.anchor == '//' or (os.name == 'nt' and (path.drive.startswith('\\\\') or os.path.isreserved(path))):
        raise FileEffectError('local_file_destination_required')
    key = Path(path_key(path))
    if key.is_relative_to(path_key(workspace)):
        raise FileEffectError('destination_must_be_outside_workspace')
    source = Path(__file__).resolve().parent
    application = source.parent.parent if source.parent.name == 'modules' and (source.parent.parent/'suite.json').is_file() else source
    if key.is_relative_to(path_key(application)):
        raise FileEffectError('destination_must_be_outside_application')
    return path


def snapshot(path):
    """Record parent identity and regular-file bytes without following links."""
    path = Path(path)
    parent = path.parent
    if any(p.is_symlink() for p in (parent, *parent.parents)) or parent.resolve(strict=True) != parent or not parent.is_dir():
        raise FileEffectError('unsafe_destination_parent')
    parent_stat = parent.stat()
    parent_id = {'device':parent_stat.st_dev, 'inode':parent_stat.st_ino}
    try:
        first = path.lstat()
    except FileNotFoundError:
        now = parent.stat()
        if (now.st_dev,now.st_ino)!=(parent_stat.st_dev,parent_stat.st_ino):
            raise FileEffectError('destination_parent_changed_during_read')
        return parent_id, {'state':'absent'}
    if not stat.S_ISREG(first.st_mode) or first.st_nlink != 1 or first.st_size > MAX_FILE:
        raise FileEffectError('destination_not_a_single_regular_file')
    fd = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) |
                 getattr(os, 'O_NONBLOCK', 0) | getattr(os, 'O_BINARY', 0))
    with os.fdopen(fd, 'rb') as stream:
        opened = os.fstat(stream.fileno())
        if (opened.st_dev,opened.st_ino) != (first.st_dev,first.st_ino) or not stat.S_ISREG(opened.st_mode):
            raise FileEffectError('destination_changed_during_read')
        hasher=hashlib.sha256();total=0
        while chunk:=stream.read(min(1024*1024,MAX_FILE+1-total)):
            total+=len(chunk)
            if total>MAX_FILE: raise FileEffectError('destination_file_too_large')
            hasher.update(chunk)
        digest=hasher.hexdigest()
        last = os.fstat(stream.fileno())
    def identity(value, *, handle=False):
        # In CPython 3.15 Windows lstat exposes creation time as ctime.
        # fstat supplies both creation and change time. Compare like fields.
        stamp = value.st_birthtime_ns if handle and sys.platform == 'win32' else value.st_ctime_ns
        return (value.st_dev,value.st_ino,value.st_size,value.st_nlink,value.st_mtime_ns,stamp)
    if (identity(first) != identity(opened, handle=True) or
            identity(opened, handle=True) != identity(last, handle=True) or
            opened.st_ctime_ns != last.st_ctime_ns):
        raise FileEffectError('destination_changed_during_read')
    try: current=path.lstat()
    except FileNotFoundError: raise FileEffectError('destination_changed_during_read') from None
    now=parent.stat()
    if identity(current)!=identity(last, handle=True) or (now.st_dev,now.st_ino)!=(parent_stat.st_dev,parent_stat.st_ino):
        raise FileEffectError('destination_changed_during_read')
    return parent_id, {'state':'file','sha256':digest,'size':last.st_size,
                       'device':last.st_dev,'inode':last.st_ino,
                       'mtime_ns':last.st_mtime_ns,'ctime_ns':last.st_ctime_ns}


def valid_snapshot(value):
    if not isinstance(value,dict): return False
    if value == {'state':'absent'}: return True
    return (set(value)=={'state','sha256','size','device','inode','mtime_ns','ctime_ns'} and
            value['state']=='file' and sha256(value['sha256']) and
            all(type(value[k]) is int and value[k] >= 0 for k in ('size','device','inode')) and
            all(type(value[k]) is int for k in ('mtime_ns','ctime_ns')) and
            value['size'] <= MAX_FILE)


def desired(value):
    if value == 'absent': return {'state':'absent'}
    if sha256(value): return {'state':'file','sha256':value}
    raise FileEffectError('expected_after_must_be_absent_or_sha256')


def valid_desired(value):
    return (value == {'state':'absent'} or
            isinstance(value,dict) and set(value)=={'state','sha256'} and
            value['state']=='file' and sha256(value['sha256']))


def matches(expected, observed):
    return (valid_desired(expected) and valid_snapshot(observed) and
            expected['state']==observed['state'] and
            (expected['state']=='absent' or expected['sha256']==observed['sha256']))


def transition(before, after):
    if not valid_snapshot(before) or not valid_desired(after) or matches(after,before):
        raise FileEffectError('destination_transition_must_change_state')
    if before['state']=='absent': return 'create'
    if after['state']=='absent': return 'remove'
    return 'replace'
