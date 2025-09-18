#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
游戏匹配系统 - 支持团队对战模式和大乱斗模式
两种模式都是先组队，然后队伍进入匹配状态
Author: Game Matcher System
"""

import time
import random
import math
from collections import deque
from typing import List, Dict, Optional, Any, Union
import threading
import logging
from abc import ABC, abstractmethod

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class Player:
    """玩家类"""

    def __init__(self, player_id: str, rank: int = None):
        self.player_id = player_id
        self.rank = rank if rank is not None else random.randint(1, 50)
        self.create_time = time.time()
        self.enter_pool_time = time.time()

    def __repr__(self):
        return f"Player({self.player_id}, Rank:{self.rank})"

    def __eq__(self, other):
        return isinstance(other, Player) and self.player_id == other.player_id

    def __hash__(self):
        return hash(self.player_id)

    def get_wait_time(self) -> float:
        """获取等待时间"""
        return time.time() - self.enter_pool_time


class Team:
    """队伍类 - 两种模式共用"""

    def __init__(self, players: List[Player], team_name: str = None):
        self.players = players
        self.size = len(players)
        self.create_time = time.time()
        self.enter_pool_time = self.create_time
        self.avg_rank = sum(p.rank for p in players) / self.size if self.size > 0 else 0
        # 计算唯一标识
        player_hash = hash(tuple(p.player_id for p in players))
        self.team_name = team_name or f"Team_{player_hash}"
        self.team_id = f"team_{player_hash}"

    def __repr__(self):
        return f"Team(Name:{self.team_name}, Size:{self.size}, AvgRank:{self.avg_rank:.1f})"

    def get_wait_time(self) -> float:
        """获取等待时间"""
        return time.time() - self.enter_pool_time

    def get_detailed_info(self) -> str:
        """获取详细信息"""
        player_list = ", ".join([f"{p.player_id}(R{p.rank})" for p in self.players])
        return f"{self.team_name}[{player_list}]"


class MatchResult:
    """匹配结果类"""

    def __init__(self, teams: List[Team], match_type: str):
        self.teams = teams
        self.match_type = match_type  # "team_vs_team" or "battle_royale"
        self.match_time = time.time()
        self.total_players = sum(team.size for team in teams)
        self.avg_team_rank = sum(team.avg_rank for team in teams) / len(teams) if teams else 0
        self.rank_variance = self._calculate_rank_variance()

        # 大乱斗模式特殊处理：所有玩家都是独立个体
        if self.match_type == "battle_royale":
            self.individual_players = self._extract_individual_players()
            self.avg_player_rank = sum(p.rank for p in self.individual_players) / len(self.individual_players) if self.individual_players else 0
        else:
            self.individual_players = []
            self.avg_player_rank = self.avg_team_rank

    def _extract_individual_players(self) -> List[Player]:
        """提取所有独立玩家（大乱斗模式用）"""
        all_players = []
        for team in self.teams:
            all_players.extend(team.players)
        return all_players

    def _calculate_rank_variance(self) -> float:
        """计算所有玩家的段位方差"""
        all_players = []
        for team in self.teams:
            all_players.extend(team.players)

        if len(all_players) <= 1:
            return 0.0

        ranks = [p.rank for p in all_players]
        mean_rank = sum(ranks) / len(ranks)
        variance = sum((rank - mean_rank) ** 2 for rank in ranks) / len(ranks)
        return variance

    def get_battle_royale_info(self) -> str:
        """获取大乱斗模式的详细信息"""
        if self.match_type != "battle_royale":
            return "非大乱斗模式"

        player_info = [f"{p.player_id}(R{p.rank})" for p in self.individual_players]
        return f"独立参战玩家: {', '.join(player_info)}"

    def __repr__(self):
        if self.match_type == "battle_royale":
            return f"BattleRoyaleMatch(Players:{self.total_players}, AvgRank:{self.avg_player_rank:.1f}, Variance:{self.rank_variance:.2f})"
        else:
            return f"TeamVsTeamMatch(Teams:{len(self.teams)}, Players:{self.total_players}, AvgRank:{self.avg_team_rank:.1f}, Variance:{self.rank_variance:.2f})"


class BaseMatcher(ABC):
    """匹配器基类"""

    def __init__(self, mode_name: str, game_config: Dict[str, Any],
                 match_timeout_seconds: int = 30,
                 initial_rank_range: float = 10,
                 range_expansion_per_second: float = 1,
                 max_rank_range: float = 50):
        self.mode_name = mode_name
        self.game_config = game_config  # 游戏配置信息
        self.match_timeout_seconds = match_timeout_seconds
        self.initial_rank_range = initial_rank_range
        self.range_expansion_per_second = range_expansion_per_second
        self.max_rank_range = max_rank_range

        # 统计信息
        self.stats = {
            'total_matches': 0,
            'successful_matches': 0,
            'timeout_count': 0,
            'avg_wait_time': 0.0
        }

        # 线程锁
        self._lock = threading.Lock()

        logger.info(f"【{self.mode_name}】匹配器初始化完成。"
                   f"游戏配置: {game_config}")

    @abstractmethod
    def add_team_to_pool(self, team: Team) -> bool:
        """添加队伍到匹配池"""
        pass

    @abstractmethod
    def try_match(self) -> List[MatchResult]:
        """尝试匹配"""
        pass

    @abstractmethod
    def get_statistics(self) -> Dict[str, Any]:
        """获取统计信息"""
        pass

    def calculate_dynamic_range(self, wait_time: float) -> float:
        """计算动态匹配范围"""
        return min(
            self.initial_rank_range + (self.range_expansion_per_second * wait_time),
            self.max_rank_range
        )


class TeamVsTeamMatcher(BaseMatcher):
    """团队对战模式匹配器 - 队伍vs队伍"""

    def __init__(self, mode_name: str,
                 teams_per_game: int = 2,      # 每局游戏的队伍数
                 players_per_team: int = 5,    # 每队人数
                 allow_team_size_variation: bool = False,  # 是否允许队伍人数变化
                 **kwargs):

        game_config = {
            'teams_per_game': teams_per_game,
            'players_per_team': players_per_team,
            'allow_variation': allow_team_size_variation,
            'total_players': teams_per_game * players_per_team
        }

        super().__init__(mode_name, game_config, **kwargs)

        self.teams_per_game = teams_per_game
        self.players_per_team = players_per_team
        self.allow_team_size_variation = allow_team_size_variation

        # 队伍匹配池
        self.team_pool: deque = deque()

    def add_team_to_pool(self, team: Team) -> bool:
        """将队伍添加到匹配池"""
        with self._lock:
            # 检查队伍人数
            if not self.allow_team_size_variation and team.size != self.players_per_team:
                logger.error(f"【{self.mode_name}】队伍 {team.team_name} 人数不符合要求"
                            f"(需要{self.players_per_team}人，实际{team.size}人)")
                return False

            team.enter_pool_time = time.time()
            self.team_pool.append(team)

            logger.info(f"【{self.mode_name}】队伍 {team.get_detailed_info()} 加入匹配池。"
                       f"当前等待队伍数: {len(self.team_pool)}")
            return True


    def try_match(self) -> List[MatchResult]:
        """尝试进行队伍对战匹配"""
        with self._lock:
            logger.info(f"\n【{self.mode_name}】开始团队对战匹配...")

            # 处理超时队伍
            self._handle_timeouts()

            matched_results = []

            # 检查是否有足够的队伍
            if len(self.team_pool) < self.teams_per_game:
                logger.info(f"【{self.mode_name}】等待队伍数不足 "
                           f"({len(self.team_pool)}/{self.teams_per_game})")
                return matched_results

            # 尝试匹配队伍
            while len(self.team_pool) >= self.teams_per_game:
                # 选择基准队伍（等待最久的）
                base_team = self.team_pool.popleft()

                # 计算动态匹配范围
                wait_time = base_team.get_wait_time()
                current_allowed_range = self.calculate_dynamic_range(wait_time)

                # 寻找匹配的队伍
                matched_teams = self._find_matching_teams(base_team, current_allowed_range)

                if matched_teams:
                    # 包含基准队伍
                    all_matched_teams = [base_team] + matched_teams

                    result = MatchResult(all_matched_teams, "team_vs_team")
                    matched_results.append(result)

                    team_names = ", ".join([team.team_name for team in all_matched_teams])
                    logger.info(f"【{self.mode_name}】匹配成功！"
                              f"对战队伍: {team_names}，"
                              f"平均队伍段位: {result.avg_team_rank:.1f}")

                    self.stats['successful_matches'] += 1
                else:
                    # 没找到合适的对手，放回队列
                    logger.info(f"【{self.mode_name}】暂时无法为队伍 {base_team.team_name} "
                              f"找到合适对手，放回队尾。当前允许段位差: {current_allowed_range:.1f}")
                    self.team_pool.append(base_team)
                    break  # 避免无限循环

            self.stats['total_matches'] += 1
            logger.info(f"【{self.mode_name}】本轮匹配结束，成功匹配 {len(matched_results)} 场对战")

            return matched_results

    def _find_matching_teams(self, base_team: Team, allowed_range: float) -> List[Team]:
        """寻找与基准队伍匹配的其他队伍"""
        matched_teams = []
        remaining_teams = []

        needed_teams = self.teams_per_game - 1  # 除去基准队伍

        # 遍历队伍池寻找合适的对手
        while self.team_pool and len(matched_teams) < needed_teams:
            team = self.team_pool.popleft()

            # 检查段位差距
            rank_diff = abs(base_team.avg_rank - team.avg_rank)
            if rank_diff <= allowed_range:
                # 检查队伍大小（如果允许变化）
                if (self.allow_team_size_variation or
                    team.size == self.players_per_team):
                    matched_teams.append(team)
                else:
                    remaining_teams.append(team)
            else:
                remaining_teams.append(team)

        # 将未匹配的队伍放回队列
        for team in remaining_teams:
            self.team_pool.appendleft(team)

        # 如果没找到足够的队伍，将已选中的队伍也放回
        if len(matched_teams) < needed_teams:
            for team in matched_teams:
                self.team_pool.appendleft(team)
            return []

        return matched_teams

    def _handle_timeouts(self):
        """处理超时队伍"""
        current_time = time.time()
        timeout_teams = []
        remaining_teams = deque()

        while self.team_pool:
            team = self.team_pool.popleft()
            if (current_time - team.enter_pool_time) > self.match_timeout_seconds:
                timeout_teams.append(team)
            else:
                remaining_teams.append(team)

        self.team_pool = remaining_teams

        if timeout_teams:
            self.stats['timeout_count'] += len(timeout_teams)
            logger.warning(f"【{self.mode_name}】移除 {len(timeout_teams)} 个超时队伍")
            for team in timeout_teams:
                logger.warning(f"   超时队伍: {team.team_name} (等待{team.get_wait_time():.1f}s)")

    def get_statistics(self) -> Dict[str, Any]:
        """获取统计信息"""
        with self._lock:
            current_stats = self.stats.copy()
            current_stats['current_waiting_teams'] = len(self.team_pool)

            if current_stats['total_matches'] > 0:
                current_stats['success_rate'] = (
                    current_stats['successful_matches'] / current_stats['total_matches'] * 100
                )
            else:
                current_stats['success_rate'] = 0.0

            return current_stats


class AggregatedTeam:
    """聚合队伍类 - 用于大乱斗模式的队伍聚合"""

    def __init__(self, main_team: Team):
        self.main_team = main_team  # 主队伍（保留原有身份）
        self.merged_teams = []      # 融入的其他队伍
        self.all_players = list(main_team.players)  # 所有玩家
        self.create_time = main_team.create_time
        self.enter_pool_time = main_team.enter_pool_time
        self.total_size = main_team.size
        self.avg_rank = main_team.avg_rank
        self.aggregated_id = f"agg_{main_team.team_id}"

    def merge_team(self, team: Team) -> bool:
        """将其他队伍融入到聚合队伍中"""
        self.merged_teams.append(team)
        self.all_players.extend(team.players)

        # 重新计算统计信息
        old_total = self.total_size
        self.total_size += team.size

        # 加权平均计算新的平均段位
        self.avg_rank = (self.avg_rank * old_total + team.avg_rank * team.size) / self.total_size

        logger.info(f"队伍 {team.team_name} 融入到主队伍 {self.main_team.team_name}，"
                   f"聚合队伍现有 {self.total_size} 人，平均段位 {self.avg_rank:.1f}")
        return True

    def get_wait_time(self) -> float:
        """获取等待时间（基于主队伍）"""
        return self.main_team.get_wait_time()

    def get_detailed_info(self) -> str:
        """获取聚合队伍详细信息"""
        main_info = self.main_team.get_detailed_info()
        if not self.merged_teams:
            return f"[主队伍] {main_info}"

        merged_info = []
        for team in self.merged_teams:
            merged_info.append(f"[融入] {team.get_detailed_info()}")

        return f"[主队伍] {main_info} + {'; '.join(merged_info)}"

    def __repr__(self):
        return f"AggregatedTeam(Main:{self.main_team.team_name}, Total:{self.total_size}, AvgRank:{self.avg_rank:.1f})"


class BattleRoyaleMatcher(BaseMatcher):
    """大乱斗模式匹配器 - 支持队伍聚合功能"""

    def __init__(self, mode_name: str,
                 target_total_players: int = 20,  # 目标总人数
                 min_teams: int = 4,              # 最少队伍数
                 max_teams: int = 10,             # 最多队伍数
                 max_rank_variance: float = 100.0, # 最大段位方差
                 enable_team_aggregation: bool = True,  # 是否启用队伍聚合
                 max_aggregated_size: int = 8,    # 聚合队伍最大人数
                 **kwargs):

        game_config = {
            'target_total_players': target_total_players,
            'min_teams': min_teams,
            'max_teams': max_teams,
            'max_rank_variance': max_rank_variance,
            'enable_team_aggregation': enable_team_aggregation,
            'max_aggregated_size': max_aggregated_size
        }

        super().__init__(mode_name, game_config, **kwargs)

        self.target_total_players = target_total_players
        self.min_teams = min_teams
        self.max_teams = max_teams
        self.max_rank_variance = max_rank_variance
        self.enable_team_aggregation = enable_team_aggregation
        self.max_aggregated_size = max_aggregated_size

        # 队伍匹配池和聚合池
        self.team_pool: deque = deque()
        self.aggregated_pool: deque = deque()

    def add_team_to_pool(self, team: Team) -> bool:
        """将队伍添加到大乱斗匹配池"""
        with self._lock:
            team.enter_pool_time = time.time()

            if self.enable_team_aggregation:
                # 尝试队伍聚合
                aggregated = self._try_aggregate_team(team)
                if not aggregated:
                    # 创建新的聚合队伍
                    agg_team = AggregatedTeam(team)
                    self.aggregated_pool.append(agg_team)
                    logger.info(f"【{self.mode_name}】创建新聚合队伍: {agg_team}")
            else:
                # 不使用聚合功能，直接添加到队伍池
                self.team_pool.append(team)

            total_pools = len(self.team_pool) + len(self.aggregated_pool)
            logger.info(f"【{self.mode_name}】队伍 {team.get_detailed_info()} 加入匹配池。"
                       f"当前等待队伍数: {total_pools}")
            return True

    def _try_aggregate_team(self, new_team: Team) -> bool:
        """尝试将新队伍聚合到现有的聚合队伍中"""
        for agg_team in self.aggregated_pool:
            # 检查是否可以聚合
            if self._can_aggregate(agg_team, new_team):
                agg_team.merge_team(new_team)
                return True
        return False

    def _can_aggregate(self, agg_team: AggregatedTeam, new_team: Team) -> bool:
        """检查是否可以将新队伍聚合到现有聚合队伍"""
        # 1. 检查聚合后人数不超过限制
        if agg_team.total_size + new_team.size > self.max_aggregated_size:
            return False

        # 2. 检查段位差距
        rank_diff = abs(agg_team.avg_rank - new_team.avg_rank)
        max_wait_time = max(agg_team.get_wait_time(), new_team.get_wait_time())
        allowed_range = self.calculate_dynamic_range(max_wait_time)

        if rank_diff > allowed_range:
            return False

        # 3. 检查聚合后的方差是否合理
        temp_players = agg_team.all_players + new_team.players
        if len(temp_players) > 1:
            ranks = [p.rank for p in temp_players]
            mean_rank = sum(ranks) / len(ranks)
            variance = sum((rank - mean_rank) ** 2 for rank in ranks) / len(ranks)

            # 动态方差限制
            max_wait = max(agg_team.get_wait_time(), new_team.get_wait_time())
            allowed_variance = self._calculate_dynamic_variance(max_wait)

            if variance > allowed_variance:
                return False

        return True

    def _find_balanced_aggregated_combination(self, aggregated_teams: List[AggregatedTeam],
                                            allowed_variance: float) -> List[AggregatedTeam]:
        """寻找平衡的聚合队伍组合"""
        if len(aggregated_teams) < self.min_teams:
            return []

        # 按聚合队伍平均段位排序
        sorted_agg_teams = sorted(aggregated_teams, key=lambda agg: agg.avg_rank)

        # 尝试找到最佳聚合队伍组合
        best_combination = None
        best_score = float('inf')

        for start_idx in range(len(sorted_agg_teams)):
            current_agg_teams = []
            current_players = 0

            for i in range(start_idx, min(start_idx + self.max_teams, len(sorted_agg_teams))):
                agg_team = sorted_agg_teams[i]
                current_agg_teams.append(agg_team)
                current_players += agg_team.total_size

                # 检查是否满足条件
                if (len(current_agg_teams) >= self.min_teams and
                    current_players >= self.target_total_players * 0.7):

                    # 计算所有聚合队伍中玩家的方差
                    all_players = []
                    for agg in current_agg_teams:
                        all_players.extend(agg.all_players)

                    if len(all_players) > 1:
                        ranks = [p.rank for p in all_players]
                        mean_rank = sum(ranks) / len(ranks)
                        variance = sum((rank - mean_rank) ** 2 for rank in ranks) / len(ranks)

                        if variance <= allowed_variance:
                            # 计算分数：人数偏差 + 方差权重
                            player_diff = abs(current_players - self.target_total_players)
                            score = player_diff + variance * 0.1

                            if score < best_score:
                                best_score = score
                                best_combination = current_agg_teams.copy()

                # 如果人数已经超出太多，停止添加
                if current_players > self.target_total_players * 1.3:
                    break

        return best_combination or []

    def try_match(self) -> List[MatchResult]:
        """尝试进行大乱斗匹配"""
        with self._lock:
            logger.info(f"\n【{self.mode_name}】开始大乱斗匹配...")

            # 处理超时队伍
            self._handle_timeouts()

            matched_results = []

            # 根据聚合模式选择匹配池
            if self.enable_team_aggregation:
                # 使用聚合队伍池
                if len(self.aggregated_pool) < self.min_teams:
                    logger.info(f"【{self.mode_name}】等待聚合队伍数不足 "
                               f"({len(self.aggregated_pool)}/{self.min_teams})")
                    return matched_results

                # 获取所有聚合队伍
                waiting_teams = [agg.main_team for agg in self.aggregated_pool]  # 使用主队伍信息
                aggregated_teams = list(self.aggregated_pool)

                # 计算最长等待时间
                max_wait_time = max(agg.get_wait_time() for agg in aggregated_teams)
                current_allowed_variance = self._calculate_dynamic_variance(max_wait_time)

                # 寻找最佳聚合队伍组合
                selected_agg_teams = self._find_balanced_aggregated_combination(aggregated_teams, current_allowed_variance)

                if selected_agg_teams:
                    # 从聚合池中移除选中的队伍
                    for agg_team in selected_agg_teams:
                        if agg_team in self.aggregated_pool:
                            self.aggregated_pool.remove(agg_team)

                    # 构建最终的队伍列表（包含主队伍和融入队伍）
                    final_teams = []
                    for agg_team in selected_agg_teams:
                        final_teams.append(agg_team.main_team)
                        final_teams.extend(agg_team.merged_teams)

                    result = MatchResult(final_teams, "battle_royale")
                    matched_results.append(result)

                    agg_info = []
                    for agg in selected_agg_teams:
                        agg_info.append(f"{agg.main_team.team_name}(主)+{len(agg.merged_teams)}融入={agg.total_size}人")

                    logger.info(f"【{self.mode_name}】大乱斗匹配成功（聚合模式）！"
                               f"参与聚合队伍: {len(selected_agg_teams)}个，"
                               f"总玩家: {result.total_players}人，"
                               f"平均段位: {result.avg_player_rank:.1f}，"
                               f"段位方差: {result.rank_variance:.2f}")
                    logger.info(f"   聚合队伍详情: {'; '.join(agg_info)}")

                    self.stats['successful_matches'] += 1
                else:
                    logger.info(f"【{self.mode_name}】暂时无法找到平衡的聚合队伍组合，"
                               f"当前允许方差: {current_allowed_variance:.2f}")

            else:
                # 使用普通队伍池
                if len(self.team_pool) < self.min_teams:
                    logger.info(f"【{self.mode_name}】等待队伍数不足 "
                               f"({len(self.team_pool)}/{self.min_teams})")
                    return matched_results

                # 获取所有等待的队伍
                waiting_teams = list(self.team_pool)

                # 计算最长等待时间，用于动态调整
                max_wait_time = max(team.get_wait_time() for team in waiting_teams)
                current_allowed_variance = self._calculate_dynamic_variance(max_wait_time)

                # 寻找最佳队伍组合
                selected_teams = self._find_balanced_team_combination(waiting_teams, current_allowed_variance)

                if selected_teams:
                    # 从匹配池中移除选中的队伍
                    for team in selected_teams:
                        if team in self.team_pool:
                            self.team_pool.remove(team)

                    result = MatchResult(selected_teams, "battle_royale")
                    matched_results.append(result)

                    team_info = ", ".join([f"{team.team_name}({team.size}人)" for team in selected_teams])
                    logger.info(f"【{self.mode_name}】大乱斗匹配成功！"
                               f"参与队伍: {len(selected_teams)}个，"
                               f"总玩家: {result.total_players}人，"
                               f"平均段位: {result.avg_team_rank:.1f}，"
                               f"段位方差: {result.rank_variance:.2f}")
                    logger.info(f"   队伍详情: {team_info}")

                    self.stats['successful_matches'] += 1
                else:
                    logger.info(f"【{self.mode_name}】暂时无法找到平衡的队伍组合，"
                               f"当前允许方差: {current_allowed_variance:.2f}")

            self.stats['total_matches'] += 1
            logger.info(f"【{self.mode_name}】本轮匹配结束")

            return matched_results

    def _calculate_dynamic_variance(self, max_wait_time: float) -> float:
        """计算动态允许的段位方差"""
        # 基础方差 + 时间因子
        base_variance = self.max_rank_variance * 0.3  # 30%作为基础
        time_factor = min(max_wait_time * 15, self.max_rank_variance * 0.7)  # 最多70%
        return base_variance + time_factor

    def _find_balanced_team_combination(self, teams: List[Team],
                                      allowed_variance: float) -> List[Team]:
        """寻找平衡的队伍组合"""
        if len(teams) < self.min_teams:
            return []

        # 按队伍平均段位排序
        sorted_teams = sorted(teams, key=lambda t: t.avg_rank)

        # 尝试不同的组合策略
        strategies = [
            self._strategy_optimal_combination,
            self._strategy_time_priority,
            self._strategy_size_balanced
        ]

        for strategy in strategies:
            selected = strategy(sorted_teams, allowed_variance)
            if selected:
                return selected

        return []

    def _strategy_optimal_combination(self, sorted_teams: List[Team],
                                    allowed_variance: float) -> List[Team]:
        """最优组合策略：寻找最接近目标人数且方差最小的组合"""
        best_teams = None
        best_score = float('inf')  # 分数越小越好

        # 使用动态规划或贪心算法找最佳组合
        for start_idx in range(len(sorted_teams)):
            current_teams = []
            current_players = 0

            for i in range(start_idx, min(start_idx + self.max_teams, len(sorted_teams))):
                team = sorted_teams[i]
                current_teams.append(team)
                current_players += team.size

                # 检查是否满足条件
                if (len(current_teams) >= self.min_teams and
                    current_players >= self.target_total_players * 0.7):  # 至少70%目标人数

                    # 计算方差
                    variance = self._calculate_team_combination_variance(current_teams)

                    if variance <= allowed_variance:
                        # 计算分数：人数偏差 + 方差权重
                        player_diff = abs(current_players - self.target_total_players)
                        score = player_diff + variance * 0.1

                        if score < best_score:
                            best_score = score
                            best_teams = current_teams.copy()

                # 如果人数已经超出太多，停止添加
                if current_players > self.target_total_players * 1.3:
                    break

        return best_teams or []

    def _strategy_time_priority(self, sorted_teams: List[Team],
                              allowed_variance: float) -> List[Team]:
        """时间优先策略：优先选择等待时间长的队伍"""
        # 按等待时间排序
        time_sorted = sorted(sorted_teams, key=lambda t: t.get_wait_time(), reverse=True)

        selected_teams = []
        current_players = 0

        for team in time_sorted:
            if len(selected_teams) >= self.max_teams:
                break

            if current_players + team.size <= self.target_total_players * 1.1:
                selected_teams.append(team)
                current_players += team.size

                if (len(selected_teams) >= self.min_teams and
                    current_players >= self.target_total_players * 0.8):

                    variance = self._calculate_team_combination_variance(selected_teams)
                    if variance <= allowed_variance:
                        return selected_teams

            # 如果人数过多，移除最后添加的队伍
            if current_players > self.target_total_players * 1.2:
                selected_teams.pop()
                current_players -= team.size

        return []

    def _strategy_size_balanced(self, sorted_teams: List[Team],
                              allowed_variance: float) -> List[Team]:
        """大小平衡策略：尽量选择大小适中的队伍"""
        # 优先选择2-4人的队伍
        preferred_teams = [t for t in sorted_teams if 2 <= t.size <= 4]
        if len(preferred_teams) < self.min_teams:
            preferred_teams = sorted_teams  # 如果优选队伍不够，使用所有队伍

        selected_teams = []
        current_players = 0

        for team in preferred_teams:
            if len(selected_teams) >= self.max_teams:
                break

            if current_players + team.size <= self.target_total_players * 1.1:
                selected_teams.append(team)
                current_players += team.size

                if (len(selected_teams) >= self.min_teams and
                    current_players >= self.target_total_players * 0.8):

                    variance = self._calculate_team_combination_variance(selected_teams)
                    if variance <= allowed_variance:
                        return selected_teams

        return []

    def _calculate_team_combination_variance(self, teams: List[Team]) -> float:
        """计算队伍组合的总体段位方差"""
        all_players = []
        for team in teams:
            all_players.extend(team.players)

        if len(all_players) <= 1:
            return 0.0

        ranks = [p.rank for p in all_players]
        mean_rank = sum(ranks) / len(ranks)
        variance = sum((rank - mean_rank) ** 2 for rank in ranks) / len(ranks)
        return variance

    def _handle_timeouts(self):
        """处理超时队伍"""
        current_time = time.time()
        timeout_teams = []
        remaining_teams = deque()

        while self.team_pool:
            team = self.team_pool.popleft()
            if (current_time - team.enter_pool_time) > self.match_timeout_seconds:
                timeout_teams.append(team)
            else:
                remaining_teams.append(team)

        self.team_pool = remaining_teams

        if timeout_teams:
            self.stats['timeout_count'] += len(timeout_teams)
            logger.warning(f"【{self.mode_name}】移除 {len(timeout_teams)} 个超时队伍")
            for team in timeout_teams:
                logger.warning(f"   超时队伍: {team.team_name} (等待{team.get_wait_time():.1f}s)")

    def get_statistics(self) -> Dict[str, Any]:
        """获取统计信息"""
        with self._lock:
            current_stats = self.stats.copy()
            current_stats['current_waiting_teams'] = len(self.team_pool)

            if current_stats['total_matches'] > 0:
                current_stats['success_rate'] = (
                    current_stats['successful_matches'] / current_stats['total_matches'] * 100
                )
            else:
                current_stats['success_rate'] = 0.0

            return current_stats


def demo_team_vs_team_mode():
    """演示团队对战模式"""
    print("=" * 60)
    print("团队对战模式演示 (5v5)")
    print("=" * 60)

    # 创建5v5对战匹配器
    team_matcher = TeamVsTeamMatcher(
        mode_name="5v5团队对战",
        teams_per_game=2,           # 2个队伍对战
        players_per_team=5,         # 每队5人
        match_timeout_seconds=30,
        initial_rank_range=5,
        range_expansion_per_second=0.5
    )

    # 模拟队伍加入
    teams_data = [
        (["Alpha1", "Alpha2", "Alpha3", "Alpha4", "Alpha5"], [25, 27, 26, 28, 24], "Alpha队"),
        (["Beta1", "Beta2", "Beta3", "Beta4", "Beta5"], [23, 25, 24, 26, 22], "Beta队"),
        (["Gamma1", "Gamma2", "Gamma3", "Gamma4", "Gamma5"], [30, 32, 29, 31, 28], "Gamma队"),
        (["Delta1", "Delta2", "Delta3", "Delta4", "Delta5"], [20, 22, 21, 19, 23], "Delta队"),
        (["Echo1", "Echo2", "Echo3", "Echo4", "Echo5"], [35, 37, 36, 34, 38], "Echo队"),
        (["Foxtrot1", "Foxtrot2", "Foxtrot3", "Foxtrot4", "Foxtrot5"], [33, 31, 32, 35, 34], "Foxtrot队"),
    ]

    for player_ids, ranks, team_name in teams_data:
        players = [Player(pid, rank) for pid, rank in zip(player_ids, ranks)]
        team = Team(players, team_name)
        print(f"添加队伍 {team_name}: {team}")
        team_matcher.add_team_to_pool(team)
        time.sleep(0.5)

    # 执行匹配
    for round_num in range(4):
        print(f"\n--- 第 {round_num + 1} 轮匹配 ---")
        matches = team_matcher.try_match()

        for match in matches:
            print(f"匹配成功: {match}")
            print(f"   对战详情: {' vs '.join([team.get_detailed_info() for team in match.teams])}")

        # 显示统计
        stats = team_matcher.get_statistics()
        print(f"统计: 成功{stats['successful_matches']}场对战, "
              f"成功率{stats['success_rate']:.1f}%, "
              f"等待队伍{stats['current_waiting_teams']}个")

        time.sleep(2)


def demo_battle_royale_mode():
    """演示大乱斗模式 - 支持队伍聚合"""
    print("\n" + "=" * 60)
    print("大乱斗模式演示 (20人混战 + 队伍聚合)")
    print("=" * 60)

    # 创建20人大乱斗匹配器（启用队伍聚合）
    battle_matcher = BattleRoyaleMatcher(
        mode_name="20人大乱斗",
        target_total_players=20,
        min_teams=4,
        max_teams=8,
        match_timeout_seconds=25,
        initial_rank_range=8,
        range_expansion_per_second=1.0,
        max_rank_variance=80.0,
        enable_team_aggregation=True,  # 启用队伍聚合
        max_aggregated_size=6          # 聚合队伍最大6人
    )

    # 模拟不同大小的队伍陆续加入
    teams_data = [
        (["Solo1"], [25], "独狼1队"),
        (["Duo1", "Duo2"], [23, 26], "双人组1"),
        (["Trio1", "Trio2", "Trio3"], [28, 30, 29], "三人组1"),
        (["Squad1", "Squad2", "Squad3", "Squad4"], [20, 22, 21, 24], "四人组1"),
        (["Solo2"], [35], "独狼2队"),
        (["Duo3", "Duo4"], [32, 34], "双人组2"),
        (["Trio2A", "Trio2B", "Trio2C"], [18, 19, 17], "三人组2"),
        (["Solo3"], [40], "独狼3队"),
        (["Duo5", "Duo6"], [38, 36], "双人组3"),
        (["Trio3A", "Trio3B", "Trio3C"], [42, 45, 43], "三人组3"),
        (["Solo4"], [15], "独狼4队"),
        (["Duo7", "Duo8"], [12, 16], "双人组4"),
    ]

    for player_ids, ranks, team_name in teams_data:
        players = [Player(pid, rank) for pid, rank in zip(player_ids, ranks)]
        team = Team(players, team_name)
        print(f"添加队伍 {team_name}: {team}")
        battle_matcher.add_team_to_pool(team)

        # 每加入几个队伍就尝试匹配一次
        if len(battle_matcher.team_pool) % 4 == 0:
            print(f"\n--- 尝试匹配 (当前{len(battle_matcher.team_pool)}队) ---")
            matches = battle_matcher.try_match()

            for match in matches:
                print(f"大乱斗匹配: {match}")
                team_details = []
                for team in match.teams:
                    team_details.append(team.get_detailed_info())
                print(f"   参战队伍: {'; '.join(team_details)}")
                # 显示大乱斗特性：所有玩家都是独立个体
                print(f"   独立混战玩家: {match.get_battle_royale_info()}")

            # 显示统计
            stats = battle_matcher.get_statistics()
            print(f"统计: 成功{stats['successful_matches']}场, "
                  f"等待队伍{stats['current_waiting_teams']}个")

        time.sleep(0.8)

    # 最后再尝试一次匹配
    print(f"\n--- 最终匹配尝试 ---")
    matches = battle_matcher.try_match()
    for match in matches:
        print(f"大乱斗匹配: {match}")
        print(f"   游戏开始后，所有玩家都是独立个体进行混战")
        print(f"   {match.get_battle_royale_info()}")


def main():
    """主函数"""
    print("游戏匹配系统 - 正确的双模式演示")
    print("两种模式都是先组队，然后队伍进入匹配状态")

    try:
        # 演示团队对战模式
        demo_team_vs_team_mode()

        # 演示大乱斗模式
        demo_battle_royale_mode()

        print("\n" + "=" * 60)
        print("所有演示完成！")
        print("=" * 60)

    except KeyboardInterrupt:
        print("\n⏹️ 演示被用户中断")
    except Exception as e:
        print(f"\n❌ 演示过程中出现错误: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()