---
title: Analog Scaler
---

Scales a sensor value from one range to another.

## Features

- UI configuration
- Live updates (no polling)
- Auto unit/device_class detection
- Clamp protection

## Range limits

Each input and output minimum or maximum can use a numeric value or any entity with a numeric state. Select an optional entity alongside a limit to use its current state instead of the numeric value; clear the entity selection to use the numeric value again. Existing configurations continue to use their numeric values.

The result updates when the source or a selected limit entity changes. If a selected entity is missing, unavailable, or non-numeric, or a dynamic input minimum equals its maximum, the result is unknown until the values are valid again.

## Example

0–27648 → 0–100%
