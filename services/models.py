from dataclasses import dataclass, field
from itertools import count
from enum import Enum, IntEnum

class ShiftName(str, Enum):
    ROOM_SERVICE_DAY = "room_service_day"
    ROOM_SERVICE_NIGHT = "room_service_night"
    BREAKFAST = "breakfast"
    MINI_BAR = "mini_bar"
    CLUB_LOUNGE = "club_lounge"
    BREAKFAST_SUPERVISOR = "breakfast_supervisor"
    MIDDLE_SUPERVISOR = "middle_supervisor"
    EVENING_SUPERVISOR = "evening_supervisor"
    MANAGER = "manager"
    def __repr__(self) -> str:
        return repr(self.value)

@dataclass(frozen=True)
class ShiftConfig:
    name: ShiftName
    shift_hours: int
    fatigue: float
    position: str


@dataclass
class Employee:
    name: str
    position: str
    
    employee_position: str = "full_time"
    worker_fatigue: float = 0.0

    requested_days: list[str] = field(default_factory=lambda: ['-'] * 7)
    
    employee_preferences: dict[str, float] = field(
        default_factory=lambda: {
            "breakfast": 0.0,
            "mini_bar": 0.0,
            "club_lounge": 0.0,
            "room_service_day": 0.0,
            "room_service_night": 0.0,
        }
    )
    
    allowed_roles: dict[str, bool] = field(
        default_factory=lambda: {
            "breakfast": True,
            "mini_bar": False,
            "club_lounge": False,
            "room_service_day": False,
            "room_service_night": False,
        }
    )
    
    id: int = field(default_factory=count(1).__next__, init=False)
    available_shifts: dict[str, ShiftConfig] = field(init=False)

    def get_available_shifts(self,shifts_catalog: dict[ShiftName, ShiftConfig]) -> dict[ShiftName, ShiftConfig]:
        filtered = (
            (shift_name, config)
            for shift_name, config in shifts_catalog.items()
            if config.position == self.position and self.allowed_roles.get(shift_name, False)
        )
        return dict(sorted(filtered,key=lambda item: self.employee_preferences.get(item[0], 0.0),reverse=True,)
    )
    
    specialization_weight: float = field(init=False)
    booked_days: list[bool] = field(init=False)

    def __post_init__(self) -> None:
        n_roles = sum(1 for allowed in self.allowed_roles.values() if allowed)
        self.specialization_weight = 1.0 / n_roles if n_roles > 0 else 0.0
        self.booked_days = [day != '-' for day in self.requested_days]

class ApplyLevel(IntEnum):
    BASIC = 1
    STRICT = 2
    CRITICAL = 3
    COMFORT = 4
