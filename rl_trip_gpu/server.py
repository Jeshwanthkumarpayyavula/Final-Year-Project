"""Run this file only: python server.py. Other .py files are imported modules."""
import os,json,uuid,threading,math
import requests
from dataclasses import replace
from pathlib import Path
from datetime import date,timedelta
from flask import Flask,request,jsonify,render_template,send_from_directory
from dotenv import load_dotenv
PROJECT_DIR=Path(__file__).resolve().parent
if __name__=='__main__':
    os.chdir(PROJECT_DIR)
load_dotenv(PROJECT_DIR / '.env')
from demo_data import demo, CITIES
from day_schedule import build_day_schedule
from itinerary_pacing import spread_visits
from landmark_photos import destination_photos
from trip_weather import trip_weather
from leisure import leisure_catalog
from api import place_name_key
from curated import CATALOG,key_for,candidates
from india_dataset import discover as dataset_discover
from excel_attractions import search as excel_search,resolve as excel_resolve,is_scheduled_place
from api import geocode,attractions,retrieve_description,grounded_explanation,nearby_hotels
from budget import resolve_origin,estimate_return_travel
from environment import MAX_PLACES,Request,TripEnv,hybrid_plan,travel_matrix,run_plan
from torch_agents import PPO,DEVICE
from feedback import FeedbackStore
from datasets import load_split,create_datasets
from train import factory
app=Flask(__name__);app.config['MAX_CONTENT_LENGTH']=32768
app.config['PUBLIC_DEMO']=os.getenv('FIELDTRIP_PUBLIC_DEMO')=='1'
store=FeedbackStore('user_data');MEM={};JOB={'running':False,'message':'Ready'};LOCK=threading.RLock()

def policy(user):
    if app.config['PUBLIC_DEMO']:
        base=PROJECT_DIR / 'models/ppo_best.pt'
        return PPO.load(base, inference_only=True) if base.exists() else None
    private=Path('models')/(store.path(user).stem+'.pt');base=Path('models/ppo_best.pt')
    return PPO.load(private if private.exists() else base) if private.exists() or base.exists() else None

def safe_float(value,default=0):
    x=float(default if value is None else value)
    if not math.isfinite(x) or x<0:raise ValueError('Enter finite nonnegative costs.')
    return x

def live_error(exc):
    if isinstance(exc, (requests.exceptions.JSONDecodeError, json.JSONDecodeError)):
        return 'The live map provider sent an invalid response. Retry shortly or choose Offline only for a supported destination.'
    if isinstance(exc, requests.exceptions.SSLError):return 'Live lookup: TLS certificate verification failed. Check your network or proxy certificate configuration.'
    if isinstance(exc, requests.exceptions.Timeout):return 'Live lookup timed out. Retry later or use the offline demo.'
    if isinstance(exc, requests.exceptions.HTTPError):
        status=exc.response.status_code if exc.response is not None else 'unknown'
        if os.getenv('GEOAPIFY_API_KEY'):return f'Geoapify returned HTTP {status}. Check GEOAPIFY_API_KEY and its access restrictions in your dashboard; 429 means quota or rate limit reached.'
        return f'Live map service returned HTTP {status}. Check OSM_USER_AGENT in rl_trip_gpu/.env; 403 means access denied, 429 means rate limited. An ORS key does not fix this service.'
    if isinstance(exc, requests.exceptions.ConnectionError):return 'Live lookup could not connect. Check internet, firewall, DNS or proxy settings.'
    if isinstance(exc, ValueError):return str(exc)
    return 'Live lookup returned an unexpected response. Retry later or use an offline city.'

