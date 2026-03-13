import React, { useState, useEffect, useRef } from 'react';
import { View, Text, StyleSheet, ScrollView, TouchableOpacity, Platform, ActivityIndicator } from 'react-native';
import axios from 'axios';
import { COLORS, BACKEND_URL, TRICHY_CENTER, STATUS_COLORS } from '../constants/api';
import { useSocket } from '../hooks/useSocket';
import AlertPopup from '../components/AlertPopup';

// Web-only map imports
let MapContainer, TileLayer, CircleMarker, Polyline, Popup, useMap;
if (Platform.OS === 'web') {
    const RL = require('react-leaflet');
    MapContainer = RL.MapContainer;
    TileLayer = RL.TileLayer;
    CircleMarker = RL.CircleMarker;
    Polyline = RL.Polyline;
    Popup = RL.Popup;
    useMap = RL.useMap;
}

function MapUpdater({ center }) {
    const map = useMap();
    useEffect(() => {
        if (center) map.panTo(center, { animate: true });
        // Fix Leaflet tile loading gaps
        setTimeout(() => map.invalidateSize(), 100);
    }, [center]);
    return null;
}

const DRIVER_COLORS = [
    '#22d98a', '#4e8cff', '#ff4757', '#feca57', '#a855f7',
    '#00d4aa', '#ff6b6b', '#1e90ff', '#ffa502', '#7d5fff'
];

