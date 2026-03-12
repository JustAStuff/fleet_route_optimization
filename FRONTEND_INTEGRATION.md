# LogiRoute AI — Frontend Integration Guide
> For the **Driver App** and **Manager Dashboard** teams (React Native Web)  
> Backend: Flask + Socket.IO + Redis | Base URL: `http://localhost:8080`

---

## 🚀 Quick Start (30 seconds)

```bash
# Install required packages in your React Native Web project
npm install socket.io-client axios react-leaflet leaflet

# Backend runs on port 8080 — make sure it's running before your app
curl http://localhost:8080/health
# → {"redis":"connected","service":"LogiRoute AI Backend","status":"healthy"}
```

---

## ⚙️ CORS — No Issues Expected

CORS is **fully open** (`*`) on all backend endpoints and Socket.IO.  
You do **not** need to set any special headers for requests.  
`axios.get('http://localhost:8080/drivers')` will work from any origin.

---

## 🔌 Socket.IO Connection

```javascript
import { io } from 'socket.io-client';

const socket = io('http://localhost:8080', {
  transports: ['websocket', 'polling'],  // try WS first, fallback to polling
  reconnectionAttempts: 10,
  reconnectionDelay: 1000,
});

socket.on('connect',    () => console.log('✅ Connected'));
socket.on('disconnect', () => console.log('❌ Disconnected'));
```

> ⚠️ **Important**: Always include **both** transports (`websocket` + `polling`).  
> React Native Web's WebSocket implementation can fail silently — polling is the reliable fallback.

---

## 📡 REST API Reference

### `GET /drivers`
Returns **live status of all 10 drivers** — poll every 3–5 seconds.

```javascript
// Response shape (array of 10 drivers)
[
  {
    "id": "001",
    "lat": 10.8276,          // current GPS position
    "lng": 78.6727,
    "status": "on_route",    // "idle" | "on_route" | "delayed" | "completed"
    "progress": 0.34,        // 0.0 → 1.0 within the current segment
    "current_stop": 2,       // index of stop currently heading toward (0-based)
    "total_stops": 5,
    "stops": ["Woraiyur", "Srirangam", "Anna Nagar", ...],  // stop names in order
    "sequence": ["P3", "P1", "P5"],                          // internal label order
    "etas": ["11:15", "11:32", "11:48"],
    "route": [[10.79, 78.70], [10.83, 78.69], ...],  // sparse: warehouse + stop coords
    "road_path": [[10.79, 78.70], [10.791, 78.701], ...],  // 🛣️ dense road geometry (300+ pts)
    "warehouse": [10.7905, 78.7047],
    "total_distance": 14.4   // km (real road distance via OSRM)
  },
  // ... 9 more drivers
]
```

> 🔑 **Key distinction**:  
> - `route` = 3–6 sparse coords (warehouse + delivery stops). Use for **stop markers**.  
> - `road_path` = 200–400 dense coords that hug actual roads. Use for **the polyline/route line**.  
> If `road_path` is empty, fall back to `route` — driver hasn't been assigned a route yet.

---

### `POST /driver/:id/route`
Plan an optimized route for a driver. This geocodes addresses, runs TSP, calls OSRM, and returns real road geometry.

```javascript
// Request
axios.post('http://localhost:8080/driver/001/route', {
  addresses: [
    "Woraiyur",
    "Srirangam Temple",
    "Gandhi Market",
    "Anna Nagar",
    "Thillai Nagar"
  ]
});

// Response (~10–15s due to Nominatim geocoding + OSRM)
{
  "optimized_route": [[10.79, 78.70], [10.83, 78.69], ...],  // sparse stop coords
  "road_path": [[10.79, 78.70], [10.791, 78.701], ...],       // dense road path ← use this for map
  "stop_road_indices": [155, 280, 320, 382],                   // internal (ignore in frontend)
  "sequence": ["P3", "P1", "P4", "P2", "P5"],
  "stops": ["Woraiyur", "Anna Nagar", ...],                    // reordered by optimizer
  "etas": ["11:15", "11:32", "11:48", "12:01", "12:14"],
  "total_distance": 18.7,   // real road km
  "xai_explanation": "Optimized for 23% shorter distance..."
}
```

