# Infracore Mobile (Frappe app)

Backend for the [Infracore Site Android app](https://github.com/sanvidhi-git/infracore-expense-mobile-app). Frappe / ERPNext / HRMS **v16**.

## What it adds

- **Site Work Update** (submittable doctype): one entry per site, shift and activity. Date, shift, project (work order), site / chainage, machine (Equipment Unit) and cost centre, GPS, activity, quantity + UOM (default Meter), pipe size, soil type, hour meter start/end → machine hours, diesel litres, manpower, work done, hindrances, and a photos table.
- **Infracore Mobile Settings** (single): default company, which projects the app shows, auto-submit, photo rules, minimum app version and APK link.
- Custom fields on **Expense Claim**: `infracore_client_ref` (hidden, makes app retries safe) and `infracore_source`.
- Whitelisted API used by the app (all need a logged-in user):

| Method | Verb | Purpose |
| --- | --- | --- |
| `infracore_mobile.api.session.ping` | GET | Session check |
| `infracore_mobile.api.session.bootstrap` | GET | User, employee, company, projects, equipment, expense types, settings, CSRF token |
| `infracore_mobile.api.work_update.submit` | POST multipart | `data` JSON + `photo_0..n` files; creates and (by default) submits a Site Work Update |
| `infracore_mobile.api.work_update.get_list` | GET | Own updates, or everyone's (`mine=0`) as far as the user's permissions allow |
| `infracore_mobile.api.work_update.get` | GET | One update with photos |
| `infracore_mobile.api.work_update.project_summary` | GET | Totals per activity for a project |
| `infracore_mobile.api.expense.submit` | POST multipart | `data` JSON + `receipt_<line>_<n>` files; creates a **draft** Expense Claim for the caller's own Employee |
| `infracore_mobile.api.expense.get_list` / `get` | GET | Own claims / one claim with receipts |
| `infracore_mobile.api.expense.pending_approvals` | GET | Draft claims where the caller is the expense approver |
| `infracore_mobile.api.expense.act` | POST | Approve (with optional sanctioned amounts) or reject, then submit, with the approver's own permissions |

Rules enforced on the server: the project must be an open project of the user's company (optionally only projects where the user is a member), equipment must belong to that company, expense types must have an account for that company, amounts must be positive, dates can't be in the future, files must be images or PDF up to 10 MB. Expense rows get the cost centre of the machine, else the project, else the company default.

## Install

```bash
cd ~/frappe-bench
bench get-app https://github.com/sanvidhi-git/infra-core-expense-frappe-app
bench --site crystal.sanvidhierp.in install-app infracore_mobile
bench --site crystal.sanvidhierp.in migrate
```

Then open **Infracore Mobile Settings** and set *Default Company* to *Infracore Pvt Ltd*.

### Before the first expense claim is approved

- Set **Default Payable Account for Expense Claims** on the company (Infracore Pvt Ltd has none yet), otherwise submitting an approved claim fails.
- Create **Employee** records for site staff with *User ID* and *Expense Approver* set.

## Development

```bash
ruff check . && ruff format --check .
bench --site test_site run-tests --app infracore_mobile
```
