"""Writes the sentences that are new in the code into 00_English.ini, for translators. Run in the tools container:
python3 /src/tests/sync_words.py > new-00_English.ini"""
import sys

sys.path[:0] = ["/src/tests", "/src/launcher", "/src/games", "/src/base"]
import test_launcher_settings as t
from gslauncher.lang import Lang

old = (t.LANGS / "00_English.ini").read_text().rstrip()
new = sorted(t.words_in_the_code() - set(Lang(t.LANGS, "00_English.ini").texts))
print(old + ("\n\n; new in GameShell OS" if "; new in GameShell OS" not in old else ""))
for w in new:
    print("%s=%s" % (w, w))
