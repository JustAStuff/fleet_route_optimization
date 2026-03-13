"""
============================================================
  LogiRoute AI - Main Flask Application
============================================================

  ██╗      ██████╗  ██████╗ ██╗██████╗  ██████╗ ██╗   ██╗████████╗███████╗
  ██║     ██╔═══██╗██╔════╝ ██║██╔══██╗██╔═══██╗██║   ██║╚══██╔══╝██╔════╝
  ██║     ██║   ██║██║  ███╗██║██████╔╝██║   ██║██║   ██║   ██║   █████╗
  ██║     ██║   ██║██║   ██║██║██╔══██╗██║   ██║██║   ██║   ██║   ██╔══╝
  ███████╗╚██████╔╝╚██████╔╝██║██║  ██║╚██████╔╝╚██████╔╝   ██║   ███████╗
  ╚══════╝ ╚═════╝  ╚═════╝ ╚═╝╚═╝  ╚═╝ ╚═════╝  ╚═════╝    ╚═╝   ╚══════╝

  Dynamic Fleet Optimization Backend
  Flask + Socket.IO + Redis + NetworkX

  REST Endpoints:
    POST /driver/<id>/route    → Optimize 5 addresses → return route + ETAs
    POST /simulate/traffic     → Create traffic jam (4 severity levels)
    POST /simulate/new_order   → Add delivery to running route
    POST /simulate/weather     → Apply weather delay to zone
    GET  /drivers              → Live status of all 10 drivers
    GET  /traffic_edges        → Current traffic conditions
    GET  /tick                 → Manual simulation tick (debug)

  Socket.IO Events:
    Client → Server:
      "driver_input"    → Set route for a driver
      "create_traffic"  → Inject traffic event
      "new_order"       → Add delivery mid-route
      "teleport_driver" → Jump driver to stop (demo)
      "set_speed"       → Change simulation speed
      "pause"           → Pause/resume simulation
      "reset"           → Reset all state

    Server → All Clients:
      "gps_update"      → Live GPS position updates
      "traffic_update"  → Traffic edge changes
      "xai_alert"       → AI explanation alerts
      "fleet_stats"     → Aggregate fleet metrics
      "route_updated"   → Route change notifications

  Deployment:
    docker-compose up  →  Flask:8080 + Redis:6379
============================================================
"""

import os
import json
import logging
import eventlet

# Monkey-patch MUST be first (before any other imports)
eventlet.monkey_patch()

from flask import Flask, request, jsonify
from flask_socketio import SocketIO, emit
from flask_cors import CORS
from apscheduler.schedulers.background import BackgroundScheduler

from redis_client import RedisClient
from vrp_optimizer import optimize_route, insert_new_order, local_reopt
from simulation import (
    tick_simulation,
    inject_traffic,
    inject_weather,
    teleport_driver,
)
from xai_engine import (
    classify_traffic,
    explain_initial_route,
    explain_new_order,
    explain_fleet_status,
)
from tts_engine import (
    generate_voice_alert,
    get_driver_language,
    set_driver_language,
    list_languages,
    get_template_voice,
)

# ──────────────────────────────────────────────────
#  LOGGING CONFIGURATION
# ──────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S"
)
logger = logging.getLogger("LogiRoute")

# ──────────────────────────────────────────────────
#  FLASK + SOCKET.IO INITIALIZATION
# ──────────────────────────────────────────────────

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get(
    "SECRET_KEY", "logiroute-ai-secret-key-2026"
)

# CORS: Allow all origins (required for Flutter Web + HTML frontends)
CORS(app, resources={r"/*": {"origins": "*"}})

# Socket.IO with eventlet async mode
socketio = SocketIO(
    app,
    cors_allowed_origins="*",
    async_mode="eventlet",
    ping_timeout=60,
    ping_interval=25,
    logger=False,
    engineio_logger=False
)

@socketio.on("join")
def on_join(data):
    """Client joins a specific room (e.g., driver_001)."""
    room = data.get("room")
    if room:
        import flask_socketio
        flask_socketio.join_room(room)
        logger.info(f"👤 Socket {request.sid} joined room: {room}")

@socketio.on("leave")
def on_leave(data):
    """Client leaves a specific room."""
    room = data.get("room")
    if room:
        import flask_socketio
        flask_socketio.leave_room(room)
        logger.info(f"👤 Socket {request.sid} left room: {room}")

# ──────────────────────────────────────────────────
#  REDIS CLIENT
# ──────────────────────────────────────────────────

REDIS_HOST = os.environ.get("REDIS_HOST", "localhost")
REDIS_PORT = int(os.environ.get("REDIS_PORT", 6379))

