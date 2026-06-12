"""
Main FastAPI Application
Real-Time Groundwater Resource Evaluation System
"""

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Depends, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, desc
from pydantic import BaseModel, Field, validator
from typing import Optional, List
from datetime import datetime, timedelta
import pandas as pd
import numpy as np
import logging
import uvicorn

# Local imports
from database import get_db, init_db, seed_sample_data
from models import Location, WaterLevel, Forecast, Alert
from anomaly import AnomalyDetector, clean_dwlr_data, interpolate_missing_values, \
    calculate_recharge_depletion, analyze_trend
from ml_model import ARIMAForecaster, LSTMForecaster, EnsembleForecaster
from streaming import manager, handle_websocket_messages, stream_water_level_update, \
    stream_alert, periodic_heartbeat
from utils import classify_groundwater_zone, should_trigger_alert, calculate_statistics, \
    format_response, validate_coordinates

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="Groundwater Monitoring System",
    description="Real-Time DWLR Data Analysis and Forecasting Platform",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify actual origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================================
# PYDANTIC MODELS (Request/Response Schemas)
# ============================================================================

class DWLRDataInput(BaseModel):
    """Schema for incoming DWLR sensor data"""
    location_id: int = Field(..., description="Location ID")
    water_level: float = Field(..., gt=0, description="Water level in meters")
    timestamp: Optional[datetime] = Field(default_factory=datetime.utcnow)
    latitude: Optional[float] = Field(None, ge=-90, le=90)
    longitude: Optional[float] = Field(None, ge=-180, le=180)
    
    @validator('water_level')
    def validate_water_level(cls, v):
        if v < 0 or v > 1000:
            raise ValueError('Water level must be between 0 and 1000 meters')
        return v


class LocationCreate(BaseModel):
    """Schema for creating a new location"""
    name: str = Field(..., min_length=1, max_length=255)
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    description: Optional[str] = None


class WaterLevelResponse(BaseModel):
    """Schema for water level data response"""
    id: int
    location_id: int
    water_level: float
    timestamp: datetime
    is_anomaly: bool
    
    class Config:
        from_attributes = True


# ============================================================================
# STARTUP/SHUTDOWN EVENTS
# ============================================================================

@app.on_event("startup")
async def startup_event():
    """Initialize database and start background tasks on startup"""
    logger.info("🚀 Starting Groundwater Monitoring System...")
    
    try:
        # Initialize database
        await init_db()
        logger.info("✅ Database initialized")
        
        # Seed sample data if needed
        await seed_sample_data()
        
        # Start heartbeat task
        import asyncio
        asyncio.create_task(periodic_heartbeat())
        logger.info("✅ WebSocket heartbeat started")
        
    except Exception as e:
        logger.error(f"❌ Startup error: {e}")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    logger.info("⏹️ Shutting down Groundwater Monitoring System...")


# ============================================================================
# HEALTH CHECK ENDPOINT
# ============================================================================

@app.get("/", tags=["System"])
async def root():
    """Root endpoint with API information"""
    return {
        "name": "Groundwater Monitoring System API",
        "version": "1.0.0",
        "status": "operational",
        "endpoints": {
            "data_management": "/dwlr-data, /history/{location_id}, /locations",
            "analytics": "/trend/{location_id}, /forecast/{location_id}, /classification/{location_id}",
            "real_time": "/ws/{location_id}",
            "documentation": "/docs"
        }
    }


@app.get("/health", tags=["System"])
async def health_check(db: AsyncSession = Depends(get_db)):
    """System health check"""
    try:
        # Test database connection
        await db.execute(select(Location).limit(1))
        db_status = "healthy"
    except:
        db_status = "unhealthy"
    
    return {
        "status": "healthy" if db_status == "healthy" else "degraded",
        "timestamp": datetime.utcnow().isoformat(),
        "components": {
            "database": db_status,
            "api": "healthy",
            "websocket": "healthy"
        }
    }


# ============================================================================
# DATA MANAGEMENT ENDPOINTS
# ============================================================================

