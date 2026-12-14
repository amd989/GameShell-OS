"""What is kept over a restart, in one small file that is written whole or not at all."""
import json
import os


class State:
    def __init__(self, path):
        self.path = path
        try:
            values = json.loads(path.read_bytes())
        except (OSError, ValueError):
            values = {}
        self.values = values if isinstance(values, dict) else {}

    def get(self, name, default):
        """The value, if it is of the same kind as the default."""
        v = self.values.get(name, default)
        return v if default is None or type(v) is type(default) else default

    def set(self, name, value):
        if self.values.get(name) == value and name in self.values:
            return
        self.values[name] = value
        self.path.parent.mkdir(parents=True, exist_ok=True)
        part = self.path.with_name(self.path.name + ".part")
        with open(part, "w") as f:
            json.dump(self.values, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(part, self.path)
