/**
 * Real-Time Groundwater Monitoring Dashboard
 * Frontend Application Logic
 */

// ============================================================================
// CONFIGURATION
// ============================================================================
const API_BASE_URL = 'http://localhost:8000';
const WS_BASE_URL = 'ws://localhost:8000';

// Global state
let currentLocationId = null;
let websocket = null;
let historyChart = null;
let forecastChart = null;
let map = null;
let locationMarkers = [];
let activeZoneCircle = null;
let allLocations = [];

// ============================================================================
// INITIALIZATION
// ============================================================================

// Auth Check & Session Management
if (!localStorage.getItem('isLoggedIn')) {
    window.location.href = 'login.html';
}

function logout() {
    localStorage.removeItem('isLoggedIn');
    localStorage.removeItem('username');
    window.location.href = 'login.html';
}

document.addEventListener('DOMContentLoaded', async () => {
    console.log('🚀 Initializing Groundwater Monitoring Dashboard...');
    
    // Set username display
    const username = localStorage.getItem('username') || 'Admin';
    if(document.getElementById('userNameDisplay')) {
        document.getElementById('userNameDisplay').textContent = username;
    }
    
    // Initialize components
    initializeMap();
    await loadLocations();
    setupEventListeners();
    
    console.log('✅ Dashboard initialized successfully');
});

// ============================================================================
// EVENT LISTENERS
// ============================================================================
function setupEventListeners() {
    const stateSelect = document.getElementById('stateSelect');
    const districtSelect = document.getElementById('districtSelect');
    const locationSelect = document.getElementById('locationSelect');

    // State selection
    stateSelect.addEventListener('change', (e) => {
        const state = e.target.value;
        if (state) {
            populateDistrictDropdown(state);
        } else {
            districtSelect.innerHTML = '<option value="">Select District</option>';
            districtSelect.disabled = true;
            locationSelect.innerHTML = '<option value="">Select Location</option>';
            locationSelect.disabled = true;
        }
    });

    // District selection
    districtSelect.addEventListener('change', (e) => {
        const state = stateSelect.value;
        const district = e.target.value;
        if (district) {
            populateLocationDropdown(state, district);
        } else {
            locationSelect.innerHTML = '<option value="">Select Location</option>';
            locationSelect.disabled = true;
        }
    });

    // Location selection
    locationSelect.addEventListener('change', (e) => {
        const locationId = parseInt(e.target.value);
        if (locationId) {
            selectLocation(locationId);
        }
    });
    
    // Model selection for forecast
    document.getElementById('modelSelect').addEventListener('change', (e) => {
        if (currentLocationId) {
            loadForecast(currentLocationId, e.target.value);
        }
    });

    // Find Nearby button (Geolocation API)
    const findMeBtn = document.getElementById('findMeBtn');
    if (findMeBtn) {
        findMeBtn.addEventListener('click', () => {
            if ("geolocation" in navigator) {
                showNotification("Locating nearest monitoring station...", "info");
                
                // Add loading state to button
                const originalHtml = findMeBtn.innerHTML;
                findMeBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Finding...';
                findMeBtn.disabled = true;
                
                navigator.geolocation.getCurrentPosition((position) => {
                    const lat = position.coords.latitude;
                    const lon = position.coords.longitude;
                    
                    // Find closest location using Haversine formula
                    let closestLocation = null;
                    let minDistance = Infinity;
                    
                    allLocations.forEach(loc => {
                        const R = 6371; // Earth's radius in km
                        const dLat = (loc.latitude - lat) * Math.PI / 180;
                        const dLon = (loc.longitude - lon) * Math.PI / 180;
                        const a = 0.5 - Math.cos(dLat)/2 + Math.cos(lat * Math.PI / 180) * Math.cos(loc.latitude * Math.PI / 180) * (1 - Math.cos(dLon)) / 2;
                        const distance = R * 2 * Math.asin(Math.sqrt(a));
                        
                        if (distance < minDistance) {
                            minDistance = distance;
                            closestLocation = loc;
                        }
                    });
                    
                    if (closestLocation) {
                        showNotification(`Found nearest station: ${closestLocation.name} (${Math.round(minDistance)}km away)`, "success");
                        syncDropdownsToLocation(closestLocation.id);
                        selectLocation(closestLocation.id);
                    }
                    
                    // Restore button
                    findMeBtn.innerHTML = originalHtml;
                    findMeBtn.disabled = false;
                    
                }, (error) => {
                    let errorMsg = "Geolocation failed.";
                    if (error.code === 1) errorMsg = "Please enable location permissions.";
                    else if (error.code === 2) errorMsg = "Location unavailable.";
                    else if (error.code === 3) errorMsg = "Location request timed out.";
                    
                    showNotification(errorMsg, "error");
                    findMeBtn.innerHTML = originalHtml;
                    findMeBtn.disabled = false;
                }, { timeout: 10000 });
            } else {
                showNotification("Geolocation is not supported by your browser", "error");
            }
        });
    }
}

