"""Illustrative yearly revenue model for Remise. Change the assumptions and run: python docs/model.py"""

IMPORTS = 27.6e9      # annual US imports under the September 2026 countertariffs (The Hub, Oct 2026)
AVG_RATE = 0.25       # surtax rates are 15%, 25% or 50%; 25% used as an average

SCENARIOS = {
    #        share of surtax paid, share eligible but unclaimed, our market share, fee
    "low":  (0.40, 0.10, 0.01, 0.20),
    "base": (0.50, 0.15, 0.03, 0.22),
    "high": (0.60, 0.20, 0.06, 0.25),
}


def run() -> dict[str, float]:
    gross = IMPORTS * AVG_RATE
    out = {}
    for name, (paid, missed, share, fee) in SCENARIOS.items():
        unclaimed = gross * paid * missed
        revenue = unclaimed * share * fee
        out[name] = revenue
        print(f"{name:5} surtax paid ${gross * paid / 1e9:5.2f}B | unclaimed ${unclaimed / 1e6:6.0f}M | "
              f"we recover ${unclaimed * share / 1e6:5.1f}M | revenue ${revenue / 1e6:5.2f}M")
    return out


if __name__ == "__main__":
    run()
