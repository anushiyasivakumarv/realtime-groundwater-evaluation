# 🚀 Quick Start Guide
# Real-Time Groundwater Resource Evaluation System

## Prerequisites Installation

### 1. Install Python 3.9+
Download from: https://www.python.org/downloads/

### 2. Create Virtual Environment
```powershell
# Navigate to project directory
cd "c:\Users\Alex\OneDrive\Documents\abi project"

# Create virtual environment
python -m venv venv

# Activate virtual environment
.\venv\Scripts\activate
```

### 3. Install Python Dependencies
```powershell
pip install -r requirements.txt
```

> **Note**: This project uses SQLite as the default database for easy setup. No separate database server installation is required!

### 4. Configure Environment Variables (Optional)
```powershell
# Copy example env file (optional)
copy .env.example .env

# The default SQLite database will be created automatically as groundwater.db
# To use PostgreSQL, edit .env and set:
# DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/groundwater_db
```

## Running the Application

### Step 1: Initialize Database
```powershell
# Activate virtual environment if not already active
.\venv\Scripts\activate

# Initialize database tables and seed sample data
python backend/database.py
```

Expected output:
```
🔄 Initializing database...
✅ Database tables created successfully!
🔄 Seeding sample data...
✅ Seeded 4 sample locations
✅ Database setup complete!
```

### Step 2: Start FastAPI Backend
```powershell
# Start the backend server
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

You should see:
```
INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
INFO:     Started reloader process
INFO:     Started server process
INFO:     Waiting for application startup.
🚀 Starting Groundwater Monitoring System...
✅ Database initialized
✅ WebSocket heartbeat started
```

### Step 3: Start Sensor Simulator (Optional)
Open a NEW terminal window:
```powershell
cd "c:\Users\Alex\OneDrive\Documents\abi project"
.\venv\Scripts\activate
python backend/sensor_simulator.py
```

This will simulate 4 DWLR sensors sending data every 5 seconds.

### Step 4: Open Frontend Dashboard
```powershell
# Open a NEW terminal window
cd "c:\Users\Alex\OneDrive\Documents\abi project\frontend"

# Serve frontend files (using Python's built-in server)
python -m http.server 3000
```

### Step 5: Access Dashboard
Open your web browser and navigate to:
```
http://localhost:3000
```

## API Documentation

Once the backend is running, access interactive API docs at:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Testing the System

### 1. View Locations
The dashboard should display 4 sample locations:
- Site A - Urban Well
- Site B - Agricultural Zone
- Site C - Industrial Area
- Site D - Rural Village

### 2. Monitor Real-Time Data
Select a location from the dropdown. You should see:
- ✅ Current water level
- ✅ Trend analysis (rising/stable/declining)
- ✅ Zone classification (Safe/Semi-Critical/Critical/Over-Exploited)
- ✅ Historical charts (30 days)
- ✅ 30-day forecast

### 3. Real-Time Updates
If the sensor simulator is running, you'll see:
- ✅ Live data in the "Real-Time Data Feed"
- ✅ Charts updating automatically
- ✅ Alerts appearing when thresholds are crossed
- ✅ WebSocket status showing "Connected"

### 4. Test API Manually
```powershell
# Test POST endpoint (send sensor data)
curl -X POST "http://localhost:8000/dwlr-data" `
  -H "Content-Type: application/json" `
  -d '{\"location_id\": 1, \"water_level\": 15.5, \"latitude\": 28.6139, \"longitude\": 77.2090}'

# Test GET endpoint (fetch history)
curl "http://localhost:8000/history/1?days=30"

# Test trend analysis
curl "http://localhost:8000/trend/1"

# Test forecast
curl "http://localhost:8000/forecast/1?days=30&model_type=arima"

# Test classification
curl "http://localhost:8000/classification/1"
```

## Troubleshooting

### Issue: "Module not found" errors
**Solution:** Make sure virtual environment is activated and dependencies are installed:
```powershell
.\venv\Scripts\activate
pip install -r requirements.txt
```

### Issue: Database connection error
**Solution:** Check that the database file has write permissions:
```powershell
# For SQLite, ensure the directory is writable
# The groundwater.db file will be created automatically

# For PostgreSQL (if you switched), check the connection:
# psql -U postgres -d groundwater_db -c "SELECT version();"
```

### Issue: Port already in use
**Solution:** Change the port number:
```powershell
# For backend
uvicorn backend.main:app --reload --port 8001

# For frontend
python -m http.server 3001
```

### Issue: WebSocket not connecting
**Solution:** 
1. Ensure backend is running
2. Check browser console for errors (F12)
3. Verify WebSocket URL in script.js matches backend URL

### Issue: Charts not displaying
**Solution:**
1. Check browser console for JavaScript errors
2. Ensure Chart.js CDN is accessible
3. Clear browser cache (Ctrl + F5)

## System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    FRONTEND (dashboard)                      │
│  ┌────────────┐  ┌────────────┐  ┌────────────┐            │
│  │   Charts   │  │    Map     │  │   Alerts   │            │
│  │ (Chart.js) │  │ (Leaflet)  │  │   Panel    │            │
│  └────────────┘  └────────────┘  └────────────┘            │
│         │              │                │                    │
└─────────┼──────────────┼────────────────┼────────────────────┘
          │              │                │
          ▼              ▼                ▼
┌─────────────────────────────────────────────────────────────┐
│                   FastAPI BACKEND                            │
│  ┌───────────┐  ┌───────────┐  ┌──────────┐  ┌──────────┐ │
│  │   REST    │  │ WebSocket │  │ Anomaly  │  │    ML    │ │
│  │    API    │  │ Streaming │  │ Detection│  │ Models   │ │
│  └───────────┘  └───────────┘  └──────────┘  └──────────┘ │
└────────────────────┼────────────────────────────────────────┘
                     │
                     ▼
          ┌──────────────────────┐
          │  SQLite Database     │
          │  - Locations         │
          │  - WaterLevels       │
          │  - Forecasts         │
          │  - Alerts            │
          └──────────────────────┘
                     ▲
                     │
          ┌──────────────────────┐
          │  DWLR Sensor Network │
          │  (Simulated/Real)    │
          └──────────────────────┘
```

## Next Steps

1. **Customize Locations**: Add your own monitoring locations via API or database
2. **Integrate Real Sensors**: Replace simulator with actual DWLR data sources
3. **Train Models**: Train LSTM models with your historical data
4. **Configure Alerts**: Adjust thresholds in .env file
5. **Deploy to Production**: Set up on cloud platform (AWS, Azure, etc.)

## Support

For issues or questions:
1. Check the README.md for detailed documentation
2. Review API documentation at /docs endpoint
3. Check logs in terminal for error messages

## Success Indicators

✅ Backend running on http://localhost:8000
✅ Frontend accessible at http://localhost:3000
✅ WebSocket showing "Connected" status
✅ Charts displaying data
✅ Real-time feed updating
✅ Alerts appearing when triggered
✅ Map showing location markers

Congratulations! Your groundwater monitoring system is operational! 🎉
