"""Make a flat, link-free sidecar ZIP from a newly built PyInstaller onedir."""
from pathlib import Path
import shutil
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from gen_bundle import main as bundle_main  # noqa: E402


def archive_sidecar(app: Path, archive: Path) -> None:
    app = app.resolve(strict=True)
    for link in app.rglob("*"):
        if not link.is_symlink():
            continue
        # PyInstaller on Linux uses relative symlinks for shared library aliases.
        # Flatten only file aliases within this fresh build; the installer must
        # continue to reject all archive links.
        target = link.resolve(strict=True)
        if not target.is_relative_to(app) or not target.is_file():
            raise ValueError(f"invalid build link: {link.relative_to(app)}")
        link.unlink()
        shutil.copy2(target, link)

    if bundle_main(["--dir", str(app), "--archive-root", ""]):
        raise RuntimeError("could not create bundle manifest")
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED, allowZip64=False) as zf:
        for file in sorted(app.rglob("*")):
            if file.is_file():
                zf.write(file, file.relative_to(app).as_posix())


if __name__ == "__main__":
    archive_sidecar(Path(sys.argv[1]), Path(sys.argv[2]))
