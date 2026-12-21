"""Prepare a portable, fixed dashboard snapshot from verified local data."""

import argparse
from pathlib import Path
from shutil import copy2
from tempfile import TemporaryDirectory

from src.data_loader import latest_processed_manifest, load_processed_snapshot


FIXED_SNAPSHOT = Path("data/deployment/processed/market_data_fixed/manifest.json")


def prepare_snapshot(project_root: Path, source: Path) -> Path:
    """Copy only the files needed to load and verify the fixed snapshot locally."""
    _, metadata = load_processed_snapshot(source)
    destination = project_root / FIXED_SNAPSHOT
    bundle = project_root / "data" / "deployment"
    if bundle.exists():
        raise FileExistsError(f"A fixed snapshot already exists at {bundle}.")

    raw_manifest = source.parents[2] / "raw" / metadata["source_snapshot"] / "manifest.json"
    with TemporaryDirectory(prefix=".snapshot_", dir=bundle.parent) as temp:
        staging = Path(temp)
        staged_manifest = staging / destination.relative_to(bundle)
        staged_raw_manifest = staging / "raw" / metadata["source_snapshot"] / "manifest.json"
        staged_manifest.parent.mkdir(parents=True)
        staged_raw_manifest.parent.mkdir(parents=True)
        copy2(source, staged_manifest)
        copy2(source.parent / metadata["file"], staged_manifest.parent / metadata["file"])
        copy2(raw_manifest, staged_raw_manifest)
        load_processed_snapshot(staged_manifest)
        staging.rename(bundle)
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, help="Processed manifest to freeze; defaults to the latest verified local snapshot.")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    source = args.manifest or latest_processed_manifest(root / "data" / "processed")
    print(f"Fixed snapshot: {prepare_snapshot(root, source.resolve()).relative_to(root)}")
