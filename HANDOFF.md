# Flight Tracker — Claude Code Project Handoff
*Last updated: March 28, 2026*

---

## Project Overview

A wall-mounted Raspberry Pi flight tracker that displays real-time ADS-B aircraft data on a 7" touchscreen. The Pi receives live signals from nearby aircraft via an RTL-SDR dongle using dump1090, enriches flight data with route information from a local SQLite database, and displays everything on a custom D3.js dashboard running in Chromium kiosk mode.

---

## Hardware

| Component | Details |
|---|---|
| Computer | Raspberry Pi 4 Model B, 2GB RAM |
| Display | Raspberry Pi Touch Display 2, 7" Portrait (720x1280) |
| SDR Dongle | Nooelec NESDR Mini (Realtek RTL2838, SN 00000001) |
| Display connection | DSI ribbon cable into Pi's DISPLAY port |
| Screen power | GPIO pins 2 (5V) and 6 (GND) via jumper wires to screen controller board J1 connector |

### Known Hardware Issue
The Touch Display 2 screen has never successfully displayed anything. The Pi correctly detects it (`DSI-1 connected 720x1280`), X server runs, Chromium runs, and screenshots confirm rendering is working — but the physical panel never lights up. Error in dmesg: `ili9881c-dsi fe700000.dsi.0: supply power not found, using dummy regulator`. Firmware has been updated via `rpi-update`. Screen needs to be replaced (purchase from Micro Center). **All software is working correctly and verified via HDMI monitor.**

---

## Network / Access

| Item | Value |
|---|---|
| Hostname | flighttracker |
| User | pi |
| IP Address | 192.168.86.32 |
| SSH | `ssh pi@192.168.86.32` |
| OS | Raspberry Pi OS Lite 64-bit (Trixie/Debian 13) |

---

## File Structure on Pi

```
/home/pi/
├── dashboard.html              # Main dashboard (loaded by Chromium via http)
├── enrich.py                   # Route enrichment script (reads dump1090, writes enriched JSON)
├── StandingData.sqb            # Virtual Radar Server route database (SQLite)
├── dump1090-json/
│   ├── aircraft.json           # Raw dump1090 output (updated every 2 seconds)
│   ├── aircraft_enriched.json  # Enriched with orig/dest from StandingData.sqb
│   └── dashboard.html          # Copy of dashboard served over HTTP (MUST stay in sync with /home/pi/dashboard.html)
/boot/firmware/
└── config.txt                  # Hardware config (display_auto_detect=1, dtoverlay=vc4-kms-v3d)
/etc/lightdm/
└── lightdm.conf                # Display manager config (autologin-user=pi, autologin-session=openbox)
/home/pi/.config/openbox/
└── autostart                   # Launches Chromium in kiosk mode on boot
```

---

## Services / Processes

Four processes must be running for the tracker to work. Currently none auto-start on boot — that's a TODO.

### 1. dump1090 (ADS-B receiver)
```bash
dump1090 --net --quiet --write-json /home/pi/dump1090-json --write-json-every 2 &
```
- Reads from RTL-SDR dongle
- Writes aircraft data to `/home/pi/dump1090-json/aircraft.json` every 2 seconds
- Also opens raw data ports 30001-30005 (no HTTP server in this build)
- **Note:** Does NOT have a built-in HTTP server in this version — that's handled by the Python server below

### 2. Python HTTP server (serves files to Chromium)
```bash
python3 -m http.server 8080 --directory /home/pi/dump1090-json &
```
- Serves all files in `/home/pi/dump1090-json/` on port 8080
- Dashboard loads from `http://localhost:8080/dashboard.html`
- Dashboard fetches data from `http://localhost:8080/aircraft_enriched.json`
- **Critical:** Dashboard must be loaded via `http://` not `file://` — Chromium blocks fetch() calls from file:// pages (CORS security)

### 3. enrich.py (route lookup service)
```bash
python3 /home/pi/enrich.py &
```
- Reads `/home/pi/dump1090-json/aircraft.json` every 2 seconds
- For each aircraft, looks up callsign in `StandingData.sqb` RouteView table
- Adds `orig` and `dest` IATA airport codes to each aircraft record
- Writes enriched data to `/home/pi/dump1090-json/aircraft_enriched.json`
- Uses in-memory cache so each unique callsign only hits the DB once
- Confirmed working: DAL2794→JFK/CUN, RPA4371→LGA/DCA, NKS1151→LGA/IAH, SWA1895→BNA/PHL