def plan_with_budget(loc, places, req, profile, matrix, agent, budget_mode, sampled=False):
    def route(request):
        make=lambda:TripEnv(loc,places,request,profile['profile'],profile['calibration'],matrix)
        automatic = budget_mode == 'estimate' and not any(place.get('user_selected') for place in places)
        return spread_visits(make,hybrid_plan(make,agent,stochastic=sampled,prefer_coverage=automatic),balance=automatic)

    if budget_mode == 'limit':
        return {**route(req), 'budget_mode': 'limit'}

    # A conservative finite ceiling allows every candidate route to fit monetarily.
    # Time, opening windows and no-repeat constraints still determine actual visits.
    probe=TripEnv(loc,places,req,profile['profile'],profile['calibration'],matrix)
    max_fare=max(probe.fare(i,j) for i in range(len(places)+1) for j in range(len(places)+1))
    upper=probe.fixed+probe.food+sum(p['fee']*req.people*profile['calibration'] for p in places)+(len(places)+req.days)*max_fare
    planning=replace(req,budget=float(max(1,upper/.9+1)))
    def priced_plan(request):
        proposal=route(request)
        subtotal=sum(v for k,v in proposal['breakdown'].items() if k!='contingency')
        proposal['breakdown']['contingency']=subtotal*.1
        proposal['estimated_total']=round(subtotal*1.1,2)
        proposal['planning_budget']=request.budget
        return proposal

    result=priced_plan(planning)
    if budget_mode == 'target':
        target=req.budget
        # Keep the user-selected transport, rooms, meals and trip length. The
        # simulator spends up to 90% of its cap, then the estimate adds 10% of spend.
        if result['estimated_total'] > target and result['visits'] and not sampled:
            affordable=priced_plan(replace(req,budget=target/.99))
            coverage=len({v['day'] for v in result['visits']})
            affordable_coverage=len({v['day'] for v in affordable['visits']})
            if affordable_coverage >= coverage and affordable['estimated_total'] <= target:
                result=affordable
        result['budget_target']=target
        result['budget_gap']=round(result['estimated_total']-target,2)
        result['budget_match']=round(100*min(1,target/result['estimated_total']),1) if result['estimated_total'] else 100
    result['budget_mode']=budget_mode
    result['budget']=max(result['estimated_total'],.01)
    result['estimated_per_person']=round(result['estimated_total']/req.people,2)
    result['warnings'].append('Total includes 10% contingency on the scheduled subtotal.')
    return result

@app.get('/')
def home():return render_template('index.html',public_demo=app.config['PUBLIC_DEMO'])
@app.get('/api/attractions/search')
def attraction_search():
    match=excel_search(request.args.get('q',''))
    if match['kind']=='destination':
        match['attractions']=[name for name in match['attractions'] if is_scheduled_place(name,match['name'])]
    return jsonify(match)

@app.get('/api/curated')
def curated_catalog():return jsonify(CATALOG)

@app.get('/api/map-destinations')
def map_destinations():
    options = [{'name': name, 'lat': values[0], 'lon': values[1]} for name, values in CITIES.items()]
    for name in ('Munnar', 'Wayanad', 'Ooty', 'Tirupati', 'Alappuzha', 'Varkala', 'Fort Kochi', 'Bekal Fort'):
        match = candidates(name)
        if match:
            options.append({**match[0], 'name': name})
    return jsonify(options)

@app.get('/api/trip-weather/<token>')
def weather_for_trip(token):
    entry = MEM.get(token)
    if not entry:
        return jsonify(error='Generate a trip to see its weather.'), 404
    req = entry['request']
    return jsonify(trip_weather(entry['location'], req.start_date, req.days))

@app.get('/api/destination-photo/<token>')
def photo_for_trip(token):
    entry = MEM.get(token)
    if not entry:
        return jsonify(photos=[]), 404
    nearby = {place['id']: place for place in [*entry['plan']['visits'], *entry['places']]}
    photos = destination_photos(entry['request'].destination, entry['location'], list(nearby.values()))
    return jsonify(photos=photos)

