"""Launch artillery support using the caller's observed or last reported target."""

import math

from .objectives import request_support
from .reinforcements import EVEN_FORCE_RATIO


def update(match, sender, smoke_recipient=None):
    """Call immediate artillery fire during an equal or losing engagement."""
    from .ai import (_entity_combat_force, _fire_support_shot, _fire_suppressed,
                     _known_targets, _notify_player_support_request)
    from .radar import contact_details, contact_position
    from .ambush import waiting

    previous = [
        request for squad in sender.team.squadsList for request in squad.supportRequests
        if request.kind == "Artillery" and request.sender is sender and request.status(match) == "Active"
    ]
    contacts = list(dict.fromkeys(target for mech in sender.mechList for target in _known_targets(mech)))
    local = [target for target in contacts if math.dist(
        sender.squadLead.pos, contact_position(sender.squadLead, target)) <= max(20, sender.squadLead.visPower)] if sender.squadLead else []
    equal_force = bool(local) and sum(_entity_combat_force(target) for target in local) >= sender.combatForce * EVEN_FORCE_RATIO
    assessment = sender.engagementAssessment
    continuing = bool(previous) and not contacts and assessment == "unassessed"
    wanted = (sender.inCombat and sender.squadLead is not None and assessment != "favorable"
              and sender.combatPosture not in {"stealth", "hold_fire"} and not waiting(sender)
              and (assessment in {"unclear", "unfavorable"} or equal_force or continuing))
    target, position, label = None, None, "last reported enemy contact"
    if wanted and contacts:
        target = max(local or contacts, key=_entity_combat_force)
        detail = contact_details(sender.squadLead, match, target)
        position, label = tuple(detail["position"]), detail["classification"]
    elif wanted and previous:
        latest = max(previous, key=lambda item: item.round)
        target, position = latest.target, latest.position

    fired = set()
    for recipient in sender.team.squadsList:
        prior = next((item for item in recipient.supportRequests
                      if item.kind == "Artillery" and item.sender is sender
                      and item.status(match) == "Active"), None)
        if position is None:
            if prior is not None:
                prior.dismissed = True
            continue
        if (recipient is smoke_recipient or recipient.fleeOrdered or recipient.avoidContact
                or _fire_suppressed(recipient)):
            continue

        # A lost contact supplies only its saved coordinates. The target
        # reference still identifies the request, even after unseen removal.
        observed_target = target if contacts else None
        available = False
        for mech in list(recipient.mechList):
            if _fire_support_shot(match, mech, target=observed_target, position=position,
                                  launch=not recipient.playerControlled):
                available = True
                if not recipient.playerControlled:
                    fired.add(mech)
        if not available:
            continue
        if prior is not None and prior.target is not target:
            prior.dismissed = True
        request_support(match, sender, recipient, "Artillery", position,
                        f"Ongoing equal/losing engagement. Target: {label}.", target)
        if prior is None:
            _notify_player_support_request(match, recipient, f"Artillery request from {sender.name} squad: engage {label}.")
    return fired
