"""
============================================================
  LogiRoute AI - GPS & Traffic Simulation Engine
============================================================

Handles the real-time simulation of:
  • GPS dot movement (interpolation along routes)
  • Traffic event injection (Low/Medium/Extreme/Unexpected)
  • Weather zone effects
  • Automatic re-optimization triggers
  • Fleet statistics recalculation

The simulation runs via a /tick endpoint called every 2
seconds by APScheduler. Each tick:
  1. Moves all active drivers along their routes
  2. Checks for traffic impacts on current segments
  3. Triggers LOCAL/GLOBAL reopt when needed
  4. Broadcasts updates via Socket.IO

Traffic Injection Logic:
  - Randomly selects an edge between stops
  - Assigns multiplier based on severity level
  - Stores in Redis for persistence
  - Triggers re-optimization for affected drivers

Re-Optimization Triggers:
  - LOCAL:  Single driver hits traffic > 2.0x multiplier
  - GLOBAL: Zone disruption > 20% deviation across
            multiple drivers, or manual trigger
============================================================
"""

import random
import logging
import time
from datetime import datetime, timezone, timedelta

from vrp_optimizer import (
    haversine,
    interpolate_position,
    interpolate_along_road_path,
    get_osrm_road_path_with_stops,
    local_reopt,
    global_reopt,
    calculate_etas,
)
from xai_engine import (
    classify_traffic,
    explain_reroute,
    explain_traffic_event,
    explain_weather_event,
    explain_local_reopt,
    explain_global_reopt,
)
from tts_engine import generate_voice_alert, get_driver_language

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────
#  GPS MOVEMENT SIMULATION
# ──────────────────────────────────────────────────

