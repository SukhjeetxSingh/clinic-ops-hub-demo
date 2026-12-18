"""Generate small, fully synthetic registers for the demo (no real people, companies or organisations).

Run:  python data/generate_sample_data.py
Writes: data/opd_bills.csv, data/ipd_admissions.csv, data/doctors.csv
"""
import random
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
DAYS = 21                      # three weeks keeps the demo light
END = date(2026, 11, 30)       # fixed so the demo always opens on the same data
OUT = Path(__file__).parent

FIRST = ["Aarav", "Diya", "Kabir", "Meera", "Rohan", "Isha", "Vihaan", "Anaya", "Arjun", "Sara",
         "Dev", "Tara", "Neel", "Riya", "Kian", "Zoya", "Yash", "Mira", "Om", "Nia"]
LAST = ["Patel", "Shah", "Mehta", "Desai", "Joshi", "Nair", "Kapoor", "Rao", "Iyer", "Bose",
        "Khan", "Gill", "Sethi", "Menon", "Pillai", "Verma"]

DOCTORS = [  # name, department, type, sharing % of professional fee
    ("Dr. A. Consultant", "General Medicine", "Full time", 0),
    ("Dr. B. Consultant", "Orthopaedics", "Full time", 0),
    ("Dr. C. Consultant", "Paediatrics", "Full time", 0),
    ("Dr. D. Visiting", "Cardiology", "Visiting", 80),
    ("Dr. E. Visiting", "ENT", "Visiting", 80),
    ("Dr. F. Visiting", "Gynaecology", "Visiting", 75),
    ("Dr. G. Visiting", "Dermatology", "Visiting", 70),
    ("Dr. H. Visiting", "Surgery", "Visiting", 80),
]
COMPANIES = ["Company A", "Company B", "Company C", "Company D"]
SOURCES = ["SELF", "COMPANY", "EXTERNAL DOCTOR", "INTERNAL DOCTOR"]
SOURCE_P = [0.55, 0.20, 0.15, 0.10]
OPD_FEE = {"General Medicine": 400, "Orthopaedics": 600, "Paediatrics": 400, "Cardiology": 900,
           "ENT": 600, "Gynaecology": 700, "Dermatology": 600, "Surgery": 800}
WARDS = {"General": 2500, "Semi-private": 4500, "Private": 7000, "ICU": 12000}


def fake_name(rng):
    return f"{rng.choice(FIRST)} {rng.choice(LAST)}"


def main():
    rng = random.Random(SEED)
    nrng = np.random.default_rng(SEED)
    docs = pd.DataFrame(DOCTORS, columns=["doctor", "department", "type", "share_pct"])
    docs.to_csv(OUT / "doctors.csv", index=False)

    opd, ipd = [], []
    bill = 1000
    adm = 500
    for i in range(DAYS):
        d = END - timedelta(days=DAYS - 1 - i)
        weekend = d.weekday() == 6
        n_opd = rng.randint(14, 22) if not weekend else rng.randint(5, 9)
        for _ in range(n_opd):
            bill += 1
            doc = rng.choice(DOCTORS)
            src = nrng.choice(SOURCES, p=SOURCE_P)
            gross = OPD_FEE[doc[1]] + rng.choice([0, 0, 150, 300, 500])
            disc = 0 if src == "SELF" else int(gross * rng.choice([0, 0.05, 0.10]))
            opd.append(dict(date=d, bill_no=f"OPD-{bill}", patient_id=f"P-{rng.randint(1000, 1400)}",
                            patient=fake_name(rng), doctor=doc[0], department=doc[1],
                            referral_source=src,
                            referral_name=rng.choice(COMPANIES) if src == "COMPANY" else
                            (f"Ext. Dr. {rng.choice('XYZ')}" if src == "EXTERNAL DOCTOR" else ""),
                            gross=gross, discount=disc, net=gross - disc,
                            payment_mode=rng.choice(["Cash", "UPI", "Card", "Credit"])))
        for _ in range(rng.randint(1, 3)):
            adm += 1
            doc = rng.choice(DOCTORS)
            ward = rng.choice(list(WARDS))
            stay = rng.randint(1, 5)
            src = nrng.choice(SOURCES, p=SOURCE_P)
            gross = WARDS[ward] * stay + rng.randint(5, 40) * 1000
            disc = int(gross * rng.choice([0, 0, 0.05, 0.10]))
            ipd.append(dict(admit_date=d, discharge_date=d + timedelta(days=stay),
                            ipd_no=f"IPD-{adm}", patient=fake_name(rng), doctor=doc[0],
                            department=doc[1], ward=ward, stay_days=stay, referral_source=src,
                            gross=gross, discount=disc, net=gross - disc,
                            professional_fee=int((gross - disc) * rng.choice([0.15, 0.20, 0.25]))))
    pd.DataFrame(opd).to_csv(OUT / "opd_bills.csv", index=False)
    pd.DataFrame(ipd).to_csv(OUT / "ipd_admissions.csv", index=False)
    print(f"OPD rows: {len(opd)}, IPD rows: {len(ipd)}")


if __name__ == "__main__":
    main()
