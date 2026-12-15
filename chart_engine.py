import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import io


def generate_cost_distribution_chart(simulated_costs, avg_cost, p95_cost) -> io.BytesIO:
    plt.rcParams['text.usetex'] = False
    plt.rcParams['mathtext.fontset'] = 'custom'
    plt.rcParams['mathtext.default'] = 'regular'

    # Figur som matchar PDF:ens bredd och ger grafen mer vertikal yta
    # Bredd ~18.6 cm ≈ 7.3 inch, höjd ~6.5 cm ≈ 2.55 inch
    fig, ax = plt.subplots(figsize=(7.3, 2.8), dpi=150)

    # Monte Carlo-histogram
    ax.hist(simulated_costs, bins=50, density=True, alpha=0.45, color='#2B6CB0', edgecolor='none')

    # Formatera etiketter utan LaTeX
    avg_str = f"{int(avg_cost):,}".replace(',', ' ')
    p95_str = f"{int(p95_cost):,}".replace(',', ' ')

    ax.axvline(avg_cost, color='#1A202C', linestyle='--', linewidth=1.5, label=f"Förväntad: {avg_str} kr/mån")
    ax.axvline(p95_cost, color='#E53E3E', linestyle='-', linewidth=1.8, label=f"P95 Risk: {p95_str} kr/mån")

    # Markera riskzonen (de högsta 5% av utfallen)
    ax.axvspan(p95_cost, max(simulated_costs), color='#E53E3E', alpha=0.12)

    ax.set_title("Sannolikhetsfördelning för månadskostnad", fontsize=10, fontweight='bold', pad=8)
    ax.set_xlabel("Månadskostnad (kr/mån)", fontsize=8.5)

    # Ta bort Y-axeln helt
    ax.set_yticks([])
    ax.set_ylabel("")

    ax.legend(loc='upper right', fontsize=8, frameon=True, facecolor='white', edgecolor='none')

    # Städa bort ramar kring diagrammet
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.spines['bottom'].set_visible(True)
    ax.spines['bottom'].set_color('#CBD5E1')

    plt.tight_layout()
    buf = io.BytesIO()
    plt.savefig(buf, format='png', bbox_inches='tight')
    plt.close(fig)
    buf.seek(0)
    return buf