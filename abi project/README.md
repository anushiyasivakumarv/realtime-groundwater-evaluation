# Real-Time Groundwater Resource Evaluation using DWLR Data

A comprehensive web-based groundwater intelligence platform that collects real-time Digital Water Level Recorder (DWLR) data, analyzes groundwater trends, detects anomalies, forecasts future levels using ML models, and visualizes results through a modern dashboard.

## Features

- **Real-Time Data Collection**: Continuous DWLR sensor data ingestion via REST API
- **Trend Analysis**: Automatic detection of rising, stable, or declining trends
- **Anomaly Detection**: Z-score and IQR-based anomaly identification
- **ML Forecasting**: 30-day water level predictions using ARIMA and LSTM models
- **Zone Classification**: Automatic categorization into Safe, Semi-Critical, Critical, and Over-Exploited zones
- **Live Dashboard**: Real-time visualization with charts and interactive maps
- **WebSocket Streaming**: Live data updates without page refresh
- **Alert System**: Automatic notifications for critical conditions

## Project Structure

```
├── backend/
│   ├── main.py              # FastAPI application entry point
│   ├── models.py            # SQLAlchemy database models
│   ├── database.py          # Database configuration
│   ├── ml_model.py          # ML forecasting models (ARIMA/LSTM)
│   ├── anomaly.py           # Anomaly detection algorithms
│   ├── streaming.py         # WebSocket handler
│   ├── utils.py             # Utility functions
│   └── sensor_simulator.py  # DWLR sensor data simulator
├── frontend/
│   ├── index.html           # Dashboard UI
│   ├── style.css            # Styling
│   └── script.js            # Frontend logic
├── models/                  # Trained ML models storage
├── requirements.txt         # Python dependencies
├── .env.example            # Environment variables template
└── README.md               # This file
```

## Installation

### Prerequisites
- Python 3.9+
- Node.js (for frontend development, optional)

### Backend Setup

1. Clone the repository and navigate to the project directory

2. Create a virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Copy `.env.example` to `.env` (optional - SQLite is used by default):
```bash
cp .env.example .env
```

5. Initialize the database:
```bash
python backend/database.py
```
```bash
python backend/database.py
```

### Running the Application

1. Start the FastAPI backend:
```bash
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

2. (Optional) Run the sensor simulator in another terminal:
```bash
python backend/sensor_simulator.py
```

3. Open the frontend dashboard:
```bash
# Serve the frontend directory with any static file server
# For example, using Python:
cd frontend
python -m http.server 3000
```

4. Access the dashboard at `http://localhost:3000`

## API Endpoints

### Data Management
- `POST /dwlr-data` - Submit sensor readings
- `GET /history/{location_id}` - Fetch historical data
- `GET /locations` - List all monitoring locations

### Analytics
- `GET /trend/{location_id}` - Get trend analysis
- `GET /forecast/{location_id}` - Get 30-day forecast
- `GET /classification/{location_id}` - Get zone classification
- `GET /anomalies/{location_id}` - Get detected anomalies

### Real-Time
- `WS /ws/{location_id}` - WebSocket for live updates

## Machine Learning Models

### ARIMA Model
- Automatic parameter selection using AIC
- Handles seasonality and trends
- Best for short-term predictions

### LSTM Model
- Deep learning approach for complex patterns
- Captures long-term dependencies
- Trained on historical sequences

### Feature Engineering
- Lag features (1, 7, 30 days)
- Rolling statistics (mean, std)
- Seasonal decomposition
- Date-based features

## Zone Classification

| Zone | Criteria |
|------|----------|
| **Safe** | Level > 15m, stable/rising trend |
| **Semi-Critical** | 10m < Level ≤ 15m, slow decline |
| **Critical** | 5m < Level ≤ 10m, moderate decline |
| **Over-Exploited** | Level ≤ 5m or rapid depletion |

## Alert Triggers

- Sudden drop > 2.0m
- Water level below 10.0m
- Continuous declining trend (> 0.5m/month)
- Anomaly detected

## Technology Stack

**Backend**:
- FastAPI - Modern async web framework
- SQLAlchemy - ORM for database operations
- SQLite - Lightweight database (default for development)
- Pandas/NumPy - Data processing
- Scikit-learn - ML algorithms
- TensorFlow/Keras - Deep learning
- Statsmodels - Time series analysis

> **Note**: The database can be switched to PostgreSQL in production by updating the `DATABASE_URL` environment variable.

**Frontend**:
- HTML5/CSS3/JavaScript
- Chart.js - Data visualization
- Leaflet.js - Interactive maps
- WebSocket API - Real-time communication

## Development

### Running Tests
```bash
pytest tests/
```

### Code Quality
```bash
black backend/
flake8 backend/
```

## Contributing

Contributions are welcome! Please follow these steps:
1. Fork the repository
2. Create a feature branch
3. Commit your changes
4. Push to the branch
5. Open a Pull Request

## License

MIT License - see LICENSE file for details

## Contact

For questions or support, please open an issue on GitHub.
