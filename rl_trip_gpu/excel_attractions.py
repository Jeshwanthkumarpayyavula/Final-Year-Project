"""Search the imported workbook without network calls; resolve selected sights for routing."""
import json,re,hashlib
from pathlib import Path
DATA=json.loads((Path(__file__).resolve().parent/'datasets/excel_attractions.json').read_text(encoding='utf-8'))
def norm(s):return ' '.join(s.casefold().split())
GENERIC_STOPS = {
    'city shopping', 'shopping', 'local shopping', 'street shopping', 'zoo park',
    'park', 'city tour', 'sightseeing', 'local sightseeing', 'walking tour',
    'shopping in the city', 'lunch', 'dinner', 'breakfast',
}
SUBREGIONS = {'tirupati': {'chittoor', 'nellore', 'kanipakam', 'nagalapuram'}}


def is_scheduled_place(name, destination=''):
    """Filter entries that describe an activity, event or other destination."""
    target = norm(destination.split(',')[0])
    label = norm(re.sub(r'\([^()]*\)', '', name)).strip(' .-')
    return bool(label and label != target and label not in GENERIC_STOPS
                and label not in SUBREGIONS.get(target, set())
                and not re.search(r'\b(festival|teppotsavam)\b', label))


def with_leisure(destination):
    from api import place_name_key
    from leisure import leisure_catalog
    match = leisure_catalog(destination['name'])
    if not match:
        return destination
    venues = [v['name'] for v in match[1]]
    keys = {place_name_key(name) for name in venues}
    return {**destination, 'attractions': venues + [
        name for name in destination['attractions'] if place_name_key(name) not in keys
    ]}


def search(query):
    query=norm(query)
    if not query:return {'kind':'none','suggestions':[]}
    hits=[r for r in DATA['search'] if norm(r['query'])==query]
    if hits:
        row=hits[-1]
        if row['kind']=='Destination':
            choices=[d for d in DATA['destinations'] if norm(d['name'])==norm(row['name'].split('|')[0])]
            if not choices:choices=[d for d in DATA['destinations'] if any(norm(a)==query for a in [d['name']]+d['aliases'].split(';'))]
            if len(choices)==1:return dict(kind='destination',**with_leisure(choices[0]))
            if len(choices)>1:return {'kind':'ambiguous','suggestions':[d['name']+', '+d['state'] for d in choices]}
        else:return {'kind':'state','name':row['name'],'destinations':row['results']}
    for d in DATA['destinations']:
        if query==norm(d['name']+', '+d['state']):return dict(kind='destination',**with_leisure(d))
    from leisure import leisure_catalog
    match = leisure_catalog(query)
    if match:
        location, venues = match
        return dict(kind='destination',name=location['name'],state=location['state'],
                    attractions=[v['name'] for v in venues])
    return {'kind':'none','suggestions':list(dict.fromkeys(r['query'] for r in DATA['search'] if query in norm(r['query'])))[:20]}
def resolve(match,selected,*,allow_live=True):
    from api import geocode, geocode_attraction, place_name_key
    from curated import candidates
    from india_dataset import records
    from leisure import leisure_catalog
    if not isinstance(selected,list) or not selected or len(selected)>16 or any(n not in match['attractions'] for n in selected):
        raise ValueError('Select between 1 and 16 attractions from the destination list.')
    selected = list(dict.fromkeys(selected))
    known = candidates(match['name'])
    leisure = leisure_catalog(match['name'])
    if not known and not leisure and not allow_live:
        raise ValueError('Offline only has no attraction locations for this destination. Switch to Automatic or choose a curated destination.')
    loc = known[0] if known else leisure[0] if leisure else geocode(match['name']+', '+match['state']+', India')
    existing = {place_name_key(p['name']): p for p in known[1]} if known else {}
    if leisure:
        existing.update({place_name_key(p['name']):p for p in leisure[1]})
    if match['name'] == 'Tirupati':
        _, tirumala = candidates('Tirumala')
        existing['sri venkateswara temple'] = tirumala[0]
        for alias, official in {
            'kapila teertham': 'kapila theertham',
            'regional science centre tirupati': 'regional science centre',
            'sri padmavathi ammavari temple': 'tiruchanoor padmavathi temple',
            'sri kalyana venkateswaraswami temple': 'srinivasa mangapuram',
        }.items():
            if official in existing:
                existing[alias] = existing[official]
    prices = {place_name_key(p['name']):p for p in records() if norm(p['city'])==norm(match['name'])}
    places, missing, used_pins = [], [], set()
    for name in selected:
        if not is_scheduled_place(name, match['name']):
            missing.append(name)
            continue
        key = place_name_key(name)
        place = existing.get(key)
        if not place:
            if not allow_live:
                missing.append(name)
                continue
            try:
                point = geocode_attraction(name, match['name'], match['state'], loc['lat'], loc['lon'])
            except Exception:
                point = None
            if not point:
                missing.append(name)
                continue
            old = prices.get(key, {})
            cat = old.get('category') or ('museum' if any(x in key for x in ['museum','science']) else 'culture' if any(x in key for x in ['temple','church','mosque']) else 'nature' if any(x in key for x in ['lake','falls','beach','park','peak','garden']) else 'heritage')
            place = dict(id='excel:'+hashlib.sha256((match['name']+name).encode()).hexdigest()[:12],
                         name=name, category=cat, fee=old.get('fee',0), duration=old.get('duration',90),
                         admission_known='fee' in old, source='India_Attractions.xlsx', **point)
        pin = (round(place['lat'], 5), round(place['lon'], 5))
        if pin in used_pins:
            missing.append(name)
            continue
        used_pins.add(pin)
        places.append(place)
    if not places:
        raise ValueError('No named attractions could be matched. Choose other sights or clear your selection to use suggested places.')
    return loc, places, missing
