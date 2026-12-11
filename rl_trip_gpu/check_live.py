"""Run: .\\.venv\\Scripts\\python.exe check_live.py "Mysuru, Karnataka, India"""
import sys
from pathlib import Path
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parent / '.env')
from api import geocode, attractions
from server import live_error
city=sys.argv[1] if len(sys.argv)>1 else 'Mysuru, Karnataka, India'
try:
    print('Step 1: resolving destination...', flush=True)
    location=geocode(city)
    print('Location found:', location['name'], flush=True)
    print('Step 2: discovering mapped attractions...', flush=True)
    places=attractions(location['lat'],location['lon'])
    print('Attractions returned:',len(places))
    for place in places[:16]: print('-',place['name'])
except Exception as exc:
    print(live_error(exc))
    sys.exit(1)
