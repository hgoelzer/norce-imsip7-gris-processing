#!/usr/bin/env python3
"""Compress NetCDF files in-place using nccopy."""

import argparse
import concurrent.futures
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import netCDF4 as nc

sys.stdout.reconfigure(line_buffering=True)  # show progress immediately even when piped

# Serializes worker output so parallel jobs don't garble their lines.
_print_lock = threading.Lock()
# The HDF5 C library is not thread-safe; serialize all in-process netCDF4
# access (metadata checks are cheap). nccopy runs in its own processes and
# is unaffected, so actual compression stays fully parallel.
_nc_lock = threading.Lock()


def is_compressed(filepath: Path) -> bool:
    """Return True if any variable in the file uses deflate compression."""
    with _nc_lock, nc.Dataset(filepath, "r") as ds:
        for var in ds.variables.values():
            filters = var.filters()
            # filters() returns None for classic/NetCDF-3 variables
            if filters and filters.get("zlib", False):
                return True
    return False


@dataclass
class FileResult:
    status: str          # 'ok', 'skip', 'no_gain', 'error'
    size_before: int = 0
    size_after: int = 0
    elapsed: float = 0.0


def _run_nccopy(level: int, src: Path, dst: Path) -> tuple[bool, str]:
    """Run nccopy -d <level> src dst. Returns (success, stderr)."""
    result = subprocess.run(
        ["nccopy", "-d", str(level), str(src), str(dst)],
        capture_output=True,
        text=True,
    )
    return result.returncode == 0, result.stderr.strip()


def _validate_output(tmp_path: Path, name: str) -> str | None:
    """Return an error string if the temp output is unusable, else None."""
    if not tmp_path.exists() or tmp_path.stat().st_size == 0:
        return f"nccopy produced an empty file for {name}"
    try:
        with _nc_lock:
            nc.Dataset(tmp_path, "r").close()
    except Exception as exc:
        return f"output file is not valid NetCDF for {name}: {exc}"
    return None


def compress_file(
    filepath: Path,
    level: int = 4,
    recompress: bool = False,
    dry_run: bool = False,
    label: str = "",
) -> FileResult:
    """Compress a single NetCDF file in-place via a temp file.

    `label` is a short progress prefix (e.g. "[3/10]") prepended to each
    output line; with parallel workers it identifies which file a line
    belongs to.
    """

    def emit(msg: str) -> None:
        line = f"{label} {msg}" if label else msg
        with _print_lock:
            print(line)

    if filepath.is_symlink():
        emit(f"SKIP:  symlink (not followed): {filepath.name}")
        return FileResult("skip")
    if not filepath.exists():
        emit(f"ERROR: file not found: {filepath}")
        return FileResult("error")

    if filepath.suffix not in {".nc", ".nc4", ".netcdf"}:
        emit(f"SKIP:  not a NetCDF extension: {filepath.name}")
        return FileResult("skip")

    try:
        already = is_compressed(filepath)
    except Exception as exc:
        emit(f"ERROR: cannot open {filepath.name}: {exc}")
        return FileResult("error")

    if already and not recompress:
        size = filepath.stat().st_size
        emit(f"SKIP:  already compressed: {filepath.name}  ({size / 1e6:.1f} MB)")
        return FileResult("skip", size_before=size, size_after=size)

    size_before = filepath.stat().st_size

    if dry_run:
        tag = "DRY(recompress)" if already else "DRY"
        emit(f"{tag}: would compress {filepath.name}  ({size_before / 1e6:.1f} MB)")
        return FileResult("ok", size_before=size_before)

    tmp_fd, tmp_path_str = tempfile.mkstemp(
        dir=filepath.parent, prefix=".compress_tmp_", suffix=".nc"
    )
    os.close(tmp_fd)
    tmp_path = Path(tmp_path_str)

    t0 = time.monotonic()
    try:
        ok, stderr = _run_nccopy(level, filepath, tmp_path)
        elapsed = time.monotonic() - t0

        if not ok:
            emit(f"ERROR: nccopy failed for {filepath.name}:\n         {stderr}")
            return FileResult("error", size_before=size_before)

        err = _validate_output(tmp_path, filepath.name)
        if err:
            emit(f"ERROR: {err}")
            return FileResult("error", size_before=size_before)

        size_after = tmp_path.stat().st_size
        saved = size_before - size_after
        ratio = (saved / size_before * 100) if size_before else 0
        ratio_str = f"{ratio:.1f}% smaller" if ratio >= 0 else f"{-ratio:.1f}% larger"

        # In recompress mode: only replace the original if we actually gained space
        if already and size_after >= size_before:
            emit(
                f"NO GAIN: {filepath.name}  "
                f"{size_before / 1e6:.1f} MB -> {size_after / 1e6:.1f} MB  "
                f"({ratio_str}, keeping original)  [{elapsed:.1f}s]"
            )
            return FileResult("no_gain", size_before=size_before, size_after=size_before, elapsed=elapsed)

        tag = "RECOMPR" if already else "OK"
        shutil.move(str(tmp_path), str(filepath))
        emit(
            f"{tag}:  {filepath.name}  "
            f"{size_before / 1e6:.1f} MB -> {size_after / 1e6:.1f} MB  "
            f"({ratio_str})  [{elapsed:.1f}s]"
        )
        return FileResult("ok", size_before=size_before, size_after=size_after, elapsed=elapsed)

    except Exception as exc:
        emit(f"ERROR: unexpected error for {filepath.name}: {exc}")
        return FileResult("error", size_before=size_before)
    finally:
        if tmp_path.exists():
            tmp_path.unlink()


