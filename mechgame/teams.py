"""Squad and team coordination, reporting, and map placement."""

import random
from dataclasses import dataclass

__all__ = ["MapVisibilityFlags", "Squad", "Team"]


MOVEMENT_MODES = {"patrol", "move", "double_time"}
MOVEMENT_BEHAVIORS = {"formation", "road_patrol"}
COMBAT_POSTURES = {"engage", "attack", "hold_fire", "stealth", "retreat"}


@dataclass
class MapVisibilityFlags:
    """Policy controls for a team's strategic-map fog of war."""

    debug_reveal_all: bool = False
    # Scenario-granted terrain knowledge used by the simulation.
    show_all_terrain: bool = False
    show_all_objectives: bool = False
    remember_explored_terrain: bool = True
    show_friendly_entities: bool = True
    show_visual_enemies: bool = True
    show_radar_contacts: bool = True
    show_known_effects: bool = True
    debug_reveal_terrain: bool = False


class Squad:
    """Ordered group of mechs that acts together and shares intelligence."""
    ROLE_CAPABILITY_THRESHOLD = 60
    COMBAT_EFFECTIVE_FORCE_RATIO = 0.40

    def __init__(self, squadName, squadList, squadRole, playerControlled = False):
        self.name = squadName
        self.mechList = squadList #in order of command
        self.squadLead = self.mechList[0] if self.mechList else None

        self.role = squadRole
        self.playerControlled = playerControlled
        self.playerCommandable = playerControlled
        self.manualOrder = False
        self.manualAttackTarget = None
        self.manualAttackPosition = None
        self.autoTravelEnabled = False
        self.travelWarnings = set()
        # Movement policy is deliberately separate from formation behavior.
        # A leader/planner may, for example, order a road patrol at normal
        # speed or double time without changing the squad's assigned mission.
        self.movementMode = "move"
        self.movementBehavior = "formation"
        self.spreadFormation = False
        self.spreadFormationThreatRound = -1
        # The leader's initial combat order. ``attack`` permits committed
        # fire and artillery; stealth/hold-fire/retreat suppress firing.
        self.combatPosture = "engage"
        self.primaryTarget = None
        self.assignedTargets = {}
        self.reinforcementRequest = None
        self.supportRequests = []
        self.soundContacts = []
        self.unknownThreatRound = -100
        self.unknownThreatSerial = 0
        self.unknownThreatPositions = {}
        self.investigationPosition = None
        self.investigationPlannedRound = -1
        self.observedEnemyForce = 0
        self.nearbyFriendlyForce = 0
        self.avoidContact = False
        self.avoidanceTarget = None
        self.damageGiven = 0
        self.damageReceived = 0
        self.engagementAssessment = "unassessed"
        # Road patrols keep an ordered copy of the selected generated route.
        # The cursor and direction make a route repeat by walking back along
        # it when it reaches an end, without needing to regenerate the map.
        self.patrolRoute = ()
        self.patrolRouteId = None
        self.patrolRouteIndex = 0
        self.patrolRouteDirection = 1
        # Teams hand down matching objective records to AI squads only.
        self.currentGoal = None
        self.currentGoals = []
        self.goalHistory = []
        self.macroObjective = ""
        self.microObjective = ""
        self.Ammo = 0
        self.supplies = 0
        self.effectiveness = 100
        self.reportLog = []
        self.aiLog = []
        # Force values use the cross-class balance rule: a mech is worth
        # roughly three combat-ready mechs one size class below it.
        self.combatReadyCount = 0
        self.combatForce = 0
        self.baselineCombatForce = 0
        self.combatEffectiveness = 0
        self.combatEffective = False
        self.shouldLeaveBattlefield = False
        # A flee order is an orderly withdrawal: units preserve both chassis
        # and pilot by reaching a map-edge exit rather than ejecting.
        self.fleeOrdered = False
        self.combinedAttack = None
        self.ambushLocation = None
        self.ambushGroup = ()
        self.ambushTriggered = False
        self.ambushWaitForOrder = False
        self.ambushDistances = {}
        self.ambushDamageBaseline = 0
        self.ambushMech = self.ambushTarget = None
        self.ambushEffectiveRange = None
        self.roleCapabilityFlags = {}
        self.canFulfillCurrentGoal = True
        # Active-radar contacts are shared by every mech in this squad.
        self.radarTrackedEnemies = []
        # TODO(ai-squad-leader): retain the assessed stance and per-mech
        # combat orders here after the planner is implemented. Patrol route
        # state is already stored above because movement executes it today.

        for mech in self.mechList:
            mech.squad = self
        self.refreshCombatForce()

    def roundRefresh(self, matchInfo):
        """Refresh every squad member at the beginning of its round."""
        matchInfo.clearVisuals()
        self.radarTrackedEnemies = []
        for entity in self.mechList:
            if self.ambushLocation is not None and not self.ambushTriggered:
                entity.radarOn = entity.radarPulseActive = False
            entity.roundRefresh(matchInfo)
        self.refreshCombatForce()

    def logAI(self, matchInfo, message):
        """Keep a bounded decision history for the read-only AI debugger."""
        entry = (matchInfo.matchRound, message)
        if not self.aiLog or self.aiLog[-1] != entry:
            self.aiLog.append(entry)
            self.aiLog = self.aiLog[-200:]

    def observeExplosion(self, matchInfo):
        """Let an AI squad leader order wider spacing after a confirmed blast."""
        if self.playerControlled or len(self.mechList) < 2:
            return
        self.spreadFormationThreatRound = matchInfo.matchRound
        if not self.spreadFormation:
            self.spreadFormation = True
            self.logAI(matchInfo, "SL order: spread out after observing an explosion.")

    def updateSpreadFormation(self, matchInfo):
        """Tighten after three rounds with neither observed blasts nor engagements."""
        if self.playerControlled or not self.spreadFormation:
            return
        if any(mech.inCombat and mech.lastCombatSignal not in {"saw an explosion", "caught in an explosion"}
               for mech in self.mechList):
            self.spreadFormationThreatRound = matchInfo.matchRound
        elif matchInfo.matchRound - self.spreadFormationThreatRound >= 3:
            self.spreadFormation = False
            self.logAI(matchInfo, "SL order: tighten formation after three quiet rounds.")

    @staticmethod
    def _combat_force_for_size(size):
        """Convert a size class into the shared three-to-one force scale."""
        return 3 ** (size - 2)

    def refreshCombatForce(self):
        """Refresh force, role capability, and battlefield-withdrawal flags."""
        # The leader may be destroyed or ejected between refreshes. Keeping
        # this invariant here means every caller sees a live leader or None.
        if self.squadLead not in self.mechList:
            self.squadLead = self.mechList[0] if self.mechList else None
        ready_mechs = [mech for mech in self.mechList if mech.combatReady]
        self.combatReadyCount = len(ready_mechs)
        self.combatForce = round(
            sum(
                self._combat_force_for_size(mech.size)
                * mech.mechClass.combatForceMultiplier
                for mech in ready_mechs
            ),
            2,
        )
        if self.baselineCombatForce == 0 and self.combatForce > 0:
            self.baselineCombatForce = self.combatForce
        self._refreshOperationalFlags()
        return self.combatForce

    def roleReadiness(self):
        """Return the best live readiness available for every role in the squad."""
        readiness = {}
        for mech in self.mechList:
            for role, score in mech.roleReadiness.items():
                readiness[role] = max(readiness.get(role, 0), score)
        return readiness

    def _refreshOperationalFlags(self):
        """Turn mech readiness into squad-level capability and retreat signals."""
        readiness = self.roleReadiness()
        self.roleCapabilityFlags = {
            role: score >= self.ROLE_CAPABILITY_THRESHOLD
            for role, score in readiness.items()
        }
        required_roles = getattr(self.currentGoal, "required_roles", ())
        self.canFulfillCurrentGoal = self.canFillRoles(required_roles)
        self.combatEffectiveness = round(
            (self.combatForce / self.baselineCombatForce) * 100,
            1,
        ) if self.baselineCombatForce else 0
        self.combatEffective = (
            self.combatReadyCount > 0
            and self.combatForce >= self.baselineCombatForce * self.COMBAT_EFFECTIVE_FORCE_RATIO
        )
        # A squad must withdraw when its force is spent or none of its mechs
        # can still provide a useful stated role without team support.
        self.shouldLeaveBattlefield = (
            not self.combatEffective
            or bool(self.mechList) and all(mech.shouldFlee for mech in self.mechList)
        )

    def canFillRoles(self, required_roles):
        """Return whether the squad currently supplies every requested role."""
        return all(self.roleCapabilityFlags.get(role, False) for role in required_roles)

    def setMovementPolicy(self, mode=None, behavior=None):
        """Set validated movement reserve and formation behavior preferences."""
        if mode is not None:
            if mode not in MOVEMENT_MODES:
                raise ValueError(f"Unknown movement mode '{mode}'.")
            self.movementMode = mode
        if behavior is not None:
            if behavior not in MOVEMENT_BEHAVIORS:
                raise ValueError(f"Unknown movement behavior '{behavior}'.")
            self.movementBehavior = behavior

    def setCombatPosture(self, posture):
        """Set the leader's validated squad-wide firing posture."""
        if posture not in COMBAT_POSTURES:
            raise ValueError(f"Unknown combat posture '{posture}'.")
        self.combatPosture = posture

    def orderFlee(self):
        """Order an orderly, double-time withdrawal to the nearest map edge."""
        self.fleeOrdered = True
        self.setCombatPosture("retreat")
        self.setMovementPolicy(mode="double_time", behavior="formation")

    def beginAmbush(self, location, wait_for_order=False):
        """Stage quietly, then release on the squad's best damage opportunity."""
        if len(location) != 2 or not all(isinstance(value, int) for value in location):
            raise ValueError("An ambush location must be an integer coordinate pair.")
        self.ambushLocation = tuple(location)
        self.ambushGroup = ()
        self.fleeOrdered = False
        self.setCombatPosture("engage")
        self.setMovementPolicy(mode="move", behavior="formation")
        self.avoidContact = False
        self.avoidanceTarget = None
        self.primaryTarget = None
        self.ambushTriggered = False
        self.ambushWaitForOrder = wait_for_order
        self.ambushDistances = {}
        self.ambushDamageBaseline = self.damageReceived
        self.stopRoadPatrol()
        for mech in self.mechList:
            mech.radarOn = mech.radarPulseActive = False
            mech.approachTarget = mech.approachWeapon = None

    def releaseAmbush(self):
        """Spring this ambush and release its nearby supporting ambushes."""
        self.ambushTriggered = True
        for squad in self.ambushGroup:
            if (squad is not self and squad.team is self.team and squad.mechList
                    and self in squad.ambushGroup
                    and not squad.fleeOrdered and squad.combatPosture != "retreat"
                    and squad.ambushLocation is not None and self.ambushLocation is not None
                    and sum((squad.ambushLocation[i] - self.ambushLocation[i]) ** 2 for i in (0, 1)) <= 12 ** 2):
                # Set directly: group releases must not recursively cascade
                # across the map through overlapping ambush networks.
                squad.ambushTriggered = True

    def cancelFleeOrder(self):
        """Clear a voluntary withdrawal order without restoring an old stance."""
        self.fleeOrdered = False

    def beginRoadPatrol(self, route_id, route_tiles):
        """Assign one recorded road route to this squad's leader.

        The supplied tiles are immutable map coordinates from ``MapFeatures``.
        A patrol starts at the route tile nearest the leader, then reverses at
        either endpoint so it can repeat even on a non-circuit road.
        """
        if len(route_tiles) < 2:
            raise ValueError("A road patrol needs at least two roadway tiles.")
        self.patrolRoute = tuple(tuple(tile) for tile in route_tiles)
        self.patrolRouteId = route_id
        self.patrolRouteIndex = min(
            range(len(self.patrolRoute)),
            key=lambda index: (
                (self.patrolRoute[index][0] - self.squadLead.pos[0]) ** 2
                + (self.patrolRoute[index][1] - self.squadLead.pos[1]) ** 2,
                index,
            ),
        ) if self.squadLead else 0
        # Start toward the longer remaining leg rather than immediately
        # shuttling into a nearby dead end beside the deployment/base.
        self.patrolRouteDirection = -1 if self.patrolRouteIndex > (len(self.patrolRoute) - 1) / 2 else 1
        self.setMovementPolicy(mode="patrol", behavior="road_patrol")

    def stopRoadPatrol(self):
        """Clear the active route while leaving ordinary formation movement on."""
        self.patrolRoute = ()
        self.patrolRouteId = None
        self.patrolRouteIndex = 0
        self.patrolRouteDirection = 1
        if self.movementBehavior == "road_patrol":
            self.movementBehavior = "formation"

    @property
    def inCombat(self):
        """Return whether any squad member has entered combat."""
        return any(mech.inCombat for mech in self.mechList)

    def statusReport(self):
        """Return a squad readiness summary for the player or future AI."""
        if not self.mechList:
            return f"{self.name}: no operational mechs remain."

        averageIntegrity = sum(mech.mechClass.condition for mech in self.mechList) / len(self.mechList)
        damagedModules = sum(
            module.status < 2
            for mech in self.mechList
            for part in mech.mechClass.limbList
            for module in part.modsList
        )
        totalModules = sum(
            len(part.modsList)
            for mech in self.mechList
            for part in mech.mechClass.limbList
        )
        mostDamaged = min(self.mechList, key=lambda mech: mech.mechClass.condition)

        # The squad panel needs a readiness signal, not a long inventory.
        # Average every weapon's readiness for each mech. Direct weapons with
        # unlimited charges are always fully ready; launchers instead use the
        # readiness of their selectable shell pools.
        ammoSummary = []
        for mech in self.mechList:
            ammoPercentages = []
            for weapon in mech.mechClass.gunList:
                if weapon.isLauncher:
                    for ammo in weapon.ammoTypes:
                        if ammo.charges is not None and ammo.maxCharges:
                            ammoPercentages.append(ammo.charges / ammo.maxCharges)
                    continue
                if weapon.charges is None:
                    ammoPercentages.append(1)
                elif weapon.maxCharges:
                    ammoPercentages.append(weapon.charges / weapon.maxCharges)
            averageAmmo = round((sum(ammoPercentages) / len(ammoPercentages)) * 100) if ammoPercentages else 100
            ammoSummary.append(f"{mech.pilot.display_name} {averageAmmo}%")
        ammunition = " | ".join(ammoSummary) if ammoSummary else "none"

        return "\n".join([
            f"{self.name} squad status",
            f"Average integrity: {round(averageIntegrity)}% | Damaged modules: {damagedModules}/{totalModules}",
            f"Ammo readiness: {ammunition}",
            f"Most damaged: {mostDamaged.pilot.display_name} — {mostDamaged.mechClass.name} ({round(mostDamaged.mechClass.condition)}%)",
        ])

    def rosterReport(self):
        """Return the current pilot, chassis, and map location for each mech."""
        if not self.mechList:
            return "Squad roster: no operational mechs."

        entries = ["Squad roster:"]
        for index, mech in enumerate(self.mechList, start=1):
            entries.append(
                f"'{index}' {mech.pilot.display_name} — {mech.mechClass.name} at {mech.pos}"
            )
        return "\n".join(entries)

    def squadView(self, matchInfo):
        for entity in self.mechList:
            entity.getVisuals(matchInfo)


    def calcEffectiveness(self):
        """Recalculate aggregate squad integrity from the live mech blueprints."""
        if not self.mechList:
            self.effectiveness = 0
            return
        status = 0
        for mech in self.mechList:
            status += mech.mechClass.condition

        self.effectiveness = (status/len(self.mechList))*100

    def spawnSquad(self, map, spawnPosition, rng=None):
        """Place every squad member on a unique, in-bounds passable cell."""
        rng = rng if rng is not None else random
        mapHeight = len(map)
        mapWidth = len(map[0])
        radius = 2

        while True:
            xMin = max(1, spawnPosition[0] - radius)
            xMax = min(mapWidth - 2, spawnPosition[0] + radius)
            yMin = max(1, spawnPosition[1] - radius)
            yMax = min(mapHeight - 2, spawnPosition[1] + radius)
            validSpawnLocations = [
                list(cell.pos)
                for row in map[yMin:yMax + 1]
                for cell in row[xMin:xMax + 1]
                if cell.terrain.passable and not cell.terrain.requireFloat
            ]
            if len(validSpawnLocations) >= len(self.mechList):
                break
            if xMin == 1 and xMax == mapWidth - 2 and yMin == 1 and yMax == mapHeight - 2:
                raise ValueError("Map has insufficient passable cells to spawn this squad.")
            radius += 1

        for mech in self.mechList:
            position = rng.choice(validSpawnLocations)
            mech.pos = position
            validSpawnLocations.remove(position)





