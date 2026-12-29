# Traffic Prec

Traffic Prec is a Flask web application for exploring routes and traffic on an interactive map. Search for a destination, choose a starting point, view a suggested route, and request a traffic reading at a point on the map.

## Features

- Destination search using OpenStreetMap Nominatim.
- Suggested driving routes with distance and estimated travel time.
- Browser location or a map-selected starting point.
- Optional live traffic readings from TomTom.
- Local KNN model that classifies traffic density as Heavy, High, Normal, or Low.
- A location lookup page that pins a searched place and explains the app's incident-data limitations.
- Responsive map interface for desktop and mobile.

> **Traffic and incident data:** Live traffic checks require a TomTom API key. The selected travel time is used as an input to the local model; it does not request historical or forecast traffic from TomTom. The app does not have a verified incident-news feed and cannot confirm accidents.

## Requirements

- Python 3.10 or newer
- A TomTom Traffic API key (optional; required only for live traffic checks)

## Installation

From the project directory, create and activate a virtual environment, then install the dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

On macOS or Linux, activate the environment with:

```bash
source .venv/bin/activate
```

## Configuration

Live traffic is optional. To enable it:

1. Copy `.env.example` to `.env` in the same directory as `predict.py`.
2. Replace the example value with your TomTom Traffic API key:

   ```text
   TOMTOM_API_KEY=your_tomtom_api_key
   ```

Keep `.env` private; it is excluded from Git. Alternatively, set `TOMTOM_API_KEY` in the server environment. Without a key, destination search and route planning remain available, but traffic checks will return a setup message.

## Run the application

```bash
python predict.py
```

Then open <http://127.0.0.1:5000/> in your browser. The development server binds to `127.0.0.1` by default. You can change its port with the `PORT` environment variable.

## Pages and API

| Path | Description |
| --- | --- |
| `/` | Home page |
| `/traffic_prediction` | Route planning and map-based traffic lookup |
| `/accident_info` | Search for and pin a location; provides incident-data guidance |
| `POST /api/geocode` | Geocode a destination. JSON body: `{"destination":"Kanpur, India"}` |
| `POST /api/traffic` | Get a traffic reading and density prediction. JSON body: `{"latitude":26.45,"longitude":80.35,"time":"09:30"}`; `time` is optional |

The API endpoints return JSON with a `success` field. Traffic lookup requires `TOMTOM_API_KEY`; invalid coordinates or time values are rejected.

## Data and privacy

- Browser location is accessed only when the user grants permission. A starting point can instead be selected on the map.
- Destination searches are sent to OpenStreetMap Nominatim.
- Route requests and map tiles rely on external map services.
- When a user requests traffic at a map point and a TomTom key is configured, that location is sent to TomTom by the Flask server.
- The application does not store searches or map clicks.

Availability and terms of external services apply. Do not use this application as an emergency service or as confirmation of an accident.

## Project structure

```text
predict.py                 Flask application and traffic prediction API
models/                    Local KNN model and weekday label encoder
templates/                 Jinja HTML pages
static/                    CSS and browser-side map behavior
.env.example               Optional TomTom API key template
requirements.txt           Python dependencies
```
