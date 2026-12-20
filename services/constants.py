from services.models import ShiftName, ShiftConfig
import math

REQUIRED_STAFF: dict[ShiftName, int] = {
    ShiftName.BREAKFAST: 3,
    ShiftName.ROOM_SERVICE_DAY: 1,
    ShiftName.ROOM_SERVICE_NIGHT: 1,
    ShiftName.CLUB_LOUNGE: 1,
    ShiftName.MINI_BAR: 1,

    ShiftName.BREAKFAST_SUPERVISOR: 2,
    ShiftName.MIDDLE_SUPERVISOR: 1,
    ShiftName.EVENING_SUPERVISOR: 1,

    ShiftName.MANAGER: 1,
}
OPTIONAL_SHIFTS: set[ShiftName] = {
    ShiftName.MINI_BAR,
    ShiftName.MIDDLE_SUPERVISOR,
    }
DEFAULT_SHIFTS: dict[ShiftName, ShiftConfig] = {
    ShiftName.ROOM_SERVICE_DAY: ShiftConfig(ShiftName.ROOM_SERVICE_DAY, 11, 0.17, "waiter"),
    ShiftName.ROOM_SERVICE_NIGHT: ShiftConfig(ShiftName.ROOM_SERVICE_NIGHT, 11, 0.17, "waiter"),
    ShiftName.BREAKFAST: ShiftConfig(ShiftName.BREAKFAST, 8, 0.1, "waiter"),
    ShiftName.MINI_BAR: ShiftConfig(ShiftName.MINI_BAR, 8, 0.1, "waiter"),
    ShiftName.CLUB_LOUNGE: ShiftConfig(ShiftName.CLUB_LOUNGE, 9, 0.1, "waiter"),
    ShiftName.BREAKFAST_SUPERVISOR: ShiftConfig(ShiftName.BREAKFAST_SUPERVISOR, 8, 0.1, "supervisor"),
    ShiftName.MIDDLE_SUPERVISOR: ShiftConfig(ShiftName.MIDDLE_SUPERVISOR, 8, 0.1, "supervisor"),
    ShiftName.EVENING_SUPERVISOR: ShiftConfig(ShiftName.EVENING_SUPERVISOR, 8, 0.1, "supervisor"),
    ShiftName.MANAGER: ShiftConfig(ShiftName.MANAGER, 8, 0.1, "manager"),
}

GUESTS_PER_WAITER = 25

BREAKFAST_FORECAST = [68, 76, 90, 88, 68, 60, 50]
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
MIN_BREAKFAST_STAFF = 2

BREAKFAST_WAITERS_BY_DAY = [
    max(3, math.ceil(guests / GUESTS_PER_WAITER))
    for guests in BREAKFAST_FORECAST
]