def tick_simulation(redis_client, socketio):
    """
    Main simulation tick - called every 2 seconds.

    For each active driver:
      1. Interpolate position toward next stop
      2. Check if stop reached → advance to next
      3. Check traffic on current segment
      4. Trigger reopt if needed
      5. Broadcast GPS update via Socket.IO

    Args:
        redis_client: RedisClient instance for state
        socketio:     SocketIO instance for broadcasting
    """
    # Check if simulation is paused
    if redis_client.is_paused():
        return

    # Get simulation speed multiplier
    speed_mult = redis_client.get_simulation_speed()

    drivers = redis_client.get_all_drivers()
    traffic_edges_list = redis_client.get_all_traffic_edges()

    # Build traffic dict for optimizer
    traffic_dict = {}
    for edge in traffic_edges_list:
        traffic_dict[edge["id"]] = edge.get("multiplier", 1.0)

    # Increment system heartbeat
    redis_client.client.incr("system_ticks")

    tick_data = []

    for driver in drivers:
        driver_id = driver.get("id")
        status = driver.get("status", "idle")

        # Skip idle or completed drivers
        if status not in ("on_route", "delayed"):
            continue

        stop_coords = driver.get("stop_coords", [])
        current_idx = driver.get("current_stop_index", 0)

        if current_idx >= len(stop_coords):
            # All stops delivered!
            driver["status"] = "completed"
            driver["progress"] = 1.0
            redis_client.set_driver(driver_id, driver)
            tick_data.append({
                "driver_id": driver_id,
                "lat": driver["position"][0],
                "lng": driver["position"][1],
                "progress": 1.0,
                "status": "completed"
            })
            continue

        # ── Gather road-path data ──────────────────────
        road_path         = driver.get("road_path", [])
        stop_road_indices = driver.get("stop_road_indices", [])
        use_road_path     = bool(road_path and stop_road_indices)

        if use_road_path:
            # ── ROAD-FOLLOWING GPS MOVEMENT ──────────
            seg_start = stop_road_indices[current_idx - 1] if current_idx > 0 else 0
            seg_end = stop_road_indices[current_idx] if current_idx < len(stop_road_indices) else len(road_path) - 1
            seg_len = max(seg_end - seg_start, 1)

            segment_multiplier = _get_segment_traffic(driver, current_idx, traffic_dict)
            base_step = 0.030
            effective_step = base_step * speed_mult / max(segment_multiplier, 1.0)
            progress = driver.get("progress", 0.0) + effective_step

            if progress >= 1.0:
                progress = 0.0
                driver["current_stop_index"] = current_idx + 1
                driver["position"] = stop_coords[current_idx]
                if current_idx + 1 >= len(stop_coords):
                    driver["status"] = "completed"
                    driver["progress"] = 1.0
                else:
                    driver["progress"] = 0.0
            else:
                road_idx = min(seg_start + int(progress * seg_len), len(road_path) - 1)
                driver["position"] = road_path[road_idx]
                driver["progress"] = round(progress, 4)
        else:
            # ── FALLBACK: straight-line movement ─
            start_pos = driver.get("warehouse", driver["position"]) if current_idx == 0 else stop_coords[current_idx - 1]
            end_pos = stop_coords[current_idx]
            segment_multiplier = _get_segment_traffic(driver, current_idx, traffic_dict)
            base_speed = 0.025 # Fixed: Was 0.0004 (way too slow)
            effective_speed = base_speed * speed_mult / max(segment_multiplier, 1.0)
            progress = driver.get("progress", 0.0) + effective_speed

            if progress >= 1.0:
                progress = 0.0
                driver["current_stop_index"] = current_idx + 1
                driver["position"] = end_pos
                if current_idx + 1 >= len(stop_coords):
                    driver["status"] = "completed"
                else:
                    driver["progress"] = 0.0
            else:
                driver["position"] = interpolate_position(start_pos, end_pos, progress)
                driver["progress"] = round(progress, 4)

        # ── Check if traffic triggers reopt ──
        # Scan future segments for high traffic/weather impact
        future_segments = driver.get("sequence", [])[current_idx:]
        max_future_traffic = 1.0
        future_edge_id = None
        
        for i in range(len(future_segments) - 1):
            eid = f"{future_segments[i]}{future_segments[i+1]}"
            m = float(traffic_dict.get(eid, 1.0))
            if m > max_future_traffic:
                max_future_traffic = m
                future_edge_id = eid

        # Trigger reopt if current OR future segments are blocked (>2.0x)
        trigger_mult = max(segment_multiplier, max_future_traffic)
        lock_id = future_edge_id or f"E{current_idx}"

        if trigger_mult > 2.0 and driver.get("alert_lock") != lock_id:
            _handle_traffic_reopt(driver, driver_id, trigger_mult, current_idx, traffic_dict, redis_client, socketio)
            driver["alert_lock"] = lock_id
        elif trigger_mult <= 1.5:
            # Clear lock if path cleared
            driver["alert_lock"] = None

        # ── Update status based on traffic ──
        if segment_multiplier > 1.5:
            driver["status"] = "delayed"
        elif driver["status"] == "delayed" and segment_multiplier <= 1.5:
            driver["status"] = "on_route"

        # ── Save state ──
        redis_client.set_driver(driver_id, driver)

        # ── Add to batched tick data ──
        tick_data.append({
            "driver_id": driver_id,
            "lat": driver["position"][0],
            "lng": driver["position"][1],
            "progress": driver.get("progress", 0.0),
            "status": driver.get("status", "on_route"),
            "current_stop": driver.get("current_stop_index", 0),
            "total_stops": len(stop_coords)
        })

    # ── Broadcast GPS updates (single batch) ──
    if tick_data:
        socketio.emit("gps_batch_update", tick_data)

    # ── Update and broadcast fleet stats ──
    stats = redis_client.update_fleet_stats()
    socketio.emit("fleet_stats", stats)