class Team:
    """Collection of squads with a shared name, resources, and report log."""
    def __init__(self, teamName, squadsList, playerControlled = False):
        self.name = teamName
        self.squadsList = squadsList
        self.resources = 0
        self.combinedAttacks = []
        self.lastCoordinationRound = -1
        self.lastEngagedRound = -100
        self.currentObservationRound = 0
        self.lastSeenRound = {}
        from .presence import PresenceMap
        self.presence = PresenceMap()
        self.searchUntilRound = -1
        self.heardFireContacts = []
        self.lastScoutFireRound = -100
        self.pendingScoutAreas = []
        # The first resupply/repair actions will consume this shared reserve.
        # Readiness already uses it to decide whether a spent specialist can
        # reasonably remain on the map awaiting support.
        self.supplies = 0
        self.reportLog = []
        self.playerControlled = playerControlled or any(s.playerCommandable for s in squadsList)
        # MatchInfo assigns this after scenario terrain and objectives exist.
        # It is deliberately data-only until the team-planning layer arrives.
        self.currentGoal = None
        self.currentGoals = []
        self.goalHistory = []
        # Team memory persists across each squad's turn in this match round.
        # Keys are enemy entities; values hold the strongest radar reading.
        self.radarContacts = {}
        self.mapVisibility = MapVisibilityFlags()
        # Terrain knowledge persists for the match, while sharedVisibleTiles
        # is rebuilt from the currently contributing friendly observers.
        self.exploredTiles = set()
        self.sharedVisibleTiles = set()
        # TODO(ai-factions): store faction doctrine here (risk tolerance,
        # preferred terrain, radar discipline, and morale behavior) rather
        # than branching on team names inside a future planner.

        for squads in self.squadsList:
            # Keep the object reference: turn sequencing needs its squad list.
            squads.team = self
            for mech in squads.mechList:
                mech.team = self

    def clear_shared_vision(self):
        """Discard only current visual coverage, retaining explored terrain."""
        self.sharedVisibleTiles.clear()

    def ensureManualControl(self):
        """Keep one surviving player-owned squad manual after losses or exits."""
        squads = [s for s in self.squadsList if s.playerCommandable and s.mechList]
        if squads and not any(s.playerControlled for s in squads):
            squads[0].playerControlled = True
            squads[0].autoTravelEnabled = False
            return squads[0]
        return None

    def orderFlee(self, squad=None):
        """Send a withdrawal order to one squad or every squad on this team."""
        squads = [squad] if squad is not None else self.squadsList
        for member in squads:
            if member in self.squadsList and member.mechList:
                member.orderFlee()

    def orderAmbush(self, squad, location, wait_for_order=False):
        """Hand a specific squad a quiet ambush position."""
        if squad not in self.squadsList:
            raise ValueError("Ambush orders must target a squad on this team.")
        squad.beginAmbush(location, wait_for_order)

    def orderCombinedAttack(self, matchInfo, squads, targets):
        """Attack together from existing positions without assembling first."""
        from .coordination import order_attack
        return order_attack(matchInfo, self, squads, targets)

    def orderStageAttack(self, matchInfo, squads, targets):
        """Assemble selected squads before advancing against the enemy."""
        from .coordination import order_attack
        return order_attack(matchInfo, self, squads, targets, stage=True)

    def share_vision(self, mech, cells):
        """Share one capable mech's visual cells with the full team map."""
        from .radar import can_send_team_data
        if not can_send_team_data(mech):
            return
        positions = {tuple(cell.pos) for cell in cells}
        for position in positions:
            self.lastSeenRound[position] = self.currentObservationRound
        self.sharedVisibleTiles.update(positions)
        if self.mapVisibility.remember_explored_terrain:
            self.exploredTiles.update(positions)
