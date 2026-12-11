"""Illustrative attraction costs, NOT live ticket quotations. INR per person."""
CITIES = {
'Chennai': (13.0827,80.2707,[('Marina Beach','nature',13.0500,80.2824,0,90),('Kapaleeshwarar Temple','culture',13.0338,80.2699,0,60),('Government Museum','museum',13.0710,80.2565,100,90),('Fort St George','heritage',13.0796,80.2875,100,60),('Elliot’s Beach','nature',13.0002,80.2668,0,90),('Guindy National Park','nature',13.0067,80.2206,100,120)]),
'Jaipur': (26.9124,75.7873,[('Amber Fort','heritage',26.9858,75.8513,250,120),('Hawa Mahal','heritage',26.9239,75.8267,100,60),('City Palace','heritage',26.9258,75.8237,300,120),('Jantar Mantar','museum',26.9248,75.8246,100,90),('Jal Mahal viewpoint','nature',26.9535,75.8462,0,45),('Albert Hall Museum','museum',26.9117,75.8195,150,90)]),
'Delhi': (28.6139,77.2090,[('Red Fort','heritage',28.6562,77.2410,100,120),('India Gate','heritage',28.6129,77.2295,0,60),('Qutub Minar','heritage',28.5244,77.1855,100,90),('Humayun’s Tomb','heritage',28.5933,77.2507,100,90),('Lodhi Garden','nature',28.5930,77.2197,0,90),('National Museum','museum',28.6119,77.2195,100,120)]),
'Agra': (27.1767,78.0081,[('Taj Mahal','heritage',27.1751,78.0421,300,150),('Agra Fort','heritage',27.1795,78.0211,100,120),('Mehtab Bagh','nature',27.1799,78.0418,100,60),('Itimad ud Daulah','heritage',27.1927,78.0317,100,90)]),
'Hyderabad': (17.3850,78.4867,[('Charminar','heritage',17.3616,78.4747,100,60),('Golconda Fort','heritage',17.3833,78.4011,150,120),('Salar Jung Museum','museum',17.3713,78.4804,150,120),('Hussain Sagar','nature',17.4239,78.4738,0,90)]),
'Mysuru': (12.2958,76.6394,[('Mysore Palace','heritage',12.3052,76.6552,150,120),('Chamundi Hill','culture',12.2725,76.6701,0,90),('St Philomena’s Cathedral','culture',12.3210,76.6583,0,60),('Karanji Lake','nature',12.3022,76.6748,100,90)])}

def demo(city):
    key=next((k for k in CITIES if k.casefold()==city.strip().casefold()),None)
    if not key: raise ValueError('Offline demo supports: '+', '.join(CITIES)+'. Use live mode for other locations.')
    lat,lon,rows=CITIES[key]
    return {'name':key,'lat':lat,'lon':lon}, [dict(id=f'demo:{key}:{i}',name=n,category=c,lat=la,lon=lo,fee=f,duration=m,source='Illustrative offline dataset',opening_hours='Unknown; verify before travel') for i,(n,c,la,lo,f,m) in enumerate(rows)]
