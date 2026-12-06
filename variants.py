"""Playable alternatives explicitly associated with a single video."""
import re
import xml.etree.ElementTree as ET
from collections import Counter


def headers_for(fields):
    return {k.lower():v[:2048] for k,v in (fields or {}).items()
            if k.lower() in ('user-agent','referer') and isinstance(v,str)
            and not any(c in v for c in '\r\n\0')}


def choices(current, rows):
    from sources import http_url, SourceError
    unique = {}
    for uri, height, headers in rows:
        try:
            http_url(uri)
        except SourceError:
            continue
        if uri in unique or len(unique) >= 64:
            continue
        label = f'{height}p' if str(height).isdigit() and 0 < int(height) <= 16384 else ''
        unique[uri] = dict(uri=uri, label=label, headers=headers)
    if current not in unique or len(unique) < 2:
        return []
    totals = Counter(row['label'] for row in unique.values())
    seen = Counter()
    for i,row in enumerate(unique.values()):
        label = row['label']
        seen[label] += 1
        if not label or totals[label] > 1:
            row['label'] = (label+' · ' if label else '') + f'Fonte {seen[label]}'
        row['id'] = f'source-{i}'
    return list(unique.values())


def from_extractor(info):
    def rows():
        yield info['url'], info.get('height'), headers_for(info.get('http_headers'))
        for fmt in info.get('formats') or []:
            if (not isinstance(fmt,dict) or fmt.get('has_drm') or fmt.get('fragments')
                    or any(fmt.get(k) in (None,'none') for k in ('vcodec','acodec'))):
                continue
            yield fmt.get('url'), fmt.get('height'), headers_for(fmt.get('http_headers',info.get('http_headers')))
    return choices(info['url'],rows())


def from_dlna(current, metadata):
    if not metadata or len(metadata)>262144 or '<!' in metadata:
        return []
    try:
        root = ET.fromstring(metadata)
    except ET.ParseError:
        return []
    matching = []
    for item in root.findall('./{*}item'):
        rows = []
        for resource in item.findall('{*}res'):
            uri = (resource.text or '').strip()
            protocol = resource.get('protocolInfo','').lower()
            if protocol and ':video/' not in protocol and uri != current:
                continue
            size = re.fullmatch(r'\d{1,5}[xX](\d{1,5})',resource.get('resolution',''))
            rows.append((uri,size[1] if size else None,{}))
        if any(uri == current for uri,_,_ in rows):
            matching.append(rows)
    return choices(current,matching[0]) if len(matching)==1 else []
