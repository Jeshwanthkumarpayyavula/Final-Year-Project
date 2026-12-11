"""Named leisure venues. Coordinates are planning pins, not entrance locations."""
from api import place_name_key

PARKS = 'https://www.wonderla.com/'
PHOENIX = 'https://careers.thephoenixmills.com/knowOurStory'
# city: (state, latitude of city base, longitude of city base, venues)
CATALOG = {
    'Chennai': ('Tamil Nadu', 13.0827, 80.2707, [
        ('Wonderla Chennai', 12.725, 80.168, 300, 'Amusement park', PARKS),
        ('Phoenix Marketcity Chennai', 12.991, 80.218, 120, 'Shopping mall', PHOENIX),
    ]),
    'Bengaluru': ('Karnataka', 12.9716, 77.5946, [
        ('Wonderla Bengaluru', 12.835, 77.401, 300, 'Amusement park', PARKS),
        ('Phoenix Marketcity Bengaluru', 12.995, 77.696, 120, 'Shopping mall', PHOENIX),
    ]),
    'Kochi': ('Kerala', 9.993, 76.282, [
        ('Wonderla Kochi', 10.027, 76.390, 300, 'Amusement park', PARKS),
        ('LuLu Mall Kochi', 10.027, 76.308, 120, 'Shopping mall', 'https://www.lulumall.in/'),
    ]),
    'Hyderabad': ('Telangana', 17.385, 78.487, [
        ('Wonderla Hyderabad', 17.215, 78.530, 300, 'Amusement park', PARKS),
        ('Ramoji Film City', 17.255, 78.681, 300, 'Theme park', 'https://www.ramojifilmcity.com/about-us'),
        ('Nexus Hyderabad Mall', 17.484, 78.389, 120, 'Shopping mall', 'https://hyderabad.nexusmalls.com/'),
    ]),
    'Bhubaneswar': ('Odisha', 20.296, 85.824, [
        ('Wonderla Bhubaneswar', 20.173, 85.688, 300, 'Amusement park', PARKS),
    ]),
    'Delhi': ('Delhi', 28.614, 77.209, [
        ('Nexus Select Citywalk', 28.529, 77.219, 120, 'Shopping mall', 'https://www.nexusselecttrust.com/nexus-city-walk'),
    ]),
    'Noida': ('Uttar Pradesh', 28.570, 77.322, [
        ('DLF Mall of India', 28.567, 77.321, 120, 'Shopping mall', 'https://www.dlfmallofindia.com/'),
    ]),
    'Khopoli': ('Maharashtra', 18.785, 73.346, [
        ('Imagicaa Theme Park', 18.762, 73.282, 300, 'Amusement park', 'https://www.imagicaaworld.com/about-imagicaa/'),
    ]),
    'Mumbai': ('Maharashtra', 19.076, 72.878, [
        ('Phoenix Marketcity Mumbai', 19.087, 72.888, 120, 'Shopping mall', PHOENIX),
    ]),
    'Pune': ('Maharashtra', 18.520, 73.857, [
        ('Phoenix Marketcity Pune', 18.562, 73.916, 120, 'Shopping mall', PHOENIX),
    ]),
}
ALIASES = {'bangalore': 'Bengaluru', 'cochin': 'Kochi', 'fort kochi': 'Kochi', 'new delhi': 'Delhi'}


def leisure_catalog(city):
    key = city.split(',')[0].strip().casefold()
    city = ALIASES.get(key) or next((name for name in CATALOG if name.casefold() == key), None)
    if city is None:
        return None
    state, lat, lon, rows = CATALOG[city]
    return {'name': city, 'lat': lat, 'lon': lon, 'state': state}, [
        dict(id='leisure:'+place_name_key(name).replace(' ', '-'), name=name, area=city,
             lat=latitude, lon=longitude, duration=minutes, category='culture',
             venue_kind=kind, fee=0, admission_known=False, source=source)
        for name, latitude, longitude, minutes, kind, source in rows
    ]
