# Hospitality Shift Schedule Optimizer (Simulated Annealing)

A Python optimization engine for generating weekly staff schedules in hospitality operations. Built with **Multi-Start Simulated Annealing**, automatic temperature calibration, a tiered penalty system, and zero-overhead schedule diagnostics, it balances dynamic guest demand, role qualifications, 11-hour shift labor rules, employee preferences, fatigue recovery, and outsource planning.

---

## Problem Statement

Manual weekly scheduling in hotels and restaurants is a combinatorial constraint-satisfaction problem that typically takes hours of trial and error. This project automates the 7-day shift allocation for a **17-person team** (1 Manager, 5 Supervisors, 11 Waiters) across multiple outlets (`Breakfast`, `Minibar`, `Club Lounge`, `Room Service Day`, `Room Service Night`) while satisfying:

- **Dynamic Demand Forecasting & Outsource Planning:** Breakfast staffing scales automatically with the daily guest forecast using a ceiling rule of **1 waiter per 25 guests**:
  $$N_{\text{waiters}}(d) = \left\lceil \frac{\text{Forecast}(d)}{25} \right\rceil$$
  When internal staff capacity is insufficient, the optimizer distributes breakfast gaps evenly across the week and outputs actionable daily outsource recommendations instead of leaving critical single-staffed outlets uncovered.
- **Strict Qualification & Availability Rules:** Employees are only assigned to shifts permitted in their `allowed_roles`. Both requested days off and mandatory pre-assigned shifts (`requested_days`) are strictly locked.
- **11-Hour Shift & Health Compliance:** Prohibits scheduling a day shift immediately after a night shift (`Room Service Night`), limits consecutive night streaks, enforces 3-day post-night recovery windows, and automatically grants **3 days off** to staff working nights or `2+` 11-hour `Room Service Day` shifts.
- **Fairness & Comfort:** Prevents empty workweeks, balances weekly hours across `full_time` and `part_time` staff, accounts for accumulated fatigue, avoids isolated single days off, and aligns assignments with individual shift preferences.

---

## Algorithm & Mathematical Model

### 1. Tiered Energy (Cost) Function

Each candidate schedule is represented as a $17 \times 7$ matrix and evaluated by two metrics: `hard_violations` (critical rule breaches) and `penalty` (total energy $E$). Best schedules are tracked **lexicographically** by `(hard_violations, penalty)`, guaranteeing that eliminating critical errors always takes priority over soft-penalty refinements.

| Category | Constraint / Factor | Mechanism |
| :--- | :--- | :--- |
| **Hard** | Critical role deficit (`RS Day`, `RS Night`, `CL`, Supervisors, weekday Manager) | `+1200.0` penalty per missing employee and `+1` hard violation |
| **Hard** | Critical breakfast shortage (`actual < MIN_BREAKFAST_STAFF`) | `+1200.0` penalty per missing core waiter and `+1` hard violation |
| **Hard** | Daily staffing surplus (`actual > target`) | `+800.0` penalty per extra employee and `+1` hard violation |
| **Hard** | Night-to-day transition | `+1000.0` penalty and `+1` hard violation |
| **Hard** | Weekly overwork (`worked_days > max_work`) | `+700.0` per extra shift and hard violation (`min_off = 3` for night staff or `>= 2` RS Day shifts) |
| **Hard** | Weekly underwork (`worked_days < min_work`) | `+600.0` per missing shift below minimum threshold |
| **Soft** | Partial breakfast deficit (outsource signal) | Quadratic penalty: $120.0 \cdot d + 60.0 \cdot d^2$ (no hard violation above core minimum) |
| **Soft** | Optional shift deficit (`Minibar`) | `+150.0` per uncovered day |
| **Soft** | Consecutive night streak (`> 3` nights) | `+300.0` per extra consecutive night |
| **Soft** | Post-night recovery (`< 3` consecutive `OFF` days) | `150.0 * (3 - off_days)` upon returning early from nights |
| **Soft** | Day/night mixing within the same week | `+225.0` per day shift mixed into a night-shift week |
| **Soft** | Workload fairness (`min_work <= worked_days < max_work`) | Quadratic penalty: $40.0 \cdot (\text{max\_work} - \text{worked\_days})^2$ |
| **Soft** | Accumulated fatigue | Increases per shift, recovers by `-0.25` on `OFF`; penalty $40.0 \cdot (\text{fatigue} - 0.5)$ above `0.5` |
| **Soft** | Isolated single day off | `+15.0` penalty when an `OFF` day has no adjacent `OFF` day |
| **Soft** | Outlet switching | `+1.0` penalty for switching shift types on consecutive workdays |
| **Soft** | Employee preferences | Energy reduction `-15.0 * pref` for $\text{pref} \in [-1.0, 1.0]$ |
| **Soft** | Resource scarcity (specialization) | Tie-breaker bonus `-12.0 * (1 / n_roles)` prioritizing specialists over generalists |

