"""Strategic objective assignment and visibility-limited squad movement.

This module validates and distributes objectives, then executes a bounded
first movement pass. It never reads hidden enemy or map information, leaving
combat choices for the future squad-leader action planner.
"""

from dataclasses import dataclass
import copy
import math

from . import artillery
from . import ambush
from . import coordination
from . import recon
from . import reinforcements
from . import fire_support
from . import radar
from .formation import (FORMATION_SPACING, MAX_TEAMMATE_DISTANCE, PREFERRED_TEAMMATE_DISTANCE,
                        SPREAD_SPACING, SPREAD_TEAMMATE_DISTANCE, formation_area, formation_radius,
                        preferred_formation_radius)
from .patrols import recorded_road_walk
from .presence import OBSERVED_GROUP_CONTACT_AGE

__all__ = [
    "SquadGoal", "TeamGoal", "assign_team_goals", "assign_team_goals_to_squads",
    "execute_squad_combat", "execute_squad_flee", "execute_squad_movement", "issue_team_goal",
    "request_reinforcement", "start_road_patrol",
]


MIN_LEADER_VISUAL_RANGE = 10
# Patrols favor roads serving strategic terrain and their assigned objective,
# while treating another friendly patrol's recorded road as a meaningful cost.
PATROL_TACTICAL_RADIUS = 10
PATROL_OBJECTIVE_RADIUS = 16
PATROL_TACTICAL_WEIGHT = 5
PATROL_OBJECTIVE_WEIGHT = 6
PATROL_OVERLAP_PENALTY = 12
# A one-tile shoulder lets opposing or converging patrols pass on a narrow
# road without letting a patrol drift into ordinary off-road movement.
ROAD_PATROL_WIGGLE_RADIUS = 1
AI_FIRE_ACCURACY_THRESHOLD = 65
AI_APPROACH_ACCURACY_THRESHOLD = 80
AI_GOOD_AMMO_THRESHOLD = .50
AI_DPS_MOVEMENT_IMPROVEMENT = 1.5
ANTI_HEAVY_FORCE_TOLERANCE = .35
NEARBY_SQUAD_SUPPORT_RANGE = 20
ARTILLERY_MIN_FORCE_RATIO = .80
ARTILLERY_MAX_FORCE_RATIO = 1.50
ENERGY_RESERVE_BANDS = {
    # A patrol may take a costly catch-up step, but it only begins a burst
    # near full charge and stops before falling below its sustainable reserve.
    "patrol": (.85, .95),
    "move": (.70, .90),
    "double_time": (.20, .50),
}
_ADJACENT_OFFSETS = (
    (-1, -1), (0, -1), (1, -1), (-1, 0),
    (1, 0), (-1, 1), (0, 1), (1, 1),
)


@dataclass(frozen=True)
class TeamGoal:
    """One match-issued strategic objective for a team.

    ``locations`` stores immutable coordinates instead of mutable Cells.
    ``required_roles`` records the capabilities a squad should bring; it is an
    eligibility hint for the forthcoming team-planning layer, not a constraint
    on player-controlled squads.
    """

    goal_id: str
    kind: str
    priority: int
    locations: tuple[tuple[int, int], ...] = ()
    message: str = ""
    required_roles: tuple[str, ...] = ()
    objective_id: str | None = None

    @property
    def target_tiles(self):
        """Compatibility name for callers that predate multi-location goals."""
        return self.locations

    @property
    def description(self):
        """Compatibility name for the player/AI-facing objective message."""
        return self.message


@dataclass(frozen=True)
class SquadGoal:
    """A team objective tailored and handed down to one non-player squad."""

    goal_id: str
    team_goal_id: str
    kind: str
    priority: int
    locations: tuple[tuple[int, int], ...] = ()
    message: str = ""
    required_roles: tuple[str, ...] = ()
    objective_id: str | None = None
    assigned_by_team: bool = False

    @property
    def target_tiles(self):
        """Compatibility name shared with TeamGoal."""
        return self.locations


def _coordinates(locations):
    """Normalize one coordinate or a collection of Cells into immutable pairs."""
    if locations is None:
        return ()
    if hasattr(locations, "pos"):
        locations = (locations,)
    else:
        locations = tuple(locations)
        if len(locations) == 2 and all(isinstance(value, int) for value in locations):
            locations = (locations,)

    coordinates = []
    for location in locations:
        coordinate = tuple(location.pos) if hasattr(location, "pos") else tuple(location)
        if len(coordinate) != 2 or not all(isinstance(value, int) for value in coordinate):
            raise ValueError("Goal locations must be map coordinates or Cells.")
        coordinates.append(coordinate)
    return tuple(coordinates)


def _install_goals(team, goals, replace=False):
    """Store a priority-sorted objective queue and preserve the active alias."""
    existing = [] if replace else list(team.currentGoals)
    new_ids = {goal.goal_id for goal in goals}
    existing = [goal for goal in existing if goal.goal_id not in new_ids]
    team.currentGoals = sorted(
        [*existing, *goals], key=lambda goal: (-goal.priority, goal.goal_id),
    )
    team.currentGoal = team.currentGoals[0] if team.currentGoals else None
    team.goalHistory.extend(goals)


def _install_squad_goals(squad, goals):
    """Replace team assignments and retain orders issued directly to the squad."""
    previous = squad.currentGoals
    local = [goal for goal in previous if not goal.assigned_by_team]
    orders = [*local, *goals]
    if any(goal.kind == "return_to_defend" for goal in local):
        from .raid import _defense_order_key
        orders.sort(key=_defense_order_key)
    else:
        orders.sort(key=lambda goal: (-goal.priority, goal.goal_id))
    squad.currentGoals = orders
    squad.currentGoal = orders[0] if orders else None
    if squad.currentGoal and squad.currentGoal.kind == "ambush" and squad.currentGoal.locations:
        if squad.ambushLocation != squad.currentGoal.locations[0]:
            squad.beginAmbush(squad.currentGoal.locations[0])
    squad.goalHistory.extend(goal for goal in goals if goal not in previous)
    squad._refreshOperationalFlags()


def _next_goal_id(match_info):
    """Create a deterministic per-match identifier for ad-hoc objectives."""
    match_info._nextTeamGoalId += 1
    return f"goal_{match_info._nextTeamGoalId}"


def issue_team_goal(match_info, team, kind, priority, locations=(), message="",
                    required_roles=(), objective_id=None, goal_id=None):
    """Hand one team a new or replacement objective during a live match."""
    if team not in match_info.teamList:
        raise ValueError("Goals can only be issued to a team in this match.")
    if priority < 0:
        raise ValueError("Goal priority cannot be negative.")

    goal = TeamGoal(
        goal_id=goal_id or _next_goal_id(match_info),
        kind=kind,
        priority=priority,
        locations=_coordinates(locations),
        message=message,
        required_roles=tuple(dict.fromkeys(required_roles)),
        objective_id=objective_id,
    )
    _install_goals(team, [goal])
    return goal


def _squad_role_readiness(squad, required_roles):
    """Return the weakest required capability supplied anywhere in a squad."""
    if not required_roles:
        return 100
    readiness = squad.roleReadiness()
    return min(readiness.get(role, 0) for role in required_roles)


def assign_team_goals_to_squads(team):
    """Assign goals in priority order, spreading work across capable squads."""
    ai_squads = [squad for squad in team.squadsList if not squad.playerControlled and not squad.manualOrder]
    assignments = {squad: [] for squad in ai_squads}
    local_team_goal_ids = {
        goal.team_goal_id for squad in team.squadsList for goal in squad.currentGoals
        if not goal.assigned_by_team
    }
    for team_goal in team.currentGoals:
        if team_goal.goal_id in local_team_goal_ids:
            continue
        candidates = [
            squad for squad in ai_squads
            if squad.mechList and squad.canFillRoles(team_goal.required_roles)
        ]
        if not candidates:
            continue
        squad = max(
            candidates,
            key=lambda candidate: (
                -len(assignments[candidate]),
                _squad_role_readiness(candidate, team_goal.required_roles),
                candidate.combatEffective,
                candidate.combatForce,
                len(candidate.mechList),
            ),
        )
        squad_index = team.squadsList.index(squad) + 1
        squad_goal = SquadGoal(
            goal_id=f"{team_goal.goal_id}:squad_{squad_index}",
            team_goal_id=team_goal.goal_id,
            kind=team_goal.kind,
            priority=team_goal.priority,
            locations=team_goal.locations,
            message=team_goal.message,
            required_roles=team_goal.required_roles,
            objective_id=team_goal.objective_id,
            assigned_by_team=True,
        )
        assignments[squad].append(squad_goal)

    for squad, goals in assignments.items():
        _install_squad_goals(squad, goals)