// ============================================================================
// LOCATION MANAGEMENT
// ============================================================================
async function loadLocations() {
    try {
        showLoading(true);
        
        const response = await fetch(`${API_BASE_URL}/locations`);
        const result = await response.json();
        
        if (result.success && result.data) {
            allLocations = result.data;
            
            // Add markers to map
            allLocations.forEach(location => addLocationMarker(location));
            
            // Populate initial State dropdown
            populateStateDropdown();
            
            // Auto-select first location
            if (allLocations.length > 0) {
                const first = allLocations[0];
                syncDropdownsToLocation(first.id);
                selectLocation(first.id);
            }
        }
        
        showLoading(false);
    } catch (error) {
        console.error('❌ Error loading locations:', error);
        showNotification('Failed to load locations', 'error');
        showLoading(false);
    }
}

function populateStateDropdown() {
    const stateSelect = document.getElementById('stateSelect');
    const states = [...new Set(allLocations.map(l => l.state).filter(Boolean))].sort();
    
    stateSelect.innerHTML = '<option value="">Select State</option>';
    states.forEach(state => {
        const option = document.createElement('option');
        option.value = state;
        option.textContent = state;
        stateSelect.appendChild(option);
    });
}

function populateDistrictDropdown(state) {
    const districtSelect = document.getElementById('districtSelect');
    const locationSelect = document.getElementById('locationSelect');
    
    const districts = [...new Set(allLocations.filter(l => l.state === state).map(l => l.district).filter(Boolean))].sort();
    
    districtSelect.innerHTML = '<option value="">Select District</option>';
    districts.forEach(district => {
        const option = document.createElement('option');
        option.value = district;
        option.textContent = district;
        districtSelect.appendChild(option);
    });
    
    districtSelect.disabled = false;
    
    // Reset location dropdown
    locationSelect.innerHTML = '<option value="">Select Location</option>';
    locationSelect.disabled = true;
}

function populateLocationDropdown(state, district) {
    const locationSelect = document.getElementById('locationSelect');
    const locations = allLocations.filter(l => l.state === state && l.district === district).sort((a,b) => a.name.localeCompare(b.name));
    
    locationSelect.innerHTML = '<option value="">Select Location</option>';
    locations.forEach(location => {
        const option = document.createElement('option');
        option.value = location.id;
        option.textContent = location.name;
        locationSelect.appendChild(option);
    });
    
    locationSelect.disabled = false;
}

function syncDropdownsToLocation(locationId) {
    const location = allLocations.find(l => l.id === locationId);
    if (!location) return;
    
    const stateSelect = document.getElementById('stateSelect');
    const districtSelect = document.getElementById('districtSelect');
    const locationSelect = document.getElementById('locationSelect');
    
    // Set State
    stateSelect.value = location.state;
    
    // Populate and Set District
    populateDistrictDropdown(location.state);
    districtSelect.value = location.district;
    
    // Populate and Set Location
    populateLocationDropdown(location.state, location.district);
    locationSelect.value = location.id;
}

