"""Team-level staging for joint attacks using only shared enemy contacts."""

from dataclasses import dataclass, field
import math

from .formation import destination_route, formation_radius
from .presence import Evidence, ObservedGroup, TRAVEL_PER_ROUND
from .reinforcements import DIRECT_ROLES
from .radar import can_receive_team_data

ATTACK_FORCE_ADVANTAGE = 1.5
RALLY_RADIUS = 4
WAIT_CONTACT_RADIUS = 12
COORDINATED_APPROACH_RADIUS = 17
MAX_ATTACK_STAGGER = 2
CONTESTED_GOALS = {"defend", "defend_location", "return_to_defend", "secure_objective", "attack_military_base"}


@dataclass
class CombinedAttack:
    squads: tuple
    targets: tuple
    staging_positions: dict
    created_round: int
    state: str = "staging"
    reason: str = ""
    target_positions: dict = field(default_factory=dict)
    target_forces: dict = field(default_factory=dict)
    kind: str = "stage_attack"
    target_fixes: dict = field(default_factory=dict)
    observed_group: ObservedGroup | None = None
    ready_round: int | None = None
    rally_point: tuple[int, int] | None = None
    join_rounds: dict = field(default_factory=dict)
    starting_damage: dict = field(default_factory=dict)


def observed_fix(match, team, target):
    """Snapshot a visual fix or stored radar data; unresolved motion stays zero."""
    visual = any(target in mech.directlyVisibleEnemies for squad in team.squadsList for mech in squad.mechList)
    memory = team.radarContacts.get(target)
    if visual:
        return visual_fix(match, target)
    if memory:
        return radar_fix(match, memory)
    # Legacy scenario contacts may not carry a radar record yet.
    return tuple(target.pos), (0, 0), match.matchRound


def visual_fix(match, target):
    position = tuple(target.pos)
    return position, _observed_velocity(position, target.turnStartPos, target.speed), match.matchRound


def radar_fix(match, memory):
    position = tuple(memory["position"])
    speed = memory.get("speed", 0) if memory.get("fix_level", memory["level"]) >= 3 else 0
    return (position, _observed_velocity(position, memory.get("turn_start_pos", position), speed),
            memory.get("observed_round", match.matchRound))


def _observed_velocity(position, start, speed):
    dx, dy = position[0] - start[0], position[1] - start[1]
    length = math.hypot(dx, dy)
    return (dx * speed / length, dy * speed / length) if length else (0, 0)


def projected_position(match, fix):
    """Lead by one round; extrapolate stale fixes for at most three rounds."""
    position, velocity, turn = fix
    horizon = min(3, max(1, match.matchRound - turn + 1))
    return tuple(max(1, min(limit - 2, round(position[i] + velocity[i] * horizon)))
                 for i, limit in enumerate((match.mapWidth, match.mapHeight)))


def projected_group_position(match, group, position=None):
    """Lead the group center or a member's saved position using group motion."""
    return projected_position(match, (
        group.average_position if position is None else position,
        group.average_velocity or (0, 0),
        group.last_observed_round,
    ))


def waiting(squad):
    order = squad.combinedAttack
    return order is not None and order.state == "staging"


def waiting_for_support(match, squad):
    order = squad.combinedAttack
    return any(
        other.combinedAttack is order and other.mechList and not other.fleeOrdered and match.matchRound < turn
        for other, turn in getattr(order, "join_rounds", {}).items()
    )


def _rally_point(squads):
    center = tuple(sum(squad.squadLead.pos[i] for squad in squads) / len(squads) for i in (0, 1))
    return tuple(min(squads, key=lambda squad: math.dist(squad.squadLead.pos, center)).squadLead.pos)


def contacts(match, team):
    """Use living contacts held by friendly observers, never enemy squads."""
    return list(dict.fromkeys(
        enemy for squad in team.squadsList for mech in squad.mechList
        for enemy in [*mech.directlyVisibleEnemies, *mech.trackedEnemies]
        if enemy in match.entities and enemy.team is not team
    ))


