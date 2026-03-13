import React, { useState, useEffect, useRef, useMemo } from 'react';
import { View, Text, StyleSheet, Platform, TouchableOpacity, Modal, ScrollView } from 'react-native';
import { COLORS, TRICHY_CENTER, BACKEND_URL } from '../constants/api';
import { useDriverData } from '../hooks/useDriverData';
import { useSocket } from '../hooks/useSocket';
import AlertPopup from '../components/AlertPopup';

// Leaflet imports are web-only
let MapContainer, TileLayer, Polyline, CircleMarker, Marker, Popup, useMap;
if (Platform.OS === 'web') {
  const RL = require('react-leaflet');
  MapContainer = RL.MapContainer;
  TileLayer = RL.TileLayer;
  Polyline = RL.Polyline;
  CircleMarker = RL.CircleMarker;
  Marker = RL.Marker;
  Popup = RL.Popup;
  useMap = RL.useMap;
}

// Auto-pans the map to follow the driver's live GPS position
// Auto-pans the map to follow the driver's live GPS position with adaptive zoom
function MapFollower({ position, follow, status }) {
  const map = useMap();
  const prevPos = useRef(null);
  useEffect(() => {
    if (!follow || !position) return;
    const [lat, lng] = position;

    // If driving, zoom in more (level 16 is like street view)
    const targetZoom = status === 'on_route' || status === 'delayed' ? 16 : 13;

    if (
      !prevPos.current ||
      prevPos.current[0] !== lat ||
      prevPos.current[1] !== lng ||
      map.getZoom() !== targetZoom
    ) {
      map.setView([lat, lng], targetZoom, { animate: true, duration: 1.2 });
      prevPos.current = position;
    }
  }, [position, follow, status, map]);
  return null;
}

// Component to animate GPS dot smoothly
function AnimatedGPSDot({ lat, lng }) {
  return (
    <>
      {/* Outer pulse ring */}
      <CircleMarker
        center={[lat, lng]}
        radius={18}
        pathOptions={{
          color: COLORS.green,
          fillColor: COLORS.greenGlow,
          fillOpacity: 0.3,
          weight: 1,
        }}
      />
      {/* Inner solid dot */}
      <CircleMarker
        center={[lat, lng]}
        radius={8}
        pathOptions={{
          color: '#fff',
          fillColor: COLORS.green,
          fillOpacity: 1,
          weight: 2,
        }}
      />
    </>
  );
}

// Stop markers
// Stop markers showing real location names
function StopMarkers({ route, stops }) {
  if (!route || route.length < 2) return null;
  const stopCoords = route.slice(1); // skip warehouse coord

  return stopCoords.map((coord, i) => (
    <CircleMarker
      key={i}
      center={coord}
      radius={10}
      pathOptions={{
        color: COLORS.blue,
        fillColor: COLORS.bgCard,
        fillOpacity: 0.9,
        weight: 3,
      }}
    >
      <Popup>
        <div style={{ padding: '4px' }}>
          <Text style={{ fontWeight: '800', color: COLORS.blue, display: 'block' }}>STOP #{i + 1}</Text>
          <Text style={{ fontSize: '13px', color: '#333' }}>{stops?.[i] || 'Target stop'}</Text>
        </div>
      </Popup>
    </CircleMarker>
  ));
}

// Traffic overlay edges
function TrafficOverlay({ trafficEdges }) {
  if (!trafficEdges || trafficEdges.length === 0) return null;

  return trafficEdges.map((edge, i) => {
    if (!edge.coords || edge.coords.length < 2) return null;
    return (
      <Polyline
        key={`traffic-${i}`}
        positions={edge.coords}
        pathOptions={{
          color: edge.color || COLORS.red,
          weight: 6,
          opacity: 0.7,
          dashArray: '10, 8',
        }}
      />
    );
  });
}

