"""Terminal rendering for tactical gameplay and contextual panels."""

import termcolor
import textwrap
import math
from mechgame.mechs import MAX_HULL_ART_HEIGHT
from mechgame import radar
from mechgame.coordinates import nesw_direction


def observed_group_lines(team, round_number):
    """Format the team's recorded group estimates for inspection."""
    for group in team.presence.observed_groups(round_number):
        x, y = group.average_position
        direction = group.average_direction
        if direction is None:
            course = "Unknown"
        elif direction == (0, 0):
            course = "No net movement"
        else:
            course = nesw_direction((0, 0), direction)
        yield f"Enemy group at ({x:.1f}, {y:.1f}) | {group.estimated_count} estimated, {group.current_count} current"
        yield f"Course: {course} | Span: {group.span:.1f} | Last observed: round {group.last_observed_round}"
        yield f"Estimated force: {group.estimated_force:g} ({group.classified_count} classified)"

SIDE_PANEL_WIDTH = 34
COMMAND_PANEL_ROWS = 3
# The outer map frame uses two columns per terrain tile and reserves the right
# panel plus its three separating border columns.
DISPLAY_WIDTH_OVERHEAD = SIDE_PANEL_WIDTH + 3
# One outer border, two HUD rows, two shared dividers, a three-row command
# panel, and its closing border sit outside the tactical map rows.
DISPLAY_HEIGHT_OVERHEAD = 9
MIN_TACTICAL_WIDTH = 21
# A damaged mortar Lancer is the tallest current detail set. Reserve space
# for its cockpit warning and the largest allowed hull art, then round up to
# an odd dimension so the tactical camera can stay centered.
MAX_STATUS_DETAIL_ROWS = 13
_minimum_side_panel_rows = MAX_HULL_ART_HEIGHT + 2 + MAX_STATUS_DETAIL_ROWS
MIN_TACTICAL_HEIGHT = (
    _minimum_side_panel_rows
    if _minimum_side_panel_rows % 2 else _minimum_side_panel_rows + 1
)
# The normal game view is deliberately much larger than the minimum needed by
# the information panels. Players can still choose any supported odd size.
DEFAULT_TACTICAL_SIZE = 37
DEFAULT_DISPLAY_WIDTH = (DEFAULT_TACTICAL_SIZE * 2) + DISPLAY_WIDTH_OVERHEAD
DEFAULT_DISPLAY_HEIGHT = DEFAULT_TACTICAL_SIZE + DISPLAY_HEIGHT_OVERHEAD
MIN_DISPLAY_WIDTH = (MIN_TACTICAL_WIDTH * 2) + DISPLAY_WIDTH_OVERHEAD
MIN_DISPLAY_HEIGHT = MIN_TACTICAL_HEIGHT + DISPLAY_HEIGHT_OVERHEAD


def tactical_dimensions(display_width, display_height):
    """Convert an exact terminal frame size into its centered map viewport.

    Terrain cells occupy two columns, so a centered odd-width map requires a
    display width that is three more than a multiple of four.  A centered
    odd-height map similarly requires an even full display height.
    """
    if display_width < MIN_DISPLAY_WIDTH or display_width % 4 != 3:
        raise ValueError(
            f"Display width must be at least {MIN_DISPLAY_WIDTH} and equal to 3 modulo 4."
        )
    if display_height < MIN_DISPLAY_HEIGHT or display_height % 2:
        raise ValueError(
            f"Display height must be an even number of at least {MIN_DISPLAY_HEIGHT}."
        )
    return (
        (display_width - DISPLAY_WIDTH_OVERHEAD) // 2,
        display_height - DISPLAY_HEIGHT_OVERHEAD,
    )


def display_dimensions(tactical_width, tactical_height):
    """Return the complete terminal frame needed by a tactical viewport."""
    return (
        (tactical_width * 2) + DISPLAY_WIDTH_OVERHEAD,
        tactical_height + DISPLAY_HEIGHT_OVERHEAD,
    )


def _print_panel_text(text, width):
    """Print wrapped panel text without exceeding the tactical-map width."""
    for line in textwrap.wrap(text, width=width) or [""]:
        print(f"|{line:<{width}}|")