redis_store = RedisClient(host=REDIS_HOST, port=REDIS_PORT)

# ──────────────────────────────────────────────────
#  APSCHEDULER - GPS Tick every 2 seconds
# ──────────────────────────────────────────────────

scheduler = BackgroundScheduler(daemon=True)


def scheduled_tick():
    """Background tick executed every 2 seconds."""
    try:
        tick_simulation(redis_store, socketio)
    except Exception as e:
        logger.error(f"❌ Tick error: {e}")


# ══════════════════════════════════════════════════
#  REST API ENDPOINTS
# ══════════════════════════════════════════════════

# ──────────────────────────────────────────────────
#  1. POST /driver/<id>/route
#     Optimize addresses → Return route + ETAs
# ──────────────────────────────────────────────────

@app.route("/driver/<driver_id>/route", methods=["POST"])
def plan_driver_route(driver_id):
    """
    Plan an optimized route for a specific driver.

    Request Body:
        {
            "addresses": ["Anna Nagar Shop", "Gandhi Road", ...]
        }

    Response:
        {
            "optimized_route": [[lat, lng], ...],
            "sequence": ["P3", "P1", "P5"],
            "etas": ["12:15", "12:30", "12:45"],
            "total_distance": 18.5,
            "xai_explanation": "Optimized for 23% shorter..."
        }

    Process:
        1. Validate driver exists
        2. Geocode all addresses (Nominatim)
        3. Build distance graph (NetworkX)
        4. Solve TSP (nearest-neighbor + 2-opt)
        5. Calculate ETAs
        6. Store route in Redis
        7. Broadcast route_updated via Socket.IO
    """
    try:
        data = request.get_json()
        addresses = data.get("addresses", [])

        if not addresses:
            return jsonify({"error": "No addresses provided"}), 400

        # Get driver's warehouse location
        driver = redis_store.get_driver(driver_id)
        if not driver:
            return jsonify({"error": f"Driver {driver_id} not found"}), 404

        warehouse = driver.get("warehouse", [10.7905, 78.7047])

        # Get current traffic conditions for optimization
        traffic_edges = {}
        for edge in redis_store.get_all_traffic_edges():
            traffic_edges[edge["id"]] = edge.get("multiplier", 1.0)

        # Run the optimization!
        result = optimize_route(warehouse, addresses, traffic_edges)

        # Update driver state in Redis
        driver["route"] = result["optimized_route"]
        driver["route_coords"] = result["optimized_route"]
        driver["road_path"] = result.get("road_path", result["optimized_route"])
        driver["stop_road_indices"] = result.get("stop_road_indices", [])
        driver["stop_coords"] = result["stop_coords"]
        driver["stops"] = result["stops"]
        driver["sequence"] = result["sequence"]
        driver["etas"] = result["etas"]
        driver["total_distance"] = result["total_distance"]
        driver["status"] = "on_route"
        driver["progress"] = 0.0
        driver["current_stop_index"] = 0
        driver["position"] = warehouse  # Start from warehouse
        driver["original_route"] = result["sequence"].copy()

        redis_store.set_driver(driver_id, driver)

        # Broadcast route update to specific room AND managers (global)
        room_name = f"driver_{driver_id}"
        update_data = {
            "driver_id": driver_id,
            "new_route": result["optimized_route"],
            "road_path": result.get("road_path", result["optimized_route"]),
            "etas": result["etas"],
            "sequence": result["sequence"],
            "total_distance": result["total_distance"],
            "reopt_type": "INITIAL"
        }
        socketio.emit("route_updated", update_data, room=room_name)
        socketio.emit("route_updated", update_data) # Global for Manager dashboard

        # 🔊 Generate voice alert for the driver in their room
        driver_lang = get_driver_language(redis_store, driver_id)
        voice = generate_voice_alert(
            result["xai_explanation"],
            target_lang=driver_lang
        )
        socketio.emit("xai_alert", {
            "driver_id": driver_id,
            "message": result["xai_explanation"],
            "message_translated": voice["text_translated"],
            "audio_base64": voice["audio_base64"],
            "language": voice["language"],
            "language_name": voice["language_name"],
            "type": "route_optimized"
        }, room=room_name)

        logger.info(
            f"✅ Route planned for Driver #{driver_id}: "
            f"{len(addresses)} stops, {result['total_distance']:.1f}km"
        )

        return jsonify(result), 200

    except Exception as e:
        logger.error(f"❌ Route planning error: {e}")
        return jsonify({"error": str(e)}), 500


# ──────────────────────────────────────────────────
#  2. POST /simulate/traffic
#     Create traffic jam (Low/Medium/Extreme/Unexpected)
# ──────────────────────────────────────────────────

