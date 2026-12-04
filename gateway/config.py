MIN_PASSWORD = 10
MAX_PASSWORD = 256
USERNAME_PATTERN = r"[A-Za-z0-9_]{3,20}"

RESERVED_NAMES = {
    "admin", "root", "moderator",
    "administrator", "system", "support", "arcade"
}

COMMON_PASSWORDS = {
    "password123",
    "password1234",
    "1234567890",
    "qwertyuiop",
    "admin12345",
    "abcdefghij",
    "iloveyou123"
}

RESET_MINUTES = 30
ACCESS_MINUTES = 15
REFRESH_DAYS = 7
JWT_ALGORITHM = "HS256"

LIMITS = {
    "login": (5, 900),
    "register": (10, 3600),
    "forgot": (3, 3600),
    "action": (30, 60),
    "poll": (120, 60),
    "new_game": (10, 3600),
    "leaderboard": (30, 60)
}

DAILY_MODEL_ACTIONS = 300

GAME_URLS = {
    "mystery": "http://127.0.0.1:8101",
    "kitchen": "http://127.0.0.1:8102",
    "quiz": "http://127.0.0.1:8103"
}