@app.get('/api/status')
def status():return jsonify(device=str(DEVICE),checkpoint=Path('models/ppo_best.pt').exists(),job=JOB)
@app.post('/api/plan')
def plan():
    data=request.get_json() or {}
    try:
        public_demo=app.config['PUBLIC_DEMO']
        user='demo' if public_demo else str(data.get('user','demo')).strip()[:80]
        if not user:raise ValueError('Enter a profile nickname.')
        people=int(data.get('people',1));days=int(data.get('days',2))
        if not 1<=people<=20 or not 1<=days<=14:raise ValueError('Check travellers and days.')
        live=bool(data.get('live'));dest=str(data.get('destination','Mysuru')).strip()
        if ('wonderla' in dest.lower() and ('mahabalipuram' in dest.lower() or 'mamallapuram' in dest.lower())):
            raise ValueError('This planner currently schedules one destination area at a time. Plan Wonderla Chennai and Mahabalipuram separately; a combined route with overnight stops is not yet supported. Your trip example is saved for that extension.')
        if dest.strip().lower()=='tpt':dest='Tirupati, Andhra Pradesh, India'
        mode=data.get('destination_mode','live' if live else 'auto')
        if mode not in ['auto','live','offline']:raise ValueError('Invalid destination source.')
        match=excel_search(dest)
        excel_used=False;excel_missing=[]
        if match['kind']=='state':raise ValueError('Choose a destination within '+match['name']+' from the search results.')
        if data.get('selected_attractions'):
            if match['kind']!='destination':raise ValueError('Choose an exact destination before selecting attractions.')
            loc,ps,excel_missing=excel_resolve(match,data['selected_attractions'],allow_live=mode!='offline')
            ps=[dict(place,user_selected=True) for place in ps]
            curated=(loc,ps);excel_used=True
        else:curated=candidates(dest,data.get('attraction_area'))
        leisure=leisure_catalog(dest) if data.get('include_leisure') and not excel_used else None
        dataset_used=False
        if not curated and mode!='offline':
            try:
                curated=dataset_discover(dest)
            except (requests.RequestException, json.JSONDecodeError):
                if mode=='live':
                    raise
                # Automatic mode can still use the built-in list or live place search.
            dataset_used=curated is not None
        if key_for(dest)=='Kerala':raise ValueError('Kerala is a state. Choose Munnar, Alappuzha, Wayanad, Fort Kochi, Thekkady, Varkala, Kumarakom, Kovalam, Vagamon, Athirappilly, Bekal, Ponmudi or Thiruvananthapuram from the curated guide.')
        discovery_note=None
        if curated:
            loc,ps=curated;ps=list(ps);live=False
            if dataset_used:
                try:
                    _, built_in=demo(dest.split(',')[0])
                    ps.extend(built_in)
                except ValueError:
                    pass
        elif mode=='auto':
            try:loc,ps=demo(dest);live=False
            except ValueError:
                if leisure:loc,ps=leisure;live=False
                else:live=True
        elif mode=='offline':
            try:loc,ps=demo(dest);live=False
            except ValueError:
                if not leisure:raise
                loc,ps=leisure;live=False
        else:live=True
        if live:
            try:loc=geocode(dest);ps=attractions(loc['lat'],loc['lon'])
            except Exception as exc:raise ValueError(live_error(exc)) from exc
        if not curated and mode=='auto' and not live and days>2:
            try:
                expanded=attractions(loc['lat'],loc['lon'])
                if len(expanded)>len(ps):ps=expanded;live=True
                else:discovery_note='Live discovery did not return more candidates than the offline demo.'
            except Exception:discovery_note='Live expansion unavailable; using the small offline attraction list. Retry with Live lookup for more candidates.'
        candidate_goal=min(MAX_PLACES,(3 if dataset_used else 2)*days)
        if curated and not excel_used and mode!='offline' and (mode=='live' or len(ps)<candidate_goal):
            try:
                extra=attractions(loc['lat'],loc['lon'])
                known={' '.join(x['name'].casefold().split()) for x in ps}
                for place in extra:
                    normalized=' '.join(place['name'].casefold().split())
                    if normalized not in known:
                        ps.append(dict(place,id='supplement:'+place['id']));known.add(normalized)
                discovery_note='Curated major attractions supplemented with live places where available; fees remain estimates.'
            except Exception:
                discovery_note='Extra live attractions unavailable. The curated list may not fill every day; try again later or choose a nearby area.'
        if leisure:
            venue_names={place_name_key(place['name']) for place in leisure[1]}
            ps=[*leisure[1], *(place for place in ps if place_name_key(place['name']) not in venue_names)]
        origin=resolve_origin(str(data.get('origin','Chennai')),data.get('lat'),data.get('lon'))
        budget_mode=data.get('budget_mode','estimate' if 'budget' not in data else 'limit')
        if budget_mode not in ('estimate','target','limit'):
            raise ValueError('Invalid budget mode.')
        travel=estimate_return_travel(origin,loc,str(data.get('intercity_mode','train')),people,safe_float(data.get('travel_quote')))
        if data.get('local_mode')=='own_car':
            fuel=safe_float(data.get('fuel_total'))
            if fuel<=0:raise ValueError('For your own car, enter the total group fuel allowance for the whole trip, including local travel. Put tolls and parking in extras.')
            travel.update(per_person=fuel/people,group_total=fuel,source='User-supplied whole-trip group fuel allowance; no additional cab fares')
        rooms=int(data.get('rooms',1));nights=int(data.get('nights',max(0,days-1)))
        if not 1<=rooms<=20 or not 0<=nights<=30:raise ValueError('Check rooms and nights.')
        req=Request(destination=dest,start_date=str(data.get('start_date',date.today().isoformat())),days=days,people=people,budget=10000 if budget_mode=='estimate' else safe_float(data.get('budget'),10000),hours=safe_float(data.get('hours'),7),food=safe_float(data.get('food'),500),hotel=safe_float(data.get('hotel'),1500)*rooms,intercity=travel['per_person'],transport=str(data.get('local_mode','public')),interests=data.get('interests',['heritage','nature']),shopping=safe_float(data.get('shopping')),extras=safe_float(data.get('extras')),nights=nights).validate()
        excluded=data.get('excluded_ids',[])
        if not isinstance(excluded,list) or len(excluded)>100 or any(not isinstance(x,str) for x in excluded):
            raise ValueError('Invalid skipped stops.')
        if excel_used and budget_mode!='limit':
            selected_names={place_name_key(place['name']) for place in ps}
            selected_count=sum(place['id'] not in excluded for place in ps)
            desired_count=min(MAX_PLACES, days if days<=2 else 2*days)
            if selected_count < desired_count:
                nearby=candidates(match['name'])
                try:
                    _, demo_places=demo(match['name'])
                except ValueError:
                    demo_places=[]
                additions=[*(nearby[1] if nearby else []), *demo_places]
                if data.get('include_leisure'):
                    venues=leisure_catalog(match['name'])
                    if venues:
                        additions.extend(venues[1])
                local_options={place_name_key(place['name']) for place in additions
                               if place['id'] not in excluded and is_scheduled_place(place['name'],dest)}
                if mode!='offline' and selected_count+len(local_options-selected_names)<desired_count:
                    try:
                        additions.extend(attractions(loc['lat'],loc['lon']))
                    except (requests.RequestException, ValueError):
                        pass  # The selected route and flexible activities still work.
                ps=[*ps, *(dict(place,planner_added=True) for place in additions
                           if place_name_key(place['name']) not in selected_names)]
        candidates_by_pin={}
        seen_names=set()
        directory_order={place_name_key(name): index for index,name in reversed(list(enumerate(match.get('attractions',[]))))}
        def candidate_order(place):
            name=place_name_key(place['name'])
            return (not bool(place.get('user_selected')), not bool(place.get('venue_kind')),
                    place['id'].startswith('supplement:'), directory_order.get(name, len(directory_order)+100),
                    place['category'] not in req.interests, place['id'])
        for place in sorted(ps,key=candidate_order):
            if place['id'] in excluded or not is_scheduled_place(place['name'],dest):
                continue
            if str(place.get('price_status','')).startswith('Planning allowance'):
                place=dict(place,fee=0,admission_known=False)
            pin=(round(place['lat'],5),round(place['lon'],5))
            name=place_name_key(place['name'])
            if pin not in candidates_by_pin and name not in seen_names:
                candidates_by_pin[pin]=place
                seen_names.add(name)
        ps=list(candidates_by_pin.values())[:MAX_PLACES]
        ps.sort(key=lambda p:p['id'])  # Same order as TripEnv and its matrix indices.
        matrix=travel_matrix(loc,ps,req.transport)
        profile={'profile':None,'calibration':1.} if public_demo else store.read(user)
        agent=policy(user)
        sampled=not public_demo and bool(data.get('sampled'))
        p=plan_with_budget(loc,ps,req,profile,matrix,agent,budget_mode,sampled)
        chosen=[place for place in ps if place.get('user_selected')]
        scheduled_chosen=sum(bool(visit.get('user_selected')) for visit in p['visits'])
        if not sampled and scheduled_chosen < len(chosen) < len(ps):
            chosen_matrix=travel_matrix(loc,chosen,req.transport)
            chosen_plan=plan_with_budget(loc,chosen,req,profile,chosen_matrix,agent,budget_mode)
            if len(chosen_plan['visits'])>scheduled_chosen:
                ps,matrix,p=chosen,chosen_matrix,chosen_plan
        make=lambda:TripEnv(loc,ps,req,profile['profile'],profile['calibration'],matrix)
        p['destination_source']=('Geoapify / OpenStreetMap' if os.getenv('GEOAPIFY_API_KEY') else 'Live OpenStreetMap') if live else 'Offline illustrative data'
        if curated:
            p['destination_source']='User India CSV; live geocoded locations; undated prices' if dataset_used else 'Curated major attractions; approximate coordinates'
            p['warnings'].append('Optional activities and parking may cost extra. Check official links for ticket and access details.')
        if excel_used:
            p['destination_source']='India_Attractions.xlsx — selected attractions and nearby suggestions'
            if excel_missing:p['warnings'].append('Skipped because the stop is generic, duplicated, or could not be matched to a nearby location: '+', '.join(excel_missing))
            scheduled={visit['id'] for visit in p['visits']}
            unscheduled=[place['name'] for place in ps if place.get('user_selected') and place['id'] not in scheduled]
            if unscheduled:
                p['warnings'].append('Selected stops that did not fit the route, time or budget: '+', '.join(unscheduled))
        p['candidate_count']=len(ps)
        if discovery_note:p['warnings'].append(discovery_note)
        p['origin']=origin['name'];p['travel_estimate']=travel;p['rooms']=rooms;p['nights']=nights
        p['hotel_options']=[]
        if live and data.get('hotel_discovery'):
            try:p['hotel_options']=nearby_hotels(loc['lat'],loc['lon'])
            except Exception:p['warnings'].append('Live hotel discovery unavailable; compare rates independently.')
        p['warnings']+=['Shopping, taxes and other expenses use your input; zero means nothing is allocated.','Sightseeing hours exclude intercity transit; reduce first/last-day availability yourself for travel.']
        p['map_base']={k:loc[k] for k in ('lat','lon','name')}
        p['daily_schedule']=build_day_schedule(p,make())
        token=uuid.uuid4().hex;pid=store.save_plan(user,p) if not public_demo and data.get('save') else None
        if public_demo:p.pop('trajectory',None)
        with LOCK:
            if len(MEM)>=(64 if public_demo else 300):MEM.pop(next(iter(MEM)))
            MEM[token]={'user':user,'plan':p,'pid':pid,'location':loc,'places':ps,'request':req,'matrix':matrix}
        public={k:v for k,v in p.items() if k!='trajectory'};return jsonify(token=token,plan=public,saved=bool(pid))
    except (requests.RequestException, json.JSONDecodeError) as exc:
        return jsonify(error=live_error(exc)),400
    except Exception as exc:return jsonify(error=str(exc) if isinstance(exc,ValueError) else 'Provider/model unavailable. Try offline mode or verify API access.'),400