def _goal_for_objective(objective):
    """Translate one scenario objective into the neutral default team order."""
    return TeamGoal(
        goal_id=f"objective_{objective.objective_id}",
        kind="secure_objective",
        priority=100,
        locations=objective.tiles,
        message=f"Secure {objective.name}.",
        objective_id=objective.objective_id,
    )


def assign_team_goals(match_info):
    """Give every team one starting objective after scenario setup is complete.

    Scenario objectives take precedence. Until scenarios define ownership or
    asymmetric objective rules, every team receives the same neutral order to
    secure the first declared objective. Objective-free skirmishes keep a
    low-priority elimination fallback so later match events can supersede it.
    """
    objective = next(iter(match_info.mapFeatures.objectives), None)
    for team in match_info.teamList:
        goal = _goal_for_objective(objective) if objective else TeamGoal(
            goal_id="eliminate_enemies",
            kind="eliminate_enemies",
            priority=1,
            message="Eliminate all opposing operational mechs.",
        )
        _install_goals(team, [goal], replace=True)
        assign_team_goals_to_squads(team)


# ---------------------------------------------------------------------------
# First-pass AI movement
# ---------------------------------------------------------------------------

def _nearest_location(origin, locations):
    """Return the closest location, retaining deterministic coordinate ties."""
    return min(locations, key=lambda location: (math.dist(origin, location), location))


