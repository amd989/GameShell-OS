"""A recipe that changes needs a new REVISION. The package keeps its version otherwise, and a GameShell updated in place
keeps the old build: in stage 4b that happened to OpenTyrian, then to Cave Story, TIC-80 and Hurrican."""
import hashlib
import re

from conftest import SRC

RECIPES = SRC / "emulators/recipes"
KNOWN = SRC / "emulators/revisions.tsv"


def known():
    """{(name, revision): sha256 of the recipe at that revision}"""
    rows = (line.split("\t") for line in KNOWN.read_text().splitlines() if line and not line.startswith("#"))
    return {(name, revision): sha for name, revision, sha in rows}


def test_every_changed_recipe_has_a_new_revision():
    seen = known()
    for f in sorted(RECIPES.glob("*.sh")):
        text = f.read_bytes()
        revision = re.search(rb"^REVISION=(\S+)$", text, re.M).group(1).decode()
        sha = hashlib.sha256(text).hexdigest()
        assert seen.get((f.stem, revision)) == sha, (
            "%s changed: raise its REVISION, then add the line \"%s\\t<REVISION>\\t%s\" (with the new sha256) to "
            "emulators/revisions.tsv" % (f.name, f.stem, "<sha256 of the recipe>"))


def test_each_line_is_a_recipe_that_is_there():
    assert {name for name, _ in known()} <= {f.stem for f in RECIPES.glob("*.sh")}
