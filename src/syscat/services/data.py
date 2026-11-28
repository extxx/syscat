import shutil
from pathlib import Path


def data_directory() -> Path:
    return Path.home() / "Library" / "Application Support" / "syscat"


def delete_data(path: Path):
    expected = data_directory()
    if (
        path != expected
        or path.is_symlink()
        or path.parent.resolve() != expected.parent
    ):
        raise ValueError("Refusing to delete an unexpected data directory")
    if path.exists():
        shutil.rmtree(path)
