"""
Machine Learning Models for Time-Series Forecasting
Implements ARIMA and LSTM models for groundwater level prediction
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Tuple
import warnings
warnings.filterwarnings('ignore')

# Statistical models
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.statespace.sarimax import SARIMAX
from statsmodels.tsa.seasonal import seasonal_decompose

# Deep Learning
try:
    from tensorflow import keras
    from keras.models import Sequential, load_model
    from keras.layers import LSTM, Dense, Dropout
    from keras.callbacks import EarlyStopping
    KERAS_AVAILABLE = True
except ImportError:
    KERAS_AVAILABLE = False
    print("⚠️ TensorFlow/Keras not available. LSTM models will be disabled.")

# Metrics
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.preprocessing import MinMaxScaler

import os
import joblib
from datetime import datetime, timedelta


class ARIMAForecaster:
    """
    ARIMA-based time series forecasting for water levels
    """
    
    def __init__(self, order: Tuple[int, int, int] = None):
        """
        Initialize ARIMA forecaster
        
        Args:
            order: ARIMA order (p, d, q). If None, will auto-select
        """
        self.order = order
        self.model = None
        self.fitted_model = None
        
    def auto_select_order(self, data: pd.Series, max_p: int = 5, 
                         max_d: int = 2, max_q: int = 5) -> Tuple[int, int, int]:
        """
        Automatically select best ARIMA order using AIC
        
        Args:
            data: Time series data
            max_p: Maximum AR order
            max_d: Maximum differencing order
            max_q: Maximum MA order
            
        Returns:
            Best (p, d, q) order tuple
        """
        best_aic = np.inf
        best_order = (1, 1, 1)
        
        for p in range(0, max_p + 1):
            for d in range(0, max_d + 1):
                for q in range(0, max_q + 1):
                    try:
                        model = ARIMA(data, order=(p, d, q))
                        fitted = model.fit()
                        
                        if fitted.aic < best_aic:
                            best_aic = fitted.aic
                            best_order = (p, d, q)
                    except:
                        continue
        
        return best_order
    
    def fit(self, data: pd.Series, auto_order: bool = True) -> Dict:
        """
        Fit ARIMA model to data
        
        Args:
            data: Time series of water levels
            auto_order: Whether to auto-select order
            
        Returns:
            Training results dictionary
        """
        if len(data) < 10:
            raise ValueError("Need at least 10 data points for ARIMA modeling")
        
        # Auto-select order if needed
        if auto_order or self.order is None:
            self.order = self.auto_select_order(data)
        
        # Fit model
        self.model = ARIMA(data, order=self.order)
        self.fitted_model = self.model.fit()
        
        # Calculate in-sample metrics
        predictions = self.fitted_model.fittedvalues
        mae = mean_absolute_error(data[len(data)-len(predictions):], predictions)
        rmse = np.sqrt(mean_squared_error(data[len(data)-len(predictions):], predictions))
        
        return {
            'order': self.order,
            'aic': self.fitted_model.aic,
            'bic': self.fitted_model.bic,
            'mae': mae,
            'rmse': rmse
        }
    
    def forecast(self, steps: int = 30) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Generate forecasts
        
        Args:
            steps: Number of steps ahead to forecast
            
        Returns:
            Tuple of (predictions, lower_conf, upper_conf)
        """
        if self.fitted_model is None:
            raise ValueError("Model must be fitted before forecasting")
        
        # Generate forecast with confidence intervals
        forecast_result = self.fitted_model.forecast(steps=steps)
        
        # Get confidence intervals
        forecast_df = self.fitted_model.get_forecast(steps=steps)
        confidence_intervals = forecast_df.conf_int(alpha=0.05)  # 95% CI
        
        predictions = forecast_result.values if hasattr(forecast_result, 'values') else forecast_result
        lower_conf = confidence_intervals.iloc[:, 0].values
        upper_conf = confidence_intervals.iloc[:, 1].values
        
        return predictions, lower_conf, upper_conf
    
    def save(self, filepath: str):
        """Save fitted model to disk"""
        if self.fitted_model is None:
            raise ValueError("No fitted model to save")
        
        model_data = {
            'order': self.order,
            'fitted_model': self.fitted_model
        }
        joblib.dump(model_data, filepath)
    
    def load(self, filepath: str):
        """Load fitted model from disk"""
        model_data = joblib.load(filepath)
        self.order = model_data['order']
        self.fitted_model = model_data['fitted_model']


