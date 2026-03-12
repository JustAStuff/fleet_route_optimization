// ─── Backend URL ───────────────────────────────────────────────────────────
// On a physical device (Expo Go), 'localhost' resolves to the phone itself,
// not your computer. We use the LAN IP so the phone can reach the Flask server.
// Update LAN_IP if your machine's IP changes (run: hostname -I | awk '{print $1}')
const LAN_IP = '10.194.25.195';

const isDevice = typeof window !== 'undefined'
  ? !window.location.hostname.includes('localhost')
  : true;

const BASE = isDevice ? `http://${LAN_IP}:8080` : 'http://localhost:8080';

export const BACKEND_URL = BASE;
export const SOCKET_URL = BASE;

export const DRIVER_IDS = ['001', '002', '003', '004', '005', '006', '007', '008', '009', '010'];
export const TRICHY_CENTER = [10.7905, 78.7047];

export const COLORS = {
  bg: '#0a0e27',
  bgCard: '#111638',
  bgGlass: 'rgba(17, 22, 56, 0.75)',
  accent: '#00d4aa',
  accentGlow: 'rgba(0, 212, 170, 0.3)',
  accentDim: '#00a88a',
  blue: '#4e8cff',
  blueGlow: 'rgba(78, 140, 255, 0.3)',
  red: '#ff4757',
  redGlow: 'rgba(255, 71, 87, 0.25)',
  orange: '#ff9f43',
  yellow: '#feca57',
  green: '#22d98a',
  greenGlow: 'rgba(34, 217, 138, 0.4)',
  white: '#f0f0f8',
  textPrimary: '#f0f0f8',
  textSecondary: '#8b92c5',
  textMuted: '#5a6190',
  border: 'rgba(78, 140, 255, 0.15)',
  gradientStart: '#0a0e27',
  gradientEnd: '#1a1f45',
};

export const STATUS_COLORS = {
  idle: '#8b92c5',
  on_route: '#00d4aa',
  delayed: '#ff9f43',
  completed: '#22d98a',
  rerouting: '#4e8cff',
};

export const ALERT_COLORS = {
  traffic_reroute: '#ff4757',
  traffic_alert: '#ff9f43',
  route_optimized: '#00d4aa',
  new_order: '#4e8cff',
  weather: '#feca57',
};
