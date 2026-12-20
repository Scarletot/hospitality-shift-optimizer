from services.models import Employee, ShiftName
from services.constants import DEFAULT_SHIFTS, REQUIRED_STAFF, OPTIONAL_SHIFTS, BREAKFAST_WAITERS_BY_DAY, MIN_BREAKFAST_STAFF, DAYS
from collections import Counter


def evaluate_day(schedule: list[list], day: int, reasons: list[str] | None = None,) -> tuple[float, int]:
    counts = Counter(row[day] for row in schedule)
    hard_violations = 0
    penalty = 0.0
    for shift, target in REQUIRED_STAFF.items():
        if shift == ShiftName.BREAKFAST:
            target = BREAKFAST_WAITERS_BY_DAY[day]
        elif shift == ShiftName.MANAGER and day >= 5:
            target = 0 
        actual = counts[shift]

        if actual < target:
            deficit = target - actual

            if shift in OPTIONAL_SHIFTS:
                penalty += deficit * 150.0

            elif shift == ShiftName.BREAKFAST:
                if actual < MIN_BREAKFAST_STAFF:
                    critical = MIN_BREAKFAST_STAFF - actual
                    hard_violations += critical
                    penalty += critical * 1200.0
                penalty += 120.0 * deficit + 60.0 * (deficit ** 2)
                if reasons is not None:
                    reasons.append(
                        f"{DAYS[day]}: Brk {actual}/{target} (need {deficit} outsource)"
                    )

            else:
                hard_violations += deficit
                penalty += deficit * 1200.0
                if reasons is not None:
                    short = DEFAULT_SHIFTS[shift]
                    reasons.append(f"{DAYS[day]}: missing {deficit} staff for {short}")

        elif actual > target:
            surplus = actual - target
            hard_violations += surplus
            penalty += surplus * 800.0
            if reasons is not None:
                short = DEFAULT_SHIFTS[shift]
                reasons.append(f"{DAYS[day]}: {surplus} extra staff for {short}")

    return penalty, hard_violations 


def evaluate_employee(row: list, employee: Employee, reasons: list[str] | None = None) -> tuple[float, int]:
    hard_violations = 0
    penalty = 0.0
    fatigue = employee.worker_fatigue
    worked_days = 0

    night_count = 0
    rs_day_count = 0
    night_streak = 0
    off_after_night = 0
    needs_night_recovery = False

    for day, shift in enumerate(row):
        if shift == "OFF":
            fatigue = max(0.0, fatigue - 0.25)
            prev_is_off = day > 0 and row[day - 1] == "OFF"
            next_is_off = day < len(row) - 1 and row[day + 1] == "OFF"
            if not prev_is_off and not next_is_off:
                penalty += 15.0
            night_streak = 0
            if needs_night_recovery:
                off_after_night += 1
                if off_after_night >= 3:
                    needs_night_recovery = False
            continue

        if needs_night_recovery and off_after_night > 0:
            penalty += 150.0 * (3 - off_after_night)
            needs_night_recovery = False
            off_after_night = 0

        if shift == ShiftName.ROOM_SERVICE_NIGHT:
            night_count += 1
            night_streak += 1
            needs_night_recovery = True
            off_after_night = 0
            if night_streak > 3:
                penalty += 300.0
        else:
            if shift == ShiftName.ROOM_SERVICE_DAY:
                rs_day_count += 1
            night_streak = 0
            needs_night_recovery = False
            off_after_night = 0

        worked_days += 1
        fatigue += DEFAULT_SHIFTS[shift].fatigue
        if fatigue > 0.5:
            penalty += 40.0 * (fatigue - 0.5)

        # 2. Preferences (positive values reduce energy, negative values increase it)
        pref = employee.employee_preferences.get(shift, 0.0)
        penalty -= 15.0 * pref
        penalty -= 12.0 * employee.specialization_weight

        # 3. Consecutive workday transition checks
        if day > 0 and row[day - 1] != "OFF":
            prev_shift = row[day - 1]

            # Critical: no morning or day shift immediately after a night shift
            if prev_shift == ShiftName.ROOM_SERVICE_NIGHT and shift != ShiftName.ROOM_SERVICE_NIGHT:
                hard_violations += 1
                penalty += 1000.0
                if reasons is not None:
                    reasons.append(f"{employee.name}: day shift immediately after a night shift ({DAYS[day]})")
            # Comfort: minimal penalty for switching outlets on consecutive days
            if prev_shift != shift:
                penalty += 1.0

    # 4. Weekly workload balance
    is_long_shift = night_count > 0 or rs_day_count >= 2
    if employee.employee_position == "full_time":
        min_off = 3 if is_long_shift else 2
    else:
        min_off = 4

    requested_off = sum(1 for day in employee.requested_days if day == "OFF")
    available_days = len(row) - requested_off
    max_work = min(len(row) - min_off, available_days)
    min_work = min(3 if employee.employee_position == "full_time" else 1, available_days)

    day_count = worked_days - night_count
    if night_count > 0:
        penalty += 250.0 * day_count

    if worked_days > max_work:
        extra = worked_days - max_work
        hard_violations += extra
        penalty += extra * 700.0
        if reasons is not None:
            reasons.append(f"{employee.name}: overworked ({worked_days}/{max_work} days)")
    elif worked_days < min_work:
        shortage = min_work - worked_days
        hard_violations += shortage
        penalty += shortage * 600.0
        if reasons is not None:
            reasons.append(f"{employee.name}: underworked ({worked_days}/{min_work} days)")
    elif worked_days < max_work:
        penalty += 40.0 * (max_work - worked_days) ** 2

    return penalty, hard_violations



def evaluate_matrix(matrix: list[list], employees: list[Employee],  reasons: list[str] | None = None,) -> float:
    all_penalty = 0.0
    all_hard_violation = 0

    for day in range(7):
        all_penalty_num, all_hard_violation_num = evaluate_day(matrix, day, reasons)
        all_penalty += all_penalty_num
        all_hard_violation += all_hard_violation_num

    for row, emp in zip(matrix, employees):
        all_penalty_num, all_hard_violation_num = evaluate_employee(row, emp,  reasons)
        all_penalty += all_penalty_num
        all_hard_violation += all_hard_violation_num

    return round(all_penalty, 3), all_hard_violation