"""Order state machine per EXEC-000 sec 4.

Valid transitions:

  IDLE → SCANNING → SIGNAL_DETECTED → RISK_CHECK
    → EXECUTING → PARTIALLY_FILLED → FILLED
    → MONITORING → CLOSING → CLOSED

  EXECUTING → LEG_FAILED → CLOSED
  MONITORING → TIMEOUT → FORCE_CLOSED → CLOSED
  Any state → REJECTED (risk check failure)
"""

from __future__ import annotations

from ..models.enums import OrderStatus

_TRANSITIONS: dict[OrderStatus, set[OrderStatus]] = {
    OrderStatus.IDLE:              {OrderStatus.SCANNING},
    OrderStatus.SCANNING:          {OrderStatus.SIGNAL_DETECTED, OrderStatus.IDLE},
    OrderStatus.SIGNAL_DETECTED:   {OrderStatus.RISK_CHECK},
    OrderStatus.RISK_CHECK:        {OrderStatus.EXECUTING, OrderStatus.REJECTED},
    OrderStatus.EXECUTING:         {OrderStatus.PARTIALLY_FILLED, OrderStatus.FILLED, OrderStatus.LEG_FAILED},
    OrderStatus.PARTIALLY_FILLED:  {OrderStatus.FILLED, OrderStatus.LEG_FAILED, OrderStatus.CLOSING},
    OrderStatus.FILLED:            {OrderStatus.MONITORING},
    OrderStatus.MONITORING:        {OrderStatus.CLOSING, OrderStatus.TIMEOUT, OrderStatus.FORCE_CLOSED},
    OrderStatus.CLOSING:           {OrderStatus.CLOSED, OrderStatus.FORCE_CLOSED},
    OrderStatus.LEG_FAILED:        {OrderStatus.CLOSED},
    OrderStatus.TIMEOUT:           {OrderStatus.FORCE_CLOSED},
    OrderStatus.FORCE_CLOSED:      {OrderStatus.CLOSED},
    OrderStatus.CLOSED:            set(),
    OrderStatus.REJECTED:          {OrderStatus.CLOSED, OrderStatus.IDLE},
}


class InvalidTransitionError(Exception):
    pass


class OrderStateMachine:
    __slots__ = ("current",)

    def __init__(self, current: OrderStatus = OrderStatus.IDLE):
        self.current = current

    def transition(self, target: OrderStatus) -> None:
        allowed = _TRANSITIONS.get(self.current, set())
        if target not in allowed:
            raise InvalidTransitionError(
                f"Cannot transition from {self.current.value} to {target.value}"
            )
        self.current = target