@app.route("/simulate/traffic", methods=["POST"])
def simulate_traffic():
    """
    Inject a traffic event into the simulation.

    Request Body:
        {
            "level": "EXTREME",      // LOW | MEDIUM | EXTREME | UNEXPECTED
            "driver_id": null,       // Optional: specific driver to affect
            "reason": "congestion"   // Optional: cause of traffic
        }

    Response:
        {
            "edge": "P2P3",
            "multiplier": 3.2,
            "level": "EXTREME",
            "xai_reason": "Heavy traffic jam detected..."
        }
    """
    try:
        data = request.get_json() or {}
        # Support both 'level' and 'severity' from different frontend components
        level = data.get("level", data.get("severity", "EXTREME"))
        driver_id = data.get("driver_id")
        reason = data.get("reason", "congestion")

        result = inject_traffic(redis_store, level, driver_id, reason)

        # Broadcast traffic update (Global so all maps show the incident)
        socketio.emit("traffic_update", {
            "edge_id": result["edge"],
            "multiplier": result["multiplier"],
            "level": result["level"],
            "color": result["color"],
            "xai_reason": result["xai_reason"],
            "coords": result.get("coords", [])
        })

        # 🔊 Voice alert for traffic
        voice = generate_voice_alert(result["xai_reason"], target_lang="en")
        alert_payload = {
            "driver_id": driver_id or "all",
            "message": result["xai_reason"],
            "message_translated": voice["text_translated"],
            "audio_base64": voice["audio_base64"],
            "language": voice["language"],
            "language_name": voice["language_name"],
            "type": "traffic_alert",
            "severity": result["level"]
        }
        socketio.emit("xai_alert", alert_payload)

        return jsonify(result), 200

    except Exception as e:
        logger.error(f"❌ Traffic simulation error: {e}")
        return jsonify({"error": str(e)}), 500


# ──────────────────────────────────────────────────
#  3. POST /simulate/new_order
#     Add delivery to running route
# ──────────────────────────────────────────────────

@app.route("/simulate/new_order", methods=["POST"])
def simulate_new_order():
    """
    Add a new delivery stop to an active driver's route.

    Request Body:
        {
            "driver_id": "003",
            "address": "New Market Road"
        }

    Response:
        {
            "success": true,
            "new_sequence": ["P4", "P11", "P2"],
            "xai": "New delivery added..."
        }
    """
    try:
        data = request.get_json()
        driver_id = data.get("driver_id")
        address = data.get("address")

        if not driver_id or not address:
            return jsonify({
                "error": "driver_id and address required"
            }), 400

        driver = redis_store.get_driver(driver_id)
        if not driver:
            return jsonify({
                "error": f"Driver {driver_id} not found"
            }), 404

        # Get traffic for optimization
        traffic_dict = {}
        for edge in redis_store.get_all_traffic_edges():
            traffic_dict[edge["id"]] = edge.get("multiplier", 1.0)

        # Insert new order
        result = insert_new_order(driver, address, traffic_dict)

        if result["success"]:
            # Update driver state
            driver["stops"] = result["new_stops"]
            driver["stop_coords"] = result["new_stop_coords"]
            driver["sequence"] = result["new_sequence"]
            driver["etas"] = result["new_etas"]
            driver["road_path"] = result["road_path"]
            driver["stop_road_indices"] = result["stop_road_indices"]
            redis_store.set_driver(driver_id, driver)

            # Generate X-AI explanation
            xai = explain_new_order(
                driver_id, address,
                result["new_sequence"],
                result["position_inserted"]
            )

            # Broadcast updates to driver room and global
            update_pkg = {
                "driver_id": driver_id,
                "new_route": result["new_stop_coords"],
                "road_path": result["road_path"],
                "etas": result["new_etas"],
                "sequence": result["new_sequence"],
                "reopt_type": "NEW_ORDER"
            }
            socketio.emit("route_updated", update_pkg, room=f"driver_{driver_id}")
            socketio.emit("route_updated", update_pkg)

            # 🔊 Voice alert for new order
            driver_lang = get_driver_language(redis_store, driver_id)
            voice = generate_voice_alert(
                xai["xai"],
                target_lang=driver_lang
            )
            socketio.emit("xai_alert", {
                "driver_id": driver_id,
                "message": xai["xai"],
                "message_translated": voice["text_translated"],
                "audio_base64": voice["audio_base64"],
                "language": voice["language"],
                "language_name": voice["language_name"],
                "old_route": driver.get("original_route", []),
                "new_route": result["new_sequence"],
                "type": "new_order"
            }, room=f"driver_{driver_id}")

            return jsonify({
                "success": True,
                "new_sequence": result["new_sequence"],
                "xai": xai["xai"]
            }), 200
        else:
            return jsonify(result), 400

    except Exception as e:
        logger.error(f"❌ New order error: {e}")
        return jsonify({"error": str(e)}), 500