export default function DriverMapScreen({ route: navRoute }) {
  const driverId = navRoute?.params?.driverId;
  const { driver, loading } = useDriverData(driverId);
  const { on, connected, joinRoom, leaveRoom } = useSocket();
  const [trafficEdges, setTrafficEdges] = useState([]);
  const [followDriver, setFollowDriver] = useState(true);
  const [scanning, setScanning] = useState(false);
  const [showIntelligence, setShowIntelligence] = useState(false);
  const [showHazards, setShowHazards] = useState(false);
  const [routeIncidents, setRouteIncidents] = useState([]);

  // Join driver-specific room to avoid crosstalk with other tabs
  useEffect(() => {
    if (driverId) {
      joinRoom(`driver_${driverId}`);
      return () => leaveRoom(`driver_${driverId}`);
    }
  }, [driverId, joinRoom, leaveRoom]);

  // Function to analyze route for traffic/weather intersections
  const scanRouteIntelligence = () => {
    setScanning(true);

    // Simulate a deep scan delay
    setTimeout(() => {
      const roadPath = driver?.road_path || driver?.route || [];
      const incidents = [];

      if (roadPath.length > 0) {
        // 1. Detect Incidents (Traffic & Weather) on Route
        trafficEdges.forEach(edge => {
          if (!edge.coords || edge.coords.length === 0) return;

          // Check if this hazard (line segment) intersects with our optimized route
          const isOnRoute = edge.coords.some(ec =>
            roadPath.some(rc =>
              Math.abs(ec[0] - rc[0]) < 0.0007 && Math.abs(ec[1] - rc[1]) < 0.0007
            )
          );

          if (isOnRoute) {
            const isWeather = edge.reason === 'weather' || edge.edge_id?.startsWith('WEATHER');
            incidents.push({
              type: isWeather ? 'weather' : 'traffic',
              level: edge.level,
              reason: edge.reason || 'Congestion',
              label: isWeather ? 'Hazardous Weather' : (edge.level === 'BLOCK' ? 'Road Blockage' : 'Extreme Traffic'),
              zone: isWeather ? (edge.edge_id?.split('_')[1] || 'Local') : null
            });
          }
        });

        // 2. Additional Route-Wide Weather Zone Check (Safety Fallback)
        const hasNorthPath = roadPath.some(c => c[0] > 10.795);
        const hasSouthPath = roadPath.some(c => c[0] < 10.785);

        // Only add if not already redundant
        if (hasNorthPath && !incidents.find(i => i.type === 'weather' && i.zone === 'North')) {
          incidents.push({ type: 'weather', zone: 'North', label: 'Cloudy / Possible Rain' });
        }
        if (hasSouthPath && !incidents.find(i => i.type === 'weather' && i.zone === 'South')) {
          incidents.push({ type: 'weather', zone: 'South', label: 'Gusty Winds' });
        }
      }

      setRouteIncidents(incidents);
      setScanning(false);
      setShowIntelligence(true);
      setShowHazards(true); // Reveal traffic on map
    }, 1200);
  };

  // Demo Trigger: Create Traffic Incident on this driver's path
  const handleTestImpact = async () => {
    setScanning(true);
    try {
      // 1. Inject traffic incident on this driver's current position/route
      await axios.post(`${BACKEND_URL}/simulate/traffic`, {
        severity: 'Extreme',
        reason: 'Accident',
        driver_id: driverId
      });

      // 2. Wait a bit for the backend to process and broadcast
      setTimeout(() => {
        scanRouteIntelligence();
      }, 1000);
    } catch (err) {
      console.warn('Test injection failed', err);
      setScanning(false);
    }
  };

  // Listen for traffic updates
  useEffect(() => {
    const unsub = on('traffic_update', (data) => {
      setTrafficEdges(prev => {
        const filtered = prev.filter(e => e.edge_id !== data.edge_id);
        if (data.level !== 'CLEAR') {
          filtered.push(data);
        }
        return filtered;
      });
    });
    return unsub;
  }, [on]);

  if (Platform.OS !== 'web') {
    return (
      <View style={styles.container}>
        <Text style={styles.fallbackText}>Map available on web only</Text>
      </View>
    );
  }

  const roadPath = driver?.road_path?.length > 1 ? driver.road_path : driver?.route;
  const hasRoute = roadPath && roadPath.length > 1;
  const driverPos = driver?.lat && driver?.lng ? [driver.lat, driver.lng] : null;

  return (
    <View style={styles.container}>
      <AlertPopup driverId={driverId} />
      {/* Status bar overlay */}
      <View style={styles.statusBar}>
        <View style={styles.statusLeft}>
          <View style={[styles.connDot, { backgroundColor: connected ? COLORS.green : COLORS.red }]} />
          <Text style={styles.statusText}>
            Driver #{driverId}
          </Text>
        </View>
        {driver && (
          <View style={styles.statusRight}>
            <View style={[styles.statusBadge, { backgroundColor: getStatusColor(driver.status) }]}>
              <Text style={styles.statusBadgeText}>{driver.status?.toUpperCase() || 'IDLE'}</Text>
            </View>
          </View>
        )}
      </View>

      {/* Map */}
      <div style={{ width: '100%', height: '100%', position: 'absolute', top: 0, left: 0 }}>
        <link
          rel="stylesheet"
          href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"
        />
        <MapContainer
          center={driverPos || TRICHY_CENTER}
          zoom={13}
          style={{ width: '100%', height: '100%' }}
          zoomControl={true}
        >
          <TileLayer
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            attribution='&copy; OpenStreetMap contributors'
            maxZoom={19}
          />

          {/* Auto-follow: pan map to driver GPS position */}
          <MapFollower position={driverPos} follow={followDriver} status={driver?.status} />

          {/* Route polyline */}
          {hasRoute && (
            <Polyline
              positions={roadPath}
              pathOptions={{
                color: COLORS.blue,
                weight: 5,
                opacity: 0.85,
                lineCap: 'round',
                lineJoin: 'round',
              }}
            />
          )}

          {/* Warehouse marker */}
          {driver?.warehouse && (
            <CircleMarker
              center={driver.warehouse}
              radius={12}
              pathOptions={{
                color: COLORS.orange,
                fillColor: COLORS.orange,
                fillOpacity: 0.9,
                weight: 3,
              }}
            >
              <Popup>🏭 Warehouse</Popup>
            </CircleMarker>
          )}

          {/* Stop markers */}
          <StopMarkers route={driver?.route} stops={driver?.stops} />

          {/* Traffic overlay - only visible if hazards are 'scanned' or explicitly enabled */}
          {showHazards && <TrafficOverlay trafficEdges={trafficEdges} />}

          {/* GPS dot */}
          {driverPos && <AnimatedGPSDot lat={driver.lat} lng={driver.lng} />}
        </MapContainer>
      </div>

      {/* Intelligence Toggle button */}
      <View style={styles.actionButtons}>
        <TouchableOpacity
          style={[styles.intelBtn, scanning && { opacity: 0.6 }]}
          onPress={() => setShowHazards(prev => !prev)}
          activeOpacity={0.8}
        >
          <Text style={styles.intelBtnText}>
            {showHazards ? '👀 HIDE HAZARDS' : '🛰️ VIEW SCAN'}
          </Text>
        </TouchableOpacity>

        <TouchableOpacity
          style={[styles.testBtn, scanning && { opacity: 0.6 }]}
          onPress={handleTestImpact}
          activeOpacity={0.8}
          disabled={scanning}
        >
          <Text style={styles.testBtnText}>
            {scanning ? '📡 PROCESSING...' : '🚨 TEST IMPACT'}
          </Text>
        </TouchableOpacity>
      </View>

      {/* Route Intelligence Modal */}
      <Modal
        visible={showIntelligence}
        transparent={true}
        animationType="slide"
        onRequestClose={() => setShowIntelligence(false)}
      >
        <View style={styles.modalOverlay}>
          <View style={styles.modalContent}>
            <View style={styles.modalHeader}>
              <Text style={styles.modalTitle}>Route Intelligence</Text>
              <TouchableOpacity onPress={() => setShowIntelligence(false)}>
                <Text style={styles.closeText}>✕</Text>
              </TouchableOpacity>
            </View>

            <ScrollView style={styles.modalScroll}>
              <Text style={styles.scanSummary}>
                Optimized route scan complete. Found {routeIncidents.length} active conditions.
              </Text>

              {routeIncidents.length === 0 ? (
                <View style={styles.clearPath}>
                  <Text style={styles.clearPathText}>✅ All clear. No traffic or weather obstructions detected on your path.</Text>
                </View>
              ) : (
                routeIncidents.map((item, idx) => (
                  <View key={idx} style={[styles.incidentCard, item.type === 'weather' && styles.weatherCard]}>
                    <Text style={styles.incidentIcon}>{item.type === 'traffic' ? '🚥' : '⛈️'}</Text>
                    <View style={styles.incidentInfo}>
                      <Text style={styles.incidentTitle}>{item.label}</Text>
                      <Text style={styles.incidentDetail}>
                        {item.type === 'traffic'
                          ? `Intensity: ${item.level} | Cause: ${item.reason}`
                          : `Impact: Reduced Visibility in ${item.zone} Zone`
                        }
                      </Text>
                    </View>
                  </View>
                ))
              )}

              <View style={{ height: 20 }} />
            </ScrollView>

            <TouchableOpacity
              style={styles.ackBtn}
              onPress={() => setShowIntelligence(false)}
            >
              <Text style={styles.ackBtnText}>ACKNOWLEDGE</Text>
            </TouchableOpacity>
          </View>
        </View>
      </Modal>

      {/* Follow toggle button */}
      <TouchableOpacity
        style={[styles.followBtn, followDriver && styles.followBtnActive]}
        onPress={() => setFollowDriver(f => !f)}
        activeOpacity={0.8}
      >
        <Text style={styles.followBtnText}>
          {followDriver ? '🎯 Following' : '🗺️ Free Pan'}
        </Text>
      </TouchableOpacity>

      {/* Progress overlay */}
      {driver && driver.status === 'on_route' && (
        <View style={styles.progressOverlay}>
          <View style={styles.progressBar}>
            <View style={[styles.progressFill, { width: `${(driver.progress || 0) * 100}%` }]} />
          </View>
          <Text style={styles.progressText}>
            {Math.round((driver.progress || 0) * 100)}% → Stop {(driver.current_stop || 0) + 1}/{driver.total_stops || '?'}
          </Text>
        </View>
      )}
    </View>
  );
}

