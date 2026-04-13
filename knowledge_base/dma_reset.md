# DMA Programmer Guide

## Reset requirements

Before restarting the DMA path after reset, software must invalidate or drain any pending descriptors, reset descriptor ownership bits, and wait until `CH_IDLE` is observed. Re-enabling descriptor fetch too early can expose one stale descriptor to hardware.

## Queue restart

The `START` command should only be issued after the ownership bits are cleared and the idle indication has propagated through the channel control logic. Earlier restart attempts can race with the tail update and leave the queue in a partially reset state.

## Errata summary

One silicon erratum showed that a stale descriptor remained visible if software asserted `START` before the idle indication settled. The workaround was to poll the idle flag and add a short barrier before the restart write.