def order_attack(match, team, squads, targets, *, stage=False, observed_group=None):
    """Coordinate attacks in place, or explicitly assemble first with stage=True."""
    from .ai import _entity_combat_force
    squads = tuple(dict.fromkeys(squads))
    known = contacts(match, team)
    targets = tuple(dict.fromkeys(targets))
    if len(squads) < 2 or not targets or any(target not in known for target in targets):
        raise ValueError("A combined attack needs two squads and currently known enemy targets.")
    if any(squad not in team.squadsList or squad.playerControlled or not squad.mechList
           or squad.fleeOrdered or squad.shouldLeaveBattlefield for squad in squads):
        raise ValueError("Combined attacks require operational, non-withdrawing AI squads on this team.")
    center = tuple(round(sum(squad.squadLead.pos[i] for squad in squads) / len(squads)) for i in (0, 1))
    positions = {}
    for squad in squads if stage and observed_group is None else ():
        # Spread assembly points while retaining immediate mutual support.
        # Unknown terrain is not considered for deliberate staging positions.
        choices = [
            (x, y) for y in range(max(1, center[1] - 6), min(match.mapHeight - 1, center[1] + 7))
            for x in range(max(1, center[0] - 6), min(match.mapWidth - 1, center[0] + 7))
            if (team.mapVisibility.show_all_terrain or (x, y) in team.exploredTiles)
            and match.map[y][x].terrain.passable
            and not match.map[y][x].terrain.requireFloat
            and all(math.dist((x, y), used) >= 3 for used in positions.values())
        ]
        positions[squad] = min(choices, key=lambda pos: math.dist(pos, center), default=tuple(squad.squadLead.pos))
    order = CombinedAttack(squads, targets, positions, match.matchRound)
    order.kind = "stage_attack" if stage else "coordinated_attack"
    order.state = "staging" if stage else "attacking"
    order.observed_group = observed_group
    if stage and observed_group is not None:
        order.rally_point = _rally_point(squads)
    if observed_group is None:
        order.target_fixes = {enemy: observed_fix(match, team, enemy) for enemy in targets}
        order.target_positions = {enemy: projected_position(match, fix) for enemy, fix in order.target_fixes.items()}
        order.target_forces = {enemy: _entity_combat_force(enemy) for enemy in targets}
    else:
        order.target_positions = {key: projected_group_position(match, observed_group, item.position)
                                  for key, item in observed_group.contacts}
    team.combinedAttacks.append(order)
    for squad in squads:
        squad.combinedAttack = order
        squad.ambushLocation = None
        squad.primaryTarget = max(targets, key=_entity_combat_force) if not stage else None
        squad.investigationPosition = None
        squad.stopRoadPatrol()
        squad.setCombatPosture("engage")
        squad.setMovementPolicy(mode="move")
        squad.avoidContact = False
        for mech in squad.mechList:
            mech.approachTarget = mech.approachWeapon = None
    return order


def observed_enemy_groups(match, team, squads=None, *, minimum_count=2):
    """Combine shared snapshots with visual observations from these squads."""
    local_fixes = {
        ("contact", id(target)): Evidence(
            tuple(target.pos), match.matchRound, 100,
            velocity=_observed_velocity(target.pos, target.turnStartPos, target.speed),
            motion_observed=True, observed_size=target.size,
        )
        for squad in (team.squadsList if squads is None else squads)
        for mech in squad.mechList for target in mech.directlyVisibleEnemies
        if target in match.entities and target.team is not team
    }
    return team.presence.observed_groups(match.matchRound, local_fixes=local_fixes, minimum_count=minimum_count)


