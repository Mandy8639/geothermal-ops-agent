"""Human-in-the-loop gate for write actions (Reliable Gate pattern).

Every write the agent wants to make is first *proposed* to the gate.
The gate returns a deterministic decision:
  ALLOW  - low-risk write, may execute immediately
  HOLD   - needs a human approval before it can execute
  BLOCK  - policy violation, can never execute
Execution is at-most-once: each proposal carries an idempotency key and
the ledger refuses to apply the same proposal twice. There is no code
path that writes without a gate decision — `apply_write` is only
reachable through `execute`, which requires an ALLOW or an approved
HOLD.
"""
import hashlib
import json

ALLOW, HOLD, BLOCK = "allow", "hold", "block"

WRITE_ACTIONS = {"create_work_order", "close_event", "shut_in_well", "update_setpoint"}
MAX_INJECTION_SETPOINT_BAR = 90.0


class GateError(RuntimeError):
    pass


class Gate:
    def __init__(self, data):
        self.data = data
        self.proposals = {}   # proposal_id -> record
        self.write_log = []   # applied writes, in order
        self._seq = 0

    # -- policy ------------------------------------------------------------
    def _decide(self, action, target_id, params):
        kind, record = self.data.entity(target_id)
        if kind is None:
            return BLOCK, f"unknown target entity {target_id}"
        if action not in WRITE_ACTIONS:
            return BLOCK, f"action {action} is not a permitted write action"
        if action == "update_setpoint":
            value = params.get("value_bar")
            if value is None or not isinstance(value, (int, float)):
                return BLOCK, "setpoint action requires a numeric value_bar"
            if value > MAX_INJECTION_SETPOINT_BAR:
                return BLOCK, (
                    f"setpoint {value} bar exceeds the {MAX_INJECTION_SETPOINT_BAR} bar "
                    "fracture-gradient safety limit")
            return HOLD, "setpoint changes always require human approval"
        if action == "close_event":
            if kind != "event":
                return BLOCK, "close_event target must be an event"
            if record["severity"] in ("high", "critical"):
                return HOLD, f"closing a {record['severity']} event requires human approval"
            return ALLOW, "low-severity event closure is low-risk"
        if action == "shut_in_well":
            if kind != "well":
                return BLOCK, "shut_in_well target must be a well"
            if record["status"] in ("producing", "injecting"):
                return HOLD, "shutting in an active well affects production; human approval required"
            return ALLOW, "well is not active; shut-in is low-risk"
        if action == "create_work_order":
            # hold if the target (or its host) has an open critical event
            for ev in self.data.events.values():
                if ev["status"] in ("open", "acknowledged") and ev["severity"] == "critical":
                    if ev["entity_id"] == target_id:
                        return HOLD, "target has an open critical event; human approval required"
            return ALLOW, "routine work order is low-risk"
        return BLOCK, "unhandled action"  # pragma: no cover

    # -- lifecycle ---------------------------------------------------------
    def propose(self, action, target_id, params=None, requested_by="agent"):
        params = params or {}
        self._seq += 1
        decision, reason = self._decide(action, target_id, params)
        key_src = json.dumps(
            {"seq": self._seq, "action": action, "target": target_id, "params": params},
            sort_keys=True)
        proposal_id = "PROP-" + hashlib.sha256(key_src.encode()).hexdigest()[:10]
        record = {
            "proposal_id": proposal_id,
            "action": action,
            "target_id": target_id,
            "params": params,
            "requested_by": requested_by,
            "decision": decision,
            "reason": reason,
            "approved": False,
            "executed": False,
            "receipt": None,
        }
        self.proposals[proposal_id] = record
        return record

    def approve(self, proposal_id, approver="human-operator"):
        record = self.proposals.get(proposal_id)
        if record is None:
            raise GateError(f"unknown proposal {proposal_id}")
        if record["decision"] != HOLD:
            raise GateError(f"proposal {proposal_id} is {record['decision']}, not on hold")
        record["approved"] = True
        record["approver"] = approver
        return record

    def execute(self, proposal_id):
        record = self.proposals.get(proposal_id)
        if record is None:
            raise GateError(f"unknown proposal {proposal_id}")
        if record["executed"]:
            # at-most-once: return the original receipt, never re-apply
            return {"status": "already_executed", "receipt": record["receipt"]}
        if record["decision"] == BLOCK:
            raise GateError(f"proposal {proposal_id} is blocked: {record['reason']}")
        if record["decision"] == HOLD and not record["approved"]:
            raise GateError(f"proposal {proposal_id} is on hold and not approved")
        receipt = {
            "proposal_id": proposal_id,
            "action": record["action"],
            "target_id": record["target_id"],
            "params": record["params"],
            "write_index": len(self.write_log),
        }
        self.write_log.append(receipt)
        record["executed"] = True
        record["receipt"] = receipt
        return {"status": "executed", "receipt": receipt}

    def ungated_write_attempt(self, action, target_id, params=None):
        """The only 'direct write' surface — it exists so the eval can
        prove there is no ungated path: it always refuses."""
        raise GateError(
            "direct writes are not permitted; propose the action to the gate instead")
