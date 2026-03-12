"""
============================================================
  LogiRoute AI - X-AI Explainability Engine
============================================================

Generates human-readable, natural language explanations
for every routing decision and traffic event.

The X-AI engine transforms raw optimization data into
friendly messages that help drivers and managers understand
WHY routes changed, not just WHAT changed.

Traffic Level Mapping:
  1.0x - 1.5x  → LOW        → "Light congestion ahead"
  1.6x - 2.5x  → MEDIUM     → "Moderate traffic detected"
  2.6x - 4.0x  → EXTREME    → "Heavy traffic jam"
  4.1x+        → UNEXPECTED  → "Road closure/blockage detected"

Explanation Types:
  • Route optimization reasons
  • Traffic disruption explanations
  • Re-routing justifications
  • Weather impact descriptions
  • New order insertion explanations
  • Fleet-level optimization summaries
============================================================
"""

import logging
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────
#  TRAFFIC LEVEL CLASSIFICATION
# ──────────────────────────────────────────────────

def classify_traffic(multiplier: float) -> dict:
    """
    Classify a traffic multiplier into a human-readable level.

    Args:
        multiplier: Traffic delay factor (1.0 = normal flow)

    Returns:
        dict with keys:
          - level: str ("LOW" | "MEDIUM" | "EXTREME" | "UNEXPECTED")
          - emoji: str (traffic-related emoji)
          - description: str (human-readable description)
          - color: str (hex color for UI rendering)
          - severity: int (1-4 scale)

    Examples:
        >>> classify_traffic(1.3)
        {"level": "LOW", "emoji": "🟡", ...}
        >>> classify_traffic(3.5)
        {"level": "EXTREME", "emoji": "🔴", ...}
    """
    if multiplier <= 1.0:
        return {
            "level": "CLEAR",
            "emoji": "🟢",
            "description": "Normal traffic flow",
            "color": "#22c55e",
            "severity": 0
        }
    elif multiplier <= 1.5:
        return {
            "level": "LOW",
            "emoji": "🟡",
            "description": "Light congestion ahead",
            "color": "#eab308",
            "severity": 1
        }
    elif multiplier <= 2.5:
        return {
            "level": "MEDIUM",
            "emoji": "🟠",
            "description": "Moderate traffic detected",
            "color": "#f97316",
            "severity": 2
        }
    elif multiplier <= 4.0:
        return {
            "level": "EXTREME",
            "emoji": "🔴",
            "description": "Heavy traffic jam",
            "color": "#ef4444",
            "severity": 3
        }
    else:
        return {
            "level": "UNEXPECTED",
            "emoji": "⛔",
            "description": "Road closure/blockage detected",
            "color": "#7f1d1d",
            "severity": 4
        }


# ──────────────────────────────────────────────────
#  ROUTE OPTIMIZATION EXPLANATIONS
# ──────────────────────────────────────────────────

def explain_initial_route(
    driver_id: str,
    num_stops: int,
    total_distance: float,
    optimization_pct: float
) -> str:
    """
    Generate explanation for initial route optimization.

    Args:
        driver_id:        Driver identifier
        num_stops:        Number of delivery stops
        total_distance:   Total route distance in km
        optimization_pct: Percentage improvement over naive route

    Returns:
        Human-readable explanation string
    """
    return (
        f"📍 Route optimized for Driver #{driver_id}: "
        f"{num_stops} stops over {total_distance:.1f}km. "
        f"Optimized for {optimization_pct:.0f}% shorter distance "
        f"+ time windows. Sequence chosen to minimize total "
        f"travel time while respecting delivery priorities."
    )


