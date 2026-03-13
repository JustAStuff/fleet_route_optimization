"""
============================================================
  LogiRoute AI - Redis State Management Layer
============================================================

Handles all persistent state for:
  • Driver positions, routes, ETAs, progress
  • Traffic edge conditions (multipliers, levels)
  • Fleet-wide statistics

All data is stored in Redis as JSON strings for fast
read/write with automatic serialization/deserialization.

Key Prefixes:
  drivers:<id>        → Individual driver state
  traffic_edges:<id>  → Traffic edge conditions
  fleet_stats         → Aggregate fleet metrics
============================================================
"""

import json
import redis
import logging
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


class RedisClient:
    """
    Centralized Redis state manager for LogiRoute AI.

    Provides typed access to driver state, traffic edges,
    and fleet statistics with automatic JSON serialization.
    """

    def __init__(self, host="localhost", port=6379, db=0):
        """
        Initialize Redis connection.

        Args:
            host: Redis server hostname (default: localhost)
            port: Redis server port (default: 6379)
            db:   Redis database index (default: 0)
        """
        self.client = redis.Redis(
            host=host,
            port=port,
            db=db,
            decode_responses=True  # Auto-decode bytes → str
        )
        logger.info(f"Redis client initialized → {host}:{port}/{db}")

    def ping(self):
        """Test Redis connectivity."""
        try:
            return self.client.ping()
        except redis.ConnectionError:
            logger.error("❌ Redis connection failed!")
            return False

    # ──────────────────────────────────────────────
    #  DRIVER STATE MANAGEMENT
    # ──────────────────────────────────────────────

    def get_driver(self, driver_id: str) -> dict:
        """
        Retrieve full state for a single driver.

        Args:
            driver_id: Driver identifier (e.g., "001")

        Returns:
            dict with keys: position, route, progress, etas,
            status, warehouse, stops, current_stop_index,
            speed, original_route, route_coords
        """
        data = self.client.get(f"drivers:{driver_id}")
        if data:
            return json.loads(data)
        return None

    def set_driver(self, driver_id: str, driver_data: dict):
        """
        Store/update full state for a single driver.

        Args:
            driver_id:   Driver identifier (e.g., "001")
            driver_data: Complete driver state dictionary
        """
        self.client.set(
            f"drivers:{driver_id}",
            json.dumps(driver_data)
        )

    def get_all_drivers(self) -> list:
        """
        Retrieve state for ALL registered drivers.

        Returns:
            List of dicts, each containing driver state
            plus 'id' field extracted from the Redis key.
        """
        drivers = []
        # Scan for all driver keys
        for key in self.client.scan_iter("drivers:*"):
            driver_id = key.split(":")[1]
            data = json.loads(self.client.get(key))
            data["id"] = driver_id
            drivers.append(data)

        # Sort by driver ID for consistent ordering
        drivers.sort(key=lambda d: d["id"])
        return drivers

    def delete_driver(self, driver_id: str):
        """Remove a driver from Redis."""
        self.client.delete(f"drivers:{driver_id}")

    def init_default_drivers(self, count=10):
        """
        Initialize default driver states (001 → 010).

        Creates 10 drivers positioned around Tiruchirappalli
        (Tamil Nadu) with realistic warehouse locations.

        Args:
            count: Number of drivers to initialize (default: 10)
        """
        # Tiruchirappalli center coordinates
        base_lat, base_lng = 10.7905, 78.7047

        # Warehouse positions spread across the city
        warehouses = [
            [10.7905, 78.7047],  # Central
            [10.8050, 78.6850],  # North-West
            [10.7750, 78.7200],  # South-East
            [10.8100, 78.7100],  # North
            [10.7800, 78.6900],  # South-West
            [10.7950, 78.7150],  # East
            [10.8000, 78.6950],  # Central-North
            [10.7850, 78.7050],  # Central-South
            [10.8050, 78.7200],  # North-East
            [10.7700, 78.6850],  # South-West corner
        ]

        for i in range(1, count + 1):
            driver_id = f"{i:03d}"
            wh = warehouses[i - 1]

            driver_data = {
                "position": wh.copy(),        # Start at warehouse
                "route": [],                   # No route assigned yet
                "route_coords": [],            # Geocoded route coordinates
                "progress": 0.0,               # 0-1 progress between stops
                "etas": [],                    # ETA for each stop
                "status": "idle",              # idle | on_route | completed
                "warehouse": wh,               # Home base coords
                "stops": [],                   # Ordered stop names
                "stop_coords": [],             # Ordered stop [lat, lng]
                "current_stop_index": 0,       # Which stop we're heading to
                "speed": 0.0004,               # Base movement speed
                "original_route": [],          # Pre-reopt route backup
                "sequence": [],                # Stop sequence labels (P1, P2...)
                "total_distance": 0.0,         # Total route distance in km
            }
            self.set_driver(driver_id, driver_data)

        logger.info(f"✅ Initialized {count} default drivers")

    # ──────────────────────────────────────────────
    #  TRAFFIC EDGE MANAGEMENT
    # ──────────────────────────────────────────────

    def get_traffic_edge(self, edge_id: str) -> dict:
        """
        Retrieve traffic condition for a specific edge.

        Args:
            edge_id: Edge identifier (e.g., "P2P3")

        Returns:
            dict with keys: multiplier, level, reason, timestamp
        """
        data = self.client.get(f"traffic_edges:{edge_id}")
        if data:
            return json.loads(data)
        return None

    def set_traffic_edge(self, edge_id: str, edge_data: dict):
        """
        Store/update traffic condition for an edge.

        Args:
            edge_id:   Edge identifier (e.g., "P2P3")
            edge_data: Traffic state dictionary
        """
        self.client.set(
            f"traffic_edges:{edge_id}",
            json.dumps(edge_data)
        )

    def get_all_traffic_edges(self) -> list:
        """
        Retrieve ALL active traffic edge conditions.

        Returns:
            List of dicts with 'id' field added.
        """
        edges = []
        for key in self.client.scan_iter("traffic_edges:*"):
            edge_id = key.split(":")[1]
            data = json.loads(self.client.get(key))
            data["id"] = edge_id
            edges.append(data)
        return edges

    def clear_traffic_edges(self):
        """Remove ALL traffic edge conditions (reset)."""
        for key in self.client.scan_iter("traffic_edges:*"):
            self.client.delete(key)
        logger.info("🧹 Cleared all traffic edges")

    # ──────────────────────────────────────────────
    #  FLEET STATISTICS
    # ──────────────────────────────────────────────

    def get_fleet_stats(self) -> dict:
        """
        Retrieve aggregate fleet statistics.

        Returns:
            dict: on_time, delayed, critical, success_rate, avg_delay
        """
        data = self.client.get("fleet_stats")
        if data:
            return json.loads(data)
        return {
            "on_time": 0,
            "delayed": 0,
            "critical": 0,
            "success_rate": 1.0,
            "avg_delay": "0.0min",
            "system_ticks": int(self.client.get("system_ticks") or 0)
        }

    def set_fleet_stats(self, stats: dict):
        """
        Update aggregate fleet statistics.

        Args:
            stats: Fleet statistics dictionary
        """
        self.client.set("fleet_stats", json.dumps(stats))

    def update_fleet_stats(self):
        """
        Recalculate fleet stats from all driver states.

        Scans all drivers and computes:
        - on_time count (progress > 0 and status != delayed)
        - delayed count
        - success_rate
        - avg_delay
        """
        drivers = self.get_all_drivers()
        on_time = 0
        delayed = 0
        critical = 0
        total_active = 0

        for d in drivers:
            if d.get("status") == "idle":
                continue
            total_active += 1
            status = d.get("status", "on_route")
            if status == "delayed":
                delayed += 1
            elif status == "critical":
                critical += 1
            else:
                on_time += 1

        success_rate = round(
            on_time / max(total_active, 1), 2
        )
        avg_delay = f"{round(delayed * 1.2, 1)}min"

        stats = {
            "on_time": on_time,
            "delayed": delayed,
            "critical": critical,
            "success_rate": success_rate,
            "avg_delay": avg_delay,
            "system_ticks": int(self.client.get("system_ticks") or 0)
        }
        self.set_fleet_stats(stats)
        return stats

    # ──────────────────────────────────────────────
    #  UTILITY
    # ──────────────────────────────────────────────

    def flush_all(self):
        """⚠️  Clear ALL Redis data. Use with caution!"""
        self.client.flushdb()
        logger.warning("🗑️  Redis database flushed!")

    def get_simulation_speed(self) -> float:
        """Get current simulation speed multiplier."""
        speed = self.client.get("simulation_speed")
        return float(speed) if speed else 1.0

    def set_simulation_speed(self, speed: float):
        """Set simulation speed multiplier (e.g., 5.0 for 5x)."""
        self.client.set("simulation_speed", str(speed))

    def is_paused(self) -> bool:
        """Check if simulation is paused."""
        paused = self.client.get("simulation_paused")
        return paused == "true" if paused else False

    def set_paused(self, paused: bool):
        """Pause/resume simulation."""
        self.client.set("simulation_paused", "true" if paused else "false")
