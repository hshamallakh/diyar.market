"""Egyptian built real-estate tax (Law 196/2008 as amended in 2026).

Source: Ministry of Finance guide (Oct 2026). Estimates only — the Real Estate
Tax Authority sets the official market value.
"""
from decimal import Decimal as D

CAPITAL_PCT = D("0.60")
RENTAL_PCT = D("0.03")
DED_RES, DED_NON = D("0.30"), D("0.32")
RATE = D("0.10")
PRIMARY_THRESHOLD, NONRES_THRESHOLD = D(100000), D(1200)
DISC_RES, DISC_NON = D("0.25"), D("0.10")


def calc(market_value, residential=True, primary=False, on_time=True):
    mv = D(market_value or 0)
    capital = mv * CAPITAL_PCT
    rental = capital * RENTAL_PCT
    ded = rental * (DED_RES if residential else DED_NON)
    net = rental - ded
    threshold = (PRIMARY_THRESHOLD if primary else D(0)) if residential else NONRES_THRESHOLD
    taxable = max(D(0), net - threshold)
    gross = taxable * RATE
    disc = gross * (DISC_RES if residential else DISC_NON) if on_time else D(0)
    annual = gross - disc
    return {"market_value": mv, "capital": capital, "rental": rental, "deduction": ded, "net": net,
            "threshold": threshold, "taxable": taxable, "gross": gross, "discount": disc, "annual": annual,
            "half": annual / 2, "cycle": annual * 5, "residential": residential,
            "deduction_pct": int((DED_RES if residential else DED_NON) * 100)}
