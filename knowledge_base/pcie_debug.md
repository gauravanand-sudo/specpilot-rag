# PCIe PHY Debug Guide

## Recovery.RcvrLock failures

If LTSSM remains in `Recovery.RcvrLock` after equalization appears complete, the first checks should be lane-level preset propagation, receiver confirmation timeout, and margin mismatch across lanes. The equalization phase may report success while the receiver lock confirmation still fails to converge.

## Recommended debug sequence

Check the lane coefficient history, verify the final preset actually reached the PHY registers, and compare lock counters per lane. A single lane with stale presets can keep the link in recovery even when the aggregate equalization status bit looks healthy.

## Lab note

Validation captured intermittent stalls where equalization completed but the receiver lock confirmation window expired before all lanes converged. The issue was eventually traced to a preset mismatch between lanes two and three during retraining.
