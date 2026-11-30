"""Measure cold, incremental and observation-only updates with <=50 entities."""

import argparse
import math
import random
import time

from mechgame.catalog import create_mech
from mechgame.entities import Entity, Pilot
from mechgame.presence import PresenceMap
from mechgame.runner import Game
from mechgame.teams import Squad, Team


def benchmark(count=40):
    if not 2 <= count <= 50:
        raise ValueError("Performance fixtures must contain 2–50 entities.")
    match = Game(map_size=100, rng=random.Random(0)).create_match()
    entities = [Entity(create_mech("lancer.type_a"), Pilot(str(index))) for index in range(count)]
    friendly_count = max(1, count // 5)
    friendly = Squad("Friendly", entities[:friendly_count], "combat")
    enemy = Squad("Enemy", entities[friendly_count:], "combat")
    team = Team("Friendly", [friendly])
    match.teamList = [team, Team("Enemy", [enemy])]
    match.entities = entities
    model = team.presence
    for index, mech in enumerate(enemy.mechList):
        mech.pos = [10 + index % 8 * 10, 10 + index // 8 * 10]
        model.record(index, mech.pos, 0, 100)

    def measure(action):
        start = time.perf_counter()
        value = action()
        return value, (time.perf_counter() - start) * 1000

    match.matchRound = 9
    model.scores(match, team)
    match.matchRound = 10
    model.advance(10)
    incremental, step_ms = measure(lambda: model.scores(match, team))
    cold = PresenceMap()
    cold.evidence = dict(model.evidence)
    rebuilt, cold_ms = measure(lambda: cold.scores(match, team))
    assert all(math.isclose(value, rebuilt[region]) for region, value in incremental.items())
    model.see([match.map[12][12]], [], 10)
    _, observation_ms = measure(lambda: model.scores(match, team))
    _, cached_ms = measure(lambda: model.scores(match, team))
    print(f"Entities: {count}; contact snapshots: {len(enemy.mechList)}")
    print(f"Cold rebuild: {cold_ms:.3f} ms; next-round expansion: {step_ms:.3f} ms")
    print(f"One-cell observation: {observation_ms:.3f} ms; cached read: {cached_ms:.6f} ms")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--entities", type=int, default=40, choices=range(2, 51))
    benchmark(parser.parse_args().entities)
