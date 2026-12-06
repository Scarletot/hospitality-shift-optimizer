from services.models import Employee, ShiftName
from services.constants import DEFAULT_SHIFTS, REQUIRED_STAFF, OPTIONAL_SHIFTS, BREAKFAST_WAITERS_BY_DAY
from collections import Counter


def evaluate_day(schedule: list[list], day: int) -> float:
    counts = Counter(row[day] for row in schedule)
    hard_violations = 0
    penalty = 0.0
    for shift, target in REQUIRED_STAFF.items():
        if shift == ShiftName.BREAKFAST:
            target = BREAKFAST_WAITERS_BY_DAY[day]
        actual = counts[shift]

        if actual < target:
            deficit = target - actual
            if shift in OPTIONAL_SHIFTS:
                penalty += deficit * 150
            else:
                hard_violations += deficit
                penalty += deficit * 1000

        elif actual > target:
            surplus = actual - target
            hard_violations += surplus
            penalty += surplus * 800
    

    return penalty, hard_violations


def evaluate_employee(row: list, employee: Employee):
    hard_violations = 0
    penalty = 0.0
    fatigue = employee.worker_fatigue
    worked_days = 0

    for day, shift in enumerate(row):
        if shift == "OFF":
            fatigue = max(0.0, fatigue - 0.25)
            prev_is_off = day > 0 and row[day - 1] == "OFF"
            next_is_off = day < 7 - 1 and row[day + 1] == "OFF"
            if not prev_is_off and not next_is_off:
                penalty += 15.0
            continue
        worked_days += 1
        fatigue += DEFAULT_SHIFTS[shift].fatigue
        if fatigue > 0.5:
            penalty += 40.0 * (fatigue - 0.5)

        # 2. Preferences (positive values reduce energy, negative values increase it)
        pref = employee.employee_preferences.get(shift, 0.0)
        penalty -= 5.0 * pref
        penalty -= 12.0 * employee.specialization_weight

        # 3. Consecutive workday transition checks
        if day > 0 and row[day - 1] != "OFF":
            prev_shift = row[day - 1]

            # Critical: no morning or day shift immediately after a night shift
            if prev_shift == ShiftName.ROOM_SERVICE_NIGHT and shift != ShiftName.ROOM_SERVICE_NIGHT:
                hard_violations += 1
                penalty += 1000.0

            # Comfort: minimal penalty for switching outlets on consecutive days
            if prev_shift != shift:
                penalty += 1.0

    # 4. Weekly workload balance
    min_off = 2 if employee.employee_position == "full_time" else 4
    available_days = len(row) - sum(employee.requested_days_off)
    max_work = min(len(row) - min_off, available_days)
    min_work = min(3 if employee.employee_position == "full_time" else 1, available_days)

    if worked_days > max_work:
        extra = worked_days - max_work
        hard_violations += extra
        penalty += extra * 700.0
    elif worked_days < min_work:
        shortage = min_work - worked_days
        hard_violations += shortage
        penalty += shortage * 600.0
    elif worked_days < max_work:
        penalty += 40.0 * (max_work - worked_days) ** 2

    return penalty, hard_violations

def evaluate_matrix(matrix: list[list], employees: list[Employee]) -> float:
    all_penalty = 0.0
    all_hard_violation = 0

    for day in range(7):
        all_penalty_num, all_hard_violation_num = evaluate_day(matrix, day)
        all_penalty += all_penalty_num
        all_hard_violation += all_hard_violation_num

    for row, emp in zip(matrix, employees):
        all_penalty_num, all_hard_violation_num = evaluate_employee(row, emp)
        all_penalty += all_penalty_num
        all_hard_violation += all_hard_violation_num

    return round(all_penalty, 3), all_hard_violation