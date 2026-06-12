"""
DWLR Sensor Simulator
Simulates real-time sensor data for testing and demonstration
"""

import asyncio
import aiohttp
import random
import numpy as np
from datetime import datetime, timedelta
from typing import List
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DWLRSensor:
    """
    Simulates a Digital Water Level Recorder sensor
    """
    
    def __init__(self, location_id: int, base_level: float = 15.0,
                 noise_level: float = 0.2, trend: str = 'stable'):
        """
        Initialize sensor simulator
        
        Args:
            location_id: Location ID for this sensor
            base_level: Base water level in meters
            noise_level: Amount of random noise to add
            trend: 'stable', 'rising', 'declining'
        """
        self.location_id = location_id
        self.base_level = base_level
        self.current_level = base_level
        self.noise_level = noise_level
        self.trend = trend
        self.reading_count = 0
        
        # Trend parameters
        if trend == 'rising':
            self.trend_rate = 0.002  # meters per reading
        elif trend == 'declining':
            self.trend_rate = -0.003
        else:
            self.trend_rate = 0.0
    
    def get_reading(self) -> float:
        """
        Generate a sensor reading
        
        Returns:
            Water level reading in meters
        """
        self.reading_count += 1
        
        # Apply trend
        self.current_level += self.trend_rate
        
        # Add random noise
        noise = np.random.normal(0, self.noise_level)
        reading = self.current_level + noise
        
        # Add occasional anomalies (5% chance)
        if random.random() < 0.05:
            anomaly_type = random.choice(['spike', 'drop'])
            if anomaly_type == 'spike':
                reading += random.uniform(2, 4)
            else:
                reading -= random.uniform(2, 4)
            logger.warning(f"🔴 Anomaly injected: {anomaly_type} for location {self.location_id}")
        
        # Add seasonal variation (simple sinusoidal)
        day_of_year = datetime.now().timetuple().tm_yday
        seasonal_effect = 0.5 * np.sin(2 * np.pi * day_of_year / 365)
        reading += seasonal_effect
        
        # Ensure non-negative
        reading = max(0.1, reading)
        
        return round(reading, 2)
    
    def inject_sudden_drop(self):
        """Inject a sudden drop event"""
        self.current_level -= random.uniform(2, 5)
        logger.warning(f"🚨 Sudden drop injected for location {self.location_id}")


class SensorNetwork:
    """
    Manages multiple sensor simulators
    """
    
    def __init__(self, api_base_url: str = "http://localhost:8000"):
        """
        Initialize sensor network
        
        Args:
            api_base_url: Base URL of the FastAPI backend
        """
        self.api_base_url = api_base_url
        self.sensors: List[DWLRSensor] = []
        self.running = False
    
    def add_sensor(self, location_id: int, base_level: float = 15.0,
                   trend: str = 'stable'):
        """
        Add a sensor to the network
        
        Args:
            location_id: Location ID
            base_level: Base water level
            trend: Trend type
        """
        sensor = DWLRSensor(location_id, base_level, trend=trend)
        self.sensors.append(sensor)
        logger.info(f"✅ Added sensor for location {location_id} "
                   f"(base: {base_level}m, trend: {trend})")
    
    async def send_reading(self, session: aiohttp.ClientSession, 
                          location_id: int, water_level: float):
        """
        Send sensor reading to API
        
        Args:
            session: aiohttp session
            location_id: Location ID
            water_level: Water level reading
        """
        url = f"{self.api_base_url}/dwlr-data"
        
        data = {
            'location_id': location_id,
            'water_level': water_level,
            'timestamp': datetime.utcnow().isoformat(),
            'latitude': 28.6139 + random.uniform(-0.1, 0.1),  # Simulate GPS drift
            'longitude': 77.2090 + random.uniform(-0.1, 0.1)
        }
        
        try:
            async with session.post(url, json=data) as response:
                if response.status == 200:
                    result = await response.json()
                    logger.info(f"📡 Location {location_id}: {water_level}m sent successfully")
                else:
                    logger.error(f"❌ Failed to send data: {response.status}")
        except Exception as e:
            logger.error(f"❌ Error sending data: {e}")
    
    async def run_sensor(self, sensor: DWLRSensor, session: aiohttp.ClientSession,
                        interval: int = 5):
        """
        Run a single sensor continuously
        
        Args:
            sensor: DWLRSensor instance
            session: aiohttp session
            interval: Reading interval in seconds
        """
        while self.running:
            # Get reading
            reading = sensor.get_reading()
            
            # Send to API
            await self.send_reading(session, sensor.location_id, reading)
            
            # Wait for next reading
            await asyncio.sleep(interval)
    
    async def start(self, interval: int = 5):
        """
        Start all sensors
        
        Args:
            interval: Reading interval in seconds
        """
        self.running = True
        logger.info(f"🚀 Starting {len(self.sensors)} sensors "
                   f"(interval: {interval}s)")
        
        async with aiohttp.ClientSession() as session:
            # Create tasks for all sensors
            tasks = [
                self.run_sensor(sensor, session, interval)
                for sensor in self.sensors
            ]
            
            # Run all sensors concurrently
            await asyncio.gather(*tasks)
    
    def stop(self):
        """Stop all sensors"""
        self.running = False
        logger.info("⏸️ Stopping sensor network")


async def main():
    """
    Main function to run sensor simulation
    """
    # Create sensor network
    network = SensorNetwork(api_base_url="http://localhost:8000")
    
    # Fetch all locations from API
    logger.info("Fetching locations from API...")
    try:
        import urllib.request
        import json
        req = urllib.request.Request("http://localhost:8000/locations")
        with urllib.request.urlopen(req) as response:
            result = json.loads(response.read().decode())
            locations = result.get("data", [])
            logger.info(f"Successfully fetched {len(locations)} locations from API.")
    except Exception as e:
        logger.error(f"Failed to fetch locations from API: {e}")
        locations = []
        
    for idx, loc in enumerate(locations):
        location_id = loc["id"]
        # Generate varied baseline between 5m to 25m
        base_level = round(random.uniform(5.0, 25.0), 1)
        # Assign trend based on modulo to ensure variation
        trend = ['stable', 'declining', 'rising'][idx % 3]
        network.add_sensor(location_id=location_id, base_level=base_level, trend=trend)
    
    # Optional: Inject sudden drop after 60 seconds
    async def inject_anomaly():
        await asyncio.sleep(60)
        if network.sensors:
            sensor = random.choice(network.sensors)
            sensor.inject_sudden_drop()
    
    # Start sensors
    try:
        # Run anomaly injection in background
        asyncio.create_task(inject_anomaly())
        
        # Start sensor network
        await network.start(interval=5)
    except KeyboardInterrupt:
        logger.info("\n⚠️ Simulation stopped by user")
        network.stop()


if __name__ == "__main__":
    """
    Run sensor simulator:
    python backend/sensor_simulator.py
    """
    print("""
    ╔═══════════════════════════════════════════════════════════╗
    ║     DWLR Sensor Network Simulator                         ║
    ║                                                           ║
    ║  Simulating massive dynamic network of sensors...         ║
    ║  (Fetching array from backend database)                   ║
    ║                                                           ║
    ║  Sending data every 5 seconds...                         ║
    ║  Press Ctrl+C to stop                                    ║
    ╚═══════════════════════════════════════════════════════════╝
    """)
    
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n✅ Simulation stopped")
