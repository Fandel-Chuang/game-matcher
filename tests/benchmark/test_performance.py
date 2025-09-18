#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
游戏匹配系统性能基准测试
测试系统在不同负载下的性能表现
"""

import unittest
import time
import sys
import os
from concurrent.futures import ThreadPoolExecutor
import statistics

# 添加src目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'src'))

from game_matcher import *


class PerformanceBenchmark(unittest.TestCase):
    """性能基准测试"""

    def setUp(self):
        """测试前准备"""
        self.results = {}

    def tearDown(self):
        """测试后清理，输出性能报告"""
        if self.results:
            print(f"\n{'='*60}")
            print(f"性能测试报告 - {self._testMethodName}")
            print(f"{'='*60}")
            for metric, value in self.results.items():
                if isinstance(value, float):
                    print(f"{metric}: {value:.4f}")
                else:
                    print(f"{metric}: {value}")
            print(f"{'='*60}")

    def time_function(self, func, *args, **kwargs):
        """测量函数执行时间"""
        start_time = time.perf_counter()
        result = func(*args, **kwargs)
        end_time = time.perf_counter()
        return result, end_time - start_time

    def test_team_creation_performance(self):
        """队伍创建性能测试"""
        # 测试大量队伍创建的性能
        team_counts = [100, 500, 1000, 2000]
        creation_times = []

        for count in team_counts:
            teams = []
            start_time = time.perf_counter()

            for i in range(count):
                players = [Player(f"Player{i}_{j}", 20 + (i + j) % 30) for j in range(5)]
                team = Team(f"Team{i}", players)
                teams.append(team)

            end_time = time.perf_counter()
            elapsed = end_time - start_time
            creation_times.append(elapsed)

            # 验证创建成功
            self.assertEqual(len(teams), count)

        # 记录性能指标
        self.results['创建100队伍用时(秒)'] = creation_times[0]
        self.results['创建1000队伍用时(秒)'] = creation_times[2]
        self.results['创建2000队伍用时(秒)'] = creation_times[3]
        self.results['平均每队伍创建时间(毫秒)'] = (creation_times[3] / 2000) * 1000

        # 性能断言
        self.assertLess(creation_times[0], 0.1)  # 100队伍应在0.1秒内完成
        self.assertLess(creation_times[2], 1.0)  # 1000队伍应在1秒内完成

    def test_5v5_matching_performance(self):
        """5v5匹配性能测试"""
        matcher = TeamVsTeamMatcher()

        # 创建大量队伍
        team_count = 1000
        teams = []
        for i in range(team_count):
            players = [Player(f"Player{i}_{j}", 20 + (i % 20)) for j in range(5)]
            team = Team(f"Team{i}", players)
            teams.append(team)

        # 测试添加队伍的性能
        add_start = time.perf_counter()
        for team in teams:
            matcher.add_team(team)
        add_end = time.perf_counter()
        add_time = add_end - add_start

        # 测试匹配执行的性能
        match_times = []
        total_matches = 0

        for round_num in range(10):  # 执行10轮匹配
            start_time = time.perf_counter()
            matches = matcher.try_match()
            end_time = time.perf_counter()

            match_times.append(end_time - start_time)
            total_matches += len(matches)

            # 如果队伍不足，停止测试
            if len(matcher.waiting_teams) < 10:
                break

        # 记录性能指标
        self.results['添加1000队伍用时(秒)'] = add_time
        self.results['平均单轮匹配用时(毫秒)'] = statistics.mean(match_times) * 1000
        self.results['最大单轮匹配用时(毫秒)'] = max(match_times) * 1000
        self.results['总匹配场数'] = total_matches
        self.results['匹配成功率(%)'] = (total_matches * 2 / team_count) * 100

        # 性能断言
        self.assertLess(add_time, 1.0)  # 添加1000队伍应在1秒内完成
        self.assertLess(statistics.mean(match_times), 0.1)  # 平均匹配时间应小于0.1秒

    def test_battle_royale_aggregation_performance(self):
        """大乱斗聚合性能测试"""
        matcher = BattleRoyaleMatcher()

        # 创建不同大小的队伍
        teams = []
        for i in range(200):  # 200个队伍
            team_size = (i % 4) + 1  # 1-4人队伍
            players = [Player(f"Player{i}_{j}", 15 + (i % 30)) for j in range(team_size)]
            team = Team(f"Team{i}", players)
            teams.append(team)

        # 测试添加和聚合的性能
        add_times = []
        for team in teams:
            start_time = time.perf_counter()
            matcher.add_team(team)
            end_time = time.perf_counter()
            add_times.append(end_time - start_time)

        # 测试匹配性能
        match_start = time.perf_counter()
        matches = matcher.try_match()
        match_end = time.perf_counter()
        match_time = match_end - match_start

        # 分析聚合效果
        if matches:
            match = matches[0]
            aggregated_teams = match.aggregated_teams
            total_players = match.total_players
            avg_agg_size = total_players / len(aggregated_teams) if aggregated_teams else 0
        else:
            aggregated_teams = []
            total_players = 0
            avg_agg_size = 0

        # 记录性能指标
        self.results['平均队伍添加时间(微秒)'] = statistics.mean(add_times) * 1000000
        self.results['聚合匹配用时(毫秒)'] = match_time * 1000
        self.results['聚合队伍数量'] = len(aggregated_teams)
        self.results['总参战玩家数'] = total_players
        self.results['平均聚合队伍大小'] = avg_agg_size

        # 性能断言
        self.assertLess(statistics.mean(add_times), 0.001)  # 平均添加时间小于1毫秒
        self.assertLess(match_time, 0.5)  # 聚合匹配时间小于0.5秒

    def test_concurrent_operations_performance(self):
        """并发操作性能测试"""
        matcher = TeamVsTeamMatcher()

        def add_teams_batch(batch_id, team_count):
            """添加一批队伍"""
            teams = []
            for i in range(team_count):
                players = [Player(f"B{batch_id}_P{i}_{j}", 20 + (i % 20)) for j in range(5)]
                team = Team(f"B{batch_id}_Team{i}", players)
                teams.append(team)

            start_time = time.perf_counter()
            for team in teams:
                matcher.add_team(team)
            end_time = time.perf_counter()

            return end_time - start_time, len(teams)

        # 并发添加队伍测试
        batch_size = 50
        num_batches = 8

        with ThreadPoolExecutor(max_workers=4) as executor:
            concurrent_start = time.perf_counter()
            futures = [
                executor.submit(add_teams_batch, i, batch_size)
                for i in range(num_batches)
            ]

            results = [future.result() for future in futures]
            concurrent_end = time.perf_counter()

        # 分析并发性能
        total_concurrent_time = concurrent_end - concurrent_start
        total_teams_added = sum(result[1] for result in results)
        individual_times = [result[0] for result in results]

        # 测试匹配性能
        match_start = time.perf_counter()
        matches = matcher.try_match()
        match_end = time.perf_counter()

        # 记录性能指标
        self.results['并发添加总用时(秒)'] = total_concurrent_time
        self.results['并发添加队伍总数'] = total_teams_added
        self.results['平均批次处理时间(毫秒)'] = statistics.mean(individual_times) * 1000
        self.results['并发匹配用时(毫秒)'] = (match_end - match_start) * 1000
        self.results['并发匹配成功数'] = len(matches)

        # 性能断言
        self.assertLess(total_concurrent_time, 2.0)  # 并发操作应在2秒内完成
        self.assertGreater(len(matches), 0)  # 应该有成功的匹配

    def test_memory_usage_benchmark(self):
        """内存使用基准测试"""
        import psutil
        import os

        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss / 1024 / 1024  # MB

        # 创建大量对象
        teams = []
        players_total = 0

        for i in range(1000):  # 1000个队伍
            players = [Player(f"Player{i}_{j}", 20 + (i % 30)) for j in range(5)]
            team = Team(f"Team{i}", players)
            teams.append(team)
            players_total += 5

        # 创建聚合队伍
        agg_teams = []
        for i in range(0, len(teams), 10):  # 每10个队伍创建一个聚合
            if i < len(teams):
                agg_team = AggregatedTeam(teams[i])
                # 尝试聚合其他队伍
                for j in range(i+1, min(i+3, len(teams))):
                    agg_team.merge_team(teams[j], max_size=6, max_rank_diff=10.0)
                agg_teams.append(agg_team)

        final_memory = process.memory_info().rss / 1024 / 1024  # MB
        memory_used = final_memory - initial_memory

        # 记录内存使用指标
        self.results['初始内存使用(MB)'] = initial_memory
        self.results['最终内存使用(MB)'] = final_memory
        self.results['新增内存使用(MB)'] = memory_used
        self.results['创建玩家总数'] = players_total
        self.results['创建队伍总数'] = len(teams)
        self.results['创建聚合队伍数'] = len(agg_teams)
        self.results['平均每对象内存(KB)'] = (memory_used * 1024) / (players_total + len(teams) + len(agg_teams))

        # 内存使用断言
        self.assertLess(memory_used, 100)  # 新增内存使用应小于100MB
        self.assertLess((memory_used * 1024) / players_total, 10)  # 每个玩家平均内存小于10KB


if __name__ == '__main__':
    # 运行性能测试
    unittest.main(verbosity=2)