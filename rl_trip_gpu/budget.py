"""Origin-aware round-trip estimates and explicit group expense inputs."""
from api import geocode,distance
from demo_data import demo

def resolve_origin(name,lat=None,lon=None):
    if lat is not None and lon is not None:
        lat,lon=float(lat),float(lon)
        if not -90<=lat<=90 or not -180<=lon<=180:raise ValueError('Invalid GPS coordinates.')
        return {'name':'Current GPS location','lat':lat,'lon':lon}
    try:loc,_=demo(name);return loc
    except ValueError:return geocode(name)

def estimate_return_travel(origin,destination,mode,people,quote=0):
    km=distance(origin,destination)
    if quote>0:return {'per_person':float(quote),'group_total':quote*people,'distance_km':round(km,1),'source':'User-supplied return travel quote','travel_hours_one_way':None}
    # Illustrative domestic tariffs, not train/flight availability or booking prices.
    if mode=='flight':per_person=max(5000,km*8);hours=km/650+3
    elif mode=='car':per_person=(km*1.4*2*12+400)/people;hours=km*1.4/55
    elif mode=='bus':per_person=max(300,km*1.4*2*1.4);hours=km*1.4/45
    elif mode=='train':per_person=max(200,km*1.3*2*.85);hours=km*1.3/55
    else:raise ValueError('Invalid intercity transport mode.')
    if km<5:per_person=0;hours=0
    return {'per_person':round(per_person,2),'group_total':round(per_person*people,2),'distance_km':round(km,1),'source':'Illustrative origin-distance estimate; replace with a verified quote','travel_hours_one_way':round(hours,1)}
