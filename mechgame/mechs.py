"""Mech blueprints, damageable parts, weapons, and installed modules."""

import copy
import math

from . import artillery


# These roles primarily create information, logistics, or recovery value
# instead of direct battlefield force. Artillery and fire support remain
# attacking roles because they actively damage or deny enemy positions.
NON_ATTACKING_ROLES = frozenset({
    "sensor", "scout", "electronic_warfare", "logistics", "recovery", "medical",
    "sustain",
})
NON_ATTACKING_ROLE_PENALTY = 0.10
COMBAT_ROLE_BONUS = 0.10
MIN_COMBAT_ROLE_MULTIPLIER = 0.60
# ``anti_heavy`` represents equipment specifically meant to threaten larger
# classes, such as a Lancer's Plasma Lance. ``anti_swarm`` represents direct
# area damage or exceptional repeated fire against many small targets. Both
# remain force estimates only; positioning and weapon rules still decide an
# actual engagement.
# These are extra bonuses beyond the base +10% granted to every attacking
# role. ``anti_heavy`` therefore contributes +20% total.
ROLE_COMBAT_FORCE_BONUSES = {"anti_heavy": 0.10}
LONG_RANGE_FIRE_SUPPORT_RANGE = 60

__all__ = ["Ability", "Cockpit", "DashAbility", "FieldRepairAbility", "Helm", "Hull", "Legs", "MechClass", "MechPart", "Module", "SensorOverdriveAbility", "WeaponLimb"]


# Hull art belongs to chassis content rather than the UI so future mech
# families can give themselves a distinct tactical silhouette. Variants can
# be at most four characters wider and two lines taller than this baseline.
DEFAULT_HULL_ART = (" /\\ ", "/##\\", " /\\ ")
MAX_HULL_ART_WIDTH = max(map(len, DEFAULT_HULL_ART)) + 4
MAX_HULL_ART_HEIGHT = len(DEFAULT_HULL_ART) + 2


class Ability:
    """A finite-use action installed on a hull rather than a weapon limb."""

    requiresDirection = False
    aiDuringFireSuppression = False
    aiDuringThreatResponse = False

    def __init__(self, name, charges, description):
        self.name = name
        self.maxCharges = charges
        self.charges = charges
        self.description = description

    def short_description(self):
        """Return one menu-ready line with the ability's remaining uses."""
        charges = "unlimited" if self.maxCharges is None else f"{self.charges}/{self.maxCharges}"
        return f"{self.name} {charges} — {self.description}"

    def try_ai_use(self, matchInfo, entity, retreating=False):
        """Override with this ability's tactical trigger when one is defined."""
        return False


class DashAbility(Ability):
    """Move a mech straight ahead while bypassing normal terrain movement costs."""

    requiresDirection = True
    DIRECTION_DELTAS = {
        "q": (-1, 1), "w": (0, 1), "e": (1, 1), "a": (-1, 0),
        "s": (0, -1), "d": (1, 0), "z": (-1, -1), "c": (1, -1),
    }

    def __init__(self, charges=2, distance=3):
        super().__init__("Dash", charges, f"up to {distance} tiles straight; ignores terrain costs")
        self.distance = distance

    def landing_position(self, matchInfo, entity, direction):
        """Preview the same legal landing used by player and AI activation."""
        delta_x, delta_y = self.DIRECTION_DELTAS[direction]
        path = []
        for step in range(1, self.distance + 1):
            x = entity.pos[0] + delta_x * step
            y = entity.pos[1] + delta_y * step
            if not (0 <= x < matchInfo.mapWidth and 0 <= y < matchInfo.mapHeight):
                break
            if not matchInfo.map[y][x].terrain.passable:
                break
            path.append([x, y])
        occupied = {tuple(other.pos) for other in matchInfo.entities if other is not entity}
        return next((pos for pos in reversed(path) if tuple(pos) not in occupied), None)

    def try_ai_use(self, matchInfo, entity, retreating=False):
        """Save the last charge for escape; spend spare charges closing for melee."""
        if self.charges <= 0 or entity.aiDashUsedThisTurn:
            return False
        if not entity.inCombat and not (retreating and entity.squad.inCombat):
            return False
        contacts = [
            target for target in dict.fromkeys(
                [*entity.directlyVisibleEnemies, *entity.trackedEnemies]
            )
            if target in matchInfo.entities and target.team is not entity.team
        ]
        if not contacts:
            return False
        if retreating:
            score = lambda pos: min(math.dist(pos, target.pos) for target in contacts)
        else:
            if self.charges <= 1 or not any(
                weapon.isMelee and entity._weapon_is_usable(weapon)
                for weapon in entity.mechClass.gunList
            ):
                return False
            target = entity.squad.assignedTargets.get(entity)
            if target not in contacts:
                target = min(contacts, key=lambda target: math.dist(entity.pos, target.pos))
            if not 3 <= math.dist(entity.pos, target.pos) <= 9:
                return False
            score = lambda pos: -math.dist(pos, target.pos)
        candidates = [
            (score(landing), direction)
            for direction in self.DIRECTION_DELTAS
            if (landing := self.landing_position(matchInfo, entity, direction)) is not None
        ]
        if not candidates:
            return False
        best_score, direction = max(candidates)
        if best_score <= score(entity.pos):
            return False
        used = self.use(matchInfo, entity, direction)
        entity.aiDashUsedThisTurn = used
        return used

    def use(self, matchInfo, entity, direction):
        """Dash in one direction, stopping only for impassable terrain or map edge.

        The dash crosses occupied and otherwise restrictive terrain, but it
        cannot end in an occupied cell. It selects the furthest open cell
        reached before an impassable tile or map edge.
        """
        if self.charges <= 0:
            print(f"{self.name} has no charges remaining.")
            return False
        if direction not in self.DIRECTION_DELTAS:
            print("Choose a movement direction for Dash.")
            return False

        delta_x, delta_y = self.DIRECTION_DELTAS[direction]
        path = []
        for step in range(1, self.distance + 1):
            position = [entity.pos[0] + (delta_x * step), entity.pos[1] + (delta_y * step)]
            x, y = position
            if not (0 <= x < matchInfo.mapWidth and 0 <= y < matchInfo.mapHeight):
                break
            if not matchInfo.map[y][x].terrain.passable:
                break
            path.append(position)

        occupied = {tuple(other.pos) for other in matchInfo.entities if other is not entity}
        landing = next((position for position in reversed(path) if tuple(position) not in occupied), None)
        if landing is None:
            print("No open landing cell is available for Dash.")
            return False

        steps_taken = max(abs(landing[0] - entity.pos[0]), abs(landing[1] - entity.pos[1]))
        entity.pos = landing
        if matchInfo.raidObjective is not None:
            matchInfo.raidObjective.moved(entity)
        entity.speed += steps_taken
        self.charges -= 1
        # Dash momentum makes the Lancer's close-combat strike more decisive.
        # The bonus is temporary and intentionally does not stack across two
        # dashes in the same squad turn.
        for weapon in entity.mechClass.gunList:
            if weapon.isMelee:
                weapon.turnDamageBonus = 3
                weapon.updateWeaponStats()
        # A high-speed Lancer throws up dirt and exhaust over every entered
        # cell. The smoke blocks sight, while the debris acts as radar chaff.
        from . import effects
        traversed_path = path[:path.index(landing) + 1]
        for x, y in traversed_path:
            cell = matchInfo.map[y][x]
            effects.add_smoke(cell)
            effects.add_chaff(cell)
        # Intermediate tiles are crossed rather than occupied, so only the
        # final landing tile can apply a persistent entry hazard such as fire.
        effects.apply_entry_effects(matchInfo, entity)
        if entity is entity.squad.squadLead and not entity.destroyed and entity.squad.autoTravelEnabled:
            from .travel import follow
            follow(matchInfo, entity.squad)
        matchInfo.advTurn = True
        print(f"{entity.pilot.display_name} dashes {steps_taken} tile(s); melee damage +3 this turn.")
        return True