> ⏱️ **Expect 10–20 seconds** for this endpoint. Show a loading spinner.  
> After this call returns, the backend also emits `route_updated` via Socket.IO immediately.  
> **Don't call this AND listen to `route_updated` to draw the route — you'll draw twice.**  
> Pick one: use the REST response **or** the Socket.IO event to draw the route.

---

### `POST /simulate/traffic`
Inject a traffic event (Manager / Sim Panel use).

```javascript
axios.post('http://localhost:8080/simulate/traffic', {
  level: "EXTREME",       // "LOW" | "MEDIUM" | "EXTREME" | "UNEXPECTED"
  reason: "congestion",   // "congestion" | "accident" | "construction" | "event"
  driver_id: null         // null = random driver, or "003" for specific driver
});

// Response
{
  "edge": "P2P3",
  "multiplier": 3.2,
  "level": "EXTREME",
  "color": "#ef4444",
  "xai_reason": "Heavy jam on P2→P3 (3.2×)..."
}
```

---

### `POST /simulate/new_order`
Add a delivery mid-route.

```javascript
axios.post('http://localhost:8080/simulate/new_order', {
  driver_id: "003",
  address: "Woraiyur Market"
});

// Response
{
  "success": true,
  "new_sequence": ["P4", "P11", "P2"],
  "xai": "New delivery added after P4..."
}
```

---

### `POST /simulate/weather`
Apply weather slowdown to a zone.

```javascript
axios.post('http://localhost:8080/simulate/weather', {
  multiplier: 1.8,        // how much to slow drivers (1.0 = normal)
  zone: "north"           // "north" | "south" | "east" | "west" | "all"
});
```

---

### `GET /fleet_stats`
Live aggregate metrics.

```javascript
// Response
{
  "on_time": 8,
  "delayed": 2,
  "critical": 0,
  "success_rate": 0.92,    // multiply by 100 for "%"
  "avg_delay": "1.2min"
}
```

---

### `POST /driver/:id/language`
Set the voice alert language for a specific driver.

```javascript
axios.post('http://localhost:8080/driver/003/language', {
  language: "ta"    // "en" | "ta" | "hi" | "te" | "kn" | "ml" | "mr" | "bn"
});
// Response: {"success": true, "language": "ta", "language_name": "Tamil"}
```

---

### Other Useful Endpoints

| Endpoint | Use |
|---|---|
| `GET /health` | Check if backend is up before launching app |
| `GET /languages` | Get list of all supported voice languages |
| `GET /traffic_edges` | All active traffic events (for the traffic overlay list) |
| `POST /reset` | Clear all routes and traffic (Sim Panel) |
| `GET /tick` | Manual debug tick (normally auto every 2s) |

---

## 📻 Socket.IO Events (Server → Client)

Listen to these after connecting:

### `gps_update` — fires every 2 seconds per active driver

```javascript
socket.on('gps_update', (data) => {
  // data shape:
  {
    driver_id: "003",
    lat: 10.8276,          // new position
    lng: 78.6727,
    status: "on_route",
    progress: 0.42,        // within current segment
    current_stop: 2,
    total_stops: 5
  }
});
```

> 🔑 Move the map dot to `[lat, lng]`. Do NOT re-fetch `/drivers` on every `gps_update` — that would spam the REST API 10× every 2 seconds.

---

### `route_updated` — fires when a route is planned or re-optimized