def update(match, team):
    """Refresh orders, releasing ready squads and cancelling invalid attacks."""
    from .ai import _entity_combat_force
    known = contacts(match, team)
    for order in team.combinedAttacks:
        if order.state not in {"staging", "attacking"}:
            continue
        live_squads = [s for s in order.squads if s.mechList and not s.playerControlled and not s.fleeOrdered
                       and not s.shouldLeaveBattlefield and s.combatPosture != "retreat"
                       and s.ambushLocation is None and s.combinedAttack is order]
        live_targets = [target for target in order.targets if target in known]
        friendly_force = sum(s.combatForce for s in live_squads)
        # Refresh only observed enemies. Losing a scan retains the last
        # position and force estimate instead of reading hidden movements.
        if order.observed_group is None:
            for target in live_targets:
                order.target_fixes[target] = observed_fix(match, team, target)
                order.target_forces[target] = _entity_combat_force(target)
            order.target_positions = {enemy: projected_position(match, fix) for enemy, fix in order.target_fixes.items()}
            enemy_force = sum(order.target_forces.values())
        else:
            previous_ids = set(dict(order.observed_group.contacts))
            groups = observed_enemy_groups(match, team, minimum_count=1)
            group = max((group for group in groups if group.current_count
                         and previous_ids.intersection(dict(group.contacts))),
                        key=lambda group: (len(previous_ids.intersection(dict(group.contacts))),
                                           group.estimated_force), default=None)
            if group is not None:
                order.observed_group = group
            estimates = dict(order.observed_group.contacts)
            order.target_positions = {key: projected_group_position(match, order.observed_group, item.position)
                                      for key, item in estimates.items()}
            live_targets = [target for target in known if id(target) in estimates
                            and estimates[id(target)].round == match.matchRound]
            enemy_force = order.observed_group.estimated_force
        insufficient = (order.observed_group is None or order.state == "staging") and friendly_force < enemy_force
        if len(live_squads) < 2 or insufficient:
            order.state = "cancelled"
            order.reason = "Insufficient participating force."
            for squad in order.squads:
                if squad.combinedAttack is order:
                    squad.combinedAttack = None
                    squad.primaryTarget = None
            continue
        if order.state == "staging":
            if order.rally_point is not None:
                ready = all(math.dist(s.squadLead.pos, order.rally_point) <= RALLY_RADIUS
                            for s in live_squads)
            else:
                ready = all(
                    math.dist(s.squadLead.pos, order.staging_positions[s]) <= 2
                    and all(math.dist(mech.pos, s.squadLead.pos) <= formation_radius(s.squadLead)
                            and mech.energy >= mech.mechClass.energyMax * .9 for mech in s.mechList)
                    for s in live_squads
                )
            if not ready and match.matchRound - order.created_round >= 5:
                order.state = "cancelled"
                order.reason = "Assembly timed out."
                for squad in order.squads:
                    if squad.combinedAttack is order:
                        squad.combinedAttack = None
                        squad.primaryTarget = None
                continue
            if not ready:
                order.ready_round = None
                continue
            if order.observed_group is not None:
                if order.ready_round is None:
                    order.ready_round = match.matchRound
                if match.matchRound == order.ready_round:
                    continue
            order.state = "attacking"
        target = max(live_targets, key=_entity_combat_force if order.observed_group is None
                     else lambda target: estimates[id(target)].observed_size or 2, default=None)
        for squad in live_squads:
            squad.primaryTarget = target
        if target is None and all(
            min(math.dist(squad.squadLead.pos, pos) for pos in order.target_positions.values()) <= 2
            for squad in live_squads
        ):
            order.state = "complete"
            order.reason = "Last known enemy area reached without reacquiring contact."
            for squad in live_squads:
                squad.combinedAttack = None


def _objective_is_urgent(match, team, squads, group):
    goals = [*team.currentGoals, *(goal for squad in team.squadsList for goal in squad.currentGoals)]
    locations = {point for goal in goals if goal.kind in CONTESTED_GOALS for point in goal.locations}
    if match.raidObjective is not None and match.raidObjective.defender is team:
        locations.update(match.raidObjective.base_tiles)
    rally = _rally_point(squads)
    muster_rounds = 1 + math.ceil(max(
        max(0, math.dist(squad.squadLead.pos, rally) - RALLY_RADIUS) / _approach_speed(match, squad)
        for squad in squads
    ))
    return any(math.dist(item.position, point) <= TRAVEL_PER_ROUND * muster_rounds
               for _, item in group.contacts for point in locations)


