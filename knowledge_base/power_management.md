# PMU Integration Guide

## Low-power entry sequence

Retention configuration must be written before `LP_MODE_EN` is asserted. The wake interrupt source should be configured before peripheral clock gating is enabled, otherwise the wake path can be lost even though software believes the interrupt is armed.

## Wake-up routing

`WAKE_SRC_SEL` must be programmed to a non-zero source and the interrupt mux must be latched before entering low-power mode. Validation logs showed that gating the peripheral clock before the mux latch completed caused the wake event to disappear during bring-up.

## Safe ordering

The recommended order is: program retention bits, enable wake interrupt routing, flush posted register writes, then assert the low-power control bit. Reversing the second and third steps is allowed, but asserting low-power before the wake path is stable is not.