class SensorOverdriveAbility(Ability):
    """Temporarily overclock a mech's visual and active-radar systems."""

    aiDuringThreatResponse = True

    def __init__(self, energy_cost=4, multiplier=1.4):
        super().__init__(
            "Sensor Overdrive", None,
            f"{multiplier}x visual/radar for this turn; costs {energy_cost} energy",
        )
        self.energyCost = energy_cost
        self.multiplier = multiplier

    def try_ai_use(self, matchInfo, entity, retreating=False):
        """Burst for uncertain contacts, periodic scouting, or unexplained blasts."""
        squad = entity.squad
        if retreating or squad.fleeOrdered or squad.combatPosture in {
            "retreat", "stealth", "hold_fire",
        } or squad.movementMode == "double_time":
            return False
        if (entity is squad.squadLead and squad.investigationPosition is not None
                and not entity.inCombat and not entity.explosionAlert):
            # Travel to the assigned search area before spending more movement energy on scans.
            return False
        if entity.sensorBoostMultiplier > 1 or (
            entity.energy - self.energyCost < entity.mechClass.energyMax * .5
        ):
            return False
        visible = [enemy for enemy in entity.directlyVisibleEnemies if enemy in matchInfo.entities]
        tracked = [enemy for enemy in entity.trackedEnemies if enemy in matchInfo.entities]
        # Recent combat with no visual threat warrants searching even when
        # ordinary radar has not acquired a contact yet.
        uncertain_contact = entity.inCombat and not visible
        # Small and medium mechs usually travel in squads. A known contact
        # is reason to search for companions even when that enemy is visible.
        search_for_squadmates = any(enemy.size in (2, 3) for enemy in tracked)
        scouting = (
            not entity.inCombat and not tracked and not visible
            and entity.turnsStarted > 0 and entity.turnsStarted % 3 == 0
        )
        unseen_artillery = entity.explosionAlert and not any(
            enemy.hasArtillery for enemy in visible
        )
        if not (uncertain_contact or search_for_squadmates or scouting or unseen_artillery):
            return False
        used = self.use(matchInfo, entity)
        if used:
            entity.explosionAlert = False
        return used

    def use(self, matchInfo, entity, direction=None):
        """Spend energy for a one-turn enhanced visual range and radar pulse."""
        if entity.sensorBoostMultiplier > 1:
            print("Sensor Overdrive is already active this turn.")
            return False
        if entity.energy < self.energyCost:
            print("Not enough energy for Sensor Overdrive.")
            return False

        entity.energy -= self.energyCost
        entity.sensorBoostMultiplier = self.multiplier
        entity.visPower = int(entity.mechClass.visPower * self.multiplier)
        # The overdrive includes a one-turn active radar burst. The normal
        # pulse charge is not spent because this ability already paid for it.
        entity.radarOn = True
        entity.radarPulseActive = True
        matchInfo.clearVisuals()
        entity.getVisuals(matchInfo)
        matchInfo.advTurn = True
        print(f"{entity.pilot.display_name} activates Sensor Overdrive.")
        return True


