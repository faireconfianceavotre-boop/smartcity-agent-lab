
"""
Smart City Waste Management
Central configuration file.

All initial numerical values are provisional
simulation assumptions, not official Safi data.
"""

# =====================================
# 1. PROJECT INFORMATION
# =====================================

PROJECT_NAME = "Smart City Waste Management"
CITY_NAME = "Safi"
RANDOM_SEED = 42

# =====================================
# 2. CITY CONFIGURATION
# =====================================

NUM_ZONES = 5
ZONE_NAMES = [f"Zone_{i+1}" for i in range(NUM_ZONES)]

DEPOT_NAME = "Central_Depot"

# =====================================
# 3. CONTAINER CONFIGURATION
# =====================================

CONTAINERS_PER_ZONE = 8
TOTAL_CONTAINERS = NUM_ZONES * CONTAINERS_PER_ZONE

CONTAINER_CAPACITY = 100
INITIAL_FILL_LEVEL = 30

# =====================================
# 4. TRUCK CONFIGURATION
# =====================================

NUM_TRUCKS = 10
TRUCK_CAPACITY = 1000

# =====================================
# 5. SIMULATION CONFIGURATION
# =====================================

MAX_SIMULATION_STEPS = 100
TIME_STEP = 1

FILLING_RATE_MIN = 2
FILLING_RATE_MAX = 8

OVERFLOW_THRESHOLD = 100

# =====================================
# 6. DATA TRACEABILITY
# =====================================

DATA_STATUS = "simulated"

# =====================================
# 7. REPRODUCIBILITY
# =====================================

RANDOM_SEED = 42