### 4. Chromium (kiosk browser)
```bash
DISPLAY=:0 chromium --noerrdialogs --disable-infobars --kiosk --app=http://localhost:8080/dashboard.html &
```
- Runs in kiosk mode (fullscreen, no browser UI)
- Loads dashboard via HTTP (not file://)
- Keyring popup appeared on first launch — dismissed with xdotool, chose "store unencrypted"

---

## Dashboard (`dashboard.html`)

### Technology Stack
- **D3.js v7** (SVG map rendering, projections)
- **TopoJSON v3** (US state outlines from `us-atlas`)
- **Vanilla JS** (no framework)
- US map tiles loaded from CDN: `https://cdn.jsdelivr.net/npm/us-atlas@3/states-10m.json`

### Map Details
- Center: Haverford, PA — `HOME_LAT = 40.01269, HOME_LON = -75.3147`
- Projection: D3 Mercator, centered on home location
- Radius rings at 10, 20, 30 miles (faint) and 40 miles (blue dashed, main radius)
- Dark theme: background `#0d1117`

### Aircraft Icons
- Commercial planes: filled plane SVG icon, rotated to heading
- Military: fighter jet SVG icon
- Helicopters: helicopter SVG icon
- Current size: 14px normal, 18px selected (TODO: increase to 22px normal, 28px selected)
- Colored by airline brand color (see AIRLINE_COLORS object in dashboard)

### Airline Brand Colors
```javascript
AAL: '#0078D2'  // American
UAL: '#0033A0'  // United
DAL: '#e52a2a'  // Delta
SWA: '#E51D23'  // Southwest
JBU: '#003876'  // JetBlue
ASA: '#00629B'  // Alaska
NKS: '#FFD100'  // Spirit
FFT: '#00843D'  // Frontier
FDX: '#FF6200'  // FedEx
```

### Map Labels (next to plane icons)
- Currently shows: flight number (e.g. `DAL993`)
- TODO: Change to show origin→destination (e.g. `JFK→CUN`) using enriched data

### Right Panel
- Flight list sorted by distance from home
- Shows: callsign, airline name, route, altitude, speed, vertical rate
- Clicking a flight selects it (highlights on map, shows detail panel)
- Detail panel shows: altitude, speed, vertical rate, heading, origin, destination, type, hex code

### Bottom Bar
- Daily count of: commercial, military, helicopters, unknown
- Live clock (updates every second)
- Counters use Sets to track unique hex codes seen per session

### Data Flow
```
RTL-SDR dongle
    → dump1090 → aircraft.json
                     → enrich.py → aircraft_enriched.json
                                       → Python HTTP server (port 8080)
                                           → dashboard.html (fetchAircraft() every 2s)
                                               → D3.js renders to SVG
```

### Key Functions in dashboard.html
- `fetchAircraft()` — fetches enriched JSON, maps to FLIGHTS array, triggers render
- `drawPlanes()` — renders all aircraft icons on SVG map
- `renderList()` — populates right panel flight list
- `renderDetail()` — populates selected flight detail panel
- `getType(f)` — classifies aircraft as commercial/military/helicopter/unknown
- `getColor(f)` — returns brand color for aircraft
- `haversine()` — calculates distance from home in miles
- `selected` — hex string of currently selected aircraft (null if none)

### Aircraft Type Classification
- **Helicopter**: ADS-B category `A7`
- **Military**: hex starts with `AE`, or callsign starts with RCH, PAT, HUNT, EVAC, SNTRY, NAVY, USAF, USCG, DUKE, REACH, EXEC
- **Unknown**: no callsign or no ICAO prefix
- **Commercial**: everything else

### 7 Regional Airports Displayed
```javascript
PHL (major): 39.8719, -75.2411
PNE: 40.0819, -75.0108
TTN: 40.2767, -74.8135
ILG: 39.6788, -75.6065
ABE: 40.6521, -75.4408
LNS: 40.1217, -76.2960
ACY: 39.4576, -74.5772
```

---

## Route Database (`StandingData.sqb`)

- Source: Virtual Radar Server Standing Data
- Location: `/home/pi/StandingData.sqb`
- Format: SQLite
- Key table: `RouteView`
- Key columns: `Callsign`, `FromAirportIata`, `ToAirportIata`
- Example query: `SELECT FromAirportIata, ToAirportIata FROM RouteView WHERE Callsign = 'DAL2794';` → `JFK | CUN`
- Coverage: Most major commercial routes. Static — doesn't update automatically.

---

## Current Status (as of March 28, 2026)

### ✅ Working
- Pi boots, SSH accessible
- RTL-SDR dongle detected and working
- dump1090 receiving live ADS-B signals
- enrich.py looking up routes from StandingData.sqb
- aircraft_enriched.json being written with correct orig/dest data
- Python HTTP server serving files on port 8080
- Chromium running in kiosk mode
- Dashboard renders correctly (verified via HDMI monitor and screenshots)
- D3.js map shows US states, home location, airports, radius rings
- Aircraft appear on map with icons, labels, and correct colors
- Flight list panel populates with live data
- Daily counters update

### ❌ Not Yet Done
1. **Routes not showing in dashboard UI** — data pipeline is working (enrich.py producing correct data, HTTP server serving it) but the dashboard's right panel still shows "Route unknown" for all flights. Root cause not yet identified — likely the `orig`/`dest` fields from enriched JSON not being read correctly by fetchAircraft() mapping function.
2. **Aircraft icons need to be bigger** — change from 14px/18px to 22px/28px (normal/selected)
3. **Map label** — change from flight number to `ORIG→DEST` format
4. **Auto-start on boot** — none of the 4 processes start automatically. Need systemd services or rc.local for: dump1090, Python HTTP server, enrich.py, Chromium kiosk
5. **Physical screen** — Touch Display 2 panel never lights up, needs replacement unit from Micro Center
6. **Screen orientation** — display is portrait (720x1280), dashboard may need rotation config once screen works
7. **Keyring popup** — appears on fresh Chromium launches, need to suppress permanently

---

## TODO Priority Order

1. Fix routes showing in dashboard UI (debug fetchAircraft → FLIGHTS mapping)
2. Increase aircraft icon sizes (14→22px normal, 18→28px selected)
3. Change map label to show ORIG→DEST
4. Set up auto-start for all 4 services on boot
5. Replace physical screen
6. Handle screen rotation if needed
7. Suppress Chromium keyring popup permanently
8. Wall mount

---

## Important Notes & Lessons Learned

- **Always load dashboard via http://, never file://** — Chromium blocks fetch() from file:// pages
- **Both dashboard.html locations must stay in sync**: `/home/pi/dashboard.html` AND `/home/pi/dump1090-json/dashboard.html` — the second is what gets served
- **Killing python3 kills ALL python processes** including the HTTP server — always restart both enrich.py and the HTTP server together
- **dump1090 in this build has no HTTP server** — only raw ports 30001-30005. HTTP is handled by the Python server
- **The enriched JSON file path** is `aircraft_enriched.json` not `aircraft.json` — double-check fetch URL in dashboard
- **selected variable** tracks aircraft by hex string, not array index — important for stability as FLIGHTS array changes every 2 seconds
- **Chromium GPU errors** in terminal output are harmless — `DEPRECATED_ENDPOINT`, `ConnectionHandler failed` etc. are normal

---

## Useful Commands

```bash
# Check all running processes
ps aux | grep -E 'dump1090|python3|chromium|openbox|lightdm'

# Check what's on screen right now
DISPLAY=:0 scrot /home/pi/screenshot.png

# Check if enriched data has routes
curl -s http://localhost:8080/aircraft_enriched.json | python3 -c "import json,sys; [print(a.get('flight','').strip(), a.get('orig'), a.get('dest')) for a in json.load(sys.stdin)['aircraft'] if a.get('orig') != '???']"

# Manually test a route lookup
sqlite3 /home/pi/StandingData.sqb "SELECT FromAirportIata, ToAirportIata FROM RouteView WHERE Callsign = 'DAL2794';"

# Restart everything from scratch
sudo killall dump1090 chromium python3
dump1090 --net --quiet --write-json /home/pi/dump1090-json --write-json-every 2 &
python3 -m http.server 8080 --directory /home/pi/dump1090-json &
python3 /home/pi/enrich.py &
sleep 3
DISPLAY=:0 chromium --noerrdialogs --disable-infobars --kiosk --app=http://localhost:8080/dashboard.html &

# Hard reload Chromium
DISPLAY=:0 xdotool key ctrl+shift+r

# Check display output
kmsprint
DISPLAY=:0 xrandr

# Check dump1090 dongle
lsusb | grep Realtek

# Check backlight
cat /sys/class/backlight/10-0045/brightness
cat /sys/class/backlight/10-0045/max_brightness
```

---

## enrich.py (current version)

```python
#!/usr/bin/env python3
import json
import sqlite3
import time

AIRCRAFT_JSON   = '/home/pi/dump1090-json/aircraft.json'
ENRICHED_JSON   = '/home/pi/dump1090-json/aircraft_enriched.json'
STANDING_DATA   = '/home/pi/StandingData.sqb'

route_cache = {}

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
        if row and row[0] and row[1]:
            orig, dest = row[0].strip(), row[1].strip()
        else:
            orig, dest = None, None
    except Exception:
        orig, dest = None, None
    route_cache[cs] = (orig, dest)
    return orig, dest

def enrich():
    db = sqlite3.connect(STANDING_DATA)
    print("Route enrichment started.")
    while True:
        try:
            with open(AIRCRAFT_JSON, 'r') as f:
                data = json.load(f)
            for ac in data.get('aircraft', []):
                callsign = (ac.get('flight') or '').strip()
                orig, dest = lookup_route(db, callsign)
                ac['orig'] = orig or '???'
                ac['dest'] = dest or '???'
            with open(ENRICHED_JSON, 'w') as f:
                json.dump(data, f)
        except Exception as e:
            print(f"Error: {e}")
        time.sleep(2)

if __name__ == '__main__':
    enrich()
```
