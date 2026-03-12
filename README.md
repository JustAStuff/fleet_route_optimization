# 🚀 LogiRoute AI - Dynamic Fleet Optimization Backend

> **Real-time fleet optimization** with **auto re-routing**, **X-AI voice explanations** in **10 Indian languages**, and **traffic simulation** — powered by Flask, Socket.IO, Redis, and NetworkX.

![Python](https://img.shields.io/badge/Python-3.9+-blue)
![Flask](https://img.shields.io/badge/Flask-3.1-green)
![Redis](https://img.shields.io/badge/Redis-Alpine-red)
![License](https://img.shields.io/badge/License-MIT-yellow)
![Cost](https://img.shields.io/badge/Cost-$0-brightgreen)

---

## 📖 Table of Contents

1. [Architecture Overview](#-architecture-overview)
2. [Features](#-features)
3. [Tech Stack](#-tech-stack)
4. [File Structure](#-file-structure)
5. [Quick Start](#-quick-start)
6. [API Documentation](#-api-documentation)
7. [Socket.IO Events](#-socketio-events)
8. [X-AI Voice System](#-x-ai-voice-system)
9. [Re-Optimization Engine](#-re-optimization-engine)
10. [Simulation Engine](#-simulation-engine)
11. [Frontend Integration Guide](#-frontend-integration-guide)
12. [Demo Flow](#-demo-flow)
13. [Troubleshooting](#-troubleshooting)

---

## 🏗 Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                        FRONTEND (Friends)                       │
│                                                                 │
│  ┌──────────────┐  ┌──────────────┐  ┌───────────────────────┐  │
│  │  Driver App  │  │   Manager    │  │   Simulation Panel    │  │
│  │ Flutter Web  │  │  Dashboard   │  │      HTML/JS          │  │
│  │  ×10 phones  │  │  Leaflet.js  │  │   5 Big Buttons       │  │
│  └──────┬───────┘  └──────┬───────┘  └───────────┬───────────┘  │
│         │                 │                      │              │
│         └────────────┬────┴──────────────────────┘              │
│                      │ Socket.IO + REST                         │
└──────────────────────┼──────────────────────────────────────────┘
                       │
┌──────────────────────┼──────────────────────────────────────────┐
│                      ▼  BACKEND (You)                           │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │                    Flask + Socket.IO                      │   │
│  │                    (app.py - Port 8080)                   │   │
│  └─────┬─────────┬──────────┬──────────────┬────────────────┘   │
│        │         │          │              │                    │
│  ┌─────▼───┐ ┌───▼────┐ ┌──▼─────┐ ┌──────▼──────┐            │
│  │  VRP    │ │  X-AI  │ │  GPS   │ │    TTS      │            │
│  │Optimizer│ │ Engine │ │  Sim   │ │   Engine    │            │
│  │NetworkX │ │Explain │ │ Tick/2s│ │ gTTS+Trans  │            │
│  └─────────┘ └────────┘ └────────┘ └─────────────┘            │
│        │                                                       │
│  ┌─────▼────────────────────────────────────────────────────┐  │
│  │                    Redis (Port 6379)                      │  │
│  │         drivers:001  |  traffic_edges:P2P3  |  fleet_stats│  │
│  └──────────────────────────────────────────────────────────┘  │
│                                                                 │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │                  Nominatim (OSM Geocoding)                │  │
│  │           Converts addresses → [lat, lng] (FREE)          │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

---

## ✨ Features

| Feature | Description |
|---|---|
| 🗺️ **Route Optimization** | Nearest-neighbor + 2-opt TSP solver via NetworkX |
| ⚡ **Local Re-Optimization** | Resequence single driver's remaining stops (0.3s) |
| 🌐 **Global Re-Optimization** | K-means zone clustering + VRP per zone (3s) |
| 🔊 **Voice Alerts** | X-AI speaks explanations via gTTS (10 languages) |
| 🌏 **Multilingual** | English, Tamil, Hindi, Telugu, Kannada, Malayalam, + more |
| 📍 **GPS Simulation** | Realistic interpolation along routes (2s ticks) |
| 🚦 **Traffic Injection** | 4 levels: Low → Medium → Extreme → Unexpected |
| 🌧️ **Weather Effects** | Zone-based rain/storm delay multipliers |
| 📦 **Live Order Insertion** | Cheapest-insertion algorithm for mid-route additions |
| 📡 **Real-time Updates** | Socket.IO broadcasting to all connected clients |
| 🧠 **X-AI Explanations** | Natural language reasoning for every routing decision |
| 🗺️ **Leaflet.js + OSM** | Coordinates compatible with OpenStreetMap rendering |

---

## 🛠 Tech Stack

| Component | Technology | Cost |
|---|---|---|
| Web Framework | Flask 3.1 + Flask-SocketIO | ✅ Free |
| Real-time | eventlet + Socket.IO | ✅ Free |
| State Store | Redis Alpine | ✅ Free |
| Routing Engine | NetworkX (graphs + TSP) | ✅ Free |
| Geocoding | Nominatim (OpenStreetMap) | ✅ Free |
| Text-to-Speech | gTTS (Google TTS) | ✅ Free |
| Translation | deep-translator (Google Translate) | ✅ Free |
| Scheduling | APScheduler | ✅ Free |
| Maps (Frontend) | Leaflet.js + OSM Tiles | ✅ Free |

**Total Cost: $0** — All open-source, no API keys needed.

---

## 📁 File Structure

```
TNImpact/
├── app.py                          # 🏠 Main Flask app (REST + Socket.IO)
├── vrp_optimizer.py                # 🧠 Route optimization (TSP + local/global reopt)
├── xai_engine.py                   # 💡 X-AI natural language explanations
├── simulation.py                   # 🎮 GPS movement + traffic + weather sim
├── redis_client.py                 # 🗄️  Redis state management layer
├── tts_engine.py                   # 🔊 Text-to-Speech + Translation engine
├── requirements.txt                # 📦 Python dependencies
├── Dockerfile                      # 🐳 Container build instructions
├── docker-compose.yml              # 🐳 Multi-container orchestration
├── .dockerignore                   # 🐳 Docker build exclusions
├── LogiRoute_AI_API.postman_collection.json  # 📬 Postman API tests
└── README.md                       # 📖 This documentation
```

### Module Responsibilities

| File | Purpose | Key Functions |
|---|---|---|
| `app.py` | Flask routes + Socket.IO events | Routes, event handlers, startup |
| `vrp_optimizer.py` | All routing intelligence | `optimize_route()`, `local_reopt()`, `global_reopt()` |
| `xai_engine.py` | Human-readable explanations | `explain_reroute()`, `classify_traffic()` |
| `simulation.py` | GPS + traffic simulation | `tick_simulation()`, `inject_traffic()` |
| `redis_client.py` | Redis CRUD operations | `get_driver()`, `set_traffic_edge()` |
| `tts_engine.py` | Voice + translation | `generate_voice_alert()`, `translate_text()` |

---

## 🚀 Quick Start

### Option A: Docker (Recommended)

```bash
# Clone and enter project
cd TNImpact

# Start everything
docker-compose up --build

# Backend: http://localhost:8080
# Redis:   localhost:6379
```

### Option B: Local Development

```bash
# 1. Start Redis (requires Docker or local install)
docker run -d -p 6379:6379 --name logiroute-redis redis:alpine

# 2. Install Python dependencies
cd TNImpact
pip install -r requirements.txt

# 3. Run the backend
python app.py

# Backend starts at http://localhost:8080
```

### Verify It's Running

```bash
# Health check
curl http://localhost:8080/health

# Expected response:
# {"status": "healthy", "redis": "connected", "version": "1.0.0"}
```

---

## 📡 API Documentation

### 1. `POST /driver/<id>/route` — Plan Optimized Route

**Request:**
```json
{
  "addresses": [
    "Anna Nagar",
    "Gandhi Market",
    "Periyar Bus Stand",
    "Srirangam Temple",
    "Thillai Nagar"
  ]
}
```

**Response:**
```json
{
  "optimized_route": [[10.82, 78.69], [10.81, 78.71], ...],
  "sequence": ["P3", "P1", "P5", "P2", "P4"],
  "etas": ["12:15", "12:30", "12:45", "13:00", "13:15"],
  "total_distance": 18.5,
  "xai_explanation": "Optimized for 23% shorter distance + time windows. 5 stops sequenced via nearest-neighbor + 2-opt in 0.45s."
}
```

**Side Effects:**
- Emits `route_updated` via Socket.IO
- Emits `xai_alert` with voice audio (base64 MP3)
- Updates driver state in Redis

---

### 2. `POST /simulate/traffic` — Inject Traffic Event

**Request:**
```json
{
  "level": "EXTREME",
  "driver_id": null,
  "reason": "congestion"
}
```

**Levels:**
| Level | Multiplier | Description |
|---|---|---|
| `LOW` | 1.2x - 1.5x | Light congestion ahead |
| `MEDIUM` | 1.6x - 2.5x | Moderate traffic detected |
| `EXTREME` | 2.6x - 4.0x | Heavy traffic jam |
| `UNEXPECTED` | 4.1x - 6.0x | Road closure/blockage |

---

### 3. `POST /simulate/new_order` — Add Delivery Mid-Route

```json
{
  "driver_id": "003",
  "address": "New Market Road"
}
```

Uses **cheapest-insertion** algorithm to find the optimal position.

---

### 4. `POST /simulate/weather` — Apply Weather Effects

```json
{
  "multiplier": 1.8,
  "zone": "north"
}
```

**Zones:** `north`, `south`, `east`, `west`, `central`, `all`

---

### 5. `GET /drivers` — All Driver Statuses

Returns array of 10 drivers with position, progress, status, route, ETAs.

---

### 6. `GET /traffic_edges` — Current Traffic Conditions

Returns all active traffic edges with multiplier and level.

---

### 7. `GET /tick` — Manual Simulation Tick

Triggers one GPS movement cycle (debug/testing).

---

### 8. `GET /fleet_stats` — Fleet Statistics

```json
{
  "on_time": 8,
  "delayed": 2,
  "critical": 0,
  "success_rate": 0.92,
  "avg_delay": "1.2min"
}
```

---

### 9. `GET /languages` — Supported Voice Languages

```json
[
  {"code": "en", "name": "English", "native": "English"},
  {"code": "ta", "name": "Tamil", "native": "தமிழ்"},
  {"code": "hi", "name": "Hindi", "native": "हिन्दी"},
  {"code": "te", "name": "Telugu", "native": "తెలుగు"},
  {"code": "kn", "name": "Kannada", "native": "ಕನ್ನಡ"},
  {"code": "ml", "name": "Malayalam", "native": "മലയാളം"}
]
```

---

### 10. `POST /driver/<id>/language` — Set Voice Language

```json
{"language": "ta"}
```

---

### 11. `POST /reset` — Reset Simulation

Clears all state and re-initializes 10 drivers.

---

## 🔌 Socket.IO Events

### Client → Server

| Event | Data | Description |
|---|---|---|
| `driver_input` | `{driver_id, addresses}` | Plan route for a driver |
| `create_traffic` | `{level, driver_id}` | Inject traffic event |
| `new_order` | `{driver_id, address}` | Add delivery mid-route |
| `teleport_driver` | `{driver_id, target_stop}` | Jump to stop (demo) |
| `set_speed` | `{speed: 5.0}` | Set sim speed (1x-10x) |
| `pause` | `{paused: true}` | Pause/resume simulation |
| `set_language` | `{driver_id, language}` | Set voice language |
| `reset` | `{}` | Reset all state |

### Server → All Clients

| Event | Data | Description |
|---|---|---|
| `gps_update` | `{driver_id, lat, lng, progress, status}` | Live GPS position (every 2s) |
| `traffic_update` | `{edge_id, multiplier, level, color}` | Traffic edge changed |
| `xai_alert` | `{driver_id, message, message_translated, audio_base64, language, type}` | **🔊 Voice alert with audio** |
| `fleet_stats` | `{on_time, delayed, success_rate}` | Fleet statistics update |
| `route_updated` | `{driver_id, new_route, etas, sequence}` | Route changed |

### 🔊 `xai_alert` Format (with Voice)

```json
{
  "driver_id": "001",
  "message": "🔄 Route updated! EXTREME traffic (3.2x) on P2→P3. New ETA +4min",
  "message_translated": "🔄 வழி புதுப்பிக்கப்பட்டது! P2→P3 இல் அதிதீவிர போக்குவரத்து...",
  "audio_base64": "//uQxAAAAAANIAAAAAExBTUUz...",
  "language": "ta",
  "language_name": "Tamil",
  "type": "traffic_reroute",
  "old_route": ["P2", "P3"],
  "new_route": ["P2", "P4"]
}
```

**Frontend plays audio:**
```javascript
// When xai_alert is received:
socket.on('xai_alert', (data) => {
  // Display text
  showAlert(data.message_translated || data.message);

  // Play voice audio
  if (data.audio_base64) {
    const audio = new Audio('data:audio/mp3;base64,' + data.audio_base64);
    audio.play();
  }
});
```

---

## 🔊 X-AI Voice System

### How It Works

```
1. Event occurs (traffic jam, new order, reroute)
         │
2. X-AI Engine generates English explanation
         │
3. TTS Engine checks driver's language preference (Redis)
         │
4. deep-translator translates English → target language
         │
5. gTTS generates MP3 speech audio (in-memory)
         │
6. Audio encoded as base64 string
         │
7. Socket.IO broadcasts: text + translated_text + audio_base64
         │
8. Frontend receives → displays text → plays audio
```

### Supported Languages

| Code | Language | Native Script | gTTS Support |
|---|---|---|---|
| `en` | English | English | ✅ |
| `ta` | Tamil | தமிழ் | ✅ |
| `hi` | Hindi | हिन्दी | ✅ |
| `te` | Telugu | తెలుగు | ✅ |
| `kn` | Kannada | ಕನ್ನಡ | ✅ |
| `ml` | Malayalam | മലയാളം | ✅ |
| `mr` | Marathi | मराठी | ✅ |
| `bn` | Bengali | বাংলা | ✅ |
| `gu` | Gujarati | ગુજરાતી | ✅ |
| `pa` | Punjabi | ਪੰਜਾਬੀ | ✅ |

### Setting a Driver's Language

```bash
# Via REST
curl -X POST http://localhost:8080/driver/001/language \
  -H "Content-Type: application/json" \
  -d '{"language": "ta"}'

# Via Socket.IO
socket.emit('set_language', {driver_id: '001', language: 'ta'});
```

### Pre-Translated Templates

Common messages are pre-translated for instant delivery (no runtime translation delay):
- `route_optimized` — Route optimization confirmation
- `traffic_light/extreme/unexpected` — Traffic severity alerts
- `delivery_complete` — Stop delivery confirmation
- `new_order` — New delivery addition
- `weather_rain` — Weather alert
- `all_delivered` — All deliveries completed

---

## ⚡ Re-Optimization Engine

### Two-Tier Hierarchical System

```
Traffic Detected (multiplier > 2.0x)
         │
         ▼
┌─────────────────────────┐
│   LOCAL RE-OPTIMIZATION │   ← Fast (0.3s target)
│                         │
│  • Single driver only   │
│  • Resequence remaining │
│    stops                │
│  • No parcel handoffs   │
│  • 2-opt improvement    │
│  • Respects <10min      │
│    delays               │
└────────────┬────────────┘
             │
   Still bad (> 3.5x) ?
             │
             ▼
┌─────────────────────────┐
│  GLOBAL RE-OPTIMIZATION │   ← Thorough (3s target)
│                         │
│  • K-means clustering   │
│    of all active drivers│
│  • VRP per zone         │
│  • Weather penalties    │
│  • 2km blacklist radius │
│    around severe traffic│
│  • ~80% compute savings │
│    vs full recompute    │
└─────────────────────────┘
```

### Local Re-Optimization Details

**When triggered:** Traffic multiplier > 2.0x on current segment
**What it does:**
1. Takes driver's current position as new start
2. Collects all unvisited remaining stops
3. Builds weighted distance matrix (including traffic)
4. Runs nearest-neighbor TSP
5. Improves with 2-opt local search
6. Recalculates ETAs
7. Generates X-AI voice explanation

**Rules:**
- ✅ Resequence stops within same driver
- ❌ No parcel transfers between drivers
- ⏱️ Target: 0.3 seconds

### Global Re-Optimization Details

**When triggered:** Traffic > 3.5x (severe) or zone disruption > 20%
**What it does:**
1. Collects all active driver positions
2. K-means clusters drivers into 3 zones
3. Identifies blacklisted edges (multiplier ≥ 3.0x)
4. For each zone: runs local_reopt on each driver with enhanced traffic data
5. Blacklisted edges get 99.0x penalty (effectively blocked)
6. Updates all affected drivers + broadcasts route changes

**Benefits:**
- 📉 ~80% compute reduction vs full recompute
- 🌧️ Weather penalties applied per zone
- 🚫 2km blacklist radius around severe disruptions

---

## 🎮 Simulation Engine

### GPS Movement (Every 2 Seconds)

```
For each active driver:
  1. Get current segment (start_pos → end_pos)
  2. Check traffic multiplier on segment
  3. Calculate effective speed:
     speed = base_speed × sim_speed / max(traffic_multiplier, 1.0)
  4. Advance progress += effective_speed
  5. If progress >= 1.0: stop reached → advance to next
  6. Else: interpolate position between start and end
  7. Broadcast gps_update via Socket.IO
```

### Traffic Levels & Auto-Responses

| Multiplier | Level | Auto-Response |
|---|---|---|
| 1.0x | CLEAR | Normal routing |
| 1.2 - 1.5x | LOW | Status flag only |
| 1.6 - 2.5x | MEDIUM | Mark driver as "delayed" |
| 2.6 - 4.0x | EXTREME | LOCAL reopt + X-AI alert |
| 4.1x+ | UNEXPECTED | LOCAL + GLOBAL reopt + X-AI alert |

---

## 🎨 Frontend Integration Guide

### For Your Friends (Flutter Web + HTML/Leaflet)

#### 1. Connect to Socket.IO

```javascript
// HTML/JS (Manager Dashboard + Sim Panel)
const socket = io('http://localhost:8080');

socket.on('connect', () => {
  console.log('Connected to LogiRoute AI Backend');
});
```

```dart
// Flutter Web (Driver App)
import 'package:socket_io_client/socket_io_client.dart' as IO;

final socket = IO.io('http://localhost:8080', <String, dynamic>{
  'transports': ['websocket'],
  'autoConnect': true,
});
```

#### 2. Display GPS on Leaflet Map

```javascript
// Initialize Leaflet map with OSM tiles
const map = L.map('map').setView([10.7905, 78.7047], 13);
L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
  attribution: '© OpenStreetMap'
}).addTo(map);

// Track driver markers
const driverMarkers = {};

// Listen for GPS updates
socket.on('gps_update', (data) => {
  const { driver_id, lat, lng, status } = data;
  
  if (driverMarkers[driver_id]) {
    driverMarkers[driver_id].setLatLng([lat, lng]);
  } else {
    driverMarkers[driver_id] = L.circleMarker([lat, lng], {
      radius: 8,
      fillColor: status === 'delayed' ? '#ef4444' : '#22c55e',
      fillOpacity: 1,
      color: '#fff',
      weight: 2
    }).addTo(map);
  }
});
```

#### 3. Draw Routes

```javascript
socket.on('route_updated', (data) => {
  const { driver_id, new_route } = data;
  
  // Draw polyline on Leaflet map
  const latlngs = new_route.map(p => [p[0], p[1]]);
  L.polyline(latlngs, {
    color: '#3b82f6',
    weight: 4,
    opacity: 0.8
  }).addTo(map);
});
```

#### 4. Play Voice Alerts

```javascript
socket.on('xai_alert', (data) => {
  // Show visual alert
  showNotification(data.message_translated || data.message);
  
  // 🔊 Play voice audio
  if (data.audio_base64) {
    const audio = new Audio('data:audio/mp3;base64,' + data.audio_base64);
    audio.play().catch(e => console.log('Audio autoplay blocked:', e));
  }
});
```

#### 5. Display Traffic Overlays

```javascript
socket.on('traffic_update', (data) => {
  // Add colored overlay to affected edge
  // data.color gives you the right color:
  //   #eab308 (LOW), #f97316 (MEDIUM), #ef4444 (EXTREME), #7f1d1d (UNEXPECTED)
});
```

#### 6. Show Fleet Stats

```javascript
socket.on('fleet_stats', (data) => {
  document.getElementById('on-time').textContent = data.on_time;
  document.getElementById('delayed').textContent = data.delayed;
  document.getElementById('success-rate').textContent = 
    (data.success_rate * 100).toFixed(0) + '%';
});
```

---

## 🎬 Demo Flow

### 2-Minute Demo Script

```
Step 1: POST /reset                          → Clean state
Step 2: POST /driver/001/language {ta}       → Tamil voice for Driver 1
Step 3: POST /driver/001/route {5 shops}     → Blue route appears
Step 4: POST /driver/002/route {3 shops}     → Second driver active  
Step 5: Wait 10 seconds                      → GPS dots move on map
Step 6: POST /simulate/traffic {EXTREME}     → 🔴 Traffic jam!
Step 7: Socket.IO receives xai_alert         → 🔊 Tamil voice plays
Step 8: Route automatically changes          → Blue line updates
Step 9: GET /fleet_stats                     → "9/10 on-time, 90%"
Step 10: POST /simulate/new_order            → 📦 Live order added
```

---

## 🔧 Troubleshooting

### Redis Connection Failed
```bash
# Start Redis manually
docker run -d -p 6379:6379 --name logiroute-redis redis:alpine

# Or install locally (Ubuntu)
sudo apt install redis-server
sudo systemctl start redis
```

### Port 8080 Already in Use
```bash
# Find what's using port 8080
lsof -i :8080

# Change port via environment variable
PORT=5000 python app.py
```

### Nominatim Rate Limiting
The backend adds 1.1s delay between geocoding requests to respect Nominatim's 1 req/sec policy. For bulk testing, use the fallback coordinates (they're deterministic based on address hash).

### Audio Not Playing in Browser
Browsers block audio autoplay. Ensure the user has interacted with the page (click/tap) before the first voice alert. The frontend should handle this:
```javascript
// Add a "Start" button that enables audio context
document.getElementById('start-btn').onclick = () => {
  new AudioContext(); // Unlocks audio
};
```

### gTTS Network Issues
gTTS requires internet access for speech generation. If offline, voice alerts will return empty `audio_base64` strings — the text message still works.

---

## 📊 Redis Data Structures

```
drivers:001 = {
  "position": [10.9072, 78.1378],
  "route": [[10.915,78.145], ...],
  "progress": 0.35,
  "etas": ["12:15", "12:30", "12:45"],
  "status": "on_route",
  "warehouse": [10.907, 78.137],
  "stops": ["Anna Nagar", "Gandhi Market", ...],
  "stop_coords": [[10.82, 78.69], ...],
  "sequence": ["P1", "P3", "P2"],
  "current_stop_index": 1,
  "speed": 0.0004,
  "total_distance": 18.5
}

traffic_edges:P2P3 = {
  "multiplier": 3.2,
  "level": "EXTREME",
  "reason": "congestion",
  "timestamp": "2026-03-09T20:45:00Z"
}

fleet_stats = {
  "on_time": 8,
  "delayed": 2,
  "critical": 0,
  "success_rate": 0.92,
  "avg_delay": "1.2min"
}

driver_lang:001 = "ta"         ← Language preference
simulation_speed = "1.0"       ← Speed multiplier
simulation_paused = "false"    ← Pause state
```

---

## 📜 License

MIT License — Free for educational and commercial use.

---

**Built with ❤️ for TNImpact — Dynamic Fleet Optimization with AI**
