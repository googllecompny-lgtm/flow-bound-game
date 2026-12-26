"""Where everything is read from and written to."""

import os

KIT = os.path.dirname(os.path.abspath(__file__))
FIGHTER = os.path.dirname(KIT)
REPO = os.path.abspath(os.path.join(FIGHTER, "..", "..", ".."))
MAKEHUMAN = os.path.join(REPO, "Art", "ThirdParty", "_cache", "makehuman", "makehuman", "data")
CHARACTERS = os.path.join(REPO, "Art", "Characters")          # charpipe, used but never changed
EXPORT = os.path.join(REPO, "Art", "Export", "Larch", "Fighter")
SOURCE = os.path.join(REPO, "Art", "Source", "Larch", "Fighter")
PREVIEWS = os.path.join(REPO, "docs", "art", "previews", "larch")


def ensure(path):
    os.makedirs(path, exist_ok=True)
    return path
