"""Read the managed cloud seat declaration without changing login policy."""
import configparser
import os
from pathlib import Path
import pwd
import stat


CLOUD_SEAT = Path("/etc/plasmalogin.conf.d/20-moos-cloud-autologin.conf")
EDITION = Path("/usr/lib/moos/edition")


def managed_seat(path, owner):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
        return False
    config = configparser.ConfigParser(interpolation=None)
    config.read_string(path.read_text())
    return (not config.defaults() and config.sections() == ["Autologin"]
            and dict(config["Autologin"]) == {
                "user": owner, "session": "plasma.desktop", "relogin": "true"})


def primary_seat():
    """Only the managed primary seat uses the default private route."""
    try:
        edition = EDITION.read_text().strip()
    except FileNotFoundError:
        return None
    if edition != "moos-cloud" and not (edition == "moos-arm" and CLOUD_SEAT.exists()):
        return None
    uid = os.getuid()
    try:
        return uid == 1000 and managed_seat(CLOUD_SEAT, pwd.getpwuid(uid).pw_name)
    except (OSError, ValueError, KeyError, configparser.Error):
        return False
