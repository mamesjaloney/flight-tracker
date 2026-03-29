# Flight Tracker — Session Summary
*March 28–29, 2026*

---

## What We Started With

A Raspberry Pi 4 flight tracker running dump1090 + a custom D3.js dashboard, based on the handoff doc (`FLIGHT_TRACKER_HANDOFF.md`). The hardware was working, but most software features were broken or missing.

---

## What We Fixed & Built

### Bug Fixes
- **Routes not showing** — Two bugs: wrong fetch URL (`data/aircraft.json` instead of `aircraft_enriched.json`), and `orig`/`dest` fields hardcoded to `???` instead of reading from the enriched JSON
- **PHL → PHL false routes** — Filtered out same-origin-as-destination entries from the route database
- **Chromium loading via `file://`** — Openbox autostart was using `file:///home/pi/dashboard.html` instead of `http://localhost:8080/dashboard.html`, which blocked all fetch() calls due to CORS

---

### Infrastructure
- **Auto-start on boot** — Created three systemd services (`dump1090.service`, `flighttracker-http.service`, `flighttracker-enrich.service`). All start automatically on every boot.
- **Chromium kiosk** — Fixed openbox autostart: correct HTTP URL, 5-second delay for services to initialize, keyring popup suppressed (`--password-store=basic`)
- **Passwordless SSH** — Generated ed25519 key on Mac (`ssh-copy-id pi@192.168.86.32`), enabling remote deploys without password prompts

---

### Display & UX
- **Smooth aircraft movement** — Replaced destroy-and-redraw approach with D3 data join + 1.8s eased transitions. Planes now glide to new positions instead of jumping.
- **Aircraft icon sizes** — Increased from 14px/18px to 22px/28px (normal/selected)
- **Map labels** — Changed from callsign to `ORIG→DEST` format when route data is available, with callsign fallback
- **Home icon** — Changed from `#58a6ff` (blended with aircraft) to white (`#ffffff`) for visibility
- **Airline colors** — Differentiated blues: American (`#1E90FF`), JetBlue (`#00C4B4` teal), Alaska (`#0095CA`), Republic (`#9B7FD4` purple), Endeavor (`#C4A020` gold)
- **Cursor hidden** — Installed `unclutter`, hides cursor immediately on idle
- **Screen schedule** — Screen turns off at 10pm, back on at 6am via cron jobs (`xset dpms force off/on`)
- **Screen blanking disabled** — `xset dpms 0 0 0` in openbox autostart prevents idle blanking

---

### Data & Enrichment

#### Route lookup (existing, confirmed working)
- `enrich.py` reads `aircraft.json` every 2 seconds, queries `StandingData.sqb` for origin/destination IATA codes, writes `aircraft_enriched.json`

#### Airline names (new)
- Downloaded `airlines.sql` from FlightAirMap GitHub repo
- Parsed 6,246 airline records into `airline_lookup.json` (ICAO prefix → full name)
- `enrich.py` now looks up airline name per flight (e.g. `DAL` → `Delta Air Lines`)
- Dashboard right panel shows full airline names instead of raw ICAO codes

#### Aircraft type (new)
- Downloaded `aircraft.sql` from FlightAirMap GitHub repo
- Parsed 2,693 aircraft type records into `aircraft_lookup.json` (ICAO type code → model name)
- `enrich.py` looks up aircraft type by hex code using dump1090's local hex database (`/usr/local/share/dump1090/public_html/db/`)
- Detail panel now shows aircraft model (e.g. `BOEING 737-800`, `AIRBUS A-321neo`) when available

---

### Counter Bar (bottom bar)
- **Taller + bigger font** — Height increased from 36px to 52px, font from 11px to 13px
- **Daily counts persist** — Counts stored in `localStorage`, survive reboots and page reloads
- **Midnight reset** — Counts automatically reset at 12:00am
- **Sliding second view** — Counter slides between two views every 8 seconds:
  - **View 1:** Daily count | `12 commercial · 1 military · 0 helicopters · 2 unknown`
  - **View 2:** Aircraft types | `7 Airbus · 4 Boeing · 2 Embraer` (sorted by count, daily tally)
- Brand counts use the same white-number + gray-label format as the flight type counts

---

## Current File Locations

| File | Location |
|---|---|
| Dashboard (Mac) | `~/Downloads/dashboard_0328.html` |
| Airline lookup | `/home/pi/airline_lookup.json` |
| Aircraft type lookup | `/home/pi/aircraft_lookup.json` |
| Enrichment script | `/home/pi/enrich.py` |
| Served dashboard | `/home/pi/dump1090-json/dashboard.html` |

---

## Deploy Workflow

```bash
# Edit dashboard_0328.html on Mac, then:
scp ~/Downloads/dashboard_0328.html pi@192.168.86.32:/home/pi/dump1090-json/dashboard.html
ssh pi@192.168.86.32 "DISPLAY=:0 xdotool key ctrl+shift+r"

# Restart enrich.py after changes:
ssh pi@192.168.86.32 "sudo systemctl restart flighttracker-enrich"
```

---

## Still To Do

| Item | Notes |
|---|---|
| Touch scrolling | JS handler is in place. Screen has "Touch Out" USB-C port — needs a USB-C data cable (not charge-only) connected to Pi USB |
| Airline colors | Better differentiation pass, deferred |
| Heatsink | Pi running at 63.7°C — fine but a $5–8 heatsink kit recommended for 24/7 operation |
| Wall mount | Hardware only |
| Antenna upgrade | Stock antenna is generic. FlightAware 26" 1090 MHz antenna (~$45) recommended for more range |
