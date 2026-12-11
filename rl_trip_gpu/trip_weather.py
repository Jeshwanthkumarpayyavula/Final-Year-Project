"""Destination weather for a dated trip, with historical context for longer lead times."""
from calendar import month_name
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from statistics import mean
from time import time

import requests

INDIA = timezone(timedelta(hours=5, minutes=30))
TEMPERATURES = ('temperature_2m_min', 'temperature_2m_max')


@lru_cache(maxsize=128)
def fetch_daily(kind, lat, lon, first, last, cache_period):
    if kind == 'forecast':
        url = 'https://api.open-meteo.com/v1/forecast'
        variables = (*TEMPERATURES, 'weather_code', 'precipitation_probability_max')
        additional = {}
    else:
        url = 'https://archive-api.open-meteo.com/v1/archive'
        variables = (*TEMPERATURES, 'precipitation_sum')
        additional = {'models': 'era5'}
    response = requests.get(url, params={
        'latitude': lat, 'longitude': lon, 'timezone': 'Asia/Kolkata',
        'start_date': first.isoformat(), 'end_date': last.isoformat(),
        'daily': ','.join(variables), **additional,
    }, timeout=8)
    response.raise_for_status()
    daily = response.json()['daily']
    return [
        {'date': day, **dict(zip(variables, values))}
        for day, *values in zip(daily['time'], *(daily[key] for key in variables))
    ]


def trip_weather(location, start, days, today=None):
    today = today or datetime.now(INDIA).date()
    first = date.fromisoformat(start)
    dates = [first + timedelta(days=i) for i in range(days)]
    coordinates = (round(location['lat'], 3), round(location['lon'], 3))
    horizon = today + timedelta(days=15)
    forecast, season = [], []
    if first <= horizon and dates[-1] >= today:
        try:
            forecast = fetch_daily('forecast', *coordinates, max(first, today),
                                   min(horizon, dates[-1]), int(time() // 3600))
        except (requests.RequestException, ValueError, KeyError):
            pass
    future_months = sorted({day.month for day in dates if day > horizon})
    if future_months:
        # Use five full years, leaving a buffer for the reanalysis publication delay.
        end_year = (today - timedelta(days=14)).year - 1
        start_year = end_year - 4
        try:
            history = fetch_daily('archive', *coordinates, date(start_year, 1, 1),
                                  date(end_year, 12, 31), int(time() // 86400))
        except (requests.RequestException, ValueError, KeyError):
            history = []
        for month in future_months:
            rows = [row for row in history if int(row['date'][5:7]) == month
                    and all(row[key] is not None for key in (*TEMPERATURES, 'precipitation_sum'))]
            if rows:
                season.append({
                    'month': month_name[month], 'years': [start_year, end_year],
                    'low': round(mean(row[TEMPERATURES[0]] for row in rows)),
                    'high': round(mean(row[TEMPERATURES[1]] for row in rows)),
                    'wet_days_pct': round(100 * mean(row['precipitation_sum'] >= 1 for row in rows)),
                })
    return {
        'forecast': forecast, 'season': season,
        'past_trip': dates[-1] < today, 'date_count': len(dates),
    }
