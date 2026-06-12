"""
WebSocket Streaming Handler
Manages real-time data streaming to connected clients
"""

from fastapi import WebSocket, WebSocketDisconnect
from typing import Dict, List, Set
import json
import asyncio
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class ConnectionManager:
    """
    Manages WebSocket connections for real-time data streaming
    Supports multiple clients per location
    """
    
    def __init__(self):
        # Store active connections: {location_id: [websocket1, websocket2, ...]}
        self.active_connections: Dict[int, List[WebSocket]] = {}
        
        # Global connections (receive all updates)
        self.global_connections: Set[WebSocket] = set()
    
    async def connect(self, websocket: WebSocket, location_id: int = None):
        """
        Accept and register new WebSocket connection
        
        Args:
            websocket: WebSocket connection object
            location_id: Optional location ID for filtered updates.
                        If None, receives all updates.
        """
        await websocket.accept()
        
        if location_id is None:
            # Global connection
            self.global_connections.add(websocket)
            logger.info(f"New global WebSocket connection established")
        else:
            # Location-specific connection
            if location_id not in self.active_connections:
                self.active_connections[location_id] = []
            
            self.active_connections[location_id].append(websocket)
            logger.info(f"New WebSocket connection for location {location_id}")
    
    def disconnect(self, websocket: WebSocket, location_id: int = None):
        """
        Remove WebSocket connection
        
        Args:
            websocket: WebSocket to disconnect
            location_id: Location ID if it was location-specific
        """
        if location_id is None:
            # Remove from global connections
            self.global_connections.discard(websocket)
            logger.info("Global WebSocket disconnected")
        else:
            # Remove from location-specific connections
            if location_id in self.active_connections:
                try:
                    self.active_connections[location_id].remove(websocket)
                    logger.info(f"WebSocket disconnected from location {location_id}")
                    
                    # Clean up empty lists
                    if not self.active_connections[location_id]:
                        del self.active_connections[location_id]
                except ValueError:
                    pass
    
    async def send_personal_message(self, message: dict, websocket: WebSocket):
        """
        Send message to specific WebSocket
        
        Args:
            message: Dictionary to send as JSON
            websocket: Target WebSocket
        """
        try:
            await websocket.send_json(message)
        except Exception as e:
            logger.error(f"Error sending message: {e}")
    
    async def broadcast_to_location(self, message: dict, location_id: int):
        """
        Broadcast message to all clients subscribed to a location
        
        Args:
            message: Dictionary to send as JSON
            location_id: Target location ID
        """
        if location_id not in self.active_connections:
            return
        
        # Get list of connections (copy to avoid modification during iteration)
        connections = self.active_connections[location_id].copy()
        
        # Send to all connections
        disconnected = []
        for connection in connections:
            try:
                await connection.send_json(message)
            except Exception as e:
                logger.error(f"Error broadcasting to location {location_id}: {e}")
                disconnected.append(connection)
        
        # Remove disconnected clients
        for connection in disconnected:
            self.disconnect(connection, location_id)
    
    async def broadcast_global(self, message: dict):
        """
        Broadcast message to all global subscribers
        
        Args:
            message: Dictionary to send as JSON
        """
        disconnected = []
        
        for connection in self.global_connections.copy():
            try:
                await connection.send_json(message)
            except Exception as e:
                logger.error(f"Error broadcasting globally: {e}")
                disconnected.append(connection)
        
        # Remove disconnected clients
        for connection in disconnected:
            self.disconnect(connection)
    
    async def broadcast_all(self, message: dict):
        """
        Broadcast to all connected clients (location-specific and global)
        
        Args:
            message: Dictionary to send as JSON
        """
        # Broadcast to all location-specific connections
        for location_id in list(self.active_connections.keys()):
            await self.broadcast_to_location(message, location_id)
        
        # Broadcast to global connections
        await self.broadcast_global(message)
    
    def get_connection_count(self) -> Dict:
        """
        Get statistics about active connections
        
        Returns:
            Dictionary with connection counts
        """
        location_counts = {
            loc_id: len(connections) 
            for loc_id, connections in self.active_connections.items()
        }
        
        return {
            'total_connections': sum(location_counts.values()) + len(self.global_connections),
            'global_connections': len(self.global_connections),
            'locations': location_counts
        }