@app.post("/dwlr-data", tags=["Data Management"])
async def receive_dwlr_data(
    data: DWLRDataInput,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
):
    """
    Receive and process DWLR sensor data
    
    - Stores data in database
    - Performs anomaly detection
    - Triggers alerts if needed
    - Streams update via WebSocket
    """
    try:
        # Validate location exists
        result = await db.execute(
            select(Location).where(Location.id == data.location_id)
        )
        location = result.scalar_one_or_none()
        
        if not location:
            raise HTTPException(status_code=404, detail=f"Location {data.location_id} not found")
        
        # Get recent history for anomaly detection
        recent_result = await db.execute(
            select(WaterLevel)
            .where(WaterLevel.location_id == data.location_id)
            .order_by(desc(WaterLevel.timestamp))
            .limit(100)
        )
        recent_data = recent_result.scalars().all()
        
        # Perform anomaly detection
        is_anomaly = False
        if len(recent_data) >= 10:
            df = pd.DataFrame([
                {'water_level': r.water_level, 'timestamp': r.timestamp}
                for r in recent_data
            ])
            
            detector = AnomalyDetector()
            anomalies = detector.detect_combined(df['water_level'])
            
            # Check if current reading is anomalous (compare with recent trend)
            mean = df['water_level'].mean()
            std = df['water_level'].std()
            z_score = abs((data.water_level - mean) / std if std > 0 else 0)
            is_anomaly = bool(z_score > 3.0)
        
        # Create water level record
        water_level = WaterLevel(
            location_id=data.location_id,
            water_level=data.water_level,
            timestamp=data.timestamp,
            is_anomaly=1 if is_anomaly else 0,
            quality_flag='SUSPECT' if is_anomaly else 'GOOD'
        )
        
        db.add(water_level)
        await db.commit()
        await db.refresh(water_level)
        
        # Check for alerts
        alerts = []
        if len(recent_data) > 0:
            previous_level = recent_data[0].water_level
            
            # Calculate depletion rate
            if len(recent_data) >= 30:
                df_recent = pd.DataFrame([
                    {'water_level': r.water_level, 'timestamp': r.timestamp}
                    for r in recent_data[:30]
                ])
                rates = calculate_recharge_depletion(df_recent, period_days=30)
                depletion_rate = rates['depletion_rate']
            else:
                depletion_rate = 0.0
            
            # Check alert conditions
            alert_conditions = should_trigger_alert(
                data.water_level, previous_level, depletion_rate
            )
            
            # Create alert records
            for alert_cond in alert_conditions:
                alert = Alert(
                    location_id=data.location_id,
                    alert_type=alert_cond['type'],
                    severity=alert_cond['severity'],
                    message=alert_cond['message']
                )
                db.add(alert)
                alerts.append(alert_cond)
                
                # Stream alert
                background_tasks.add_task(
                    stream_alert,
                    data.location_id,
                    alert_cond['type'],
                    alert_cond['severity'],
                    alert_cond['message']
                )
            
            await db.commit()
        
        # Stream update to WebSocket clients
        background_tasks.add_task(
            stream_water_level_update,
            data.location_id,
            data.water_level,
            is_anomaly,
            alerts[0] if alerts else None
        )
        
        return format_response(
            success=True,
            data={
                'id': water_level.id,
                'location_id': water_level.location_id,
                'water_level': water_level.water_level,
                'timestamp': water_level.timestamp.isoformat(),
                'is_anomaly': is_anomaly,
                'alerts_triggered': len(alerts)
            },
            message="Data received and processed successfully"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error processing DWLR data: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/history/{location_id}", tags=["Data Management"])
async def get_history(
    location_id: int,
    days: int = 30,
    db: AsyncSession = Depends(get_db)
):
    """
    🎮 DEMO MODE: Fetch pre-generated historical water level data (no processing)
    
    - location_id: Location ID
    - days: Number of days of history to retrieve (default: 30)
    """
    try:
        # Calculate date threshold
        threshold_date = datetime.utcnow() - timedelta(days=days)
        
        # Query historical data (instant retrieval)
        result = await db.execute(
            select(WaterLevel)
            .where(and_(
                WaterLevel.location_id == location_id,
                WaterLevel.timestamp >= threshold_date
            ))
            .order_by(WaterLevel.timestamp)
        )
        
        records = result.scalars().all()
        
        if not records:
            return format_response(
                success=True,
                data=[],
                message=f"No data found for location {location_id}"
            )
        
        # Format response (instant - no statistical processing)
        data = [
            {
                'id': r.id,
                'water_level': r.water_level,
                'timestamp': r.timestamp.isoformat(),
                'is_anomaly': bool(r.is_anomaly),
                'quality_flag': r.quality_flag
            }
            for r in records
        ]
        
        # Simple statistics (minimal computation)
        levels = [r.water_level for r in records]
        stats = {
            'mean': round(sum(levels) / len(levels), 2),
            'min': round(min(levels), 2),
            'max': round(max(levels), 2),
            'latest': round(levels[-1], 2)
        }
        
        return format_response(
            success=True,
            data={
                'location_id': location_id,
                'records': data,
                'count': len(data),
                'statistics': stats,
                'period_days': days
            }
        )
        
    except Exception as e:
        logger.error(f"Error fetching history: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/locations", tags=["Data Management"])
async def get_locations(db: AsyncSession = Depends(get_db)):
    """Get all monitoring locations"""
    try:
        result = await db.execute(select(Location))
        locations = result.scalars().all()
        
        data = [
            {
                'id': loc.id,
                'name': loc.name,
                'state': loc.state,
                'district': loc.district,
                'latitude': loc.latitude,
                'longitude': loc.longitude,
                'description': loc.description
            }
            for loc in locations
        ]
        
        return format_response(success=True, data=data)
        
    except Exception as e:
        logger.error(f"Error fetching locations: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/locations", tags=["Data Management"])
async def create_location(
    location: LocationCreate,
    db: AsyncSession = Depends(get_db)
):
    """Create a new monitoring location"""
    try:
        # Validate coordinates
        if not validate_coordinates(location.latitude, location.longitude):
            raise HTTPException(status_code=400, detail="Invalid coordinates")
        
        # Check if name already exists
        result = await db.execute(
            select(Location).where(Location.name == location.name)
        )
        existing = result.scalar_one_or_none()
        
        if existing:
            raise HTTPException(status_code=400, detail="Location name already exists")
        
        # Create location
        new_location = Location(
            name=location.name,
            latitude=location.latitude,
            longitude=location.longitude,
            description=location.description
        )
        
        db.add(new_location)
        await db.commit()
        await db.refresh(new_location)
        
        return format_response(
            success=True,
            data={
                'id': new_location.id,
                'name': new_location.name,
                'latitude': new_location.latitude,
                'longitude': new_location.longitude
            },
            message="Location created successfully"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error creating location: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# ANALYTICS ENDPOINTS
# ============================================================================

@app.get("/trend/{location_id}", tags=["Analytics"])
async def get_trend(
    location_id: int,
    window: int = 30,
    db: AsyncSession = Depends(get_db)
):
    """
    🎮 DEMO MODE: Return pre-calculated trend analysis (no dynamic computation)
    
    Returns: rising, stable, or declining trend with confidence metrics
    """
    try:
        # Static trend patterns for demo mode (matches seed_sample_data patterns)
        trend_patterns = {
            1: {
                'trend': 'rising',
                'slope': -0.05,
                'confidence': 0.92,
                'r_squared': 0.87,
                'recharge_rate': 0.05,
                'depletion_rate': 0.00,
                'net_change': -1.5,
                'description': 'Water level improving (depth decreasing)'
            },
            2: {
                'trend': 'stable',
                'slope': 0.00,
                'confidence': 0.95,
                'r_squared': 0.91,
                'recharge_rate': 0.02,
                'depletion_rate': 0.02,
                'net_change': 0.0,
                'description': 'Water level stable'
            },
            3: {
                'trend': 'declining',
                'slope': 0.08,
                'confidence': 0.89,
                'r_squared': 0.84,
                'recharge_rate': 0.01,
                'depletion_rate': 0.09,
                'net_change': 2.4,
                'description': 'Water level declining (depth increasing)'
            },
            4: {
                'trend': 'declining',
                'slope': 0.12,
                'confidence': 0.76,
                'r_squared': 0.68,
                'recharge_rate': 0.00,
                'depletion_rate': 0.12,
                'net_change': 3.6,
                'description': 'Rapid groundwater depletion (over-exploited)'
            }
        }
        
        # Get pattern for this location (default to stable if ID > 4)
        pattern = trend_patterns.get(location_id, trend_patterns[2])
        
        return format_response(
            success=True,
            data={
                'location_id': location_id,
                'trend': pattern['trend'],
                'slope': pattern['slope'],
                'confidence': pattern['confidence'],
                'r_squared': pattern['r_squared'],
                'recharge_rate': pattern['recharge_rate'],
                'depletion_rate': pattern['depletion_rate'],
                'net_change': pattern['net_change'],
                'analysis_window_days': window,
                'description': pattern['description']
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving trend: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/forecast/{location_id}", tags=["Analytics"])
async def get_forecast(
    location_id: int,
    days: int = 30,
    model_type: str = 'demo',
    db: AsyncSession = Depends(get_db)
):
    """
    🎮 DEMO MODE: Return pre-generated forecast data (no ML computation)
    
    - location_id: Location ID
    - days: Number of days to forecast (default: 30)
    - model_type: Always returns 'DEMO' (parameter kept for compatibility)
    """
    try:
        # Fetch pre-generated forecasts from database (instant retrieval)
        result = await db.execute(
            select(Forecast)
            .where(Forecast.location_id == location_id)
            .order_by(Forecast.forecast_date)
            .limit(days)
        )
        
        records = result.scalars().all()
        
        if not records:
            raise HTTPException(
                status_code=404,
                detail=f"No forecast data available for location {location_id}. Run seed_sample_data() to initialize demo data."
            )
        
        # Format response (instant - no ML processing)
        forecast_data = [
            {
                'date': record.forecast_date.isoformat(),
                'predicted_level': round(float(record.predicted_level), 2),
                'confidence_lower': round(float(record.confidence_lower), 2),
                'confidence_upper': round(float(record.confidence_upper), 2)
            }
            for record in records
        ]
        
        return format_response(
            success=True,
            data={
                'location_id': location_id,
                'model_type': 'DEMO',
                'forecast_days': len(forecast_data),
                'training_metrics': {'note': 'Demo mode - synthetic data'},
                'forecasts': forecast_data
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving forecast: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/classification/{location_id}", tags=["Analytics"])
async def get_classification(
    location_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    🎮 DEMO MODE: Return pre-defined groundwater zone classification (no computation)
    
    Returns: Safe, Semi-Critical, Critical, or Over-Exploited
    """
    try:
        # Static classification patterns for demo mode (matches seed_sample_data patterns)
        classification_patterns = {
            1: {
                'zone': 'Safe',
                'current_level': 16.5,
                'historical_avg': 18.0,
                'depletion_rate': 0.00,
                'severity_score': 0.15,
                'recommendation': 'Groundwater levels are improving. Continue monitoring.',
                'color': 'green'
            },
            2: {
                'zone': 'Safe',
                'current_level': 12.0,
                'historical_avg': 12.0,
                'depletion_rate': 0.00,
                'severity_score': 0.25,
                'recommendation': 'Groundwater levels are stable. Maintain current extraction rates.',
                'color': 'green'
            },
            3: {
                'zone': 'Semi-Critical',
                'current_level': 12.4,
                'historical_avg': 10.0,
                'depletion_rate': 0.08,
                'severity_score': 0.62,
                'recommendation': 'Groundwater declining. Consider reducing extraction or implementing recharge measures.',
                'color': 'orange'
            },
            4: {
                'zone': 'Over-Exploited',
                'current_level': 18.6,
                'historical_avg': 15.0,
                'depletion_rate': 0.12,
                'severity_score': 0.88,
                'recommendation': 'URGENT: Severe groundwater depletion detected. Immediate intervention required.',
                'color': 'red'
            }
        }
        
        # Get pattern for this location (default to safe if ID > 4)
        pattern = classification_patterns.get(location_id, classification_patterns[2])
        
        return format_response(
            success=True,
            data={
                'location_id': location_id,
                **pattern
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving classification: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/anomalies/{location_id}", tags=["Analytics"])
async def get_anomalies(
    location_id: int,
    days: int = 30,
    db: AsyncSession = Depends(get_db)
):
    """Get detected anomalies for a location"""
    try:
        threshold_date = datetime.utcnow() - timedelta(days=days)
        
        result = await db.execute(
            select(WaterLevel)
            .where(and_(
                WaterLevel.location_id == location_id,
                WaterLevel.timestamp >= threshold_date,
                WaterLevel.is_anomaly == 1
            ))
            .order_by(desc(WaterLevel.timestamp))
        )
        
        anomalies = result.scalars().all()
        
        data = [
            {
                'id': a.id,
                'water_level': a.water_level,
                'timestamp': a.timestamp.isoformat(),
                'quality_flag': a.quality_flag
            }
            for a in anomalies
        ]
        
        return format_response(
            success=True,
            data={
                'location_id': location_id,
                'anomalies': data,
                'count': len(data),
                'period_days': days
            }
        )
        
    except Exception as e:
        logger.error(f"Error fetching anomalies: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/alerts/{location_id}", tags=["Analytics"])
async def get_alerts(
    location_id: int,
    active_only: bool = True,
    db: AsyncSession = Depends(get_db)
):
    """Get alerts for a location"""
    try:
        query = select(Alert).where(Alert.location_id == location_id)
        
        if active_only:
            query = query.where(Alert.is_resolved == 0)
        
        query = query.order_by(desc(Alert.timestamp))
        
        result = await db.execute(query)
        alerts = result.scalars().all()
        
        data = [
            {
                'id': a.id,
                'alert_type': a.alert_type,
                'severity': a.severity,
                'message': a.message,
                'timestamp': a.timestamp.isoformat(),
                'is_resolved': bool(a.is_resolved)
            }
            for a in alerts
        ]
        
        return format_response(
            success=True,
            data={
                'location_id': location_id,
                'alerts': data,
                'count': len(data)
            }
        )
        
    except Exception as e:
        logger.error(f"Error fetching alerts: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# WEBSOCKET ENDPOINT
# ============================================================================

@app.websocket("/ws/{location_id}")
async def websocket_endpoint(websocket: WebSocket, location_id: int):
    """
    WebSocket endpoint for real-time updates
    
    - location_id: Location ID to subscribe to
    - Use location_id=0 for global updates (all locations)
    """
    await manager.connect(websocket, location_id if location_id > 0 else None)
    
    try:
        # Send welcome message
        await manager.send_personal_message({
            'type': 'connected',
            'location_id': location_id,
            'message': f'Connected to location {location_id}' if location_id > 0 else 'Connected to global stream',
            'timestamp': datetime.utcnow().isoformat()
        }, websocket)
        
        # Handle incoming messages
        await handle_websocket_messages(websocket, location_id if location_id > 0 else None)
        
    except WebSocketDisconnect:
        manager.disconnect(websocket, location_id if location_id > 0 else None)
        logger.info(f"WebSocket client disconnected from location {location_id}")
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        manager.disconnect(websocket, location_id if location_id > 0 else None)


# ============================================================================
# RUN APPLICATION
# ============================================================================

if __name__ == "__main__":
    """
    Run the FastAPI application
    
    Usage:
        python backend/main.py
    
    Or with uvicorn:
        uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
    """
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
