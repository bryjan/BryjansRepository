"""Player-directed artillery fire using the selected unit’s current resources."""

def ammunition(weapon):
    """Count rounds in every selectable payload, treating unlimited as infinite."""
    return sum(float("inf") if ammo.charges is None else ammo.charges for ammo in weapon.ammoTypes)


def artillery_units(squad):
    """Prefer the operational artillery mech carrying the most total rounds."""
    return sorted(
        (mech for mech in squad.mechList if any(
            weapon.isLauncher and weapon.hp > 0 and ammunition(weapon) > 0
            for weapon in mech.mechClass.gunList)),
        key=lambda mech: sum(ammunition(weapon) for weapon in mech.mechClass.gunList
                             if weapon.isLauncher and weapon.hp > 0), reverse=True,
    )


def fire(match, mech, weapon, position):
    squad = mech.squad
    if not squad.playerCommandable or squad.playerControlled:
        raise ValueError("Fire missions require a friendly AI-controlled squad.")
    if mech not in squad.mechList or mech not in match.entities:
        raise ValueError("Select an active artillery unit.")
    if squad.fleeOrdered or squad.combatPosture in {"retreat", "stealth", "hold_fire"}:
        raise ValueError("Change the squad's retreat/stealth/hold-fire order before requesting fire.")
    if weapon not in mech.mechClass.gunList or not weapon.isLauncher or weapon.hp <= 0:
        raise ValueError("Select an operational launcher.")
    if not (0 < position[0] < match.mapWidth - 1 and 0 < position[1] < match.mapHeight - 1):
        raise ValueError("Choose a playable impact location.")
    return weapon.launchAt(match, list(position), shooter=mech)