class LSTMForecaster:
    """
    LSTM-based deep learning forecasting for water levels
    """
    
    def __init__(self, lookback: int = 30, units: int = 50):
        """
        Initialize LSTM forecaster
        
        Args:
            lookback: Number of past time steps to use for prediction
            units: Number of LSTM units
        """
        if not KERAS_AVAILABLE:
            raise ImportError("TensorFlow/Keras required for LSTM models")
        
        self.lookback = lookback
        self.units = units
        self.model = None
        self.scaler = MinMaxScaler(feature_range=(0, 1))
        self.history = None
    
    def prepare_data(self, data: pd.Series) -> Tuple[np.ndarray, np.ndarray]:
        """
        Prepare data for LSTM training
        
        Args:
            data: Time series data
            
        Returns:
            Tuple of (X, y) training arrays
        """
        # Scale data
        scaled_data = self.scaler.fit_transform(data.values.reshape(-1, 1))
        
        X, y = [], []
        for i in range(self.lookback, len(scaled_data)):
            X.append(scaled_data[i-self.lookback:i, 0])
            y.append(scaled_data[i, 0])
        
        X = np.array(X)
        y = np.array(y)
        
        # Reshape for LSTM [samples, time steps, features]
        X = np.reshape(X, (X.shape[0], X.shape[1], 1))
        
        return X, y
    
    def build_model(self):
        """Build LSTM neural network architecture"""
        model = Sequential([
            LSTM(units=self.units, return_sequences=True, 
                 input_shape=(self.lookback, 1)),
            Dropout(0.2),
            LSTM(units=self.units, return_sequences=False),
            Dropout(0.2),
            Dense(units=25),
            Dense(units=1)
        ])
        
        model.compile(optimizer='adam', loss='mean_squared_error')
        self.model = model
    
    def fit(self, data: pd.Series, epochs: int = 50, batch_size: int = 32,
            validation_split: float = 0.1) -> Dict:
        """
        Train LSTM model
        
        Args:
            data: Time series data
            epochs: Number of training epochs
            batch_size: Batch size for training
            validation_split: Fraction of data for validation
            
        Returns:
            Training results dictionary
        """
        if len(data) < self.lookback + 10:
            raise ValueError(f"Need at least {self.lookback + 10} data points for LSTM")
        
        # Prepare data
        X, y = self.prepare_data(data)
        
        # Build model
        self.build_model()
        
        # Early stopping callback
        early_stop = EarlyStopping(monitor='val_loss', patience=5, restore_best_weights=True)
        
        # Train model
        self.history = self.model.fit(
            X, y,
            epochs=epochs,
            batch_size=batch_size,
            validation_split=validation_split,
            callbacks=[early_stop],
            verbose=0
        )
        
        # Calculate metrics
        predictions = self.model.predict(X, verbose=0)
        predictions = self.scaler.inverse_transform(predictions)
        y_actual = self.scaler.inverse_transform(y.reshape(-1, 1))
        
        mae = mean_absolute_error(y_actual, predictions)
        rmse = np.sqrt(mean_squared_error(y_actual, predictions))
        
        return {
            'epochs_trained': len(self.history.history['loss']),
            'final_loss': self.history.history['loss'][-1],
            'mae': mae,
            'rmse': rmse
        }
    
    def forecast(self, last_sequence: pd.Series, steps: int = 30) -> np.ndarray:
        """
        Generate future forecasts
        
        Args:
            last_sequence: Last N values (where N = lookback)
            steps: Number of steps ahead to forecast
            
        Returns:
            Array of predictions
        """
        if self.model is None:
            raise ValueError("Model must be fitted before forecasting")
        
        # Take last lookback values
        current_sequence = last_sequence.tail(self.lookback).values.reshape(-1, 1)
        current_sequence = self.scaler.transform(current_sequence)
        
        predictions = []
        
        for _ in range(steps):
            # Reshape for prediction
            X = current_sequence.reshape(1, self.lookback, 1)
            
            # Predict next value
            pred = self.model.predict(X, verbose=0)[0, 0]
            predictions.append(pred)
            
            # Update sequence
            current_sequence = np.append(current_sequence[1:], [[pred]], axis=0)
        
        # Inverse transform predictions
        predictions = np.array(predictions).reshape(-1, 1)
        predictions = self.scaler.inverse_transform(predictions)
        
        return predictions.flatten()
    
    def save(self, filepath: str):
        """Save model to disk"""
        if self.model is None:
            raise ValueError("No model to save")
        
        # Save Keras model
        self.model.save(filepath)
        
        # Save scaler separately
        scaler_path = filepath.replace('.h5', '_scaler.pkl')
        joblib.dump(self.scaler, scaler_path)
    
    def load(self, filepath: str):
        """Load model from disk"""
        self.model = load_model(filepath)
        
        # Load scaler
        scaler_path = filepath.replace('.h5', '_scaler.pkl')
        self.scaler = joblib.load(scaler_path)


