"""Team suspicion estimates from observations, never live hidden entities."""

from dataclasses import dataclass
from collections import deque
import math

from .formation import MAX_LEADER_DISTANCE

REGION_SIZE = 5
TRAVEL_PER_ROUND = 3
MAX_AGE = 12
OBSERVED_GROUP_LINK_DISTANCE = MAX_LEADER_DISTANCE + 1
OBSERVED_GROUP_CONTACT_AGE = 2


@dataclass(frozen=True)
class Evidence:
    position: tuple
    round: int
    strength: float
    uncertainty: int = 0
    velocity: tuple = (0, 0)
    signature: float | None = None
    motion_observed: bool = False
    observed_size: int | None = None


@dataclass(frozen=True)
class ObservedGroup:
    """A team estimate built from recent individual contact observations."""

    contacts: tuple[tuple[int, Evidence], ...]
    average_position: tuple[float, float]
    average_velocity: tuple[float, float] | None
    current_count: int
    motion_sample_count: int
    last_observed_round: int
    span: float

    @property
    def estimated_count(self):
        return len(self.contacts)

    @property
    def estimated_force(self):
        """Use class-based force estimates, with Class 2 as the unknown baseline."""
        return sum(3 ** ((item.observed_size if item.observed_size is not None else 2) - 2)
                   for _, item in self.contacts)

    @property
    def classified_count(self):
        return sum(item.observed_size is not None for _, item in self.contacts)

    @property
    def average_direction(self):
        if self.average_velocity is None:
            return None
        speed = math.hypot(*self.average_velocity)
        return tuple(component / speed for component in self.average_velocity) if speed else (0.0, 0.0)


