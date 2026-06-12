"""
Database Configuration and Session Management
Handles async database connections and initialization
"""

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
import os
from dotenv import load_dotenv
from models import Base

# Load environment variables
load_dotenv()

# Database URL from environment
# SQLite for development, can be switched to PostgreSQL in production via env var
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./groundwater.db")

# Create async engine
engine = create_async_engine(
    DATABASE_URL,
    echo=True,  # Set to False to disable SQL query logging
    connect_args={"check_same_thread": False} if "sqlite" in DATABASE_URL else {}
)

# Create async session factory
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False
)


async def get_db():
    """
    Dependency function for FastAPI to get database session
    Usage: db: AsyncSession = Depends(get_db)
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def init_db():
    """
    Initialize database tables
    Creates all tables defined in models.py
    """
    async with engine.begin() as conn:
        # Drop all tables (use with caution in production)
        # await conn.run_sync(Base.metadata.drop_all)
        
        # Create all tables
        await conn.run_sync(Base.metadata.create_all)
    
    print("✅ Database tables created successfully!")


async def seed_sample_data():
    """
    🎮 DEMO MODE: Seed complete pre-generated data for instant dashboard loading
    
    Features:
    - 4 locations with distinct behavior patterns
    - 30 historical water level records per location
    - 30 pre-calculated forecast records per location
    - Active alerts for critical locations
    - Pre-computed trends and classifications
    - NO ML computation required
    
    Total records: 4 locations × (30 history + 30 forecasts) + alerts = 240+ records
    """
    from models import Location, WaterLevel, Forecast, Alert
    from datetime import datetime, timedelta
    from sqlalchemy import select, delete
    import random
    
    async with AsyncSessionLocal() as session:
        try:
            print("🎮 DEMO MODE: Initializing complete pre-generated dataset...")
            
            # ============= CLEAR EXISTING DATA (DEMO MODE) =============
            # For clean demo, remove existing data
            water_check = await session.execute(select(WaterLevel).limit(1))
            has_data = water_check.scalars().first() is not None
            
            if has_data:
                print("🔄 Clearing existing demo data for fresh start...")
                await session.execute(delete(Alert))
                await session.execute(delete(Forecast))
                await session.execute(delete(WaterLevel))
                await session.commit()
                print("✅ Existing data cleared")
            
            # ============= STEP 1: SEED LOCATIONS =============
            result = await session.execute(select(Location))
            existing_locations = result.scalars().all()
            
            if not existing_locations:
                sample_locations = [
                    # Andhra Pradesh
                    Location(name="Visakhapatnam Port", state="Andhra Pradesh", district="Visakhapatnam", latitude=17.6868, longitude=83.2185, description="Coastal port region"),
                    Location(name="Vijayawada Central", state="Andhra Pradesh", district="NTR", latitude=16.5062, longitude=80.6480, description="Urban delta region"),
                    # Arunachal Pradesh
                    Location(name="Itanagar Hills", state="Arunachal Pradesh", district="Papum Pare", latitude=27.0844, longitude=93.6053, description="High altitude monitoring"),
                    # Assam
                    Location(name="Guwahati Riverside", state="Assam", district="Kamrup Metropolitan", latitude=26.1158, longitude=91.7086, description="Brahmaputra basin"),
                    Location(name="Silchar Valley", state="Assam", district="Cachar", latitude=24.8333, longitude=92.7789, description="Barak valley region"),
                    # Bihar
                    Location(name="Patna Ganges Basin", state="Bihar", district="Patna", latitude=25.5941, longitude=85.1376, description="Gangetic plain"),
                    Location(name="Gaya Historic", state="Bihar", district="Gaya", latitude=24.7955, longitude=85.0002, description="Southern plain"),
                    # Chhattisgarh
                    Location(name="Raipur Central", state="Chhattisgarh", district="Raipur", latitude=21.2514, longitude=81.6296, description="Central plains"),
                    Location(name="Bilai Industrial", state="Chhattisgarh", district="Durg", latitude=21.2121, longitude=81.3831, description="Industrial sector"),
                    # Goa
                    Location(name="Panaji Coastal", state="Goa", district="North Goa", latitude=15.4909, longitude=73.8278, description="West coastal zone"),
                    # Gujarat
                    Location(name="Ahmedabad Central", state="Gujarat", district="Ahmedabad", latitude=23.0225, longitude=72.5714, description="Central urban monitoring"),
                    Location(name="Surat Coastal", state="Gujarat", district="Surat", latitude=21.1702, longitude=72.8311, description="Coastal industrial zone"),
                    Location(name="Rajkot Saurashtra", state="Gujarat", district="Rajkot", latitude=22.3039, longitude=70.8022, description="Dry region monitoring"),
                    # Haryana
                    Location(name="Gurugram Metro", state="Haryana", district="Gurugram", latitude=28.4595, longitude=77.0266, description="NCR commercial sector"),
                    Location(name="Faridabad Industrial", state="Haryana", district="Faridabad", latitude=28.4089, longitude=77.3178, description="NCR industrial zone"),
                    # Himachal Pradesh
                    Location(name="Shimla Ridge", state="Himachal Pradesh", district="Shimla", latitude=31.1048, longitude=77.1734, description="Mountainous region"),
                    # Jharkhand
                    Location(name="Ranchi Plateau", state="Jharkhand", district="Ranchi", latitude=23.3441, longitude=85.3096, description="Chota Nagpur plateau"),
                    Location(name="Jamshedpur Factory", state="Jharkhand", district="East Singhbhum", latitude=22.8046, longitude=86.2029, description="Heavy industrial zone"),
                    # Karnataka
                    Location(name="Bangalore IT Corridor", state="Karnataka", district="Bangalore Urban", latitude=12.9716, longitude=77.5946, description="Urban tech zone"),
                    Location(name="Mysuru Heritage", state="Karnataka", district="Mysuru", latitude=12.2958, longitude=76.6394, description="Heritage area"),
                    Location(name="Hubballi Commercial", state="Karnataka", district="Dharwad", latitude=15.3647, longitude=75.1240, description="Commercial hub"),
                    # Kerala
                    Location(name="Thiruvananthapuram South", state="Kerala", district="Thiruvananthapuram", latitude=8.5241, longitude=76.9366, description="Southern coastal"),
                    Location(name="Kochi Port", state="Kerala", district="Ernakulam", latitude=9.9312, longitude=76.2673, description="Backwaters region"),
                    # Madhya Pradesh
                    Location(name="Bhopal Lakes", state="Madhya Pradesh", district="Bhopal", latitude=23.2599, longitude=77.4126, description="Central lake region"),
                    Location(name="Indore Commercial", state="Madhya Pradesh", district="Indore", latitude=22.7196, longitude=75.8577, description="Malwa plateau"),
                    # Maharashtra
                    Location(name="Mumbai Metro", state="Maharashtra", district="Mumbai", latitude=19.0760, longitude=72.8777, description="Coastal metro region"),
                    Location(name="Pune East", state="Maharashtra", district="Pune", latitude=18.5204, longitude=73.8567, description="Deccan plateau"),
                    Location(name="Nagpur Central", state="Maharashtra", district="Nagpur", latitude=21.1458, longitude=79.0882, description="Central plain zone"),
                    # Manipur
                    Location(name="Imphal Valley", state="Manipur", district="Imphal West", latitude=24.8170, longitude=93.9368, description="Eastern valley region"),
                    # Meghalaya
                    Location(name="Shillong Peaks", state="Meghalaya", district="East Khasi Hills", latitude=25.5788, longitude=91.8933, description="High rainfall region"),
                    # Mizoram
                    Location(name="Aizawl Hills", state="Mizoram", district="Aizawl", latitude=23.7271, longitude=92.7176, description="Lushai hills"),
                    # Nagaland
                    Location(name="Kohima Ridge", state="Nagaland", district="Kohima", latitude=25.6751, longitude=94.1086, description="Naga hills"),
                    # Odisha
                    Location(name="Bhubaneswar Temple", state="Odisha", district="Khordha", latitude=20.2961, longitude=85.8245, description="Eastern coastal plains"),
                    Location(name="Cuttack Delta", state="Odisha", district="Cuttack", latitude=20.4625, longitude=85.8830, description="Mahanadi river delta"),
                    # Punjab
                    Location(name="Ludhiana Industrial", state="Punjab", district="Ludhiana", latitude=30.9010, longitude=75.8573, description="Malwa region"),
                    Location(name="Amritsar Border", state="Punjab", district="Amritsar", latitude=31.6340, longitude=74.8723, description="Majha region"),
                    # Rajasthan
                    Location(name="Jaipur Pink City", state="Rajasthan", district="Jaipur", latitude=26.9124, longitude=75.7873, description="Eastern arid zone"),
                    Location(name="Jodhpur Desert", state="Rajasthan", district="Jodhpur", latitude=26.2389, longitude=73.0243, description="Thar desert edge"),
                    Location(name="Udaipur Lakes", state="Rajasthan", district="Udaipur", latitude=24.5854, longitude=73.7125, description="Aravalli range"),
                    # Sikkim
                    Location(name="Gangtok Heights", state="Sikkim", district="East Sikkim", latitude=27.3389, longitude=88.6065, description="Himalayan region"),
                    # Tamil Nadu
                    Location(name="Chennai Coastal", state="Tamil Nadu", district="Chennai", latitude=13.0827, longitude=80.2707, description="Coromandel coast"),
                    Location(name="Coimbatore West", state="Tamil Nadu", district="Coimbatore", latitude=11.0168, longitude=76.9558, description="Western ghats shadow"),
                    Location(name="Madurai Temple", state="Tamil Nadu", district="Madurai", latitude=9.9252, longitude=78.1198, description="Southern plains"),
                    # Telangana
                    Location(name="Hyderabad Cyber", state="Telangana", district="Hyderabad", latitude=17.3850, longitude=78.4867, description="Deccan plateau"),
                    Location(name="Warangal Historic", state="Telangana", district="Warangal", latitude=17.9818, longitude=79.5255, description="Northern Telangana"),
                    # Tripura
                    Location(name="Agartala Border", state="Tripura", district="West Tripura", latitude=23.8315, longitude=91.2868, description="Western plains"),
                    # Uttar Pradesh
                    Location(name="Lucknow Central", state="Uttar Pradesh", district="Lucknow", latitude=26.8467, longitude=80.9462, description="Awadh region"),
                    Location(name="Kanpur Industrial", state="Uttar Pradesh", district="Kanpur", latitude=26.4499, longitude=80.3319, description="Ganga basin factory zone"),
                    Location(name="Varanasi Ghats", state="Uttar Pradesh", district="Varanasi", latitude=25.3176, longitude=82.9739, description="Eastern UP basin"),
                    Location(name="Noida NCR", state="Uttar Pradesh", district="Gautam Buddha Nagar", latitude=28.5355, longitude=77.3910, description="NCR region"),
                    # Uttarakhand
                    Location(name="Dehradun Valley", state="Uttarakhand", district="Dehradun", latitude=30.3165, longitude=78.0322, description="Doon valley"),
                    # West Bengal
                    Location(name="Kolkata Metro", state="West Bengal", district="Kolkata", latitude=22.5726, longitude=88.3639, description="Hooghly river delta"),
                    Location(name="Siliguri Gateway", state="West Bengal", district="Darjeeling", latitude=26.7271, longitude=88.3953, description="Terai region"),
                    
                    # Union Territories
                    Location(name="Andaman Port Blair", state="Andaman and Nicobar", district="South Andaman", latitude=11.6234, longitude=92.7265, description="Island territory"),
                    Location(name="Chandigarh Capitol", state="Chandigarh", district="Chandigarh", latitude=30.7333, longitude=76.7794, description="Planned city"),
                    Location(name="Dadra Silvassa", state="Dadra & Nagar Haveli", district="Dadra and Nagar Haveli", latitude=20.2785, longitude=73.0083, description="Western territory"),
                    Location(name="Daman Coastal", state="Daman & Diu", district="Daman", latitude=20.3974, longitude=72.8328, description="Coastal enclave"),
                    Location(name="New Delhi Parliament", state="Delhi", district="New Delhi", latitude=28.6139, longitude=77.2090, description="National Capital"),
                    Location(name="Lakshadweep Kavaratti", state="Lakshadweep", district="Lakshadweep", latitude=10.5667, longitude=72.6417, description="Coral islands"),
                    Location(name="Puducherry French Town", state="Puducherry", district="Puducherry", latitude=11.9416, longitude=79.8083, description="Coromandel coast UT"),
                    Location(name="Srinagar Dal Lake", state="Jammu & Kashmir", district="Srinagar", latitude=34.0837, longitude=74.7973, description="Kashmir valley"),
                    Location(name="Jammu Winter Capital", state="Jammu & Kashmir", district="Jammu", latitude=32.7266, longitude=74.8570, description="Tawi valley"),
                    Location(name="Leh Ladakh", state="Ladakh", district="Leh", latitude=34.1526, longitude=77.5771, description="Cold desert altitude"),
                ]
                
                session.add_all(sample_locations)
                await session.commit()
                
                for loc in sample_locations:
                    await session.refresh(loc)
                
                existing_locations = sample_locations
                print(f"✅ Seeded {len(sample_locations)} locations")
            else:
                print(f"✅ Using {len(existing_locations)} existing locations")
            
            # ============= STEP 2: DEFINE LOCATION PATTERNS WITH PRE-CALCULATED TRENDS =============
            location_patterns = [
                {
                    "trend_name": "Rising",
                    "base_level": 18.0,
                    "daily_change": -0.05,  # Negative = improving (reducing depth)
                    "classification": "Safe",
                    "forecast_trend": -0.04  # Continue improving in forecast
                },
                {
                    "trend_name": "Stable",
                    "base_level": 12.0,
                    "daily_change": 0.0,  # Flat
                    "classification": "Safe",
                    "forecast_trend": 0.0  # Stay flat
                },
                {
                    "trend_name": "Declining",
                    "base_level": 10.0,
                    "daily_change": 0.08,  # Positive = worsening (increasing depth)
                    "classification": "Semi-Critical",
                    "forecast_trend": 0.06  # Continue declining
                },
                {
                    "trend_name": "Over-Exploited",
                    "base_level": 15.0,
                    "daily_change": 0.12,  # Rapidly worsening
                    "classification": "Over-Exploited",
                    "forecast_trend": 0.10  # Continue rapid decline
                }
            ]
            
            water_level_records = []
            forecast_records = []
            alert_records = []
            
            days_historical = 30
            days_forecast = 30
            base_time = datetime.utcnow()
            
            # ============= STEP 3: GENERATE DATA FOR EACH LOCATION =============
            for idx, location in enumerate(existing_locations):
                pattern = location_patterns[idx % len(location_patterns)]
                
                print(f"   📍 Location {idx + 1}: {location.name}")
                print(f"      Trend: {pattern['trend_name']}, Classification: {pattern['classification']}")
                
                # ===== A. HISTORICAL WATER LEVELS (30 days) =====
                for day in range(days_historical):
                    timestamp = base_time - timedelta(days=days_historical - day - 1)
                    level = pattern["base_level"] + (day * pattern["daily_change"]) + random.uniform(-0.3, 0.3)
                    level = max(10.0, min(25.0, level))
                    
                    # Add anomalies for over-exploited location
                    is_anomaly = False
                    if pattern["trend_name"] == "Over-Exploited" and day in [8, 16, 24]:
                        level += random.uniform(-3.0, 4.0)
                        is_anomaly = True
                        level = max(10.0, min(25.0, level))
                    
                    water_level_records.append(WaterLevel(
                        location_id=location.id,
                        water_level=round(level, 2),
                        timestamp=timestamp,
                        is_anomaly=is_anomaly
                    ))
                
                # ===== B. SYNTHETIC FORECAST DATA (30 days future) =====
                # Calculate starting point for forecast (end of historical period)
                last_historical_level = pattern["base_level"] + (days_historical * pattern["daily_change"])
                last_historical_level = max(10.0, min(25.0, last_historical_level))
                
                for day in range(1, days_forecast + 1):
                    forecast_date = base_time + timedelta(days=day)
                    
                    # Apply forecast trend (synthetic, no ML)
                    predicted_level = last_historical_level + (day * pattern["forecast_trend"]) + random.uniform(-0.2, 0.2)
                    predicted_level = max(10.0, min(25.0, predicted_level))
                    
                    # Confidence bounds (±8% of value)
                    lower_bound = predicted_level * 0.92
                    upper_bound = predicted_level * 1.08
                    
                    forecast_records.append(Forecast(
                        location_id=location.id,
                        forecast_date=forecast_date,
                        predicted_level=round(predicted_level, 2),
                        confidence_lower=round(lower_bound, 2),
                        confidence_upper=round(upper_bound, 2),
                        model_used="DEMO",
                        created_at=base_time
                    ))
            
            # ============= STEP 4: GENERATE ALERTS FOR CRITICAL LOCATIONS =============
            # Determine indices safely based on available locations
            declining_idx = min(2, len(existing_locations) - 1)
            critical_idx = min(3, len(existing_locations) - 1)
            
            # Alerts for Declining location
            if len(existing_locations) > declining_idx:
                alert_records.append(Alert(
                    location_id=existing_locations[declining_idx].id,
                    alert_type="DEPLETION",
                    severity="WARNING",
                    message=f"Groundwater depletion detected at {existing_locations[declining_idx].name}. Water level declining at 0.08m/day.",
                    timestamp=base_time - timedelta(hours=2),
                    is_resolved=0
                ))
                
                alert_records.append(Alert(
                    location_id=existing_locations[declining_idx].id,
                    alert_type="LOW_LEVEL",
                    severity="WARNING",
                    message=f"Water level approaching critical threshold at {existing_locations[declining_idx].name} (12.4m depth).",
                    timestamp=base_time - timedelta(hours=1),
                    is_resolved=0
                ))
            
            # Alerts for Over-Exploited location
            if len(existing_locations) > critical_idx and critical_idx != declining_idx:
                alert_records.append(Alert(
                    location_id=existing_locations[critical_idx].id,
                    alert_type="ANOMALY",
                    severity="CRITICAL",
                    message=f"Severe groundwater anomaly detected at {existing_locations[critical_idx].name}. Spike of 4.2m detected.",
                    timestamp=base_time - timedelta(minutes=45),
                    is_resolved=0
                ))
                
                alert_records.append(Alert(
                    location_id=existing_locations[critical_idx].id,
                    alert_type="SUDDEN_DROP",
                    severity="CRITICAL",
                    message=f"Rapid water level decline at {existing_locations[critical_idx].name}. Rate: 0.12m/day. Immediate investigation required.",
                    timestamp=base_time - timedelta(hours=4),
                    is_resolved=0
                ))
                
                alert_records.append(Alert(
                    location_id=existing_locations[critical_idx].id,
                    alert_type="OVER_EXPLOITATION",
                    severity="CRITICAL",
                    message=f"{existing_locations[critical_idx].name} classified as OVER-EXPLOITED. Urgent intervention needed.",
                    timestamp=base_time - timedelta(hours=6),
                    is_resolved=0
                ))
            
            # ============= STEP 5: BULK INSERT ALL DEMO DATA =============
            print(f"\n💾 Inserting demo data into database...")
            print(f"   💧 Water levels: {len(water_level_records)} records")
            session.add_all(water_level_records)
            
            print(f"   📊 Forecasts: {len(forecast_records)} records")
            session.add_all(forecast_records)
            
            print(f"   🚨 Alerts: {len(alert_records)} records")
            session.add_all(alert_records)
            
            await session.commit()
            
            # ============= STEP 6: VERIFICATION =============
            verify_water = await session.execute(select(WaterLevel).limit(1))
            verify_forecast = await session.execute(select(Forecast).limit(1))
            verify_alert = await session.execute(select(Alert).limit(1))
            
            has_water = verify_water.scalars().first() is not None
            has_forecast = verify_forecast.scalars().first() is not None
            has_alert = verify_alert.scalars().first() is not None
            
            print(f"\n" + "="*60)
            print(f"✅ Demo data fully initialized for all locations")
            print(f"="*60)
            print(f"📊 Summary:")
            print(f"   • Locations: {len(existing_locations)}")
            print(f"   • Historical records: {len(water_level_records)}")
            print(f"   • Forecast records: {len(forecast_records)}")
            print(f"   • Active alerts: {len(alert_records)}")
            print(f"\n✓ Verified: Water={has_water}, Forecasts={has_forecast}, Alerts={has_alert}")
            print(f"\n🎮 DEMO MODE ACTIVE - All endpoints return instantly:")
            print(f"   ✓ /history/{{id}} → 30 pre-generated records")
            print(f"   ✓ /forecast/{{id}} → 30 synthetic forecasts (no ML)")
            print(f"   ✓ /trend/{{id}} → Pre-calculated trends")
            print(f"   ✓ /classification/{{id}} → Static classifications")
            print(f"   ✓ /alerts/{{id}} → Sample alerts for critical zones")
            print(f"\n🚀 Dashboard ready for instant loading!")
            print(f"="*60)
            
        except Exception as e:
            await session.rollback()
            print(f"❌ Error seeding demo data: {e}")
            import traceback
            traceback.print_exc()
            raise


# Note: Synchronous initialization removed - use async init_db() instead


if __name__ == "__main__":
    """
    Run this script directly to initialize the database:
    python backend/database.py
    """
    import asyncio
    
    async def main():
        print("🔄 Initializing database...")
        await init_db()
        
        print("🔄 Seeding sample data...")
        await seed_sample_data()
        
        print("✅ Database setup complete!")
    
    asyncio.run(main())