def _print_tactical_footer(width):
    """Print the command row in a standalone frame for menu-only callers."""
    divider = "+" + ("-" * width) + "+"
    print(divider)
    _print_panel_text("'f' Fire | 'r' Toggle Radar | 'ab' Abilities | 'sq' Squad | 'o' Options | 'n' Next | '?' Help | 'end' End Turn", width)
    print(divider)


def _condition_color(condition):
    """Choose an immediately readable color for a mech's average condition."""
    if condition <= 34:
        return "red"
    if condition <= 66:
        return "yellow"
    return "green"


def _centered_art_lines(mech_art, width, color):
    """Return one centered hull silhouette without exposing extra statistics."""
    lines = []
    for art_line in mech_art:
        left_padding = (width - len(art_line)) // 2
        right_padding = width - len(art_line) - left_padding
        lines.append(
            f"|{' ' * left_padding}{termcolor.colored(art_line, color)}{' ' * right_padding}|"
        )
    return lines


def _centered_mech_lines(mech, width):
    """Return the active mech's hull art, colored by average condition."""
    return _centered_art_lines(
        mech.mechClass.hull.asciiArt,
        width,
        _condition_color(mech.mechClass.condition),
    )


def _weapon_status(weapon):
    """Describe one weapon and its usable ammunition for the side panel."""
    if weapon.isLauncher:
        ammunition = ", ".join(
            f"{ammo.name} {ammo.charges}/{ammo.maxCharges}"
            if ammo.charges is not None else f"{ammo.name} Unlimited"
            for ammo in weapon.ammoTypes
        )
    else:
        ammunition = (
            "Unlimited" if weapon.charges is None
            else f"{weapon.charges}/{weapon.maxCharges}"
        )
    return f"{weapon.name}: {ammunition}"


def _panel_text_lines(text, width):
    """Wrap one status entry into already-bordered side-panel rows."""
    return [f"|{line:<{width}}|" for line in textwrap.wrap(text, width=width) or [""]]


def _finish_panel_lines(lines, height, width):
    """Clip low-priority rows and pad the panel to match the map height."""
    lines = lines[:height]
    return lines + [f"|{'':<{width}}|" for _ in range(height - len(lines))]


def _add_critical_warning(matchInfo, lines, height, width):
    """Reserve the final default-panel row for unread critical reports."""
    if not any(critical and not read for _, critical, read in matchInfo.pov.squad.reportLog):
        return lines
    warning = "Critical reports!"
    left_padding = (width - len(warning)) // 2
    right_padding = width - len(warning) - left_padding
    lines[-1] = (
        f"|{' ' * left_padding}{termcolor.colored(warning, 'yellow')}"
        f"{' ' * right_padding}|"
    )
    return lines


def menu_panel_lines(title, entries, height, width=SIDE_PANEL_WIDTH):
    """Build a temporary right-panel menu with a title and wrapped entries."""
    lines = [
        f"|{title[:width]:^{width}}|",
        "+" + ("-" * width) + "+",
    ]
    for entry in entries:
        lines.extend(_panel_text_lines(entry, width))
    return _finish_panel_lines(lines, height, width)


def _own_mech_panel_lines(mech, height, width):
    """Build the status/weapon fallback when the team tracks no enemies."""
    abilities = ", ".join(
        f"{ability.name} {'Unlimited' if ability.maxCharges is None else f'{ability.charges}/{ability.maxCharges}'}"
        for ability in mech.mechClass.hull.abilities
    ) or "None"
    weakest_limb = min(mech.mechClass.limbList, key=lambda limb: limb.limbCon)
    weakest_condition = round(weakest_limb.limbCon * 100)
    entries = [
        f"Condition: {round(mech.mechClass.condition)}%",
        f"Most damaged: {weakest_limb.name} ({weakest_condition}%)",
    ]
    if mech.cockpit.status < 2:
        pilot_condition = "Injured" if mech.cockpit.status == 1 else "Cockpit destroyed"
        entries.append(f"Pilot: {pilot_condition} (cockpit damaged)")
    entries.extend([
        f"AP: {mech.ap}/{mech.mechClass.apMax} | MP: {mech.mp}/{mech.mechClass.mpMax}",
        f"Energy: {mech.energy}/{mech.mechClass.energyMax} | Regen: {mech.mechClass.energyGen}",
        "Weapons:",
        *(_weapon_status(weapon) for weapon in mech.mechClass.gunList),
        f"Abilities: {abilities}",
        f"Radar: {'ON' if mech.radarOn else 'OFF'} | Speed: {mech.speed}",
    ])
    # The upper block stays visually stable: silhouette, centered identity,
    # then a right-panel-only divider before live details.
    identity = f"{mech.pilot.display_name} - {mech.mechClass.name}"[:width]
    lines = [
        *_centered_mech_lines(mech, width),
        f"|{identity:^{width}}|",
        "+" + ("-" * width) + "+",
    ]
    for entry in entries:
        lines.extend(_panel_text_lines(entry, width))
    return _finish_panel_lines(lines, height, width)


