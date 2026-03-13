import React, { useEffect, useState } from 'react';
import { View, Text, StyleSheet, Platform, StatusBar } from 'react-native';
import { NavigationContainer } from '@react-navigation/native';
import { createBottomTabNavigator } from '@react-navigation/bottom-tabs';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { COLORS } from './constants/api';
import DriverLoginScreen from './screens/DriverLoginScreen';
import DriverMapScreen from './screens/DriverMapScreen';
import RouteInputScreen from './screens/RouteInputScreen';
import DriverAlertsScreen from './screens/DriverAlertsScreen';
import DriverStatusScreen from './screens/DriverStatusScreen';
import AlertPopup from './components/AlertPopup';

import RoleLandingScreen from './screens/RoleLandingScreen';
import SimControlScreen from './screens/SimControlScreen';
import ManagerHubScreen from './screens/ManagerHubScreen';
import { createStackNavigator } from '@react-navigation/stack';

const Tab = createBottomTabNavigator();
const Stack = createStackNavigator();

function DriverTabs({ route }) {
  const { driverId } = route.params;
  return (
    <View style={styles.fullFlex}>
      <Tab.Navigator
        screenOptions={{
          headerShown: false,
          tabBarStyle: {
            backgroundColor: COLORS.bgCard,
            borderTopColor: COLORS.border,
            borderTopWidth: 1,
            height: 64,
            paddingBottom: 8,
            paddingTop: 8,
          },
          tabBarActiveTintColor: COLORS.accent,
          tabBarInactiveTintColor: COLORS.textMuted,
        }}
      >
        <Tab.Screen name="Map" component={DriverMapScreen} initialParams={{ driverId }} options={{ tabBarIcon: () => <Text style={styles.tabIcon}>🗺️</Text> }} />
        <Tab.Screen name="Route" component={RouteInputScreen} initialParams={{ driverId }} options={{ tabBarIcon: () => <Text style={styles.tabIcon}>📝</Text> }} />
        <Tab.Screen name="Alerts" component={DriverAlertsScreen} initialParams={{ driverId }} options={{ tabBarIcon: () => <Text style={styles.tabIcon}>🔔</Text> }} />
        <Tab.Screen name="Status" component={DriverStatusScreen} initialParams={{ driverId }} options={{ tabBarIcon: () => <Text style={styles.tabIcon}>📊</Text> }} />
      </Tab.Navigator>
      <AlertPopup driverId={driverId} />
    </View>
  );
}

export default function App() {
  useEffect(() => {
    if (Platform.OS === 'web') {
      const style = document.createElement('style');
      style.textContent = `
        html, body, #root { height: 100vh !important; width: 100vw !important; margin: 0; padding: 0; background-color: ${COLORS.bg} !important; display: flex; flex-direction: column; }
        #root > div { flex: 1; display: flex; flex-direction: column; }
        * { box-sizing: border-box; }
        /* Professional scrollbar styling */
        ::-webkit-scrollbar { width: 8px; height: 8px; }
        ::-webkit-scrollbar-track { background: ${COLORS.bg}; }
        ::-webkit-scrollbar-thumb { background: ${COLORS.border}; borderRadius: 4px; }
        ::-webkit-scrollbar-thumb:hover { background: ${COLORS.textMuted}; }
      `;
      document.head.appendChild(style);
    }
  }, []);

  return (
    <NavigationContainer>
      <View style={styles.root}>
        {Platform.OS !== 'web' && <StatusBar barStyle="light-content" />}
        <Stack.Navigator screenOptions={{ headerShown: false }}>
          <Stack.Screen name="RoleLanding" component={RoleLandingScreen} />
          <Stack.Screen name="DriverLogin" component={DriverLoginScreen} />
          <Stack.Screen name="DriverPortal" component={DriverTabs} />
          <Stack.Screen name="ManagerDashboard" component={ManagerHubScreen} />
          <Stack.Screen name="SimControl" component={SimControlScreen} />
        </Stack.Navigator>
      </View>
    </NavigationContainer>
  );
}

const styles = StyleSheet.create({
  root: {
    flex: 1,
    backgroundColor: COLORS.bg,
    height: Platform.OS === 'web' ? '100vh' : '100%',
    width: Platform.OS === 'web' ? '100vw' : '100%',
  },
  fullFlex: {
    flex: 1,
  },
  tabIcon: {
    fontSize: 20,
  },
});
