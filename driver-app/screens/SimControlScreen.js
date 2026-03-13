import React, { useState, useEffect } from 'react';
import { View, Text, StyleSheet, ScrollView, TouchableOpacity, Platform, ActivityIndicator } from 'react-native';
import axios from 'axios';
import { COLORS, BACKEND_URL } from '../constants/api';
import { useSocket } from '../hooks/useSocket';

const TRAFFIC_LEVELS = [
    { label: 'LOW', code: 'LOW', color: COLORS.greenGlow, mult: '1.2x' },
    { label: 'MEDIUM', code: 'MEDIUM', color: COLORS.blueGlow, mult: '2.0x' },
    { label: 'HIGH', code: 'EXTREME', color: COLORS.orange, mult: '4.0x' },
    { label: 'CRITICAL', code: 'UNEXPECTED', color: COLORS.red, mult: '6.0x' },
];

const WEATHER_TYPES = [
    { label: 'Heavy Rain', icon: '🌧️', mult: 1.8, color: '#4e8cff' },
    { label: 'Thunderstorm', icon: '⛈️', mult: 2.5, color: '#ff4757' },
    { label: 'Dense Fog', icon: '🌫️', mult: 1.5, color: '#feca57' },
];

export default function SimControlScreen({ navigation }) {
    const [targetDriver, setTargetDriver] = useState('001');
    const [targetZone, setTargetZone] = useState('all');
    const [reason, setReason] = useState('Accident');
    const [loading, setLoading] = useState(false);
    const [logs, setLogs] = useState([{ msg: 'Simulator ready for commands.', type: 'sys', time: new Date().toLocaleTimeString() }]);
    const { emit, on } = useSocket();

    useEffect(() => {
        const cleanup1 = on('traffic_result', (res) => {
            addLog(`SUCCESS: ${res.level} incident on ${res.edge}.`, 'traffic');
            setLoading(false);
        });
        const cleanup2 = on('weather_result', (res) => {
            addLog(`SUCCESS: Weather applied to ${res.affected_count || 'all'} segments.`, 'weather');
            setLoading(false);
        });
        const cleanup3 = on('error', (err) => {
            addLog(`ERROR: ${err.message}`, 'error');
            setLoading(false);
        });
        const cleanup4 = on('order_injected', (res) => {
            addLog(`SUCCESS: New order added.`, 'sys');
            setLoading(false);
        });

        return () => {
            cleanup1(); cleanup2(); cleanup3(); cleanup4();
        };
    }, [on]);

    const addLog = (msg, type = 'sys') => {
        setLogs(prev => [{ msg, type, time: new Date().toLocaleTimeString() }, ...prev].slice(0, 50));
    };

    const injectTraffic = (level) => {
        setLoading(true);
        addLog(`Injecting ${level.label} traffic for Driver #${targetDriver}...`, 'traffic');
        emit('create_traffic', {
            level: level.code,
            reason: reason,
            driver_id: targetDriver === 'all' ? null : targetDriver,
        });
    };

    const injectWeather = (type) => {
        setLoading(true);
        addLog(`Applying ${type.label} to ${targetZone.toUpperCase()} zone...`, 'weather');
        emit('apply_weather', {
            multiplier: type.mult,
            zone: targetZone,
        });
    };

    const injectNewOrder = () => {
        if (targetDriver === 'all') {
            addLog('ERROR: Select a specific driver for New Order.', 'error');
            return;
        }
        setLoading(true);
        const randomStops = ['Central Market', 'Railway Junction', 'Main Guard Gate', 'TVS Tollgate', 'Cauvery Bridge'];
        const stop = randomStops[Math.floor(Math.random() * randomStops.length)];

        addLog(`Adding new order '${stop}' for Driver #${targetDriver}...`, 'sys');
        emit('new_order', {
            driver_id: targetDriver,
            address: stop
        });
    };

    const resetSimulation = () => {
        if (!confirm('RESET ALL FLEET DATA? This clears all routes and stops.')) return;
        addLog('Resetting entire simulation state...', 'sys');
        emit('reset', {});
    };

    return (
        <ScrollView style={styles.container} contentContainerStyle={styles.content}>
            <View style={styles.header}>
                <View style={{ flex: 1 }}>
                    <Text style={styles.title}>Sim Controller <Text style={{ color: COLORS.red }}>LIVE</Text></Text>
                    <Text style={styles.headerSub}>Inject live network disruption events</Text>
                </View>
                <TouchableOpacity
                    style={styles.exitBtn}
                    onPress={() => navigation.goBack()}
                >
                    <Text style={styles.exitBtnText}>EXIT</Text>
                </TouchableOpacity>
            </View>

            {/* Traffic Section */}
            <View style={styles.card}>
                <Text style={styles.cardLabel}>🚨 TRAFFIC INJECTION</Text>

                <View style={styles.selectRow}>
                    <Text style={styles.smallLabel}>Target Driver:</Text>
                    <ScrollView horizontal style={styles.pickerScroll}>
                        {['001', '002', '003', '004', '005', '006', '007', '008', '009', '010', 'all'].map(id => (
                            <TouchableOpacity
                                key={id}
                                onPress={() => setTargetDriver(id)}
                                style={[styles.miniBtn, targetDriver === id && styles.miniBtnActive]}
                            >
                                <Text style={[styles.miniBtnText, targetDriver === id && styles.miniBtnTextActive]}>#{id}</Text>
                            </TouchableOpacity>
                        ))}
                    </ScrollView>
                </View>

                <View style={styles.buttonGrid}>
                    {TRAFFIC_LEVELS.map(level => (
                        <TouchableOpacity
                            key={level.code}
                            onPress={() => injectTraffic(level)}
                            style={styles.actionBtn}
                            activeOpacity={0.7}
                        >
                            <Text style={[styles.actionBtnLabel, { color: level.color }]}>{level.label}</Text>
                            <Text style={styles.actionBtnMult}>{level.mult}</Text>
                        </TouchableOpacity>
                    ))}
                </View>

                <View style={styles.reasonRow}>
                    {['Accident', 'Congestion', 'Construction'].map(r => (
                        <TouchableOpacity key={r} onPress={() => setReason(r)} style={[styles.tag, reason === r && styles.tagActive]}>
                            <Text style={[styles.tagText, reason === r && styles.tagTextActive]}>{r}</Text>
                        </TouchableOpacity>
                    ))}
                </View>
            </View>

            {/* Weather Section */}
            <View style={styles.card}>
                <Text style={styles.cardLabel}>⛈️ WEATHER EVENTS</Text>

                <View style={styles.selectRow}>
                    <Text style={styles.smallLabel}>Target Zone:</Text>
                    <ScrollView horizontal style={styles.pickerScroll}>
                        {['all', 'north', 'south', 'east', 'west'].map(z => (
                            <TouchableOpacity
                                key={z}
                                onPress={() => setTargetZone(z)}
                                style={[styles.miniBtn, targetZone === z && styles.miniBtnActive]}
                            >
                                <Text style={[styles.miniBtnText, targetZone === z && styles.miniBtnTextActive]}>{z.toUpperCase()}</Text>
                            </TouchableOpacity>
                        ))}
                    </ScrollView>
                </View>

                <View style={styles.weatherGrid}>
                    {WEATHER_TYPES.map(w => (
                        <TouchableOpacity
                            key={w.label}
                            onPress={() => injectWeather(w)}
                            style={[styles.weatherBtn, { borderColor: w.color + '44' }]}
                        >
                            <Text style={styles.weatherIcon}>{w.icon}</Text>
                            <View>
                                <Text style={styles.weatherTitle}>{w.label}</Text>
                                <Text style={styles.weatherDesc}>{w.mult}x Delay Factor</Text>
                            </View>
                        </TouchableOpacity>
                    ))}
                </View>
            </View>

            {/* New Order Section */}
            <View style={styles.card}>
                <Text style={styles.cardLabel}>📦 NEW ORDER INJECTION</Text>
                <TouchableOpacity
                    onPress={injectNewOrder}
                    style={[styles.actionBtn, { borderColor: COLORS.accent, backgroundColor: COLORS.accent + '11' }]}
                >
                    <Text style={[styles.actionBtnLabel, { color: COLORS.accent }]}>ADD STOP TO UNIT #{targetDriver}</Text>
                    <Text style={styles.tapHint}>Forces immediate re-optimization</Text>
                </TouchableOpacity>
            </View>

            {/* Reset Section */}
            <View style={styles.card}>
                <Text style={styles.cardLabel}>☣️ DANGER ZONE</Text>
                <TouchableOpacity
                    onPress={resetSimulation}
                    style={[styles.actionBtn, { borderColor: COLORS.red, backgroundColor: 'rgba(255, 71, 87, 0.1)' }]}
                >
                    <Text style={[styles.actionBtnLabel, { color: COLORS.red }]}>RESET ENTIRE FLEET</Text>
                    <Text style={styles.tapHint}>Clears all routes, traffic & logs</Text>
                </TouchableOpacity>
            </View>

            {/* Log Section */}
            <View style={styles.logCard}>
                <View style={styles.logHeader}>
                    <Text style={styles.cardLabel}>📜 SYSTEM LOG</Text>
                    <TouchableOpacity onPress={() => setLogs([])}><Text style={styles.clearText}>Clear</Text></TouchableOpacity>
                </View>
                <View style={styles.logContent}>
                    {logs.map((log, i) => (
                        <Text key={i} style={[styles.logText, styles[`log_${log.type}`]]}>
                            [{log.time}] {log.msg}
                        </Text>
                    ))}
                </View>
            </View>

            <View style={{ height: 40 }} />
        </ScrollView>
    );
}