class EnsembleForecaster:
    """
    Ensemble of ARIMA and LSTM for robust predictions
    """
    
    def __init__(self):
        self.arima = ARIMAForecaster()
        self.lstm = LSTMForecaster() if KERAS_AVAILABLE else None
    
    def fit(self, data: pd.Series) -> Dict:
        """Fit both models"""
        results = {}
        
        # Fit ARIMA
        try:
            arima_results = self.arima.fit(data)
            results['arima'] = arima_results
        except Exception as e:
            results['arima'] = {'error': str(e)}
        
        # Fit LSTM if available
        if self.lstm and len(data) >= 50:
            try:
                lstm_results = self.lstm.fit(data)
                results['lstm'] = lstm_results
            except Exception as e:
                results['lstm'] = {'error': str(e)}
        
        return results
    
    def forecast(self, data: pd.Series, steps: int = 30) -> Dict:
        """
        Generate ensemble forecast
        
        Returns weighted average of ARIMA and LSTM predictions
        """
        forecasts = {}
        
        # ARIMA forecast
        try:
            arima_pred, arima_lower, arima_upper = self.arima.forecast(steps)
            forecasts['arima'] = arima_pred
            forecasts['confidence_lower'] = arima_lower
            forecasts['confidence_upper'] = arima_upper
        except Exception as e:
            forecasts['arima_error'] = str(e)
        
        # LSTM forecast
        if self.lstm:
            try:
                lstm_pred = self.lstm.forecast(data, steps)
                forecasts['lstm'] = lstm_pred
            except Exception as e:
                forecasts['lstm_error'] = str(e)
        
        # Ensemble (weighted average)
        if 'arima' in forecasts and 'lstm' in forecasts:
            # Weight ARIMA more for short-term, LSTM for long-term
            weights_arima = np.linspace(0.7, 0.3, steps)
            weights_lstm = 1 - weights_arima
            
            ensemble = (forecasts['arima'] * weights_arima + 
                       forecasts['lstm'] * weights_lstm)
            forecasts['ensemble'] = ensemble
        elif 'arima' in forecasts:
            forecasts['ensemble'] = forecasts['arima']
        elif 'lstm' in forecasts:
            forecasts['ensemble'] = forecasts['lstm']
        
        return forecasts


def create_features(df: pd.DataFrame, target_col: str = 'water_level') -> pd.DataFrame:
    """
    Create features for ML models
    
    Features:
    - Lag features (1, 7, 30 days)
    - Rolling statistics (mean, std)
    - Temporal features (day, month, day of week)
    
    Args:
        df: DataFrame with timestamp and water_level
        target_col: Name of target column
        
    Returns:
        DataFrame with engineered features
    """
    df_features = df.copy()
    
    # Lag features
    for lag in [1, 7, 14, 30]:
        df_features[f'lag_{lag}'] = df_features[target_col].shift(lag)
    
    # Rolling statistics
    for window in [7, 14, 30]:
        df_features[f'rolling_mean_{window}'] = df_features[target_col].rolling(window).mean()
        df_features[f'rolling_std_{window}'] = df_features[target_col].rolling(window).std()
    
    # Temporal features
    df_features['day_of_week'] = df_features['timestamp'].dt.dayofweek
    df_features['day_of_month'] = df_features['timestamp'].dt.day
    df_features['month'] = df_features['timestamp'].dt.month
    df_features['day_of_year'] = df_features['timestamp'].dt.dayofyear
    
    # Drop NaN values created by lagging
    df_features = df_features.dropna()
    
    return df_features


def evaluate_forecast(actual: np.ndarray, predicted: np.ndarray) -> Dict:
    """
    Evaluate forecast accuracy
    
    Args:
        actual: Actual values
        predicted: Predicted values
        
    Returns:
        Dictionary with evaluation metrics
    """
    mae = mean_absolute_error(actual, predicted)
    mse = mean_squared_error(actual, predicted)
    rmse = np.sqrt(mse)
    
    # Mean Absolute Percentage Error
    mape = np.mean(np.abs((actual - predicted) / actual)) * 100
    
    return {
        'mae': float(mae),
        'mse': float(mse),
        'rmse': float(rmse),
        'mape': float(mape)
    }
