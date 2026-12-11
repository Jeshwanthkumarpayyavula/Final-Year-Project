"""Resolve destination and landmark photos with Commons credits and licences."""
from functools import lru_cache
from html import unescape
from urllib.parse import urlsplit
import re
import time

import requests

from api import distance, place_name_key


LANDMARKS = {
    'agra': 'Taj Mahal', 'chennai': 'Marina Beach', 'delhi': 'India Gate',
    'new delhi': 'India Gate', 'hyderabad': 'Charminar', 'jaipur': 'Hawa Mahal',
    'mysuru': 'Mysore Palace', 'mysore': 'Mysore Palace', 'munnar': 'KDHP Tea Museum',
    'ooty': 'Ooty Lake', 'udhagamandalam': 'Ooty Lake',
    'coonoor': 'Nilgiri Mountain Railway', 'tirupati': 'Venkateswara Temple, Tirumala',
    'tirumala': 'Venkateswara Temple, Tirumala', 'wayanad': 'Edakkal Caves',
    'alappuzha': 'Alappuzha Beach', 'alleppey': 'Alappuzha Beach', 'fort kochi': 'Fort Kochi',
    'kochi': 'Chinese fishing nets', 'cochin': 'Chinese fishing nets',
    'thekkady': 'Periyar National Park', 'varkala': 'Varkala Beach', 'kumarakom': 'Kumarakom Bird Sanctuary',
    'kovalam': 'Kovalam', 'vagamon': 'Vagamon', 'athirappilly waterfalls': 'Athirappilly Falls',
    'bekal': 'Bekal Fort', 'bekal fort': 'Bekal Fort', 'ponmudi': 'Ponmudi',
    'thiruvananthapuram': 'Padmanabhaswamy Temple', 'trivandrum': 'Padmanabhaswamy Temple',
    'bengaluru': 'Vidhana Soudha', 'bangalore': 'Vidhana Soudha', 'mumbai': 'Gateway of India',
    'pune': 'Shaniwar Wada', 'kolkata': 'Victoria Memorial, Kolkata', 'amritsar': 'Golden Temple',
    'mahabalipuram': 'Shore Temple', 'mamallapuram': 'Shore Temple',
    'madurai': 'Meenakshi Temple', 'thanjavur': 'Brihadisvara Temple',
    'rameswaram': 'Ramanathaswamy Temple', 'hampi': 'Virupaksha Temple, Hampi',
}

PINNED = {
    'Mysore Palace': dict(
        title='Mysore Palace', credit='Rohanbharadwaj', license='CC BY-SA 4.0',
        license_url='https://creativecommons.org/licenses/by-sa/4.0/',
        image='https://upload.wikimedia.org/wikipedia/commons/d/df/Mysore_Palace_Front_View_Morning.jpg',
        source='https://commons.wikimedia.org/wiki/File:Mysore_Palace_Front_View_Morning.jpg',
    ),
}


def _wiki_pages(host, **params):
    response = requests.get(
        f'https://{host}/w/api.php', timeout=(2.5, 4),
        headers={'User-Agent': 'FieldtripPlanner/1.0 (local educational itinerary planner)'},
        params={'action': 'query', 'format': 'json', 'formatversion': 2, **params},
    )
    response.raise_for_status()
    document = response.json()
    if 'error' in document:
        raise ValueError('Wikimedia lookup failed')
    return document.get('query', {})


def _is_https(url, *hosts):
    parsed = urlsplit(url)
    return parsed.scheme == 'https' and parsed.hostname in hosts


@lru_cache(maxsize=256)
def _lookup(preferred, city, latitude, longitude, stops, cache_period):
    # Exact-title lookups and geographic checks avoid similarly named places in other cities.
    titles = list(dict.fromkeys(title for title in [preferred, *(name for name, *_ in stops), city] if title))
    articles = _wiki_pages('en.wikipedia.org', titles='|'.join(titles), redirects=1,
                          prop='pageimages|coordinates|pageprops', piprop='name|thumbnail',
                          pilicense='free', pithumbsize=960, colimit='max')
    aliases = {row['from']: row['to'] for section in ('normalized', 'redirects')
               for row in articles.get(section, [])}
    pages = {page['title']: page for page in articles.get('pages', []) if page.get('pageimage')
             and 'disambiguation' not in page.get('pageprops', {})}
    locations = {name: {'lat': lat, 'lon': lon} for name, lat, lon in stops}
    featured = []
    for title in titles:
        resolved_title = aliases.get(title, title)
        page = pages.get(aliases.get(resolved_title, resolved_title))
        if not page:
            continue
        if title != preferred:
            point = locations.get(title, {'lat': latitude, 'lon': longitude})
            if not any(distance(point, coord) <= (12 if title in locations else 35)
                       for coord in page.get('coordinates', []) if 'lat' in coord and 'lon' in coord):
                continue
        if page not in featured:
            featured.append(page)
        if len(featured) == 4:
            break

    if not featured:
        return []
    files = _wiki_pages('commons.wikimedia.org',
                        titles='|'.join('File:' + page['pageimage'] for page in featured),
                        prop='imageinfo', iiprop='url|mime|size|extmetadata',
                        iiextmetadatafilter='Artist|LicenseShortName|LicenseUrl')
    metadata_by_name = {row['title'].removeprefix('File:').replace(' ', '_'): row['imageinfo'][0]
                        for row in files.get('pages', []) if row.get('imageinfo')}

    photos = []
    for page in featured:
        info = metadata_by_name.get(page['pageimage'].replace(' ', '_'), {})
        if info.get('mime') not in ('image/jpeg', 'image/png', 'image/webp'):
            continue
        metadata = info.get('extmetadata', {})
        license_name = metadata.get('LicenseShortName', {}).get('value', '')
        license_url = metadata.get('LicenseUrl', {}).get('value', '')
        source = info.get('descriptionurl', '')
        if not re.fullmatch(r'(?:CC (?:BY|BY-SA) \d\.\d|CC0|Public domain)', license_name, re.I):
            continue
        if not _is_https(source, 'commons.wikimedia.org'):
            continue
        original = info.get('url', '')
        image = page.get('thumbnail', {}).get('source', '').split('?')[0]
        if not _is_https(image, 'upload.wikimedia.org', 'thumb.wikimedia.org'):
            continue
        credit = unescape(re.sub('<[^>]*>', ' ', metadata.get('Artist', {}).get('value', '')))
        photo = dict(title=page['title'], image=image, source=source,
                     credit=' '.join(credit.split())[:200], license=license_name,
                     license_url=license_url if _is_https(license_url, 'creativecommons.org') else source)
        if info.get('size', 0) <= 6_000_000 and _is_https(original, 'upload.wikimedia.org'):
            photo['backup_image'] = original
        photos.append(photo)
    return photos


def destination_photos(destination, location, places):
    city = destination.split(',')[0].strip().split('|')[0][:100]
    preferred = LANDMARKS.get(place_name_key(city))
    if preferred in PINNED:
        return [PINNED[preferred]]
    stops = tuple((re.sub(r'\s*\([^()]*\)', '', place['name']).replace('|', ' ')[:140],
                   round(place['lat'], 4), round(place['lon'], 4)) for place in places[:12])
    try:
        return _lookup(preferred, city, round(location['lat'], 4), round(location['lon'], 4),
                       stops, int(time.time() // 3600))
    except (requests.RequestException, ValueError):
        return []