class FieldRepairAbility(Ability):
    """Restore the Bastion's most damaged components during a full action."""

    aiDuringFireSuppression = True

    def __init__(self, charges=1, ap_cost=7):
        super().__init__(
            "Field Repair", charges,
            f"restore 2 limbs and repair 2 modules; costs {ap_cost} AP",
        )
        self.apCost = ap_cost

    def try_ai_use(self, matchInfo, entity, retreating=False):
        """Repair between engagements when cockpit or multiple limbs need it."""
        if entity.inCombat or entity.squad.inCombat:
            return False
        if self.charges <= 0 or entity.ap < self.apCost:
            return False
        damaged_limbs = sum(
            limb.limbCon < .75 for limb in entity.mechClass.limbList
        )
        if entity.cockpit.status == 2 and damaged_limbs < 2:
            return False
        return self.use(matchInfo, entity)

    def use(self, matchInfo, entity, direction=None):
        """Fully restore two damaged limbs and improve two damaged modules."""
        if self.charges <= 0:
            print("Field Repair has no charges remaining.")
            return False
        if entity.ap < self.apCost:
            print(f"Field Repair needs {self.apCost} AP.")
            return False

        damaged_limbs = sorted(
            (limb for limb in entity.mechClass.limbList if limb.limbCon < 1),
            key=lambda limb: limb.limbCon,
        )[:2]
        damaged_modules = sorted(
            (
                module
                for limb in entity.mechClass.limbList
                for module in limb.modsList
                if module.status < 2
            ),
            # A failing cockpit gets priority so a cockpit-triggered repair
            # always addresses the crew's immediate condition.
            key=lambda module: (not isinstance(module, Cockpit), module.status),
        )[:2]
        if not damaged_limbs and not damaged_modules:
            print("Field Repair has nothing to repair.")
            return False

        for limb in damaged_limbs:
            limb.armor = limb.startingArmor
            limb.hp = limb.startingHP
            limb.armorCon = limb.hpCon = limb.limbCon = 1
        for module in damaged_modules:
            module.repair()

        # Restored modules can change derived resource limits. Recalculate the
        # chassis before restoring the aggregate condition readout.
        entity.mechClass.statUpdate()
        entity.mechClass.condition = round(
            sum(limb.limbCon for limb in entity.mechClass.limbList)
            / len(entity.mechClass.limbList) * 100
        )
        entity.energy = min(entity.energy, entity.mechClass.energyMax)
        entity.mp = min(entity.mp, entity.mechClass.mpMax)
        entity.ap -= self.apCost
        self.charges -= 1
        matchInfo.advTurn = True
        print(
            f"{entity.pilot.display_name} completes Field Repair: "
            f"{len(damaged_limbs)} limb(s), {len(damaged_modules)} module(s)."
        )
        return True


class MechClass: #a constructed mech not a npc or player
    """Reusable mech blueprint composed from hull, helm, legs, and weapon limbs."""
    def __init__(self, name, symbol, color, mechHull, mechHelm, mechLeg, limblist=None,
                 description="", roles=None, readiness_profile=None,
                 combat_force_multiplier=None):

        #basic details
        self.name = name
        self.symbol = symbol
        self.color = color
        self.mech = ""
        # These are intended roles, not hard restrictions. Later squad AI can
        # choose from this list and read the live Entity.roleReadiness values.
        self.roles = list(roles or ["combat"])
        self._combatForceMultiplierOverride = combat_force_multiplier
        self.nonAttackingRoles = []
        self.combatForceMultiplier = 1
        self.hasLongRangeFireSupport = False
        # Empty means "use the shared Entity defaults". A chassis can later
        # override only the thresholds that make sense for its doctrine.
        self.readinessProfile = dict(readiness_profile or {})

        #limb objects
        self.hull = copy.deepcopy(mechHull)
        self.helm = copy.deepcopy(mechHelm)
        self.legs = copy.deepcopy(mechLeg)
        #limbs roughly organized by height off ground
        self.limbList = [self.legs, self.hull]
        self.gunList = []
        for limb in limblist or []:
            self.limbList.append(copy.deepcopy(limb))
        self.limbList.append(self.helm)

        for limb in self.limbList:
            limb.mechClass = self
            if limb.isGun == True:
                self.gunList.append(limb)
        if len(self.gunList) == 1:
            self.gunList[0].defaultGun = True

        #initialize limb passed stats
        self.limbsConditionList = []
        self.size = 0
        self.radarSig = 0
        self.apMax = 0
        self.mpMax = 0
        self.energyMax = 0
        self.energyGen = 0
        self.shareData = False
        self.visPower = 0
        self.radarPower = 0
        self.radarEnergyCost = 0
        self.passiveRadar = False
        self.canFly = False
        self.initFlying = False

        self.passedStatsList = ["size","radarSig","apMax","mpMax","energyMax","energyGen","shareData","visPower","radarPower","radarEnergyCost","passiveRadar","canFly","canFloat","initFlying"]

        self.statUpdate()
        self._assign_automatic_roles()
        self._update_combat_force_multiplier()

        self.condition = sum(self.limbsConditionList) / len(self.limbsConditionList) * 100
        self.sizeStrList = ["flat", "tiny", "small", "medium", "large", "huge", "titanic"]
        self.sizeStr = self.sizeStrList[self.size]

        self.desc = description

    def statUpdate(self):
        """Recalculate derived mech statistics after a part or module changes."""
        #retrieve limb passed stats
        self.limbsConditionList = []
        for limb in self.limbList:
            limb.updateModules()
            self.limbsConditionList.append(limb.limbCon)
            for stat in self.passedStatsList:
                if getattr(limb, stat, "No attribute of that Name") != "No attribute of that Name":
                    setattr(self, stat, getattr(limb, stat))

    def _assign_automatic_roles(self):
        """Add weapon-derived roles without making catalog authors duplicate data."""
        anti_swarm_weapon = any(
            weapon.instantArea
            and not weapon.isLauncher
            and weapon.dmg <= 10
            and self.apMax // max(1, weapon.apCost) >= 3
            for weapon in self.gunList
        )
        if anti_swarm_weapon and "anti_swarm" not in self.roles:
            self.roles.append("anti_swarm")

        self.hasLongRangeFireSupport = any(
            (
                weapon.isLauncher
                and any(
                    ammo.rangeBands["far"][0] >= LONG_RANGE_FIRE_SUPPORT_RANGE
                    for ammo in weapon.ammoTypes
                )
            )
            or (
                not weapon.isLauncher
                and weapon.maxRange is not None
                and weapon.maxRange >= LONG_RANGE_FIRE_SUPPORT_RANGE
            )
            for weapon in self.gunList
        )
        if self.hasLongRangeFireSupport and "long_range_fire_support" not in self.roles:
            self.roles.append("long_range_fire_support")

    def _update_combat_force_multiplier(self):
        """Apply role tradeoffs to strategic force without changing combat math."""
        self.nonAttackingRoles = [
            role for role in self.roles if role in NON_ATTACKING_ROLES
        ]
        combat_role_count = len(self.roles) - len(self.nonAttackingRoles)
        role_multiplier = (
            1
            + (COMBAT_ROLE_BONUS * combat_role_count)
            - (NON_ATTACKING_ROLE_PENALTY * len(self.nonAttackingRoles))
        )
        role_multiplier += sum(
            ROLE_COMBAT_FORCE_BONUSES.get(role, 0) for role in self.roles
        )
        role_multiplier = round(
            max(MIN_COMBAT_ROLE_MULTIPLIER, role_multiplier), 2,
        )
        self.combatForceMultiplier = (
            role_multiplier
            if self._combatForceMultiplierOverride is None
            else self._combatForceMultiplierOverride
        )

