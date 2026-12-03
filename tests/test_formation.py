"""Followers keep their movement burst and route around known obstructions."""

import math
import random
import unittest
from unittest.mock import patch

from mechgame.runner import Game
from mechgame.ai import _can_begin_movement, _move_follower, _move_leader


class FormationTests(unittest.TestCase):
    def setUp(self):
        self.match = Game(map_size=40, window_size=9, rng=random.Random(0)).create_match()
        self.squad = self.match.playerSquad
        self.leader, self.follower = self.squad.mechList[:2]
        self.wing = self.squad.mechList[2]
        self.squad.mechList = [self.leader, self.follower]
        self.match.entities = [self.leader, self.follower]
        self.squad.team.mapVisibility.show_all_terrain = True
        for row in self.match.map:
            for cell in row:
                if cell.terrain is not self.match.border:
                    cell.terrain = self.match.plains
        self.squad.setMovementPolicy(mode="move")

    def test_repeated_follow_passes_do_not_restart_the_energy_gate(self):
        follower = self.follower
        follower.pos = [5, 10]
        starting_ap, starting_energy = follower.ap, follower.energy
        for _ in range(4):
            self.leader.pos = [follower.pos[0] + 5, 10]
            self.assertTrue(_move_follower(self.match, self.squad, follower, 10, False))
            self.assertLessEqual(math.dist(follower.pos, self.leader.pos), 4)
        self.assertEqual(follower.ap, starting_ap - 4)
        self.assertEqual(follower.energy, starting_energy - 4)
        self.assertTrue(_can_begin_movement(follower, "move"))

    def test_new_turn_requires_a_new_burst_ceiling(self):
        follower = self.follower
        follower.pos = [5, 10]
        self.leader.pos = [16, 10]
        _move_follower(self.match, self.squad, follower, 10, False)
        follower.energy = math.ceil(follower.mechClass.energyMax * .7)
        follower.roundRefresh(self.match)
        self.assertIsNone(follower.movementBurstMode)
        self.assertFalse(_can_begin_movement(follower, "move"))

    def test_follower_moves_inward_even_with_a_nearby_teammate(self):
        self.squad.mechList.append(self.wing)
        self.match.entities.append(self.wing)
        self.leader.pos, self.wing.pos, self.follower.pos = [20, 20], [16, 20], [12, 20]

        self.assertTrue(_move_follower(self.match, self.squad, self.follower, 10, False))
        self.assertLessEqual(math.dist(self.follower.pos, self.leader.pos), 7)
        self.assertGreaterEqual(math.dist(self.follower.pos, self.wing.pos), 3)

    def test_leader_stops_before_leaving_the_rear_at_the_tether_edge(self):
        self.squad.mechList.append(self.wing)
        self.match.entities.append(self.wing)
        self.leader.pos, self.wing.pos, self.follower.pos = [20, 20], [17, 20], [14, 20]

        with patch("mechgame.ai._leader_destination", return_value=(32, 20)):
            self.assertTrue(_move_leader(self.match, self.squad, 10, False))
        self.assertLessEqual(math.dist(self.leader.pos, self.follower.pos), 8)

    def test_closest_follower_closes_the_gap_to_an_isolated_leader(self):
        self.squad.mechList.append(self.wing)
        self.match.entities.append(self.wing)
        self.leader.pos, self.wing.pos, self.follower.pos = [20, 20], [14, 20], [11, 20]

        self.assertTrue(_move_follower(self.match, self.squad, self.wing, 10, False))
        self.assertLessEqual(math.dist(self.leader.pos, self.wing.pos), 4)

    def test_follower_detours_around_wall_instead_of_oscillating(self):
        follower = self.follower
        follower.pos = [4, 10]
        self.leader.pos = [22, 10]
        for y in range(4, 17):
            self.match.map[y][5].terrain = self.match.blank
        for _ in range(5):
            follower.ap = follower.mechClass.apMax
            follower.mp = follower.mechClass.mpMax
            follower.energy = follower.mechClass.energyMax
            _move_follower(self.match, self.squad, follower, 10, False)
            if math.dist(follower.pos, self.leader.pos) <= 10:
                break
        self.assertGreater(follower.pos[0], 5)
        self.assertLessEqual(math.dist(follower.pos, self.leader.pos), 10)

    def test_observed_explosion_spreads_ai_squad_until_three_quiet_rounds(self):
        self.squad.playerControlled = False
        self.leader.pos, self.follower.pos = [20, 20], [17, 20]
        impact = [20, 19]
        self.match.explosion(impact, radius=0, size=0, damage=0, soundRange=12)
        self.assertFalse(self.squad.spreadFormation)

        self.leader.visibleCells = [self.match.map[19][20]]
        self.match.explosion(impact, radius=0, size=0, damage=0)
        self.assertTrue(self.squad.spreadFormation)
        self.assertTrue(_move_follower(self.match, self.squad, self.follower, 10, False))
        self.assertGreaterEqual(math.dist(self.leader.pos, self.follower.pos), 5)

        self.match.matchRound = 2
        self.match.explosion(impact, radius=0, size=0, damage=0)
        self.match.matchRound = 4
        self.squad.updateSpreadFormation(self.match)
        self.assertTrue(self.squad.spreadFormation)

        self.follower.noteCombat("enemy in visual range")
        self.match.matchRound = 5
        self.squad.updateSpreadFormation(self.match)
        self.assertTrue(self.squad.spreadFormation)
        self.follower.inCombat = False
        self.match.matchRound = 7
        self.squad.updateSpreadFormation(self.match)
        self.assertTrue(self.squad.spreadFormation)
        self.match.matchRound = 8
        self.squad.updateSpreadFormation(self.match)
        self.assertFalse(self.squad.spreadFormation)
        self.assertTrue(any("tighten formation" in entry for _, entry in self.squad.aiLog))

    def test_manually_controlled_squad_keeps_formation_after_observed_blast(self):
        self.leader.visibleCells = [self.match.map[19][20]]
        self.match.explosion([20, 19], radius=0, size=0, damage=0)
        self.assertFalse(self.squad.spreadFormation)


if __name__ == "__main__":
    unittest.main()