def _focused_contact_panel_lines(matchInfo, contacts, focus, height, width):
    """Build a sensor-limited target view plus a compact contact list."""
    observer = matchInfo.pov
    detail = radar.contact_details(observer, matchInfo, focus)
    identity = f"FOCUS: {detail['classification']}"[:width]
    lines = []
    # Hull art is only safe to show once visual confirmation or radar level 3
    # identifies the chassis. It is deliberately white: condition is unknown.
    if detail["silhouette_known"]:
        lines.extend(_centered_art_lines(focus.mechClass.hull.asciiArt, width, "white"))
    lines.extend([
        f"|{identity:^{width}}|",
        "+" + ("-" * width) + "+",
    ])
    sensor_source = "Visual" if detail["visually_confirmed"] else f"Radar ID {detail['radar_level']}"
    entries = [
        f"Position: {detail['position']} | Distance: {detail['distance']:.1f}",
        f"Movement: {detail['movement']}",
        f"Sensors: {sensor_source}",
        f"Return: {detail['return_power']} / {detail['threshold']}",
        "Tracked contacts:",
    ]
    for contact in contacts:
        contact_detail = radar.contact_details(observer, matchInfo, contact)
        marker = ">" if contact is focus else "-"
        entries.append(
            f"{marker} {contact_detail['classification']} {contact_detail['position']} "
            f"({contact_detail['distance']:.1f})"
        )
    for entry in entries:
        lines.extend(_panel_text_lines(entry, width))
    return _finish_panel_lines(lines, height, width)


def _side_panel_lines(matchInfo, height, width=SIDE_PANEL_WIDTH):
    """Show contact intelligence first, falling back to own weapon readiness."""
    observer = matchInfo.pov
    mission_lines = []
    if getattr(matchInfo, "raidObjective", None) is not None:
        mission_lines = _panel_text_lines("Raid Military Base", width)
        mission_lines.extend(_panel_text_lines(matchInfo.raidObjective.status(matchInfo), width))
        mission_lines.append("+" + "-" * width + "+")
        height -= len(mission_lines)
    contacts = radar.tracked_contacts(observer)
    focus = radar.panel_focus(observer)
    if focus is not None:
        lines = _focused_contact_panel_lines(matchInfo, contacts, focus, height, width)
    else:
        lines = _own_mech_panel_lines(observer, height, width)
    return _add_critical_warning(matchInfo, mission_lines + lines, height + len(mission_lines), width)


def _hud_lines(matchInfo, width):
    """Build the stable, full-width resource HUD shown above the tactical view."""
    mech = matchInfo.pov
    condition = round(mech.mechClass.condition)
    terrain = matchInfo.map[mech.pos[1]][mech.pos[0]].terrain.name
    entries = [
        f"HUD | {mech.pilot.display_name} | Pos: {mech.pos} | {condition}% | Tile: {terrain}",
        (
            f"AP {mech.ap}/{mech.mechClass.apMax} | MP {mech.mp}/{mech.mechClass.mpMax} | "
            f"EN {mech.energy}/{mech.mechClass.energyMax} +{mech.mechClass.energyGen} | "
            f"SPD {mech.speed} | RADAR {'ON' if mech.radarOn else 'OFF'}"
        ),
    ]
    lines = []
    for entry in entries:
        # A wrapped command separator can otherwise begin the next row with
        # ``|`` and look like a second left-hand border.
        lines.extend(line.lstrip("| ") for line in textwrap.wrap(entry, width=width) or [""])
    return lines