class MechPart: # super class to mech limbs
    """Base component with armor, hit points, modules, and derived modifiers."""
    def __init__ (self, name, armor, hp, moduleList, desc = ""):

        self.desc = desc
        self.name = name
        self.mechClass = "" #will be assigned when attached to a mech
        self.isGun = False

        self.modsList = copy.deepcopy(moduleList)

        #limb stats
        self.baseArmor = armor
        self.bonusArmor = 0
        self.multiArmor = 1
        self.armor = (self.baseArmor * self.multiArmor) + self.bonusArmor
        self.startingArmor = int(self.armor)
        self.armorCon = self.armor / self.startingArmor

        self.baseHP = hp
        self.bonusHP = 0
        self.multiHP = 1
        self.hp = (self.baseHP * self.multiHP) + self.bonusHP
        self.startingHP = int(self.hp)
        self.hpCon = self.hp / self.startingHP

        self.limbCon = round((self.armorCon * .25) + (self.hpCon * .75), 2)
        self.updateModules()

    def updateModules(self):
        """Apply this part's active module modifiers to its target attributes.

        Module stat arrays are indexed by module condition: destroyed (0),
        damaged (1), then intact (2).
        """
        for module in self.modsList:
            if module.modType != 1:
                continue
            for stat_name, stat_values in zip(module.statNames, module.statsArray):
                if not hasattr(self, stat_name):
                    # Reusable modules may name a stat this part does not own.
                    # Skip only that modifier, not the rest of the module list.
                    continue
                setattr(self, stat_name, stat_values[module.status])
        self.updateStats()

    def updateStats(self):

        if getattr(self, "isGun", False) != False:
            self.updateWeaponStats()

        if getattr(self, "isLauncher", False) != False:
            self.updateLauncherStats()

        if getattr(self, "size", False) != False:
            self.updateHullStats()

        if getattr(self, "apMax", False) != False:
            self.updateHelmStats()

        if getattr(self, "mpMax", False) != False:
            self.updateLegStats()



    def damage(self, matchInfo, dmgAmount, damageSource, armorPiercing = False, armorDamage = 0,
               attacker=None):
        """Resolve damage and return whether it penetrated armor into hit points."""

        #no negative damage values
        dmg = dmgAmount
        if dmgAmount < 0:
            dmg = 0

        armorDmg = armorDamage
        if armorDamage < 0:
            armorDmg = 0

        #damage source string for damage report
        dmgSource = f"" + damageSource

        #damage calc
        if armorPiercing == False:
            dmg = dmg - self.armor
            if dmg <= 0:
                return False
        else:
            dmg = round(dmg - (self.armor / 4))
            if dmg <= 0:
                return False

        #applying damage
        actual_damage = min(self.hp, dmg)
        self.hp -= dmg
        if self.hp < 0:
            self.hp = 0

        self.armor -= armorDmg
        if self.armor < 0:
            self.armor = 0

        #determining if a module was damaged / crit
        if matchInfo.rng.randint(0, self.hp) + dmgAmount > self.hp + self.armor:
            self.critical(matchInfo)

        #updating limb's condition
        self.updateStats()
        self.armorCon = self.armor / self.startingArmor
        self.hpCon = self.hp / self.startingHP
        self.limbCon = round((self.armorCon * .25) + (self.hpCon * .75), 2)
        self.mechClass.limbsConditionList = []
        for limb in self.mechClass.limbList:
            self.mechClass.limbsConditionList.append(limb.limbCon)
        self.mechClass.condition = round(sum(self.mechClass.limbsConditionList) / len(self.mechClass.limbList) * 100)

        # Explosions emit one aggregate report from MatchInfo rather than one
        # duplicate message for every limb struck by the same blast.
        if damageSource != "explosion":
            self.mech.report(
                matchInfo, "I was hit by a " + dmgSource + "!",
                teamReport=False, critical=(damageSource == "fire"),
            )
        # Damage can make a mech no longer combat-ready before its next turn,
        # so squad force comparisons must update immediately.
        self.mech.noteCombat("took damage")
        if hasattr(matchInfo, "recordCombatDamage"):
            matchInfo.recordCombatDamage(attacker, self.mech, actual_damage, damage_source=damageSource)
        self.mech.refreshReadiness(matchInfo)
        return True

    def critical (self, matchInfo):
        #checking if there is modules to damage
        if len(self.modsList) == 0:
            return
        totalStatus = 0
        for mod in self.modsList:
            totalStatus += mod.status
        if totalStatus == 0:
            return

        #picking random module from limb
        dmgdMod = matchInfo.rng.choice(self.modsList)
        while dmgdMod.status == 0:
            dmgdMod = matchInfo.rng.choice(self.modsList)

        self.mech.report(matchInfo, dmgdMod.name + " was damaged!", teamReport = False, critical = False)
        dmgdMod.damage(matchInfo)
        self.mechClass.statUpdate()
        # Damaged modules can lower live resource limits immediately. Clamp the
        # current values so a mech cannot keep capacity or movement it lost.
        self.mech.energy = min(self.mech.energy, self.mechClass.energyMax)
        self.mech.mp = min(self.mech.mp, self.mechClass.mpMax)