def collect_files(paths: list[Path], recursive: bool) -> list[Path]:
    files = []
    nc_exts = {".nc", ".nc4", ".netcdf"}
    for p in paths:
        if p.is_symlink():
            print(f"SKIP:  not following symlink: {p}")
        elif p.is_file():
            files.append(p)
        elif p.is_dir():
            if recursive:
                # os.walk(followlinks=False) never descends into symlinked
                # directories; filter out symlinked files too.
                for root, dirs, names in os.walk(p, followlinks=False):
                    dirs.sort()
                    files.extend(
                        Path(root) / n
                        for n in sorted(names)
                        if Path(n).suffix in nc_exts
                        and not (Path(root) / n).is_symlink()
                    )
            else:
                files.extend(
                    f for f in sorted(p.glob("*"))
                    if f.suffix in nc_exts and not f.is_symlink()
                )
        else:
            print(f"WARNING: path not found, skipping: {p}")
    return files


def fmt_bytes(n: int | float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if abs(n) < 1000:
            return f"{n:.1f} {unit}"
        n /= 1000
    return f"{n:.1f} TB"


def print_summary(results: list[FileResult], recompress: bool, wall_time: float | None = None) -> None:
    ok      = [r for r in results if r.status == "ok"]
    skipped = [r for r in results if r.status == "skip"]
    no_gain = [r for r in results if r.status == "no_gain"]
    errors  = [r for r in results if r.status == "error"]

    total_before = sum(r.size_before for r in ok)
    total_after  = sum(r.size_after  for r in ok)
    total_saved  = total_before - total_after
    total_time   = sum(r.elapsed for r in ok)
    ratio = (total_saved / total_before * 100) if total_before else 0

    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"  Files compressed : {len(ok)}")
    if recompress:
        print(f"  No gain (kept)   : {len(no_gain)}")
    print(f"  Files skipped    : {len(skipped)}")
    print(f"  Files errored    : {len(errors)}")
    if ok:
        print(f"  Size before      : {fmt_bytes(total_before)}")
        print(f"  Size after       : {fmt_bytes(total_after)}")
        print(f"  Space saved      : {fmt_bytes(total_saved)}  ({ratio:.1f}%)")
        print(f"  Total time       : {total_time:.1f}s")
        if wall_time is not None:
            print(f"  Wall time        : {wall_time:.1f}s")
        if total_time > 0:
            print(f"  Throughput       : {total_before / 1e6 / total_time:.1f} MB/s")
    print("=" * 60)


def main():
    parser = argparse.ArgumentParser(
        description="Compress NetCDF files in-place using nccopy.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "paths",
        nargs="+",
        type=Path,
        help="NetCDF files or directories to compress.",
    )
    parser.add_argument(
        "-r", "--recursive",
        action="store_true",
        help="Recurse into directories.",
    )
    parser.add_argument(
        "-l", "--level",
        type=int,
        default=4,
        choices=range(1, 10),
        metavar="1-9",
        help="Deflate compression level (default: 4).",
    )
    parser.add_argument(
        "--recompress",
        action="store_true",
        help=(
            "Attempt to recompress already-compressed files at the given level. "
            "The original is only replaced if the result is actually smaller."
        ),
    )
    parser.add_argument(
        "-j", "--jobs",
        type=int,
        default=1,
        metavar="N",
        help=(
            "Number of files to compress in parallel (default: 1). "
            "Each worker runs its own nccopy process, so set this to the "
            "number of CPU cores allocated on the node."
        ),
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be done without modifying files.",
    )
    args = parser.parse_args()

    if args.jobs < 1:
        parser.error("--jobs must be >= 1")

    files = collect_files(args.paths, args.recursive)

    if not files:
        print("No NetCDF files found.")
        sys.exit(0)

    n = len(files)
    workers = min(args.jobs, n)
    print(f"Found {n} file(s) to process.", end=" ")
    if workers > 1:
        print(f"Using {workers} parallel workers.")
    else:
        print()

    t_start = time.monotonic()

    def work(indexed):
        i, f = indexed
        return compress_file(
            f,
            level=args.level,
            recompress=args.recompress,
            dry_run=args.dry_run,
            label=f"[{i}/{n}]",
        )

    indexed = list(enumerate(files, 1))

    if workers > 1:
        # nccopy does the heavy lifting in its own subprocess, so threads are
        # enough to keep `workers` cores busy simultaneously.
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
            results = list(ex.map(work, indexed))
    else:
        results = [work(item) for item in indexed]

    wall_time = time.monotonic() - t_start

    print_summary(results, recompress=args.recompress, wall_time=wall_time)

    if any(r.status == "error" for r in results):
        sys.exit(1)


if __name__ == "__main__":
    main()