def _get_segment_traffic(
    driver: dict,
    current_idx: int,
    traffic_dict: dict
) -> float:
    """
    Get traffic multiplier for driver's current road segment.

    Checks all traffic edges to find one matching the
    driver's current movement segment.

    Args:
        driver:       Driver state dict
        current_idx:  Current stop index
        traffic_dict: Dict of {edge_id: multiplier}

    Returns:
        Traffic multiplier (1.0 = no traffic)
    """
    sequence = driver.get("sequence", [])
    if not sequence or not traffic_dict:
        return 1.0

    # Build possible edge IDs for current segment
    if current_idx == 0:
        from_label = "W"
    elif current_idx - 1 < len(sequence):
        from_label = sequence[current_idx - 1]
    else:
        return 1.0

    if current_idx < len(sequence):
        to_label = sequence[current_idx]
    else:
        return 1.0

    # Check both directions
    edge_id = f"{from_label}{to_label}"
    reverse_id = f"{to_label}{from_label}"

    mult = traffic_dict.get(edge_id, traffic_dict.get(reverse_id, 1.0))

    if isinstance(mult, dict):
        return mult.get("multiplier", 1.0)
    return float(mult)


def _handle_traffic_reopt(
    driver: dict,
    driver_id: str,
    multiplier: float,
    current_idx: int,
    traffic_dict: dict,
    redis_client,
    socketio
):
    """
    Handle traffic-triggered re-optimization.

    Decision tree:
      1. Try LOCAL reopt first (fast, single driver)
      2. If still bad (>3.5x), escalate to GLOBAL reopt

    Args:
        driver:       Driver state dict
        driver_id:    Driver identifier
        multiplier:   Traffic multiplier on current segment
        current_idx:  Current stop index
        traffic_dict: All traffic conditions
        redis_client: Redis client for state
        socketio:     Socket.IO for broadcasting
    """
    sequence = driver.get("sequence", [])
    old_route = sequence[current_idx:] if current_idx < len(sequence) else []

    # ── Step 1: LOCAL Re-Optimization ──
    logger.info(
        f"⚡ Triggering LOCAL reopt for Driver #{driver_id} "
        f"(traffic: {multiplier:.1f}x)"
    )

    reopt_result = local_reopt(driver, traffic_dict)

    if reopt_result.get("reoptimized"):
        new_route = reopt_result["new_sequence"]
        compute_time = reopt_result["compute_time"]

        # Update driver state with new route
        driver["stops"] = (
            driver.get("stops", [])[:current_idx] +
            reopt_result["stops"]
        )
        driver["stop_coords"] = (
            driver.get("stop_coords", [])[:current_idx] +
            reopt_result["stop_coords"]
        )
        driver["sequence"] = (
            driver.get("sequence", [])[:current_idx] +
            reopt_result["new_sequence"]
        )
        driver["etas"] = reopt_result["new_etas"]
        
        # Apply NEW ROAD PATH geometry
        driver["road_path"] = reopt_result.get("road_path", [])
        driver["stop_road_indices"] = reopt_result.get("stop_road_indices", [])
        driver["progress"] = 0.0 # Reset progress for fresh start on new path
        
        # Mark as handled to prevent audio/reopt loop
        driver["alert_lock"] = f"E{current_idx}" 

        # Calculate delay saved (rough estimate)
        delay_saved = (multiplier - 1.0) * 3  # minutes

        # Generate X-AI explanation
        edge_id = ""
        if current_idx > 0 and current_idx - 1 < len(sequence):
            from_label = sequence[current_idx - 1] if current_idx > 0 else "W"
            to_label = sequence[current_idx] if current_idx < len(sequence) else "?"
            edge_id = f"{from_label}{to_label}"

        xai_alert = explain_reroute(
            driver_id=driver_id,
            edge_id=edge_id,
            multiplier=multiplier,
            old_route=old_route,
            new_route=new_route,
            delay_saved=delay_saved,
            eta_change=delay_saved * 0.5,
            reopt_type="LOCAL"
        )

        # Broadcast alerts with voice (FORCE ENGLISH ONLY)
        voice = generate_voice_alert(
            xai_alert["message"],
            target_lang="en" 
        )
        xai_alert["message_translated"] = voice["text_translated"]
        xai_alert["audio_base64"] = voice["audio_base64"]
        xai_alert["language"] = voice["language"]
        xai_alert["language_name"] = voice["language_name"]
        xai_alert["type"] = "traffic_reroute"

        socketio.emit("xai_alert", xai_alert)
        socketio.emit("route_updated", {
            "driver_id": driver_id,
            "new_route": driver["stop_coords"], 
            "stops": driver["stops"], # Critical for Sidebar labels
            "road_path": driver["road_path"],
            "etas": driver["etas"],
            "sequence": driver["sequence"],
            "reopt_type": "LOCAL"
        }) 
        
        # Still broadcast route_updated to manager hub (everyone)
        # This was redundant since we now broadcast once to everyone above
        pass

        local_explain = explain_local_reopt(
            driver_id,
            len(reopt_result["stops"]),
            compute_time
        )
        logger.info(local_explain)

    # ── Step 2: Escalate to GLOBAL if still severe ──
    if multiplier > 3.5:
        logger.info(
            f"🌐 Escalating to GLOBAL reopt (traffic: {multiplier:.1f}x)"
        )

        all_drivers = redis_client.get_all_drivers()
        global_result = global_reopt(
            all_drivers,
            traffic_dict,
            n_clusters=3
        )

        if global_result["affected_drivers"]:
            # Update all affected drivers
            for did, result in global_result["results"].items():
                d = redis_client.get_driver(did)
                if d:
                    cidx = d.get("current_stop_index", 0)
                    d["stops"] = (
                        d.get("stops", [])[:cidx] + result["stops"]
                    )
                    d["stop_coords"] = (
                        d.get("stop_coords", [])[:cidx] +
                        result["stop_coords"]
                    )
                    d["sequence"] = (
                        d.get("sequence", [])[:cidx] +
                        result["new_sequence"]
                    )
                    d["etas"] = result["new_etas"]
                    redis_client.set_driver(did, d)

                    socketio.emit("route_updated", {
                        "driver_id": did,
                        "new_route": result["stop_coords"],
                        "stops": result["stops"],
                        "road_path": result["road_path"],
                        "etas": result["new_etas"],
                        "sequence": result["new_sequence"],
                        "reopt_type": "GLOBAL"
                    }) 

            global_alert = explain_global_reopt(
                zone="city",
                drivers_affected=len(global_result["affected_drivers"]),
                clusters=global_result["clusters"],
                compute_time=global_result["compute_time"]
            )
            
            # Add voice and broadcast
            voice = generate_voice_alert(global_alert["message"], target_lang="en")
            global_alert["audio_base64"] = voice["audio_base64"]
            
            # Broadcast to manager hub and all affected drivers
            socketio.emit("xai_alert", global_alert)
            logger.info(f"🌐 Global X-AI Alert: {global_alert['message']}")


