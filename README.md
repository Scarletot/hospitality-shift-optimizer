# Hospitality Shift Schedule Optimizer (Simulated Annealing)

A Python optimization engine for generating weekly staff schedules in hospitality operations. Built with **Simulated Annealing**, automatic temperature calibration, and a multi-layered penalty system, it balances dynamic guest demand, role qualifications, employee preferences, fatigue recovery, and fair workload distribution.

---

## Problem Statement

Manual weekly scheduling in hotels and restaurants is a combinatorial constraint-satisfaction problem that typically takes hours of trial and error. This project automates the 7-day shift allocation for a **17-person team** (1 Manager, 5 Supervisors, 11 Waiters) across multiple outlets (`Breakfast`, `Minibar`, `Club Lounge`, `Room Service Day`, `Room Service Night`) while satisfying:

* **Dynamic Demand Forecasting:** Breakfast staffing scales automatically with the daily guest forecast using a ceiling rule of **1 waiter per 25 guests**:
  $$N_{\text{waiters}}(d) = \left\lceil \frac{\text{Forecast}(d)}{25} \right\rceil$$
* **Strict Qualification & Availability Rules:** Employees are only assigned to shifts permitted in their `allowed_roles`, and requested days off (`requested_days_off`) are strictly locked.
* **Health & Legal Compliance:** Prohibits scheduling a morning or day shift immediately after a night shift (`Room Service Night`) and enforces weekly working-day limits (`full_time` vs. `part_time`).
* **Fairness & Comfort:** Prevents empty workweeks, balances shift counts across staff, accounts for accumulated fatigue, avoids isolated single days off, and aligns assignments with individual shift preferences.

---

## Algorithm & Mathematical Model

### 1. Multi-Layered Energy (Cost) Function

Each candidate schedule is represented as a $17 \times 7$ matrix and evaluated by two metrics: `hard_violations` (critical rule breaches) and `penalty` (total energy $E$). Best schedules are tracked **lexicographically** by `(hard_violations, penalty)`, guaranteeing that reducing critical errors always takes priority over soft-penalty refinements.

| Category | Constraint / Factor | Mechanism |
| :--- | :--- | :--- |
| **Hard** | Shift coverage deficit / surplus | High daily penalty per missing or extra employee |
| **Hard** | Night-to-day transition | `+1000.0` penalty and `+1` hard violation |
| **Hard** | Weekly overwork (`worked_days > max_work`) | `+700.0` per extra shift and hard violation |
| **Hard** | Weekly underwork (`worked_days < min_work`) | `+600.0` per missing shift below minimum threshold |
| **Soft** | Workload fairness (`min_work <= worked_days < max_work`) | Quadratic penalty: $40.0 \cdot (\text{max\_work} - \text{worked\_days})^2$ |
| **Soft** | Accumulated fatigue | Increases per shift, recovers by `-0.25` on `OFF`; penalty $40.0 \cdot (\text{fatigue} - 0.5)$ above `0.5` |
| **Soft** | Isolated single day off | `+15.0` penalty when an `OFF` day has no adjacent `OFF` day |
| **Soft** | Outlet switching | `+1.0` penalty for switching shift types on consecutive workdays |
| **Soft** | Employee preferences | Energy reduction `-5.0 * pref` for $\text{pref} \in [-1.0, 1.0]$ |
| **Soft** | Resource scarcity (specialization) | Tie-breaker bonus `-12.0 * (1 / n_roles)` prioritizing specialists over generalists |

> **Why quadratic workload balancing?** A linear underwork penalty treats removing 3 shifts from one employee identically to removing 1 shift from three employees. Squaring the deficit ensures unassigned capacity is spread evenly across the team.

### 2. Automatic Temperature Calibration

Rather than hardcoding arbitrary cooling hyperparameters, the optimizer calibrates the initial temperature $T_0$ dynamically from the problem landscape:

1. **Random-Walk Probe:** Executes $1{,}000$ random point mutations on a separate probe copy of the initial schedule and collects all positive energy deltas ($\Delta E > 0$).
2. **Initial Temperature ($T_0$):** Derived from the Boltzmann distribution so that an average uphill move $\overline{\Delta E}^+$ is accepted with initial probability $p_0 = 0.8$:
   $$T_0 = -\frac{\overline{\Delta E}^+}{\ln(p_0)}$$
3. **Final Temperature ($T_{\min}$):** Calibrated so that a minimal energy increase ($\Delta_{\min} = 1.0$) has an acceptance probability of $p_{\min} = 0.01$:
   $$T_{\min} = -\frac{\Delta_{\min}}{\ln(p_{\min})}$$
4. **Geometric Cooling Schedule:** Across $K$ iterations (default $K = 20{,}000$), temperature decays smoothly via $T_{t+1} = \alpha \cdot T_t$, where:
   $$\alpha = \left(\frac{T_{\min}}{T_0}\right)^{1/K}$$

