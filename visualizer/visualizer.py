import matplotlib.pyplot as plt


def plot_penalty_history(
    history: list[float],
    best_history: list[float] | None = None,
) -> None:
    plt.figure(figsize=(10, 5))
    plt.plot(history, label="Current Penalty", alpha=0.6, linewidth=1)

    if best_history is not None:
        plt.plot(best_history, label="Best Penalty", color="red", linewidth=2)

    plt.title("Schedule Penalty Convergence")
    plt.xlabel("Iteration")
    plt.ylabel("Penalty (Energy)")
    plt.grid(True, linestyle="--", alpha=0.5)
    plt.legend()
    plt.tight_layout()
    plt.show()