from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]  # up from game/core to project root

def get_asset_path(rel: str) -> str:
    """Return a posix-style absolute path for pygame loaders."""
    return str((BASE_DIR / rel).as_posix())