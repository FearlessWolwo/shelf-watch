# ShelfWatch User Workflows

This document describes the core user workflows and error-handling/recovery flows in ShelfWatch.

---

## Workflow 1: User Registration, Login, and Product Creation

1. **Register**: A warehouse worker navigates to `/register`, enters a unique alphanumeric `username` (>= 3 chars), `display_name` (>= 3 English alphabet characters), and `password` (>= 6 chars), and submits the form.
2. **Login**: On success, the user is redirected to `/login`, enters their credentials, and receives an HTTP-only signed session cookie (`shelfwatch_session`), redirecting to `/products`.
3. **Create Product**: From the menubar (`Products -> Create product`), the user navigates to `/products/new`, enters `name`, unique `code`, `available_count`, and `critical_low_stock_amount` (`available_count > critical_low_stock_amount >= 0`), and submits.
4. **Verify**: The user is redirected to `/products` where the new product appears in the list.

---

## Workflow 2: Stock Management and Alert Lifecycle

1. **Open Stock Manager**: On `/products`, the user clicks a product row to open `/products/{id}/stock`.
2. **Restock**: The user selects `Add to stock`, enters a positive integer amount, and saves.
   - `available_count` increases.
   - A positive `StockMovement` is logged.
   - Any existing active alert on the product is deactivated, and a `Recently Restocked` alert is created (scheduled for automatic deactivation after 5 minutes).
3. **Critical Low Stock**: Later, the user removes stock such that `available_count <= critical_low_stock_amount`.
   - The `Recently Restocked` alert is deactivated and a `Critical Low` alert is created.
4. **Alert Navigation**: On `/alerts`, the user sees all active alerts. Clicking an alert row redirects to `/products?q=<product_name>` with the product name pre-filled in the search box.

---

## Workflow 3: Daily Statistics Rebuild and Spreadsheet Export

1. **Open Statistics**: From the menubar, the user navigates to `/statistics`.
2. **Select Date Range**: The user enters `From` and `To` dates (`From <= To`) and clicks `Export`.
3. **Rebuild & Export**:
   - Missing days in `[From, To]` (days without a `Statistics` row or where `created_at.date() <= date`) are aggregated from `StockMovement` records.
   - The aggregated rows are sent to the File microservice (`POST /export/statistics`), which returns a downloadable CSV spreadsheet (`statistics_<from>_to_<to>.csv`).

---

## Workflow 4 (Error-Handling & Recovery): Validation and Service Recovery

1. **Insufficient Stock Removal**:
   - In `/products/{id}/stock`, a user attempts to remove more units than `available_count`.
   - **Behavior**: The request returns `400 Bad Request`, displays a red inline error (`Cannot remove more than the available count.`) below the `Amount` field, and preserves both `operation` and `amount` inputs.
   - **Recovery**: The user adjusts the amount to `<= available_count` and resubmits; the movement succeeds.
2. **Invalid Date Range / File Service Unavailable**:
   - In `/statistics/export`, if `From > To`, the form returns `400 Bad Request` with a red error below `From` while preserving both dates.
   - If the File microservice is unreachable, the app returns `503 Service Unavailable` with a clear error message (`File service is currently unavailable.`) and preserves the selected date range so the user can retry once the service recovers.
