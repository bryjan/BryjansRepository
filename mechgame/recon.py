"""Unknown-source evasion and search based on shared contact evidence."""

from dataclasses import dataclass
import math

from .coordinates import nesw_direction
from .radar import can_send_team_data


@dataclass
class SoundContact:
    weapon: str
    direction: str
    position: tuple
    round: int


def record_bearing(match, listener, direction, kind, distance):
    """Share a broad search area derived from a coarse bearing and assumed range."""
    dx = int("East" in direction) - int("West" in direction)
    dy = int("North" in direction) - int("South" in direction)
    length = math.hypot(dx, dy) or 1
    position = (max(1, min(match.mapWidth - 2, round(listener.pos[0] + dx * distance / length))),
                max(1, min(match.mapHeight - 2, round(listener.pos[1] + dy * distance / length))))
    if can_send_team_data(listener):
        team = listener.team
        if team.presence.record((kind, tuple(listener.pos), direction), position,
                                match.matchRound, 30, uncertainty=8):
            listener.squad.investigationPlannedRound = -1
        team.searchUntilRound = max(team.searchUntilRound, match.matchRound + 3)
    return position


def hear_fire(match, listener, shooter, weapon):
    """Record an eight-way bearing, never the hidden gun's exact location."""
    direction = nesw_direction(listener.pos, shooter.pos)
    distance = min(weapon.soundReport, max(10, listener.visPower))
    position = record_bearing(match, listener, direction, "sound", distance)
    squad = listener.squad
    squad.investigationPlannedRound = -1
    squad.soundContacts = [sound for sound in squad.soundContacts
                           if sound.round >= match.matchRound - 2
                           and (sound.weapon, sound.direction) != (weapon.name, direction)]
    squad.soundContacts.append(SoundContact(weapon.name, direction, position, match.matchRound))
    squad.soundContacts = squad.soundContacts[-8:]
    listener.team.searchUntilRound = max(listener.team.searchUntilRound, match.matchRound + 3)
    if can_send_team_data(listener):
        listener.team.heardFireContacts = [sound for sound in listener.team.heardFireContacts
                                         if sound.round >= match.matchRound - 2
                                         and (sound.weapon, sound.direction) != (weapon.name, direction)]
        listener.team.heardFireContacts.append(squad.soundContacts[-1])
        listener.team.heardFireContacts = listener.team.heardFireContacts[-8:]
    return direction


def unknown_damage(match, defender, attacker):
    """Start an evasion/search response only from genuinely unknown hostile hits."""
    team = defender.team
    attacking_team = getattr(attacker, "team", attacker)
    if attacking_team is team:
        return
    if attacker is not None and any(
        attacker in mech.directlyVisibleEnemies
        for squad in team.squadsList for mech in squad.mechList
    ):
        return
    memory = team.radarContacts.get(attacker)
    if memory is not None and memory["level"] >= 3:
        return
    squad = defender.squad
    if squad.unknownThreatRound != match.matchRound:
        squad.unknownThreatPositions.clear()
    squad.unknownThreatRound = match.matchRound
    squad.investigationPlannedRound = -1
    squad.unknownThreatSerial += 1
    squad.unknownThreatPositions[defender] = tuple(defender.pos)
    team.searchUntilRound = max(team.searchUntilRound, match.matchRound + 5)
    if can_send_team_data(defender):
        team.presence.record(("damage", id(defender), match.matchRound), defender.pos, match.matchRound, 25, uncertainty=12)
    defender.report(match, "Taking damage from an unknown source: reposition and investigate firing sounds or unseen areas.", critical=True)


def emergency(match, squad):
    return (match.matchRound - squad.unknownThreatRound <= 2 and any(
        mech.unknownEvadeSerial < squad.unknownThreatSerial and mech.mechClass.mpMax > 0
        for mech in squad.mechList))


def latest_sound(match, squad):
    local = next((sound for sound in reversed(squad.soundContacts)
                 if match.matchRound - sound.round <= 2), None)
    return local or next((sound for sound in reversed(squad.team.heardFireContacts)
                          if match.matchRound - sound.round <= 2), None)