# ──────────────────────────────────────────────────
#  TRAFFIC INJECTION
# ──────────────────────────────────────────────────

# Traffic level → multiplier ranges
TRAFFIC_LEVELS = {
    "LOW": (1.2, 1.5),
    "MEDIUM": (1.6, 2.5),
    "EXTREME": (2.6, 4.0),
    "UNEXPECTED": (4.1, 6.0)
}


def inject_traffic(
    redis_client,
    level: str = "EXTREME",
    driver_id: str = None,
    reason: str = "congestion"
) -> dict:
    """
    Inject a traffic event into the simulation.

    If driver_id is specified, creates traffic on one of
    that driver's route segments. Otherwise, creates traffic
    on a random active segment.

    Args:
        redis_client: RedisClient instance
        level:        "LOW" | "MEDIUM" | "EXTREME" | "UNEXPECTED"
        driver_id:    Optional specific driver to affect
        reason:       Traffic cause description

    Returns:
        dict with edge_id, multiplier, level, xai_reason
    """
    level = level.upper()
    if level not in TRAFFIC_LEVELS:
        level = "EXTREME"

    # Calculate multiplier
    low, high = TRAFFIC_LEVELS[level]
    multiplier = round(random.uniform(low, high), 1)

    # Find an edge to apply traffic to
    edge_info = _find_traffic_edge_with_coords(redis_client, driver_id)
    edge_id = edge_info["id"]
    coords = edge_info["coords"]

    # Store in Redis
    edge_data = {
        "multiplier": multiplier,
        "level": level,
        "reason": reason,
        "coords": coords,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }
    redis_client.set_traffic_edge(edge_id, edge_data)

    # Generate X-AI explanation
    xai_result = explain_traffic_event(edge_id, multiplier, reason)
    xai_result["coords"] = coords # Pass to frontend

    logger.info(
        f"🚦 Traffic injected: {edge_id} → {level} "
        f"({multiplier}x) - {reason}"
    )

    return xai_result


