---
phase: 12
slug: algorithmic-trading-engine
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-04-13
---

# Phase 12 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 9.0.3 + pytest-asyncio 1.3.0 |
| **Config file** | `backend/pytest.ini` (testpaths=tests, asyncio_mode=auto) |
| **Quick run command** | `cd backend && python -m pytest tests/test_algo_engine.py tests/test_algo.py -x -q` |
| **Full suite command** | `cd backend && python -m pytest tests/ -x -q` |
| **Estimated runtime** | ~15 seconds |

---

## Sampling Rate

- **After every task commit:** Run `cd backend && python -m pytest tests/test_algo_engine.py tests/test_algo.py -x -q`
- **After every plan wave:** Run `cd backend && python -m pytest tests/ -x -q`
- **Before `/gsd-verify-work`:** Full suite must be green
- **Max feedback latency:** ~15 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-------------|--------|
| 12-01-01 | 01 | 0 | ALGO-01 | — | N/A | unit | `pytest tests/test_algo.py::test_toggle_endpoint -x` | ❌ W0 | ⬜ pending |
| 12-01-02 | 01 | 0 | ALGO-01 | — | N/A | unit (mock) | `pytest tests/test_algo_engine.py::test_tick_skipped_when_disabled -x` | ❌ W0 | ⬜ pending |
| 12-02-01 | 02 | 1 | ALGO-02 | — | N/A | unit | `pytest tests/test_algo_engine.py::test_sma_signal -x` | ❌ W0 | ⬜ pending |
| 12-02-02 | 02 | 1 | ALGO-02 | — | N/A | unit | `pytest tests/test_algo_engine.py::test_rsi_signal -x` | ❌ W0 | ⬜ pending |
| 12-02-03 | 02 | 1 | ALGO-02 | — | N/A | unit | `pytest tests/test_algo_engine.py::test_grid_signal -x` | ❌ W0 | ⬜ pending |
| 12-03-01 | 03 | 1 | ALGO-03 | — | N/A | unit (mock) | `pytest tests/test_algo_engine.py::test_tick_calls_execute_buy -x` | ❌ W0 | ⬜ pending |
| 12-03-02 | 03 | 1 | ALGO-03 | — | N/A | unit | `pytest tests/test_algo_engine.py::test_tick_no_signal -x` | ❌ W0 | ⬜ pending |
| 12-04-01 | 04 | 2 | ALGO-04 | — | N/A | unit | `pytest tests/test_algo.py::test_status_fields -x` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `tests/test_algo_engine.py` — stubs for ALGO-02, ALGO-03 strategy unit tests
- [ ] `tests/test_algo.py` — stubs for ALGO-01, ALGO-04 endpoint tests
- [ ] `backend/tests/conftest.py` update — add `algo_config` table to `_SCHEMA_SQL` in-memory fixture

*(conftest.py `_SCHEMA_SQL` must be updated to include algo_config table or algo endpoint tests will fail with "no such table")*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Engine places real trade when enabled in live mode | ALGO-03 | Requires live broker connection | Toggle engine on with TRADING_MODE=live, verify order appears in broker |
| Toggling off halts in-flight orders | ALGO-01 | Timing-dependent | Enable engine, immediately toggle off within same tick window, confirm no extra order |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 15s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