const styles = StyleSheet.create({
    container: {
        flex: 1,
        backgroundColor: COLORS.bg,
    },
    content: {
        padding: 24,
        maxWidth: 600,
        alignSelf: 'center',
        width: '100%',
    },
    header: {
        marginBottom: 32,
        marginTop: Platform.OS === 'web' ? 0 : 40,
        flexDirection: 'row',
        alignItems: 'center',
    },
    exitBtn: {
        backgroundColor: 'rgba(255,255,255,0.05)',
        paddingHorizontal: 12,
        paddingVertical: 6,
        borderRadius: 8,
        borderWidth: 1,
        borderColor: COLORS.border,
    },
    exitBtnText: {
        fontSize: 11,
        fontWeight: '800',
        color: COLORS.red,
    },
    title: {
        fontSize: 24,
        fontWeight: '900',
        color: COLORS.white,
    },
    headerSub: {
        fontSize: 13,
        color: COLORS.textMuted,
        marginTop: 4,
    },
    card: {
        backgroundColor: COLORS.bgCard,
        borderRadius: 20,
        padding: 20,
        borderWidth: 1,
        borderColor: COLORS.border,
        marginBottom: 20,
    },
    cardLabel: {
        fontSize: 12,
        fontWeight: '800',
        color: COLORS.textMuted,
        marginBottom: 20,
        letterSpacing: 1,
    },
    selectRow: {
        flexDirection: 'row',
        alignItems: 'center',
        marginBottom: 20,
        gap: 12,
    },
    smallLabel: {
        fontSize: 11,
        fontWeight: '700',
        color: COLORS.textSecondary,
        width: 80,
    },
    pickerScroll: {
        flex: 1,
    },
    miniBtn: {
        paddingHorizontal: 12,
        paddingVertical: 6,
        borderRadius: 8,
        backgroundColor: 'rgba(255,255,255,0.05)',
        marginRight: 8,
        borderWidth: 1,
        borderColor: COLORS.border,
    },
    miniBtnActive: {
        backgroundColor: COLORS.accent + '22',
        borderColor: COLORS.accent,
    },
    miniBtnText: {
        fontSize: 11,
        color: COLORS.textMuted,
        fontWeight: '700',
    },
    miniBtnTextActive: {
        color: COLORS.accent,
    },
    buttonGrid: {
        flexDirection: 'row',
        flexWrap: 'wrap',
        gap: 12,
    },
    actionBtn: {
        flex: 1,
        minWidth: '45%',
        backgroundColor: 'rgba(255,255,255,0.03)',
        borderRadius: 14,
        padding: 16,
        alignItems: 'center',
        borderWidth: 1,
        borderColor: COLORS.border,
    },
    actionBtnLabel: {
        fontSize: 12,
        fontWeight: '800',
        marginBottom: 4,
    },
    actionBtnMult: {
        fontSize: 14,
        color: COLORS.textSecondary,
    },
    reasonRow: {
        flexDirection: 'row',
        marginTop: 20,
        gap: 8,
    },
    tag: {
        paddingHorizontal: 12,
        paddingVertical: 6,
        borderRadius: 12,
        backgroundColor: 'transparent',
        borderWidth: 1,
        borderColor: COLORS.border,
    },
    tagActive: {
        backgroundColor: COLORS.blue,
        borderColor: COLORS.blue,
    },
    tapHint: {
        fontSize: 9,
        color: COLORS.textMuted,
        fontWeight: '700',
        letterSpacing: 1,
    },
    messageSub: {
        fontSize: 10,
        color: COLORS.textMuted,
        marginTop: 2,
        fontStyle: 'italic',
    },
    tagText: {
        fontSize: 11,
        color: COLORS.textMuted,
        fontWeight: '700',
    },
    tagTextActive: {
        color: '#fff',
    },
    weatherGrid: {
        gap: 12,
    },
    weatherBtn: {
        flexDirection: 'row',
        alignItems: 'center',
        gap: 16,
        padding: 16,
        borderRadius: 14,
        backgroundColor: 'rgba(255,255,255,0.03)',
        borderWidth: 1,
    },
    weatherIcon: {
        fontSize: 24,
    },
    weatherTitle: {
        fontSize: 14,
        fontWeight: '800',
        color: COLORS.white,
    },
    weatherDesc: {
        fontSize: 11,
        color: COLORS.textMuted,
    },
    logCard: {
        backgroundColor: '#0a0e1a',
        borderRadius: 20,
        padding: 20,
        borderWidth: 1,
        borderColor: COLORS.border,
    },
    logHeader: {
        flexDirection: 'row',
        justifyContent: 'space-between',
        alignItems: 'center',
    },
    clearText: {
        fontSize: 11,
        color: COLORS.blue,
        fontWeight: '700',
        marginBottom: 20,
    },
    logContent: {
        maxHeight: 200,
    },
    logText: {
        fontSize: 11,
        fontFamily: Platform.OS === 'ios' ? 'Courier' : 'monospace',
        marginBottom: 6,
    },
    log_sys: { color: COLORS.accent },
    log_traffic: { color: COLORS.red },
    log_weather: { color: COLORS.blue },
    log_error: { color: COLORS.orange },
});