@app.post('/api/feedback')
def feedback():
    if app.config['PUBLIC_DEMO']:return jsonify(error='Feedback is available in the local version.'),403
    d=request.get_json() or {};entry=MEM.get(d.get('token'))
    if not entry or not entry['pid']:return jsonify(error='Build a plan with local saving enabled first.'),400
    try:
        user=entry['user'];agent=policy(user);val=load_split('validation');make=factory(val)
        score=lambda a:float(sum(run_plan(make(i),a)['reward'] for i in range(10))/10)
        f=store.apply(user,entry['pid'],safe_float(d.get('actual')),int(d.get('rating',3)),d.get('categories',{}),d.get('skipped',[]),agent,score)
        if agent is not None:agent.save(Path('models')/(store.path(user).stem+'.pt'))
        data=store.read(user)
        budget_mode=entry['plan'].get('budget_mode','limit')
        p=plan_with_budget(entry['location'],entry['places'],entry['request'],data,entry['matrix'],agent,budget_mode)
        make_plan_env=lambda:TripEnv(entry['location'],entry['places'],entry['request'],data['profile'],data['calibration'],entry['matrix'])
        for k in ['origin','travel_estimate','rooms','nights','hotel_options','destination_source','candidate_count']:p[k]=entry['plan'][k]
        p['map_base']={k:entry['location'][k] for k in ('lat','lon','name')}
        p['daily_schedule']=build_day_schedule(p,make_plan_env())
        entry['plan']=p;entry['pid']=store.save_plan(user,p)
        return jsonify(feedback=f,plan={k:v for k,v in p.items() if k!='trajectory'})
    except Exception as exc:return jsonify(error=str(exc) if isinstance(exc,ValueError) else 'Feedback update failed.'),400
