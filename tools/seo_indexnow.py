#!/usr/bin/env python3
"""Validate public indexable pages and submit changed URLs through IndexNow.
No search-account credentials are stored. The public key proves domain control.
"""
import argparse
import hashlib
import json
import os
import re
import sys
import urllib.request
import urllib.robotparser
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

SITES = json.loads("{\"shunyata-club.ru\":{\"key\":\"a1b63ef2929241725dc1156d5c51d860\",\"trip\":null},\"tibet2027.ru\":{\"key\":\"606ca0eb04095de3baa6c46255539f8b\",\"trip\":\"tibet\"},\"kanchenjunga.ru\":{\"key\":\"e3562935aee44ebc64708a1e28752934\",\"trip\":\"kanchenjunga\"},\"cambodiamoto.ru\":{\"key\":\"3c0c4cf0527f61a0e6e29b23dad11e90\",\"trip\":\"cambodia\"},\"shangrila-trip.ru\":{\"key\":\"54421b5f98a47e028befe4d2489288da\",\"trip\":\"china\"}}")
MAX_BYTES = 3 * 1024 * 1024

def get(url, host):
    parsed = urlsplit(url)
    if parsed.scheme != 'https' or parsed.netloc != host:
        raise ValueError(f'Unexpected URL: {url}')
    req = urllib.request.Request(url, headers={'User-Agent': 'Shunyata-SEO-Monitor/1.0'})
    with urllib.request.urlopen(req, timeout=35) as resp:
        final = urlsplit(resp.url)
        if final.scheme != 'https' or final.netloc != host:
            raise ValueError(f'Unexpected redirect: {url} -> {resp.url}')
        data = resp.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError(f'Response too large: {url}')
        return data, resp.headers, resp.url

class Head(HTMLParser):
    def __init__(self):
        super().__init__()
        self.robots = []
        self.canonical = None
        self.title = False
        self.description = False
        self.og = False
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        name = (a.get('name') or '').lower()
        if tag == 'meta' and name in ('robots', 'bingbot', 'googlebot'):
            self.robots.append(a.get('content') or '')
        if tag == 'meta' and name == 'description':
            self.description = bool((a.get('content') or '').strip())
        if tag == 'meta' and a.get('property') == 'og:title':
            self.og = bool((a.get('content') or '').strip())
        if tag == 'title':
            self.title = True
        if tag == 'link' and 'canonical' in (a.get('rel') or '').lower().split():
            self.canonical = a.get('href')

def sitemap_urls(url, host, seen):
    if url in seen:
        return []
    if len(seen) >= 10:
        raise ValueError('Too many sitemap files')
    seen.add(url)
    data, _, _ = get(url, host)
    root = ET.fromstring(data)
    name = root.tag.rsplit('}', 1)[-1]
    locs = [el.text.strip() for el in root.findall('.//{*}loc') if el.text]
    if name == 'sitemapindex':
        return [p for loc in locs for p in sitemap_urls(loc, host, seen)]
    if name != 'urlset':
        raise ValueError(f'Not a sitemap: {url}')
    return locs

def probe(host, output):
    cfg = SITES[host]
    base = 'https://' + host
    key = cfg['key']
    keydata, _, _ = get(f'{base}/{key}.txt', host)
    if keydata.decode('utf-8').strip() != key:
        raise ValueError('IndexNow key file is incorrect')
    robots, _, _ = get(base + '/robots.txt', host)
    robots_text = robots.decode('utf-8')
    parser = urllib.robotparser.RobotFileParser()
    parser.parse(robots_text.splitlines())
    maps = re.findall(r'^\s*Sitemap:\s*(\S+)', robots_text, re.M | re.I)
    if not maps:
        raise ValueError('No sitemap declared in robots.txt')
    seen = set()
    urls = sorted(set(p for m in maps for p in sitemap_urls(m, host, seen)))
    if not urls or len(urls) > 100:
        raise ValueError('Unexpected number of sitemap URLs')
    digest = hashlib.sha256()
    digest.update(key.encode())
    for url in urls:
        if not all(parser.can_fetch(agent, url) for agent in ('Bingbot', 'Googlebot')):
            raise ValueError(f'Blocked by robots.txt: {url}')
        data, headers, final = get(url, host)
        head = Head()
        head.feed(data.decode('utf-8', errors='replace'))
        directives = ','.join(head.robots + headers.get_all('X-Robots-Tag', []))
        if re.search(r'\b(?:noindex|none)\b', directives, re.I):
            raise ValueError(f'Noindex found in sitemap: {url}')
        if not head.canonical or head.canonical.rstrip('/') != url.rstrip('/'):
            raise ValueError(f'Canonical mismatch: {url} -> {head.canonical}')
        if not (head.title and head.description and head.og):
            raise ValueError(f'Missing title, description or OG title: {url}')
        digest.update(url.encode())
        digest.update(data)
        print(f'OK {url}')
    # Price and availability are also loaded from the central catalogue at runtime.
    catalog, _, _ = get('https://shunyata-club.ru/trips.json', 'shunyata-club.ru')
    data = json.loads(catalog)
    affected = {'cambodia': ['cambodia', 'kohrong'], 'tibet': ['tibet'],
                'kanchenjunga': ['kanchenjunga'], 'china': ['china']}
    relevant = data if not cfg['trip'] else {
        k: data['tours'][k] for k in affected[cfg['trip']]
    }
    digest.update(json.dumps(relevant, sort_keys=True, ensure_ascii=False).encode())
    fingerprint = digest.hexdigest()
    Path(output).write_text(json.dumps({'host': host, 'key': key,
        'keyLocation': f'{base}/{key}.txt', 'urlList': urls}), encoding='utf-8')
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as f:
            f.write(f'fingerprint={fingerprint}\n')
    print(f'{host}: {len(urls)} indexable sitemap URL(s), fingerprint {fingerprint}')

def submit(file):
    data = Path(file).read_bytes()
    req = urllib.request.Request('https://api.indexnow.org/indexnow',
        data=data, headers={'Content-Type': 'application/json; charset=utf-8',
        'User-Agent': 'Shunyata-SEO-Monitor/1.0'}, method='POST')
    with urllib.request.urlopen(req, timeout=45) as resp:
        if resp.status not in (200, 202):
            raise ValueError(f'IndexNow rejected submission: {resp.status}')
        print(f'IndexNow HTTP {resp.status}: accepted (not a guarantee of indexing)')

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='command', required=True)
    p = sub.add_parser('probe')
    p.add_argument('host', choices=SITES)
    p.add_argument('--output', required=True)
    s = sub.add_parser('submit')
    s.add_argument('file')
    args = ap.parse_args()
    if args.command == 'probe':
        probe(args.host, args.output)
    else:
        submit(args.file)

if __name__ == '__main__':
    main()