# ──────────────────────────────────────────────────
#  4. POST /simulate/weather
#     Apply weather delay to zone
# ──────────────────────────────────────────────────

@app.route("/simulate/weather", methods=["POST"])
def simulate_weather():
    """
    Apply weather effects to a zone.

    Request Body:
        {
            "multiplier": 1.8,
            "zone": "north"    // north | south | east | west | all
        }

    Response:
        {
            "applied_to": 12,
            "xai": "Rain delay applied to 12 segments..."
        }
    """
    try:
        data = request.get_json() or {}
        multiplier = data.get("multiplier", 1.8)
        zone = data.get("zone", "all")

        result = inject_weather(redis_store, multiplier, zone)

        # Broadcast traffic update for weather edges
        socketio.emit("traffic_update", {
            "edge_id": f"WEATHER_{zone.upper()}",
            "multiplier": multiplier,
            "level": classify_traffic(multiplier)["level"],
            "color": "#3b82f6",  # Blue for weather
            "xai_reason": result["xai"],
            "coords": result.get("coords", [])
        })

        # 🔊 Voice alert for weather (Global)
        voice = generate_voice_alert(result["xai"], target_lang="en")
        socketio.emit("xai_alert", {
            "driver_id": "all",
            "message": result["xai"],
            "message_translated": voice["text_translated"],
            "audio_base64": voice["audio_base64"],
            "type": "weather_alert"
        })

        return jsonify(result), 200

    except Exception as e:
        logger.error(f"❌ Weather simulation error: {e}")
        return jsonify({"error": str(e)}), 500


# ──────────────────────────────────────────────────
#  5. GET /drivers
#     Live status of all 10 drivers
# ──────────────────────────────────────────────────

@app.route("/drivers", methods=["GET"])
def get_drivers():
    """
    Get live status of all drivers.

    Response:
        [
            {
                "id": "001",
                "lat": 10.91,
                "lng": 78.14,
                "progress": 0.35,
                "status": "on_route",
                "current_stop": 2,
                "total_stops": 5,
                "etas": ["12:15", "12:30", ...]
            },
            ...
        ]
    """
    try:
        drivers = redis_store.get_all_drivers()
        response = []

        for d in drivers:
            pos = d.get("position", [0, 0])
            response.append({
                "id": d.get("id"),
                "lat": pos[0] if len(pos) > 0 else 0,
                "lng": pos[1] if len(pos) > 1 else 0,
                "progress": d.get("progress", 0),
                "status": d.get("status", "idle"),
                "current_stop": d.get("current_stop_index", 0),
                "total_stops": len(d.get("stop_coords", [])),
                "etas": d.get("etas", []),
                "stops": d.get("stops", []),
                "sequence": d.get("sequence", []),
                "stop_coords": d.get("stop_coords", []),
                "route": d.get("route_coords", []),
                # 🛣️ include dense road geometry — frontend uses this for polylines
                "road_path": d.get("road_path", []),
                "warehouse": d.get("warehouse", []),
                "total_distance": d.get("total_distance", 0)
            })

        return jsonify(response), 200

    except Exception as e:
        logger.error(f"❌ Get drivers error: {e}")
        return jsonify({"error": str(e)}), 500


# ──────────────────────────────────────────────────
#  6. GET /traffic_edges
#     Current traffic conditions
# ──────────────────────────────────────────────────

@app.route("/traffic_edges", methods=["GET"])
def get_traffic_edges():
    """
    Get all active traffic conditions.

    Response:
        [
            {
                "id": "P2P3",
                "multiplier": 3.2,
                "level": "EXTREME",
                "reason": "congestion"
            },
            ...
        ]
    """
    try:
        edges = redis_store.get_all_traffic_edges()
        return jsonify(edges), 200
    except Exception as e:
        logger.error(f"❌ Get traffic edges error: {e}")
        return jsonify({"error": str(e)}), 500


# ──────────────────────────────────────────────────
#  7. GET /tick
#     Manual simulation tick (debug / APScheduler fallback)
# ──────────────────────────────────────────────────

@app.route("/tick", methods=["GET"])
def manual_tick():
    """
    Trigger a single simulation tick manually.

    Used for debugging or as APScheduler fallback.
    In production, ticks run automatically every 2 seconds.

    Response:
        {"status": "tick completed", "paused": false}
    """
    try:
        tick_simulation(redis_store, socketio)
        return jsonify({
            "status": "tick completed",
            "paused": redis_store.is_paused(),
            "speed": redis_store.get_simulation_speed()
        }), 200
    except Exception as e:
        logger.error(f"❌ Manual tick error: {e}")
        return jsonify({"error": str(e)}), 500