async function selectLocation(locationId) {
    currentLocationId = locationId;
    console.log(`📍 Selected location: ${locationId}`);
    
    // Ensure dropdowns show correct values (especially if clicked from map)
    syncDropdownsToLocation(locationId);
    
    // Close existing WebSocket
    if (websocket) {
        websocket.close();
    }
    
    // --- MAP BOUNDARY HIGHLIGHTING ---
    if (map && locationMarkers.length > 0) {
        const markerObj = locationMarkers.find(m => m.id === locationId);
        if (markerObj) {
            const latlng = markerObj.marker.getLatLng();
            
            // Fly to location with zoom level appropriate for a district/area
            map.flyTo(latlng, 11, { duration: 1.5 });
            
            // Remove previous active zone circle
            if (activeZoneCircle) {
                map.removeLayer(activeZoneCircle);
            }
            
            // Draw a styled boundary circle representing the analyzed area/district (~8km radius)
            activeZoneCircle = L.circle(latlng, {
                color: 'var(--info-color, #00BCD4)',
                fillColor: 'var(--primary-color, #2196F3)',
                fillOpacity: 0.15,
                radius: 8000,
                weight: 2,
                dashArray: '5, 10'
            }).addTo(map);
            
            markerObj.marker.openPopup();
        }
    }
    // ---------------------------------
    
    // Load all data for selected location
    await Promise.all([
        loadHistory(locationId),
        loadTrend(locationId),
        loadForecast(locationId),
        loadClassification(locationId),
        loadAlerts(locationId)
    ]);
    
    // Connect WebSocket for real-time updates
    connectWebSocket(locationId);
}

// ============================================================================
// API DATA FETCHING
// ============================================================================
async function loadHistory(locationId, days = 30) {
    try {
        const response = await fetch(`${API_BASE_URL}/history/${locationId}?days=${days}`);
        const result = await response.json();
        
        if (result.success && result.data) {
            const { records, statistics } = result.data;
            
            // Update current level metric
            if (records.length > 0) {
                const latest = records[records.length - 1];
                document.getElementById('currentLevel').textContent = latest.water_level.toFixed(2);
            }
            
            // Render history chart
            renderHistoryChart(records);
        }
    } catch (error) {
        console.error('❌ Error loading history:', error);
    }
}

async function loadTrend(locationId) {
    try {
        const response = await fetch(`${API_BASE_URL}/trend/${locationId}`);
        const result = await response.json();
        
        if (result.success && result.data) {
            const { trend, slope, confidence } = result.data;
            
            // Update trend metric
            document.getElementById('trendValue').textContent = trend.toUpperCase();
            document.getElementById('trendSlope').textContent = 
                `Slope: ${slope.toFixed(4)} m/day`;
            
            // Color code based on trend
            const trendElement = document.getElementById('trendValue');
            if (trend === 'rising') {
                trendElement.style.color = '#4CAF50';
            } else if (trend === 'declining') {
                trendElement.style.color = '#F44336';
            } else {
                trendElement.style.color = '#FF9800';
            }
        }
    } catch (error) {
        console.error('❌ Error loading trend:', error);
    }
}

async function loadForecast(locationId, modelType = 'arima') {
    try {
        showLoading(true);
        
        const response = await fetch(
            `${API_BASE_URL}/forecast/${locationId}?days=30&model_type=${modelType}`
        );
        const result = await response.json();
        
        if (result.success && result.data) {
            const { forecasts } = result.data;
            renderForecastChart(forecasts);
        }
        
        showLoading(false);
    } catch (error) {
        console.error('❌ Error loading forecast:', error);
        showLoading(false);
    }
}