export default function ManagerHubScreen({ navigation }) {
    const [view, setView] = useState('map'); // 'map' | 'stats'
    const [drivers, setDrivers] = useState([]);
    const [stats, setStats] = useState(null);
    const [trafficEdges, setTrafficEdges] = useState([]);
    const [selectedDriver, setSelectedDriver] = useState(null);
    const { on } = useSocket();

    const fetchData = async () => {
        try {
            const [dRes, sRes, tRes] = await Promise.all([
                axios.get(`${BACKEND_URL}/drivers`),
                axios.get(`${BACKEND_URL}/fleet_stats`),
                axios.get(`${BACKEND_URL}/traffic_edges`)
            ]);
            setDrivers(dRes.data || []);
            setStats(sRes.data);
            setTrafficEdges(Object.values(tRes.data || {}));
        } catch (e) {
            console.warn('Manager data fetch failed', e);
        }
    };

    useEffect(() => {
        fetchData();
        const inv = setInterval(fetchData, 5000);
        return () => clearInterval(inv);
    }, []);

    useEffect(() => {
        const u1 = on('gps_update', (data) => {
            setDrivers(prev => prev.map(d => d.id === data.driver_id ? { ...d, ...data } : d));
        });
        const u1b = on('gps_batch_update', (batch) => {
            setDrivers(prev => {
                const map = new Map(prev.map(d => [d.id, d]));
                batch.forEach(update => {
                    if (map.has(update.driver_id)) {
                        map.set(update.driver_id, { ...map.get(update.driver_id), ...update });
                    }
                });
                return Array.from(map.values());
            });
        });
        const u2 = on('fleet_stats', (data) => setStats(data));
        const u3 = on('traffic_update', (data) => {
            setTrafficEdges(prev => {
                const filtered = prev.filter(e => e.edge_id !== data.edge_id);
                if (data.level !== 'CLEAR') filtered.push(data);
                return filtered;
            });
        });
        const u4 = on('route_updated', (data) => {
            setDrivers(prev => prev.map(d => d.id === data.driver_id ? {
                ...d,
                stop_coords: data.new_route,
                stops: data.stops || d.stops,
                road_path: data.road_path,
                sequence: data.sequence,
                etas: data.etas
            } : d));
        });

        return () => {
            if (u1) u1();
            if (u1b) u1b();
            if (u2) u2();
            if (u3) u3();
            if (u4) u4();
        };
    }, [on]);

    const getDriverColor = (id) => {
        const idx = parseInt(id) || 0;
        return DRIVER_COLORS[idx % DRIVER_COLORS.length];
    };

    const getStatusColor = (status) => {
        return STATUS_COLORS[status] || COLORS.textMuted;
    };

    return (
        <View style={styles.container}>
            <AlertPopup driverId="all" />
            <View style={styles.header}>
                <View>
                    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}>
                        <TouchableOpacity onPress={() => setView(view === 'map' ? 'stats' : 'map')}>
                            <Text style={{ fontSize: 20 }}>📊</Text>
                        </TouchableOpacity>
                        <Text style={styles.title}>LogiRoute Ops</Text>
                    </View>
                    <Text style={styles.subtitle}>{drivers.length} Vehicles Online</Text>
                </View>
                <TouchableOpacity
                    style={styles.exitBtn}
                    onPress={() => navigation.goBack()}
                >
                    <Text style={styles.exitBtnText}>EXIT HUB</Text>
                </TouchableOpacity>
            </View>

            {/* Dashboard HUD */}
            <View style={styles.hud}>
                <View style={styles.hudItem}>
                    <Text style={styles.hudLabel}>FLEET HEALTH</Text>
                    <Text style={[styles.hudValue, { color: COLORS.accent }]}>
                        {Math.round((stats?.success_rate || 1) * 100)}%
                    </Text>
                </View>
                <View style={[styles.hudItem, { borderLeftWidth: 1, borderLeftColor: COLORS.border }]}>
                    <Text style={styles.hudLabel}>LATENCY / DELAY</Text>
                    <Text style={[styles.hudValue, { color: COLORS.orange }]}>{stats?.delayed || 0}</Text>
                </View>
                <View style={[styles.hudItem, { borderLeftWidth: 1, borderLeftColor: COLORS.border }]}>
                    <Text style={styles.hudLabel}>SYSTEM STATE</Text>
                    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}>
                        <View style={{ width: 8, height: 8, borderRadius: 4, backgroundColor: COLORS.accent, opacity: (stats?.system_ticks % 2 === 0) ? 1 : 0.3 }} />
                        <Text style={[styles.hudValue, { color: COLORS.white, fontSize: 14 }]}>
                            {stats?.system_ticks ? 'LIVE DATA' : 'STOPPED'}
                        </Text>
                    </View>
                </View>
            </View>

            {view === 'map' ? (
                <View style={styles.mainContent}>
                    <View style={styles.mapContainer}>
                        {Platform.OS === 'web' ? (
                            <div style={{ width: '100%', height: '100%', borderRadius: 24, overflow: 'hidden' }}>
                                <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
                                <MapContainer
                                    center={TRICHY_CENTER}
                                    zoom={12}
                                    style={{ width: '100%', height: '100%' }}
                                >
                                    <TileLayer
                                        url="https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png"
                                        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/attributions">CARTO</a>'
                                    />

                                    {/* Logistics Hub (Depot) */}
                                    <CircleMarker
                                        center={TRICHY_CENTER}
                                        radius={12}
                                        pathOptions={{ color: COLORS.accent, fillColor: COLORS.bg, fillOpacity: 1, weight: 3 }}
                                    >
                                        <Popup><strong>Logistics Hub</strong><br />Main Distribution Center</Popup>
                                    </CircleMarker>

                                    {/* Traffic Heatmap */}
                                    {trafficEdges.map((edge, i) => (
                                        <Polyline
                                            key={`t-${i}`}
                                            positions={edge.coords || []}
                                            pathOptions={{
                                                color: edge.color || COLORS.red,
                                                weight: 6,
                                                opacity: 0.6,
                                                dashArray: '10, 10'
                                            }}
                                        />
                                    ))}

                                    {/* All Driver Routes & Markers */}
                                    {drivers.map(d => {
                                        const path = d.road_path || d.route || [];
                                        const color = getDriverColor(d.id);
                                        const isSelected = selectedDriver?.id === d.id;

                                        return (
                                            <React.Fragment key={d.id}>
                                                {path.length > 1 && (
                                                    <Polyline
                                                        positions={path}
                                                        pathOptions={{
                                                            color: color,
                                                            weight: isSelected ? 5 : 3,
                                                            opacity: isSelected ? 1 : 0.5
                                                        }}
                                                    />
                                                )}

                                                <CircleMarker
                                                    center={[d.lat, d.lng]}
                                                    radius={isSelected ? 10 : 7}
                                                    pathOptions={{
                                                        fillColor: color,
                                                        fillOpacity: 1,
                                                        color: '#fff',
                                                        weight: 2
                                                    }}
                                                    eventHandlers={{ click: () => setSelectedDriver(d) }}
                                                >
                                                    <Popup>
                                                        <div style={{ background: COLORS.bg, color: COLORS.white, padding: '8px', borderRadius: '8px', minWidth: '150px' }}>
                                                            <strong style={{ color: color, fontSize: '14px' }}>Unit #{d.id}</strong><br />
                                                            <div style={{ marginTop: '5px', fontSize: '12px' }}>
                                                                Status: <span style={{ color: getStatusColor(d.status), fontWeight: 'bold' }}>{d.status.toUpperCase()}</span><br />
                                                                Progress: {Math.round((d.progress || 0) * 100)}%<br />
                                                                Distance: {d.total_distance?.toFixed(1)}km
                                                            </div>
                                                        </div>
                                                    </Popup>
                                                </CircleMarker>
                                                {/* Stops (Always show, color-coded to driver) */}
                                                {d.stop_coords && d.stop_coords.map((scp, si) => {
                                                    const stopReached = (d.current_stop_index || 0) > si;
                                                    return (
                                                        <CircleMarker
                                                            key={`s-${d.id}-${si}`}
                                                            center={scp}
                                                            radius={isSelected ? 6 : 4}
                                                            pathOptions={{
                                                                color: color,
                                                                fillColor: stopReached ? COLORS.textMuted : (isSelected ? color : '#fff'),
                                                                fillOpacity: stopReached ? 0.2 : (isSelected ? 1 : 0.6),
                                                                opacity: stopReached ? 0.2 : (isSelected ? 1 : 0.6),
                                                                weight: isSelected ? 3 : 1
                                                            }}
                                                        >
                                                            <Popup>
                                                                <div style={{ padding: '8px', minWidth: '100px' }}>
                                                                    <strong style={{ color: color }}>Unit #{d.id} - Stop {si + 1}</strong><br />
                                                                    <span style={{ fontSize: '12px' }}>{d.stops?.[si] || 'Delivery Point'}</span><br />
                                                                    <span style={{ fontSize: '11px', color: getStatusColor(stopReached ? 'completed' : 'idle') }}>
                                                                        {stopReached ? '✅ DELIVERED' : '🕒 PENDING'}
                                                                    </span>
                                                                </div>
                                                            </Popup>
                                                        </CircleMarker>
                                                    );
                                                })}
                                            </React.Fragment>
                                        );
                                    })}
                                    {selectedDriver && <MapUpdater center={[selectedDriver.lat, selectedDriver.lng]} />}
                                </MapContainer>
                            </div>
                        ) : (
                            <Text style={{ color: '#fff', textAlign: 'center', marginTop: 100 }}>Interactive Intel Map only on Web Console</Text>
                        )}
                    </View>

                    {/* Left Sidebar: Driver Control Panel */}
                    <View style={styles.sidebar}>
                        <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginBottom: 20 }}>
                            <Text style={styles.sidebarTitle}>FLEET STATUS</Text>
                            <View style={styles.statusIndicator} />
                        </View>
                        <ScrollView>
                            {drivers.map(d => {
                                const color = getDriverColor(d.id);
                                const isSelected = selectedDriver?.id === d.id;
                                const statusColor = getStatusColor(d.status);

                                return (
                                    <TouchableOpacity
                                        key={d.id}
                                        style={[
                                            styles.driverCard,
                                            isSelected && styles.driverCardActive,
                                            { borderLeftColor: color }
                                        ]}
                                        onPress={() => setSelectedDriver(d)}
                                    >
                                        <View style={styles.cardHeader}>
                                            <Text style={styles.driverId}>ID: {d.id}</Text>
                                            <View style={[styles.statusIndicator, { backgroundColor: statusColor, width: 10, height: 10 }]} />
                                        </View>

                                        <View style={styles.progressContainer}>
                                            <View style={styles.progressBg}>
                                                <View style={[styles.progressFill, { width: `${(d.progress || 0) * 100}%`, backgroundColor: color }]} />
                                            </View>
                                            <Text style={styles.progressText}>{Math.round((d.progress || 0) * 100)}%</Text>
                                        </View>

                                        <View style={styles.cardFooter}>
                                            <Text style={[styles.etaText, { color: statusColor }]}>{d.status.toUpperCase()}</Text>
                                            <Text style={styles.distText}>{d.total_distance?.toFixed(1)} km</Text>
                                        </View>

                                        {d.stops && d.stops.length > 0 && (
                                            <View style={styles.miniStopList}>
                                                <Text style={styles.miniStopLabel} numberOfLines={1}>
                                                    📍 {d.stops[d.current_stop_index || 0] || 'Warehouse'}
                                                </Text>
                                                <Text style={styles.miniStopSub}>
                                                    {d.stops.length - (d.current_stop_index || 0)} stops to go
                                                </Text>
                                            </View>
                                        )}
                                    </TouchableOpacity>
                                );
                            })}
                        </ScrollView>
                    </View>
                </View>
            ) : (
                <ScrollView style={styles.statsContainer}>
                    {stats ? (
                        <View style={styles.statsGrid}>
                            <View style={styles.statCard}>
                                <Text style={styles.statLabel}>COMPLETED ON-TIME</Text>
                                <Text style={[styles.statValue, { color: COLORS.green }]}>{stats.on_time}</Text>
                            </View>
                            <View style={styles.statCard}>
                                <Text style={styles.statLabel}>SYSTEM DELAYED</Text>
                                <Text style={[styles.statValue, { color: COLORS.orange }]}>{stats.delayed}</Text>
                            </View>
                            <View style={styles.statCard}>
                                <Text style={styles.statLabel}>CRITICAL RESPONSE</Text>
                                <Text style={[styles.statValue, { color: COLORS.red }]}>{stats.critical || 0}</Text>
                            </View>
                            <View style={styles.statCard}>
                                <Text style={styles.statLabel}>SYSTEM EFFICIENCY</Text>
                                <Text style={[styles.statValue, { color: COLORS.blue }]}>{Math.round(stats.success_rate * 100)}%</Text>
                            </View>
                        </View>
                    ) : <ActivityIndicator color={COLORS.accent} />}

                    <Text style={styles.sectionTitle}>Unit Intelligence Report</Text>
                    {drivers.map(d => (
                        <View key={d.id} style={styles.driverRow}>
                            <Text style={styles.driverRowId}>Unit #{d.id}</Text>
                            <View style={styles.driverRowStatus}>
                                <View style={[styles.statusBadge, { backgroundColor: getStatusColor(d.status) + '22' }]}>
                                    <Text style={[styles.statusBadgeText, { color: getStatusColor(d.status) }]}>{d.status.toUpperCase()}</Text>
                                </View>
                            </View>
                            <Text style={styles.driverRowDist}>{d.total_distance?.toFixed(1)} km traveled</Text>
                        </View>
                    ))}
                </ScrollView>
            )}
        </View>
    );
}