# ──────────────────────────────────────────────────
#  8. GET /fleet_stats
#     Aggregate fleet metrics
# ──────────────────────────────────────────────────

@app.route("/fleet_stats", methods=["GET"])
def get_fleet_stats():
    """
    Get aggregate fleet statistics.

    Response:
        {
            "on_time": 8,
            "delayed": 2,
            "critical": 0,
            "success_rate": 0.92,
            "avg_delay": "1.2min"
        }
    """
    try:
        stats = redis_store.update_fleet_stats()
        return jsonify(stats), 200
    except Exception as e:
        logger.error(f"❌ Fleet stats error: {e}")
        return jsonify({"error": str(e)}), 500


# ──────────────────────────────────────────────────
#  9. POST /reset
#     Reset all simulation state
# ──────────────────────────────────────────────────

@app.route("/reset", methods=["POST"])
def reset_simulation():
    """
    Reset all simulation state to defaults.

    Clears all driver routes, traffic edges, and stats.
    Re-initializes 10 default drivers at their warehouses.
    """
    try:
        redis_store.flush_all()
        redis_store.init_default_drivers(10)
        redis_store.set_simulation_speed(1.0)
        redis_store.set_paused(False)

        logger.info("🔄 Simulation reset to defaults")
        socketio.emit("fleet_stats", redis_store.get_fleet_stats())

        return jsonify({
            "status": "reset complete",
            "drivers": 10
        }), 200

    except Exception as e:
        logger.error(f"❌ Reset error: {e}")
        return jsonify({"error": str(e)}), 500


# ──────────────────────────────────────────────────
#  HEALTH CHECK
# ──────────────────────────────────────────────────

@app.route("/health", methods=["GET"])
def health_check():
    """Health check endpoint for monitoring."""
    redis_ok = redis_store.ping()
    return jsonify({
        "status": "healthy" if redis_ok else "degraded",
        "redis": "connected" if redis_ok else "disconnected",
        "version": "1.0.0",
        "service": "LogiRoute AI Backend"
    }), 200 if redis_ok else 503


@app.route("/", methods=["GET"])
def index():
    """Root endpoint - API info."""
    return jsonify({
        "service": "LogiRoute AI Backend",
        "version": "1.0.0",
        "description": "Dynamic Fleet Optimization with X-AI Voice Explanations",
        "features": [
            "🔊 Voice alerts (gTTS) in 10 languages",
            "🌐 Tamil, Hindi, Telugu, Kannada, Malayalam + more",
            "🗺️ Leaflet.js + OSM compatible coordinates",
            "⚡ Local + Global re-optimization",
            "📡 Real-time Socket.IO broadcasting"
        ],
        "endpoints": {
            "POST /driver/<id>/route": "Plan optimized route",
            "POST /simulate/traffic": "Inject traffic event",
            "POST /simulate/new_order": "Add delivery mid-route",
            "POST /simulate/weather": "Apply weather effects",
            "GET /drivers": "All driver statuses",
            "GET /traffic_edges": "Traffic conditions",
            "GET /tick": "Manual simulation tick",
            "GET /fleet_stats": "Fleet statistics",
            "GET /languages": "Supported languages list",
            "POST /driver/<id>/language": "Set driver language",
            "POST /reset": "Reset simulation",
            "GET /health": "Health check"
        },
        "websocket_events": {
            "client_to_server": [
                "driver_input", "create_traffic",
                "new_order", "teleport_driver",
                "set_speed", "pause", "reset",
                "set_language"
            ],
            "server_to_client": [
                "gps_update", "traffic_update",
                "xai_alert (includes audio_base64 for voice playback)",
                "fleet_stats", "route_updated"
            ]
        },
        "xai_alert_format": {
            "driver_id": "001",
            "message": "English text",
            "message_translated": "Translated text (Tamil/Hindi/etc)",
            "audio_base64": "base64 encoded MP3 audio",
            "language": "ta",
            "language_name": "Tamil",
            "type": "traffic_alert | route_optimized | new_order",
            "_frontend_usage": "new Audio('data:audio/mp3;base64,' + audio_base64).play()"
        }
    }), 200


# ══════════════════════════════════════════════════
#  SOCKET.IO EVENT HANDLERS
# ══════════════════════════════════════════════════

@socketio.on("connect")
def handle_connect():
    """Handle new client connection."""
    logger.info(f"🔌 Client connected: {request.sid}")
    # Send current fleet stats on connect
    stats = redis_store.get_fleet_stats()
    emit("fleet_stats", stats)