```javascript
socket.on('route_updated', (data) => {
  {
    driver_id: "003",
    new_route: [[10.79, 78.70], ...],       // sparse stop coords
    road_path: [[10.79, 78.70], [10.791, 78.701], ...],  // ← USE THIS for polyline
    sequence: ["P3", "P1", "P5"],
    etas: ["11:15", "11:32", "11:48"],
    total_distance: 14.4,
    reopt_type: "INITIAL"   // "INITIAL" | "LOCAL_REOPT" | "GLOBAL_REOPT" | "NEW_ORDER"
  }
});
```

> 🔑 Redraw the route polyline using `road_path` (real roads). Use `new_route` only for placing stop-marker dots.

---

### `xai_alert` — X-AI explanation + optional voice audio

```javascript
socket.on('xai_alert', (data) => {
  {
    driver_id: "003",              // or "all" for fleet-wide
    type: "traffic_reroute",       // "route_optimized" | "traffic_alert" | "new_order" | "weather"
    message: "Heavy traffic on P2→P3...",           // English text
    message_translated: "P2→P3 மிகவும் நெரிசல்...", // driver's language
    audio_base64: "//uQxAAAM...",  // base64 MP3 — may be null
    language: "ta",
    language_name: "Tamil"
  }
});

// Play audio (Driver App):
if (data.audio_base64) {
  const audio = new Audio('data:audio/mp3;base64,' + data.audio_base64);
  audio.play();
}
```

> ⚠️ On mobile browsers, audio autoplay requires a prior user gesture (tap/click).  
> Store audio and play it after the user taps the screen at least once.

---

### `traffic_update` — new traffic event injected

```javascript
socket.on('traffic_update', (data) => {
  {
    edge_id: "P2P3",
    multiplier: 3.2,
    level: "EXTREME",        // "LOW" | "MEDIUM" | "EXTREME" | "UNEXPECTED" | "CLEAR"
    color: "#ef4444",        // use this color for traffic overlay
    xai_reason: "Heavy jam..."
  }
});
```

> Use `color` directly for styling — don't compute your own colors.

---

### `fleet_stats` — aggregate metrics update

```javascript
socket.on('fleet_stats', (stats) => {
  // same shape as GET /fleet_stats
  { on_time: 8, delayed: 2, success_rate: 0.92, ... }
});
```

---

## 📤 Socket.IO Events (Client → Server)

Your app can also **send** these events:

```javascript
// Set simulation speed
socket.emit('set_speed', { speed: 5 });       // 1 | 2 | 5 | 10

// Pause / resume
socket.emit('pause', { paused: true });

// Teleport a driver to a stop index (demo only)
socket.emit('teleport_driver', { driver_id: '003', target_stop: 3 });

// Plan a route via WebSocket (same as POST /driver/:id/route)
socket.emit('driver_input', {
  driver_id: '003',
  addresses: ['Woraiyur', 'Srirangam', 'Anna Nagar']
});

// Set driver voice language
socket.emit('set_language', { driver_id: '003', language: 'ta' });

// Reset everything
socket.emit('reset', {});
```

---

## 🗺️ Map Integration (react-leaflet)

```javascript
import { MapContainer, TileLayer, Polyline, CircleMarker, Marker } from 'react-leaflet';

// TRICHY centre — use as default map center
const TRICHY_CENTER = [10.7905, 78.7047];

// Road-following route polyline
<Polyline
  positions={driver.road_path}    // ← dense OSRM coords, NOT route
  color={driverColor}
  weight={4}
  opacity={0.85}
/>

// Delivery stop dots — use driver.route (sparse), skip index 0 (warehouse)
{driver.route.slice(1).map((stop, i) => (
  <CircleMarker key={i} center={stop} radius={7} pathOptions={{ color: driverColor }} />
))}

// Live GPS dot
<CircleMarker center={[driver.lat, driver.lng]} radius={10} pathOptions={{ color: '#22d98a' }} />

// OSM tile layer — free, no API key
<TileLayer
  url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
  attribution='© OpenStreetMap contributors'
  maxZoom={19}
/>
```

---

## ⚡ Critical Gotchas