def _find_traffic_edge_with_coords(redis_client, driver_id: str = None) -> dict:
    """
    Find an appropriate edge and its coordinates.
    """
    if driver_id:
        driver = redis_client.get_driver(driver_id)
        if driver:
            sequence = driver.get("sequence", [])
            road_path = driver.get("road_path", [])
            stop_road_indices = driver.get("stop_road_indices", [])
            
            if len(sequence) >= 2:
                idx = random.randint(0, len(sequence) - 2)
                edge_id = f"{sequence[idx]}{sequence[idx + 1]}"
                
                # Try to get high-fidelity road path
                if road_path and stop_road_indices:
                    start_idx = stop_road_indices[idx]
                    end_idx = stop_road_indices[idx+1]
                    coords = road_path[start_idx:end_idx+1]
                    return {"id": edge_id, "coords": coords}
                
                # Fallback to straight line stops
                stop_coords = driver.get("stop_coords", [])
                if len(stop_coords) > idx + 1:
                    return {"id": edge_id, "coords": [stop_coords[idx], stop_coords[idx+1]]}

    # Pick from any active driver
    drivers = redis_client.get_all_drivers()
    active = [
        d for d in drivers
        if d.get("status") in ("on_route", "delayed")
        and len(d.get("sequence", [])) >= 2
    ]

    if active:
        driver = random.choice(active)
        sequence = driver["sequence"]
        road_path = driver.get("road_path", [])
        stop_road_indices = driver.get("stop_road_indices", [])
        idx = random.randint(0, len(sequence) - 2)
        edge_id = f"{sequence[idx]}{sequence[idx + 1]}"
        
        if road_path and stop_road_indices:
            start_idx = stop_road_indices[idx]
            end_idx = stop_road_indices[idx+1]
            coords = road_path[start_idx:end_idx+1]
            return {"id": edge_id, "coords": coords}
        
        stop_coords = driver.get("stop_coords", [])
        return {"id": edge_id, "coords": [stop_coords[idx], stop_coords[idx+1]]}

    # Total fallback
    return {"id": "RANDOM", "coords": [[10.79, 78.70], [10.80, 78.71]]}


# ──────────────────────────────────────────────────
#  WEATHER SIMULATION
# ──────────────────────────────────────────────────