def _approach_speed(match, squad):
    leader = squad.squadLead
    return max(1, leader._patrol_speed_for_cost(match.plains.moveCost[leader.size]))


def _join_rounds(match, team, squads, group):
    center = group.average_position
    objective = _objective_is_urgent(match, team, squads, group)
    sides = [tuple(squad.squadLead.pos[i] - center[i] for i in (0, 1)) for squad in squads
             if math.dist(squad.squadLead.pos, center) <= COORDINATED_APPROACH_RADIUS
             and any(squad.roleCapabilityFlags.get(role, False) for role in DIRECT_ROLES)]
    surrounded = any(sum(x * y for x, y in zip(side, other)) < 0
                     for index, side in enumerate(sides) for other in sides[index + 1:])
    if not objective and not surrounded:
        return {}

    destination = projected_group_position(match, group)
    arrivals = {}
    for squad in squads:
        leader = squad.squadLead
        if math.dist(leader.pos, destination) <= COORDINATED_APPROACH_RADIUS:
            arrivals[squad] = match.matchRound + 1
            continue
        route = destination_route(match, leader, destination, leader.mechClass.energyMax,
                                  stop_radius=COORDINATED_APPROACH_RADIUS)
        if not route:
            return {}
        arrivals[squad] = match.matchRound + max(1, math.ceil(len(route) / _approach_speed(match, squad)))
    # Delay the earliest arrivals so nobody commits more than two rounds
    # before the last squad's estimated arrival.
    earliest = max(arrivals.values()) - MAX_ATTACK_STAGGER
    return {squad: max(turn, earliest) for squad, turn in arrivals.items()}


def plan(match, team):
    """Once per round, combine smaller idle squads against an observed group."""
    update(match, team)
    if team.lastCoordinationRound == match.matchRound:
        return
    from . import recon
    available = [s for s in team.squadsList if not s.playerControlled and s.mechList
                 and s.combatEffective and not s.shouldLeaveBattlefield and not s.fleeOrdered
                 and s.combinedAttack is None and s.ambushLocation is None
                 and s.reinforcementRequest is None and not s.manualOrder
                 and not recon.emergency(match, s)
                 and s.combatPosture in {"engage", "attack"}
                 and getattr(s.currentGoal, "kind", "") not in {"defend_location", "return_to_defend", "reinforce"}]
    if len(available) >= 2:
        known = {id(target): target for target in contacts(match, team)}
        groups = sorted(observed_enemy_groups(match, team), key=lambda group: group.estimated_force, reverse=True)
        for group in groups:
            targets = [known[key] for key, item in group.contacts
                       if key in known and item.round == match.matchRound]
            if not targets:
                continue
            force = group.estimated_force
            center = group.average_position
            preferred_force = force * ATTACK_FORCE_ADVANTAGE
            candidates = sorted(
                (s for s in available if s.combatForce < preferred_force and can_receive_team_data(s.squadLead)
                 and math.dist(s.squadLead.pos, center) <= 40),
                key=lambda s: (math.dist(s.squadLead.pos, center), -s.combatForce),
            )
            if len(candidates) < 2 or sum(s.combatForce for s in candidates) < force:
                continue
            chosen = []
            participating_force = 0
            for squad in candidates:
                chosen.append(squad)
                participating_force += squad.combatForce
                if len(chosen) >= 2 and participating_force >= preferred_force:
                    break
            join_rounds = _join_rounds(match, team, chosen, group)
            order = order_attack(match, team, chosen, targets, stage=not join_rounds, observed_group=group)
            order.join_rounds = join_rounds
            order.starting_damage = {squad: squad.damageReceived for squad in join_rounds}
            team.lastCoordinationRound = match.matchRound
            return
    if prefer_ambush(match, team, [s for s in available if s.investigationPosition is None]):
        team.lastCoordinationRound = match.matchRound


