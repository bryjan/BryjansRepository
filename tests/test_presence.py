"""Enemy-presence estimates respect observations, terrain and squad duties."""

import random
import unittest
from unittest.mock import patch

from mechgame.presence import PresenceMap
from mechgame.runner import Game
from mechgame.ai import SquadGoal
from mechgame import coordination, recon, radar
from mechgame.commands.navigation import debugMapMenu
from mechgame.ui import tactical


class PresenceTests(unittest.TestCase):
    def test_patrol_columns_merge_at_contact_and_split_after_separating(self):
        presence = PresenceMap()
        for turn, positions in enumerate(((5, 15, 28, 38), (5, 15, 26, 36), (5, 15, 28, 38))):
            for index, x in enumerate(positions):
                presence.record(("contact", index), (x, 10), turn, 100)
            groups = presence.observed_groups(turn)
            if turn == 1:
                group, = groups
                self.assertEqual(group.current_count, 4)
                self.assertEqual(group.span, 31)
            else:
                self.assertEqual([group.current_count for group in groups], [2, 2])

    def setUp(self):
        self.match = Game(map_size=40, rng=random.Random(0)).create_match()
        self.team = self.match.teamList[1]
        self.squad = self.team.squadsList[0]
        self.model = self.team.presence
        self.team.mapVisibility.show_all_terrain = True
        for row in self.match.map[1:-1]:
            for cell in row[1:-1]:
                cell.terrain = self.match.plains

    def test_new_radar_fix_replaces_position_at_equal_or_weaker_power(self):
        observer = self.squad.squadLead
        target = self.match.pov
        threshold = radar.entity_detection_threshold(target.radarSig)
        for power, can_aim in ((2 * threshold, True), (threshold, False)):
            with self.subTest(power=power):
                self.team.radarContacts.clear()
                target.pos = [12, 12]
                radar.remember_contact(self.team, target, 2 * threshold)
                target.turnStartPos = [17, 12]
                target.pos = [20, 12]
                target.speed = 3
                radar.remember_contact(self.team, target, power)
                target.pos = [35, 35]

                details = radar.contact_details(observer, self.match, target)
                self.assertEqual(details["position"], [20, 12])
                self.assertEqual(details["return_power"], 2 * threshold)
                self.assertTrue(details["identified"])
                self.assertEqual(radar.can_aim_at_contact(observer, self.match, target), can_aim)
                if not can_aim:
                    self.assertEqual(details["movement"], "unresolved")
                    self.assertEqual(coordination.observed_fix(self.match, self.team, target)[1], (0, 0))

    def test_contact_spreads_three_steps_per_round_and_decays(self):
        self.model.record("contact", (12, 12), 0, 100)
        first = dict(self.model.scores(self.match, self.team))
        self.assertEqual(first, {(2, 2): 100})
        self.match.matchRound = 2
        later = self.model.scores(self.match, self.team)
        self.assertGreater(len(later), 1)
        self.assertLess(sum(later.values()), 100)
        self.assertTrue(all(1 <= x <= 3 and 1 <= y <= 3 for x, y in later))
        self.match.matchRound = 13
        self.assertEqual(self.model.scores(self.match, self.team), {})

    def test_empty_visual_clears_suspicion_without_terrain_reveal_counting_as_search(self):
        self.model.record("contact", (12, 12), 0, 100)
        self.assertEqual(sum(self.model.scores(self.match, self.team).values()), 100)
        self.model.see([self.match.map[12][12]], [], 0)
        self.assertEqual(sum(self.model.scores(self.match, self.team).values()), 0)

    def test_known_wall_blocks_propagation(self):
        for y in range(1, 39):
            self.match.map[y][15].terrain = self.match.blank
        self.model.record("contact", (12, 12), 0, 100)
        self.match.matchRound = 3
        self.assertTrue(all(x < 3 for x, _ in self.model.scores(self.match, self.team)))

    def test_radar_clear_requires_sufficient_detection_power(self):
        self.model.record("contact", (12, 12), 0, 100, signature=100)
        self.match.matchRound = 1
        baseline = sum(self.model.scores(self.match, self.team).values())
        coverage = {(x, y): 200 for x in range(9, 16) for y in range(9, 16)}
        self.model.scan("scanner", 1, coverage, [])
        self.assertAlmostEqual(sum(self.model.scores(self.match, self.team).values()), baseline)
        self.model.scan("scanner", 1, {point: 400 for point in coverage}, [])
        self.assertLess(sum(self.model.scores(self.match, self.team).values()), baseline / 2)

    def test_patrol_searches_only_when_whole_team_is_out_of_combat(self):
        self.model.record("contact", (25, 25), 0, 100, uncertainty=6)
        self.squad.currentGoal = SquadGoal("patrol", "patrol", "patrol_location", 100, ((10, 10),))
        recon.prepare(self.match, self.squad)
        self.assertIsNotNone(self.squad.investigationPosition)
        self.squad.investigationPlannedRound = -1
        self.squad.squadLead.inCombat = True
        recon.prepare(self.match, self.squad)
        self.assertIsNone(self.squad.investigationPosition)

    def test_guards_and_reinforcements_keep_orders(self):
        self.model.record("contact", (25, 25), 0, 100)
        for kind in ("defend_location", "return_to_defend", "reinforce", "attack", "attack_military_base"):
            self.squad.currentGoal = SquadGoal(kind, kind, kind, 150, ((10, 10),))
            self.squad.investigationPlannedRound = -1
            recon.prepare(self.match, self.squad)
            self.assertIsNone(self.squad.investigationPosition)

    def test_patrol_search_favors_course_of_recently_lost_group(self):
        self.squad.currentGoal = SquadGoal("patrol", "patrol", "patrol_location", 100)
        self.squad.squadLead.pos = [14, 8]
        for index, position in enumerate(((13, 12), (15, 12))):
            self.model.record(("contact", index), position, 0, 100, velocity=(3, 0))

        with patch.object(self.model, "scores", return_value={(2, 2): 10, (3, 2): 10}):
            recon.prepare(self.match, self.squad)
            self.assertEqual(self.squad.investigationPosition, (12, 12))

            self.match.matchRound = 1
            self.model.advance(1)
            recon.prepare(self.match, self.squad)
            self.assertEqual(self.squad.investigationPosition, (17, 12))

            for x in range(15, 20):
                for y in range(10, 15):
                    self.model.cleared[x, y] = 1
            self.assertEqual(self.model.search_target(self.match, self.squad), (12, 12))

    def test_region_claims_avoid_duplicate_search_and_reset_each_round(self):
        self.model.record("contact", (25, 25), 0, 100, uncertainty=8)
        first = self.model.search_target(self.match, self.squad)
        self.model.claims[object()] = self.model.claims.pop(self.squad)
        second = self.model.search_target(self.match, self.squad)
        self.assertNotEqual((first[0] // 5, first[1] // 5), (second[0] // 5, second[1] // 5))
        self.model.advance(1)
        self.assertFalse(self.model.claims)

    def test_debug_heat_view_does_not_reveal_terrain(self):
        original = set(self.match.pov.team.exploredTiles)
        with patch("builtins.input", side_effect=["h", "x"]), patch("mechgame.commands.navigation.pv.print_overview"):
            debugMapMenu(self.match)
        self.assertIs(self.match.presenceDebugTeam, self.match.teamList[0])
        self.match.presenceDebugTeam.presence.record("sound", (12, 12), 0, 30)
        with patch("builtins.print") as output:
            tactical._display_overview_chunk(self.match, [[self.match.map[12][12]]])
        self.assertTrue(output.called)
        self.assertEqual(self.match.pov.team.exploredTiles, original)

    def test_known_motion_biases_spread_without_extending_three_step_radius(self):
        self.model.record("contact", (12, 12), 0, 100, velocity=(1, 0))
        self.match.matchRound = 1
        scores = self.model.scores(self.match, self.team)
        self.assertGreater(scores[(3, 2)], scores[(1, 2)])
        self.assertTrue(all(1 <= x <= 3 and 1 <= y <= 3 for x, y in scores))

    def test_shared_visual_fix_is_a_snapshot_not_live_hidden_tracking(self):
        observer = self.squad.squadLead
        enemy = self.match.playerSquad.squadLead
        observer.pos, enemy.pos = [10, 10], [12, 12]
        observer.mechClass.shareData = True
        observer.getVis(self.match)
        key = ("contact", id(enemy))
        self.assertEqual(self.model.evidence[key].position, (12, 12))
        enemy.pos = [35, 35]
        self.assertEqual(self.model.evidence[key].position, (12, 12))

    def test_stationary_radar_reobserves_after_round_cache_expires(self):
        observer = self.squad.squadLead
        observer.mechClass.shareData = True
        observer.mechClass.radarPower = 600
        observer.radarOn = True
        observer.pos = [10, 10]
        enemy = self.match.playerSquad.squadLead
        enemy.pos, enemy.radarSig = [12, 12], 100
        radar.refresh(self.match)
        key = ("contact", id(enemy))
        self.assertEqual(self.model.evidence[key].round, 0)
        self.match.matchRound = self.team.currentObservationRound = 1
        self.model.advance(1)
        self.team.radarContacts.clear()
        radar.refresh(self.match)
        self.assertEqual(self.model.evidence[key].round, 1)

    def test_incremental_scores_match_cold_rebuild_after_observations(self):
        self.model.record("contact", (12, 12), 0, 100, signature=100)
        self.model.scores(self.match, self.team)
        spread = self.model._spreads["contact"]
        for turn in range(1, 5):
            self.match.matchRound = turn
            self.model.advance(turn)
            self.model.see([self.match.map[12][12]], [], turn)
            incremental = self.model.scores(self.match, self.team)
            self.assertIs(self.model._spreads["contact"], spread)
            cold = PresenceMap()
            cold.evidence = dict(self.model.evidence)
            cold.cleared = dict(self.model.cleared)
            expected = cold.scores(self.match, self.team)
            self.assertEqual(incremental.keys(), expected.keys())
            for region in expected:
                self.assertAlmostEqual(incremental[region], expected[region])

    def test_observations_do_not_rewalk_the_contact_area(self):
        self.model.record("contact", (12, 12), 0, 100)
        self.match.matchRound = 3
        self.model.scores(self.match, self.team)
        spread = self.model._spreads["contact"]
        reached = set(spread.reached)
        self.model.see([self.match.map[12][12]], [], 3)
        self.model.scores(self.match, self.team)
        self.assertIs(self.model._spreads["contact"], spread)
        self.assertEqual(spread.reached, reached)

    def test_lazy_search_retains_destination_without_building_heat_each_round(self):
        self.model.record("contact", (30, 30), 0, 100)
        self.squad.squadLead.pos = [5, 5]
        target = self.model.search_target(self.match, self.squad)
        self.match.matchRound = 1
        self.model.advance(1)
        with patch.object(self.model, "scores", side_effect=AssertionError("unneeded heat rebuild")):
            self.assertEqual(self.model.search_target(self.match, self.squad), target)
        self.model.see([self.match.map[target[1]][target[0]]], [], 1)
        self.assertNotEqual(self.model.search_target(self.match, self.squad), target)

    def test_newly_observed_barrier_invalidates_affected_spread(self):
        self.model.record("contact", (12, 12), 0, 100)
        self.match.matchRound = 3
        self.model.scores(self.match, self.team)
        previous = self.model._spreads["contact"]
        for y in range(1, 39):
            self.match.map[y][15].terrain = self.match.blank
        self.model.see([self.match.map[y][15] for y in range(1, 39)], [], 3)
        self.model.scores(self.match, self.team)
        self.assertIsNot(self.model._spreads["contact"], previous)
        self.assertTrue(all(x < 15 for x, _ in self.model._spreads["contact"].reached))


if __name__ == "__main__":
    unittest.main()
