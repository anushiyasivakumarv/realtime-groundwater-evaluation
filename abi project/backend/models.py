"""
Database Models for Groundwater Monitoring System
Defines all SQLAlchemy ORM models for locations, water levels, forecasts, and alerts
"""

from sqlalchemy import Column, Integer, Float, String, DateTime, ForeignKey, Index
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from datetime import datetime

Base = declarative_base()


class Location(Base):
    """
    Represents a monitoring location with DWLR sensor
    """
    __tablename__ = "locations"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False, unique=True)
    state = Column(String(100), nullable=True)     # Added for categorization
    district = Column(String(100), nullable=True)  # Added for categorization
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    description = Column(String(500), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    water_levels = relationship("WaterLevel", back_populates="location", cascade="all, delete-orphan")
    forecasts = relationship("Forecast", back_populates="location", cascade="all, delete-orphan")
    alerts = relationship("Alert", back_populates="location", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Location(id={self.id}, name='{self.name}', lat={self.latitude}, lon={self.longitude})>"


class WaterLevel(Base):
    """
    Stores real-time water level measurements from DWLR sensors
    """
    __tablename__ = "water_levels"

    id = Column(Integer, primary_key=True, index=True)
    location_id = Column(Integer, ForeignKey("locations.id", ondelete="CASCADE"), nullable=False)
    water_level = Column(Float, nullable=False)  # in meters
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    is_anomaly = Column(Integer, default=0)  # 0=normal, 1=anomaly
    quality_flag = Column(String(50), default="GOOD")  # GOOD, SUSPECT, BAD

    # Relationships
    location = relationship("Location", back_populates="water_levels")

    # Composite index for efficient time-series queries
    __table_args__ = (
        Index('idx_location_timestamp', 'location_id', 'timestamp'),
    )

    def __repr__(self):
        return f"<WaterLevel(id={self.id}, location_id={self.location_id}, level={self.water_level}m, time={self.timestamp})>"


class Forecast(Base):
    """
    Stores ML-generated forecasts for future water levels
    """
    __tablename__ = "forecasts"

    id = Column(Integer, primary_key=True, index=True)
    location_id = Column(Integer, ForeignKey("locations.id", ondelete="CASCADE"), nullable=False)
    forecast_date = Column(DateTime, nullable=False, index=True)
    predicted_level = Column(Float, nullable=False)
    confidence_lower = Column(Float, nullable=True)  # Lower confidence bound
    confidence_upper = Column(Float, nullable=True)  # Upper confidence bound
    model_used = Column(String(50), default="ARIMA")  # ARIMA, LSTM
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    location = relationship("Location", back_populates="forecasts")

    # Composite index
    __table_args__ = (
        Index('idx_location_forecast_date', 'location_id', 'forecast_date'),
    )

    def __repr__(self):
        return f"<Forecast(id={self.id}, location_id={self.location_id}, date={self.forecast_date}, level={self.predicted_level}m)>"


class Alert(Base):
    """
    Stores alerts triggered by anomalies or critical conditions
    """
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, index=True)
    location_id = Column(Integer, ForeignKey("locations.id", ondelete="CASCADE"), nullable=False)
    alert_type = Column(String(100), nullable=False)  # SUDDEN_DROP, LOW_LEVEL, ANOMALY, DEPLETION
    severity = Column(String(50), default="WARNING")  # INFO, WARNING, CRITICAL
    message = Column(String(500), nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    is_resolved = Column(Integer, default=0)  # 0=active, 1=resolved
    resolved_at = Column(DateTime, nullable=True)

    # Relationships
    location = relationship("Location", back_populates="alerts")

    def __repr__(self):
        return f"<Alert(id={self.id}, type='{self.alert_type}', severity='{self.severity}', time={self.timestamp})>"
