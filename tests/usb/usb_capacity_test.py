#!/usr/bin/env python3
"""Non-destructive real-capacity test for a removable drive (h2testw/f3-style).

Fills the FREE space of a mounted volume with deterministic, index-stamped
1 MiB blocks inside a dedicated folder, then reads everything back bypassing
the OS cache (Windows: FILE_FLAG_NO_BUFFERING) and verifies it.

Existing files are not touched, but on a counterfeit drive that wraps writes
around, writing past the real capacity can overwrite older data: back the
volume up first.

Usage:  python usb_capacity_test.py D:\\ report.json [--keep] [--max-mib=N]
"""
import ctypes
import json
import os
import random
import shutil
import sys
import time

BLOCK = 1 << 20          # 1 MiB
FILE_BLOCKS = 256        # 256 MiB per test file
MARGIN = 64 << 20        # leave 64 MiB free
MAGIC = b"NOCTIS-CAPTEST\x00\x00"  # 16 bytes


def block_bytes(index: int) -> bytes:
    rnd = random.Random(0x5EED_0000 ^ index)
    body = rnd.randbytes(BLOCK - 24)
    return MAGIC + index.to_bytes(8, "little") + body


def open_unbuffered(path: str):
    """Return a callable reading n bytes without the Windows file cache."""
    if os.name != "nt":
        fd = os.open(path, os.O_RDONLY)
        try:
            os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
        except (AttributeError, OSError):
            pass
        return (lambda n: os.read(fd, n)), (lambda: os.close(fd))

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateFileW.restype = ctypes.c_void_p
    k32.CreateFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32,
                                ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p]
    k32.ReadFile.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32,
                             ctypes.POINTER(ctypes.c_uint32), ctypes.c_void_p]
    k32.VirtualAlloc.restype = ctypes.c_void_p
    k32.VirtualAlloc.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.c_uint32]
    k32.CloseHandle.argtypes = [ctypes.c_void_p]
    GENERIC_READ, OPEN_EXISTING = 0x80000000, 3
    NO_BUFFERING, SEQUENTIAL = 0x20000000, 0x08000000
    h = k32.CreateFileW(path, GENERIC_READ, 1, None, OPEN_EXISTING, NO_BUFFERING | SEQUENTIAL, None)
    if h in (None, ctypes.c_void_p(-1).value):
        raise ctypes.WinError(ctypes.get_last_error())
    buf = k32.VirtualAlloc(None, BLOCK, 0x3000, 0x04)  # page-aligned
    got = ctypes.c_uint32(0)

    def read(n):
        if not k32.ReadFile(h, buf, n, ctypes.byref(got), None):
            raise ctypes.WinError(ctypes.get_last_error())
        return ctypes.string_at(buf, got.value)

    return read, (lambda: k32.CloseHandle(h))


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    root, report_path = sys.argv[1], sys.argv[2]
    keep = "--keep" in sys.argv
    tdir = os.path.join(root, "noctis-captest")
    os.makedirs(tdir, exist_ok=True)
    report = {"volume": root, "started": time.strftime("%Y-%m-%dT%H:%M:%S"), "block": BLOCK}

    free = shutil.disk_usage(root).free
    total_blocks = max(0, (free - MARGIN) // BLOCK)
    for a in sys.argv:
        if a.startswith("--max-mib="):
            total_blocks = min(total_blocks, int(a.split("=", 1)[1]))
    report["free_bytes_before"] = free
    report["planned_bytes"] = total_blocks * BLOCK

    # ---- write phase
    t0 = time.time()
    written, files, idx = 0, [], 0
    try:
        while idx < total_blocks:
            name = os.path.join(tdir, f"f{len(files):04d}.bin")
            n = min(FILE_BLOCKS, total_blocks - idx)
            with open(name, "wb", buffering=0) as fh:
                for _ in range(n):
                    fh.write(block_bytes(idx))
                    idx += 1
                    written += BLOCK
                os.fsync(fh.fileno())
            files.append((name, idx - n, n))
            el = time.time() - t0
            print(f"write {written/2**30:6.2f} GiB  {written/2**20/max(el,1e-6):6.1f} MiB/s", flush=True)
    except OSError as e:
        report["write_error"] = repr(e)
    report["written_bytes"] = written
    report["write_seconds"] = round(time.time() - t0, 1)

    # ---- read/verify phase (cache bypassed)
    t1 = time.time()
    ok = bad = 0
    first_bad = None
    aliases = 0
    for name, start, n in files:
        read, close = open_unbuffered(name)
        try:
            for i in range(n):
                exp_idx = start + i
                data = read(BLOCK)
                if data == block_bytes(exp_idx):
                    ok += BLOCK
                else:
                    bad += BLOCK
                    if data[:16] == MAGIC:
                        aliases += 1  # data from another offset: wrap-around signature
                    if first_bad is None:
                        first_bad = {"file": os.path.basename(name), "block_index": exp_idx,
                                     "offset_in_test_bytes": exp_idx * BLOCK,
                                     "found_index": int.from_bytes(data[16:24], "little") if data[:16] == MAGIC else None}
        finally:
            close()
        el = time.time() - t1
        print(f"verify {(ok+bad)/2**30:6.2f} GiB  ok={ok/2**30:.2f} bad={bad/2**30:.2f}  {(ok+bad)/2**20/max(el,1e-6):6.1f} MiB/s", flush=True)
    report.update({"verified_ok_bytes": ok, "verified_bad_bytes": bad, "aliased_blocks": aliases,
                   "first_bad": first_bad, "read_seconds": round(time.time() - t1, 1)})
    report["verdict"] = "PASS" if bad == 0 and "write_error" not in report else "FAIL"

    if not keep:
        for name, _, _ in files:
            try:
                os.remove(name)
            except OSError:
                pass
        try:
            os.rmdir(tdir)
        except OSError:
            pass
    report["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    with open(report_path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)
    print(json.dumps(report, indent=2))
    return 0 if report["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
