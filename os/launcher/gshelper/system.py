"""Settings of the system itself."""
import os
import re
from pathlib import Path

from gshelper.server import Refused, Text, command


class System:
    def __init__(self, state, root=Path("/")):
        self.state, self.root, self.tell = state, root, lambda e: None

    @command("timezone", to=Text(60))
    def timezone(self, to):
        file = self.root / "usr/share/zoneinfo" / to
        try:
            good = re.fullmatch(r"[A-Z][A-Za-z0-9_+-]*(/[A-Z][A-Za-z0-9_+-]*)*", to) and file.read_bytes()[:4] == b"TZif"
        except OSError:
            good = False
        if not good:
            raise Refused("There is no such time zone.")
        new = self.root / "etc/localtime.new"
        new.unlink(missing_ok=True)
        new.symlink_to("/usr/share/zoneinfo/" + to)
        os.replace(new, self.root / "etc/localtime")
        (self.root / "etc/timezone").write_text(to + "\n")
        return to