const styles = StyleSheet.create({
    container: {
        flex: 1,
        backgroundColor: COLORS.bg,
    },
    header: {
        flexDirection: 'row',
        justifyContent: 'space-between',
        alignItems: 'center',
        paddingHorizontal: 24,
        paddingVertical: 16,
        backgroundColor: COLORS.bgCard,
        zIndex: 10,
    },
    title: {
        fontSize: 22,
        fontWeight: '900',
        color: COLORS.white,
        letterSpacing: -0.5,
    },
    subtitle: {
        fontSize: 12,
        color: COLORS.textMuted,
        fontWeight: '600',
        marginTop: -2,
    },
    exitBtn: {
        backgroundColor: 'rgba(255, 71, 87, 0.1)',
        paddingHorizontal: 16,
        paddingVertical: 8,
        borderRadius: 10,
        borderWidth: 1,
        borderColor: 'rgba(255, 71, 87, 0.2)',
    },
    exitBtnText: {
        fontSize: 11,
        fontWeight: '800',
        color: COLORS.red,
        letterSpacing: 1,
    },
    hud: {
        flexDirection: 'row',
        backgroundColor: 'rgba(10, 14, 39, 0.8)',
        marginHorizontal: 24,
        marginTop: -10,
        borderRadius: 20,
        padding: 16,
        borderWidth: 1,
        borderColor: COLORS.border,
        zIndex: 20,
        backdropFilter: 'blur(10px)',
        boxShadow: '0 8px 32px rgba(0,0,0,0.4)',
    },
    hudItem: {
        flex: 1,
        alignItems: 'center',
        justifyContent: 'center',
    },
    hudLabel: {
        fontSize: 9,
        fontWeight: '800',
        color: COLORS.textMuted,
        letterSpacing: 1,
        marginBottom: 4,
    },
    hudValue: {
        fontSize: 20,
        fontWeight: '900',
    },
    mainContent: {
        flex: 1,
        flexDirection: 'row',
        padding: 24,
        gap: 20,
    },
    mapContainer: {
        flex: 3,
        borderRadius: 24,
        overflow: 'hidden',
        boxShadow: '0 12px 48px rgba(0,0,0,0.5)',
        borderWidth: 1,
        borderColor: COLORS.border,
    },
    sidebar: {
        flex: 1,
        backgroundColor: COLORS.bgCard,
        borderRadius: 24,
        padding: 20,
        borderWidth: 1,
        borderColor: COLORS.border,
    },
    sidebarTitle: {
        fontSize: 12,
        fontWeight: '900',
        color: COLORS.textMuted,
        letterSpacing: 2,
        marginBottom: 20,
    },
    driverCard: {
        backgroundColor: 'rgba(255,255,255,0.03)',
        borderRadius: 16,
        padding: 16,
        marginBottom: 12,
        borderLeftWidth: 4,
        borderWidth: 1,
        borderColor: 'rgba(78, 140, 255, 0.1)',
    },
    driverCardActive: {
        backgroundColor: 'rgba(78, 140, 255, 0.08)',
        borderColor: 'rgba(78, 140, 255, 0.3)',
        boxShadow: '0 4px 12px rgba(0,0,0,0.2)',
    },
    cardHeader: {
        flexDirection: 'row',
        justifyContent: 'space-between',
        alignItems: 'center',
        marginBottom: 12,
    },
    driverId: {
        color: COLORS.white,
        fontSize: 15,
        fontWeight: '800',
    },
    statusIndicator: {
        width: 8,
        height: 8,
        borderRadius: 4,
    },
    progressContainer: {
        flexDirection: 'row',
        alignItems: 'center',
        gap: 10,
        marginBottom: 12,
    },
    progressBg: {
        flex: 1,
        height: 4,
        backgroundColor: 'rgba(255,255,255,0.05)',
        borderRadius: 2,
        overflow: 'hidden',
    },
    progressFill: {
        height: '100%',
        borderRadius: 2,
    },
    progressText: {
        fontSize: 11,
        fontWeight: '700',
        color: COLORS.textSecondary,
        minWidth: 30,
    },
    cardFooter: {
        flexDirection: 'row',
        justifyContent: 'space-between',
    },
    etaText: {
        fontSize: 10,
        fontWeight: '800',
        color: COLORS.accent,
    },
    distText: {
        fontSize: 10,
        fontWeight: '600',
        color: COLORS.textMuted,
    },
    miniStopList: {
        marginTop: 10,
        paddingTop: 8,
        borderTopWidth: 1,
        borderTopColor: 'rgba(255,255,255,0.06)',
    },
    miniStopLabel: {
        fontSize: 10,
        fontWeight: '800',
        color: COLORS.white,
    },
    miniStopSub: {
        fontSize: 9,
        color: COLORS.textMuted,
        marginTop: 2,
        fontWeight: '600',
        letterSpacing: 0.3,
    }
});