@socketio.on("disconnect")
def handle_disconnect():
    """Handle client disconnection."""
    logger.info(f"🔌 Client disconnected: {request.sid}")


# ──────────────────────────────────────────────────
#  CLIENT → SERVER: driver_input
# ──────────────────────────────────────────────────

@socketio.on("driver_input")
def handle_driver_input(data):
    """
    Handle route planning request via Socket.IO.

    Data:
        {
            "driver_id": "001",
            "addresses": ["Shop A", "Shop B", ...]
        }

    Emits:
        "route_updated" to all clients
    """
    try:
        driver_id = data.get("driver_id")
        addresses = data.get("addresses", [])

        if not driver_id or not addresses:
            emit("error", {"message": "driver_id and addresses required"})
            return

        driver = redis_store.get_driver(driver_id)
        if not driver:
            emit("error", {"message": f"Driver {driver_id} not found"})
            return

        warehouse = driver.get("warehouse", [10.7905, 78.7047])

        # Get traffic conditions
        traffic_edges = {}
        for edge in redis_store.get_all_traffic_edges():
            traffic_edges[edge["id"]] = edge.get("multiplier", 1.0)

        # Optimize route
        result = optimize_route(warehouse, addresses, traffic_edges)

        # Update driver state
        driver["route"] = result["optimized_route"]
        driver["route_coords"] = result["optimized_route"]
        driver["road_path"] = result.get("road_path", result["optimized_route"])
        driver["stop_road_indices"] = result.get("stop_road_indices", [])
        driver["stop_coords"] = result["stop_coords"]
        driver["stops"] = result["stops"]
        driver["sequence"] = result["sequence"]
        driver["etas"] = result["etas"]
        driver["total_distance"] = result["total_distance"]
        driver["status"] = "on_route"
        driver["progress"] = 0.0
        driver["current_stop_index"] = 0
        driver["position"] = warehouse
        driver["original_route"] = result["sequence"].copy()

        redis_store.set_driver(driver_id, driver)

        # Broadcast to ALL clients with road_path
        socketio.emit("route_updated", {
            "driver_id": driver_id,
            "new_route": result["optimized_route"],
            "road_path": result.get("road_path", result["optimized_route"]),
            "etas": result["etas"],
            "sequence": result["sequence"],
            "total_distance": result["total_distance"],
            "reopt_type": "INITIAL"
        })

        logger.info(f"✅ [WS] Route set for Driver #{driver_id}")

    except Exception as e:
        logger.error(f"❌ [WS] driver_input error: {e}")
        emit("error", {"message": str(e)})


# ──────────────────────────────────────────────────
#  CLIENT → SERVER: create_traffic
# ──────────────────────────────────────────────────

@socketio.on("create_traffic")
def handle_create_traffic(data):
    """
    Handle traffic injection via Socket.IO.
    """
    try:
        level = data.get("level", data.get("severity", "EXTREME"))
        driver_id = data.get("driver_id")
        reason = data.get("reason", "congestion")

        result = inject_traffic(redis_store, level, driver_id, reason)

        # Broadcast traffic update
        # Broadcast traffic update (Global so all maps show the incident)
        socketio.emit("traffic_update", {
            "edge_id": result["edge"],
            "multiplier": result["multiplier"],
            "level": result["level"],
            "color": result["color"],
            "xai_reason": result["xai_reason"],
            "coords": result.get("coords", [])
        })

        # 🔊 Voice alert
        voice = generate_voice_alert(result["xai_reason"])
        alert_payload = {
            "driver_id": driver_id or "all",
            "message": result["xai_reason"],
            "message_translated": voice["text_translated"],
            "audio_base64": voice["audio_base64"],
            "type": "traffic_alert"
        }
        socketio.emit("xai_alert", alert_payload)
        emit("traffic_result", result)

    except Exception as e:
        logger.error(f"❌ [WS] traffic error: {e}")
        emit("error", {"message": str(e)})


@socketio.on("apply_weather")
def handle_apply_weather(data):
    """
    Handle weather injection via Socket.IO.
    """
    try:
        multiplier = data.get("multiplier", 2.0)
        zone = data.get("zone", "all")
        result = inject_weather(redis_store, multiplier, zone)
        
        socketio.emit("weather_update", result)
        emit("weather_result", result)
        logger.info(f"⛈️ [WS] Weather applied to {zone}")
    except Exception as e:
        logger.error(f"❌ [WS] weather error: {e}")
        emit("error", {"message": str(e)})


# ──────────────────────────────────────────────────
#  CLIENT → SERVER: new_order
# ──────────────────────────────────────────────────

