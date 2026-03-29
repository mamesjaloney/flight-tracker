# Flight Tracker

A wall-mounted Raspberry Pi flight tracker that displays real-time ADS-B aircraft data on a touchscreen. The Pi receives live signals from nearby aircraft via an RTL-SDR dongle, enriches flight data with route and airline information, and displays everything on a custom D3.js dashboard running in Chromium kiosk mode.

![Dashboard showing live aircraft on a D3.js map with flight list panel](screenshot.png)

---

## Features

- **Live aircraft map** — D3.js map centered on home location with radius rings, airport markers, and smooth animated aircraft movement
- **Aircraft icons** — Distinct icons for commercial planes, military jets, and helicopters, colored by airline brand
- **Route data** — Origin → destination airport codes for commercial flights (e.g. `JFK → LAX`)
- **Airline names** — Full airline names from a 6,200+ airline database (e.g. `Delta Air Lines`, `JetBlue Airways`)
- **Aircraft types** — Model identification from dump1090's hex database (e.g. `BOEING 737-800`, `AIRBUS A-321neo`)
- **Flight detail panel** — Click any flight to see altitude, speed, heading, vertical rate, origin, destination, and aircraft type
- **Daily counter** — Slides between flight type counts (commercial / military / helicopter / unknown) and aircraft brand breakdown (e.g. `7 Airbus · 4 Boeing · 2 Embraer`)
- **Persistent daily counts** — Counts survive reboots via localStorage, reset at midnight
- **Auto-start on boot** — All services managed by systemd, Chromium launches automatically via openbox
- **Screen schedule** — Display turns off at 10pm and back on at 6am

---

## Hardware

| Component | Details |
|---|---|
| Computer | Raspberry Pi 4 Model B, 2GB RAM |
| SDR Dongle | Nooelec NESDR Mini (Realtek RTL2838) |
| Display | HDMI monitor (portrait or landscape) |
| OS | Raspberry Pi OS Lite 64-bit (Trixie/Debian 13) |

---

## How It Works

```
RTL-SDR dongle
    → dump1090         reads live ADS-B signals, writes aircraft.json
    → enrich.py        adds routes, airline names, aircraft types
    → HTTP server      serves enriched JSON on port 8080
    → dashboard.html   D3.js dashboard fetches and renders data every 2s
```

---

## File Structure

| File | Description |
|---|---|
| `dashboard.html` | D3.js front-end dashboard (served by Python HTTP server) |
| `enrich.py` | Enrichment script — adds routes, airline names, aircraft types to dump1090 output |
| `airline_lookup.json` | 6,246 airlines keyed by ICAO prefix (built from FlightAirMap data) |
| `aircraft_lookup.json` | 2,693 aircraft types keyed by ICAO type code (built from FlightAirMap data) |
| `build_lookups.py` | Script to regenerate the lookup JSON files from FlightAirMap's SQL data |

---

## Setup

### 1. Prerequisites on the Pi
```bash
sudo apt install dump1090 chromium unclutter
```

### 2. Clone this repo
```bash
git clone https://github.com/mamesjaloney/flight-tracker.git
cd flight-tracker
```

### 3. Copy files to Pi
```bash
scp dashboard.html pi@YOUR_PI_IP:/home/pi/dump1090-json/dashboard.html
scp enrich.py airline_lookup.json aircraft_lookup.json pi@YOUR_PI_IP:/home/pi/
```

### 4. Set up systemd services
Create `/etc/systemd/system/dump1090.service`, `flighttracker-http.service`, and `flighttracker-enrich.service` — see `HANDOFF.md` for full service file contents.

### 5. Configure openbox autostart
```bash
# /home/pi/.config/openbox/autostart
xset s off
xset s noblank
xset dpms 0 0 0
unclutter -idle 0 -root &
(sleep 5 && chromium --noerrdialogs --disable-infobars --kiosk --password-store=basic --app=http://localhost:8080/dashboard.html) &
```

---

## Data Sources

- **ADS-B signals** — Received live via RTL-SDR dongle and decoded by [dump1090](https://github.com/flightaware/dump1090)
- **Route data** — [Virtual Radar Server Standing Data](https://www.virtualradarserver.co.uk/) (`StandingData.sqb`)
- **Airline names** — [FlightAirMap](https://github.com/Ysurac/FlightAirMap) (AGPL-3.0)
- **Aircraft types** — [FlightAirMap](https://github.com/Ysurac/FlightAirMap) + dump1090 hex database

---

## Deploying Updates

```bash
# Edit dashboard.html locally, then:
scp dashboard.html pi@YOUR_PI_IP:/home/pi/dump1090-json/dashboard.html
ssh pi@YOUR_PI_IP "DISPLAY=:0 xdotool key ctrl+shift+r"

# After changes to enrich.py:
scp enrich.py pi@YOUR_PI_IP:/home/pi/enrich.py
ssh pi@YOUR_PI_IP "sudo systemctl restart flighttracker-enrich"
```
