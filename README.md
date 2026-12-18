# Clinic Operations Hub (demo)

A small Streamlit app that turns three registers into management reports:

1. **Daily report** - OPD patients, IPD admissions, patients in house, revenue by department and payment mode, with an Excel download.
2. **Doctor insights** - revenue per doctor, filtered by referral source (self, company, external doctor, internal doctor) and date range.
3. **Doctor fees** - monthly professional-fee statement with an editable sharing % per doctor.

**All data is synthetic.** It is produced by `data/generate_sample_data.py` with a fixed random seed.

## Problem
Clinic managers often rebuild the same daily and monthly reports by hand from several exported registers. This demo shows the consolidated version: load the registers once, get every report.

## Access control (role-based login)
Three roles, each higher role includes everything below it:

| Area | Staff | Manager | Admin |
|---|---|---|---|
| Daily report | yes | yes | yes |
| Doctor insights | no | yes | yes |
| Doctor fees | no | no | yes |

- Sign-in uses a role + password form (`src/auth.py`). Passwords are compared in constant time, and 5 wrong tries lock the form for 60 seconds.
- **Public demo:** the demo passwords are shown on the sign-in page so visitors can try every level.
- **Real deployment:** put passwords in Streamlit Secrets (see `.streamlit/secrets.toml.example`). The demo passwords are then ignored and hidden. Real passwords must never be committed to GitHub.
- Limits: this is simple session-based protection, fine for internal tools. For highly sensitive data use single sign-on and a hosted database with row-level permissions.

## Expected data format
Three CSV files. Sample copies are in `data/` and can be downloaded from the app sidebar.

| File | Columns |
|---|---|
| `opd_bills.csv` | date, bill_no, patient_id, patient, doctor, department, referral_source, referral_name, gross, discount, net, payment_mode |
| `ipd_admissions.csv` | admit_date, discharge_date, ipd_no, patient, doctor, department, ward, stay_days, referral_source, gross, discount, net, professional_fee |
| `doctors.csv` | doctor, department, type, share_pct |

`referral_source` must be one of SELF, COMPANY, EXTERNAL DOCTOR, INTERNAL DOCTOR. The app checks columns and number fields on upload and explains what is wrong.

## Run locally
```
pip install -r requirements.txt
python data/generate_sample_data.py   # optional, sample CSVs are included
streamlit run app.py
```

## Design decisions and limits
- Report logic lives in `src/logic.py` with no Streamlit code, so it can be tested on its own.
- OPD fee = net bill amount; IPD fee = the `professional_fee` column. Payable = fee x sharing %.
- Simplified compared with real-world exports: one clean file per register, no name-matching or fuzzy joins.
- Synthetic data is cleaner than real data, so edge cases (typos, missing doctors) are not exercised here.

## Deploy
Push to a public GitHub repo, then create an app on Streamlit Community Cloud with `app.py` as the main file.