### 3. Multi-Mutation Strategy

Relying solely on single-cell mutations traps Simulated Annealing at low temperatures because shifting a day off or reassigning coverage requires two consecutive moves whose intermediate state incurs a large hard-violation barrier. To traverse these barriers in a single step, each iteration samples from three operators:

* **Column Swap (40%):** Swaps shifts between two eligible employees on the same day—preserving daily coverage while improving workload balance and preferences.
* **Row Swap (25%):** Swaps shifts between two unlocked days for the same employee—grouping consecutive days off and reducing fatigue or outlet transitions.
* **Point Mutation (35% + fallback):** Replaces a single unlocked cell with another valid shift or `OFF`, enabling exploration across coverage states.

Uphill moves ($\Delta E > 0$) are accepted with Boltzmann probability $P(\text{accept}) = \exp(-\Delta E / T)$; rejected moves are rolled back in $O(1)$ time.

---

## Convergence & Results

During a typical 20,000-iteration run, the energy curve exhibits the three classical phases of Simulated Annealing: high-temperature exploration, a rapid phase transition where coverage and workload conflicts resolve, and low-temperature fine-tuning.

![Schedule Penalty Convergence](assets/convergence_plot.png)

### Sample Generated Schedule

```text
Employee        |   Mon    |   Tue    |   Wed    |   Thu    |   Fri    |   Sat    |   Sun
--------------------------------------------------------------------------------------------
Manager 1       | Manager  | Manager  | Manager  | Manager  |   OFF    |   OFF    |   OFF
Supervisor 1    |   OFF    | mid Sup  | Brk Sup  | Brk Sup  |   OFF    | Brk Sup  | Brk Sup
Supervisor 2    | Brk Sup  | Brk Sup  | Brk Sup  | Brk Sup  | Brk Sup  |   OFF    |   OFF
Supervisor 3    |   OFF    |   OFF    | mid Sup  | mid Sup  | Brk Sup  | Brk Sup  | Brk Sup
Supervisor 4    | eve Sup  | eve Sup  | eve Sup  | eve Sup  | eve Sup  |   OFF    |   OFF
Supervisor 5    | Brk Sup  | Brk Sup  |   OFF    |   OFF    |   OFF    | eve Sup  | eve Sup
Waiter 1        |   Brk    |   Brk    |   Brk    |   Brk    |   Brk    |   OFF    |   OFF
Waiter 2        |   Brk    |   OFF    |   OFF    |   Brk    |   OFF    |   Brk    |   Brk
Waiter 3        |    CL    |    CL    |    CL    |    CL    |    CL    |   OFF    |   OFF
Waiter 4        | Minibar  | Minibar  |   Brk    |   Brk    |   Brk    |   OFF    |   OFF
Waiter 5        |   OFF    |   Brk    |   Brk    |   Brk    |   OFF    |   Brk    |   Brk
Waiter 6        |   OFF    |   OFF    |   Brk    |  RS Day  |  RS Day  |  RS Day  |  RS Day
Waiter 7        |   Brk    |   Brk    |   OFF    |   OFF    |   OFF    |    CL    |    CL
Waiter 8        |   OFF    |   OFF    |  RS Day  |   OFF    |   Brk    |   Brk    |   Brk
Waiter 9        |  RS Day  |  RS Day  | RS Night | RS Night |   OFF    |   OFF    |   OFF
Waiter 10       | RS Night | RS Night |   OFF    |   OFF    | RS Night | RS Night | RS Night
Waiter 11       |   OFF    |   OFF    | Minibar  | Minibar  | Minibar  | Minibar  | Minibar
```

*(Note: In the default anonymized dataset, the 3 remaining hard violations correspond strictly to Manager 1's requested Fri–Sun days off against a flat 7-day manager requirement, demonstrating accurate conflict detection when a zero-violation schedule is mathematically infeasible.)*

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
│   ├── evaluate.py             # Day, employee, and full-matrix energy evaluation
│   ├── models.py               # Employee data model & specialization weighting
│   └── optimizer.py            # Simulated Annealing engine & temperature calibration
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
* Python 3.10+

### Installation & Run

```bash
# 1. Clone the repository
git clone [https://github.com/](https://github.com/)<your-username>/hospitality-shift-optimizer.git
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

* [ ] Day-specific staffing requirements (e.g., disabling the `Manager` requirement on weekends)
* [ ] Additional rest-interval constraint checks (e.g., preventing `Evening/Middle Supervisor -> Breakfast Supervisor` transitions)
* [ ] Color-coded Excel (`.xlsx`) export for direct operational handoff to managers
* [ ] CLI configuration via `argparse` (custom iteration count, random seed, and forecast input)
* [ ] Unit test suite (`pytest`) covering constraint evaluators and edge cases