#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Player类单元测试
测试Player类的基本功能和边界情况
"""

import unittest
import sys
import os

# 添加src目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'src'))

from game_matcher import Player


class TestPlayer(unittest.TestCase):
    """Player类单元测试"""

    def setUp(self):
        """测试前准备"""
        self.player = Player("TestPlayer", 25)

    def test_player_creation(self):
        """测试玩家创建"""
        self.assertEqual(self.player.player_id, "TestPlayer")
        self.assertEqual(self.player.rank, 25)

    def test_player_str_representation(self):
        """测试玩家字符串表示"""
        expected = "Player(TestPlayer, Rank:25)"
        self.assertEqual(str(self.player), expected)

    def test_player_rank_boundaries(self):
        """测试段位边界值"""
        # 测试最低段位
        low_player = Player("LowPlayer", 1)
        self.assertEqual(low_player.rank, 1)

        # 测试高段位
        high_player = Player("HighPlayer", 50)
        self.assertEqual(high_player.rank, 50)

    def test_player_equality(self):
        """测试玩家相等性"""
        player1 = Player("SameName", 20)
        player2 = Player("SameName", 20)
        player3 = Player("DifferentName", 20)

        # 根据源代码的实现，相同player_id的玩家是相等的
        self.assertEqual(player1, player2)
        self.assertEqual(player1.player_id, player2.player_id)
        self.assertEqual(player1.rank, player2.rank)
        self.assertNotEqual(player1.player_id, player3.player_id)


if __name__ == '__main__':
    unittest.main()