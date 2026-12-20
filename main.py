from services.optimizer import find_best_schedule,   evaluate_matrix
from visualizer.visualizer import plot_penalty_history
from services.constants import DEFAULT_SHIFTS, DAYS
from data.sample_employees import TEST_EMPLOYEES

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
    "manager": "Manager"
    }


def print_schedule_plain(schedule: dict[str, list[str]]) -> None:
    header = f"{'Employee':<20} | " + (" | ".join(f"{d:^8}" for d in DAYS) + f" | {'hours':<5}")
    print(header)
    print("-" * len(header))

    for name, shifts in schedule.items():
        cells = [SHORT_NAMES.get(s, s) for s in shifts]
        cells += ["-"] * (7 - len(cells))
        total_hours = sum(
        DEFAULT_SHIFTS[shift].shift_hours
        for shift in shifts
        if shift != "OFF"
        )
        row = f"{name:20} | " + (" | ".join(f"{c:^8}" for c in cells[:7]) + f"| {total_hours:>3}h")
        print(row)
    print("-"*len(header))

def main():
    best_matrix, best_energy, history = find_best_schedule(TEST_EMPLOYEES,runs= 5,K=40_000,base_seed=42,)
    reasons: list[str] = []
    matrix_as_list = [best_matrix[emp.name] for emp in TEST_EMPLOYEES]
    evaluate_matrix(matrix_as_list, TEST_EMPLOYEES, reasons=reasons)
    print_schedule_plain(best_matrix)
    plot_penalty_history(history)
    for msg in reasons:
        print(f"  - {msg}")
if __name__ == "__main__":
    main()