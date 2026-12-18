import os
import sys

from ui.app import JarvisApp


def main():
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    app = JarvisApp(sys.argv)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