class Legs(MechPart): #subclass mechpart
    """Mech part that contributes mobility and optional floating or flight."""
    def __init__ (self, name, armor, hp, moduleList, speed, float = False, fly = False, desc = ""): #this will initi the superclass the same sats
        super().__init__(name, armor, hp, moduleList, desc="")

        self.baseMP = speed
        self.bonusMP = 0
        self.multiMP = 1
        self.mpMax = (self.baseMP * self.multiMP) + self.bonusMP

        self.canFloat = float
        self.canFly = fly
        self.initFlying = fly

    def updateLegStats(self):
        self.mpMax = int((self.baseMP * self.multiMP) + self.bonusMP)

class Hull(MechPart):
    """Mech part that supplies power, signature, and chassis size."""
    def __init__ (self, name, armor, hp, moduleList, pwrCapacity, pwrGen, radarSig, size, desc = "", abilities=None, asciiArt=None):
        super().__init__(name, armor, hp, moduleList, desc = "")

        self.size = size

        self.baseRadarSig = radarSig
        self.bonusRadarSig = 0
        self.multiRadarSig = 1
        self.radarSig = (self.baseRadarSig * self.multiRadarSig) + self.bonusRadarSig

        self.baseEnergy = pwrCapacity
        self.bonusEnergy = 0
        self.multiEnergy = 1
        self.energyMax = (self.baseEnergy * self.multiEnergy) + self.bonusEnergy

        self.baseEnergyGen = pwrGen
        self.bonusEnergyGen = 0
        self.multiEnergyGen = 1
        self.energyGen = (self.baseEnergyGen * self.multiEnergyGen) + self.bonusEnergyGen
        # Hulls own tactical abilities, so each live mech has its own charge pool.
        self.abilities = copy.deepcopy(abilities) if abilities else []
        self.asciiArt = tuple(asciiArt or DEFAULT_HULL_ART)
        if (
            not self.asciiArt
            or len(self.asciiArt) > MAX_HULL_ART_HEIGHT
            or max(map(len, self.asciiArt)) > MAX_HULL_ART_WIDTH
        ):
            raise ValueError(
                "Hull ASCII art must be no more than "
                f"{MAX_HULL_ART_WIDTH} characters wide and {MAX_HULL_ART_HEIGHT} lines tall."
            )

    def updateHullStats(self):
        self.radarSig = int((self.baseRadarSig * self.multiRadarSig) + self.bonusRadarSig)
        self.energyMax = int((self.baseEnergy * self.multiEnergy) + self.bonusEnergy)
        self.energyGen = int((self.baseEnergyGen * self.multiEnergyGen) + self.bonusEnergyGen)


class Helm(MechPart):
    """Mech part that supplies action points and sensor power."""
    def __init__ (self, name, armor, hp, moduleList, ap, visualPower, radarPower, radarEnergyCost=0, desc=""):
        super().__init__(name, armor, hp, moduleList, desc="")
        self.baseAP = ap
        self.bonusAP = 0
        self.multiAP = 1
        self.apMax = (self.baseAP * self.multiAP) + self.bonusAP

        self.baseVisPower = visualPower
        self.bonusVisPower = 0
        self.multiVisPower = 1
        self.visPower = (self.baseVisPower * self.multiVisPower) + self.bonusVisPower

        self.baseRadarPower = radarPower
        self.bonusRadarPower = 0
        self.multiRadarPower = 1
        self.radarPower = (self.baseRadarPower * self.multiRadarPower) + self.bonusRadarPower

        self.baseRadarEnergyCost = radarEnergyCost
        self.bonusRadarEnergyCost = 0
        self.multiRadarEnergyCost = 1
        self.radarEnergyCost = (self.baseRadarEnergyCost * self.multiRadarEnergyCost) + self.bonusRadarEnergyCost

        self.shareData = True
        self.passiveRadar = False

    def updateHelmStats(self):
        self.apMax = int((self.baseAP * self.multiAP) + self.bonusAP)
        self.visPower = int((self.baseVisPower * self.multiVisPower) + self.bonusVisPower)
        self.radarPower = int((self.baseRadarPower * self.multiRadarPower) + self.bonusRadarPower)
        self.radarEnergyCost = int((self.baseRadarEnergyCost * self.multiRadarEnergyCost) + self.bonusRadarEnergyCost)


