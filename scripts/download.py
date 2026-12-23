#!/usr/bin/env python
"""Download the YOLOPOD dataset from hf-mirror (curl-based, resumable, parallel).

Why curl instead of urllib: the mirror throttles individual sockets and urllib
has no reliable per-read timeout, so a stalled worker can block for minutes.
curl keeps working with ``--retry``, honours Range for resume and fails fast.

Usage:
    python scripts/download.py [--workers 16] [--root data/raw]

The file list + exact sizes come from the HF tree API, so an interrupted run is
always resumable: only files whose local size differs from the expected size are
(re)downloaded.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

REPO = "Project-AgML/YOLOPOD_Soyabean_Pod_Counting_Dataset"
ENDPOINT = "https://hf-mirror.com"
API = f"{ENDPOINT}/api/datasets/{REPO}/tree/main"
BASE = f"{ENDPOINT}/datasets/{REPO}/resolve/main/"
UA = "Mozilla/5.0 (yolopod-downloader)"
EXTRA = ["annotations.json", "metadata.jsonl", "README.md"]


def api_page(url: str) -> tuple[list[dict], str | None]:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as resp:
        body = json.loads(resp.read().decode("utf-8"))
        link = resp.headers.get("Link", "")
    nxt = None
    if link:
        m = re.search(r"<([^>]+)>;\s*rel=\"next\"", link)
        if m:
            nxt = m.group(1)
    return body, nxt


def list_files(path: str = "images") -> dict[str, int]:
    out: dict[str, int] = {}
    url = f"{API}/{path}?recursive=true&expand=false" if path else f"{API}?recursive=true&expand=false"
    while url:
        page, nxt = api_page(url)
        for item in page:
            if item.get("type") == "file":
                out[item["path"]] = int(item.get("size") or 0)
        url = nxt
    return out


def fetch(url: str, dest: str, resume: bool) -> tuple[bool, str]:
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    cmd = ["curl", "-sS", "-L", "--retry", "4", "--retry-delay", "2",
           "--connect-timeout", "20", "--max-time", "1800",
           "-o", dest, url]
    if resume:
        cmd.insert(1, "-C")
        cmd.insert(2, "-")
    try:
        p = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                           timeout=1900)
    except subprocess.TimeoutExpired:
        return False, "curl timeout"
    if p.returncode != 0:
        return False, (p.stderr or b"").decode("utf-8", "ignore").strip()[:200]
    return True, ""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--root", default=os.path.join("data", "raw"))
    ap.add_argument("--list-only", action="store_true")
    args = ap.parse_args()

    root = args.root
    os.makedirs(root, exist_ok=True)
    manifest_path = os.path.join(root, "_manifest.json")

    if os.path.exists(manifest_path) and os.path.getsize(manifest_path) > 100:
        manifest = json.loads(open(manifest_path, encoding="utf-8").read())
        print(f"manifest cached: {len(manifest)} files")
    else:
        print("fetching file list from HF tree API ...")
        manifest = list_files("images")
        for extra in EXTRA:
            try:
                local = list_files(extra)
                manifest.update(local)
            except Exception as exc:  # noqa: BLE001
                print(f"  warn {extra}: {exc}")
        with open(manifest_path, "w", encoding="utf-8") as fh:
            json.dump(manifest, fh)
        print(f"manifest: {len(manifest)} files, "
              f"{sum(manifest.values())/2**30:.2f} GiB")

    expected_total = sum(manifest.values())
    if args.list_only:
        for k, v in list(manifest.items())[:5]:
            print(f"  {v:>10}  {k}")
        return 0

    def need(path: str, size: int) -> bool:
        dest = os.path.join(root, *path.split("/"))
        return not (os.path.exists(dest) and os.path.getsize(dest) == size)

    pending = [(p, s) for p, s in manifest.items() if need(p, s)]
    have_bytes = expected_total - sum(s for _, s in pending)
    print(f"already complete: {len(manifest)-len(pending)}/{len(manifest)} files "
          f"({have_bytes/2**30:.2f} GiB)")
    print(f"to download: {len(pending)} files "
          f"({sum(s for _, s in pending)/2**30:.2f} GiB) with {args.workers} workers")

    if not pending:
        print("nothing to do")
        return 0

    t0 = time.time()
    ok_count = 0
    failed: list[tuple[str, int, str]] = []

    def work(item: tuple[str, int]) -> tuple[str, int, bool, str]:
        path, size = item
        dest = os.path.join(root, *path.split("/"))
        resume = os.path.exists(dest) and 0 < os.path.getsize(dest) < size
        ok, msg = fetch(BASE + path, dest, resume)
        if ok and os.path.getsize(dest) != size:
            ok, msg = False, f"size {os.path.getsize(dest)} != {size}"
        return path, size, ok, msg

    for round_no in (1, 2, 3):
        todo = pending if round_no == 1 else [(p, s) for p, s, _ in failed]
        if not todo:
            break
        failed = []
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futs = {pool.submit(work, it): it for it in todo}
            for i, fut in enumerate(as_completed(futs), 1):
                path, size, ok, msg = fut.result()
                if ok:
                    ok_count += 1
                else:
                    failed.append((path, size, msg))
                if i % 50 == 0 or i == len(todo):
                    el = time.time() - t0
                    mb = ok_count * (expected_total / len(manifest)) / 2**20
                    print(f"  {i}/{len(todo)}  {mb/el:.2f} MB/s avg  "
                          f"elapsed {el/60:.1f} min  failed={len(failed)}", flush=True)
        if failed:
            print(f"round {round_no}: {len(failed)} failures, retrying ...")
            for p, _, m in failed[:5]:
                print(f"    FAIL {p}: {m}")

    remaining = [(p, s) for p, s in manifest.items() if need(p, s)]
    if remaining:
        print(f"INCOMPLETE: {len(remaining)} files still missing")
        for p, s in remaining[:10]:
            print(f"   {p}")
        return 1

    total = sum(os.path.getsize(os.path.join(root, *p.split("/"))) for p in manifest)
    print(f"all {len(manifest)} files complete, {total/2**30:.2f} GiB, "
          f"{(time.time()-t0)/60:.1f} min this run")
    return 0


if __name__ == "__main__":
    sys.exit(main())
