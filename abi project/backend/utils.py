"""
Utility Functions
Helper functions for data processing, classification, and calculations
"""

from typing import Dict, List
import pandas as pd
from datetime import datetime, timedelta


def classify_groundwater_zone(current_level: float, depletion_rate: float, 
                              historical_avg: float = None) -> Dict[str, str]:
    """
    Classify groundwater zone based on multiple criteria
    
    Zones:
    - Safe: Level > 15m, stable/rising trend
    - Semi-Critical: 10m < Level ≤ 15m, slow decline
    - Critical: 5m < Level ≤ 10m, moderate decline
    - Over-Exploited: Level ≤ 5m or rapid depletion
    
    Args:
        current_level: Current water level in meters
        depletion_rate: Rate of depletion (m/day), negative indicates decline
        historical_avg: Historical average level for comparison
        
    Returns:
        Dictionary with zone classification and details
    """
    
    # Primary classification based on water level
    if current_level <= 5.0:
        zone = "Over-Exploited"
        color = "#d32f2f"  # Red
        risk_level = "EXTREME"
    elif current_level <= 10.0:
        zone = "Critical"
        color = "#f57c00"  # Orange
        risk_level = "HIGH"
    elif current_level <= 15.0:
        zone = "Semi-Critical"
        color = "#fbc02d"  # Yellow
        risk_level = "MODERATE"
    else:
        zone = "Safe"
        color = "#388e3c"  # Green
        risk_level = "LOW"
    
    # Adjust based on depletion rate
    if depletion_rate > 0.5:  # Rapid depletion
        if zone == "Safe":
            zone = "Semi-Critical"
            color = "#fbc02d"
            risk_level = "MODERATE"
        elif zone == "Semi-Critical":
            zone = "Critical"
            color = "#f57c00"
            risk_level = "HIGH"
    
    # Consider historical comparison if available
    if historical_avg is not None:
        decline_percentage = ((historical_avg - current_level) / historical_avg) * 100
        
        if decline_percentage > 50:  # More than 50% decline
            risk_level = "EXTREME"
            if zone != "Over-Exploited":
                zone = "Critical"
    
    return {
        'zone': zone,
        'color': color,
        'risk_level': risk_level,
        'current_level': round(current_level, 2),
        'depletion_rate': round(depletion_rate, 3)
    }


def should_trigger_alert(current_level: float, previous_level: float, 
                        depletion_rate: float, config: Dict = None) -> List[Dict]:
    """
    Determine if alerts should be triggered based on conditions
    
    Args:
        current_level: Current water level
        previous_level: Previous water level reading
        depletion_rate: Current depletion rate
        config: Alert configuration thresholds
        
    Returns:
        List of alert dictionaries
    """
    if config is None:
        config = {
            'critical_drop_threshold': 2.0,
            'safe_level_minimum': 10.0,
            'depletion_rate_threshold': 0.5
        }
    
    alerts = []
    
    # Check for sudden drop
    drop = previous_level - current_level
    if drop > config['critical_drop_threshold']:
        alerts.append({
            'type': 'SUDDEN_DROP',
            'severity': 'CRITICAL',
            'message': f"Sudden water level drop detected: {drop:.2f}m in one reading"
        })
    
    # Check for low water level
    if current_level < config['safe_level_minimum']:
        alerts.append({
            'type': 'LOW_LEVEL',
            'severity': 'WARNING' if current_level > 5 else 'CRITICAL',
            'message': f"Water level below safe threshold: {current_level:.2f}m"
        })
    
    # Check for continuous depletion
    if depletion_rate > config['depletion_rate_threshold']:
        alerts.append({
            'type': 'DEPLETION',
            'severity': 'WARNING',
            'message': f"High depletion rate detected: {depletion_rate:.3f}m/day"
        })
    
    return alerts


def calculate_statistics(data: pd.Series) -> Dict[str, float]:
    """
    Calculate statistical measures for water level data
    
    Args:
        data: Series of water level values
        
    Returns:
        Dictionary with statistical measures
    """
    if len(data) == 0:
        return {
            'mean': 0.0,
            'median': 0.0,
            'std': 0.0,
            'min': 0.0,
            'max': 0.0,
            'range': 0.0
        }
    
    return {
        'mean': float(data.mean()),
        'median': float(data.median()),
        'std': float(data.std()),
        'min': float(data.min()),
        'max': float(data.max()),
        'range': float(data.max() - data.min()),
        'q25': float(data.quantile(0.25)),
        'q75': float(data.quantile(0.75))
    }


def get_time_range_filter(days: int = 30) -> datetime:
    """
    Get datetime for filtering data within last N days
    
    Args:
        days: Number of days to look back
        
    Returns:
        Datetime object for filtering
    """
    return datetime.utcnow() - timedelta(days=days)