def inject_weather(
    redis_client,
    multiplier: float = 1.8,
    zone: str = "north"
) -> dict:
    """
    Apply weather effects to a zone.

    Creates traffic edges for all segments in the zone
    with the specified weather multiplier.

    Zones (Tiruchirappalli):
      - "north": lat > 10.80
      - "south": lat < 10.78
      - "east":  lng > 78.72
      - "west":  lng < 78.70
      - "all":   entire city

    Args:
        redis_client: RedisClient instance
        multiplier:   Weather delay factor (e.g., 1.8 for rain)
        zone:         Zone name

    Returns:
        dict with applied count and xai explanation
    """
    drivers = redis_client.get_all_drivers()
    affected_edges = set()

    affected_coords = []

    for driver in drivers:
        stop_coords = driver.get("stop_coords", [])
        sequence = driver.get("sequence", [])
        road_path = driver.get("road_path", [])
        stop_road_indices = driver.get("stop_road_indices", [])

        for i in range(len(sequence) - 1):
            if i < len(stop_coords):
                coord = stop_coords[i]

                # Check if coordinate is in the specified zone
                in_zone = _is_in_zone(coord, zone)

                if in_zone:
                    edge_id = f"{sequence[i]}{sequence[i + 1]}"
                    
                    # Collect coordinates for visualization
                    if road_path and stop_road_indices and i+1 < len(stop_road_indices):
                        s_idx = stop_road_indices[i]
                        e_idx = stop_road_indices[i+1]
                        affected_coords.extend(road_path[s_idx:e_idx+1])
                    else:
                        affected_coords.extend([stop_coords[i], stop_coords[i+1]])

                    if edge_id not in affected_edges:
                        edge_data = {
                            "multiplier": multiplier,
                            "level": classify_traffic(multiplier)["level"],
                            "reason": "weather",
                            "timestamp": datetime.now(
                                timezone.utc
                            ).isoformat()
                        }
                        redis_client.set_traffic_edge(edge_id, edge_data)
                        affected_edges.add(edge_id)

    result = explain_weather_event(multiplier, zone, len(affected_edges))
    result["coords"] = affected_coords # List of coords to highlight
    
    # Identify unique drivers affected
    affected_driver_ids = list(set(d.get("id") for d in drivers if any(_is_in_zone(c, zone) for c in d.get("stop_coords", []))))
    result["affected_drivers"] = affected_driver_ids

    logger.info(
        f"🌧️ Weather applied: {zone} zone, "
        f"{multiplier}x, {len(affected_edges)} edges. {len(affected_driver_ids)} drivers affected."
    )

    return result


def _is_in_zone(coord: list, zone: str) -> bool:
    """
    Check if a coordinate falls within a named zone.

    Args:
        coord: [lat, lng]
        zone:  Zone name

    Returns:
        True if coordinate is in the zone
    """
    lat, lng = coord[0], coord[1]

    zones = {
        "north": lambda: lat > 10.80,
        "south": lambda: lat < 10.78,
        "east": lambda: lng > 78.72,
        "west": lambda: lng < 78.70,
        "all": lambda: True,
        "central": lambda: 10.78 <= lat <= 10.82 and 78.68 <= lng <= 78.73
    }

    checker = zones.get(zone.lower(), lambda: True)
    return checker()


# ──────────────────────────────────────────────────
#  DRIVER TELEPORTATION (Demo utility)
# ──────────────────────────────────────────────────

def teleport_driver(
    redis_client,
    driver_id: str,
    target_stop: int
) -> dict:
    """
    Teleport a driver to a specific stop (for demo purposes).

    Instantly moves the driver to the Nth stop in their route,
    updating all state accordingly.

    Args:
        redis_client: RedisClient instance
        driver_id:    Driver identifier
        target_stop:  Stop index to teleport to (1-indexed)

    Returns:
        dict with success status and new position
    """
    driver = redis_client.get_driver(driver_id)
    if not driver:
        return {"success": False, "error": "Driver not found"}

    stop_coords = driver.get("stop_coords", [])
    target_idx = target_stop - 1  # Convert to 0-indexed

    if target_idx < 0 or target_idx >= len(stop_coords):
        return {
            "success": False,
            "error": f"Invalid stop index. Must be 1-{len(stop_coords)}"
        }

    # Teleport!
    driver["position"] = stop_coords[target_idx]
    driver["current_stop_index"] = target_idx + 1
    driver["progress"] = 0.0

    # Check if all stops done
    if target_idx + 1 >= len(stop_coords):
        driver["status"] = "completed"

    redis_client.set_driver(driver_id, driver)

    logger.info(
        f"⚡ Driver #{driver_id} teleported to stop {target_stop}"
    )

    return {
        "success": True,
        "driver_id": driver_id,
        "new_position": stop_coords[target_idx],
        "current_stop": target_idx + 1,
        "total_stops": len(stop_coords)
    }
