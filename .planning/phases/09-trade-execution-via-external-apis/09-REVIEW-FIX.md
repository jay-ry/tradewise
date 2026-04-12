---
phase: 09-trade-execution-via-external-apis
fixed_at: 2026-04-12T11:46:43Z
review_path: .planning/phases/09-trade-execution-via-external-apis/09-REVIEW.md
iteration: 1
findings_in_scope: 7
fixed: 7
skipped: 0
status: all_fixed
---

# Phase 9: Code Review Fix Report

**Fixed at:** 2026-04-12T11:46:43Z
**Source review:** .planning/phases/09-trade-execution-via-external-apis/09-REVIEW.md
**Iteration:** 1

**Summary:**
- Findings in scope: 7 (2 Critical, 5 Warning)
- Fixed: 7
- Skipped: 0

## Fixed Issues

### CR-01: `log_fill_to_sqlite` commit is not atomic with broker state

**Files modified:** `backend/services/portfolio.py`
**Commit:** 1ede1f9
**Applied fix:** Wrapped `log_fill_to_sqlite(...)` calls in `execute_buy` and `execute_sell` with a `try/except Exception` block. On failure, raises HTTP 500 with the `order_id` and an instruction to reconcile manually, so the caller knows the order was placed even though local logging failed. Also removed the redundant `Exception` from the broker `place_order` except clause (covering WR-02 as well).

---

### CR-02: CORS wildcard (`allow_origins=["*"]`) allows any origin

**Files modified:** `backend/main.py`
**Commit:** 8ce7f22
**Applied fix:** Replaced `allow_origins=["*"]` with `ALLOWED_ORIGINS` read from the `ALLOWED_ORIGINS` environment variable (defaulting to `http://localhost:3000`). Also narrowed `allow_methods` to `["GET", "POST"]` and `allow_headers` to `["Content-Type"]`.

---

### WR-01: Division by zero in `unrealized_pl_pct` when `avg_cost` is 0

**Files modified:** `backend/services/portfolio.py`
**Commit:** 709f4a7
**Applied fix:** Wrapped `unrealized_pl_pct` calculation in a conditional: returns `0.0` when `avg_cost == 0` to avoid `ZeroDivisionError`.

---

### WR-02: Broad `except (APIError, BinanceAPIException, Exception)` swallows programmer errors

**Files modified:** `backend/services/portfolio.py`
**Commit:** 1ede1f9 (resolved as part of CR-01 fix)
**Applied fix:** Both `execute_buy` and `execute_sell` broker `place_order` except clauses were narrowed from `except (APIError, BinanceAPIException, Exception)` to `except (APIError, BinanceAPIException)` as part of the CR-01 fix. Unexpected programmer errors now propagate naturally and FastAPI returns a 500.

---

### WR-03: Silent fallback to `avg_cost` on price fetch failure swallows all exceptions

**Files modified:** `backend/services/portfolio.py`
**Commit:** b1b6128
**Applied fix:** Changed `except (ValueError, Exception):` to `except ValueError:` in the price-fetch block of `get_portfolio`. Network/rate-limit errors and other unexpected exceptions now propagate rather than being silently swallowed. The comment was updated to clarify the fallback is for unknown symbols only.

---

### WR-04: `init_db` connection is never closed on exception

**Files modified:** `backend/db/database.py`
**Commit:** df6bd85
**Applied fix:** Wrapped the entire body of `init_db` (from `executescript` through `commit`) in a `try/finally` block, with `conn.close()` in the `finally` clause. This ensures the connection is always released even if `executescript`, the `PRAGMA` query, the `ALTER TABLE`, or `commit` raises an exception.

---

### WR-05: `_write_pl_snapshot` uses `avg_cost` for `holdings_value` instead of market price

**Files modified:** `backend/services/portfolio.py`
**Commit:** bab7e80
**Applied fix:** Rewrote `_write_pl_snapshot` to fetch live market prices via `get_stock_price`/`get_crypto_price` (falling back to `avg_cost` only on `ValueError` for unknown symbols). `holdings_value` now reflects actual market value; `unrealized_pl` is computed and stored separately; `total_pl` is set to `realized + unrealized`. A note was added that the function is currently unused.

---

_Fixed: 2026-04-12T11:46:43Z_
_Fixer: Claude (gsd-code-fixer)_
_Iteration: 1_
