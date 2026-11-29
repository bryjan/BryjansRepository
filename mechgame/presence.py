"""Team suspicion estimates from observations, never live hidden entities."""

from dataclasses import dataclass
from collections import deque
import math

REGION_SIZE = 5
TRAVEL_PER_ROUND = 3
MAX_AGE = 12


@dataclass(frozen=True)
class Evidence:
    position: tuple
    round: int
    strength: float
    uncertainty: int = 0
    velocity: tuple = (0, 0)
    signature: float | None = None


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

    def record(self, key, position, round_number, strength, uncertainty=0, velocity=(0, 0), signature=None):
        item = Evidence(tuple(position), round_number, strength, uncertainty, tuple(velocity), signature)
        previous = self.evidence.get(key)
        if previous == item:
            return
        if previous and previous.round == round_number and previous.position == item.position and previous.strength > strength:
            return
        self.evidence[key] = item
        # Bound sound/contact history independently of map dimensions.
        if len(self.evidence) > 64:
            oldest = min(self.evidence, key=lambda key: self.evidence[key].round)
            self.evidence.pop(oldest)
        self.known_enemy_presence = True
        self._cache = None

    def see(self, cells, enemies, round_number):
        occupied = {tuple(enemy.pos) for enemy in enemies}
        changed = False
        for cell in cells:
            point = tuple(cell.pos)
            if point not in occupied and self.cleared.get(point) != round_number:
                self.cleared[point] = round_number
                changed = True
            elif point in occupied and point in self.cleared:
                self.cleared.pop(point)
                changed = True
        if changed:
            self._cache = None

    def scan(self, source_id, round_number, coverage, detected):
        self.radar_scans[source_id] = (round_number, coverage, set(detected))
        self._cache = None

    def advance(self, round_number):
        self.evidence = {key: item for key, item in self.evidence.items() if round_number - item.round <= MAX_AGE}
        self.radar_scans.clear()
        self.claims.clear()
        self._cache = None

    def scores(self, match, team):
        if self._cache is not None and self._round == match.matchRound:
            return self._cache
        scores = {}
        for key, item in self.evidence.items():
            age = match.matchRound - item.round
            if age < 0 or age > MAX_AGE:
                continue
            radius = item.uncertainty + age * TRAVEL_PER_ROUND
            start = item.position
            reached, queue = {start}, deque([(start, 0)])
            while queue:
                point, distance = queue.popleft()
                if distance >= radius:
                    continue
                for dx, dy in ((-1,-1), (0,-1), (1,-1), (-1,0), (1,0), (-1,1), (0,1), (1,1)):
                    candidate = (point[0] + dx, point[1] + dy)
                    if candidate in reached or not (0 < candidate[0] < match.mapWidth - 1 and 0 < candidate[1] < match.mapHeight - 1):
                        continue
                    if candidate in team.exploredTiles or team.mapVisibility.show_all_terrain:
                        terrain = match.map[candidate[1]][candidate[0]].terrain
                        # Water remains possible: the unknown unit may float.
                        if not terrain.passable:
                            continue
                    reached.add(candidate)
                    queue.append((candidate, distance + 1))
            mass = {}
            for point in reached:
                weight = 1.0
                if item.velocity != (0, 0):
                    dot = sum((point[i] - start[i]) * item.velocity[i] for i in (0, 1))
                    weight *= 1.5 if dot > 0 else .75 if dot < 0 else 1
                region = (point[0] // REGION_SIZE, point[1] // REGION_SIZE)
                # Normalize before clearing so observing empty ground removes
                # suspicion instead of shifting it into other regions.
                mass[point] = (region, weight)
            total = sum(weight for _, weight in mass.values()) or 1
            for point, (region, weight) in mass.items():
                since_clear = match.matchRound - self.cleared.get(point, -100)
                weight *= min(1, max(0, since_clear) / 3)
                if item.signature is not None and age > 0:
                    from .radar import entity_detection_threshold
                    for observed_round, coverage, detected in self.radar_scans.values():
                        if observed_round == match.matchRound and key not in detected and coverage.get(point, 0) >= entity_detection_threshold(item.signature):
                            weight *= .15
                            break
                scores[region] = scores.get(region, 0) + item.strength * (.82 ** age) * weight / total
        self._cache, self._round = scores, match.matchRound
        return scores

    def search_target(self, match, squad):
        """Choose an unclaimed suspicious region, charging for travel distance."""
        team, leader = squad.team, squad.squadLead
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
            candidates.append((score, region, point))
        if not candidates:
            return None
        _, region, point = max(candidates)
        self.claims[squad] = region
        return point
