"""User-supplied CSV catalogue. Prices are undated source values, not verified quotes."""
import csv,math,hashlib,io
from pathlib import Path
from functools import lru_cache
SOURCE=Path(__file__).resolve().parent/'datasets/india_places_source.csv'
def category(row):
    text=(row['Type']+' '+row['Significance']).lower()
    if any(x in text for x in ['museum','science','observatory']):return 'museum'
    if any(x in text for x in ['temple','religious','church','mosque']):return 'culture'
    if any(x in text for x in ['beach','lake','waterfall','park','zoo','hill','valley']):return 'nature'
    return 'heritage'
def records():
    result=[];seen=set()
    for row in csv.DictReader(io.StringIO(SOURCE.read_text(encoding='utf-8-sig'))):
        try:fee=float(row['Entrance Fee in INR']);duration=float(row['time needed to visit in hrs'])*60
        except (ValueError,TypeError):continue
        identity=(row['City'].strip().casefold(),row['Name'].strip().casefold())
        if identity in seen or not math.isfinite(fee) or fee<0 or not math.isfinite(duration) or duration<=0:continue
        seen.add(identity)
        result.append(dict(id='india:'+hashlib.sha256('|'.join(identity).encode()).hexdigest()[:12],name=row['Name'].strip(),city=row['City'].strip(),state=row['State'].strip(),category=category(row),fee=fee,duration=duration,weekly_off=row['Weekly Off'],source='User CSV: Top Indian Places to Visit; date and ticket eligibility unknown',price_status='Undated dataset price, not verified; assumed per-person admission',opening_hours='Verify hours and closures before travel'))
    return result
@lru_cache(maxsize=128)
def discover(city):
    from api import geocode,geocode_attraction
    target=city.split(',')[0].strip().casefold()
    matches=[r for r in records() if r['city'].casefold()==target][:16]
    if not matches:return None
    location=geocode(city);places=[]
    for row in matches:
        try:
            point=geocode_attraction(row['name'],row['city'],row['state'],location['lat'],location['lon'])
            if point:places.append(dict(row,**point))
        except Exception:continue
    return (location,places) if places else None
