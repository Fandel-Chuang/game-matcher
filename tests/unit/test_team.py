#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Team类单元测试
测试Team类的基本功能和队伍操作
"""

import unittest
import sys
import os

# 添加src目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'src'))

from game_matcher import Player, Team


class TestTeam(unittest.TestCase):
    """Team类单元测试"""

    def setUp(self):
        """测试前准备"""
        self.players = [
            Player("Player1", 20),
            Player("Player2", 25),
            Player("Player3", 30)
        ]
        self.team = Team(self.players, "TestTeam")

    def test_team_creation(self):
        """测试队伍创建"""
        self.assertEqual(self.team.team_name, "TestTeam")
        self.assertEqual(len(self.team.players), 3)
        self.assertEqual(self.team.size, 3)

    def test_team_average_rank(self):
        """测试队伍平均段位计算"""
        expected_avg = (20 + 25 + 30) / 3
        self.assertAlmostEqual(self.team.avg_rank, expected_avg, places=2)

    def test_empty_team(self):
        """测试空队伍"""
        empty_team = Team([], "EmptyTeam")
        self.assertEqual(empty_team.size, 0)
        self.assertEqual(empty_team.avg_rank, 0)

    def test_single_player_team(self):
        """测试单人队伍"""
        single_player = [Player("Solo", 35)]
        solo_team = Team(single_player, "SoloTeam")
        self.assertEqual(solo_team.size, 1)
        self.assertEqual(solo_team.avg_rank, 35)

    def test_team_str_representation(self):
        """测试队伍字符串表示"""
        expected = "Team(Name:TestTeam, Size:3, AvgRank:25.0)"
        self.assertEqual(str(self.team), expected)

    def test_team_detailed_info(self):
        """测试队伍详细信息"""
        detailed = self.team.get_detailed_info()
        self.assertIn("TestTeam", detailed)
        self.assertIn("Player1(R20)", detailed)
        self.assertIn("Player2(R25)", detailed)
        self.assertIn("Player3(R30)", detailed)


if __name__ == '__main__':
    unittest.main()