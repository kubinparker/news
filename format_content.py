#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Format content in `vi_articles` by removing the last line of every .txt file.

Simplified: ALWAYS drop the final line, regardless of its content. (No backups.)

Usage:
    python format_content.py            # dry run summary (shows which line WOULD be removed)
    python format_content.py --apply    # perform removal

Options:
        --apply     In-place modification (default: dry-run)
        --verbose   Show per-file removed line preview

Output summary:
    Total files processed.
"""
from __future__ import annotations
import re
import argparse
from pathlib import Path

VI_DIR = Path('vi_articles')

def process_file(path: Path, apply: bool, verbose: bool) -> None:
    content = path.read_text(encoding='utf-8', errors='ignore')
    lines = content.splitlines()
    if not lines:
        if verbose:
            print(f"[EMPTY] {path.name}")
        return
    removed = lines[-1]
    if apply:
        # Remove last line
        lines = lines[:-1]
        new_content = '\n'.join(lines).rstrip() + '\n'
        path.write_text(new_content, encoding='utf-8')
        if verbose:
            print(f"[APPLY] {path.name} removed: {removed[:80]}")
    else:
        if verbose:
            print(f"[DRY]   {path.name} would remove: {removed[:80]}")


def main():
    parser = argparse.ArgumentParser(description='Remove last line from every vi_articles/*.txt')
    parser.add_argument('--apply', action='store_true', help='Apply changes (default dry-run)')
    parser.add_argument('--verbose', action='store_true', help='Verbose per-file output')
    args = parser.parse_args()

    if not VI_DIR.is_dir():
        print('[ERROR] vi_articles directory not found.')
        return
    files = sorted([p for p in VI_DIR.glob('*.txt')])
    if not files:
        print('[INFO] No .txt files in vi_articles.')
        return
    for f in files:
        process_file(f, args.apply, args.verbose)
    print(f"Processed: {len(files)} files | Apply={args.apply}")
    # No backups message (backups removed as per latest requirement)


if __name__ == '__main__':
    main()
