import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np
import os, sys

plt.rcParams['font.family'] = 'sans-serif'
plt.rcParams['font.sans-serif'] = ['DejaVu Sans', 'Arial', 'Helvetica', 'sans-serif']
plt.rcParams['axes.unicode_minus'] = False

def create_markov_diagram(output_path="markov_model_architecture.png"):
    fig, axes = plt.subplots(1, 2, figsize=(18.5, 8.5), dpi=300, gridspec_kw={'width_ratios': [1.0, 1.6]})
    fig.patch.set_facecolor('#FFFFFF')

    # 1. Left side: Half-Court Spatial Discretization (14 Zones) with Heatmap Tints
    ax1 = axes[0]
    ax1.set_facecolor('#FFFFFF')
    ax1.set_xlim(-260, 260)
    ax1.set_ylim(-47.5, 420)
    ax1.set_aspect('equal')
    ax1.axis('off')

    # Court border
    ax1.plot([-250, 250], [-47.5, -47.5], color='#1E293B', lw=2.5)
    ax1.plot([-250, -250], [-47.5, 420], color='#1E293B', lw=2.5)
    ax1.plot([250, 250], [-47.5, 420], color='#1E293B', lw=2.5)
    ax1.plot([-250, 250], [420, 420], color='#1E293B', lw=2.5)

    # Zone Heatmap Shading (EV-based color fills):
    ax1.add_patch(patches.Wedge((0, 0), 40, 0, 180, facecolor='#FEF3C7', edgecolor='none', alpha=0.8))

    # In The Paint: Moderate EV ~ 0.95 (Cool Blue tint)
    ax1.add_patch(patches.Rectangle((-80, -47.5), 160, 190, facecolor='#EFF6FF', edgecolor='none', alpha=0.7))

    # Corner 3s: High EV ~ 1.18 (Soft Green tint)
    ax1.add_patch(patches.Rectangle((-250, -47.5), 30, 140, facecolor='#ECFDF5', edgecolor='none', alpha=0.85))
    ax1.add_patch(patches.Rectangle((220, -47.5), 30, 140, facecolor='#ECFDF5', edgecolor='none', alpha=0.85))

    # Above-The-Break 3PT: High EV ~ 1.06 - 1.08 (Soft Green tint wedge)
    ax1.add_patch(patches.Wedge((0, 0), 250, 22, 158, facecolor='#F0FDF4', edgecolor='none', alpha=0.55))

    # Mid-Range Area: Lower EV ~ 0.80 - 0.82 (Subtle Grey/Slate tint)
    ax1.add_patch(patches.Wedge((0, 0), 237.5, 0, 180, facecolor='#F8FAFC', edgecolor='none', alpha=0.4))

    # Redraw Key Boundary Lines
    basket_circle = patches.Circle((0, 0), 7.5, color='#D97706', fill=False, lw=2.8)
    ax1.add_patch(basket_circle)
    ra_arc = patches.Arc((0, 0), 80, 80, theta1=0, theta2=180, color='#D97706', lw=2.5, linestyle='--')
    ax1.add_patch(ra_arc)
    ax1.text(0, 48, "02. Restricted Area\n(EV ~ 1.35 pts)", color='#B45309', fontsize=11.5, fontweight='bold', ha='center')

    paint_rect = patches.Rectangle((-80, -47.5), 160, 190, color='#2563EB', fill=False, lw=2.5)
    ax1.add_patch(paint_rect)
    ax1.text(0, 102, "03. In-The-Paint\n(EV ~ 0.95 pts)", color='#1D4ED8', fontsize=11.5, fontweight='bold', ha='center')

    # Corner 3 Lines
    ax1.plot([-220, -220], [-47.5, 92.5], color='#059669', lw=2.5)
    ax1.plot([220, 220], [-47.5, 92.5], color='#059669', lw=2.5)

    # Horizontal Extension Pointers for Corner 3s
    ax1.annotate("05. Left Corner 3PT\n(EV ~ 1.18 pts)",
                 xy=(-235, 20), xytext=(-235, 85),
                 arrowprops=dict(arrowstyle="->,head_width=0.35,head_length=0.5", color="#047857", lw=2.2),
                 fontsize=12, fontweight='bold', color='#047857', ha='center',
                 bbox=dict(boxstyle="round,pad=0.25", facecolor="#FFFFFF", edgecolor="#059669", lw=1.5))

    ax1.annotate("04. Right Corner 3PT\n(EV ~ 1.18 pts)",
                 xy=(235, 20), xytext=(235, 85),
                 arrowprops=dict(arrowstyle="->,head_width=0.35,head_length=0.5", color="#047857", lw=2.2),
                 fontsize=12, fontweight='bold', color='#047857', ha='center',
                 bbox=dict(boxstyle="round,pad=0.25", facecolor="#FFFFFF", edgecolor="#059669", lw=1.5))

    # Above-the-Break 3PT Line
    three_arc = patches.Arc((0, 0), 475, 475, theta1=22, theta2=158, color='#059669', lw=2.8)
    ax1.add_patch(three_arc)
    ax1.text(0, 268, "07. Center 3PT (EV ~ 1.08 pts)", color='#047857', fontsize=13, fontweight='bold', ha='center')
    ax1.text(-160, 225, "08. Left Wing 3PT\n(EV ~ 1.06 pts)", color='#059669', fontsize=12, fontweight='bold', ha='center')
    ax1.text(160, 225, "06. Right Wing 3PT\n(EV ~ 1.06 pts)", color='#059669', fontsize=12, fontweight='bold', ha='center')

    # Mid-Range Zones (Zone 10~14)
    ax1.text(0, 155, "12. Center Mid (EV ~ 0.82 pts)", color='#475569', fontsize=12.5, fontweight='bold', ha='center')
    ax1.text(-135, 125, "13. Left Mid\n(EV ~ 0.80)", color='#475569', fontsize=12.5, fontweight='bold', ha='center')
    ax1.text(135, 125, "11. Right Mid\n(EV ~ 0.80)", color='#475569', fontsize=12.5, fontweight='bold', ha='center')

    # Title Banner on Court
    ax1.text(0, 395, "SPATIAL DISCRETIZATION (14 ZONES)", color='#0F172A', fontsize=16.5, fontweight='bold', ha='center')
    ax1.text(0, 365, "Polar Coordinates: r = √(x² + y²),  θ = arctan2(y, x)", color='#0284C7', fontsize=13, fontweight='bold', ha='center')

    # 2. Right side: Canonical Absorbing Markov Chain & Analytical Derivation
    ax2 = axes[1]
    ax2.set_facecolor('#FFFFFF')
    ax2.set_xlim(0, 1)
    ax2.set_ylim(0, 1)
    ax2.axis('off')

    # Box coordinates
    box_x = 0.02
    box_w = 0.96

    # Header - centered and prominent
    ax2.text(0.50, 0.952, "CANONICAL ABSORBING MARKOV CHAIN FORMULATION", fontsize=16.5, fontweight='bold', color='#0F172A', ha='center')
    ax2.text(0.50, 0.902, "Observed Assist-to-Shot Network & Absorbing Payoff Solution", fontsize=13, color='#B45309', fontweight='bold', ha='center')

    # Upper Box: Mathematical Formulation & Closed-Form
    formula_box = patches.FancyBboxPatch(
        (box_x, 0.52), box_w, 0.355,
        boxstyle="round,pad=0.015,rounding_size=0.025",
        facecolor="#F8FAFC",
        edgecolor="#2563EB",
        lw=2.8
    )
    ax2.add_patch(formula_box)

    ax2.text(0.50, 0.775, "v = ( I - Q )⁻¹ B g = N B g", fontsize=28, fontweight='bold', color='#1D4ED8', ha='center')
    ax2.text(0.50, 0.695, "Canonical Stochastic Form:   P = [ Q   B ;   0   I ]", fontsize=15, color='#334155', ha='center', fontweight='bold')
    ax2.text(0.50, 0.628, "Transient States: 15 Players   |   Absorbing States: 14 Shot Zones + 1 Turnover",
             fontsize=13, fontweight='bold', color='#B45309', ha='center')
    ax2.text(0.50, 0.565, "Numerical Convergence: ρ(Q) ∈ [0.36, 0.39] < 1  (Absorption Reachable)",
             fontsize=11.0, color='#059669', ha='center', fontweight='bold')

    # Lower Box: Physical Interpretation
    interp_box = patches.FancyBboxPatch(
        (box_x, 0.025), box_w, 0.465,
        boxstyle="round,pad=0.015,rounding_size=0.025",
        facecolor="#F8FAFC",
        edgecolor="#94A3B8",
        lw=2.2
    )
    ax2.add_patch(interp_box)

    ax2.text(box_x + 0.03, 0.450, "[Physical Interpretation of Stochastic Matrices & Payoffs]", fontsize=14, fontweight='bold', color='#0F172A')

    items = [
        ("• Matrix Q (15×15):", "Observed assist-network player transition matrix: P(Passer -> Receiver)"),
        ("• Matrix B (15×15):", "Absorbing transition matrix into 14 spatial zones + 1 Turnover terminal state"),
        ("• Vector g (15×1):", "Absorbing expected payoff: g = [EV_Zone1, ..., EV_Zone14, g_TO = 0.0]ᵀ"),
        ("• Matrix N = (I-Q)⁻¹:", "Fundamental matrix: Expected transient assist network passing visits"),
        ("• Vector v (15×1):", "Closed-form Expected Shot Value (ESV) starting from each player")
    ]

    curr_y = 0.408
    for header, desc in items:
        ax2.text(box_x + 0.03, curr_y, header, fontsize=12.5, fontweight='bold', color='#1D4ED8')
        ax2.text(box_x + 0.03, curr_y - 0.033, desc, fontsize=11.2, color='#1E293B', fontweight='600')
        curr_y -= 0.075

    plt.tight_layout()
    plt.savefig(output_path, dpi=300, facecolor='#FFFFFF', bbox_inches='tight')
    plt.close()
    print(f"Generated upgraded Figure 2 diagram with perfectly contained text: {output_path}")

if __name__ == "__main__":
    out_paths = [
        r"C:\Users\温沐錦\OneDrive\桌面\888\markov_model_architecture.png",
        r"C:\Users\温沐錦\OneDrive\桌面\NBA_Markov_Professor_Package\Figures_WhiteTheme\Fig2_Markov_Model_Architecture.png",
        r"C:\Users\温沐錦\OneDrive\桌面\NBA_Markov_Professor_Package\markov_model_architecture.png",
        r"C:\Users\温沐錦\OneDrive\桌面\NBA_Markov_Project\markov_model_architecture.png",
        r"C:\Users\温沐錦\OneDrive\桌面\NBA_Markov_Project\02_All_Figures\markov_model_architecture.png"
    ]
    for p in out_paths:
        target_dir = os.path.dirname(p)
        if not os.path.exists(target_dir):
            os.makedirs(target_dir, exist_ok=True)
        create_markov_diagram(p)