def prepare(match, squad):
    """Plan one evidence-based search per squad and round."""
    if any(enemy in match.entities for mech in squad.mechList for enemy in mech.directlyVisibleEnemies):
        squad.investigationPosition = None
        return
    if squad.investigationPlannedRound == match.matchRound:
        return
    squad.investigationPlannedRound = match.matchRound
    squad.investigationPosition = None
    if squad.fleeOrdered or squad.combatPosture in {"retreat", "stealth", "hold_fire"}:
        return
    # Explicit player orders retain priority except immediate evasion.
    if squad.manualOrder:
        return
    if (getattr(squad.currentGoal, "kind", "") in {"return_to_defend", "reinforce", "defend_location", "attack", "attack_military_base"}
            or squad.combatPosture == "attack"):
        # A recall is more urgent than investigating a sound or stale area.
        # Immediate evasive movement is still handled separately.
        return
    if squad.combinedAttack is not None or squad.ambushLocation is not None and not squad.ambushTriggered:
        return
    goal_kind = getattr(squad.currentGoal, "kind", "")
    normal_patrol = goal_kind in {"patrol", "patrol_map", "patrol_location", "eliminate_enemies"} or squad.movementBehavior == "road_patrol"
    suitable = any(any(mech.roleReadiness.get(role, 0) >= 60 for role in ("scout", "sensor", "skirmisher"))
                   for mech in squad.mechList)
    team_in_combat = any(other.inCombat for other in squad.team.squadsList)
    searching = match.matchRound <= squad.team.searchUntilRound
    if ((normal_patrol and not team_in_combat or suitable and searching)
            and squad.team.presence.known_enemy_presence):
        squad.investigationPosition = squad.team.presence.search_target(match, squad)
        if squad.investigationPosition is not None:
            squad.logAI(match, f"Search suspected enemy presence at {squad.investigationPosition}.")


def reposition(match, squad):
    """Leave suspected impact cells before normal fighting or formation holds."""
    from .ai import _legal_steps
    moved = []
    sound = latest_sound(match, squad)
    impacts = list(squad.unknownThreatPositions.values())
    if squad.ambushLocation is not None and not squad.ambushTriggered:
        squad.releaseAmbush()
    squad.combinedAttack = None
    for mech in list(squad.mechList):
        if mech.unknownEvadeSerial >= squad.unknownThreatSerial:
            continue
        start = tuple(mech.pos)
        visited = {start}
        for _ in range(3):
            choices = [(position, energy) for position, energy in _legal_steps(match, mech, "double_time")
                       if tuple(position) not in visited and math.dist(position, start) > math.dist(mech.pos, start)]
            if not choices:
                break
            position, _ = max(choices, key=lambda item: (
                min(4, min((math.dist(item[0], hit) for hit in impacts), default=4)),
                -math.dist(item[0], sound.position) if sound is not None else -item[1],
                math.dist(item[0], start),
            ))
            if not mech.moveTo(match, position, announce=False):
                break
            visited.add(tuple(position))
            moved.append(mech)
            if mech.destroyed:
                break
        if tuple(mech.pos) != start or mech.mechClass.mpMax <= 0:
            mech.unknownEvadeSerial = squad.unknownThreatSerial
    return moved


def scout_fire(match, squad):
    """Use one scouting payload per team every two rounds while searching."""
    team = squad.team
    if squad.manualOrder or match.matchRound > team.searchUntilRound or match.matchRound - team.lastScoutFireRound < 2:
        return set()
    point = squad.investigationPosition or next(
        (other.investigationPosition for other in team.squadsList if other.investigationPosition is not None),
        None,
    ) or team.presence.search_target(match, squad, reserve=False)
    if point is None or any(
        until >= match.matchRound and math.dist(point, position) < 6
        for position, until in team.pendingScoutAreas
    ):
        return set()
    for mech in squad.mechList:
        for weapon in mech.mechClass.gunList:
            if not weapon.isLauncher or weapon.hp <= 0 or mech.ap < weapon.apCost or mech.energy < weapon.energyCost:
                continue
            for index, ammo in enumerate(weapon.ammoTypes):
                if ammo.payload != "scout" or ammo.charges == 0:
                    continue
                profile = ammo.profile(math.dist(mech.pos, point), weapon.launcher_range_bonus(match, mech))
                if profile is None:
                    continue
                previous = weapon.selectedAmmoIndex
                weapon.select_ammo(index)
                fired = weapon.launchAt(match, list(point), shooter=mech)
                weapon.select_ammo(previous)
                if fired:
                    team.lastScoutFireRound = match.matchRound
                    team.pendingScoutAreas = [(pos, until) for pos, until in team.pendingScoutAreas if until >= match.matchRound]
                    team.pendingScoutAreas.append((point, match.matchRound + profile["turns"] + ammo.effectTurns + 1))
                    return {mech}
    return set()