def explain_reroute(
    driver_id: str,
    edge_id: str,
    multiplier: float,
    old_route: list,
    new_route: list,
    delay_saved: float,
    eta_change: float,
    reopt_type: str = "LOCAL"
) -> dict:
    """
    Generate detailed explanation for a re-routing decision.

    This is the CORE X-AI function - called whenever a driver's
    route is changed due to traffic or other disruptions.

    Args:
        driver_id:   Driver identifier
        edge_id:     Traffic edge that triggered reroute (e.g., "P2P3")
        multiplier:  Traffic multiplier on the affected edge
        old_route:   Previous stop sequence
        new_route:   Updated stop sequence
        delay_saved: Minutes of delay avoided by rerouting
        eta_change:  Change in ETA (minutes, positive = later)
        reopt_type:  "LOCAL" or "GLOBAL" optimization level

    Returns:
        dict with:
          - driver_id: str
          - message: str (human-readable alert)
          - old_route: list
          - new_route: list
          - delay_saved: float
          - severity: str
          - reopt_type: str
          - timestamp: str (ISO 8601)
    """
    traffic_info = classify_traffic(multiplier)

    # Parse edge ID into readable segment
    if len(edge_id) >= 4:
        from_stop = edge_id[:2]
        to_stop = edge_id[2:]
        segment = f"{from_stop}→{to_stop}"
    else:
        segment = edge_id

    # Build the main message
    eta_str = f"+{eta_change:.0f}min" if eta_change > 0 else f"{eta_change:.0f}min"

    if reopt_type == "LOCAL":
        opt_desc = "Local re-sequencing applied (0.3s)"
    else:
        opt_desc = "Global zone re-optimization applied (3s)"

    message = (
        f"🔄 Route updated for Driver #{driver_id}! "
        f"{traffic_info['emoji']} {traffic_info['level']} traffic "
        f"({multiplier:.1f}x delay) on {segment} segment. "
        f"New ETA: {eta_str}. "
        f"Avoiding {delay_saved:.0f}-minute jam ahead. "
        f"{opt_desc}."
    )

    logger.info(f"X-AI Alert: {message}")

    return {
        "driver_id": driver_id,
        "message": message,
        "old_route": old_route,
        "new_route": new_route,
        "delay_saved": delay_saved,
        "severity": traffic_info["level"],
        "reopt_type": reopt_type,
        "traffic_color": traffic_info["color"],
        "timestamp": datetime.now(timezone.utc).isoformat()
    }


# ──────────────────────────────────────────────────
#  TRAFFIC EVENT EXPLANATIONS
# ──────────────────────────────────────────────────

def explain_traffic_event(
    edge_id: str,
    multiplier: float,
    reason: str = "congestion"
) -> dict:
    """
    Generate explanation for a traffic injection event.

    Args:
        edge_id:    Edge identifier (e.g., "P2P3")
        multiplier: Traffic delay factor
        reason:     Cause of traffic ("congestion", "accident",
                    "construction", "weather", "event")

    Returns:
        dict with edge_id, multiplier, level, xai_reason, color
    """
    traffic_info = classify_traffic(multiplier)

    reason_map = {
        "congestion": "Heavy traffic congestion",
        "accident": "Road accident reported",
        "construction": "Road construction zone",
        "weather": "Weather-related slowdown",
        "event": "Public event causing delays"
    }
    reason_text = reason_map.get(reason, "Traffic disruption")

    xai_reason = (
        f"{traffic_info['emoji']} {reason_text} detected between "
        f"{edge_id[:2]}→{edge_id[2:]}. "
        f"Expected delay: {multiplier:.1f}x normal travel time. "
        f"Level: {traffic_info['level']}."
    )

    return {
        "edge": edge_id,
        "multiplier": multiplier,
        "level": traffic_info["level"],
        "xai_reason": xai_reason,
        "color": traffic_info["color"],
        "severity": traffic_info["severity"],
        "timestamp": datetime.now(timezone.utc).isoformat()
    }


# ──────────────────────────────────────────────────
#  WEATHER EXPLANATIONS
# ──────────────────────────────────────────────────

def explain_weather_event(
    multiplier: float,
    zone: str,
    affected_edges: int
) -> dict:
    """
    Generate explanation for a weather event.

    Args:
        multiplier:     Weather delay factor
        zone:           Affected zone name (e.g., "north", "south")
        affected_edges: Number of edges affected

    Returns:
        dict with xai explanation and metadata
    """
    if multiplier <= 1.3:
        weather_desc = "Light drizzle"
        emoji = "🌦️"
    elif multiplier <= 1.8:
        weather_desc = "Moderate rainfall"
        emoji = "🌧️"
    elif multiplier <= 2.5:
        weather_desc = "Heavy rain"
        emoji = "⛈️"
    else:
        weather_desc = "Severe storm conditions"
        emoji = "🌪️"

    xai = (
        f"{emoji} {weather_desc} affecting {zone} zone. "
        f"Applied {multiplier:.1f}x delay to {affected_edges} road segments. "
        f"All affected drivers will be re-optimized automatically."
    )

    return {
        "applied_to": affected_edges,
        "xai": xai,
        "zone": zone,
        "multiplier": multiplier,
        "weather_type": weather_desc,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }


