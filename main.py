from services.optimizer import res


SHORT_NAMES = {
    "OFF": "OFF",
    "room_service_day": "RS Day",
    "room_service_night": "RS Night",
    "mini_bar": "Minibar",
    "club_lounge": "CL",
    "breakfast": "Brk",
    "breakfast_supervisor": "Brk Sup",
    "evening_supervisor": "Eve Sup",
    "middle_supervisor": "Mid Sup",
    "manager": "Manger"
    }


def print_schedule_plain(schedule: dict[str, list[str]]) -> None:
    days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    header = f"{'Employee':<20} | " + " | ".join(f"{d:^8}" for d in days)
    print(header)
    print("-" * len(header))

    for name, shifts in schedule.items():
        cells = [SHORT_NAMES.get(s, s) for s in shifts]
        cells += ["-"] * (7 - len(cells))
        row = f"{name:22} | " + " | ".join(f"{c:^8}" for c in cells[:7])
        print(row)


def main():
    print_schedule_plain(res[0])
if __name__ == "__main__":
    main()