class WeaponLimb(MechPart):
    """Arm-mounted weapon with ammunition, costs, accuracy, and damage stats.

    A launcher draws its profiles from selectable ammunition. Each ammunition
    type supplies three range-band arrays:
    ``[max_range, scatter_tiles, rounds_to_land, optional_damage_falloff]``.
    Direct weapons leave ``ammoTypes`` as ``None`` and resolve at once. A
    melee weapon is a direct weapon with ``melee=True`` and a short
    ``maxRange``; this deliberately keeps its accuracy and armor rules the
    same as every other direct attack.
    """
    def __init__ (self, name, armor, hp, moduleList, damage, accuracy, soundRep, charges, projectileCount = 1, apCost = 1, energyCost = 0, speedPenalty = 8, armorPiercing = False, armorDamage = 0, maxRange = None, desc = "", launcherRanges = None, blastRadius = 0, blastSize = 0, ammoTypes = None, melee = False, instantArea = False):
        super().__init__(name, armor, hp, moduleList, desc = "")

        self.desc = desc
        self.isGun = True
        self.defaultGun = False

        self.baseProjectileCount = projectileCount
        self.bonusProjectileCount = 0
        self.multiProjectileCount = 1
        self.projectileCount = (self.baseProjectileCount * self.multiProjectileCount) + self.bonusProjectileCount

        self.baseDmg = damage
        self.bonusDmg = 0
        self.multiDmg = 1
        self.dmg = (self.baseDmg * self.multiDmg) + self.bonusDmg
        self.turnDamageBonus = 0


        self.baseAccuracy = accuracy #affected by visAbsorb of tiles, higher means more accuracy
        self.bonusAccuracy = 0
        self.multiAccuracy = 1
        self.accuracy = (self.baseAccuracy * self.multiAccuracy) + self.bonusAccuracy

        self.baseSoundReport = soundRep #the distance the weapon can be heard from
        self.bonusSoundReport = 0
        self.multiSoundReport = 1
        self.soundReport = (self.baseSoundReport * self.multiSoundReport) + self.bonusSoundReport

        self.maxCharges = charges
        self.charges = charges #amount of ammo carried

        self.apCost = apCost
        self.energyCost = energyCost

        self.speedPenalty = speedPenalty

        self.piercing = armorPiercing

        self.armorDamage = armorDamage

        # Any accuracy-affecting module may change this multiplier. The
        # Holosight is only one example of such a module.
        self.accuracyMultiplier = 1
        self.maxRange = maxRange
        self.isMelee = melee
        # Direct area weapons resolve immediately, unlike launcher shells.
        # TODO(area weapons): teach direct-fire resolution to damage every
        # entity in this radius when the first anti-swarm weapon is authored.
        self.instantArea = instantArea
        self.blastRadius = blastRadius
        self.blastSize = blastSize
        self.ammoTypes = copy.deepcopy(ammoTypes) if ammoTypes else []
        # Accept the previous launcher argument while normalizing it into one
        # selectable standard shell. New content should pass ``ammoTypes``.
        if launcherRanges is not None and not self.ammoTypes:
            self.ammoTypes.append(artillery.LauncherAmmo(
                "Standard Shell", launcherRanges, charges=charges,
                blastRadius=blastRadius, blastSize=blastSize,
            ))
        self.selectedAmmoIndex = 0
        self.isLauncher = bool(self.ammoTypes)

    def updateWeaponStats(self):
        self.dmg = int(
            (self.baseDmg * self.multiDmg) + self.bonusDmg + self.turnDamageBonus
        )
        self.projectileCount = int((self.baseProjectileCount * self.multiProjectileCount) + self.bonusProjectileCount)
        self.accuracy = int((self.baseAccuracy * self.multiAccuracy) + self.bonusAccuracy)
        self.soundReport = int((self.baseSoundReport * self.multiSoundReport) + self.bonusSoundReport)

    def updateLauncherStats(self):
        """Reserve a dedicated update hook for future launcher-only modules."""

    def emitSound(self, matchInfo, shooter=None):
        """Send a launch or gunfire report to enemies within audible range."""
        shooter = shooter or matchInfo.pov
        for entity in matchInfo.entities:
            if entity.team is shooter.team:
                continue
            if math.dist(shooter.pos, entity.pos) <= self.soundReport:
                from .recon import hear_fire
                direction = hear_fire(matchInfo, entity, shooter, self)
                entity.report(
                    matchInfo, f"I hear fire from a {self.name} to the {direction}.",
                    teamReport=False, critical=False,
                )

    def shootAt(self, matchInfo, pos, aimedLimb=None, shooter=None):
        """Spend resources and resolve every projectile fired at a map position."""

        shooter = shooter or matchInfo.pov

        if self.isLauncher:
            return self.launchAt(matchInfo, pos, shooter=shooter)

        #check if enough resources
        if self.charges is not None and self.charges - 1 < 0:
            print("Out of ammo!")
            return False
        if self.maxRange is not None and math.dist(shooter.pos, pos) > self.maxRange:
            print(f"Target is beyond this weapon's {self.maxRange}-tile range.")
            return False
        aimApCost = self.aim_ap_cost(aimedLimb)
        if shooter.ap - (self.apCost + aimApCost) < 0:
            print("Out of action points!")
            return False
        if shooter.energy - self.energyCost < 0:
            print("Not enough energy to fire!")
            return False

        if self.charges is not None:
            self.charges -= 1
        shooter.ap -= self.apCost + aimApCost
        shooter.energy -= self.energyCost
        shooter.refreshReadiness(matchInfo)
        # Store the attempted location even on a miss so a follow-up shot can
        # be ordered without re-entering coordinates.
        shooter.lastFiredAt = list(pos)
        # Direct weapons make the firing mech combat-aware even on a miss.
        # Launcher fire is intentionally excluded: delayed artillery alone
        # does not prove its crew is in immediate tactical contact.
        shooter.noteCombat("fired a direct weapon")

        #enemies will report noise
        self.emitSound(matchInfo, shooter)

        accuracyRequired = self.accuracy_required(matchInfo, shooter, pos)

        target = next((entity for entity in matchInfo.entities if entity.pos == pos), None)
        if target is not None and target.team is not shooter.team:
            # An incoming attack still counts as active engagement on a miss.
            target.team.lastEngagedRound = matchInfo.matchRound

        i = 1
        while i <= self.projectileCount:
            i += 1
            movementMultiplier = 1
            if shooter.speed > 0:
                movementMultiplier = 1 - ((matchInfo.rng.randint(0, self.speedPenalty) * shooter.speed) / 100)
            effectiveAccuracy = self.effective_accuracy(
                matchInfo, shooter, target, movementMultiplier,
            )
            hitChance = self._hit_chance(shooter, target, effectiveAccuracy, accuracyRequired)

            if matchInfo.rng.randint(1, 100) > hitChance:
                print("Shot missed!")
            else:
                print("Shot hit!")
                if target is not None:
                    targetLimb = aimedLimb if aimedLimb in target.mechClass.limbList else matchInfo.rng.choice(target.mechClass.limbList)
                    targetLimb.damage(
                        matchInfo, self.dmg, self.name,
                        armorPiercing=self.piercing, armorDamage=self.armorDamage,
                        attacker=shooter,
                    )

        matchInfo.advTurn = True
        return True

    def launchAt(self, matchInfo, targetPosition, shooter=None):
        """Fire a delayed shell that scatters and resolves on a future turn."""
        shooter = shooter or matchInfo.pov
        ammo = self.selected_ammo
        if ammo.charges is not None and ammo.charges < 1:
            print("Out of ammo!")
            return False
        distance = math.dist(shooter.pos, targetPosition)
        profile = self.launcher_profile(distance, matchInfo, shooter)
        if profile is None:
            farRange = ammo.rangeBands["far"][0] + self.launcher_range_bonus(matchInfo, shooter)
            print(f"Target is beyond this launcher's {farRange}-tile far range.")
            return False
        if shooter.ap < self.apCost:
            print("Out of action points!")
            return False
        if shooter.energy < self.energyCost:
            print("Not enough energy to fire!")
            return False

        if ammo.charges is not None:
            ammo.charges -= 1
        shooter.ap -= self.apCost
        shooter.energy -= self.energyCost
        shooter.refreshReadiness(matchInfo)
        shooter.lastFiredAt = list(targetPosition)
        self.emitSound(matchInfo, shooter)

        impactPosition = artillery.scatter_position(
            matchInfo, targetPosition, profile["inaccuracy"],
        )
        impact = artillery.schedule_impact(
            matchInfo,
            impactPosition,
            # Flight time uses whole match rounds, independent of how many
            # friendly or enemy squads act before the next round begins.
            profile["turns"],
            ammo.blastRadius,
            ammo.blastSize,
            max(0, self.dmg + ammo.damageModifier - profile["damage_falloff"]),
            f"{self.name} {ammo.name}",
            ammo.payload,
            ammo.effectRadius,
            ammo.effectTurns,
            ammo.scoutVision,
            shooter.team,
            ammo.igniteChance,
            self.soundReport,
            source_entity=shooter,
        )
        if profile["turns"] == 0:
            print(f"{self.name} fired on its {profile['name']} profile. Impact is immediate.")
            # A zero-turn profile resolves this shell alone.  Calling the
            # normal advancement routine here would incorrectly age every
            # other projectile already in the air.
            matchInfo.pendingImpacts.remove(impact)
            artillery.resolve_impact(matchInfo, impact)
        else:
            print(
                f"{self.name} fired on its {profile['name']} profile. "
                f"Impact expected in {profile['turns']} match round(s), on round {impact.impact_round}."
            )
        matchInfo.advTurn = True
        return True

    def launcher_range_bonus(self, matchInfo=None, shooter=None):
        """Return a terrain-based range bonus for a launcher firing uphill."""
        if matchInfo is None or shooter is None:
            return 0
        from .terrain import mountain_launcher_range_bonus
        return mountain_launcher_range_bonus(matchInfo, shooter.pos)

    def launcher_profile(self, distance, matchInfo=None, shooter=None):
        """Return the first range band able to reach ``distance``, if any."""
        if not self.isLauncher:
            return None
        return self.selected_ammo.profile(
            distance, self.launcher_range_bonus(matchInfo, shooter),
        )

    @property
    def selected_ammo(self):
        """Return the ammunition currently loaded in this launcher."""
        return self.ammoTypes[self.selectedAmmoIndex]

    def select_ammo(self, index):
        """Load one available ammunition type by its zero-based menu index."""
        if not 0 <= index < len(self.ammoTypes):
            raise ValueError("Ammo index is not available on this launcher.")
        self.selectedAmmoIndex = index

    def _hit_chance(self, shooter, target, effectiveAccuracy, accuracyRequired):
        """Return the per-projectile hit chance after terrain and size effects."""
        if effectiveAccuracy < accuracyRequired:
            return 0

        # Meeting the terrain requirement creates the first 10% chance. Every
        # further point adds 5%, then target size modifies the final result.
        baseChance = 10 + ((effectiveAccuracy - accuracyRequired) * 5)
        targetSize = target.size if target is not None else shooter.size
        sizeMultiplier = 1.2 ** (targetSize - shooter.size)
        return min(99, max(10, round(baseChance * sizeMultiplier)))

    def terrain_accuracy_multiplier(self, matchInfo, shooter, target):
        """Return mountain elevation and small-target cover accuracy modifiers."""
        multiplier = 1
        shooter_terrain = matchInfo.map[shooter.pos[1]][shooter.pos[0]].terrain.name
        if shooter.size == 3 and shooter_terrain == "mountain":
            multiplier *= 1.15
        if target is not None:
            target_terrain = matchInfo.map[target.pos[1]][target.pos[0]].terrain.name
            if target.size <= 2 and target_terrain in {"forest", "mountain"}:
                multiplier *= 0.85
        return multiplier

    def effective_accuracy(self, matchInfo, shooter, target, movementMultiplier=1):
        """Combine weapon, movement, and terrain modifiers for one projectile."""
        return (
            self.accuracy * self.accuracyMultiplier * movementMultiplier
            * self.terrain_accuracy_multiplier(matchInfo, shooter, target)
        )

    def accuracy_required(self, matchInfo, shooter, position):
        """Return the terrain accuracy cost of a shot path.

        The firing menu uses this same helper as the actual attack, so its
        chance preview cannot drift away from the resolved combat rules.
        """
        path = matchInfo.ListInterceptingSquares(shooter.pos, position)
        startingCell = matchInfo.map[shooter.pos[1]][shooter.pos[0]]
        ignored_cells = [*startingCell.nList, startingCell]
        path = [cell for cell in path if cell not in ignored_cells]
        return sum(cell.visualAbsorption for cell in path)

    def aim_ap_cost(self, aimedLimb):
        """Return the extra AP for limb aiming; melee precision is free."""
        if aimedLimb is None or self.isMelee:
            return 0
        return 1

    def hit_chance_range(self, matchInfo, shooter, target, position):
        """Return the displayed low/high hit chance for a resolved target.

        Actual attacks roll a movement penalty for every projectile.  A still
        shooter therefore gets one exact value, while a moving shooter gets a
        truthful range covering its possible individual projectile chances.
        """
        accuracy_required = self.accuracy_required(matchInfo, shooter, position)
        maximum_accuracy = self.effective_accuracy(matchInfo, shooter, target)
        minimum_multiplier = max(0, 1 - ((self.speedPenalty * shooter.speed) / 100))
        minimum_accuracy = self.effective_accuracy(
            matchInfo, shooter, target, minimum_multiplier,
        )
        chances = (
            self._hit_chance(shooter, target, minimum_accuracy, accuracy_required),
            self._hit_chance(shooter, target, maximum_accuracy, accuracy_required),
        )
        return min(chances), max(chances)

    def printShortDesc(self):

        charges = "Unlimited" if self.charges is None else f"{self.charges}/{self.maxCharges}"
        weaponType = "Launcher" if self.isLauncher else ("Melee" if self.isMelee else "Weapon")
        reach = f" Reach:{self.maxRange}" if self.isMelee else ""
        return f"[{weaponType}: {self.name} | Charges:({charges}) AP Cost:{self.apCost} Energy Cost:{self.energyCost}{reach}]"