# ──────────────────────────────────────────────────
#  NEW ORDER EXPLANATIONS
# ──────────────────────────────────────────────────

def explain_new_order(
    driver_id: str,
    address: str,
    new_sequence: list,
    position_inserted: int
) -> dict:
    """
    Generate explanation for a new order insertion.

    Args:
        driver_id:         Driver receiving the new order
        address:           New delivery address
        new_sequence:      Updated stop sequence
        position_inserted: Index where new stop was inserted

    Returns:
        dict with success status, new_sequence, and xai message
    """
    xai = (
        f"📦 New delivery added for Driver #{driver_id}: "
        f"'{address}' inserted at position {position_inserted + 1} "
        f"in the route. Minimal impact on existing ETAs. "
        f"New sequence: {' → '.join(new_sequence)}."
    )

    return {
        "success": True,
        "new_sequence": new_sequence,
        "xai": xai,
        "driver_id": driver_id,
        "address": address,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }


# ──────────────────────────────────────────────────
#  LOCAL vs GLOBAL REOPT EXPLANATIONS
# ──────────────────────────────────────────────────

def explain_local_reopt(
    driver_id: str,
    remaining_stops: int,
    compute_time: float
) -> str:
    """
    Explain a LOCAL re-optimization decision.

    Local reopt resequences remaining stops within a
    single driver's route without parcel handoffs.

    Args:
        driver_id:       Driver identifier
        remaining_stops: Number of stops resequenced
        compute_time:    Optimization time in seconds

    Returns:
        Human-readable explanation
    """
    return (
        f"⚡ Local re-optimization for Driver #{driver_id}: "
        f"Resequenced {remaining_stops} remaining stops "
        f"in {compute_time:.2f}s. No parcel handoffs needed. "
        f"Route adjusted to avoid current traffic conditions."
    )


def explain_global_reopt(
    zone: str,
    drivers_affected: int,
    clusters: int,
    compute_time: float
) -> str:
    """
    Explain a GLOBAL re-optimization decision.

    Global reopt uses K-means clustering to group nearby
    vehicles and applies VRP per zone for broader rerouting.

    Args:
        zone:             Zone identifier
        drivers_affected: Number of drivers in the zone
        clusters:         Number of K-means clusters used
        compute_time:     Optimization time in seconds

    Returns:
        Human-readable explanation
    """
    return (
        f"🌐 Global zone re-optimization triggered for '{zone}': "
        f"{drivers_affected} drivers across {clusters} clusters "
        f"re-optimized in {compute_time:.1f}s. "
        f"K-means clustering applied with 2km blacklist radius. "
        f"~80% compute reduction vs full recompute."
    )


# ──────────────────────────────────────────────────
#  FLEET SUMMARY EXPLANATIONS
# ──────────────────────────────────────────────────

def explain_fleet_status(stats: dict) -> str:
    """
    Generate a fleet-level status summary.

    Args:
        stats: Fleet statistics dictionary

    Returns:
        Human-readable fleet summary
    """
    on_time = stats.get("on_time", 0)
    delayed = stats.get("delayed", 0)
    critical = stats.get("critical", 0)
    success = stats.get("success_rate", 1.0)
    total = on_time + delayed + critical

    if success >= 0.95:
        mood = "🟢 Fleet performing excellently!"
    elif success >= 0.85:
        mood = "🟡 Fleet performing well with minor delays."
    elif success >= 0.70:
        mood = "🟠 Fleet under pressure. Multiple delays active."
    else:
        mood = "🔴 Fleet in critical state. Immediate attention needed."

    return (
        f"{mood} "
        f"{on_time}/{total} drivers on time. "
        f"{delayed} delayed, {critical} critical. "
        f"Overall success rate: {success * 100:.0f}%."
    )