@app.post('/api/explain')
def explanation():
    if app.config['PUBLIC_DEMO']:return jsonify(error='AI explanations are available in the local version.'),403
    entry=MEM.get((request.get_json() or {}).get('token'))
    if not entry:return jsonify(error='Build a plan first.'),400
    if not os.getenv('OPENAI_API_KEY'):return jsonify(error='OPENAI_API_KEY is not configured.'),400
    try:
        p=entry['plan'];knowledge=[retrieve_description(v['name']) for v in p['visits'][:3]]
        return jsonify(text=grounded_explanation(p,knowledge))
    except Exception:return jsonify(error='Generation unavailable; verify API key, access and billing.'),400
@app.get('/api/optimization-benchmark')
def optimization_benchmark():
    import csv
    path=Path(__file__).resolve().parent / 'outputs/optimization_benchmark/summary.csv'
    if not path.exists():return jsonify([])
    with path.open(encoding='utf-8-sig',newline='') as stream:
        return jsonify(list(csv.DictReader(stream)))

@app.get('/api/results')
def results():
    import pandas as pd
    p=Path('outputs/test_metrics.csv');metrics=pd.read_csv(p).to_dict('records') if p.exists() else []
    counts={s:len(load_split(s)) if Path('datasets/'+s+'.json').exists() else 0 for s in ['train','validation','test']}
    return jsonify(metrics=metrics,counts=counts)