def _leader_destination(match_info, squad):
    """Choose a known, legal-information destination for the squad leader."""
    leader = squad.squadLead
    if coordination.waiting(squad) and not squad.fleeOrdered:
        order = squad.combinedAttack
        return order.rally_point or order.staging_positions[squad]
    if coordination.waiting_for_support(match_info, squad):
        order = squad.combinedAttack
        if not radar.can_receive_team_data(leader):
            received = _received_attack_order(match_info, leader)
            return received[1] if received is not None else None
        closest = _nearest_location(leader.pos, [*order.target_positions.values(),
                                                 *(item.position for _, item in order.observed_group.contacts)])
        if math.dist(leader.pos, closest) <= coordination.WAIT_CONTACT_RADIUS:
            return _avoidance_destination(match_info, squad, closest)
        return coordination.projected_group_position(match_info, order.observed_group)
    if ambush.waiting(squad) and not squad.fleeOrdered and squad.combatPosture != "retreat":
        return squad.ambushLocation
    if squad.avoidContact and squad.avoidanceTarget is not None:
        return squad.avoidanceTarget
    if squad.combinedAttack is not None and squad.combinedAttack.state == "attacking":
        if not radar.can_receive_team_data(leader):
            received = _received_attack_order(match_info, leader)
            return received[1] if received is not None else None
        return _nearest_location(leader.pos, squad.combinedAttack.target_positions.values())
    if squad.manualOrder and squad.currentGoal and squad.currentGoal.locations:
        if squad.currentGoal.kind == "attack" and squad.manualAttackTarget is not None:
            position = _direct_shot_position(match_info, leader, squad.manualAttackTarget)
            received = _received_attack_order(match_info, leader)
            if position is not None:
                squad.manualAttackPosition = position
            elif received is not None and received[0] is squad.manualAttackTarget:
                squad.manualAttackPosition = received[1]
            elif not radar.can_receive_team_data(leader):
                return received[1] if received is not None else None
            return squad.manualAttackPosition
        return _nearest_location(leader.pos, squad.currentGoal.locations)
    if getattr(squad.currentGoal, "kind", "") == "reinforce":
        return _nearest_location(leader.pos, squad.currentGoal.locations)
    if getattr(squad.currentGoal, "kind", "") == "return_to_defend" and not _attack_ordered(squad):
        return _nearest_location(leader.pos, squad.currentGoal.locations)
    if squad.investigationPosition is not None:
        return squad.investigationPosition
    patrol_destination = (
        _patrol_destination(match_info, squad, leader)
        if _road_patrol_active(squad) else None
    )
    if patrol_destination is not None:
        return patrol_destination
    target = squad.primaryTarget
    if target is not None and (_attack_ordered(squad) or squad.engagementAssessment == "favorable"):
        position = _direct_shot_position(match_info, leader, target)
        if position is not None:
            return position
        received = _received_attack_order(match_info, leader)
        if received is not None and received[0] is target:
            return received[1] if math.dist(leader.pos, received[1]) > 1 else None
    if squad.currentGoal and squad.currentGoal.locations:
        return _nearest_location(leader.pos, squad.currentGoal.locations)
    # Direct sight and radar tracking are both already filtered by the normal
    # sensing system. Do not inspect arbitrary enemies in the match here.
    contacts = [position for contact in _known_targets(leader)
                if (position := _direct_shot_position(match_info, leader, contact)) is not None]
    if contacts:
        if squad.engagementAssessment == "unclear" and not _attack_ordered(squad):
            return None
        return _nearest_location(leader.pos, contacts)
    if squad.currentGoal and squad.currentGoal.kind == "eliminate_enemies":
        # This neutral search point is map knowledge, not hidden enemy data.
        # TODO(ai-search): replace it with unexplored-frontier scouting once
        # the planner can assess map coverage rather than just route patrols.
        return (match_info.mapWidth // 2, match_info.mapHeight // 2)
    return None


def _is_roadway(match_info, position):
    """Return whether a position uses road-style movement for a patrol."""
    terrain = match_info.map[position[1]][position[0]].terrain
    return terrain.name in {"road", "tunnel"}


def _road_patrol_active(squad):
    """Recognize an explicit road patrol or an AI-issued patrol objective."""
    if squad.combinedAttack is not None or squad.investigationPosition is not None:
        return False
    goal_kind = getattr(squad.currentGoal, "kind", "")
    if goal_kind in {"attack", "attack_military_base", "return_to_defend", "reinforce"} or squad.combatPosture == "attack":
        return False
    return squad.movementBehavior == "road_patrol" or goal_kind in {
        "patrol", "patrol_map", "patrol_location", "defend",
    }


def _route_distance(route_tiles, locations):
    """Return the nearest Euclidean distance between one route and locations."""
    return min(
        math.dist(route_tile, location)
        for route_tile in route_tiles
        for location in locations
    )


def _other_patrol_tiles(squad):
    """Return friendly patrol coverage the leader should avoid duplicating."""
    if not getattr(squad, "team", None):
        return set()
    return {
        tile
        for other_squad in squad.team.squadsList
        if other_squad is not squad
        for tile in other_squad.patrolRoute
    }


def _patrol_route_score(match_info, squad, route_tiles):
    """Score one route using strategic value, objective access, and coverage."""
    tactical_score = sum(
        max(0, PATROL_TACTICAL_RADIUS - _route_distance(route_tiles, location.tiles))
        * PATROL_TACTICAL_WEIGHT
        for location in match_info.mapFeatures.tactical_locations
        if location.tiles
    )
    objective_tiles = getattr(squad.currentGoal, "locations", ())
    objective_score = 0
    if objective_tiles:
        objective_score = max(
            0, PATROL_OBJECTIVE_RADIUS - _route_distance(route_tiles, objective_tiles),
        ) * PATROL_OBJECTIVE_WEIGHT
    overlap = len(set(route_tiles) & _other_patrol_tiles(squad))
    return tactical_score + objective_score - (overlap * PATROL_OVERLAP_PENALTY)


def start_road_patrol(match_info, squad, route_id=None):
    """Give a squad leader a repeatable patrol order from recorded map roads.

    A selected route is stored on the squad rather than reconstructed from raw
    terrain each turn.  Patrol and defense AI may call this helper because
    map features are neutral scenario knowledge, not hidden enemy data.
    """
    routes = getattr(match_info.mapFeatures, "roads", ())
    candidates = [
        (route, recorded_road_walk(match_info, route, squad.squadLead.pos))
        for route in routes
        if route_id is None or route.route_id == route_id
    ]
    candidates = [candidate for candidate in candidates if len(candidate[1]) >= 2]
    if not candidates:
        return False

    origin = squad.squadLead.pos
    ranked_routes = sorted(
        candidates,
        key=lambda candidate: (
            -_patrol_route_score(match_info, squad, candidate[1]),
            _route_distance(candidate[1], (tuple(origin),)),
            candidate[0].route_id,
        ),
    )
    route, tiles = ranked_routes[0]
    squad.beginRoadPatrol(route.route_id, tiles)
    return True


def _ensure_road_patrol(match_info, squad):
    """Create a default route for patrol/defense orders only when needed."""
    if squad.patrolRoute:
        return True
    goal_kind = getattr(squad.currentGoal, "kind", "")
    if squad.movementBehavior == "road_patrol" or goal_kind in {
        "patrol", "patrol_map", "patrol_location", "defend",
    }:
        return start_road_patrol(match_info, squad)
    return False


def _patrol_destination(match_info, squad, leader):
    """Return and advance toward the next ordered road waypoint.

    Non-circuit routes reverse at their endpoints.  This makes a simple road
    repeat indefinitely without fabricating a route through unknown terrain.
    """
    route = squad.patrolRoute
    if not route:
        return None
    index = squad.patrolRouteIndex

    def advance(index):
        next_index = index + squad.patrolRouteDirection
        if not 0 <= next_index < len(route):
            squad.patrolRouteDirection *= -1
            next_index = index + squad.patrolRouteDirection
        return next_index

    if tuple(leader.pos) == route[index]:
        index = advance(index)
    # A follower or another patrol may occupy the next waypoint. Skip that
    # cell so the SL can pass on the shoulder rather than waiting forever.
    checked = set()
    while index not in checked and any(
        entity.team is leader.team
        and entity is not leader
        and entity.pos == list(route[index])
        for entity in match_info.entities
    ):
        checked.add(index)
        index = advance(index)
    squad.patrolRouteIndex = index
    return route[index]


def _patrol_interrupted(squad):
    """Stop route-following as soon as the squad enters or detects combat."""
    if squad.inCombat:
        return True
    return any(
        mech.directlyVisibleEnemies or mech.trackedEnemies
        for mech in squad.mechList
    )


# ---------------------------------------------------------------------------
# First-pass AI combat
# ---------------------------------------------------------------------------

def _entity_combat_force(entity):
    """Estimate one observed mech's force without reading its hidden damage."""
    return (3 ** (entity.size - 2)) * entity.mechClass.combatForceMultiplier


def _nearby_friendly_squads(squad):
    """Return friendly squads close enough to count as immediate support."""
    if not getattr(squad, "team", None) or squad.squadLead is None:
        return []
    return [
        other for other in squad.team.squadsList
        if other.mechList and other.squadLead is not None
        and math.dist(squad.squadLead.pos, other.squadLead.pos) <= NEARBY_SQUAD_SUPPORT_RANGE
    ]


def _combat_target(entity):
    """Return whether an observed mech is a combat target, not pure support."""
    combat_roles = {
        "front_line", "anchor", "assault", "combat", "skirmisher",
        "anti_heavy", "anti_swarm",
    }
    return bool(combat_roles & set(entity.mechClass.roles))


def _avoidance_destination(match_info, squad, threat):
    """Choose an in-bounds point directly away from an overwhelming contact."""
    leader = squad.squadLead
    delta_x = leader.pos[0] - threat[0]
    delta_y = leader.pos[1] - threat[1]
    distance = max(1, math.hypot(delta_x, delta_y))
    retreat_distance = max(MIN_LEADER_VISUAL_RANGE, leader.visPower)
    target_x = round(leader.pos[0] + (delta_x / distance) * retreat_distance)
    target_y = round(leader.pos[1] + (delta_y / distance) * retreat_distance)
    return (
        min(max(1, target_x), match_info.mapWidth - 2),
        min(max(1, target_y), match_info.mapHeight - 2),
    )


def _local_enemy_group(match, squad):
    """Return the strongest nearby group from shared and squad-local sightings."""
    groups = coordination.observed_enemy_groups(match, squad.team, (squad,), minimum_count=1)
    position = squad.squadLead.pos
    return max(
        (group for group in groups
         if math.dist(position, group.average_position) <= max(20, squad.squadLead.visPower)),
        key=lambda group: (group.estimated_force, group.current_count,
                           -math.dist(position, group.average_position)),
        default=None,
    )


def _assess_engagement(match, squad, contacts):
    """Compare the observed group's estimated force to nearby friendly force."""
    order = squad.combinedAttack
    if order is not None and order.state == "attacking" and order.observed_group is not None:
        group = order.observed_group
        allies = [other for other in order.squads if other.combinedAttack is order]
    else:
        group = _local_enemy_group(match, squad)
        allies = _nearby_friendly_squads(squad)
    squad.nearbyFriendlyForce = round(sum(other.combatForce for other in allies), 2)
    squad.observedEnemyForce = round(group.estimated_force, 2) if group else 0
    squad.engagementAssessment = "unassessed"
    squad.avoidContact = False
    squad.avoidanceTarget = None
    squad.strongestObservedThreat = None
    if group is None or not squad.nearbyFriendlyForce:
        return

    ratio = group.estimated_force / squad.nearbyFriendlyForce
    if ratio > ARTILLERY_MAX_FORCE_RATIO:
        squad.engagementAssessment = "unfavorable"
        squad.avoidContact = True
        squad.avoidanceTarget = _avoidance_destination(match, squad, group.average_position)
    elif ratio <= 1 / coordination.ATTACK_FORCE_ADVANTAGE and group.current_count == group.estimated_count:
        squad.engagementAssessment = "favorable"
    else:
        squad.engagementAssessment = "unclear"

    observed = dict(group.contacts)
    squad.strongestObservedThreat = max(
        (target for target in contacts if id(target) in observed),
        key=lambda target: observed[id(target)].observed_size or 2,
        default=None,
    )


def _notify_player_support_request(match_info, recipient, message):
    """Surface a support request as a critical report for player control."""
    if recipient.playerCommandable and recipient.squadLead is not None:
        recipient.squadLead.report(match_info, message, critical=True)


def request_reinforcement(match_info, requesting_squad, recipient_squad):
    """Send a reinforcement request; AI recipients move, players get a report."""
    return reinforcements.request(match_info, requesting_squad, recipient_squad)


def _issue_artillery_call(match_info, squad, smoke_recipient=None):
    """Keep supporting equal/losing engagements, including during retreat."""
    return fire_support.update(match_info, squad, smoke_recipient)


def _issue_retreat_smoke_call(match_info, squad):
    """Ask one available friendly artillery squad to screen a retreat."""
    if not squad.inCombat or squad.squadLead is None:
        return None
    from .objectives import request_support

    position = tuple(squad.squadLead.pos)
    for recipient in squad.team.squadsList:
        if recipient is squad or recipient.fleeOrdered or _fire_suppressed(recipient):
            continue
        for mech in list(recipient.mechList):
            if not _fire_support_shot(match_info, mech, position=position, smoke=True,
                                      launch=not recipient.playerControlled):
                continue
            if recipient.playerControlled:
                request_support(match_info, squad, recipient, "Smoke", position,
                                "Screen this squad's withdrawal with smoke at its reported position.")
                _notify_player_support_request(
                    match_info, recipient, f"Smoke request from {squad.name} squad at {list(position)}.",
                )
            return recipient
    return None


def _assign_anti_heavy_focus(squad, contacts):
    """Concentrate a near-matching anti-heavy group on one combat mech."""
    anti_heavies = [
        mech for mech in squad.mechList
        if "anti_heavy" in mech.mechClass.roles and mech.combatReady
    ]
    combat_targets = [target for target in contacts if _combat_target(target)]
    if not anti_heavies or not combat_targets:
        return

    combined_force = sum(_entity_combat_force(mech) for mech in anti_heavies)
    candidates = []
    for target in combat_targets:
        target_force = _entity_combat_force(target)
        difference = abs(combined_force - target_force) / max(combined_force, target_force)
        if difference <= ANTI_HEAVY_FORCE_TOLERANCE:
            candidates.append((difference, -target_force, target))
    if not candidates:
        return
    _, _, focus_target = min(candidates, key=lambda candidate: (candidate[0], candidate[1], candidate[2].name))
    for mech in anti_heavies:
        if radar.can_receive_team_data(mech):
            squad.assignedTargets[mech] = focus_target

def _attack_ordered(squad):
    """Return whether the leader has issued a committed attack order."""
    goal_kind = getattr(squad.currentGoal, "kind", "")
    return squad.combatPosture == "attack" or (
        squad.combinedAttack is not None and squad.combinedAttack.state == "attacking"
    ) or (
        squad.ambushLocation is not None and squad.ambushTriggered
    ) or goal_kind in {
        "attack", "attack_military_base", "reinforce",
    } or goal_kind == "eliminate_enemies" and squad.engagementAssessment != "unclear"


def _fire_suppressed(squad):
    """Return whether this squad's movement or posture forbids firing."""
    return ambush.waiting(squad) or squad.movementMode == "double_time" or squad.combatPosture in {
        "hold_fire", "stealth", "retreat",
    }


def _direct_ammo_ratio(mech):
    """Measure reusable direct-fire reserves without charging artillery ammo."""
    reserves = []
    for weapon in mech.mechClass.gunList:
        # Melee remains usable without ammunition, but it must not make a
        # nearly empty rifle loadout look well supplied at ranged contact.
        if weapon.isLauncher or weapon.isMelee:
            continue
        if weapon.charges is None:
            reserves.append(1)
        elif weapon.maxCharges:
            reserves.append(weapon.charges / weapon.maxCharges)
    return sum(reserves) / len(reserves) if reserves else 0


def _can_sustain_direct_fire(mech):
    """Spend multiple attacks only while the mech can afford the exchange."""
    direct_reserves = _direct_ammo_ratio(mech)
    has_melee = any(weapon.isMelee for weapon in mech.mechClass.gunList)
    ammo_healthy = direct_reserves >= AI_GOOD_AMMO_THRESHOLD or (
        has_melee and direct_reserves == 0
    )
    energy_healthy = (
        mech.energy >= mech.mechClass.energyMax * AI_GOOD_AMMO_THRESHOLD
        if mech.mechClass.energyMax else True
    )
    return ammo_healthy and energy_healthy


def _known_targets(mech):
    """Return only contacts the mech has received through normal sensing."""
    radar_targets = (*mech.trackedEnemies, *mech.team.radarContacts) if radar.can_receive_team_data(mech) else mech.localRadarPositions
    return [
        target
        for target in dict.fromkeys([*mech.directlyVisibleEnemies, *radar_targets])
        if not target.destroyed and target.team is not mech.team
    ]


def _direct_shot_position(match, mech, target):
    """A relayed visual report can guide movement; firing needs sight or a radar fix."""
    if target in mech.directlyVisibleEnemies:
        return tuple(target.pos)
    local = mech.localRadarPositions.get(target)
    if local is not None and mech.localRadarRound == match.matchRound:
        return local
    if radar.can_receive_team_data(mech):
        fix = mech.team.radarContacts.get(target)
        if fix is not None and fix.get("observed_round", match.matchRound) == match.matchRound:
            return tuple(fix["position"])
    return None


def _weapon_can_fire(mech, weapon, position):
    """Check shared resource and reach limits before considering a direct shot."""
    if weapon.isLauncher or weapon.hp <= 0:
        return False
    if weapon.charges is not None and weapon.charges <= 0:
        return False
    if weapon.apCost > mech.ap or weapon.energyCost > mech.energy:
        return False
    return weapon.maxRange is None or math.dist(mech.pos, position) <= weapon.maxRange


def _average_target_armor(target):
    """Return the armor a random, non-aimed hit is expected to face."""
    limbs = target.mechClass.limbList
    return sum(limb.armor for limb in limbs) / len(limbs) if limbs else 0


def _weapon_attacks_this_turn(mech, weapon, ap=None, energy=None):
    """Count complete trigger pulls the current resources can support."""
    ap = mech.ap if ap is None else ap
    energy = mech.energy if energy is None else energy
    if weapon.apCost <= 0:
        return 0
    attacks = ap // weapon.apCost
    if weapon.energyCost > 0:
        attacks = min(attacks, energy // weapon.energyCost)
    if weapon.charges is not None:
        attacks = min(attacks, weapon.charges)
    return max(0, attacks)


def _weapon_damage_per_turn(match_info, mech, target, weapon, *, projected=False, position=None):
    """Estimate expected hull damage from one weapon over a full turn.

    The estimate deliberately mirrors live combat: random limb targeting uses
    average armor, each projectile rolls its own hit chance, and finite ammo,
    AP, and energy cap how often the weapon can fire. ``projected`` estimates
    a fresh turn after moving into range, so it omits the current movement
    penalty and uses the weapon's best practical accuracy ceiling.
    """
    armor = _average_target_armor(target) if target is not None else 0
    damage = weapon.dmg - (armor / 4 if weapon.piercing else armor)
    if damage <= 0:
        return 0, 0
    if projected:
        effective_accuracy = weapon.effective_accuracy(match_info, mech, target)
        chance = weapon._hit_chance(mech, target, effective_accuracy, 0)
        attacks = _weapon_attacks_this_turn(
            mech, weapon, mech.mechClass.apMax, mech.mechClass.energyMax,
        )
    else:
        low, high = weapon.hit_chance_range(match_info, mech, target, target.pos if position is None else position)
        chance = (low + high) / 2
        attacks = _weapon_attacks_this_turn(mech, weapon)
    damage_per_attack = (chance / 100) * damage * weapon.projectileCount
    return damage_per_attack * attacks, chance


def _best_direct_shot(match_info, mech, target):
    """Return the weapon with the highest expected damage this turn."""
    position = _direct_shot_position(match_info, mech, target)
    if position is None:
        return None, 0, 0
    visual_target = target if target in mech.directlyVisibleEnemies else None
    choices = []
    for weapon in mech.mechClass.gunList:
        if not _weapon_can_fire(mech, weapon, position):
            continue
        damage_per_turn, chance = _weapon_damage_per_turn(
            match_info, mech, visual_target, weapon, position=position,
        )
        choices.append((damage_per_turn, chance, weapon))
    if not choices:
        return None, 0, 0
    expected_damage, chance, weapon = max(
        choices, key=lambda choice: (choice[0], choice[1], choice[2].name),
    )
    return weapon, chance, expected_damage


def _best_dps_approach(match_info, mech, *, assigned_target=None, shots=None):
    """Find a worthwhile firing position for the assigned or chosen contact."""
    if mech.squad.manualOrder and getattr(mech.squad.currentGoal, "kind", "") != "attack":
        return None
    if shots is None:
        shots = {target: _best_direct_shot(match_info, mech, target) for target in _known_targets(mech)}
    targets = shots if assigned_target is None else (assigned_target,)
    best = None
    for target in targets:
        position = _direct_shot_position(match_info, mech, target)
        if position is None or math.dist(mech.pos, position) <= 1.5:
            continue
        _, _, current_dps = shots.get(target, (None, 0, 0))
        visual_target = target if target in mech.directlyVisibleEnemies else None
        for weapon in mech.mechClass.gunList:
            if weapon.isLauncher or weapon.hp <= 0 or weapon.charges == 0:
                continue
            projected_dps, _ = _weapon_damage_per_turn(
                match_info, mech, visual_target, weapon, projected=True,
            )
            if projected_dps >= max(1, current_dps * AI_DPS_MOVEMENT_IMPROVEMENT):
                if best is None or projected_dps > best[0]:
                    best = projected_dps, target, weapon
    return best


def _choose_target(match_info, squad, mech, shots, assigned_target):
    """Use the assignment if a legal shot exists, otherwise consider local options."""
    visible = set(mech.directlyVisibleEnemies)
    aggressive_fire = _attack_ordered(squad) or _direct_ammo_ratio(mech) >= AI_GOOD_AMMO_THRESHOLD
    choices = []
    for target, (weapon, chance, expected_damage) in shots.items():
        if weapon is None or chance <= 0:
            continue
        if target not in visible and (not aggressive_fire or chance < AI_FIRE_ACCURACY_THRESHOLD):
            continue
        if target is assigned_target:
            return target, weapon, chance
        position = _direct_shot_position(match_info, mech, target)
        distance = math.dist(mech.pos, position)
        if "anti_swarm" in mech.mechClass.roles:
            condition = target.mechClass.condition if target in visible else 100
            rank = (target in visible, -condition, -distance, expected_damage, chance)
        else:
            rank = (target in visible, expected_damage, chance, -distance)
        choices.append((rank, target, weapon, chance))
    if not choices:
        return None, None, 0
    _, target, weapon, chance = max(choices, key=lambda choice: (choice[0], choice[1].name))
    return target, weapon, chance


def _received_attack_order(match, mech):
    order = mech.receivedAttackOrder
    if order is not None and match.matchRound - order[2] <= OBSERVED_GROUP_CONTACT_AGE:
        return order
    mech.receivedAttackOrder = None
    return None


def _shared_attack_fix(match, team, target, shared_visual):
    if target in shared_visual:
        return shared_visual[target]
    memory = team.radarContacts.get(target)
    if memory is not None:
        return coordination.radar_fix(match, memory)
    evidence = team.presence.evidence.get(("contact", id(target)))
    if evidence is not None and match.matchRound - evidence.round <= OBSERVED_GROUP_CONTACT_AGE:
        return evidence.position, evidence.velocity, evidence.round
    return None


def _select_primary_target(match, squad, contacts, shared_visual):
    """Give the formation a shared target backed by a current or saved fix."""
    if squad.combinedAttack is not None and squad.combinedAttack.state == "attacking":
        return squad.primaryTarget
    choices = []
    for target in dict.fromkeys([*contacts, *shared_visual]):
        position = next((point for mech in squad.mechList
                         if (point := _direct_shot_position(match, mech, target)) is not None), None)
        if position is None and target in shared_visual:
            position = shared_visual[target][0]
        if position is not None:
            choices.append((math.dist(squad.squadLead.pos, position), target.name, target))
    squad.primaryTarget = min(choices, key=lambda choice: choice[:2])[-1] if choices else None
    return squad.primaryTarget


def _artillery_position_is_safe(match_info, shooter, weapon, position):
    """Reject an explosive impact whose scatter-and-blast area reaches allies."""
    ammo = weapon.selected_ammo
    if ammo.payload not in {"explosive", "incendiary"}:
        return True
    profile = weapon.launcher_profile(math.dist(shooter.pos, position), match_info, shooter)
    if profile is None:
        return False
    danger_radius = ammo.blastRadius + profile["inaccuracy"]
    return not any(
        entity is not shooter
        and entity.team is shooter.team
        and math.dist(entity.pos, position) <= danger_radius
        for entity in match_info.entities
    )


def _artillery_target_position(match_info, shooter, weapon, target, fallback_position=None):
    """Prefer a safe lead, then the target cell; hold fire if both are unsafe."""
    visible = radar.team_has_visual_contact(shooter, target)
    known = visible or target in shooter.team.radarContacts
    lead = artillery.predict_launcher_lead(match_info, weapon, target, shooter) if known or fallback_position is None else None
    if lead is not None and _artillery_position_is_safe(match_info, shooter, weapon, lead):
        return lead
    target_position = (list(fallback_position) if not known and fallback_position is not None
                       else list(target.pos) if visible else radar.contact_position(shooter, target))
    if _artillery_position_is_safe(match_info, shooter, weapon, target_position):
        return target_position
    return None


def _fire_support_shot(match_info, mech, *, target=None, position=None, smoke=False, launch=True):
    """Select a usable payload and optionally launch it using current resources."""
    payloads = {"smoke"} if smoke else {"explosive", "incendiary"}
    if mech not in match_info.entities or not radar.can_receive_team_data(mech):
        return False
    for weapon in mech.mechClass.gunList:
        if not weapon.isLauncher or weapon.hp <= 0:
            continue
        if weapon.apCost > mech.ap or weapon.energyCost > mech.energy:
            continue
        original_ammo = weapon.selectedAmmoIndex
        for index, ammo in enumerate(weapon.ammoTypes):
            if ammo.payload not in payloads or ammo.charges == 0:
                continue
            weapon.select_ammo(index)
            aim = list(position) if position is not None else None
            if target is not None:
                aim = _artillery_target_position(match_info, mech, weapon, target, aim)
            if aim is None or weapon.launcher_profile(math.dist(mech.pos, aim), match_info, mech) is None:
                continue
            if not _artillery_position_is_safe(match_info, mech, weapon, aim):
                continue
            if launch and weapon.launchAt(match_info, aim, shooter=mech):
                return True
            if not launch:
                weapon.select_ammo(original_ammo)
                return True
        weapon.select_ammo(original_ammo)
    return False


def execute_squad_combat(match_info, squad=None):
    """Execute combat and retain its resulting assessment for debug inspection."""
    squad = squad or match_info.pov.squad
    fired = _execute_squad_combat(match_info, squad)
    if not squad.playerControlled:
        squad.logAI(match_info, f"Combat: {squad.combatPosture}; fired {len(fired)} mech(s); "
                    f"assessment {squad.engagementAssessment}; damage given/received "
                    f"{squad.damageGiven:.0f}/{squad.damageReceived:.0f}; avoid={squad.avoidContact}.")
    return fired


def _fire_while_waiting_for_support(match_info, squad):
    """Take at most one safe opportunity shot per mech while the team closes."""
    order = squad.combinedAttack
    if (match_info.matchRound < order.join_rounds[squad]
            or squad.damageReceived > order.starting_damage[squad] or _fire_suppressed(squad)):
        return []
    fired = []
    for mech in list(squad.mechList):
        visible = [target for target in mech.directlyVisibleEnemies if target in match_info.entities]
        threats = [*order.target_positions.values(), *(item.position for _, item in order.observed_group.contacts),
                   *(target.pos for target in visible)]
        if any(math.dist(mech.pos, point) <= coordination.WAIT_CONTACT_RADIUS for point in threats):
            continue
        for target in visible:
            if id(target) not in order.target_positions:
                continue
            weapon, chance, damage = _best_direct_shot(match_info, mech, target)
            if weapon is not None and chance >= AI_APPROACH_ACCURACY_THRESHOLD and damage > 0:
                if weapon.shootAt(match_info, target.pos, shooter=mech):
                    fired.append(mech)
                    break
    return fired


def _execute_squad_combat(match_info, squad=None):
    """Run one bounded, visibility-limited combat pass for a non-player squad.

    Direct weapons fire at visual threats whenever a shot can land. Mechs with
    healthy direct-ammo reserves, or an explicit attack order, may also engage
    sensed contacts at 65% or better. Attack orders retain a primary target so
    movement can close toward an 80% chance; artillery remains command-only.
    """
    squad = squad or match_info.pov.squad
    if not squad.mechList:
        return []
    squad.updateSpreadFormation(match_info)
    reinforcements.prepare(match_info, squad)
    if match_info.raidObjective is not None:
        match_info.raidObjective.update_defense(match_info, squad.team)
    if not squad.playerControlled:
        recon.prepare(match_info, squad)
    urgent = recon.emergency(match_info, squad)
    if urgent and not squad.playerControlled:
        squad.combinedAttack = None
        if ambush.waiting(squad):
            squad.releaseAmbush()
    if not squad.playerControlled:
        coordination.plan(match_info, squad.team)
        if coordination.waiting(squad):
            _issue_artillery_call(match_info, squad)
            return []
    if not squad.playerControlled:
        ambush.update(match_info, squad)
        if ambush.waiting(squad) and not squad.fleeOrdered and squad.combatPosture != "retreat":
            _issue_artillery_call(match_info, squad)
            return []
    if not squad.playerControlled:
        retreating = squad.combatPosture == "retreat" or squad.fleeOrdered
        for mech in list(squad.mechList):
            for ability in mech.mechClass.hull.abilities:
                if urgent and not ability.aiDuringThreatResponse:
                    continue
                if retreating or not _fire_suppressed(squad) or ability.aiDuringFireSuppression:
                    ability.try_ai_use(match_info, mech, retreating=retreating)
    smoke_recipient = None
    if squad.combatPosture == "retreat" and squad.inCombat:
        smoke_recipient = _issue_retreat_smoke_call(match_info, squad)
    if squad.playerControlled or _fire_suppressed(squad):
        if not squad.playerControlled:
            reinforcements.consider(match_info, squad, list(dict.fromkeys(
                target for mech in squad.mechList for target in _known_targets(mech))))
            _issue_artillery_call(match_info, squad, smoke_recipient)
        return []
    if urgent:
        reinforcements.consider(match_info, squad, list(dict.fromkeys(
            target for mech in squad.mechList for target in _known_targets(mech))))
        _issue_artillery_call(match_info, squad, smoke_recipient)
        return []
    if coordination.waiting_for_support(match_info, squad):
        return _fire_while_waiting_for_support(match_info, squad)
    artillery_shooters = recon.scout_fire(match_info, squad)

    contacts = list(dict.fromkeys(
        target for mech in squad.mechList for target in _known_targets(mech)
    ))
    incoming_artillery_call = None
    if squad.manualOrder and squad.manualAttackTarget in contacts:
        incoming_artillery_call = squad.manualAttackTarget
    squad.assignedTargets = {}
    _assess_engagement(match_info, squad, contacts)
    reinforcements.consider(match_info, squad, contacts)
    artillery_shooters.update(_issue_artillery_call(match_info, squad, smoke_recipient))
    if squad.avoidContact:
        squad.primaryTarget = None
        return []

    shared_visual = {
        target: coordination.visual_fix(match_info, target) for target in {
            enemy for ally in squad.team.squadsList for observer in ally.mechList
            if radar.can_send_team_data(observer)
            for enemy in observer.directlyVisibleEnemies if enemy in match_info.entities
        }
    }
    _assign_anti_heavy_focus(squad, contacts)
    primary_target = _select_primary_target(match_info, squad, contacts, shared_visual)
    approach_targets = []
    fired = []
    order = squad.combinedAttack
    follows_group = order is not None and order.observed_group is not None
    can_advance = not (follows_group or squad.spreadFormation) and (
        squad.engagementAssessment != "unclear" or _attack_ordered(squad)
    )
    if squad.manualOrder and getattr(squad.currentGoal, "kind", "") != "attack":
        can_advance = False
    committed = _attack_ordered(squad) or squad.engagementAssessment == "favorable"
    for mech in list(squad.mechList):
        mech.approachTarget = None
        mech.approachWeapon = None
        if (squad.spreadFormation and mech is not squad.squadLead and mech.mp > 0
                and _can_begin_movement(mech, squad.movementMode)
                and any(other is not mech and math.dist(mech.pos, other.pos) < SPREAD_SPACING
                        for other in squad.mechList)):
            # Keep this follower's AP available to open the gap during movement.
            continue
        # Fire selection and approach evaluation use the same pre-action scores.
        shots = {contact: _best_direct_shot(match_info, mech, contact) for contact in _known_targets(mech)}
        received = _received_attack_order(match_info, mech)
        assigned = received[0] if received is not None else None
        if radar.can_receive_team_data(mech):
            order_target = squad.manualAttackTarget or squad.assignedTargets.get(mech)
            if order_target is None and (follows_group or committed and can_advance
                                         and not any(shot[0] for shot in shots.values())):
                order_target = primary_target
            if order_target is not None:
                fix = _shared_attack_fix(match_info, squad.team, order_target, shared_visual)
                if fix is not None:
                    received = (order_target, coordination.projected_position(match_info, fix), fix[2])
                    mech.receivedAttackOrder = received
                elif received is not None and received[0] is not order_target:
                    mech.receivedAttackOrder = received = None
                assigned = order_target if order_target in shots or (received and received[0] is order_target) else None
            elif any(shot[0] for shot in shots.values()):
                assigned = None
        if assigned is not None:
            squad.assignedTargets[mech] = assigned
        else:
            squad.assignedTargets.pop(mech, None)
        target, weapon, _ = _choose_target(match_info, squad, mech, shots, assigned)
        intended_target = assigned or target
        approach = _best_dps_approach(match_info, mech, assigned_target=intended_target, shots=shots) if can_advance else None
        if approach is not None:
            _, approach_target, approach_weapon = approach
            # Preserve AP for the move. Firing a weak sidearm first would
            # repeatedly prevent a melee or short-range weapon from closing.
            mech.approachTarget = approach_target
            mech.approachWeapon = approach_weapon
            squad.assignedTargets.setdefault(mech, approach_target)
            approach_targets.append(approach_target)
            target = weapon = None
        elif (can_advance and assigned is not None and received is not None and received[0] is assigned
              and _direct_shot_position(match_info, mech, assigned) is None):
            mech.approachTarget = assigned
            approach_targets.append(assigned)
        if _attack_ordered(squad):
            for contact, (_, contact_chance, _) in shots.items():
                if contact_chance < AI_APPROACH_ACCURACY_THRESHOLD:
                    approach_targets.append(contact)
        sustain_fire = _can_sustain_direct_fire(mech)
        while target is not None:
            squad.assignedTargets.setdefault(mech, target)
            position = _direct_shot_position(match_info, mech, target)
            if position is None or not weapon.shootAt(match_info, list(position), shooter=mech):
                break
            if mech not in fired:
                fired.append(mech)
            if not sustain_fire:
                break
            # The shot changed resources and may have altered the target.
            shots = {contact: _best_direct_shot(match_info, mech, contact) for contact in _known_targets(mech)}
            target, weapon, _ = _choose_target(match_info, squad, mech, shots, squad.assignedTargets[mech])
        if incoming_artillery_call is not None and mech not in artillery_shooters:
            _fire_support_shot(match_info, mech, target=incoming_artillery_call)
    if squad.engagementAssessment == "favorable":
        squad.primaryTarget = getattr(squad, "strongestObservedThreat", None)
    elif _attack_ordered(squad) or approach_targets:
        leader_target = squad.assignedTargets.get(squad.squadLead)
        if leader_target in approach_targets:
            squad.primaryTarget = leader_target
        else:
            squad.primaryTarget = primary_target if primary_target in approach_targets else next(iter(approach_targets), None)
    else:
        squad.primaryTarget = None
    if squad.combinedAttack is not None:
        coordination.update(match_info, squad.team)
    return fired


def _energy_floor(mech, movement_mode):
    """Return the reserve a movement mode must leave after every step."""
    floor, _ = ENERGY_RESERVE_BANDS[movement_mode]
    return math.ceil(mech.mechClass.energyMax * floor)


def _energy_ceiling(mech, movement_mode):
    """Return the charge required to begin a new movement burst."""
    _, ceiling = ENERGY_RESERVE_BANDS[movement_mode]
    return math.ceil(mech.mechClass.energyMax * ceiling)


def _can_begin_movement(mech, movement_mode):
    """Recharge before a new burst; keep an active burst until its reserve floor."""
    return mech.energy >= _energy_ceiling(mech, movement_mode) or (
        mech.movementBurstMode == movement_mode
        and mech.energy >= _energy_floor(mech, movement_mode)
    )


def _in_patrol_corridor(position, patrol_route):
    """Return whether a cell is on or one tile beside the selected route."""
    return any(
        max(abs(position[0] - route_tile[0]), abs(position[1] - route_tile[1]))
        <= ROAD_PATROL_WIGGLE_RADIUS
        for route_tile in patrol_route
    )


def _legal_steps(match_info, mech, movement_mode, roadway_only=False, patrol_route=()):
    """Yield shared-rules steps that obey a squad's energy reserve policy."""
    restrict_to_corridor = (
        roadway_only
        and patrol_route
        and _in_patrol_corridor(mech.pos, patrol_route)
    )
    for offset_x, offset_y in _ADJACENT_OFFSETS:
        position = [mech.pos[0] + offset_x, mech.pos[1] + offset_y]
        energy_cost, reason = mech.moveCostTo(match_info, position)
        if reason is None and mech.energy - energy_cost >= _energy_floor(mech, movement_mode):
            if restrict_to_corridor and not _in_patrol_corridor(position, patrol_route):
                continue
            yield position, energy_cost


def _is_border_position(match_info, position):
    """Return whether a coordinate is an exit tile around the generated map."""
    x, y = position
    return x in (0, match_info.mapWidth - 1) or y in (0, match_info.mapHeight - 1)


def _flee_destination(match_info, mech):
    """Pick the closest exit, preferring one farther from known threats."""
    exits = [
        (x, y)
        for y in range(match_info.mapHeight)
        for x in range(match_info.mapWidth)
        if _is_border_position(match_info, (x, y))
    ]
    threats = list(dict.fromkeys(
        [*mech.directlyVisibleEnemies, *mech.trackedEnemies]
    ))
    return min(
        exits,
        key=lambda position: (
            math.dist(mech.pos, position),
            -min((math.dist(position, enemy.pos) for enemy in threats), default=0),
            position,
        ),
    )


def _move_fleeing_mech(match_info, mech):
    """Run one mech double-time toward an exit, avoiding known enemies en route."""
    moved = []
    if _is_border_position(match_info, mech.pos):
        mech.flee(match_info)
        return moved
    destination = _flee_destination(match_info, mech)
    threats = list(dict.fromkeys(
        [*mech.directlyVisibleEnemies, *mech.trackedEnemies]
    ))
    while mech.ap > 0 and mech.mp > 0:
        current_distance = math.dist(mech.pos, destination)
        steps = [
            (math.dist(position, destination), energy_cost, position)
            for position, energy_cost in _legal_steps(match_info, mech, "double_time")
        ]
        progressing = [step for step in steps if step[0] < current_distance]
        if not progressing:
            break
        _, _, position = min(
            progressing,
            key=lambda step: (
                step[0],
                -min((math.dist(step[2], enemy.pos) for enemy in threats), default=0),
                step[1], step[2],
            ),
        )
        if not mech.moveTo(match_info, position, announce=False):
            break
        moved.append(mech)
        if _is_border_position(match_info, mech.pos):
            mech.flee(match_info)
            break
    return moved


def execute_squad_flee(match_info, squad=None):
    """Withdraw every mech independently at double time until it exits safely."""
    squad = squad or match_info.pov.squad
    if not squad.mechList:
        return []
    squad.orderFlee()
    for mech in list(squad.mechList):
        for ability in mech.mechClass.hull.abilities:
            ability.try_ai_use(match_info, mech, retreating=True)
    moved = []
    # Fleeing deliberately drops formation: preserving each mech is more
    # important than waiting for a damaged straggler while under pressure.
    for mech in list(squad.mechList):
        moved.extend(_move_fleeing_mech(match_info, mech))
    return moved


def _nearest_roadway(match_info, position):
    """Return the nearest road/tunnel tile so an off-road patrol can join it."""
    roads = [
        cell.pos
        for row in match_info.map
        for cell in row
        if _is_roadway(match_info, cell.pos)
    ]
    return _nearest_location(position, roads) if roads else None


def _leader_needs_regroup(squad, leader_range, match_info=None):
    """Return whether any follower needs range or spacing correction."""
    leader = squad.squadLead
    road_patrol = _road_patrol_active(squad) and bool(squad.patrolRoute)
    for mech in squad.mechList:
        if mech is leader:
            continue
        nearest = min(math.dist(mech.pos, other.pos) for other in squad.mechList if other is not mech)
        # Road patrols may file close together on narrow roads. Applying
        # off-road spacing here can leave the leader waiting indefinitely.
        max_spacing = SPREAD_TEAMMATE_DISTANCE if squad.spreadFormation else MAX_TEAMMATE_DISTANCE
        too_close = nearest < FORMATION_SPACING and not road_patrol
        if math.dist(mech.pos, leader.pos) > leader_range or nearest > max_spacing or too_close:
            return True
        if match_info is not None and tuple(mech.pos) not in formation_area(match_info, mech, leader_range):
            return True
    return False


def _leader_step_keeps_formation(squad, position, leader_range):
    """Keep off-road followers one step inside the leader's hard tether."""
    preferred_range = preferred_formation_radius(leader_range) + int(squad.spreadFormation)
    advance_range = min(leader_range, preferred_range + math.sqrt(2))
    teammate_distance = SPREAD_TEAMMATE_DISTANCE if squad.spreadFormation else PREFERRED_TEAMMATE_DISTANCE
    distances = [math.dist(mech.pos, position) for mech in squad.mechList if mech is not squad.squadLead]
    return not distances or (max(distances) <= advance_range
                             and min(distances) <= teammate_distance + math.sqrt(2))


def _move_into_weapon_range(match_info, mech, movement_mode, *, leader_range=None, follower_range=None):
    """Close over successive turns until the chosen weapon is effective."""
    if getattr(mech.squad.currentGoal, "kind", "") == "return_to_defend" and not _attack_ordered(mech.squad):
        return []
    target = getattr(mech, "approachTarget", None)
    weapon = getattr(mech, "approachWeapon", None)
    if target is None or not _can_begin_movement(mech, movement_mode):
        return []
    position = _direct_shot_position(match_info, mech, target) if target in match_info.entities else None
    if position is None:
        received = _received_attack_order(match_info, mech)
        if received is None or received[0] is not target:
            return []
        from .formation import destination_route
        floor = _energy_floor(mech, movement_mode)
        route = destination_route(match_info, mech, received[1], mech.mechClass.energyMax - floor, stop_radius=1)
        moved = []
        for step in route:
            if leader_range is not None and (
                _leader_needs_regroup(mech.squad, leader_range, match_info)
                or not _leader_step_keeps_formation(mech.squad, step, leader_range)
            ):
                break
            if follower_range is not None and math.dist(step, mech.squad.squadLead.pos) > follower_range:
                break
            cost, reason = mech.moveCostTo(match_info, step)
            if reason or mech.energy - cost < floor or not mech.moveTo(match_info, step, announce=False):
                break
            moved.append(mech)
        return moved
    if weapon is None:
        return []
    visual_target = target if target in mech.directlyVisibleEnemies else None
    moved = []
    while True:
        if leader_range is not None and _leader_needs_regroup(mech.squad, leader_range, match_info):
            break
        # Compare stationary, full-turn output so movement penalties and AP
        # already spent walking cannot make a mech chase forever.
        preview = copy.copy(mech)
        preview.speed = 0
        preview.ap = mech.mechClass.apMax
        preview.energy = mech.mechClass.energyMax
        current_dps, _ = _weapon_damage_per_turn(match_info, preview, visual_target, weapon, position=position)
        ideal_dps, _ = _weapon_damage_per_turn(
            match_info, preview, visual_target, weapon, projected=True,
        )
        in_range = weapon.maxRange is None or math.dist(mech.pos, position) <= weapon.maxRange
        if in_range and current_dps * AI_DPS_MOVEMENT_IMPROVEMENT >= ideal_dps:
            break
        current_distance = math.dist(mech.pos, position)
        candidates = [
            (math.dist(step, position), energy_cost, step)
            for step, energy_cost in _legal_steps(match_info, mech, movement_mode)
        ]
        candidates = [candidate for candidate in candidates if candidate[0] < current_distance
                      and (leader_range is None or _leader_step_keeps_formation(mech.squad, candidate[2], leader_range))]
        if not candidates:
            break
        _, _, step = min(candidates, key=lambda candidate: (candidate[0], candidate[1], candidate[2]))
        if not mech.moveTo(match_info, step, announce=False):
            break
        moved.append(mech)
    return moved


def _squad_ready_to_advance(squad):
    """Return whether every squad member has recharged for its next movement burst.

    Once the squad is both regrouped and spaced, the leader holds until every
    member has recovered to the selected movement mode's ceiling.  This lets
    catch-up movement use costly terrain without splitting the formation.
    """
    return all(
        mech.energy >= _energy_ceiling(mech, squad.movementMode)
        for mech in squad.mechList
    )


def _move_leader(match_info, squad, leader_range, roadway_only):
    """Advance the leader until it reaches its reserve, goal, or regroup hold."""
    leader = squad.squadLead
    if not squad.spreadFormation:
        approach_moves = _move_into_weapon_range(match_info, leader, squad.movementMode,
                                                leader_range=None if roadway_only else leader_range)
        if approach_moves:
            return approach_moves
    if not _squad_ready_to_advance(squad):
        return []
    moved = []
    if not roadway_only:
        from .formation import destination_route
        destination = _leader_destination(match_info, squad)
        if destination is None or _leader_needs_regroup(squad, leader_range, match_info):
            return moved
        staging = coordination.waiting(squad) and squad.combinedAttack.rally_point is not None
        waiting_for_support = (radar.can_receive_team_data(leader)
                               and coordination.waiting_for_support(match_info, squad))
        approach = waiting_for_support and destination == coordination.projected_group_position(
            match_info, squad.combinedAttack.observed_group,
        )
        radius = (coordination.RALLY_RADIUS if staging else
                  coordination.COORDINATED_APPROACH_RADIUS if approach else 0)
        route = destination_route(
            match_info, leader, destination,
            leader.mechClass.energyMax - _energy_floor(leader, squad.movementMode),
            stop_radius=radius,
        )
        for position in route:
            if (_leader_needs_regroup(squad, leader_range, match_info)
                    or not _leader_step_keeps_formation(squad, position, leader_range)):
                break
            if waiting_for_support:
                order = squad.combinedAttack
                contacts = [*order.target_positions.values(), *(item.position for _, item in order.observed_group.contacts)]
                next_distance = min(math.dist(position, contact) for contact in contacts)
                if (next_distance <= coordination.WAIT_CONTACT_RADIUS
                        and next_distance < min(math.dist(leader.pos, contact) for contact in contacts)):
                    break
            energy, reason = leader.moveCostTo(match_info, position)
            if reason or leader.energy - energy < _energy_floor(leader, squad.movementMode):
                break
            if not leader.moveTo(match_info, position, announce=False):
                break
            moved.append(leader)
            if leader.destroyed:
                break
        return moved
    if roadway_only and squad.patrolRoute and tuple(leader.pos) not in squad.patrolRoute:
        from .formation import road_approach_route
        # A nearby road may be disconnected from the assigned patrol. Route
        # to that patrol itself, allowing economical detours around water.
        route = road_approach_route(
            match_info, leader, squad.patrolRoute,
            leader.mechClass.energyMax - _energy_floor(leader, squad.movementMode),
        )
        for position in route:
            if _leader_needs_regroup(squad, leader_range, match_info):
                break
            energy, reason = leader.moveCostTo(match_info, position)
            if reason or leader.energy - energy < _energy_floor(leader, squad.movementMode):
                break
            if not leader.moveTo(match_info, position, announce=False):
                break
            moved.append(leader)
        return moved
    visited = {tuple(leader.pos)}
    while not _leader_needs_regroup(squad, leader_range, match_info):
        destination = _leader_destination(match_info, squad)
        if roadway_only and not _is_roadway(match_info, leader.pos):
            destination = _nearest_roadway(match_info, leader.pos)
        if destination is None:
            break
        current_distance = math.dist(leader.pos, destination)
        steps = [
            (math.dist(position, destination), energy_cost, position)
            for position, energy_cost in _legal_steps(
                match_info, leader, squad.movementMode, roadway_only, squad.patrolRoute,
            )
            if tuple(position) not in visited
        ]
        if not steps:
            break
        progressing_steps = [step for step in steps if step[0] < current_distance]
        if progressing_steps:
            _, _, position = min(
                progressing_steps,
                key=lambda option: (option[1], option[0], option[2]),
            )
        else:
            # A roadside shoulder can be temporarily less direct than the
            # destination. Allow one such step so allied patrols do not lock
            # each other in place on a one-tile road.
            wiggle_steps = [
                step for step in steps
                if step[0] <= current_distance + ROAD_PATROL_WIGGLE_RADIUS
            ]
            if not roadway_only or not wiggle_steps:
                break
            _, _, position = min(wiggle_steps, key=lambda option: (option[0], option[1], option[2]))
        if not leader.moveTo(match_info, position, announce=False):
            break
        visited.add(tuple(position))
        moved.append(leader)
    return moved


def _move_follower(match_info, squad, mech, leader_range, roadway_only):
    """Correct a follower's leader tether and spacing during any regroup."""
    leader = squad.squadLead
    moved = []
    if mech.ap <= 0 or mech.mp <= 0:
        return moved
    spread = squad.spreadFormation and not squad.playerControlled
    if not spread:
        approach_moves = _move_into_weapon_range(match_info, mech, squad.movementMode,
                                                follower_range=preferred_formation_radius(leader_range))
        if approach_moves:
            return approach_moves
    # This includes close-together units: spacing is kept even while another
    # follower is catching up, so the formation does not pile up at the lead.
    if not _can_begin_movement(mech, squad.movementMode):
        return moved
    on_road = roadway_only and _is_roadway(match_info, leader.pos)
    if on_road:
        # Share the column rules with player auto-travel: road followers
        # close without off-road spacing and stay on the connected road.
        from .travel import _follow_road, _road_distances
        if not spread:
            return _follow_road(match_info, squad, mech, _road_distances(match_info, leader))
    from .formation import catchup_route

    nearest = min(math.dist(mech.pos, other.pos) for other in squad.mechList if other is not mech)
    min_spacing = SPREAD_SPACING if spread else FORMATION_SPACING
    teammate_distance = SPREAD_TEAMMATE_DISTANCE if spread else PREFERRED_TEAMMATE_DISTANCE
    preferred_range = preferred_formation_radius(leader_range) + int(spread)
    closest_follower = min((other for other in squad.mechList if other is not leader),
                           key=lambda other: math.dist(other.pos, leader.pos))
    if mech is closest_follower:
        preferred_range = min(preferred_range, teammate_distance)
    preferred_area = formation_area(match_info, mech, preferred_range)
    if tuple(mech.pos) in preferred_area and min_spacing <= nearest <= teammate_distance:
        return moved
    route = catchup_route(match_info, squad, mech, preferred_range, preferred_area,
                          teammate_range=teammate_distance, min_spacing=min_spacing)
    if not route:
        if on_road:
            return _follow_road(match_info, squad, mech, _road_distances(match_info, leader))
        # Use the full tether when terrain leaves no space in the tighter formation.
        area = formation_area(match_info, mech, leader_range)
        fallback_distance = SPREAD_TEAMMATE_DISTANCE if spread else MAX_TEAMMATE_DISTANCE
        if tuple(mech.pos) in area and FORMATION_SPACING <= nearest <= fallback_distance:
            return moved
        route = catchup_route(match_info, squad, mech, leader_range, area, teammate_range=fallback_distance)
    for position in route:
        energy, reason = mech.moveCostTo(match_info, position)
        if reason or mech.energy - energy < _energy_floor(mech, squad.movementMode):
            break
        if not mech.moveTo(match_info, position, announce=False):
            break
        moved.append(mech)
        if mech.destroyed:
            break
    return moved


def execute_squad_movement(match_info, squad=None):
    """Execute movement and log progress or the most likely hold reason."""
    squad = squad or match_info.pov.squad
    start = tuple(squad.squadLead.pos) if squad.squadLead else None
    moved = _execute_squad_movement(match_info, squad)
    if not squad.playerControlled:
        end = tuple(squad.squadLead.pos) if squad.squadLead else None
        reason = ("advanced" if start != end else "no net SL movement") if moved else "holding/blocked"
        if not moved and squad.mechList and not _squad_ready_to_advance(squad):
            reason = "waiting for energy reserves"
        elif not moved and squad.squadLead and _leader_needs_regroup(squad, formation_radius(squad.squadLead), match_info):
            reason = "regrouping/spacing"
        squad.logAI(match_info, f"Movement: {reason}; {squad.movementMode}/{squad.movementBehavior}; "
                    f"SL {start} -> {end}; {len(set(moved))} mech(s) moved.")
        if squad.patrolRoute:
            squad.logAI(match_info, f"Patrol waypoint {squad.patrolRouteIndex + 1}/{len(squad.patrolRoute)} "
                        f"at {squad.patrolRoute[squad.patrolRouteIndex]}; direction {squad.patrolRouteDirection}.")
    return moved


def _execute_squad_movement(match_info, squad=None):
    """Perform visibility-limited AI movement under squad reserve policies.

    Leaders hold to keep followers within 10 tiles and each mech within five
    tiles of a teammate, retaining three-tile off-road spacing. Followers
    keep spacing even while another unit
    is regrouping. After regrouping, the leader waits for every member to
    reach the mode's burst ceiling before advancing. Patrol/defense squads
    follow a recorded road route, reversing at its endpoint, until combat or
    a contact interrupts them. Patrol bursts run from 95 to 85 percent energy,
    normal movement from 90 to 70, and double time from 50 to 20.
    """
    squad = squad or match_info.pov.squad
    if squad.playerControlled or not squad.mechList or squad.squadLead is None:
        return []
    squad.updateSpreadFormation(match_info)
    reinforcements.prepare(match_info, squad)
    if match_info.raidObjective is not None:
        match_info.raidObjective.update_defense(match_info, squad.team)

    if squad.fleeOrdered or squad.shouldLeaveBattlefield:
        return execute_squad_flee(match_info, squad)

    recon.prepare(match_info, squad)
    if recon.emergency(match_info, squad):
        return recon.reposition(match_info, squad)

    coordination.update(match_info, squad.team)

    leader_range = formation_radius(squad.squadLead)
    roadway_only = _road_patrol_active(squad)
    if roadway_only:
        _ensure_road_patrol(match_info, squad)
        if _patrol_interrupted(squad):
            # An overwhelmed patrol abandons the route and follows the
            # leader's avoidance destination instead of freezing in place.
            if squad.avoidContact:
                roadway_only = False
            else:
                return []
        else:
            roadway_only = bool(squad.patrolRoute)
    moved = _move_leader(match_info, squad, leader_range, roadway_only)
    for mech in list(squad.mechList):
        if mech is squad.squadLead:
            continue
        moved.extend(_move_follower(match_info, squad, mech, leader_range, roadway_only))
    return moved


# TODO(ai-execution): extend this bounded movement pass into a planner that
# consumes only team-shared vision, radar contacts, squad readiness, and
# current goals. It should emit typed orders (advance, hold, scout, engage,
# support, withdraw) that a separate action executor can validate through the
# normal movement/combat rules. Do not call player command menus or inspect
# enemy-only state here.
