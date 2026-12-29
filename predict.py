"""Flask application for map based traffic exploration."""

from datetime import datetime
import os
from pathlib import Path

import joblib
import requests
from flask import Flask, jsonify, render_template, request
from geopy.geocoders import Nominatim
from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")
app = Flask(__name__)
app.config["JSON_SORT_KEYS"] = False
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024

TRAFFIC_LABELS = {0: "Heavy", 1: "High", 2: "Low", 3: "Normal"}
_model = None
_label_encoder = None


def load_model():
    """Load trusted local model artifacts once, on first prediction."""
    global _model, _label_encoder
    if _model is None:
        model_path = ROOT / "models" / "grid_knearest.pkl"
        encoder_path = ROOT / "models" / "labelenc.pkl"
        if not model_path.is_file() or not encoder_path.is_file():
            raise RuntimeError("Traffic model files are unavailable.")
        _model = joblib.load(model_path)
        _label_encoder = joblib.load(encoder_path)
    return _model, _label_encoder


def valid_coordinates(lat, lng):
    try:
        lat, lng = float(lat), float(lng)
    except (TypeError, ValueError):
        return None
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        return None
    return lat, lng


@app.get("/")
def home_page():
    return render_template("home_page.html")


@app.route("/traffic_prediction", methods=["GET", "POST"])
def traffic_prediction():
    return render_template("traffic_prediction_page.html")


@app.post("/api/traffic")
def traffic_at_point():
    data = request.get_json(silent=True) or {}
    coords = valid_coordinates(data.get("latitude"), data.get("longitude"))
    if coords is None:
        return jsonify(success=False, error="Enter valid map coordinates."), 400
    lat, lng = coords
    selected_time = str(data.get("time", "")).strip()
    try:
        requested_time = datetime.strptime(selected_time, "%H:%M").time() if selected_time else None
    except ValueError:
        return jsonify(success=False, error="Travel time must use the HH:MM format."), 400
    api_key = os.getenv("TOMTOM_API_KEY", "").strip()
    if not api_key:
        return jsonify(success=False, error="Live traffic is not configured. Add TOMTOM_API_KEY to the server environment."), 503
    try:
        response = requests.get(
            "https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/10/json",
            params={"point": f"{lat},{lng}", "key": api_key}, timeout=8,
        )
        response.raise_for_status()
        flow = response.json().get("flowSegmentData", {})
        current_speed = float(flow["currentSpeed"])
        free_flow_speed = float(flow["freeFlowSpeed"])
        if current_speed <= 0 or free_flow_speed <= 0:
            return jsonify(success=False, error="No live traffic reading is available at this point."), 404
    except (requests.RequestException, ValueError, KeyError) as exc:
        app.logger.info("Traffic provider unavailable: %s", exc)
        return jsonify(success=False, error="The live traffic provider is unavailable. Please try again."), 502

    try:
        model, encoder = load_model()
        now = datetime.now()
        weekday = encoder.transform([now.strftime("%A")])[0]
        vehicle_count = max(1, int((free_flow_speed / current_speed) * 100))
        prediction_time = requested_time or now.time()
        features = [[now.day, weekday, vehicle_count // 2, vehicle_count // 6,
                     vehicle_count // 6, vehicle_count // 7, vehicle_count,
                     prediction_time.hour, prediction_time.minute,
                     prediction_time.second]]
        label = int(model.predict(features)[0])
        density = TRAFFIC_LABELS.get(label, "Unknown")
    except Exception:
        app.logger.exception("Traffic model prediction failed")
        return jsonify(success=False, error="Traffic data arrived, but the prediction model could not process it."), 503

    congestion = round(max(0, min(100, (1 - current_speed / free_flow_speed) * 100)))
    return jsonify(success=True, prediction={
        "traffic_density": density,
        "current_speed": round(current_speed, 1),
        "free_flow_speed": round(free_flow_speed, 1),
        "congestion_percent": congestion,
        "observed_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "source": "TomTom live traffic + local KNN model",
    })


@app.post("/api/geocode")
def geocode_destination():
    data = request.get_json(silent=True) or {}
    query = str(data.get("destination", "")).strip()
    if not query or len(query) > 160:
        return jsonify(success=False, error="Enter a destination under 160 characters."), 400
    try:
        result = Nominatim(user_agent="TrafficPrec/1.0 (traffic route planner)").geocode(query, timeout=8)
    except Exception:
        app.logger.exception("Geocoding failed")
        return jsonify(success=False, error="Location search is temporarily unavailable."), 502
    if not result:
        return jsonify(success=False, error="We couldn't find that destination. Try adding a city or region."), 404
    return jsonify(success=True, destination={"name": result.address, "latitude": result.latitude, "longitude": result.longitude})


@app.route("/accident_info", methods=["GET", "POST"])
def accident_info():
    response = None
    dest_coords = None
    location = ""
    if request.method == "POST":
        location = request.form.get("destination", "").strip()[:160]
        if location:
            try:
                result = Nominatim(user_agent="TrafficPrec/1.0 (traffic route planner)").geocode(location, timeout=8)
                if result:
                    dest_coords = {"lat": result.latitude, "lng": result.longitude, "name": result.address}
                    response = ("Location found and pinned on the map. This app has no verified incident-news feed configured, "
                                "so it cannot confirm whether an accident has occurred. Check local traffic authorities for current alerts.")
                else:
                    response = "We couldn't find that destination. Try adding a city or region."
            except Exception:
                app.logger.exception("Incident location lookup failed")
                response = "Location search is temporarily unavailable. Please try again."
        else:
            response = "Enter a location to search."
    return render_template("accident.html", response=response, dest_coords=dest_coords, location=location)


@app.errorhandler(404)
def not_found(_error):
    if request.path.startswith("/api/"):
        return jsonify(success=False, error="Endpoint not found."), 404
    return render_template("home_page.html"), 404


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.getenv("PORT", "5000")), debug=os.getenv("FLASK_DEBUG") == "1")
