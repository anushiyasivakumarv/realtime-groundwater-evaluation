"""
Anomaly Detection Module
Implements Z-score and IQR methods for identifying anomalous water level readings
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Tuple
from scipy import stats


class AnomalyDetector:
    """
    Detects anomalies in water level time series data
    using statistical methods
    """
    
    def __init__(self, z_threshold: float = 3.0, iqr_multiplier: float = 1.5):
        """
        Initialize anomaly detector
        
        Args:
            z_threshold: Number of standard deviations for Z-score method
            iqr_multiplier: Multiplier for IQR method (1.5 = outliers, 3.0 = extreme outliers)
        """
        self.z_threshold = z_threshold
        self.iqr_multiplier = iqr_multiplier
    
    def detect_zscore(self, data: pd.Series) -> pd.Series:
        """
        Detect anomalies using Z-score method
        
        Args:
            data: Time series of water levels
            
        Returns:
            Boolean series where True indicates anomaly
        """
        if len(data) < 3:
            return pd.Series([False] * len(data), index=data.index)
        
        # Calculate Z-scores
        mean = data.mean()
        std = data.std()
        
        if std == 0:
            return pd.Series([False] * len(data), index=data.index)
        
        z_scores = np.abs((data - mean) / std)
        anomalies = z_scores > self.z_threshold
        
        return anomalies
    
    def detect_iqr(self, data: pd.Series) -> pd.Series:
        """
        Detect anomalies using Interquartile Range (IQR) method
        
        Args:
            data: Time series of water levels
            
        Returns:
            Boolean series where True indicates anomaly
        """
        if len(data) < 4:
            return pd.Series([False] * len(data), index=data.index)
        
        Q1 = data.quantile(0.25)
        Q3 = data.quantile(0.75)
        IQR = Q3 - Q1
        
        lower_bound = Q1 - self.iqr_multiplier * IQR
        upper_bound = Q3 + self.iqr_multiplier * IQR
        
        anomalies = (data < lower_bound) | (data > upper_bound)
        
        return anomalies
    
    def detect_combined(self, data: pd.Series) -> pd.Series:
        """
        Detect anomalies using both Z-score and IQR methods
        Returns True if either method flags as anomaly
        
        Args:
            data: Time series of water levels
            
        Returns:
            Boolean series where True indicates anomaly
        """
        zscore_anomalies = self.detect_zscore(data)
        iqr_anomalies = self.detect_iqr(data)
        
        # Combine methods (OR operation)
        combined_anomalies = zscore_anomalies | iqr_anomalies
        
        return combined_anomalies
    
    def detect_sudden_drop(self, data: pd.Series, threshold: float = 2.0) -> List[int]:
        """
        Detect sudden drops in water level
        
        Args:
            data: Time series of water levels
            threshold: Minimum drop (in meters) to be considered sudden
            
        Returns:
            List of indices where sudden drops occurred
        """
        if len(data) < 2:
            return []
        
        # Calculate differences between consecutive readings
        diffs = data.diff()
        
        # Find sudden drops (negative changes exceeding threshold)
        sudden_drops = diffs[diffs < -threshold]
        
        return sudden_drops.index.tolist()
    
    def detect_continuous_decline(self, data: pd.Series, window: int = 30, 
                                 slope_threshold: float = -0.01) -> bool:
        """
        Detect continuous declining trend
        
        Args:
            data: Time series of water levels
            window: Number of data points to consider for trend
            slope_threshold: Minimum negative slope to flag as declining
            
        Returns:
            True if continuous decline detected
        """
        if len(data) < window:
            return False
        
        # Get recent data
        recent_data = data.tail(window)
        
        # Fit linear regression to get trend
        x = np.arange(len(recent_data))
        y = recent_data.values
        
        try:
            slope, intercept, r_value, p_value, std_err = stats.linregress(x, y)
            
            # Check if slope is significantly negative
            if slope < slope_threshold and p_value < 0.05:
                return True
        except:
            pass
        
        return False
    
    def analyze_data_quality(self, data: pd.DataFrame) -> Dict[str, any]:
        """
        Analyze data quality and return statistics
        
        Args:
            data: DataFrame with timestamp and water_level columns
            
        Returns:
            Dictionary with quality metrics
        """
        analysis = {
            'total_records': len(data),
            'missing_values': data['water_level'].isna().sum(),
            'duplicate_timestamps': data['timestamp'].duplicated().sum(),
            'negative_values': (data['water_level'] < 0).sum(),
            'zero_values': (data['water_level'] == 0).sum(),
        }
        
        if len(data) > 1:
            # Check for time gaps
            data_sorted = data.sort_values('timestamp')
            time_diffs = data_sorted['timestamp'].diff()
            analysis['max_time_gap'] = time_diffs.max()
            analysis['mean_time_gap'] = time_diffs.mean()
        
        return analysis


def clean_dwlr_data(df: pd.DataFrame) -> pd.DataFrame:
    """
    Clean noisy DWLR readings
    
    Args:
        df: DataFrame with columns [timestamp, water_level]
        
    Returns:
        Cleaned DataFrame
    """
    # Create a copy
    cleaned = df.copy()
    
    # Remove duplicates based on timestamp
    cleaned = cleaned.drop_duplicates(subset=['timestamp'], keep='first')
    
    # Sort by timestamp
    cleaned = cleaned.sort_values('timestamp').reset_index(drop=True)
    
    # Remove negative values (physically impossible)
    cleaned = cleaned[cleaned['water_level'] >= 0]
    
    # Remove extreme outliers (> 1000m is unrealistic for groundwater)
    cleaned = cleaned[cleaned['water_level'] <= 1000]
    
    return cleaned


def interpolate_missing_values(df: pd.DataFrame, method: str = 'linear') -> pd.DataFrame:
    """
    Interpolate missing water level values
    
    Args:
        df: DataFrame with timestamp and water_level columns
        method: Interpolation method ('linear', 'time', 'polynomial')
        
    Returns:
        DataFrame with interpolated values
    """
    df_copy = df.copy()
    
    # Set timestamp as index for time-based interpolation
    if 'timestamp' in df_copy.columns:
        df_copy = df_copy.set_index('timestamp')
    
    # Interpolate missing values
    if method == 'time':
        df_copy['water_level'] = df_copy['water_level'].interpolate(method='time')
    else:
        df_copy['water_level'] = df_copy['water_level'].interpolate(method=method)
    
    # Fill remaining NaN at the edges with forward/backward fill
    df_copy['water_level'] = df_copy['water_level'].fillna(method='ffill').fillna(method='bfill')
    
    return df_copy.reset_index()


def calculate_recharge_depletion(df: pd.DataFrame, period_days: int = 30) -> Dict[str, float]:
    """
    Calculate recharge and depletion rates
    
    Args:
        df: DataFrame with timestamp and water_level columns
        period_days: Period to calculate rates over
        
    Returns:
        Dictionary with recharge_rate and depletion_rate
    """
    if len(df) < 2:
        return {'recharge_rate': 0.0, 'depletion_rate': 0.0, 'net_change': 0.0}
    
    # Sort by timestamp
    df_sorted = df.sort_values('timestamp')
    
    # Calculate change over period
    if len(df_sorted) >= period_days:
        recent = df_sorted.tail(period_days)
    else:
        recent = df_sorted
    
    initial_level = recent['water_level'].iloc[0]
    final_level = recent['water_level'].iloc[-1]
    
    net_change = final_level - initial_level
    
    # Calculate rates
    time_span_days = (recent['timestamp'].iloc[-1] - recent['timestamp'].iloc[0]).days + 1
    rate_per_day = net_change / max(time_span_days, 1)
    
    if net_change > 0:
        # Recharge
        return {
            'recharge_rate': abs(rate_per_day),
            'depletion_rate': 0.0,
            'net_change': net_change
        }
    else:
        # Depletion
        return {
            'recharge_rate': 0.0,
            'depletion_rate': abs(rate_per_day),
            'net_change': net_change
        }


def calculate_moving_average(data: pd.Series, window: int = 7) -> pd.Series:
    """
    Calculate moving average trend
    
    Args:
        data: Time series of water levels
        window: Window size for moving average
        
    Returns:
        Moving average series
    """
    return data.rolling(window=window, min_periods=1).mean()


def analyze_trend(df: pd.DataFrame, window: int = 30) -> Dict[str, any]:
    """
    Analyze trend in water level data
    
    Args:
        df: DataFrame with timestamp and water_level columns
        window: Window for trend analysis
        
    Returns:
        Dictionary with trend analysis results
    """
    if len(df) < 2:
        return {
            'trend': 'stable',
            'slope': 0.0,
            'confidence': 0.0
        }
    
    # Get recent data
    recent = df.sort_values('timestamp').tail(min(window, len(df)))
    
    # Fit linear regression
    x = np.arange(len(recent))
    y = recent['water_level'].values
    
    try:
        slope, intercept, r_value, p_value, std_err = stats.linregress(x, y)
        
        # Determine trend based on slope and statistical significance
        if p_value > 0.05:
            trend = 'stable'
        elif slope > 0.01:
            trend = 'rising'
        elif slope < -0.01:
            trend = 'declining'
        else:
            trend = 'stable'
        
        return {
            'trend': trend,
            'slope': float(slope),
            'r_squared': float(r_value ** 2),
            'p_value': float(p_value),
            'confidence': float(1 - p_value)
        }
    except:
        return {
            'trend': 'stable',
            'slope': 0.0,
            'confidence': 0.0
        }
