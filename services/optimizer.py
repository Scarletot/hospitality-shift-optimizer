from services.models import Employee
from services.constants import DEFAULT_SHIFTS
from services.evaluate import evaluate_matrix
import random, math



def generate_soft_schedule(employee: Employee) -> list:
    available_shifts = employee.get_available_shifts(DEFAULT_SHIFTS)
    personal_schedule = employee.requested_days.copy()
    limit = 2 if employee.employee_position == "full_time" else 4
    fatigue = employee.worker_fatigue
    best_shift = next(
        (
            (name, cfg)
            for name, cfg in available_shifts.items()
            if employee.employee_preferences.get(name, 0.0) >= 0
        ),
        None,
    )

    for num_day in range(7):
        requested = employee.requested_days[num_day]
        if requested == "OFF":
            fatigue = max(0.0, fatigue - 0.25)
            continue
        if requested != "-":
            fatigue += DEFAULT_SHIFTS[requested].fatigue
            continue
        planned_off = personal_schedule.count("OFF")
        use_all_off = planned_off >= limit
        is_rested = fatigue <= 0.5 or use_all_off
        is_day_before_off = (
            num_day > 0
            and personal_schedule[num_day - 1] == "OFF"
            and not use_all_off
        )
        if best_shift and is_rested and not is_day_before_off:
            shift_name, shift_config = best_shift
            personal_schedule[num_day] = shift_name
            fatigue += shift_config.fatigue
        else:
            personal_schedule[num_day] = "OFF"
            fatigue = max(0.0, fatigue - 0.25)

    return personal_schedule



def optimize_schedule(employees: list[Employee], K: int = 40000, seed = None):
    if seed is not None:
        random.seed(seed)
    matrix = [generate_soft_schedule(emp) for emp in employees]
    current_energy = evaluate_matrix(matrix, employees)
    best_energy = current_energy
    best_matrix = [row[:] for row in matrix]
    history_delta = []
    history = []

    valid_options = [
        list(emp.get_available_shifts(DEFAULT_SHIFTS).keys()) + ["OFF"]
        for emp in employees
    ]
    valid_sets = [set(opts) for opts in valid_options]

    mutable_cells = [
        (i, day)
        for i, emp in enumerate(employees)
        if len(valid_options[i]) > 1
        for day in range(7)
        if not emp.booked_days[day]
    ]
    mutable_days_by_emp = [
        [day for day in range(7) if not emp.booked_days[day]]
        for emp in employees
    ]
    row_swap_emps = [i for i, days in enumerate(mutable_days_by_emp) if len(days) >= 2]

    probe_matrix = [row[:] for row in matrix]
    probe_energy = current_energy[0]
    for _ in range(1000):
        emp_idx, day = random.choice(mutable_cells)
        old_shift = probe_matrix[emp_idx][day]
        new_shift = random.choice(valid_options[emp_idx])
        while new_shift == old_shift:
            new_shift = random.choice(valid_options[emp_idx])

        probe_matrix[emp_idx][day] = new_shift
        new_probe_energy = evaluate_matrix(probe_matrix, employees)[0]
        delta = new_probe_energy - probe_energy
        if delta > 0:
            history_delta.append(delta)
        probe_energy = new_probe_energy

    avg_delta = sum(history_delta) / len(history_delta) if history_delta else 100.0
    p0 = 0.8
    T0 = -avg_delta / math.log(p0)
    temperature = T0
    delta_min = 1.0
    p_min = 0.01
    T_min = -delta_min / math.log(p_min)
    alpha = (T_min / T0) ** (1 / K)

    n_emps = len(employees)
    for _ in range(K):
        roll = random.random()
        move = None

        if roll < 0.4 and n_emps >= 2:
            day = random.randrange(7)
            for _ in range(10):
                i, j = random.sample(range(n_emps), 2)
                s_i, s_j = matrix[i][day], matrix[j][day]
                if (
                    s_i != s_j
                    and not employees[i].booked_days[day]
                    and not employees[j].booked_days[day]
                    and s_j in valid_sets[i]
                    and s_i in valid_sets[j]
                ):
                    matrix[i][day], matrix[j][day] = s_j, s_i
                    move = ("col_swap", i, j, day)
                    break

        elif roll < 0.65 and row_swap_emps:
            emp_idx = random.choice(row_swap_emps)
            for _ in range(5):
                d1, d2 = random.sample(mutable_days_by_emp[emp_idx], 2)
                if matrix[emp_idx][d1] != matrix[emp_idx][d2]:
                    matrix[emp_idx][d1], matrix[emp_idx][d2] = (
                        matrix[emp_idx][d2],
                        matrix[emp_idx][d1],
                    )
                    move = ("row_swap", emp_idx, d1, d2)
                    break

        if move is None:
            emp_idx, day = random.choice(mutable_cells)
            old_shift = matrix[emp_idx][day]
            new_shift = random.choice(valid_options[emp_idx])
            while new_shift == old_shift:
                new_shift = random.choice(valid_options[emp_idx])
            matrix[emp_idx][day] = new_shift
            move = ("point", emp_idx, day, old_shift)

        new_energy = evaluate_matrix(matrix, employees)
        delta = new_energy[0] - current_energy[0]

        if delta <= 0:
            accept = True
        else:
            p = math.exp(-delta / temperature)
            accept = random.random() < p

        if accept:
            current_energy = new_energy
            if (new_energy[1], new_energy[0]) < (best_energy[1], best_energy[0]):
                best_energy = new_energy
                best_matrix = [row[:] for row in matrix]
        else:
            if move[0] == "point":
                _, emp_idx, day, old_shift = move
                matrix[emp_idx][day] = old_shift
            elif move[0] == "col_swap":
                _, i, j, day = move
                matrix[i][day], matrix[j][day] = matrix[j][day], matrix[i][day]
            elif move[0] == "row_swap":
                _, emp_idx, d1, d2 = move
                matrix[emp_idx][d1], matrix[emp_idx][d2] = (
                    matrix[emp_idx][d2],
                    matrix[emp_idx][d1],
                )

        history.append(current_energy[0])
        temperature *= alpha

    dict_best_matrix = {
        emp.name: row[:] for emp, row in zip(employees, best_matrix)
    }

    return dict_best_matrix, best_energy, history


def find_best_schedule(
    employees: list[Employee],
    runs: int = 5,
    K: int = 40_000,
    base_seed: int | None = None,
):
    best_result = None
    best_key = (float("inf"), float("inf"))

    for i in range(runs):
        run_seed = None if base_seed is None else base_seed + i
        result = optimize_schedule(employees, K=K, seed=run_seed)
        penalty, hard_violations = result[1]
        key = (hard_violations, penalty)

        if key < best_key:
            best_key = key
            best_result = result

    return best_result
