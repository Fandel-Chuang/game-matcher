#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AggregatedTeam类单元测试
测试队伍聚合功能的核心逻辑
"""

import unittest
import sys
import os

# 添加src目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'src'))

from game_matcher import Player, Team, AggregatedTeam


class TestAggregatedTeam(unittest.TestCase):
    """AggregatedTeam类单元测试"""

    def setUp(self):
        """测试前准备"""
        # 创建测试数据
        main_players = [Player("MainPlayer1", 25), Player("MainPlayer2", 27)]
        self.main_team = Team(main_players, "MainTeam")
        self.aggregated_team = AggregatedTeam(self.main_team)

        # 创建用于融合的队伍
        merge_players = [Player("MergePlayer1", 23)]
        self.merge_team = Team(merge_players, "MergeTeam")

    def test_aggregated_team_creation(self):
        """测试聚合队伍创建"""
        self.assertEqual(self.aggregated_team.main_team, self.main_team)
        self.assertEqual(self.aggregated_team.total_size, 2)
        self.assertEqual(len(self.aggregated_team.merged_teams), 0)

    def test_basic_properties(self):
        """测试基本属性"""
        self.assertEqual(self.aggregated_team.main_team.team_name, "MainTeam")
        self.assertEqual(self.aggregated_team.total_size, 2)
        self.assertIsInstance(self.aggregated_team.all_players, list)

    def test_merge_team_success(self):
        """测试成功融合队伍"""
        original_size = self.aggregated_team.total_size
        original_avg = self.aggregated_team.avg_rank

        success = self.aggregated_team.merge_team(self.merge_team)

        self.assertTrue(success)
        self.assertEqual(self.aggregated_team.total_size, original_size + 1)
        self.assertEqual(len(self.aggregated_team.merged_teams), 1)
        self.assertIn(self.merge_team, self.aggregated_team.merged_teams)

        # 平均段位应该重新计算
        self.assertNotEqual(self.aggregated_team.avg_rank, original_avg)

    def test_multiple_merges(self):
        """测试多次融合"""
        # 第一次融合
        success1 = self.aggregated_team.merge_team(self.merge_team)
        self.assertTrue(success1)
        self.assertEqual(self.aggregated_team.total_size, 3)

        # 创建第二个融合队伍
        merge_players2 = [Player("MergePlayer2", 28)]
        merge_team2 = Team(merge_players2, "MergeTeam2")

        # 第二次融合
        success2 = self.aggregated_team.merge_team(merge_team2)
        self.assertTrue(success2)
        self.assertEqual(self.aggregated_team.total_size, 4)
        self.assertEqual(len(self.aggregated_team.merged_teams), 2)

    def test_get_all_players(self):
        """测试获取所有玩家"""
        # 融合一个队伍
        self.aggregated_team.merge_team(self.merge_team)

        all_players = self.aggregated_team.all_players
        self.assertEqual(len(all_players), 3)  # 主队伍2人 + 融合队伍1人

        # 检查是否包含所有玩家
        player_ids = [p.player_id for p in all_players]
        self.assertIn("MainPlayer1", player_ids)
        self.assertIn("MainPlayer2", player_ids)
        self.assertIn("MergePlayer1", player_ids)

    def test_str_representation(self):
        """测试字符串表示"""
        # 融合前
        str_before = str(self.aggregated_team)
        self.assertIn("MainTeam", str_before)

        # 融合后
        self.aggregated_team.merge_team(self.merge_team)
        str_after = str(self.aggregated_team)
        self.assertIn("MainTeam", str_after)
        self.assertIn("3", str_after)  # 总人数应该是3


if __name__ == '__main__':
    unittest.main()