async function loadClassification(locationId) {
    try {
        const response = await fetch(`${API_BASE_URL}/classification/${locationId}`);
        const result = await response.json();
        
        if (result.success && result.data) {
            const { zone, risk_level, color } = result.data;
            
            // Update classification metric
            const zoneElement = document.getElementById('zoneClassification');
            zoneElement.textContent = zone;
            zoneElement.style.color = color;
            
            document.getElementById('riskLevel').textContent = `Risk: ${risk_level}`;
        }
    } catch (error) {
        console.error('❌ Error loading classification:', error);
    }
}

async function loadAlerts(locationId) {
    try {
        const response = await fetch(`${API_BASE_URL}/alerts/${locationId}?active_only=true`);
        const result = await response.json();
        
        if (result.success && result.data) {
            const { alerts, count } = result.data;
            
            // Update alert count
            document.getElementById('alertCount').textContent = count;
            
            // Render alerts
            renderAlerts(alerts);
        }
    } catch (error) {
        console.error('❌ Error loading alerts:', error);
    }
}

// ============================================================================
// WEBSOCKET CONNECTION
// ============================================================================
function connectWebSocket(locationId) {
    const wsUrl = `${WS_BASE_URL}/ws/${locationId}`;
    
    console.log(`🔌 Connecting to WebSocket: ${wsUrl}`);
    
    websocket = new WebSocket(wsUrl);
    
    websocket.onopen = () => {
        console.log('✅ WebSocket connected');
        updateConnectionStatus(true);
    };
    
    websocket.onmessage = (event) => {
        const message = JSON.parse(event.data);
        handleWebSocketMessage(message);
    };
    
    websocket.onerror = (error) => {
        console.error('❌ WebSocket error:', error);
        updateConnectionStatus(false);
    };
    
    websocket.onclose = () => {
        console.log('⚠️ WebSocket disconnected');
        updateConnectionStatus(false);
        
        // Attempt to reconnect after 5 seconds
        setTimeout(() => {
            if (currentLocationId) {
                connectWebSocket(currentLocationId);
            }
        }, 5000);
    };
}

function handleWebSocketMessage(message) {
    console.log('📨 WebSocket message:', message);
    
    switch (message.type) {
        case 'connected':
            console.log('✅', message.message);
            break;
            
        case 'water_level_update':
            handleWaterLevelUpdate(message);
            break;
            
        case 'alert':
            handleAlertMessage(message);
            break;
            
        case 'forecast_update':
            handleForecastUpdate(message);
            break;
            
        case 'heartbeat':
            console.log('💓 Heartbeat received');
            break;
            
        default:
            console.log('Unknown message type:', message.type);
    }
}

function handleWaterLevelUpdate(message) {
    const { location_id, data, alert } = message;
    
    if (location_id !== currentLocationId) return;
    
    // Update current level display
    document.getElementById('currentLevel').textContent = data.water_level.toFixed(2);
    
    // Add to real-time feed
    addToRealtimeFeed({
        level: data.water_level,
        timestamp: data.timestamp,
        isAnomaly: data.is_anomaly
    });
    
    // Show alert if present
    if (alert) {
        showNotification(alert.message, alert.severity.toLowerCase());
    }
    
    // Reload data
    loadHistory(location_id);
    loadTrend(location_id);
    loadClassification(location_id);
}

function handleAlertMessage(message) {
    const { data } = message;
    
    showNotification(data.message, data.severity.toLowerCase());
    
    // Reload alerts
    if (currentLocationId) {
        loadAlerts(currentLocationId);
    }
}

function handleForecastUpdate(message) {
    console.log('📈 Forecast update received');
    // Could update forecast chart here
}