def _command_lines(width, command_text=None):
    """Build either the normal commands or the active menu's available keys."""
    if command_text is None:
        command_text = (
            "Commands | 'f' Fire | 'r' Toggle Radar | 'ab' Abilities | 'sq' Squad | "
            "'obj' Objectives | 'o' Options | 'n' Next | '5' Wait | '?' Help | 'end' End Turn"
        )
    # Separators may land at a wrap boundary; trimming both edges prevents a
    # separator from visually merging with the panel's actual border.
    return [line.strip("| ") for line in textwrap.wrap(command_text, width=width)]


def _command_panel_lines(width, command_text=None):
    """Keep the bottom panel at its reserved height for a stable display."""
    lines = _command_lines(width, command_text)
    return lines + [""] * max(0, COMMAND_PANEL_ROWS - len(lines))


# A continuous road or tunnel is the strategic representation of a route. It
# needs to remain visible even across a broad river or lake, while water still
# receives a smaller link bonus to preserve unbridged river crossings.
OVERVIEW_ROUTE_BONUSES = {"road": 100, "tunnel": 100, "water": 24}
OVERVIEW_ROUTE_TERRAINS = set(OVERVIEW_ROUTE_BONUSES)


def _route_crosses_chunk(chunk, terrain, known_tiles=None):
    """Return whether connected route tiles reach at least two chunk edges."""
    height, width = len(chunk), len(chunk[0])
    positions = {
        (row_index, column_index)
        for row_index, row in enumerate(chunk)
        for column_index, cell in enumerate(row)
        if cell.terrain is terrain
        and (known_tiles is None or tuple(cell.pos) in known_tiles)
    }
    while positions:
        frontier = [positions.pop()]
        edges = set()
        while frontier:
            row, column = frontier.pop()
            if row == 0:
                edges.add("south")
            if row == height - 1:
                edges.add("north")
            if column == 0:
                edges.add("west")
            if column == width - 1:
                edges.add("east")
            for delta_row, delta_column in (
                (-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1),
                (1, -1), (1, 0), (1, 1),
            ):
                neighbor = (row + delta_row, column + delta_column)
                if neighbor in positions:
                    positions.remove(neighbor)
                    frontier.append(neighbor)
        if len(edges) >= 2:
            return True
    return False


def overview_terrain(chunk, known_tiles=None):
    """Choose a chunk symbol from terrain that the viewing team has explored."""
    terrain_counts = {}
    for row in chunk:
        for cell in row:
            if known_tiles is not None and tuple(cell.pos) not in known_tiles:
                continue
            terrain_counts[cell.terrain] = terrain_counts.get(cell.terrain, 0) + 1

    scored_terrain = []
    for terrain, count in terrain_counts.items():
        score = count * terrain.overviewWeight
        if terrain.name in OVERVIEW_ROUTE_TERRAINS and _route_crosses_chunk(
            chunk, terrain, known_tiles,
        ):
            score += OVERVIEW_ROUTE_BONUSES[terrain.name]
        scored_terrain.append((score, count, terrain.overviewWeight, terrain))
    # The stable terrain name tie-break keeps seeded map rendering reproducible.
    return max(scored_terrain, key=lambda item: (item[0], item[1], item[2], item[3].name))[3]


def _overview_chunks(matchInfo, width, height):
    """Partition the full map into complete rectangular overview chunks."""
    rows = []
    for display_y in range(height):
        start_y = (display_y * matchInfo.mapHeight) // height
        end_y = ((display_y + 1) * matchInfo.mapHeight) // height
        row = []
        for display_x in range(width):
            start_x = (display_x * matchInfo.mapWidth) // width
            end_x = ((display_x + 1) * matchInfo.mapWidth) // width
            row.append([
                map_row[start_x:end_x]
                for map_row in matchInfo.map[start_y:end_y]
            ])
        rows.append(row)
    return rows


