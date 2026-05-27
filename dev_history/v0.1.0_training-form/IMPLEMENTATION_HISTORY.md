# Implementation History: Training Form ATL / CTL / TSB

Date: 2026-05-27
Status: implemented, awaiting approval-loop finalization

## Summary

Implemented the approved training-form feature as one cohesive batch:

- added pure ATL/CTL/TSB time-series calculation with warmup and public rounding contract;
- added analytics service method and `GET /api/v1/analytics/training-form`;
- added backend unit/integration tests;
- added frontend API types, `/training` page, route, navigation, and Playwright E2E coverage;
- updated README and OpenSpec specs.

## Legacy Convergence

Legacy retention budget remained zero. This feature is additive; no old production path was superseded or retained as a fallback, shim, feature flag, duplicate route, old config, old export, or old test path.

## Data Processing Efficiency

The implementation follows the approved O(activities + days) approach:

- one SQLAlchemy query for activities from `window_start - TRAINING_FORM_WARMUP_DAYS`;
- one in-memory pass to aggregate daily load by calendar date;
- one linear EMA pass across the warmup and visible window.

No N+1 queries, per-day DB calls, repeated full-data passes, or unbounded nested scans were introduced.

## Verification

- `.venv/bin/python -m pytest` -> `83 passed`.
- `npm run build` in `src/garmin_stat/frontend` -> passed; Vite emitted only chunk-size warning.
- `npm run test:e2e` in `src/garmin_stat/frontend` -> `14 passed`.
- Browser route check for `/training` -> route rendered and showed the dedicated error state when backend API was unavailable.
