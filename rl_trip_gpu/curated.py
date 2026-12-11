"""Curated named attractions; approximate coordinates and explicit price provenance."""
import json
from pathlib import Path
CATALOG=json.loads((Path(__file__).resolve().parent/'datasets/curated_attractions.json').read_text(encoding='utf-8'))
def key_for(name):
    name=name.strip().casefold().split(',')[0]
    aliases={'alleppey':'Alappuzha (Alleppey)','alappuzha':'Alappuzha (Alleppey)','thekkady':'Thekkady (Periyar)'}
    if name in aliases:return aliases[name]
    exact=next((k for k in CATALOG if k.casefold()==name),None)
    if exact:return exact
    return {'ooty':'Ooty','udhagamandalam':'Ooty','tirupati':'Tirupati','tpt':'Tirupati','kerala':'Kerala','coonoor':'Ooty','pykara':'Ooty','avalanche':'Ooty','mudumalai':'Ooty','tirumala':'Tirupati'}.get(name)
def candidates(name,area=None):
    key=key_for(name)
    if not key or key=='Kerala':return None
    default=name.strip().split(',')[0].title()
    area=area or (default if default in ['Coonoor','Pykara','Avalanche','Mudumalai','Tirumala'] else key)
    rows=[p for p in CATALOG[key]['places'] if p['area']==area]
    if not rows:raise ValueError('Choose an available attraction area.')
    places=[dict(p,id=f'curated:{key}:{CATALOG[key]["places"].index(p):02}',opening_hours='Verify opening hours, closures and reservations before travel') for p in rows]
    return CATALOG[key].get('base',{'name':area,'lat':rows[0]['lat'],'lon':rows[0]['lon']}),places