class _Spread:
    """Retain visited cells and an unexpanded boundary for one observation."""
    def __init__(self, item):
        self.item = item
        self.reached = {item.position}
        self.frontier = deque([(item.position, 0)])
        self.bins = {}
        self.raw = {}
        self.total = 0
        self.changed = set()
        self.add(item.position)

    def add(self, point):
        dot = sum((point[i] - self.item.position[i]) * self.item.velocity[i] for i in (0, 1))
        weight = 1.5 if dot > 0 else .75 if dot < 0 else 1
        region = (point[0] // REGION_SIZE, point[1] // REGION_SIZE)
        self.bins.setdefault(region, {})[point] = weight
        self.total += weight
        self.changed.add(region)

    def expand(self, radius, match, team):
        while self.frontier and self.frontier[0][1] < radius:
            point, distance = self.frontier.popleft()
            for dx, dy in ((-1,-1), (0,-1), (1,-1), (-1,0), (1,0), (-1,1), (0,1), (1,1)):
                candidate = (point[0] + dx, point[1] + dy)
                if candidate in self.reached or not (0 < candidate[0] < match.mapWidth - 1 and 0 < candidate[1] < match.mapHeight - 1):
                    continue
                if candidate in team.exploredTiles or team.mapVisibility.show_all_terrain:
                    if not match.map[candidate[1]][candidate[0]].terrain.passable:
                        continue
                self.reached.add(candidate)
                self.frontier.append((candidate, distance + 1))
                self.add(candidate)


class PresenceMap:
    """Sparse evidence and cached 5x5-region scores, not probabilities."""
    def __init__(self):
        self.evidence = {}
        self.cleared = {}
        self.radar_scans = {}
        self.known_enemy_presence = False
        self.claims = {}
        self._cache = None
        self._round = -1
        self._spreads = {}
        self._dirty_regions = set()
        self._blocked = set()
        self._geometry_changes = set()
        self._reveal = None
        self._revision = 0
        self._targets = {}

    def observed_groups(self, round_number, link_distance=OBSERVED_GROUP_LINK_DISTANCE, *, local_fixes=None, minimum_count=2):
        """Group recent fixes connected by nearby contacts, regardless of total span."""
        evidence = self.evidence if not local_fixes else {**self.evidence, **local_fixes}
        contacts = sorted(
            ((key[1], item) for key, item in evidence.items()
             if isinstance(key, tuple) and len(key) == 2 and key[0] == "contact"
             and 0 <= round_number - item.round <= OBSERVED_GROUP_CONTACT_AGE),
            key=lambda contact: (-contact[1].round, contact[1].position),
        )
        estimates = []
        while contacts:
            group = [contacts.pop(0)]
            # Grow through every nearby contact. Rebuilding from current evidence
            # lets formerly connected groups split without retaining old membership.
            for _, member in group:
                remaining = []
                for contact in contacts:
                    if math.dist(member.position, contact[1].position) <= link_distance:
                        group.append(contact)
                    else:
                        remaining.append(contact)
                contacts = remaining
            if len(group) < minimum_count:
                continue
            positions = [item.position for _, item in group]
            velocities = [item.velocity for _, item in group if item.motion_observed]
            estimates.append(ObservedGroup(
                contacts=tuple(group),
                average_position=tuple(sum(axis) / len(positions) for axis in zip(*positions)),
                average_velocity=tuple(sum(axis) / len(velocities) for axis in zip(*velocities)) or None,
                current_count=sum(item.round == round_number for _, item in group),
                motion_sample_count=len(velocities),
                last_observed_round=max(item.round for _, item in group),
                span=max(math.dist(point, other) for point in positions for other in positions),
            ))
        return tuple(estimates)

    def record(self, key, position, round_number, strength, uncertainty=0, velocity=None, signature=None,
               observed_size=None):
        previous = self.evidence.get(key)
        if observed_size is None and previous is not None:
            observed_size = previous.observed_size
        item = Evidence(tuple(position), round_number, strength, uncertainty,
                        tuple(velocity) if velocity is not None else (0, 0), signature,
                        velocity is not None, observed_size)
        if previous == item:
            return False
        if previous and previous.round == round_number and previous.position == item.position and previous.strength > strength:
            return False
        self.evidence[key] = item
        # Bound sound/contact history independently of map dimensions.
        if len(self.evidence) > 64:
            oldest = min(self.evidence, key=lambda key: self.evidence[key].round)
            self.evidence.pop(oldest)
        self.known_enemy_presence = True
        self._revision += 1
        self._cache = None
        return True

    def see(self, cells, enemies, round_number):
        occupied = {tuple(enemy.pos) for enemy in enemies}
        changed = False
        for cell in cells:
            point = tuple(cell.pos)
            blocked = not cell.terrain.passable
            if blocked != (point in self._blocked):
                changed = True
                self._geometry_changes.add((point[0] // REGION_SIZE, point[1] // REGION_SIZE))
                if blocked:
                    self._blocked.add(point)
                else:
                    self._blocked.discard(point)
            if point not in occupied and self.cleared.get(point) != round_number:
                self.cleared[point] = round_number
                self._dirty_regions.add((point[0] // REGION_SIZE, point[1] // REGION_SIZE))
                changed = True
            elif point in occupied and point in self.cleared:
                self.cleared.pop(point)
                self._dirty_regions.add((point[0] // REGION_SIZE, point[1] // REGION_SIZE))
                changed = True
        if changed:
            self._cache = None

    def scan(self, source_id, round_number, coverage, detected):
        previous = self.radar_scans.get(source_id)
        for point in coverage:
            self._dirty_regions.add((point[0] // REGION_SIZE, point[1] // REGION_SIZE))
        if previous:
            for point in previous[1]:
                self._dirty_regions.add((point[0] // REGION_SIZE, point[1] // REGION_SIZE))
        self.radar_scans[source_id] = (round_number, coverage, set(detected))
        self._revision += 1
        self._cache = None

    def advance(self, round_number):
        self.evidence = {key: item for key, item in self.evidence.items() if round_number - item.round <= MAX_AGE}
        for _, coverage, _ in self.radar_scans.values():
            self._dirty_regions.update((x // REGION_SIZE, y // REGION_SIZE) for x, y in coverage)
        self.radar_scans.clear()
        self._spreads = {key: spread for key, spread in self._spreads.items() if key in self.evidence}
        self._targets = {squad: target for squad, target in self._targets.items() if squad.mechList}
        self.claims.clear()
        self._cache = None

    def scores(self, match, team):
        if (self._cache is not None and self._round == match.matchRound
                and self._reveal == team.mapVisibility.show_all_terrain):
            return self._cache
        # A map reveal changes assumed barriers. Other terrain observations
        # invalidate only spreads intersecting changed regions.
        reveal = team.mapVisibility.show_all_terrain
        if self._reveal != reveal:
            self._spreads.clear()
            self._reveal = reveal
        recent = ({(x // REGION_SIZE, y // REGION_SIZE) for (x, y), turn in self.cleared.items()
                   if 0 <= match.matchRound - turn <= 3} if self._round != match.matchRound else set())
        dirty = self._dirty_regions | recent
        scores = {}
        from .radar import entity_detection_threshold
        for key, item in self.evidence.items():
            age = match.matchRound - item.round
            if age < 0 or age > MAX_AGE:
                continue
            spread = self._spreads.get(key)
            if (spread is None or spread.item != item
                    or self._geometry_changes.intersection(spread.bins)):
                spread = self._spreads[key] = _Spread(item)
            spread.expand(item.uncertainty + age * TRAVEL_PER_ROUND, match, team)
            affected = spread.changed | dirty.intersection(spread.bins)
            for region in affected:
                raw = 0
                for point, weight in spread.bins[region].items():
                    since_clear = match.matchRound - self.cleared.get(point, -100)
                    weight *= min(1, max(0, since_clear) / 3)
                    if item.signature is not None and age > 0:
                        for turn, coverage, detected in self.radar_scans.values():
                            if turn == match.matchRound and key not in detected and coverage.get(point, 0) >= entity_detection_threshold(item.signature):
                                weight *= .15
                                break
                    raw += weight
                spread.raw[region] = raw
            spread.changed.clear()
            factor = item.strength * (.82 ** age) / spread.total
            for region, raw in spread.raw.items():
                scores[region] = scores.get(region, 0) + factor * raw
        self._dirty_regions.clear()
        self._geometry_changes.clear()
        self._cache, self._round = scores, match.matchRound
        return scores

    def search_target(self, match, squad, *, reserve=True):
        """Choose an unclaimed suspicious region, charging for travel distance."""
        team, leader = squad.team, squad.squadLead
        lost_groups = [group for group in self.observed_groups(match.matchRound) if not group.current_count]
        previous = self._targets.get(squad) if reserve else None
        if previous:
            point, selected_round, revision = previous
            region = (point[0] // REGION_SIZE, point[1] // REGION_SIZE)
            usable = (self.cleared.get(point, -1) < selected_round and math.dist(leader.pos, point) > 2
                      and not any(owner is not squad and claim == region for owner, claim in self.claims.items()))
            newly_lost = selected_round < match.matchRound and any(
                group.last_observed_round >= selected_round for group in lost_groups
            )
            if (usable and not newly_lost and revision == self._revision and not self._geometry_changes
                    and self._reveal == team.mapVisibility.show_all_terrain):
                self.claims[squad] = region
                return point
        search_foci = []
        for group in lost_groups:
            age = match.matchRound - group.last_observed_round
            velocity = group.average_velocity or (0, 0)
            speed = min(math.hypot(*velocity), TRAVEL_PER_ROUND)
            distance = speed * age * group.motion_sample_count / group.estimated_count
            direction = group.average_direction or (0, 0)
            focus = tuple(position + component * distance
                          for position, component in zip(group.average_position, direction))
            search_foci.append((focus, age))
        candidates = []
        for region, heat in self.scores(match, team).items():
            if heat < .05 or any(owner is not squad and claimed == region for owner, claimed in self.claims.items()):
                continue
            x, y = region[0] * REGION_SIZE, region[1] * REGION_SIZE
            cells = [(cx, cy) for cy in range(max(1, y), min(y + REGION_SIZE, match.mapHeight - 1))
                     for cx in range(max(1, x), min(x + REGION_SIZE, match.mapWidth - 1))
                     if self.cleared.get((cx, cy), -1) < match.matchRound]
            cells = [point for point in cells if point not in team.exploredTiles and not team.mapVisibility.show_all_terrain
                     or (match.map[point[1]][point[0]].terrain.passable
                         and (not match.map[point[1]][point[0]].terrain.requireFloat or leader.mechClass.canFloat or leader.flying or leader.size == 6))]
            if not cells:
                continue
            center = (x + 2, y + 2)
            point = min(cells, key=lambda point: (math.dist(point, center), math.dist(point, leader.pos)))
            energy = (match.map[point[1]][point[0]].terrain.moveCost[leader.size]
                      if point in team.exploredTiles or team.mapVisibility.show_all_terrain else 1)
            score = heat / (1 + math.dist(leader.pos, point) / 15 + max(0, energy) / 4)
            # Bias existing evidence without creating suspicion in empty or cleared regions.
            score *= 1 + max((.75 / age * max(0, 1 - math.dist(point, focus) / REGION_SIZE)
                             for focus, age in search_foci), default=0)
            candidates.append((score, region, point))
        if not candidates:
            return None
        best_score, region, point = max(candidates)
        if previous and usable:
            old_point = previous[0]
            old_region = (old_point[0] // REGION_SIZE, old_point[1] // REGION_SIZE)
            old = next((candidate for candidate in candidates if candidate[1] == old_region), None)
            if old and best_score < old[0] * 1.5:
                region, point = old_region, old_point
        if reserve:
            self.claims[squad] = region
            self._targets[squad] = (point, match.matchRound, self._revision)
        return point
