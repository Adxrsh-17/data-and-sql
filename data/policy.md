# Corporate Travel & Expense Reimbursement Policy (v1)

All employee expense claims are evaluated against the numbered rules below. When multiple rules apply, stricter eligibility, documentation, or duplicate-prevention rules take precedence.

## R01 [meal]: Daily Meal Cap
Meals (breakfast, lunch, dinner, snacks) are reimbursed up to a combined maximum of **₹800 per employee per calendar day** across all meal bills submitted for that date. Any meal claim pushing the employee's daily total above ₹800 is rejected.

## R02 [cab]: Cab & Local Ride Eligibility
Local cab, taxi, or ride-share expenses are reimbursed **only** for trips taken after **9:00 PM (21:00)**, before **6:00 AM (06:00)**, or for direct **airport/railway-station transfers**. Daytime local rides between offices or malls are rejected.

## R03 [hotel]: Hotel Per-Night Cap & Prior Approval
Hotel accommodation up to **₹4,000 per night** is eligible for reimbursement on approved outstation business trips. Hotel bills exceeding ₹4,000 per night require explicit **prior manager approval**; without documented prior approval, the claim is held for more information.

## R04 [train]: Train Travel Class Eligibility
Train travel is reimbursed for **Sleeper (SL), 3A, 2A, or Chair Car (CC)** tickets on approved business trips. First Class (1A) or Executive Chair Car (EC) requires L3+ grade or prior manager approval; otherwise it is rejected.

## R05 [documentation]: Mandatory Bill Fields & Clarity
Every bill must clearly show the **vendor name, bill number, bill date, and total amount**. Bills with missing critical fields, illegible scans, or conflicting/unclear totals cannot be approved and must be marked **needs_more_info**.

## R06 [duplicate]: Duplicate Bill Prevention
Submitting the same bill more than once—matched by `(vendor, bill_number, bill_date, amount)` or identical file hash—is strictly prohibited and must be **rejected**.

## R07 [general]: Travel Date Alignment
Expense bill dates must fall within the approved `travel_start` to `travel_end` window on the claim form (with a ±1 day grace window only for airport/train transit). Bills outside the trip window are rejected.

## R08 [meal]: Alcohol & Non-Business Items
Alcohol, tobacco, and personal entertainment charges are never reimbursable. Any meal bill containing alcohol line items is rejected.

## R09 [general]: GST Invoice Compliance
Bills above **₹500** from registered vendors should include a valid 15-character **GSTIN**. If a bill above ₹500 lacks a GSTIN and is not an exempt local auto/cab receipt, flag as **needs_more_info**.

## R10 [general]: Client-Site & Trip Purpose Validity
Expenses must align with a valid business `trip_purpose` (e.g., client visit, conference, audit, site deployment). Personal trips or blank/vague purposes are rejected.
