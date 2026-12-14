"""Favourites, by entry. 0.5 kept them as a file group, which the games part cannot hold."""
import json
import os


class Favourites:
    def __init__(self, path):
        self.path = path
        try:
            all_of_them = json.loads(path.read_bytes())
        except (OSError, ValueError):
            all_of_them = {}
        self.all = {k: [g for g in v if isinstance(g, str)] for k, v in all_of_them.items() if isinstance(v, list)} if isinstance(all_of_them, dict) else {}

    def list(self, entry):
        """The games, as they are called below the folder of the entry."""
        return sorted(self.all.get(entry, []), key=lambda g: g.rpartition("/")[2].casefold())

    def has(self, entry, game):
        return game in self.all.get(entry, [])

    def add(self, entry, game):
        if not self.has(entry, game):
            self._save({**self.all, entry: self.all.get(entry, []) + [game]})

    def remove(self, entry, game):
        if self.has(entry, game):
            self._save({**self.all, entry: [g for g in self.all[entry] if g != game]})

    def _save(self, new):
        """All of it or nothing, also when the power goes."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        part = self.path.with_name(self.path.name + ".part")
        with open(part, "w") as f:
            json.dump(new, f, ensure_ascii=False, indent=1)
            f.flush()
            os.fsync(f.fileno())
        os.replace(part, self.path)
        self.all = new
