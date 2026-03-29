#!/usr/bin/env python3
"""
enrich.py — reads dump1090 aircraft.json, looks up routes from
StandingData.sqb, and writes enriched aircraft.json to the served folder.
Runs continuously, updating every 2 seconds.
"""

import json
import os
import sqlite3
import time

AIRCRAFT_JSON   = '/home/pi/dump1090-json/aircraft.json'
ENRICHED_JSON   = '/home/pi/dump1090-json/aircraft_enriched.json'
STANDING_DATA   = '/home/pi/StandingData.sqb'
AIRLINE_LOOKUP  = '/home/pi/airline_lookup.json'
AIRCRAFT_LOOKUP = '/home/pi/aircraft_lookup.json'
HEX_DB_PATH     = '/usr/local/share/dump1090/public_html/db'

route_cache    = {}
hex_type_cache = {}

def load_json(path):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception as e:
        print(f"Warning: could not load {path}: {e}")
        return {}

def lookup_route(db, callsign):
    if not callsign:
        return None, None
    cs = callsign.strip().upper()
    if cs in route_cache:
        return route_cache[cs]
    try:
        cur = db.cursor()
        cur.execute(
            "SELECT FromAirportIata, ToAirportIata FROM RouteView WHERE Callsign = ? LIMIT 1",
            (cs,)
        )
        row = cur.fetchone()
        orig, dest = (row[0].strip(), row[1].strip()) if row and row[0] and row[1] else (None, None)
    except Exception:
        orig, dest = None, None
    route_cache[cs] = (orig, dest)
    return orig, dest

def lookup_aircraft_type(hex_code, aircraft_lookup):
    if not hex_code or len(hex_code) < 6:
        return ''
    h = hex_code.upper().zfill(6)
    prefix, suffix = h[:3], h[3:]
    if prefix not in hex_type_cache:
        try:
            with open(os.path.join(HEX_DB_PATH, f'{prefix}.json')) as f:
                hex_type_cache[prefix] = json.load(f)
        except Exception:
            hex_type_cache[prefix] = {}
    type_code = hex_type_cache[prefix].get(suffix, {}).get('t', '')
    return aircraft_lookup.get(type_code.upper(), '') if type_code else ''

def enrich():
    db = sqlite3.connect(STANDING_DATA)
    airline_lookup  = load_json(AIRLINE_LOOKUP)
    aircraft_lookup = load_json(AIRCRAFT_LOOKUP)
    print(f"Loaded {len(airline_lookup)} airlines, {len(aircraft_lookup)} aircraft types.")
    print("Route enrichment started. Watching dump1090...")

    while True:
        try:
            with open(AIRCRAFT_JSON, 'r') as f:
                data = json.load(f)

            for ac in data.get('aircraft', []):
                callsign = (ac.get('flight') or '').strip()
                orig, dest = lookup_route(db, callsign)
                ac['orig'] = orig or '???'
                ac['dest'] = dest or '???'

                icao_prefix = callsign[:3].upper() if len(callsign) >= 3 else ''
                ac['airline_name'] = airline_lookup.get(icao_prefix, '')

                ac['aircraft_type'] = lookup_aircraft_type(ac.get('hex', ''), aircraft_lookup)

            with open(ENRICHED_JSON, 'w') as f:
                json.dump(data, f)

        except Exception as e:
            print(f"Error: {e}")

        time.sleep(2)

if __name__ == '__main__':
    enrich()