> **Why quadratic penalties for both workload and breakfast staffing?** A linear deficit penalty treats a `-2` shortage on a single day identically to `-1` shortages across two days (and likewise for underworked staff). Squaring the deficit ensures unassigned capacity and outsource requests are spread evenly across the week rather than creating operational bottlenecks.

### 2. Automatic Temperature Calibration

Rather than hardcoding arbitrary cooling hyperparameters, the optimizer calibrates the initial temperature $T_0$ dynamically from the problem landscape:

1. **Random-Walk Probe:** Executes $1{,}000$ random point mutations on a separate probe copy of the initial schedule and collects all positive energy deltas ($\Delta E > 0$).
2. **Initial Temperature ($T_0$):** Derived from the Boltzmann distribution so that an average uphill move $\overline{\Delta E}^+$ is accepted with initial probability $p_0 = 0.8$:
   $$T_0 = -\frac{\overline{\Delta E}^+}{\ln(p_0)}$$
3. **Final Temperature ($T_{\min}$):** Calibrated so that a minimal energy increase ($\Delta_{\min} = 1.0$) has an acceptance probability of $p_{\min} = 0.01$:
   $$T_{\min} = -\frac{\Delta_{\min}}{\ln(p_{\min})}$$
4. **Geometric Cooling Schedule:** Across $K$ iterations (default $K = 40{,}000$), temperature decays smoothly via $T_{t+1} = \alpha \cdot T_t$, where:
   $$\alpha = \left(\frac{T_{\min}}{T_0}\right)^{1/K}$$

### 3. Multi-Mutation Strategy

Relying solely on single-cell mutations traps Simulated Annealing at low temperatures because shifting a day off or reassigning coverage requires two consecutive moves whose intermediate state incurs a large hard-violation barrier. To traverse these barriers in a single step, each iteration samples from three operators:

- **Column Swap (40%):** Swaps shifts between two eligible employees on the same day—preserving daily coverage while improving workload balance and preferences.
- **Row Swap (25%):** Swaps shifts between two unlocked days for the same employee—grouping consecutive days off and reducing fatigue or outlet transitions.
- **Point Mutation (35% + fallback):** Replaces a single unlocked cell with another valid shift or `OFF`, enabling exploration across coverage states.

Uphill moves ($\Delta E > 0$) are accepted with Boltzmann probability $P(\text{accept}) = \exp(-\Delta E / T)$; rejected moves are rolled back in $O(1)$ time.

### 4. Multi-Start Optimization & Zero-Overhead Diagnostics

- **Multi-Start Search (`find_best_schedule`):** Because coupled 3-day night-shift blocks create deep local minima, the engine executes multiple independent Simulated Annealing runs (e.g., `runs=5`, `K=40_000`) and selects the global winner lexicographically by `(hard_violations, penalty)`.
- **Zero-Overhead Violation Reporting:** During optimization (~200,000 matrix evaluations), `evaluate_matrix` runs with `reasons=None` so zero diagnostic strings are allocated in the hot loop. Once the best schedule is selected, a single final evaluation pass populates the `reasons` list with human-readable violations and daily outsource requirements.

---

## Convergence & Results

During a typical annealing run, the energy curve exhibits the three classical phases of Simulated Annealing: high-temperature exploration, a rapid phase transition where coverage and workload conflicts resolve, and low-temperature fine-tuning.

![Schedule Penalty Convergence](assets/convergence_plot.png)

### Sample Generated Schedule (0 Hard Violations)

