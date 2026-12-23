"""Static URL resolution and site-file visibility."""
import os
import posixpath
from pathlib import PureWindowsPath
from urllib.parse import unquote, urlsplit

def site_path(target, site_dir):
    path = posixpath.normpath(unquote(urlsplit(target).path))
    parts = [part for part in path.split("/") if part and part not in (".", "..")]
    if any("\\" in part or PureWindowsPath(part).drive or (os.name == "nt" and ":" in part)
           for part in parts):
        raise ValueError("invalid static path")
    return os.path.join(site_dir, *parts)

def checked_path(path, site_dir, server_dir, private_files):
    root = os.path.realpath(site_dir)
    resolved = os.path.realpath(path)
    if os.path.commonpath([root, resolved]) != root:
        raise ValueError("static path leaves the site directory")
    relative = os.path.relpath(resolved, root)
    if any(part.startswith(".") for part in relative.split(os.sep)):
        raise ValueError("hidden static path")
    server_root = os.path.realpath(server_dir)
    try:
        server_file = os.path.commonpath([server_root, resolved]) == server_root
    except ValueError:
        server_file = False
    if server_file:
        raise ValueError("server files are private")
    if os.path.normcase(resolved) in {os.path.normcase(os.path.realpath(file)) for file in private_files}:
        raise ValueError("private file")
    return resolved

