"""Launch the packaged frontend on loopback without installing Node."""
import os
from pathlib import Path
import runpy
import sys

if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    if not (root / "public/index.html").is_file():
        raise SystemExit("Missing packaged public/index.html. Follow the source build in README.md.")
    os.chdir(root / "backend")
    sys.path.insert(0, str(Path.cwd()))
    os.environ.update(MYCELIUM_UI_DIST=str(root / "public"), MYCELIUM_HOST="127.0.0.1",
                      MYCELIUM_PUBLIC="1", MYCELIUM_AUTO_STORY="1", MYCELIUM_LLM="cached")
    os.environ.setdefault("MYCELIUM_DB", "var/brief-demo.db")
    runpy.run_module("mycelium.api.run", run_name="__main__")