@socketio.on("new_order")
def handle_new_order(data):
    """
    Handle new order via Socket.IO.

    Data:
        {
            "driver_id": "003",
            "address": "New Shop"
        }

    Emits:
        "route_updated" + "xai_alert" to all clients
    """
    try:
        driver_id = data.get("driver_id")
        address = data.get("address")

        if not driver_id or not address:
            emit("error", {"message": "driver_id and address required"})
            return

        driver = redis_store.get_driver(driver_id)
        if not driver:
            emit("error", {"message": f"Driver {driver_id} not found"})
            return

        # Get traffic
        traffic_dict = {}
        for edge in redis_store.get_all_traffic_edges():
            traffic_dict[edge["id"]] = edge.get("multiplier", 1.0)

        result = insert_new_order(driver, address, traffic_dict)

        if result["success"]:
            driver["stops"] = result["new_stops"]
            driver["stop_coords"] = result["new_stop_coords"]
            driver["sequence"] = result["new_sequence"]
            driver["etas"] = result["new_etas"]
            redis_store.set_driver(driver_id, driver)

            xai = explain_new_order(
                driver_id, address,
                result["new_sequence"],
                result["position_inserted"]
            )

            socketio.emit("route_updated", {
                "driver_id": driver_id,
                "new_route": (
                    [[driver["position"][0], driver["position"][1]]] +
                    result["new_stop_coords"]
                ),
                "etas": result["new_etas"],
                "sequence": result["new_sequence"],
                "reopt_type": "NEW_ORDER"
            })
            socketio.emit("xai_alert", {
                "driver_id": driver_id,
                "message": xai["xai"],
                "old_route": driver.get("original_route", []),
                "new_route": result["new_sequence"]
            })

            logger.info(f"✅ [WS] New order added for Driver #{driver_id}")

    except Exception as e:
        logger.error(f"❌ [WS] new_order error: {e}")
        emit("error", {"message": str(e)})


# ──────────────────────────────────────────────────
#  CLIENT → SERVER: teleport_driver
# ──────────────────────────────────────────────────

@socketio.on("teleport_driver")
def handle_teleport(data):
    """
    Handle driver teleportation via Socket.IO (demo utility).

    Data:
        {
            "driver_id": "001",
            "target_stop": 3  // 1-indexed
        }

    Emits:
        "gps_update" to all clients
    """
    try:
        driver_id = data.get("driver_id")
        target_stop = data.get("target_stop", 1)

        result = teleport_driver(redis_store, driver_id, target_stop)

        if result["success"]:
            socketio.emit("gps_update", {
                "driver_id": driver_id,
                "lat": result["new_position"][0],
                "lng": result["new_position"][1],
                "progress": 0.0,
                "status": "on_route",
                "current_stop": result["current_stop"],
                "total_stops": result["total_stops"]
            })

        emit("teleport_result", result)
        logger.info(
            f"⚡ [WS] Driver #{driver_id} teleported to "
            f"stop {target_stop}"
        )

    except Exception as e:
        logger.error(f"❌ [WS] teleport error: {e}")
        emit("error", {"message": str(e)})


# ──────────────────────────────────────────────────
#  CLIENT → SERVER: set_speed
# ──────────────────────────────────────────────────

@socketio.on("set_speed")
def handle_set_speed(data):
    """
    Change simulation speed.

    Data:
        {"speed": 5.0}  // 1x, 2x, 5x, 10x
    """
    speed = data.get("speed", 1.0)
    redis_store.set_simulation_speed(float(speed))
    logger.info(f"⏩ Simulation speed set to {speed}x")
    emit("speed_changed", {"speed": speed})


# ──────────────────────────────────────────────────
#  CLIENT → SERVER: pause
# ──────────────────────────────────────────────────

@socketio.on("pause")
def handle_pause(data):
    """
    Pause or resume simulation.

    Data:
        {"paused": true}
    """
    paused = data.get("paused", True)
    redis_store.set_paused(paused)
    state = "paused" if paused else "resumed"
    logger.info(f"⏸️ Simulation {state}")
    socketio.emit("simulation_state", {"paused": paused})


# ──────────────────────────────────────────────────
#  CLIENT → SERVER: reset
# ──────────────────────────────────────────────────

@socketio.on("reset")
def handle_reset(data=None):
    """Reset all simulation state via Socket.IO."""
    redis_store.flush_all()
    redis_store.init_default_drivers(10)
    redis_store.set_simulation_speed(1.0)
    redis_store.set_paused(False)

    logger.info("🔄 [WS] Simulation reset")
    socketio.emit("fleet_stats", redis_store.get_fleet_stats())
    socketio.emit("simulation_state", {"paused": False, "reset": True})


