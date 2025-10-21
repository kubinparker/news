#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Clone (collect) article titles from VnExpress world news section.

URL base: https://vnexpress.net/the-gioi

Features:
  - Fetch main page and optional paginated pages (?page=N)
  - Extract unique titles
  - Print to stdout numbered list
  - Optional --save titles to a TXT file

Requirements: requests, beautifulsoup4

Usage examples:
  python clone_articles.py              # first page only
  python clone_articles.py --pages 3    # pages 1..3
  python clone_articles.py --pages 5 --save titles_world.txt

Note: This is a light scraper; avoid excessive pages to respect site load.
"""
from __future__ import annotations
import argparse
import sys
import time
from typing import List, Set, Tuple, Optional
import random

import requests
from bs4 import BeautifulSoup

BASE_URL = "https://vnexpress.net/the-gioi"
USER_AGENTS = [
    # Desktop Chrome
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    # Firefox
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:118.0) Gecko/20100101 Firefox/118.0",
    # Mobile Safari
    "Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1"
]

BASE_HEADERS_COMMON = {
    "Accept-Language": "vi,vi-VN;q=0.9,en;q=0.8",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Referer": "https://vnexpress.net/",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
}


def make_headers() -> dict:
    ua = random.choice(USER_AGENTS)
    h = dict(BASE_HEADERS_COMMON)
    h["User-Agent"] = ua
    return h

def fetch_page(session: requests.Session, page: int, debug: bool=False) -> str:
    url = BASE_URL if page == 1 else f"{BASE_URL}-p{page}"  # vnexpress pagination pattern often uses -pN
    headers = make_headers()
    resp = session.get(url, headers=headers, timeout=10)
    if resp.status_code != 200:
        alt = f"{BASE_URL}?page={page}"
        headers_alt = make_headers()
        resp2 = session.get(alt, headers=headers_alt, timeout=10)
        if resp2.status_code == 200:
            if debug:
                print(f"[DEBUG] Fallback alt pagination used: {alt} status={resp.status_code}")
            return resp2.text
        raise RuntimeError(f"Failed to fetch page {page}: {resp.status_code}")
    return resp.text


def parse_titles_and_urls(html: str) -> List[Tuple[str, str]]:
    soup = BeautifulSoup(html, 'html.parser')
    items: List[Tuple[str, str]] = []
    for h in soup.find_all(['h2', 'h3']):
        a = h.find('a')
        if not a or not a.get('href'):
            continue
        text = a.get_text(strip=True)
        if not text or len(text) < 5:
            continue
        url = a['href']
        # Normalize URL (some may be relative)
        if url.startswith('/'):
            url = 'https://vnexpress.net' + url
        items.append((text, url))
    return items


def fetch_article_body(session: requests.Session, url: str, debug: bool=False, use_cloudscraper: bool=False) -> Optional[str]:
    try:
        headers = make_headers()
        r = session.get(url, headers=headers, timeout=12)
        if r.status_code == 406 and use_cloudscraper:
            try:
                import cloudscraper
                scraper = cloudscraper.create_scraper()
                r = scraper.get(url, timeout=12)
                if debug:
                    print(f"[DEBUG] cloudscraper retry status={r.status_code}")
            except Exception as e:
                if debug:
                    print(f"[DEBUG] cloudscraper error: {e}")
        if r.status_code != 200:
            if debug:
                print(f"[DEBUG] Article status={r.status_code} URL={url}")
            return None
        soup = BeautifulSoup(r.text, 'html.parser')
        # Preferred direct selector: <article class="fck_detail"> ... paragraphs
        paragraphs = []
        art_detail = soup.find('article', class_='fck_detail')
        if art_detail:
            for p in art_detail.find_all('p'):
                # Skip right-aligned signature or credit paragraphs
                cls = p.get('class') or []
                style = (p.get('style') or '').lower()
                if 'normal' in cls and 'text-align:right' in style:
                    continue
                txt = p.get_text(strip=True)
                if txt:
                    paragraphs.append(txt)
        if debug:
            print(f"[DEBUG] Desktop paragraphs: {len(paragraphs)} | URL: {url}")
        # Mobile fallback only if empty
        if not paragraphs:
            headers_m = make_headers()
            r_m = session.get(url, headers=headers_m, timeout=10)
            if r_m.status_code == 200:
                soup_m = BeautifulSoup(r_m.text, 'html.parser')
                art_m = soup_m.find('article', class_='fck_detail')
                if art_m:
                    for p in art_m.find_all('p'):
                        cls = p.get('class') or []
                        style = (p.get('style') or '').lower()
                        if 'normal' in cls and 'text-align:right' in style:
                            continue
                        txt = p.get_text(strip=True)
                        if txt:
                            paragraphs.append(txt)
                if debug:
                    print(f"[DEBUG] Mobile paragraphs: {len(paragraphs)} | URL: {url}")
        # Fallback older logic if empty
        if not paragraphs:
            alt_blocks = []
            for cls in ['content-detail', 'article-content', 'main_content_detail']:
                alt_blocks.extend(soup.find_all('div', class_=lambda c: c and cls in c))
            for block in alt_blocks:
                for p in block.find_all('p'):
                    cls = p.get('class') or []
                    style = (p.get('style') or '').lower()
                    if 'normal' in cls and 'text-align:right' in style:
                        continue
                    txt = p.get_text(strip=True)
                    if txt:
                        paragraphs.append(txt)
        if not paragraphs:
            for p in soup.find_all('p'):
                cls = p.get('class') or []
                style = (p.get('style') or '').lower()
                if 'normal' in cls and 'text-align:right' in style:
                    continue
                txt = p.get_text(strip=True)
                if txt:
                    paragraphs.append(txt)
        text = '\n'.join(paragraphs).strip()
        if not text:
            return None
        return text
    except Exception:
        if debug:
            print(f"[DEBUG] Exception fetching body: {e}")
        return None

def sanitize_filename(title: str) -> str:
    import re
    base = title.lower()
    base = re.sub(r'[^a-z0-9\s_-]', '', base)
    base = re.sub(r'\s+', '_', base)
    return base[:60]  # limit length


def collect_titles(pages: int, delay: float, limit: int, fetch_bodies: bool, save_dir: Optional[str], debug: bool=False, use_cloudscraper: bool=False) -> List[str]:
    seen: Set[str] = set()
    collected: List[str] = []
    session = requests.Session()
    # Warm up session (homepage) to get cookies
    try:
        session.get('https://vnexpress.net/', headers=make_headers(), timeout=10)
    except Exception as e:
        if debug:
            print(f"[DEBUG] Warm-up failed: {e}")
    for p in range(1, pages + 1):
        try:
            html = fetch_page(session, p, debug=debug)
        except Exception as e:
            print(f"[WARN] Skip page {p}: {e}")
            continue
        items = parse_titles_and_urls(html)
        new_items = [(t, u) for (t, u) in items if t not in seen]
        for title, url in new_items:
            seen.add(title)
            collected.append(title)
            if fetch_bodies and save_dir:
                body = fetch_article_body(session, url, debug=debug, use_cloudscraper=use_cloudscraper)
                if body:
                    import os
                    os.makedirs(save_dir, exist_ok=True)
                    fname = sanitize_filename(title) + '.txt'
                    fpath = os.path.join(save_dir, fname)
                    with open(fpath, 'w', encoding='utf-8') as f:
                        f.write(title + '\n\n' + body)
                    print(f"   [BODY] Saved {fpath} ({len(body)} chars)")
                else:
                    print(f"   [BODY] Failed fetch body: {url}")
            if 0 < limit <= len(collected):
                break
        print(f"[INFO] Page {p}: {len(new_items)} new / {len(items)} raw")
        if 0 < limit <= len(collected):
            break
        time.sleep(delay)
    return collected


def save_titles(path: str, titles: List[str]):
    with open(path, 'w', encoding='utf-8') as f:
        for i, t in enumerate(titles, 1):
            f.write(f"{i}. {t}\n")
    print(f"[SAVE] {path} ({len(titles)} titles)")


def main():
    parser = argparse.ArgumentParser(description='Clone article titles from VnExpress the-gioi')
    parser.add_argument('--pages', type=int, default=1, help='Number of pages to fetch (starting from 1)')
    parser.add_argument('--delay', type=float, default=0.8, help='Delay seconds between requests')
    parser.add_argument('--save', type=str, help='Optional output file path to save titles')
    parser.add_argument('--limit', type=int, default=10, help='Maximum number of titles to collect (default 10)')
    parser.add_argument('--fetch-bodies', action='store_true', help='Fetch article bodies and save to vi_articles directory')
    parser.add_argument('--debug', action='store_true', help='Enable debug output for body fetching')
    parser.add_argument('--cloudscraper', action='store_true', help='Use cloudscraper fallback when 406 encountered (requires cloudscraper lib).')
    args = parser.parse_args()

    pages = max(1, args.pages)
    titles = collect_titles(pages, args.delay, args.limit, args.fetch_bodies, 'vi_articles' if args.fetch_bodies else None, debug=args.debug, use_cloudscraper=args.cloudscraper)
    if not titles:
        print('[INFO] No titles found.')
        return
    print('\n=== Collected Titles ===')
    for i, t in enumerate(titles, 1):
        print(f"{i}. {t}")
    print(f"\nTotal: {len(titles)} unique titles (limit={args.limit}) from up to {pages} page(s).")
    if args.fetch_bodies:
        print(f"Bodies saved (when available) under vi_articles/")
    if args.save:
        save_titles(args.save, titles)


if __name__ == '__main__':
    main()
