import React, { useState, useEffect, useRef, useCallback } from 'react';
import axios from 'axios';
import { getSocket } from '../services/socket';
import { BACKEND_URL } from '../constants/api';

const DRIVER_IDS = ['001', '002', '003', '004', '005', '006', '007', '008', '009', '010'];
const TRAFFIC_LEVELS = ['LOW', 'MEDIUM', 'EXTREME', 'UNEXPECTED'];
const WEATHER_ZONES = ['all', 'north', 'south', 'east', 'west'];

const LEVEL_COLORS = {
    LOW: { border: 'rgba(234,179,8,0.4)', bg: 'rgba(234,179,8,0.12)', glow: '#eab308', label: '🟡 Low' },
    MEDIUM: { border: 'rgba(249,115,22,0.4)', bg: 'rgba(249,115,22,0.12)', glow: '#f97316', label: '🟠 Medium' },
    EXTREME: { border: 'rgba(239,68,68,0.4)', bg: 'rgba(239,68,68,0.12)', glow: '#ef4444', label: '🔴 Extreme' },
    UNEXPECTED: { border: 'rgba(168,85,247,0.4)', bg: 'rgba(168,85,247,0.12)', glow: '#a855f7', label: '🟣 Block' },
};

export default function SimControlsScreen() {
    const [trafficLevel, setTrafficLevel] = useState('MEDIUM');
    const [trafficDriver, setTrafficDriver] = useState('');
    const [weatherZone, setWeatherZone] = useState('all');
    const [orderDriver, setOrderDriver] = useState('001');
    const [orderAddress, setOrderAddress] = useState('');
    const [speed, setSpeed] = useState(1);
    const [paused, setPaused] = useState(false);
    const [log, setLog] = useState([]);
    const [loading, setLoading] = useState(null); // which action is loading
    const logRef = useRef(null);

    const addLog = useCallback((msg, type = 'info') => {
        const now = new Date().toLocaleTimeString('en-US', { hour12: false, hour: '2-digit', minute: '2-digit', second: '2-digit' });
        setLog(prev => [{ id: Date.now(), time: now, msg, type }, ...prev].slice(0, 60));
    }, []);

    // Speed slider → emit via socket
    const handleSpeedChange = useCallback((newSpeed) => {
        setSpeed(newSpeed);
        const socket = getSocket();
        socket.emit('set_speed', { speed: newSpeed });
        addLog(`⚡ Speed → ${newSpeed}×`, 'speed');
    }, [addLog]);

    // Pause / Resume
    const handleTogglePause = useCallback(() => {
        const next = !paused;
        setPaused(next);
        const socket = getSocket();
        socket.emit('pause', { paused: next });
        addLog(next ? '⏸️ Simulation paused' : '▶️ Simulation resumed', 'info');
    }, [paused, addLog]);

    // Reset
    const handleReset = useCallback(async () => {
        if (!window.confirm('Reset ALL routes and traffic? This cannot be undone.')) return;
        setLoading('reset');
        try {
            await axios.post(`${BACKEND_URL}/reset`);
            const socket = getSocket();
            socket.emit('reset', {});
            addLog('🔄 Simulation reset — all routes cleared', 'success');
        } catch {
            addLog('❌ Reset failed — is backend running?', 'error');
        } finally {
            setLoading(null);
        }
    }, [addLog]);

    // Inject Traffic
    const handleInjectTraffic = useCallback(async (reason) => {
        setLoading(`traffic-${reason}`);
        try {
            const res = await axios.post(`${BACKEND_URL}/simulate/traffic`, {
                level: trafficLevel,
                reason,
                driver_id: trafficDriver || null,
            });
            addLog(`🚧 ${trafficLevel} ${reason} → edge ${res.data.edge || '?'} (×${res.data.multiplier?.toFixed(1)})`, 'warning');
        } catch {
            addLog(`❌ Traffic injection failed`, 'error');
        } finally {
            setLoading(null);
        }
    }, [trafficLevel, trafficDriver, addLog]);

    // Inject Weather
    const handleInjectWeather = useCallback(async (multiplier) => {
        setLoading(`weather-${multiplier}`);
        try {
            await axios.post(`${BACKEND_URL}/simulate/weather`, { multiplier, zone: weatherZone });
            addLog(`🌧️ Weather ×${multiplier} applied to ${weatherZone} zone`, 'info');
        } catch {
            addLog(`❌ Weather injection failed`, 'error');
        } finally {
            setLoading(null);
        }
    }, [weatherZone, addLog]);

    // Clear Weather
    const handleClearWeather = useCallback(async () => {
        setLoading('clear-weather');
        try {
            await axios.post(`${BACKEND_URL}/simulate/weather`, { multiplier: 1.0, zone: 'all' });
            addLog('☀️ Weather cleared (all zones)', 'success');
        } catch {
            addLog('❌ Clear weather failed', 'error');
        } finally {
            setLoading(null);
        }
    }, [addLog]);

    // Add New Order
    const handleNewOrder = useCallback(async () => {
        if (!orderAddress.trim()) return;
        setLoading('new-order');
        try {
            const res = await axios.post(`${BACKEND_URL}/simulate/new_order`, {
                driver_id: orderDriver,
                address: orderAddress.trim(),
            });
            addLog(`📦 New order for #${orderDriver}: "${orderAddress}" → pos ${res.data.new_sequence?.join('→')}`, 'success');
            setOrderAddress('');
        } catch (err) {
            addLog(`❌ New order failed: ${err.response?.data?.error || err.message}`, 'error');
        } finally {
            setLoading(null);
        }
    }, [orderDriver, orderAddress, addLog]);

    // Listen to socket events for log
    useEffect(() => {
        const socket = getSocket();
        const onXai = d => addLog(`🤖 X-AI [#${d.driver_id}]: ${d.message?.slice(0, 80)}…`, 'info');
        const onRoute = d => addLog(`🗺️ Driver #${d.driver_id}: route ${d.reopt_type === 'INITIAL' ? 'planned' : 're-optimized'}`, 'success');
        const onTraffic = d => addLog(`🚦 Traffic: ${d.edge_id} → ${d.level} (×${d.multiplier})`, 'warning');

        socket.on('xai_alert', onXai);
        socket.on('route_updated', onRoute);
        socket.on('traffic_update', onTraffic);

        return () => {
            socket.off('xai_alert', onXai);
            socket.off('route_updated', onRoute);
            socket.off('traffic_update', onTraffic);
        };
    }, [addLog]);

    const LOG_COLORS = { info: '#94a3b8', warning: '#eab308', error: '#ef4444', success: '#22c55e', speed: '#f97316' };

    return (
        <div style={s.container}>
            {/* ── COLUMN 1: Traffic + Weather + New Order ── */}
            <div style={s.column}>

                {/* Traffic Card */}
                <div style={s.card}>
                    <h3 style={s.cardTitle}>🚧 Traffic Injection</h3>
                    <p style={s.cardSub}>Create congestion events to trigger driver re-routing</p>

                    {/* Level selector */}
                    <div style={s.label}>Traffic Severity</div>
                    <div style={s.chipRow}>
                        {TRAFFIC_LEVELS.map(lvl => {
                            const c = LEVEL_COLORS[lvl];
                            return (
                                <button
                                    key={lvl}
                                    style={{
                                        ...s.chip,
                                        borderColor: trafficLevel === lvl ? c.glow : 'rgba(255,255,255,0.08)',
                                        background: trafficLevel === lvl ? c.bg : 'rgba(255,255,255,0.03)',
                                        color: trafficLevel === lvl ? '#f1f5f9' : '#64748b',
                                        boxShadow: trafficLevel === lvl ? `0 0 12px ${c.glow}40` : 'none',
                                    }}
                                    onClick={() => setTrafficLevel(lvl)}
                                >{c.label}</button>
                            );
                        })}
                    </div>

                    {/* Target Driver */}
                    <div style={s.label}>Target Driver</div>
                    <select style={s.select} value={trafficDriver} onChange={e => setTrafficDriver(e.target.value)}>
                        <option value="">🎲 Random Driver</option>
                        {DRIVER_IDS.map(id => <option key={id} value={id}>Driver #{id}</option>)}
                    </select>

                    {/* Reason buttons */}
                    <div style={s.label}>Inject Reason</div>
                    <div style={s.btnGrid}>
                        {[
                            { reason: 'congestion', icon: '🚗', label: 'Congestion' },
                            { reason: 'accident', icon: '💥', label: 'Accident' },
                            { reason: 'construction', icon: '🏗️', label: 'Construction' },
                            { reason: 'event', icon: '🎪', label: 'Event Block' },
                        ].map(({ reason, icon, label }) => (
                            <button
                                key={reason}
                                style={{
                                    ...s.actionBtn,
                                    borderColor: 'rgba(239,68,68,0.3)',
                                    background: 'rgba(239,68,68,0.08)',
                                    opacity: loading === `traffic-${reason}` ? 0.6 : 1,
                                }}
                                disabled={!!loading}
                                onClick={() => handleInjectTraffic(reason)}
                            >
                                <span style={s.btnIcon}>{icon}</span>
                                {loading === `traffic-${reason}` ? 'Injecting…' : label}
                            </button>
                        ))}
                    </div>
                </div>

                {/* Weather Card */}
                <div style={s.card}>
                    <h3 style={s.cardTitle}>🌧️ Weather Events</h3>
                    <p style={s.cardSub}>Apply rain/storm slowdowns to geographic zones</p>

                    <div style={s.label}>Affected Zone</div>
                    <div style={s.chipRow}>
                        {WEATHER_ZONES.map(zone => (
                            <button
                                key={zone}
                                style={{
                                    ...s.chip,
                                    borderColor: weatherZone === zone ? 'rgba(59,130,246,0.6)' : 'rgba(255,255,255,0.08)',
                                    background: weatherZone === zone ? 'rgba(59,130,246,0.15)' : 'rgba(255,255,255,0.03)',
                                    color: weatherZone === zone ? '#93c5fd' : '#64748b',
                                }}
                                onClick={() => setWeatherZone(zone)}
                            >{zone.charAt(0).toUpperCase() + zone.slice(1)}</button>
                        ))}
                    </div>

                    <div style={s.label}>Intensity</div>
                    <div style={s.btnGrid}>
                        {[
                            { mult: 1.5, icon: '🌦️', label: 'Light Rain' },
                            { mult: 2.0, icon: '🌧️', label: 'Heavy Rain' },
                            { mult: 3.0, icon: '⛈️', label: 'Storm' },
                        ].map(({ mult, icon, label }) => (
                            <button
                                key={mult}
                                style={{ ...s.actionBtn, borderColor: 'rgba(59,130,246,0.3)', background: 'rgba(59,130,246,0.08)', opacity: loading === `weather-${mult}` ? 0.6 : 1 }}
                                disabled={!!loading}
                                onClick={() => handleInjectWeather(mult)}
                            >
                                <span style={s.btnIcon}>{icon}</span>
                                {loading === `weather-${mult}` ? 'Applying…' : `${label} (×${mult})`}
                            </button>
                        ))}
                        <button
                            style={{ ...s.actionBtn, borderColor: 'rgba(34,197,94,0.3)', background: 'rgba(34,197,94,0.08)', opacity: loading === 'clear-weather' ? 0.6 : 1 }}
                            disabled={!!loading}
                            onClick={handleClearWeather}
                        >
                            <span style={s.btnIcon}>☀️</span>
                            {loading === 'clear-weather' ? 'Clearing…' : 'Clear Weather'}
                        </button>
                    </div>
                </div>

                {/* New Order Card */}
                <div style={s.card}>
                    <h3 style={s.cardTitle}>📦 Surprise Delivery</h3>
                    <p style={s.cardSub}>Inject a mid-route order to test dynamic re-optimization</p>

                    <div style={s.label}>Driver</div>
                    <select style={s.select} value={orderDriver} onChange={e => setOrderDriver(e.target.value)}>
                        {DRIVER_IDS.map(id => <option key={id} value={id}>Driver #{id}</option>)}
                    </select>

                    <div style={s.label}>Delivery Address</div>
                    <div style={{ display: 'flex', gap: 8 }}>
                        <input
                            style={s.input}
                            placeholder="e.g. Woraiyur Market"
                            value={orderAddress}
                            onChange={e => setOrderAddress(e.target.value)}
                            onKeyDown={e => e.key === 'Enter' && handleNewOrder()}
                        />
                        <button
                            style={{ ...s.actionBtn, width: 'auto', padding: '0 18px', borderColor: 'rgba(34,197,94,0.4)', background: 'rgba(34,197,94,0.12)', opacity: loading === 'new-order' ? 0.6 : 1 }}
                            disabled={!!loading || !orderAddress.trim()}
                            onClick={handleNewOrder}
                        >
                            {loading === 'new-order' ? '…' : '➕ Add'}
                        </button>
                    </div>
                    <p style={{ fontSize: 11, color: '#475569', marginTop: 6 }}>
                        ⏱️ Takes ~5–10s to geocode the address
                    </p>
                </div>
            </div>

            {/* ── COLUMN 2: Playback + Log ── */}
            <div style={s.column}>

                {/* Playback Card */}
                <div style={s.card}>
                    <h3 style={s.cardTitle}>⚡ Playback Controls</h3>
                    <p style={s.cardSub}>Adjust simulation speed or pause/reset</p>

                    {/* Speed Slider */}
                    <div style={s.label}>Simulation Speed: <span style={{ color: '#f97316', fontWeight: 800 }}>{speed}×</span></div>
                    <input
                        type="range" min="1" max="10" step="1"
                        value={speed}
                        style={s.slider}
                        onChange={e => { const v = parseInt(e.target.value); setSpeed(v); getSocket().emit('set_speed', { speed: v }); }}
                        onMouseUp={e => addLog(`⚡ Speed → ${e.target.value}×`, 'speed')}
                    />
                    <div style={s.speedTicks}>
                        {[1, 2, 3, 4, 5, 6, 7, 8, 9, 10].map(n => <span key={n} style={{ color: n === speed ? '#f97316' : '#475569', fontWeight: n === speed ? 700 : 400 }}>{n}×</span>)}
                    </div>

                    {/* Speed presets */}
                    <div style={{ ...s.btnGrid, marginTop: 16 }}>
                        {[1, 2, 5, 10].map(v => (
                            <button
                                key={v}
                                style={{ ...s.actionBtn, borderColor: speed === v ? 'rgba(249,115,22,0.5)' : 'rgba(249,115,22,0.2)', background: speed === v ? 'rgba(249,115,22,0.15)' : 'rgba(249,115,22,0.06)' }}
                                onClick={() => handleSpeedChange(v)}
                            >
                                {v === 1 ? '🐢 1×' : v === 2 ? '⏩ 2×' : v === 5 ? '⏭️ 5×' : '🚀 10×'}
                            </button>
                        ))}
                    </div>

                    {/* Pause / Reset */}
                    <div style={{ ...s.btnGrid, marginTop: 12 }}>
                        <button
                            style={{ ...s.actionBtn, borderColor: paused ? 'rgba(34,197,94,0.4)' : 'rgba(234,179,8,0.4)', background: paused ? 'rgba(34,197,94,0.1)' : 'rgba(234,179,8,0.1)' }}
                            onClick={handleTogglePause}
                        >
                            {paused ? '▶️ Resume' : '⏸️ Pause'}
                        </button>
                        <button
                            style={{ ...s.actionBtn, borderColor: 'rgba(168,85,247,0.4)', background: 'rgba(168,85,247,0.1)', opacity: loading === 'reset' ? 0.5 : 1 }}
                            disabled={loading === 'reset'}
                            onClick={handleReset}
                        >
                            {loading === 'reset' ? '🔄 Resetting…' : '🔄 Reset All'}
                        </button>
                    </div>
                </div>

                {/* Teleport a Driver */}
                <TeleportCard addLog={addLog} loading={loading} setLoading={setLoading} />

                {/* Event Log */}
                <div style={{ ...s.card, flex: 1, display: 'flex', flexDirection: 'column' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
                        <h3 style={s.cardTitle}>📋 Event Log</h3>
                        <button style={s.clearBtn} onClick={() => setLog([])}>Clear</button>
                    </div>
                    <div style={s.log} ref={logRef}>
                        {log.length === 0 && (
                            <div style={s.logEmpty}>No events yet. Inject traffic or start a simulation.</div>
                        )}
                        {log.map(item => (
                            <div key={item.id} style={s.logItem}>
                                <span style={s.logTime}>{item.time}</span>
                                <span style={{ color: LOG_COLORS[item.type] || '#94a3b8', fontSize: 12, lineHeight: 1.4 }}>{item.msg}</span>
                            </div>
                        ))}
                    </div>
                </div>
            </div>
        </div>
    );
}

// ── Teleport sub-component ──
function TeleportCard({ addLog, loading, setLoading }) {
    const [driver, setDriver] = useState('001');
    const [stopIdx, setStopIdx] = useState(0);

    const handleTeleport = () => {
        const socket = getSocket();
        socket.emit('teleport_driver', { driver_id: driver, target_stop: stopIdx });
        addLog(`🚀 Teleported Driver #${driver} to stop ${stopIdx}`, 'info');
    };

    return (
        <div style={s.card}>
            <h3 style={s.cardTitle}>🎯 Teleport Driver</h3>
            <p style={s.cardSub}>Jump a driver to a specific stop (demo shortcut)</p>
            <div style={{ display: 'flex', gap: 8, alignItems: 'center', marginTop: 12 }}>
                <select style={{ ...s.select, flex: 1 }} value={driver} onChange={e => setDriver(e.target.value)}>
                    {['001', '002', '003', '004', '005', '006', '007', '008', '009', '010'].map(id => <option key={id} value={id}>Driver #{id}</option>)}
                </select>
                <span style={{ color: '#64748b', fontSize: 12 }}>→ Stop</span>
                <input
                    type="number" min="0" max="9" value={stopIdx}
                    style={{ ...s.input, width: 60, textAlign: 'center' }}
                    onChange={e => setStopIdx(parseInt(e.target.value) || 0)}
                />
                <button
                    style={{ ...s.actionBtn, width: 'auto', padding: '0 16px', borderColor: 'rgba(6,182,212,0.4)', background: 'rgba(6,182,212,0.1)' }}
                    onClick={handleTeleport}
                >⚡</button>
            </div>
        </div>
    );
}

// ── Styles ──
const s = {
    container: {
        display: 'grid',
        gridTemplateColumns: '1fr 1fr',
        gap: 20,
        padding: 24,
        height: '100%',
        overflowY: 'auto',
        alignContent: 'start',
    },
    column: {
        display: 'flex',
        flexDirection: 'column',
        gap: 16,
    },
    card: {
        background: 'rgba(17,24,39,0.85)',
        backdropFilter: 'blur(20px)',
        border: '1px solid rgba(255,255,255,0.08)',
        borderRadius: 16,
        padding: '20px',
    },
    cardTitle: {
        fontSize: 15,
        fontWeight: 700,
        color: '#f1f5f9',
        marginBottom: 4,
    },
    cardSub: {
        fontSize: 11,
        color: '#64748b',
        marginBottom: 16,
        lineHeight: 1.4,
    },
    label: {
        fontSize: 10,
        fontWeight: 700,
        textTransform: 'uppercase',
        letterSpacing: 1.5,
        color: '#64748b',
        marginBottom: 8,
        marginTop: 14,
    },
    chipRow: {
        display: 'flex',
        gap: 6,
        flexWrap: 'wrap',
    },
    chip: {
        flex: 1,
        minWidth: 60,
        padding: '7px 6px',
        border: '1px solid',
        borderRadius: 8,
        background: 'rgba(255,255,255,0.03)',
        fontFamily: 'Inter, sans-serif',
        fontSize: 11,
        fontWeight: 600,
        cursor: 'pointer',
        transition: 'all 0.2s',
        textAlign: 'center',
    },
    select: {
        width: '100%',
        padding: '10px 12px',
        border: '1px solid rgba(255,255,255,0.1)',
        borderRadius: 10,
        background: 'rgba(255,255,255,0.04)',
        color: '#f1f5f9',
        fontFamily: 'Inter, sans-serif',
        fontSize: 13,
        cursor: 'pointer',
        appearance: 'none',
    },
    input: {
        flex: 1,
        padding: '10px 12px',
        border: '1px solid rgba(255,255,255,0.1)',
        borderRadius: 10,
        background: 'rgba(255,255,255,0.04)',
        color: '#f1f5f9',
        fontFamily: 'Inter, sans-serif',
        fontSize: 13,
        outline: 'none',
    },
    btnGrid: {
        display: 'grid',
        gridTemplateColumns: 'repeat(2, 1fr)',
        gap: 8,
    },
    actionBtn: {
        width: '100%',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        gap: 6,
        padding: '12px 8px',
        border: '1px solid',
        borderRadius: 10,
        background: 'rgba(255,255,255,0.04)',
        color: '#f1f5f9',
        fontFamily: 'Inter, sans-serif',
        fontSize: 12,
        fontWeight: 600,
        cursor: 'pointer',
        transition: 'all 0.2s',
    },
    btnIcon: {
        fontSize: 18,
    },
    slider: {
        width: '100%',
        appearance: 'none',
        height: 4,
        borderRadius: 2,
        background: 'linear-gradient(to right, #06b6d4, #f97316)',
        outline: 'none',
        cursor: 'pointer',
    },
    speedTicks: {
        display: 'flex',
        justifyContent: 'space-between',
        marginTop: 4,
        fontSize: 10,
    },
    log: {
        flex: 1,
        overflowY: 'auto',
        display: 'flex',
        flexDirection: 'column',
        gap: 4,
        maxHeight: 240,
    },
    logItem: {
        display: 'flex',
        gap: 8,
        padding: '5px 8px',
        borderRadius: 6,
        background: 'rgba(255,255,255,0.02)',
        border: '1px solid rgba(255,255,255,0.04)',
    },
    logTime: {
        fontSize: 10,
        color: '#475569',
        fontWeight: 500,
        whiteSpace: 'nowrap',
        minWidth: 64,
        fontVariantNumeric: 'tabular-nums',
    },
    logEmpty: {
        fontSize: 12,
        color: '#475569',
        textAlign: 'center',
        padding: '24px 0',
    },
    clearBtn: {
        padding: '4px 10px',
        border: '1px solid rgba(255,255,255,0.08)',
        borderRadius: 6,
        background: 'transparent',
        color: '#64748b',
        fontFamily: 'Inter, sans-serif',
        fontSize: 11,
        cursor: 'pointer',
    },
};