### 1. Coordinate Order
- **All our backend data** uses `[lat, lng]` order (e.g. `[10.79, 78.70]`)
- **Leaflet / react-leaflet** also uses `[lat, lng]` ✅ no conversion needed
- **GeoJSON standard** uses `[lng, lat]` — only matters if you call OSRM or GeoJSON APIs directly

### 2. Driver IDs are Strings
```javascript
// ✅ correct
driver.id === "003"
// ❌ wrong — will never match
driver.id === 3
```

### 3. road_path can be empty on idle drivers
```javascript
const pathToDraw = driver.road_path?.length > 1
  ? driver.road_path
  : driver.route;  // fallback to sparse (straight lines, but safe)
```

### 4. Route planning is SLOW (10–20s)
Nominatim geocodes one address per second (rate limit). For 5 addresses → ~5–7 seconds + OSRM call.  
Always show a loading indicator. The route_updated Socket.IO event fires when it's ready.

### 5. Audio requires user gesture
Mobile browsers block `audio.play()` until the user has tapped the screen.  
Pattern: store audio in state, play it on the next user interaction.

### 6. Don't poll /drivers too fast
Recommended: poll every **5 seconds** for driver list updates.  
Use `gps_update` Socket.IO events for smooth dot movement (fires every 2s automatically).

### 7. Status values
```
"idle"      → driver exists but no route planned yet
"on_route"  → actively delivering  
"delayed"   → traffic slowing this driver (>2× multiplier on their segment)
"completed" → all stops done
"rerouting" → local/global reopt in progress (brief, ~0.3s)
```

### 8. Simulation speed affects GPS tick rate
When manager sets speed to 5×, the backend advances GPS 5× faster per tick.  
The tick interval itself stays at 2 seconds. So at 10× speed, routes complete ~10× faster.

---

## 🔑 Driver ID Reference

| ID | Default Warehouse Location |
|---|---|
| `001` | Trichy Junction area |
| `002`–`010` | Scattered around central Trichy |

All warehouses are pre-set in Redis on startup. Drivers always start at their warehouse when a new route is planned.

---

## 🏗️ Recommended React Native Web Setup

```bash
# Create project
npx create-expo-app LogiRouteDriver --template blank
cd LogiRouteDriver

# Core deps
npm install socket.io-client axios
npm install react-leaflet leaflet        # for map screens
npm install @react-native-async-storage/async-storage   # for session token

# For web build
npm install react-native-web react-dom @expo/webpack-config
```

```javascript
// constants/api.js — centralise your base URL
export const BACKEND_URL  = 'http://localhost:8080';
export const SOCKET_URL   = 'http://localhost:8080';
export const DRIVER_IDS   = ['001','002','003','004','005','006','007','008','009','010'];
export const TRICHY_CENTER = [10.7905, 78.7047];
```

---

## 📋 Module → Endpoint Mapping

| Module | What to call |
|---|---|
| Driver Auth | No backend auth — just store `driver_id` in AsyncStorage |
| Route Input | `POST /driver/:id/route` + listen `route_updated` |
| Driver Map | `socket.on('gps_update')` + `socket.on('route_updated')` |
| X-AI Alerts (Driver) | `socket.on('xai_alert')` where `driver_id` matches |
| Delivery Status | `GET /drivers` every 5s for `current_stop`, `total_stops`, `etas` |
| Fleet Map | `GET /drivers` + `socket.on('gps_update')` for all drivers |
| Fleet Stats | `GET /fleet_stats` + `socket.on('fleet_stats')` |
| X-AI Feed (Manager) | `socket.on('xai_alert')` — all events, not filtered by driver |
| Sim Controls | `POST /simulate/traffic`, `POST /simulate/weather`, `POST /simulate/new_order` |
| Mini-map | `GET /drivers` + `GET /traffic_edges` for overlay |

---

*Backend by [your name] · Trichy, March 2026*