```text
Employee             |   Mon    |   Tue    |   Wed    |   Thu    |   Fri    |   Sat    |   Sun    | hours
---------------------------------------------------------------------------------------------------------
Manager 1            | Manager  | Manager  | Manager  | Manager  | Manager  |   OFF    |   OFF    |  40h
Supervisor 1         | Brk Sup  |   OFF    |   OFF    | Brk Sup  | Brk Sup  | Brk Sup  | Brk Sup  |  40h
Supervisor 2         | Mid Sup  | Brk Sup  | Brk Sup  | Brk Sup  |   OFF    |   OFF    |   OFF    |  32h
Supervisor 3         |   OFF    | Eve Sup  | Eve Sup  | Eve Sup  | Eve Sup  | Eve Sup  |   OFF    |  40h
Supervisor 4         | Eve Sup  | Mid Sup  | Brk Sup  | Mid Sup  |   OFF    |   OFF    | Eve Sup  |  40h
Supervisor 5         | Brk Sup  | Brk Sup  |   OFF    |   OFF    | Brk Sup  | Brk Sup  | Brk Sup  |  40h
Waiter 1             |   OFF    |   OFF    |   OFF    |   OFF    |   OFF    |   OFF    |   OFF    |   0h
Waiter 2             |   OFF    |  RS Day  |  RS Day  |  RS Day  |   OFF    |  RS Day  |   OFF    |  44h
Waiter 3             |   OFF    |   Brk    |   Brk    |   Brk    |   Brk    |   Brk    |   OFF    |  40h
Waiter 4             |   Brk    |   Brk    |   OFF    |   Brk    |   Brk    |    CL    |   OFF    |  41h
Waiter 5             |   Brk    |   Brk    |   Brk    |   Brk    |    CL    |   OFF    |   OFF    |  41h
Waiter 6             |   OFF    |   OFF    |   Brk    |   OFF    |   OFF    |   Brk    |   Brk    |  24h
Waiter 7             |   Brk    |   OFF    |   Brk    |   OFF    |   OFF    |   OFF    |   Brk    |  24h
Waiter 8             |  RS Day  |   OFF    |   OFF    |   OFF    |  RS Day  |   OFF    |   OFF    |  22h
Waiter 9             | RS Night |   OFF    |   OFF    |   OFF    | RS Night | RS Night | RS Night |  44h
Waiter 10            |   OFF    | RS Night | RS Night | RS Night |   OFF    |   OFF    |  RS Day  |  44h
Waiter 11            |    CL    |    CL    |    CL    |    CL    |   OFF    |   OFF    |    CL    |  45h
---------------------------------------------------------------------------------------------------------
  - Tue: Brk 3/4 (need 1 outsource)
  - Thu: Brk 3/4 (need 1 outsource)
  - Fri: Brk 2/3 (need 1 outsource)
  - Sat: Brk 2/3 (need 1 outsource)
  - Sun: Brk 2/3 (need 1 outsource)
```

*(Note: `Waiter 1` is on full-week leave, `Waiter 7` is part-time, and all critical outlets—`RS Day`, `RS Night`, `CL`, and Supervisors—achieve 100% coverage with 0 hard violations while flagging exact days requiring 1 breakfast outsource waiter.)*

---

## Project Structure

```text
hospitality-shift-optimizer/
├── assets/
│   ├── convergence_plot.png    # Simulated Annealing energy convergence plot
│   └── sample_schedule.png     # Sample generated weekly schedule
├── data/
│   └── sample_employees.py     # Anonymized 17-employee dataset & preferences
├── services/
│   ├── constants.py            # Shift definitions, staffing targets & guest forecast
│   ├── evaluate.py             # Day, employee, full-matrix evaluation & diagnostics
│   ├── models.py               # Employee data model & specialization weighting
│   └── optimizer.py            # Multi-start Simulated Annealing & temperature calibration
├── visualizer/
│   └── visualizer.py           # Matplotlib convergence plot & console table output
├── .gitignore
├── main.py                     # Application entry point
├── requirements.txt            # Python dependencies
└── README.md
```

---

## Quick Start

### Prerequisites
- Python 3.10+

### Installation & Run

```bash
# 1. Clone the repository
git clone [https://github.com/Scarletot/hospitality-shift-optimizer.git](https://github.com/Scarletot/hospitality-shift-optimizer.git)
cd hospitality-shift-optimizer

# 2. Create and activate a virtual environment
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS / Linux:
source venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run the optimizer
python main.py
```

---

## Roadmap

- [x] Day-specific staffing requirements (disabling the `Manager` requirement on weekends)
- [x] Tiered staffing penalties with automatic breakfast outsource recommendations
- [x] Multi-start Simulated Annealing and zero-overhead diagnostic reporting
- [ ] Optional per-employee weekly shift caps (`max_shifts`)
- [ ] Color-coded Excel (`.xlsx`) export for direct operational handoff to managers
- [ ] CLI configuration via `argparse` (custom iteration count, runs, random seed, and forecast input)
- [ ] Unit test suite (`pytest`) covering constraint evaluators and edge cases