# Global connection manager instance
manager = ConnectionManager()


async def handle_websocket_messages(websocket: WebSocket, location_id: int = None):
    """
    Handle incoming messages from WebSocket client
    
    Args:
        websocket: WebSocket connection
        location_id: Optional location ID
    """
    try:
        while True:
            # Receive message from client
            data = await websocket.receive_text()
            
            try:
                message = json.loads(data)
                
                # Handle different message types
                if message.get('type') == 'ping':
                    # Respond to ping
                    await manager.send_personal_message({
                        'type': 'pong',
                        'timestamp': datetime.utcnow().isoformat()
                    }, websocket)
                
                elif message.get('type') == 'subscribe':
                    # Handle subscription requests
                    new_location_id = message.get('location_id')
                    if new_location_id:
                        await manager.send_personal_message({
                            'type': 'subscribed',
                            'location_id': new_location_id,
                            'timestamp': datetime.utcnow().isoformat()
                        }, websocket)
                
                elif message.get('type') == 'get_status':
                    # Send connection status
                    stats = manager.get_connection_count()
                    await manager.send_personal_message({
                        'type': 'status',
                        'data': stats,
                        'timestamp': datetime.utcnow().isoformat()
                    }, websocket)
                
            except json.JSONDecodeError:
                logger.warning(f"Received invalid JSON: {data}")
                
    except WebSocketDisconnect:
        logger.info("WebSocket disconnected by client")
    except Exception as e:
        logger.error(f"Error in WebSocket handler: {e}")


async def stream_water_level_update(location_id: int, water_level: float, 
                                   is_anomaly: bool = False, 
                                   alert_data: dict = None):
    """
    Stream water level update to connected clients
    
    Args:
        location_id: Location ID
        water_level: Current water level
        is_anomaly: Whether this reading is anomalous
        alert_data: Optional alert information
    """
    message = {
        'type': 'water_level_update',
        'location_id': location_id,
        'data': {
            'water_level': round(water_level, 2),
            'timestamp': datetime.utcnow().isoformat(),
            'is_anomaly': is_anomaly
        }
    }
    
    if alert_data:
        message['alert'] = alert_data
    
    # Broadcast to location subscribers
    await manager.broadcast_to_location(message, location_id)
    
    # Also broadcast to global subscribers
    await manager.broadcast_global(message)


async def stream_forecast_update(location_id: int, forecast_data: List[dict]):
    """
    Stream forecast update to connected clients
    
    Args:
        location_id: Location ID
        forecast_data: List of forecast data points
    """
    message = {
        'type': 'forecast_update',
        'location_id': location_id,
        'data': forecast_data,
        'timestamp': datetime.utcnow().isoformat()
    }
    
    await manager.broadcast_to_location(message, location_id)


async def stream_alert(location_id: int, alert_type: str, severity: str, 
                      alert_message: str):
    """
    Stream alert to connected clients
    
    Args:
        location_id: Location ID
        alert_type: Type of alert
        severity: Alert severity
        alert_message: Alert message
    """
    message = {
        'type': 'alert',
        'location_id': location_id,
        'data': {
            'alert_type': alert_type,
            'severity': severity,
            'message': alert_message,
            'timestamp': datetime.utcnow().isoformat()
        }
    }
    
    await manager.broadcast_to_location(message, location_id)
    await manager.broadcast_global(message)


async def periodic_heartbeat():
    """
    Send periodic heartbeat to all connected clients
    Helps detect disconnected clients
    """
    while True:
        await asyncio.sleep(30)  # Every 30 seconds
        
        message = {
            'type': 'heartbeat',
            'timestamp': datetime.utcnow().isoformat(),
            'connections': manager.get_connection_count()
        }
        
        await manager.broadcast_all(message)


# Export the connection manager
__all__ = ['manager', 'ConnectionManager', 'handle_websocket_messages',
           'stream_water_level_update', 'stream_forecast_update', 
           'stream_alert', 'periodic_heartbeat']