def format_response(success: bool, data: any = None, message: str = None, 
                   error: str = None) -> Dict:
    """
    Standardized API response format
    
    Args:
        success: Whether operation was successful
        data: Response data payload
        message: Success message
        error: Error message if failed
        
    Returns:
        Formatted response dictionary
    """
    response = {
        'success': success,
        'timestamp': datetime.utcnow().isoformat()
    }
    
    if data is not None:
        response['data'] = data
    
    if message:
        response['message'] = message
    
    if error:
        response['error'] = error
    
    return response


def validate_coordinates(latitude: float, longitude: float) -> bool:
    """
    Validate geographic coordinates
    
    Args:
        latitude: Latitude value
        longitude: Longitude value
        
    Returns:
        True if valid, False otherwise
    """
    if not isinstance(latitude, (int, float)) or not isinstance(longitude, (int, float)):
        return False
    
    if not (-90 <= latitude <= 90):
        return False
    
    if not (-180 <= longitude <= 180):
        return False
    
    return True


def prepare_timeseries_data(df: pd.DataFrame) -> pd.DataFrame:
    """
    Prepare time series data for ML models
    
    Args:
        df: Raw dataframe with timestamp and water_level
        
    Returns:
        Prepared dataframe sorted by time
    """
    # Sort by timestamp
    df_sorted = df.sort_values('timestamp').copy()
    
    # Ensure timestamp is datetime
    if not pd.api.types.is_datetime64_any_dtype(df_sorted['timestamp']):
        df_sorted['timestamp'] = pd.to_datetime(df_sorted['timestamp'])
    
    # Remove duplicates
    df_sorted = df_sorted.drop_duplicates(subset=['timestamp'], keep='last')
    
    # Reset index
    df_sorted = df_sorted.reset_index(drop=True)
    
    return df_sorted


def calculate_seasonal_index(df: pd.DataFrame) -> pd.DataFrame:
    """
    Calculate seasonal indices for water level data
    
    Args:
        df: DataFrame with timestamp and water_level
        
    Returns:
        DataFrame with seasonal features added
    """
    df_copy = df.copy()
    
    # Extract temporal features
    df_copy['month'] = df_copy['timestamp'].dt.month
    df_copy['day_of_year'] = df_copy['timestamp'].dt.dayofyear
    df_copy['day_of_week'] = df_copy['timestamp'].dt.dayofweek
    
    # Calculate seasonal mean for each month
    monthly_avg = df_copy.groupby('month')['water_level'].transform('mean')
    overall_avg = df_copy['water_level'].mean()
    
    df_copy['seasonal_index'] = monthly_avg / overall_avg if overall_avg != 0 else 1.0
    
    return df_copy


def get_health_status(db_connected: bool, model_loaded: bool, 
                     last_data_time: datetime = None) -> Dict:
    """
    Get system health status
    
    Args:
        db_connected: Database connection status
        model_loaded: ML model load status
        last_data_time: Timestamp of last received data
        
    Returns:
        Health status dictionary
    """
    status = {
        'healthy': True,
        'components': {
            'database': 'operational' if db_connected else 'down',
            'ml_model': 'loaded' if model_loaded else 'not_loaded',
            'data_stream': 'active'
        }
    }
    
    # Check data freshness
    if last_data_time:
        time_since_last = datetime.utcnow() - last_data_time
        if time_since_last > timedelta(hours=1):
            status['components']['data_stream'] = 'stale'
            status['healthy'] = False
    
    # Overall health
    if not db_connected or not model_loaded:
        status['healthy'] = False
    
    return status


def generate_report_summary(location_name: str, data_stats: Dict, 
                           trend: str, zone: str, alerts_count: int) -> str:
    """
    Generate human-readable summary report
    
    Args:
        location_name: Name of the location
        data_stats: Statistical data dictionary
        trend: Trend analysis result
        zone: Zone classification
        alerts_count: Number of active alerts
        
    Returns:
        Summary report string
    """
    report = f"""
    === Groundwater Status Report ===
    Location: {location_name}
    
    Current Status:
    - Water Level: {data_stats.get('mean', 0):.2f}m (avg)
    - Trend: {trend.upper()}
    - Classification: {zone}
    - Active Alerts: {alerts_count}
    
    Statistics:
    - Minimum: {data_stats.get('min', 0):.2f}m
    - Maximum: {data_stats.get('max', 0):.2f}m
    - Range: {data_stats.get('range', 0):.2f}m
    - Std Dev: {data_stats.get('std', 0):.2f}m
    
    Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC
    """
    
    return report.strip()