@app.get('/datasets/<name>')
def download_dataset(name):
    if name not in ['train.csv','validation.csv','test.csv','pois.csv']:return jsonify(error='Unknown dataset.'),404
    return send_from_directory(Path('datasets').resolve(),name,as_attachment=True)
@app.post('/api/train')
def start_training():
    if app.config['PUBLIC_DEMO']:return jsonify(error='Training is available in the local version.'),403
    if JOB['running']:return jsonify(error='Training already running.'),409
    from train import train,test
    try:episodes=int((request.get_json() or {}).get('episodes',1000))
    except Exception:return jsonify(error='Invalid episode count.'),400
    if not 100<=episodes<=5000:return jsonify(error='Use 100–5000 episodes.'),400
    def task():
        JOB.update(running=True,message='Training on '+str(DEVICE))
        try:train(episodes);test();JOB.update(running=False,message='Training and final test completed')
        except Exception:JOB.update(running=False,message='Training failed; inspect the terminal')
    JOB.update(running=True,message='Starting');threading.Thread(target=task,daemon=True).start();return jsonify(message='Training started')
if __name__=='__main__':
    if not Path('datasets/train.json').exists():create_datasets()
    # Local-only default; production needs authenticated profiles, quotas and secure storage.
    from argparse import ArgumentParser
    parser=ArgumentParser(description='Run the local Fieldtrip planner')
    parser.add_argument('--port',type=int,default=5000)
    args=parser.parse_args()
    app.run(host='127.0.0.1',port=args.port,debug=False)