#clean up module system and make it work (not updating)
class Module: #supposed to be superclass but couldn't figure it out
    """Damageable modifier attached to a mech part."""
    def __init__(self, name, attrNames, bonusType, statChangeList, desc = ""): #[destroyed bonus, damaged bonus, good bonus]

        self.name = name
        self.statNames = attrNames
        self.modType = bonusType #0 makes no stat changes
        self.status = 2 #[destroyed, damaged, good]
        self.statsArray = statChangeList
        self.desc = desc

    def restore(self):
        self.status = 2

    def damage(self, matchInfo=None):
        if self.status > 0:
            self.status -= 1
        else:
            pass

    def repair(self):
        if self.status < 2:
            self.status += 1
        else:
            pass

class Cockpit(Module):
    """Module that records the pilot and crew required to operate a mech."""
    def __init__ (self, name, attrNames, bonusType, statChangeList, pilot, crewServed, desc = ""):
        super().__init__(name, attrNames, bonusType, statChangeList, desc = "")
        self.pilot = pilot
        self.crewServed = crewServed
        self.mech = None

        #TODO add pilot skills and levels then make them apply

    def damage(self, matchInfo=None):
        """Warn on pilot injury and destroy the mech when the cockpit fails."""
        previous_status = self.status
        super().damage(matchInfo)

        if matchInfo is None or self.mech is None or previous_status == self.status:
            return

        if self.status == 1:
            self.mech.report(
                matchInfo,
                "Cockpit hit! Pilot injured; cockpit integrity is failing.",
                critical=True,
            )
        elif self.status == 0:
            self.mech.report(
                matchInfo,
                "Cockpit destroyed! Mech is no longer operational.",
                critical=True,
            )
            self.mech.pilot.kill(matchInfo)
            self.mech.destroy(matchInfo)
