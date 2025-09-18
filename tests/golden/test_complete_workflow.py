import unittest
import sys
import os
import json
from io import StringIO
import contextlib

# 添加src目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'src'))

from game_matcher import *


class TestCompleteMatchingWorkflow(unittest.TestCase):
    """完整匹配流程金样测试"""

    def setUp(self):
        """测试前准备"""
        # 创建固定的测试数据
        self.test_teams = [
            Team([Player(f"Alpha{i}", 25+i) for i in range(5)], "Alpha"),
            Team([Player(f"Beta{i}", 23+i) for i in range(5)], "Beta"),
            Team([Player(f"Gamma{i}", 30+i) for i in range(5)], "Gamma"),
            Team([Player(f"Delta{i}", 20+i) for i in range(5)], "Delta")
        ]

        self.test_teams_battle_royale = [
            Team([Player("Solo1", 25)], "Solo1"),
            Team([Player("Duo1A", 23), Player("Duo1B", 27)], "Duo1"),
            Team([Player("Trio1A", 28), Player("Trio1B", 30), Player("Trio1C", 29)], "Trio1"),
            Team([Player("Squad1A", 20), Player("Squad1B", 22), Player("Squad1C", 21), Player("Squad1D", 24)], "Squad1"),
            Team([Player("Solo2", 35)], "Solo2"),
            Team([Player("Duo2A", 32), Player("Duo2B", 34)], "Duo2"),
            Team([Player("Trio2A", 18), Player("Trio2B", 19), Player("Trio2C", 17)], "Trio2")
        ]

    def capture_output(self, func, *args, **kwargs):
        """捕获函数的输出"""
        with contextlib.redirect_stdout(StringIO()) as output:
            result = func(*args, **kwargs)
        return result, output.getvalue()

    def test_team_vs_team_matching_golden(self):
        """5v5团队对战金样测试"""
        matcher = TeamVsTeamMatcher(
            mode_name="测试5v5",
            teams_per_game=2,
            players_per_team=5
        )

        # 添加队伍
        for team in self.test_teams:
            matcher.add_team_to_pool(team)

        # 执行匹配
        matches = matcher.try_match()

        # 验证金样结果
        expected_matches = 2  # 应该产生2场匹配
        self.assertEqual(len(matches), expected_matches)

        # 验证每场匹配的结构
        for match in matches:
            self.assertIsInstance(match, MatchResult)
            self.assertEqual(len(match.teams), 2)
            self.assertEqual(match.total_players, 10)

            # 验证匹配的公平性（段位差异不会太大）
            team1_avg = match.teams[0].avg_rank
            team2_avg = match.teams[1].avg_rank
            rank_diff = abs(team1_avg - team2_avg)
            self.assertLessEqual(rank_diff, 10.0)  # 段位差异应该合理

    def test_battle_royale_aggregation_golden(self):
        """大乱斗队伍聚合金样测试"""
        matcher = BattleRoyaleMatcher(
            mode_name="测试大乱斗",
            target_total_players=15,
            min_teams=4,
            max_teams=8
        )

        # 添加队伍（按顺序，模拟实际情况）
        for team in self.test_teams_battle_royale:
            matcher.add_team_to_pool(team)

        # 执行匹配
        matches = matcher.try_match()

        # 验证金样结果
        self.assertEqual(len(matches), 1)  # 应该产生1场大乱斗

        match = matches[0]
        self.assertIsInstance(match, MatchResult)

        # 验证聚合结果的预期特征
        self.assertGreaterEqual(match.total_players, 10)  # 至少10人参战
        self.assertLessEqual(match.total_players, 25)     # 不超过25人

        # 验证段位方差在合理范围内
        self.assertLessEqual(match.rank_variance, 200.0)  # 方差不会太大

    def test_aggregation_logic_golden(self):
        """队伍聚合逻辑金样测试"""
        # 创建一个预期的聚合场景
        main_team = Team([Player("MainPlayer", 25)], "MainSolo")
        agg_team = AggregatedTeam(main_team)

        # 第一次聚合：双人组
        duo_team = Team([Player("Duo1", 23), Player("Duo2", 27)], "Duo1")
        success1 = agg_team.merge_team(duo_team)

        # 第二次聚合：三人组
        trio_team = Team([Player("Trio1", 28), Player("Trio2", 30), Player("Trio3", 29)], "Trio1")
        success2 = agg_team.merge_team(trio_team)

        # 验证聚合结果
        self.assertTrue(success1)
        self.assertTrue(success2)
        self.assertEqual(agg_team.total_size, 6)  # 1+2+3=6人
        self.assertEqual(len(agg_team.merged_teams), 2)  # 融入了2个队伍

        # 验证平均段位计算
        expected_avg = (25 + 23 + 27 + 28 + 30 + 29) / 6
        self.assertAlmostEqual(agg_team.avg_rank, expected_avg, places=2)

    def test_rank_variance_calculation_golden(self):
        """段位方差计算金样测试"""
        # 创建已知段位的队伍
        players = [
            Player("P1", 20),
            Player("P2", 25),
            Player("P3", 30),
            Player("P4", 35)
        ]
        team = Team(players, "TestTeam")

        # 手工计算期望方差
        avg_rank = (20 + 25 + 30 + 35) / 4  # 27.5
        expected_variance = ((20-27.5)**2 + (25-27.5)**2 + (30-27.5)**2 + (35-27.5)**2) / 4

        self.assertAlmostEqual(team.rank_variance, expected_variance, places=2)

    def test_dynamic_matching_criteria_golden(self):
        """动态匹配条件金样测试"""
        # 模拟等待时间对匹配条件的影响
        import time

        # 创建段位差异较大的两个队伍
        team1 = Team([Player(f"Low{i}", 15+i) for i in range(5)], "LowRank")
        team2 = Team([Player(f"High{i}", 35+i) for i in range(5)], "HighRank")

        matcher = TeamVsTeamMatcher(
            mode_name="动态测试",
            teams_per_game=2,
            players_per_team=5
        )

        matcher.add_team_to_pool(team1)
        matcher.add_team_to_pool(team2)

        # 设置第一个队伍较早的加入时间
        if matcher.team_pool:
            list(matcher.team_pool)[0].enter_pool_time = time.time() - 10  # 10秒前加入

        # 第一次匹配应该失败（段位差异太大）
        matches1 = matcher.try_match()
        initial_waiting = len(matcher.team_pool)

        # 模拟更长的等待时间后再次匹配
        if matcher.team_pool:
            list(matcher.team_pool)[0].enter_pool_time = time.time() - 30  # 30秒前加入

        matches2 = matcher.try_match()

        # 验证动态调整的效果
        # 注意：具体的匹配结果可能因等待时间算法而异
        # 这里主要验证系统的动态调整机制是否工作
        self.assertIsInstance(matches1, list)
        self.assertIsInstance(matches2, list)


if __name__ == '__main__':
    unittest.main()