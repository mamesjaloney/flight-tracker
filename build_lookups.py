#!/usr/bin/env python3
import urllib.request
import json

def fetch(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'python'})
    with urllib.request.urlopen(req) as r:
        return r.read().decode('utf-8', errors='replace')

def parse_values(line):
    """Parse all row tuples from a MySQL INSERT VALUES line."""
    idx = line.upper().find('VALUES')
    if idx == -1:
        return []
    s = line[idx + 6:].strip()
    rows = []
    i = 0
    while i < len(s):
        if s[i] != '(':
            i += 1
            continue
        i += 1
        row = []
        col = ''
        in_str = False
        while i < len(s):
            c = s[i]
            if in_str:
                if c == '\\' and i + 1 < len(s):
                    i += 2
                    continue
                elif c == "'":
                    in_str = False
                    i += 1
                    continue
                else:
                    col += c
                    i += 1
                    continue
            if c == "'":
                in_str = True
                i += 1
            elif c == ',':
                row.append(col)
                col = ''
                i += 1
            elif c == ')':
                row.append(col)
                rows.append(row)
                i += 1
                break
            elif s[i:i+4] == 'NULL':
                col = ''
                i += 4
            else:
                col += c
                i += 1
    return rows

# Airlines columns: airlines_id(0), airline_id(1), name(2), alias(3), iata(4), icao(5)
def build_airline_lookup(sql):
    lookup = {}
    for line in sql.splitlines():
        if 'INSERT INTO' not in line:
            continue
        for row in parse_values(line):
            if len(row) > 5:
                icao = row[5].strip().upper()
                name = row[2].strip()
                if icao and len(icao) == 3 and name:
                    lookup[icao] = name
    return lookup

# Aircraft columns: aircraft_id(0), icao(1), type(2), manufacturer(3)
# Format: each row is on its own line starting with (
def build_aircraft_lookup(sql):
    lookup = {}
    in_insert = False
    for line in sql.splitlines():
        if 'INSERT INTO' in line and 'aircraft' in line.lower():
            in_insert = True
            continue
        if in_insert:
            line = line.strip()
            if not line.startswith('('):
                if line == '' or line.startswith('--'):
                    continue
                in_insert = False
                continue
            rows = parse_values('VALUES ' + line.rstrip(',;'))
            for row in rows:
                if len(row) > 3:
                    icao = row[1].strip().upper()
                    type_name = row[2].strip().split('/')[0].strip()  # use first variant only
                    manufacturer = row[3].strip()
                    if icao and type_name:
                        lookup[icao] = f"{manufacturer} {type_name}".strip()
    return lookup

print("Fetching airlines.sql...")
airlines_sql = fetch('https://raw.githubusercontent.com/Ysurac/FlightAirMap/master/db/airlines.sql')
airline_lookup = build_airline_lookup(airlines_sql)
print(f"  {len(airline_lookup)} airlines found")

print("Fetching aircraft.sql...")
aircraft_sql = fetch('https://raw.githubusercontent.com/Ysurac/FlightAirMap/master/db/aircraft.sql')
aircraft_lookup = build_aircraft_lookup(aircraft_sql)
print(f"  {len(aircraft_lookup)} aircraft types found")

with open('/Users/jamesmaloney/Downloads/airline_lookup.json', 'w') as f:
    json.dump(airline_lookup, f)
print("Saved airline_lookup.json")

with open('/Users/jamesmaloney/Downloads/aircraft_lookup.json', 'w') as f:
    json.dump(aircraft_lookup, f)
print("Saved aircraft_lookup.json")

# Spot check
print("\nSpot checks:")
for code in ['DAL', 'UAL', 'AAL', 'SWA', 'JBU']:
    print(f"  {code} -> {airline_lookup.get(code, 'NOT FOUND')}")
for code in ['B738', 'A320', 'E75L', 'CRJ9']:
    print(f"  {code} -> {aircraft_lookup.get(code, 'NOT FOUND')}")
