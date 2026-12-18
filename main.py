import os
import sys

from core.config import ROOT
from ui.app import JarvisApp


def main():
    if "--startup" in sys.argv:
        os.chdir(ROOT)
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    app = JarvisApp(sys.argv)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