// ============================================================================
// CHART RENDERING
// ============================================================================
function renderHistoryChart(records) {
    const ctx = document.getElementById('historyChart').getContext('2d');
    
    // Prepare data
    const labels = records.map(r => new Date(r.timestamp).toLocaleDateString());
    const data = records.map(r => r.water_level);
    const anomalyData = records.map(r => r.is_anomaly ? r.water_level : null);
    
    // Destroy existing chart
    if (historyChart) {
        historyChart.destroy();
    }
    
    // Create new chart
    historyChart = new Chart(ctx, {
        type: 'line',
        data: {
            labels: labels,
            datasets: [
                {
                    label: 'Water Level',
                    data: data,
                    borderColor: '#2196F3',
                    backgroundColor: 'rgba(33, 150, 243, 0.1)',
                    borderWidth: 2,
                    fill: true,
                    tension: 0.4
                },
                {
                    label: 'Anomalies',
                    data: anomalyData,
                    borderColor: '#F44336',
                    backgroundColor: '#F44336',
                    pointStyle: 'star',
                    pointRadius: 8,
                    pointHoverRadius: 10,
                    showLine: false
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: true,
            plugins: {
                legend: {
                    display: true,
                    labels: {
                        color: '#b4b7c9'
                    }
                },
                tooltip: {
                    mode: 'index',
                    intersect: false
                }
            },
            scales: {
                x: {
                    grid: {
                        color: 'rgba(255, 255, 255, 0.1)'
                    },
                    ticks: {
                        color: '#b4b7c9',
                        maxRotation: 45,
                        minRotation: 45
                    }
                },
                y: {
                    grid: {
                        color: 'rgba(255, 255, 255, 0.1)'
                    },
                    ticks: {
                        color: '#b4b7c9'
                    },
                    title: {
                        display: true,
                        text: 'Water Level (meters)',
                        color: '#b4b7c9'
                    }
                }
            }
        }
    });
}

function renderForecastChart(forecasts) {
    const ctx = document.getElementById('forecastChart').getContext('2d');
    
    // Prepare data
    const labels = forecasts.map(f => new Date(f.date).toLocaleDateString());
    const predictions = forecasts.map(f => f.predicted_level);
    const lowerBounds = forecasts.map(f => f.confidence_lower);
    const upperBounds = forecasts.map(f => f.confidence_upper);
    
    // Destroy existing chart
    if (forecastChart) {
        forecastChart.destroy();
    }
    
    // Create new chart
    forecastChart = new Chart(ctx, {
        type: 'line',
        data: {
            labels: labels,
            datasets: [
                {
                    label: 'Predicted Level',
                    data: predictions,
                    borderColor: '#4CAF50',
                    backgroundColor: 'rgba(76, 175, 80, 0.1)',
                    borderWidth: 2,
                    fill: false,
                    tension: 0.4
                },
                {
                    label: 'Upper Confidence Bound',
                    data: upperBounds,
                    borderColor: 'rgba(255, 152, 0, 0.5)',
                    borderWidth: 1,
                    borderDash: [5, 5],
                    fill: false,
                    pointRadius: 0
                },
                {
                    label: 'Lower Confidence Bound',
                    data: lowerBounds,
                    borderColor: 'rgba(255, 152, 0, 0.5)',
                    borderWidth: 1,
                    borderDash: [5, 5],
                    fill: '-1',
                    backgroundColor: 'rgba(255, 152, 0, 0.1)',
                    pointRadius: 0
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: true,
            plugins: {
                legend: {
                    display: true,
                    labels: {
                        color: '#b4b7c9'
                    }
                },
                tooltip: {
                    mode: 'index',
                    intersect: false
                }
            },
            scales: {
                x: {
                    grid: {
                        color: 'rgba(255, 255, 255, 0.1)'
                    },
                    ticks: {
                        color: '#b4b7c9',
                        maxRotation: 45,
                        minRotation: 45
                    }
                },
                y: {
                    grid: {
                        color: 'rgba(255, 255, 255, 0.1)'
                    },
                    ticks: {
                        color: '#b4b7c9'
                    },
                    title: {
                        display: true,
                        text: 'Predicted Water Level (meters)',
                        color: '#b4b7c9'
                    }
                }
            }
        }
    });
}

// ============================================================================
// MAP MANAGEMENT
// ============================================================================
function initializeMap() {
    // Initialize Leaflet map
    map = L.map('map').setView([20.5937, 78.9629], 5); // Center on India
    
    // Add tile layer
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
        attribution: '&copy; OpenStreetMap contributors',
        maxZoom: 18
    }).addTo(map);
    
    console.log('🗺️ Map initialized');
}

function addLocationMarker(location) {
    // Determine marker color based on zone (if available)
    const markerColor = 'blue'; // Default color
    
    // Create marker
    const marker = L.marker([location.latitude, location.longitude], {
        title: location.name
    }).addTo(map);
    
    // Add popup
    marker.bindPopup(`
        <strong>${location.name}</strong><br>
        ${location.description || 'No description'}<br>
        <small>Lat: ${location.latitude.toFixed(4)}, Lon: ${location.longitude.toFixed(4)}</small><br>
        <button onclick="document.getElementById('locationSelect').value='${location.id}'; selectLocation(${location.id})" style="margin-top:5px; background:var(--primary-color); color:#fff; border:none; padding:4px 8px; border-radius:4px; font-size:12px; cursor:pointer; width:100%;">View Details</button>
    `);
    
    // Make marker interactive on click
    marker.on('click', () => {
        const select = document.getElementById('locationSelect');
        if (select) {
            select.value = location.id;
        }
        selectLocation(location.id);
    });
    
    locationMarkers.push({ id: location.id, marker });
    
    // Center map on first marker
    if (locationMarkers.length === 1) {
        map.setView([location.latitude, location.longitude], 8);
    }
}

// ============================================================================
// UI UPDATES
// ============================================================================
function renderAlerts(alerts) {
    const container = document.getElementById('alertsList');
    
    if (alerts.length === 0) {
        container.innerHTML = '<div class="no-data">No active alerts</div>';
        return;
    }
    
    container.innerHTML = alerts.map(alert => `
        <div class="alert-item ${alert.severity.toLowerCase()}">
            <div class="alert-header">
                <span class="alert-type">${alert.alert_type.replace('_', ' ')}</span>
                <span class="alert-time">${new Date(alert.timestamp).toLocaleString()}</span>
            </div>
            <div class="alert-message">${alert.message}</div>
        </div>
    `).join('');
}

function addToRealtimeFeed(data) {
    const feed = document.getElementById('realtimeFeed');
    
    // Clear "waiting" message if present
    if (feed.children[0]?.textContent.includes('Waiting')) {
        feed.innerHTML = '';
    }
    
    const timestamp = new Date(data.timestamp).toLocaleTimeString();
    const item = document.createElement('div');
    item.className = `feed-item ${data.isAnomaly ? 'anomaly' : ''}`;
    
    // Define quality badge explicitly
    const qualityBadge = data.isAnomaly ? 
        '<span style="background: rgba(244, 67, 54, 0.2); color: #F44336; border: 1px solid #F44336; padding: 2px 6px; border-radius: 4px; font-size: 0.70rem; margin-left: 8px; font-weight: bold;"><i class="fas fa-exclamation-circle"></i> Quality: SUSPECT</span>' : 
        '<span style="background: rgba(76, 175, 80, 0.2); color: #4CAF50; border: 1px solid #4CAF50; padding: 2px 6px; border-radius: 4px; font-size: 0.70rem; margin-left: 8px; font-weight: bold;"><i class="fas fa-check-circle"></i> Quality: GOOD</span>';

    item.innerHTML = `
        <strong>${timestamp}</strong> - 
        Water Level: ${data.level.toFixed(2)}m
        ${qualityBadge}
        ${data.isAnomaly ? '<span style="color: #F44336; margin-left: 8px;">⚠️ ANOMALY</span>' : ''}
    `;
    
    // Add to top of feed
    feed.insertBefore(item, feed.firstChild);
    
    // Keep only last 20 items
    while (feed.children.length > 20) {
        feed.removeChild(feed.lastChild);
    }
}

function updateConnectionStatus(connected) {
    const indicator = document.getElementById('connectionStatus');
    
    if (connected) {
        indicator.className = 'status-indicator connected';
        indicator.innerHTML = '<i class="fas fa-circle"></i><span>Connected</span>';
    } else {
        indicator.className = 'status-indicator disconnected';
        indicator.innerHTML = '<i class="fas fa-circle"></i><span>Disconnected</span>';
    }
}

function showLoading(show) {
    const overlay = document.getElementById('loadingOverlay');
    if (show) {
        overlay.classList.add('active');
    } else {
        overlay.classList.remove('active');
    }
}

function showNotification(message, type = 'info') {
    // Elegant Toast Notification System replacing alert()
    console.log(`[${type.toUpperCase()}] ${message}`);
    
    const container = document.getElementById('toast-container');
    if (!container) return; // Fail gracefully if missing

    const toast = document.createElement('div');
    
    // Style configurations based on glassmorphic theme
    const colors = {
        'info': 'rgba(33, 150, 243, 0.2)',
        'warning': 'rgba(255, 152, 0, 0.2)',
        'error': 'rgba(244, 67, 54, 0.2)',
        'success': 'rgba(76, 175, 80, 0.2)'
    };
    
    const borders = {
        'info': '#2196F3',
        'warning': '#ff9800',
        'error': '#F44336',
        'success': '#4CAF50'
    };
    
    const icons = {
        'info': 'fa-info-circle',
        'warning': 'fa-exclamation-triangle',
        'error': 'fa-times-circle',
        'success': 'fa-check-circle'
    };

    const color = colors[type] || colors['info'];
    const border = borders[type] || borders['info'];
    const icon = icons[type] || icons['info'];

    toast.style.background = 'rgba(30, 39, 73, 0.85)';
    toast.style.backdropFilter = 'blur(16px)';
    toast.style.borderLeft = `4px solid ${border}`;
    toast.style.color = '#fff';
    toast.style.padding = '15px 20px';
    toast.style.borderRadius = '8px';
    toast.style.boxShadow = '0 10px 30px rgba(0,0,0,0.5)';
    toast.style.display = 'flex';
    toast.style.alignItems = 'center';
    toast.style.gap = '12px';
    toast.style.minWidth = '300px';
    toast.style.transform = 'translateX(120%)';
    toast.style.transition = 'all 0.4s cubic-bezier(0.68, -0.55, 0.265, 1.55)';
    toast.style.zIndex = '10000';
    
    toast.innerHTML = `
        <i class="fas ${icon}" style="color: ${border}; font-size: 1.2rem;"></i>
        <div style="flex: 1; font-weight: 500; font-size: 0.95rem; line-height: 1.4;">${message}</div>
        <button onclick="this.parentElement.remove()" style="background: none; border: none; color: #aaa; cursor: pointer; padding: 5px;">
            <i class="fas fa-times"></i>
        </button>
    `;
    
    container.appendChild(toast);
    
    // Animate in
    requestAnimationFrame(() => {
        toast.style.transform = 'translateX(0)';
    });
    
    // Auto remove after 5 seconds
    setTimeout(() => {
        toast.style.transform = 'translateX(120%)';
        setTimeout(() => toast.remove(), 400); // Wait for animation
    }, 5000);
}

// ============================================================================
// UTILITY FUNCTIONS
// ============================================================================
function formatDate(dateString) {
    return new Date(dateString).toLocaleString();
}

function formatNumber(num, decimals = 2) {
    return parseFloat(num).toFixed(decimals);
}

// Export functions for global access
window.refreshAlerts = () => {
    if (currentLocationId) {
        loadAlerts(currentLocationId);
    }
};
