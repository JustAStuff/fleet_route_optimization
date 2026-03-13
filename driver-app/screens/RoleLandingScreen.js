import React from 'react';
import { View, Text, StyleSheet, TouchableOpacity, ImageBackground, Platform } from 'react-native';
import { COLORS } from '../constants/api';

export default function RoleLandingScreen({ navigation }) {
    return (
        <View style={styles.container}>
            <View style={styles.overlay}>
                {/* Header Section */}
                <View style={styles.header}>
                    <Text style={styles.logoIcon}>🛰️</Text>
                    <Text style={styles.title}>LogiRoute <Text style={{ color: COLORS.accent }}>AI</Text></Text>
                    <Text style={styles.subtitle}>Autonomous Fleet Platform</Text>
                </View>

                {/* Role Selection Section */}
                <View style={styles.roleContainer}>
                    <Text style={styles.selectionLabel}>SELECT YOUR ACCESS PORTAL</Text>

                    {/* Driver Card */}
                    <TouchableOpacity
                        style={styles.roleCard}
                        onPress={() => navigation.navigate('DriverLogin')}
                        activeOpacity={0.8}
                    >
                        <View style={[styles.cardIconBox, { backgroundColor: 'rgba(0, 212, 170, 0.15)' }]}>
                            <Text style={styles.cardIcon}>🚚</Text>
                        </View>
                        <View style={styles.cardText}>
                            <Text style={styles.cardTitle}>Driver Portal</Text>
                            <Text style={styles.cardDesc}>Route optimization & real-time delivery GPS.</Text>
                        </View>
                        <Text style={styles.arrow}>→</Text>
                    </TouchableOpacity>

                    {/* Manager Card */}
                    <TouchableOpacity
                        style={styles.roleCard}
                        onPress={() => navigation.navigate('ManagerDashboard')}
                        activeOpacity={0.8}
                    >
                        <View style={[styles.cardIconBox, { backgroundColor: 'rgba(78, 140, 255, 0.15)' }]}>
                            <Text style={styles.cardIcon}>📊</Text>
                        </View>
                        <View style={styles.cardText}>
                            <Text style={styles.cardTitle}>Fleet Manager</Text>
                            <Text style={styles.cardDesc}>Monitor 10+ drivers & analyze fleet performance.</Text>
                        </View>
                        <Text style={styles.arrow}>→</Text>
                    </TouchableOpacity>

                    {/* Sim Card */}
                    <TouchableOpacity
                        style={styles.roleCard}
                        onPress={() => navigation.navigate('SimControl')}
                        activeOpacity={0.8}
                    >
                        <View style={[styles.cardIconBox, { backgroundColor: 'rgba(255, 71, 87, 0.15)' }]}>
                            <Text style={styles.cardIcon}>⚡</Text>
                        </View>
                        <View style={styles.cardText}>
                            <Text style={styles.cardTitle}>Sim Controller</Text>
                            <Text style={styles.cardDesc}>Inject traffic, weather & urgent order events.</Text>
                        </View>
                        <Text style={styles.arrow}>→</Text>
                    </TouchableOpacity>
                </View>

                <View style={styles.footer}>
                    <Text style={styles.footerText}>Secure Environment • v2.1.0-AI</Text>
                </View>
            </View>
        </View>
    );
}

const styles = StyleSheet.create({
    container: {
        flex: 1,
        backgroundColor: COLORS.bg,
    },
    overlay: {
        flex: 1,
        padding: 24,
        justifyContent: 'center',
        maxWidth: 600,
        alignSelf: 'center',
        width: '100%',
    },
    header: {
        alignItems: 'center',
        marginBottom: 48,
    },
    logoIcon: {
        fontSize: 48,
        marginBottom: 16,
    },
    title: {
        fontSize: 32,
        fontWeight: '900',
        color: COLORS.white,
        letterSpacing: -1,
    },
    subtitle: {
        fontSize: 14,
        color: COLORS.textMuted,
        marginTop: 4,
        fontWeight: '600',
        letterSpacing: 2,
        textTransform: 'uppercase',
    },
    roleContainer: {
        gap: 16,
    },
    selectionLabel: {
        fontSize: 11,
        fontWeight: '800',
        color: COLORS.textMuted,
        letterSpacing: 1.5,
        marginBottom: 8,
        textAlign: 'center',
    },
    roleCard: {
        backgroundColor: COLORS.bgCard,
        borderWidth: 1,
        borderColor: COLORS.border,
        borderRadius: 20,
        padding: 20,
        flexDirection: 'row',
        alignItems: 'center',
        shadowColor: '#000',
        shadowOffset: { width: 0, height: 10 },
        shadowOpacity: 0.2,
        shadowRadius: 15,
        elevation: 8,
    },
    cardIconBox: {
        width: 56,
        height: 56,
        borderRadius: 16,
        alignItems: 'center',
        justifyContent: 'center',
        marginRight: 20,
    },
    cardIcon: {
        fontSize: 28,
    },
    cardText: {
        flex: 1,
    },
    cardTitle: {
        fontSize: 18,
        fontWeight: '800',
        color: COLORS.white,
        marginBottom: 4,
    },
    cardDesc: {
        fontSize: 12,
        color: COLORS.textSecondary,
        lineHeight: 18,
    },
    arrow: {
        fontSize: 20,
        color: COLORS.textMuted,
        fontWeight: '700',
        marginLeft: 10,
    },
    footer: {
        marginTop: 40,
        alignItems: 'center',
    },
    footerText: {
        fontSize: 11,
        color: COLORS.textMuted,
        fontWeight: '600',
    }
});