def _display_overview_chunk(matchInfo, chunk):
    """Render one overview chunk without exposing unexplored information."""
    viewing_team = matchInfo.pov.team
    visibility = viewing_team.mapVisibility
    chunk_tiles = {tuple(cell.pos) for row in chunk for cell in row}
    heat_team = getattr(matchInfo, "presenceDebugTeam", None)
    if heat_team is not None:
        from ..presence import REGION_SIZE
        scores = heat_team.presence.scores(matchInfo, heat_team)
        heat = max((scores.get((x // REGION_SIZE, y // REGION_SIZE), 0) for x, y in chunk_tiles), default=0)
        symbol = str(min(9, max(1, math.ceil(heat / 10)))) if heat >= .05 else "."
        print(termcolor.colored(symbol, "red" if heat >= 30 else "yellow" if heat >= .05 else "dark_grey"), end=" ")
        return
    terrain_revealed = (
        visibility.debug_reveal_all or visibility.debug_reveal_terrain or visibility.show_all_terrain
    )
    known_tiles = None if terrain_revealed else viewing_team.exploredTiles
    visible_tiles = chunk_tiles if known_tiles is None else chunk_tiles & known_tiles

    # Briefed mission locations are markers, not terrain discoveries. Reveal
    # only the objective symbol through fog, never its surrounding units.
    objective = next((objective for objective in matchInfo.mapFeatures.objectives
                      if chunk_tiles.intersection(objective.tiles)
                      and (visibility.show_all_objectives or visibility.debug_reveal_all
                           or visible_tiles.intersection(objective.tiles))), None)
    objective_symbol = ("R" if objective is not None and objective.kind == "raid_military_base"
                        else "M" if objective is not None and "base" in objective.kind else "O")

    # A completely undiscovered chunk conveys no terrain, units, bases, or
    # effects. The question mark intentionally makes this distinct from a
    # known stretch of open plains.
    if not visible_tiles:
        if objective is not None:
            print(termcolor.colored(objective_symbol, "green" if objective_symbol == "M" else "yellow"), end=" ")
        else:
            print(termcolor.colored("?", "dark_grey"), end=" ")
        return

    if getattr(matchInfo, "showTacticalLocations", False):
        marked_tiles = {
            tile
            for location in matchInfo.mapFeatures.tactical_locations
            for tile in location.marker_tiles
        }
        if visible_tiles & marked_tiles:
            print(termcolor.colored("X", "red"), end=" ")
            return
    entities = [
        entity
        for entity in matchInfo.entities
        if any(entity.pos == cell.pos for row in chunk for cell in row)
        and (
            (entity.team is viewing_team and visibility.show_friendly_entities)
            or (
                entity.team is not viewing_team
                and visibility.show_visual_enemies
                and (
                    visibility.debug_reveal_all
                    or tuple(entity.pos) in viewing_team.sharedVisibleTiles
                )
            )
        )
    ]
    active = next((entity for entity in entities if entity is matchInfo.pov), None)
    if active is not None:
        active.displayObject(active=True)
        return
    if len(entities) == 1:
        entities[0].displayObject()
        return
    if len(entities) > 1:
        print(termcolor.colored("+", "yellow"), end=" ")
        return
    if objective is not None:
        print(termcolor.colored(objective_symbol, "green" if objective_symbol == "M" else "yellow"), end=" ")
        return
    base_tiles = {
        tile
        for base in matchInfo.mapFeatures.military_bases
        for tile in base.tiles
    }
    if visible_tiles & base_tiles:
        print(termcolor.colored("M", "green"), end=" ")
        return
    effects = [
        effect
        for row in chunk
        for cell in row
        if tuple(cell.pos) in visible_tiles
        for effect in cell.effects
    ]
    if effects:
        effect = next((effect for effect in effects if effect.name == "fire"), effects[0])
        print(termcolor.colored(effect.symbol, effect.color), end=" ")
        return
    overview_terrain(chunk, known_tiles).displayTerrain()


def print_overview(matchInfo, command_text=None, right_panel=None):
    """Render the team's strategic map with an optional map-specific panel."""
    heat_team = getattr(matchInfo, "presenceDebugTeam", None)
    if heat_team is not None and right_panel is None:
        right_panel = (f"PRESENCE: {heat_team.name}", [
            "1–9: increasing suspicion. Dots: no estimate.",
            "Scores are not probabilities or actual enemy positions.",
            "Typical movement: 3 tiles per round; old estimates spread and fade.",
            "Map debug 'h': cycle teams and turn this view off.",
        ])
    window_width = min(matchInfo.windowWidth, matchInfo.mapWidth)
    window_height = min(matchInfo.windowHeight, matchInfo.mapHeight)
    chunks = _overview_chunks(matchInfo, window_width, window_height)
    panel_width = window_width * 2
    top_divider = "+" + ("-" * panel_width) + "+" + ("-" * SIDE_PANEL_WIDTH) + "+"
    full_panel_width = panel_width + SIDE_PANEL_WIDTH + 1
    full_divider = "+" + ("-" * full_panel_width) + "+"
    side_lines = (
        menu_panel_lines(*right_panel, window_height)
        if right_panel is not None
        else _side_panel_lines(matchInfo, window_height)
    )

    print(full_divider)
    for line in _hud_lines(matchInfo, full_panel_width):
        print(f"|{line:<{full_panel_width}}|")
    print(top_divider)
    for row, side_line in zip(reversed(chunks), side_lines):
        print("|", end="")
        for chunk in row:
            _display_overview_chunk(matchInfo, chunk)
        print(side_line)
    print(full_divider)
    if command_text is None:
        location_state = "ON" if matchInfo.showTacticalLocations else "OFF"
        command_text = (
            f"Map: 't' tactical locations {location_state} | 'Enter' or 'x' return"
        )
    for line in _command_panel_lines(full_panel_width, command_text):
        print(f"|{line:<{full_panel_width}}|")
    print(full_divider)


def printPOV(matchInfo, povX, povY, command_text=None, right_panel=None):
    """Render a rectangular tactical window centered on the supplied map position."""
    from mechgame.terrain import Cell

    # Small maps should not look empty merely because one requested dimension
    # exceeds the generated world. Each dimension stays odd so the point of
    # view remains centered independently on both axes.
    windowWidth = min(matchInfo.windowWidth, matchInfo.mapWidth)
    windowHeight = min(matchInfo.windowHeight, matchInfo.mapHeight)
    if windowWidth % 2 == 0:
        windowWidth -= 1
    if windowHeight % 2 == 0:
        windowHeight -= 1
    widthExtend = (windowWidth - 1) // 2
    heightExtend = (windowHeight - 1) // 2

    # Make the rectangular cell window.
    mapWindow = []
    xRow = []
    y = povY - heightExtend
    while y <= povY + heightExtend:
        x = povX - widthExtend
        while x <= povX + widthExtend:
            if y < 0 or y >= matchInfo.mapHeight or x < 0 or x >= matchInfo.mapWidth:
                # Mark space beyond the generated world as a border rather
                # than blank terrain, making map limits immediately obvious.
                xRow.append(Cell(matchInfo.border,[x, y]))
            else:
                xRow.append(matchInfo.map[y][x])
            x += 1
        # Tactical coordinates use a Cartesian convention: larger Y values are
        # farther north and therefore appear higher on the displayed map.
        mapWindow.insert(0, xRow)
        y += 1
        xRow = []

    
    # Each map cell renders as a symbol plus one trailing space, so the frame
    # width scales with the configured horizontal view dimension.
    panelWidth = windowWidth * 2
    topDivider = "+" + ("-" * panelWidth) + "+" + ("-" * SIDE_PANEL_WIDTH) + "+"
    fullPanelWidth = panelWidth + SIDE_PANEL_WIDTH + 1
    fullDivider = "+" + ("-" * fullPanelWidth) + "+"
    sideLines = (
        menu_panel_lines(right_panel[0], right_panel[1], windowHeight)
        if right_panel is not None else _side_panel_lines(matchInfo, windowHeight)
    )
    # The HUD remains in one dependable place above the map, independent of
    # how much detail the active mech panel can fit at this window height.
    print(fullDivider)
    for line in _hud_lines(matchInfo, fullPanelWidth):
        print(f"|{line:<{fullPanelWidth}}|")
    # This segmented edge simultaneously closes the HUD and opens the map and
    # active-mech panels, keeping the entire console in one shared frame.
    print(topDivider)
    for row, sideLine in zip(mapWindow, sideLines):
        print("|", end="")
        for cell in row:
            if cell.terrain == matchInfo.border:
                cell.terrain.displayTerrain() #display borders
            elif cell.canSee == True:
                    cell.displayCell(matchInfo) #already anticipates entities on cell, will display entity if visible
            elif cell.radarReturn == True:
                    cell.displayRadarReturn(matchInfo)
            else:
                 print(" ", end = " ")
        print(sideLine)
    # This shared divider closes both upper panels and opens the command bar.
    print(fullDivider)
    for line in _command_panel_lines(fullPanelWidth, command_text):
        print(f"|{line:<{fullPanelWidth}}|")
    print(fullDivider)
    return
    