# ──────────────────────────────────────────────────
#  CLIENT → SERVER: set_language
# ──────────────────────────────────────────────────

@socketio.on("set_language")
def handle_set_language(data):
    """
    Set a driver's preferred language for voice alerts.

    Data:
        {
            "driver_id": "001",
            "language": "ta"  // ta, hi, te, kn, ml, en, etc.
        }

    The driver will receive all future X-AI voice alerts
    in their preferred language.
    """
    driver_id = data.get("driver_id")
    lang = data.get("language", "en")

    if not driver_id:
        emit("error", {"message": "driver_id required"})
        return

    success = set_driver_language(redis_store, driver_id, lang)
    if success:
        emit("language_changed", {
            "driver_id": driver_id,
            "language": lang,
            "message": f"Language set to {lang}"
        })
    else:
        emit("error", {
            "message": f"Unsupported language: {lang}. "
                       f"Use: {', '.join(list_languages())}"
        })


# ══════════════════════════════════════════════════
#  LANGUAGE & VOICE REST ENDPOINTS
# ══════════════════════════════════════════════════

@app.route("/languages", methods=["GET"])
def get_languages():
    """
    Get all supported languages for voice alerts.

    Response:
        [
            {"code": "en", "name": "English", "native": "English"},
            {"code": "ta", "name": "Tamil", "native": "தமிழ்"},
            ...
        ]
    """
    return jsonify(list_languages()), 200


@app.route("/driver/<driver_id>/language", methods=["POST"])
def set_language_endpoint(driver_id):
    """
    Set a driver's preferred voice language.

    Request Body:
        {"language": "ta"}

    Response:
        {"success": true, "driver_id": "001", "language": "ta"}
    """
    try:
        data = request.get_json() or {}
        lang = data.get("language", "en")

        driver = redis_store.get_driver(driver_id)
        if not driver:
            return jsonify({"error": f"Driver {driver_id} not found"}), 404

        success = set_driver_language(redis_store, driver_id, lang)
        if success:
            return jsonify({
                "success": True,
                "driver_id": driver_id,
                "language": lang
            }), 200
        else:
            return jsonify({
                "error": f"Unsupported language: {lang}",
                "supported": list_languages()
            }), 400

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/driver/<driver_id>/language", methods=["GET"])
def get_language_endpoint(driver_id):
    """
    Get a driver's current language preference.

    Response:
        {"driver_id": "001", "language": "ta", "language_name": "Tamil"}
    """
    lang = get_driver_language(redis_store, driver_id)
    from tts_engine import SUPPORTED_LANGUAGES
    lang_info = SUPPORTED_LANGUAGES.get(lang, {})
    return jsonify({
        "driver_id": driver_id,
        "language": lang,
        "language_name": lang_info.get("name", "English"),
        "language_native": lang_info.get("native", "English")
    }), 200


# ══════════════════════════════════════════════════
#  APPLICATION STARTUP
# ══════════════════════════════════════════════════

def initialize():
    """
    Initialize the application state.

    Called once on startup:
      1. Test Redis connection
      2. Initialize 10 default drivers
      3. Start APScheduler for GPS ticks
    """
    logger.info("=" * 60)
    logger.info("  LogiRoute AI Backend - Starting...")
    logger.info("=" * 60)

    # Test Redis connection
    if redis_store.ping():
        logger.info("✅ Redis connected successfully")
    else:
        logger.error(
            "❌ Redis connection failed! "
            "Make sure Redis is running on "
            f"{REDIS_HOST}:{REDIS_PORT}"
        )
        logger.info(
            "💡 Start Redis with: docker run -d -p 6379:6379 redis:alpine"
        )

    # Initialize default drivers
    redis_store.init_default_drivers(10)
    redis_store.set_simulation_speed(1.0)
    redis_store.set_paused(False)

    # Start GPS tick scheduler
    scheduler.add_job(
        scheduled_tick,
        "interval",
        seconds=2,
        id="gps_tick",
        replace_existing=True
    )
    scheduler.start()
    logger.info("⏱️ GPS tick scheduler started (every 2 seconds)")

    logger.info("=" * 60)
    logger.info("  🚀 LogiRoute AI Backend Ready!")
    logger.info("  📡 REST API: http://0.0.0.0:8080")
    logger.info("  🔌 Socket.IO: ws://0.0.0.0:8080")
    logger.info("=" * 60)


# ══════════════════════════════════════════════════
#  MAIN ENTRY POINT
# ══════════════════════════════════════════════════

if __name__ == "__main__":
    initialize()
    socketio.run(
        app,
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 8080)),
        debug=False,
        use_reloader=False  # APScheduler doesn't like reloader
    )