function getStatusColor(status) {
  switch (status) {
    case 'on_route': return COLORS.accent;
    case 'delayed': return COLORS.orange;
    case 'completed': return COLORS.green;
    case 'rerouting': return COLORS.blue;
    default: return COLORS.textMuted;
  }
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: COLORS.bg,
    position: 'relative',
  },
  fallbackText: {
    color: COLORS.textSecondary,
    textAlign: 'center',
    marginTop: 100,
    fontSize: 16,
  },
  statusBar: {
    position: 'absolute',
    top: 12,
    left: 12,
    right: 12,
    zIndex: 1000,
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    backgroundColor: 'rgba(10, 14, 39, 0.88)',
    borderRadius: 14,
    paddingHorizontal: 16,
    paddingVertical: 10,
    borderWidth: 1,
    borderColor: COLORS.border,
    backdropFilter: 'blur(12px)',
  },
  statusLeft: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  connDot: {
    width: 8,
    height: 8,
    borderRadius: 4,
  },
  statusText: {
    fontSize: 14,
    fontWeight: '700',
    color: COLORS.white,
  },
  statusRight: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  statusBadge: {
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: 8,
  },
  statusBadgeText: {
    fontSize: 11,
    fontWeight: '800',
    color: COLORS.bg,
    letterSpacing: 0.5,
  },
  progressOverlay: {
    position: 'absolute',
    bottom: 20,
    left: 16,
    right: 16,
    zIndex: 1000,
    backgroundColor: 'rgba(10, 14, 39, 0.88)',
    borderRadius: 14,
    padding: 14,
    borderWidth: 1,
    borderColor: COLORS.border,
  },
  progressBar: {
    height: 6,
    backgroundColor: 'rgba(78, 140, 255, 0.2)',
    borderRadius: 3,
    marginBottom: 8,
    overflow: 'hidden',
  },
  progressFill: {
    height: '100%',
    backgroundColor: COLORS.accent,
    borderRadius: 3,
  },
  progressText: {
    fontSize: 13,
    fontWeight: '600',
    color: COLORS.textSecondary,
    textAlign: 'center',
  },
  followBtn: {
    position: 'absolute',
    top: 56,
    right: 12,
    zIndex: 1000,
    backgroundColor: 'rgba(10, 14, 39, 0.85)',
    borderRadius: 20,
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderWidth: 1,
    borderColor: COLORS.border,
  },
  followBtnActive: {
    borderColor: COLORS.accent,
    backgroundColor: 'rgba(0, 212, 170, 0.1)',
  },
  followBtnText: {
    fontSize: 11,
    fontWeight: '700',
    color: COLORS.textSecondary,
  },
  intelBtn: {
    backgroundColor: 'rgba(78, 140, 255, 0.9)',
    borderRadius: 20,
    paddingHorizontal: 16,
    paddingVertical: 10,
    borderWidth: 1,
    borderColor: '#fff',
    shadowColor: COLORS.blue,
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.3,
    shadowRadius: 8,
    elevation: 5,
  },
  actionButtons: {
    position: 'absolute',
    top: 100,
    right: 12,
    zIndex: 1000,
    gap: 10,
    alignItems: 'flex-end',
  },
  testBtn: {
    backgroundColor: 'rgba(255, 71, 87, 0.95)',
    borderRadius: 20,
    paddingHorizontal: 16,
    paddingVertical: 10,
    borderWidth: 1,
    borderColor: '#fff',
    shadowColor: COLORS.red,
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.4,
    shadowRadius: 8,
    elevation: 5,
  },
  testBtnText: {
    fontSize: 12,
    fontWeight: '800',
    color: '#fff',
    letterSpacing: 0.5,
  },
  intelBtnText: {
    fontSize: 12,
    fontWeight: '800',
    color: '#fff',
    letterSpacing: 0.5,
  },
  modalOverlay: {
    flex: 1,
    backgroundColor: 'rgba(0, 5, 20, 0.85)',
    justifyContent: 'flex-end',
  },
  modalContent: {
    backgroundColor: COLORS.bgCard,
    borderTopLeftRadius: 24,
    borderTopRightRadius: 24,
    padding: 24,
    maxHeight: '80%',
    borderTopWidth: 1,
    borderTopColor: COLORS.border,
  },
  modalHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 20,
  },
  modalTitle: {
    fontSize: 20,
    fontWeight: '800',
    color: COLORS.white,
    letterSpacing: 0.5,
  },
  closeText: {
    fontSize: 22,
    color: COLORS.textMuted,
    padding: 4,
  },
  scanSummary: {
    fontSize: 14,
    color: COLORS.textSecondary,
    marginBottom: 20,
    lineHeight: 20,
  },
  clearPath: {
    backgroundColor: 'rgba(34, 217, 138, 0.1)',
    borderRadius: 16,
    padding: 20,
    borderWidth: 1,
    borderColor: 'rgba(34, 217, 138, 0.3)',
  },
  clearPathText: {
    color: COLORS.green,
    fontWeight: '600',
    textAlign: 'center',
    fontSize: 14,
  },
  incidentCard: {
    flexDirection: 'row',
    backgroundColor: 'rgba(255, 71, 87, 0.08)',
    borderRadius: 16,
    padding: 16,
    marginBottom: 12,
    borderWidth: 1,
    borderColor: 'rgba(255, 71, 87, 0.2)',
    alignItems: 'center',
  },
  weatherCard: {
    backgroundColor: 'rgba(254, 202, 87, 0.08)',
    borderColor: 'rgba(254, 202, 87, 0.2)',
  },
  incidentIcon: {
    fontSize: 24,
    marginRight: 16,
  },
  incidentInfo: {
    flex: 1,
  },
  incidentTitle: {
    fontSize: 15,
    fontWeight: '700',
    color: COLORS.white,
    marginBottom: 4,
  },
  incidentDetail: {
    fontSize: 12,
    color: COLORS.textSecondary,
  },
  ackBtn: {
    backgroundColor: COLORS.accent,
    borderRadius: 16,
    paddingVertical: 16,
    alignItems: 'center',
    marginTop: 10,
  },
  ackBtnText: {
    color: COLORS.bg,
    fontSize: 15,
    fontWeight: '800',
    letterSpacing: 1,
  },
});