def prefer_ambush(match, team, squads):
    """Prefer nearby known concealment overlooking a tactical approach."""
    if match.matchRound - team.lastEngagedRound <= 1:
        return False
    choices = []
    known = team.exploredTiles
    for squad in squads:
        # Assigned patrols must keep circulating, and a fixed guard must keep
        # its objective covered. Neither is an idle squad seeking an ambush.
        if getattr(squad.currentGoal, "kind", "") in {"patrol", "patrol_map", "patrol_location", "defend_location", "return_to_defend"}:
            continue
        if squad.inCombat:
            # Mere visual contact is allowed; recent damage or firing isn't.
            if any(mech.lastCombatSignal != "enemy in visual range" and mech.inCombat for mech in squad.mechList):
                continue
        for location in match.mapFeatures.tactical_locations:
            for tx, ty in location.marker_tiles or location.tiles[:1]:
                if math.dist(squad.squadLead.pos, (tx, ty)) > 15:
                    continue
                for y in range(max(1, ty - 3), min(match.mapHeight - 1, ty + 4)):
                    for x in range(max(1, tx - 3), min(match.mapWidth - 1, tx + 4)):
                        if not team.mapVisibility.show_all_terrain and (x, y) not in known:
                            continue
                        tile = match.map[y][x].terrain
                        if not tile.passable or tile.requireFloat or tile.visAbsorb < 6:
                            continue
                        if any(tile.moveCost[mech.size] > mech.mechClass.energyMax for mech in squad.mechList):
                            continue
                        # Keep distinct firing positions while allowing
                        # mutually supporting ambushes at one choke point.
                        if any(other.ambushLocation is not None and math.dist((x, y), other.ambushLocation) < 3
                               for other in team.squadsList):
                            continue
                        score = min(tile.visAbsorb, 20) - math.dist((x, y), squad.squadLead.pos) - math.dist((x, y), (tx, ty))
                        choices.append((score, squad, (x, y)))
    if not choices:
        return False
    from .ai import _entity_combat_force
    from .ambush import waiting as ambush_waiting
    enemies = contacts(match, team)
    for _, squad, position in sorted(choices, key=lambda choice: choice[0], reverse=True):
        enemy_force = sum(_entity_combat_force(enemy) for enemy in enemies
                          if math.dist(observed_fix(match, team, enemy)[0], position) <= 30)
        if enemy_force < squad.combatForce * .8:
            # With no comparable observed threat, a single squad is enough.
            if any(other.ambushLocation is not None and math.dist(position, other.ambushLocation) < 8
                   for other in team.squadsList):
                continue
            team.orderAmbush(squad, position)
            return True
        # Anchor a cluster on existing concealed squads when possible, then
        # recruit additional covered positions until the force is sufficient.
        supporting = [other for other in team.squadsList if other is not squad
                      and ambush_waiting(other) and not other.fleeOrdered
                      and other.combatEffective and other.combatPosture != "retreat"
                      and math.dist(other.ambushLocation, position) <= 12]
        selected = [(squad, position)]
        used = {squad, *supporting}
        occupied = [position, *(other.ambushLocation for other in supporting)]
        force = squad.combatForce + sum(other.combatForce for other in supporting)
        for _, recruit, site in sorted(choices, key=lambda choice: choice[0], reverse=True):
            if force >= enemy_force * 1.1 and len(used) >= 2:
                break
            if recruit in used or math.dist(position, site) > 12:
                continue
            if any(math.dist(site, taken) < 3 for taken in occupied):
                continue
            selected.append((recruit, site))
            occupied.append(site)
            used.add(recruit)
            force += recruit.combatForce
        if force < enemy_force * 1.1 or len(used) < 2:
            continue
        for member, site in selected:
            team.orderAmbush(member, site)
        group = tuple([member for member, _ in selected] + supporting)
        for member in group:
            member.ambushGroup = group
        return True
    return False
