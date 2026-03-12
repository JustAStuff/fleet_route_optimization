const BACKEND_URL = 'http://localhost:8080';

// Change reason selection
const tags = document.querySelectorAll('.tag');
tags.forEach(tag => {
    tag.addEventListener('click', () => {
        tags.forEach(t => t.classList.remove('active'));
        tag.classList.add('active');
    });
});

function log(message, type = 'system') {
    const logContainer = document.getElementById('event-log');
    const entry = document.createElement('div');
    entry.className = `log-entry ${type}`;
    const time = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
    entry.textContent = `[${time}] ${message}`;
    logContainer.prepend(entry);
}

function clearLog() {
    document.getElementById('event-log').innerHTML = '';
}

async function injectTraffic(level) {
    const driverId = document.getElementById('traffic-driver').value;
    const reason = document.querySelector('.tag.active').dataset.reason;

    log(`Attempting to inject ${level} traffic for Driver #${driverId}...`, 'traffic');

    try {
        const response = await fetch(`${BACKEND_URL}/simulate/traffic`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                severity: level,
                reason: reason,
                driver_id: driverId === 'all' ? null : driverId
            })
        });

        const result = await response.json();
        if (response.ok) {
            log(`SUCCESS: ${level} incident injected on ${result.edge || 'random segment'}. Reason: ${reason}`, 'traffic');
        } else {
            log(`ERROR: ${result.error}`, 'traffic');
        }
    } catch (err) {
        log(`CRITICAL ERROR: Failed to reach backend at ${BACKEND_URL}`, 'traffic');
    }
}

async function injectWeather(multiplier, type) {
    const zone = document.getElementById('weather-zone').value;

    log(`Applying ${type} delay to ${zone.toUpperCase()} zone...`, 'weather');

    try {
        const response = await fetch(`${BACKEND_URL}/simulate/weather`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                multiplier: multiplier,
                zone: zone
            })
        });

        const result = await response.json();
        if (response.ok) {
            log(`SUCCESS: ${type} applied to ${result.applied_to} segments in ${zone} zone.`, 'weather');
        } else {
            log(`ERROR: ${result.error}`, 'weather');
        }
    } catch (err) {
        log(`CRITICAL ERROR: Failed to reach backend`, 'weather');
    }
}

// Check backend status
async function checkStatus() {
    try {
        const res = await fetch(`${BACKEND_URL}/health`);
        const statusEl = document.getElementById('backend-status');
        if (res.ok) {
            statusEl.textContent = 'SYSTEM ONLINE';
            statusEl.parentElement.querySelector('.status-dot').style.background = '#00d4aa';
        } else {
            statusEl.textContent = 'SYSTEM DEGRADED';
            statusEl.parentElement.querySelector('.status-dot').style.background = '#feca57';
        }
    } catch (e) {
        const statusEl = document.getElementById('backend-status');
        statusEl.textContent = 'BACKEND OFFLINE';
        statusEl.parentElement.querySelector('.status-dot').style.background = '#ff4757';
    }
}

setInterval(checkStatus, 5000);
checkStatus();
