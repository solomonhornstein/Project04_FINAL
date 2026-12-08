"""Game-wide constants. Tweak numbers here instead of hunting through the code."""

TITLE = "GTA7"
SCREEN_W, SCREEN_H = 960, 640
FPS = 60

# ---- city layout (in tiles) ----
TILE = 32
BLOCK = 8          # 2 tiles of road + 6 tiles of city block
BLOCKS = 7         # blocks per side
WATER = 2          # water border around the island
SEED = 42          # change for a different city
CLOSED_ROAD_CHANCE = 0.14   # chance an inner road segment is built over (dead ends)
PARK_CHANCE = 0.15

# tile types
ROAD, SIDEWALK, BUILDING, PARK, WATER_T = range(5)
SOLID = {BUILDING, WATER_T}

# ---- cars ----
CAR_TYPES = {
    #           top speed px/s, acceleration, turn rate rad/s, body color, length, width
    "sedan":  dict(max_speed=330, accel=260, turn=2.8, color=(70, 110, 200), length=34, width=18),
    "sports": dict(max_speed=440, accel=370, turn=3.2, color=(215, 55, 50), length=32, width=17),
    "van":    dict(max_speed=260, accel=190, turn=2.3, color=(230, 230, 220), length=40, width=20),
    "taxi":   dict(max_speed=320, accel=250, turn=2.8, color=(245, 200, 40), length=34, width=18),
    "police": dict(max_speed=355, accel=300, turn=3.0, color=(28, 28, 36), length=35, width=18),
    "beater": dict(max_speed=240, accel=190, turn=2.6, color=(128, 108, 88), length=32, width=17),
}

# ---- chop shops: sell stolen cars ----
CHOP_SHOPS = 2
CAR_PRICES = {"sports": 1000, "van": 450, "taxi": 350, "sedan": 250}   # beaters are worthless
SELL_RANGE = 40          # pixels from the shop door
BRAKE = 560
DRAG = 150
REVERSE_FACTOR = 0.4
PARKED_CARS = 34
PARK_OFFSET = 24          # parked cars sit this far toward the curb, leaving the lane clear
TRAFFIC_CARS = 16         # civilian cars driving around

# ---- police and wanted level ----
WANTED_MAX = 5
COPS_AT_LEVEL = [2, 2, 3, 4, 6, 8]   # cops on the map at each wanted level (0 = patrols)
WANTED_DECAY = 7.0       # seconds unseen before the wanted level drops one step
COP_SIGHT = 330          # pixels
REPATH_TIME = 0.6        # how often a chasing cop reruns A*
BUST_RANGE = 44
BUST_SPEED = 55          # you get busted if a cop is on you while you are this slow
BUST_TIME = 1.3

# ---- missions ----
PAYPHONES = 5
START_CASH = 200

# ---- colors ----
ASPHALT = (54, 56, 62)
LANE = (210, 200, 120)
CURB = (150, 150, 145)
SIDEWALK_C = (128, 126, 120)
GRASS = (62, 120, 60)
TREE = (36, 88, 44)
WATER_C = (34, 78, 130)
TEXT = (245, 245, 240)
TEXT_DIM = (160, 160, 170)
CASH = (110, 230, 120)
ACCENT = (255, 205, 60)
SIREN_RED = (255, 60, 60)
SIREN_BLUE = (70, 140, 255)
