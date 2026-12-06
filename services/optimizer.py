from services.models import Employee
from services.constants import DEFAULT_SHIFTS
from visualizer.visualizer import plot_penalty_history
from services.evaluate import evaluate_matrix
from data.sample_employees import TEST_EMPLOYEES
import random, math


random.seed(41)

def generate_soft_schedule(employee: Employee) -> list:
    """Логіка генерації за м'якими правилами"""
    available_shifts = employee.get_available_shifts(DEFAULT_SHIFTS)
    personal_schedule = ["-","-","-","-","-","-","-"]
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
        planned_off = personal_schedule.count("OFF") + sum(employee.requested_days_off[num_day:])
        use_all_off = planned_off >= limit

        is_rested = fatigue <= 0.5 or use_all_off
        is_day_before_off = (
            num_day > 0
            and personal_schedule[num_day - 1] == "OFF"
            and not use_all_off
        )
        if best_shift and not employee.requested_days_off[num_day] and is_rested and not is_day_before_off:
            shift_name, shift_config = best_shift
            personal_schedule[num_day] = shift_name
            fatigue += shift_config.fatigue
        else:
            personal_schedule[num_day] = "OFF"
            fatigue = max(0.0, fatigue - 0.25)
    return personal_schedule



def optimize_schedule(employees: list[Employee], K: int = 20000):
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
        if not emp.requested_days_off[day]
    ]
    mutable_days_by_emp = [
        [day for day in range(7) if not emp.requested_days_off[day]]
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
                    and not employees[i].requested_days_off[day]
                    and not employees[j].requested_days_off[day]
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
        emp.name: row[:]
        for emp, row in zip(employees, best_matrix)
    }
    plot_penalty_history(history)
    return dict_best_matrix, best_energy[1]


res = optimize_schedule(TEST_EMPLOYEES)
