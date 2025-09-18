#include <iostream>
#include <vector>
#include <string>
#include <queue>
#include <deque>
#include <unordered_map>
#include <algorithm>
#include <random>
#include <chrono>
#include <thread>
#include <mutex>
#include <memory>
#include <cmath>
#include <iomanip>

using namespace std;
using namespace chrono;

// 前向声明
class Player;
class Team;
class AggregatedTeam;
class MatchResult;
class BaseMatcher;
class TeamVsTeamMatcher;
class BattleRoyaleMatcher;

/**
 * 玩家类
 */
class Player {
public:
    string playerId;
    int rank;
    steady_clock::time_point createTime;
    steady_clock::time_point enterPoolTime;

    Player(const string& id, int r = -1)
        : playerId(id), createTime(steady_clock::now()), enterPoolTime(createTime) {
        if (r == -1) {
            random_device rd;
            mt19937 gen(rd());
            uniform_int_distribution<> dis(1, 50);
            rank = dis(gen);
        } else {
            rank = r;
        }
    }

    double getWaitTime() const {
        auto now = steady_clock::now();
        return duration_cast<milliseconds>(now - enterPoolTime).count() / 1000.0;
    }

    string toString() const {
        return playerId + "(R" + to_string(rank) + ")";
    }

    bool operator==(const Player& other) const {
        return playerId == other.playerId;
    }
};

/**
 * 队伍类 - 两种模式共用
 */
class Team {
public:
    vector<shared_ptr<Player>> players;
    int size;
    steady_clock::time_point createTime;
    steady_clock::time_point enterPoolTime;
    double avgRank;
    string teamName;
    string teamId;

    Team(const vector<shared_ptr<Player>>& playerList, const string& name = "")
        : players(playerList), size(playerList.size()),
          createTime(steady_clock::now()), enterPoolTime(createTime) {

        // 计算平均段位
        double totalRank = 0;
        for (const auto& player : players) {
            totalRank += player->rank;
        }
        avgRank = size > 0 ? totalRank / size : 0;

        // 生成队伍名称和ID
        if (name.empty()) {
            hash<string> hasher;
            string playerIds;
            for (const auto& player : players) {
                playerIds += player->playerId + ",";
            }
            size_t hashValue = hasher(playerIds);
            teamName = "Team_" + to_string(hashValue % 10000);
            teamId = "team_" + to_string(hashValue);
        } else {
            teamName = name;
            teamId = "team_" + name;
        }
    }

    double getWaitTime() const {
        auto now = steady_clock::now();
        return duration_cast<milliseconds>(now - enterPoolTime).count() / 1000.0;
    }

    string getDetailedInfo() const {
        string playerList;
        for (size_t i = 0; i < players.size(); ++i) {
            if (i > 0) playerList += ", ";
            playerList += players[i]->toString();
        }
        return teamName + "[" + playerList + "]";
    }

    string toString() const {
        return "Team(Name:" + teamName + ", Size:" + to_string(size) +
               ", AvgRank:" + to_string(avgRank) + ")";
    }
};

/**
 * 聚合队伍类 - 用于大乱斗模式的队伍聚合
 */
class AggregatedTeam {
public:
    shared_ptr<Team> mainTeam;              // 主队伍（保留原有身份）
    vector<shared_ptr<Team>> mergedTeams;   // 融入的其他队伍
    vector<shared_ptr<Player>> allPlayers;  // 所有玩家
    steady_clock::time_point createTime;
    steady_clock::time_point enterPoolTime;
    int totalSize;
    double avgRank;
    string aggregatedId;

    AggregatedTeam(shared_ptr<Team> main) : mainTeam(main) {
        allPlayers = main->players;
        createTime = main->createTime;
        enterPoolTime = main->enterPoolTime;
        totalSize = main->size;
        avgRank = main->avgRank;
        aggregatedId = "agg_" + main->teamId;
    }

    bool mergeTeam(shared_ptr<Team> team) {
        mergedTeams.push_back(team);
        allPlayers.insert(allPlayers.end(), team->players.begin(), team->players.end());

        // 重新计算统计信息
        int oldTotal = totalSize;
        totalSize += team->size;

        // 加权平均计算新的平均段位
        avgRank = (avgRank * oldTotal + team->avgRank * team->size) / totalSize;

        cout << "队伍 " << team->teamName << " 融入到主队伍 " << mainTeam->teamName
             << "，聚合队伍现有 " << totalSize << " 人，平均段位 " << fixed << setprecision(1) << avgRank << endl;
        return true;
    }

    double getWaitTime() const {
        return mainTeam->getWaitTime();
    }

    string getDetailedInfo() const {
        string mainInfo = "[主队伍] " + mainTeam->getDetailedInfo();
        if (mergedTeams.empty()) {
            return mainInfo;
        }

        string mergedInfo;
        for (const auto& team : mergedTeams) {
            if (!mergedInfo.empty()) mergedInfo += "; ";
            mergedInfo += "[融入] " + team->getDetailedInfo();
        }

        return mainInfo + " + " + mergedInfo;
    }

    string toString() const {
        return "AggregatedTeam(Main:" + mainTeam->teamName + ", Total:" + to_string(totalSize) +
               ", AvgRank:" + to_string(avgRank) + ")";
    }
};

/**
 * 匹配结果类
 */
class MatchResult {
public:
    vector<shared_ptr<Team>> teams;
    string matchType;  // "team_vs_team" or "battle_royale"
    steady_clock::time_point matchTime;
    int totalPlayers;
    double avgTeamRank;
    double rankVariance;
    vector<shared_ptr<Player>> individualPlayers;
    double avgPlayerRank;

    MatchResult(const vector<shared_ptr<Team>>& teamList, const string& type)
        : teams(teamList), matchType(type), matchTime(steady_clock::now()) {

        totalPlayers = 0;
        double totalRank = 0;
        for (const auto& team : teams) {
            totalPlayers += team->size;
            totalRank += team->avgRank;
        }
        avgTeamRank = teams.empty() ? 0 : totalRank / teams.size();
        rankVariance = calculateRankVariance();

        // 大乱斗模式特殊处理：所有玩家都是独立个体
        if (matchType == "battle_royale") {
            extractIndividualPlayers();
            double playerRankSum = 0;
            for (const auto& player : individualPlayers) {
                playerRankSum += player->rank;
            }
            avgPlayerRank = individualPlayers.empty() ? 0 : playerRankSum / individualPlayers.size();
        } else {
            avgPlayerRank = avgTeamRank;
        }
    }

private:
    void extractIndividualPlayers() {
        for (const auto& team : teams) {
            individualPlayers.insert(individualPlayers.end(), team->players.begin(), team->players.end());
        }
    }

    double calculateRankVariance() const {
        vector<int> allRanks;
        for (const auto& team : teams) {
            for (const auto& player : team->players) {
                allRanks.push_back(player->rank);
            }
        }

        if (allRanks.size() <= 1) return 0.0;

        double meanRank = 0;
        for (int rank : allRanks) {
            meanRank += rank;
        }
        meanRank /= allRanks.size();

        double variance = 0;
        for (int rank : allRanks) {
            variance += (rank - meanRank) * (rank - meanRank);
        }
        return variance / allRanks.size();
    }

public:
    string getBattleRoyaleInfo() const {
        if (matchType != "battle_royale") {
            return "非大乱斗模式";
        }

        string playerInfo;
        for (size_t i = 0; i < individualPlayers.size(); ++i) {
            if (i > 0) playerInfo += ", ";
            playerInfo += individualPlayers[i]->toString();
        }
        return "独立参战玩家: " + playerInfo;
    }

    string toString() const {
        if (matchType == "battle_royale") {
            return "BattleRoyaleMatch(Players:" + to_string(totalPlayers) +
                   ", AvgRank:" + to_string(avgPlayerRank) +
                   ", Variance:" + to_string(rankVariance) + ")";
        } else {
            return "TeamVsTeamMatch(Teams:" + to_string(teams.size()) +
                   ", Players:" + to_string(totalPlayers) +
                   ", AvgRank:" + to_string(avgTeamRank) +
                   ", Variance:" + to_string(rankVariance) + ")";
        }
    }
};

/**
 * 匹配器基类
 */
class BaseMatcher {
protected:
    string modeName;
    unordered_map<string, double> gameConfig;
    int matchTimeoutSeconds;
    double initialRankRange;
    double rangeExpansionPerSecond;
    double maxRankRange;

    // 统计信息
    struct Stats {
        int totalMatches = 0;
        int successfulMatches = 0;
        int timeoutCount = 0;
        double avgWaitTime = 0.0;
    } stats;

    mutable mutex matcherLock;

public:
    BaseMatcher(const string& name, const unordered_map<string, double>& config,
                int timeout = 30, double initialRange = 10,
                double expansion = 1, double maxRange = 50)
        : modeName(name), gameConfig(config), matchTimeoutSeconds(timeout),
          initialRankRange(initialRange), rangeExpansionPerSecond(expansion),
          maxRankRange(maxRange) {

        cout << "【" << modeName << "】匹配器初始化完成。游戏配置: ";
        for (const auto& pair : gameConfig) {
            cout << pair.first << ":" << pair.second << " ";
        }
        cout << endl;
    }

    virtual ~BaseMatcher() = default;

    virtual bool addTeamToPool(shared_ptr<Team> team) = 0;
    virtual vector<shared_ptr<MatchResult>> tryMatch() = 0;
    virtual unordered_map<string, double> getStatistics() const = 0;

    double calculateDynamicRange(double waitTime) const {
        return min(initialRankRange + (rangeExpansionPerSecond * waitTime), maxRankRange);
    }
};

/**
 * 团队对战模式匹配器 - 队伍vs队伍
 */
class TeamVsTeamMatcher : public BaseMatcher {
private:
    int teamsPerGame;
    int playersPerTeam;
    bool allowTeamSizeVariation;
    deque<shared_ptr<Team>> teamPool;

public:
    TeamVsTeamMatcher(const string& name, int teamsPerGame = 2, int playersPerTeam = 5,
                      bool allowVariation = false, int timeout = 30,
                      double initialRange = 5, double expansion = 0.5)
        : BaseMatcher(name, {
            {"teams_per_game", (double)teamsPerGame},
            {"players_per_team", (double)playersPerTeam},
            {"allow_variation", allowVariation ? 1.0 : 0.0},
            {"total_players", (double)(teamsPerGame * playersPerTeam)}
          }, timeout, initialRange, expansion),
          teamsPerGame(teamsPerGame), playersPerTeam(playersPerTeam),
          allowTeamSizeVariation(allowVariation) {}

    bool addTeamToPool(shared_ptr<Team> team) override {
        lock_guard<mutex> lock(matcherLock);

        // 检查队伍人数
        if (!allowTeamSizeVariation && team->size != playersPerTeam) {
            cout << "【" << modeName << "】队伍 " << team->teamName << " 人数不符合要求"
                 << "(需要" << playersPerTeam << "人，实际" << team->size << "人)" << endl;
            return false;
        }

        team->enterPoolTime = steady_clock::now();
        teamPool.push_back(team);

        cout << "【" << modeName << "】队伍 " << team->getDetailedInfo()
             << " 加入匹配池。当前等待队伍数: " << teamPool.size() << endl;
        return true;
    }

    vector<shared_ptr<MatchResult>> tryMatch() override {
        lock_guard<mutex> lock(matcherLock);
        cout << "\n【" << modeName << "】开始团队对战匹配..." << endl;

        // 处理超时队伍
        handleTimeouts();

        vector<shared_ptr<MatchResult>> matchedResults;

        // 检查是否有足够的队伍
        if ((int)teamPool.size() < teamsPerGame) {
            cout << "【" << modeName << "】等待队伍数不足 ("
                 << teamPool.size() << "/" << teamsPerGame << ")" << endl;
            return matchedResults;
        }

        // 尝试匹配队伍
        while ((int)teamPool.size() >= teamsPerGame) {
            // 选择基准队伍（等待最久的）
            auto baseTeam = teamPool.front();
            teamPool.pop_front();

            // 计算动态匹配范围
            double waitTime = baseTeam->getWaitTime();
            double currentAllowedRange = calculateDynamicRange(waitTime);

            // 寻找匹配的队伍
            auto matchedTeams = findMatchingTeams(baseTeam, currentAllowedRange);

            if (!matchedTeams.empty()) {
                // 包含基准队伍
                vector<shared_ptr<Team>> allMatchedTeams = {baseTeam};
                allMatchedTeams.insert(allMatchedTeams.end(), matchedTeams.begin(), matchedTeams.end());

                auto result = make_shared<MatchResult>(allMatchedTeams, "team_vs_team");
                matchedResults.push_back(result);

                string teamNames;
                for (size_t i = 0; i < allMatchedTeams.size(); ++i) {
                    if (i > 0) teamNames += ", ";
                    teamNames += allMatchedTeams[i]->teamName;
                }

                cout << "【" << modeName << "】匹配成功！对战队伍: " << teamNames
                     << "，平均队伍段位: " << fixed << setprecision(1) << result->avgTeamRank << endl;

                stats.successfulMatches++;
            } else {
                // 没找到合适的对手，放回队列
                cout << "【" << modeName << "】暂时无法为队伍 " << baseTeam->teamName
                     << " 找到合适对手，放回队尾。当前允许段位差: "
                     << fixed << setprecision(1) << currentAllowedRange << endl;
                teamPool.push_back(baseTeam);
                break; // 避免无限循环
            }
        }

        stats.totalMatches++;
        cout << "【" << modeName << "】本轮匹配结束，成功匹配 " << matchedResults.size() << " 场对战" << endl;

        return matchedResults;
    }

private:
    vector<shared_ptr<Team>> findMatchingTeams(shared_ptr<Team> baseTeam, double allowedRange) {
        vector<shared_ptr<Team>> matchedTeams;
        deque<shared_ptr<Team>> remainingTeams;

        int neededTeams = teamsPerGame - 1; // 除去基准队伍

        // 遍历队伍池寻找合适的对手
        while (!teamPool.empty() && (int)matchedTeams.size() < neededTeams) {
            auto team = teamPool.front();
            teamPool.pop_front();

            // 检查段位差距
            double rankDiff = abs(baseTeam->avgRank - team->avgRank);
            if (rankDiff <= allowedRange) {
                // 检查队伍大小（如果允许变化）
                if (allowTeamSizeVariation || team->size == playersPerTeam) {
                    matchedTeams.push_back(team);
                } else {
                    remainingTeams.push_back(team);
                }
            } else {
                remainingTeams.push_back(team);
            }
        }

        // 将未匹配的队伍放回队列
        while (!remainingTeams.empty()) {
            teamPool.push_front(remainingTeams.back());
            remainingTeams.pop_back();
        }

        // 如果没找到足够的队伍，将已选中的队伍也放回
        if ((int)matchedTeams.size() < neededTeams) {
            while (!matchedTeams.empty()) {
                teamPool.push_front(matchedTeams.back());
                matchedTeams.pop_back();
            }
            return {};
        }

        return matchedTeams;
    }

    void handleTimeouts() {
        auto currentTime = steady_clock::now();
        vector<shared_ptr<Team>> timeoutTeams;
        deque<shared_ptr<Team>> remainingTeams;

        while (!teamPool.empty()) {
            auto team = teamPool.front();
            teamPool.pop_front();

            auto elapsed = duration_cast<seconds>(currentTime - team->enterPoolTime).count();
            if (elapsed > matchTimeoutSeconds) {
                timeoutTeams.push_back(team);
            } else {
                remainingTeams.push_back(team);
            }
        }

        teamPool = remainingTeams;

        if (!timeoutTeams.empty()) {
            stats.timeoutCount += timeoutTeams.size();
            cout << "【" << modeName << "】移除 " << timeoutTeams.size() << " 个超时队伍" << endl;
            for (const auto& team : timeoutTeams) {
                cout << "   超时队伍: " << team->teamName
                     << " (等待" << fixed << setprecision(1) << team->getWaitTime() << "s)" << endl;
            }
        }
    }

public:
    unordered_map<string, double> getStatistics() const override {
        lock_guard<mutex> lock(matcherLock);
        unordered_map<string, double> currentStats = {
            {"total_matches", (double)stats.totalMatches},
            {"successful_matches", (double)stats.successfulMatches},
            {"timeout_count", (double)stats.timeoutCount},
            {"current_waiting_teams", (double)teamPool.size()},
            {"success_rate", 0.0}
        };

        if (stats.totalMatches > 0) {
            currentStats["success_rate"] = (double)stats.successfulMatches / stats.totalMatches * 100;
        }

        return currentStats;
    }
};

/**
 * 大乱斗模式匹配器 - 支持队伍聚合功能
 */
class BattleRoyaleMatcher : public BaseMatcher {
private:
    int targetTotalPlayers;
    int minTeams;
    int maxTeams;
    double maxRankVariance;
    bool enableTeamAggregation;
    int maxAggregatedSize;

    deque<shared_ptr<Team>> teamPool;
    deque<shared_ptr<AggregatedTeam>> aggregatedPool;

public:
    BattleRoyaleMatcher(const string& name, int targetPlayers = 20, int minTeams = 4,
                        int maxTeams = 10, double maxVariance = 100.0,
                        bool enableAggregation = true, int maxAggSize = 8,
                        int timeout = 25, double initialRange = 8, double expansion = 1.0)
        : BaseMatcher(name, {
            {"target_total_players", (double)targetPlayers},
            {"min_teams", (double)minTeams},
            {"max_teams", (double)maxTeams},
            {"max_rank_variance", maxVariance},
            {"enable_team_aggregation", enableAggregation ? 1.0 : 0.0},
            {"max_aggregated_size", (double)maxAggSize}
          }, timeout, initialRange, expansion),
          targetTotalPlayers(targetPlayers), minTeams(minTeams), maxTeams(maxTeams),
          maxRankVariance(maxVariance), enableTeamAggregation(enableAggregation),
          maxAggregatedSize(maxAggSize) {}

    bool addTeamToPool(shared_ptr<Team> team) override {
        lock_guard<mutex> lock(matcherLock);
        team->enterPoolTime = steady_clock::now();

        if (enableTeamAggregation) {
            // 尝试队伍聚合
            bool aggregated = tryAggregateTeam(team);
            if (!aggregated) {
                // 创建新的聚合队伍
                auto aggTeam = make_shared<AggregatedTeam>(team);
                aggregatedPool.push_back(aggTeam);
                cout << "【" << modeName << "】创建新聚合队伍: " << aggTeam->toString() << endl;
            }
        } else {
            // 不使用聚合功能，直接添加到队伍池
            teamPool.push_back(team);
        }

        int totalPools = teamPool.size() + aggregatedPool.size();
        cout << "【" << modeName << "】队伍 " << team->getDetailedInfo()
             << " 加入匹配池。当前等待队伍数: " << totalPools << endl;
        return true;
    }

private:
    bool tryAggregateTeam(shared_ptr<Team> newTeam) {
        for (const auto& aggTeam : aggregatedPool) {
            if (canAggregate(aggTeam, newTeam)) {
                aggTeam->mergeTeam(newTeam);
                return true;
            }
        }
        return false;
    }

    bool canAggregate(shared_ptr<AggregatedTeam> aggTeam, shared_ptr<Team> newTeam) {
        // 1. 检查聚合后人数不超过限制
        if (aggTeam->totalSize + newTeam->size > maxAggregatedSize) {
            return false;
        }

        // 2. 检查段位差距
        double rankDiff = abs(aggTeam->avgRank - newTeam->avgRank);
        double maxWaitTime = max(aggTeam->getWaitTime(), newTeam->getWaitTime());
        double allowedRange = calculateDynamicRange(maxWaitTime);

        if (rankDiff > allowedRange) {
            return false;
        }

        // 3. 检查聚合后的方差是否合理
        vector<shared_ptr<Player>> tempPlayers = aggTeam->allPlayers;
        tempPlayers.insert(tempPlayers.end(), newTeam->players.begin(), newTeam->players.end());

        if (tempPlayers.size() > 1) {
            double meanRank = 0;
            for (const auto& player : tempPlayers) {
                meanRank += player->rank;
            }
            meanRank /= tempPlayers.size();

            double variance = 0;
            for (const auto& player : tempPlayers) {
                variance += (player->rank - meanRank) * (player->rank - meanRank);
            }
            variance /= tempPlayers.size();

            // 动态方差限制
            double maxWait = max(aggTeam->getWaitTime(), newTeam->getWaitTime());
            double allowedVariance = calculateDynamicVariance(maxWait);

            if (variance > allowedVariance) {
                return false;
            }
        }

        return true;
    }

    double calculateDynamicVariance(double maxWaitTime) {
        // 基础方差 + 时间因子
        double baseVariance = maxRankVariance * 0.3;  // 30%作为基础
        double timeFactor = min(maxWaitTime * 15, maxRankVariance * 0.7);  // 最多70%
        return baseVariance + timeFactor;
    }

public:
    vector<shared_ptr<MatchResult>> tryMatch() override {
        lock_guard<mutex> lock(matcherLock);
        cout << "\n【" << modeName << "】开始大乱斗匹配..." << endl;

        // 处理超时队伍
        handleTimeouts();

        vector<shared_ptr<MatchResult>> matchedResults;

        // 根据聚合模式选择匹配池
        if (enableTeamAggregation) {
            // 使用聚合队伍池
            if ((int)aggregatedPool.size() < minTeams) {
                cout << "【" << modeName << "】等待聚合队伍数不足 ("
                     << aggregatedPool.size() << "/" << minTeams << ")" << endl;
                return matchedResults;
            }

            // 计算最长等待时间
            double maxWaitTime = 0;
            for (const auto& agg : aggregatedPool) {
                maxWaitTime = max(maxWaitTime, agg->getWaitTime());
            }
            double currentAllowedVariance = calculateDynamicVariance(maxWaitTime);

            // 寻找最佳聚合队伍组合
            auto selectedAggTeams = findBalancedAggregatedCombination(aggregatedPool, currentAllowedVariance);

            if (!selectedAggTeams.empty()) {
                // 从聚合池中移除选中的队伍
                for (const auto& aggTeam : selectedAggTeams) {
                    auto it = find(aggregatedPool.begin(), aggregatedPool.end(), aggTeam);
                    if (it != aggregatedPool.end()) {
                        aggregatedPool.erase(it);
                    }
                }

                // 构建最终的队伍列表（包含主队伍和融入队伍）
                vector<shared_ptr<Team>> finalTeams;
                for (const auto& aggTeam : selectedAggTeams) {
                    finalTeams.push_back(aggTeam->mainTeam);
                    finalTeams.insert(finalTeams.end(), aggTeam->mergedTeams.begin(), aggTeam->mergedTeams.end());
                }

                auto result = make_shared<MatchResult>(finalTeams, "battle_royale");
                matchedResults.push_back(result);

                string aggInfo;
                for (size_t i = 0; i < selectedAggTeams.size(); ++i) {
                    if (i > 0) aggInfo += "; ";
                    const auto& agg = selectedAggTeams[i];
                    aggInfo += agg->mainTeam->teamName + "(主)+" + to_string(agg->mergedTeams.size()) + "融入=" + to_string(agg->totalSize) + "人";
                }

                cout << "【" << modeName << "】大乱斗匹配成功（聚合模式）！"
                     << "参与聚合队伍: " << selectedAggTeams.size() << "个，"
                     << "总玩家: " << result->totalPlayers << "人，"
                     << "平均段位: " << fixed << setprecision(1) << result->avgPlayerRank << "，"
                     << "段位方差: " << fixed << setprecision(2) << result->rankVariance << endl;
                cout << "   聚合队伍详情: " << aggInfo << endl;

                stats.successfulMatches++;
            } else {
                cout << "【" << modeName << "】暂时无法找到平衡的聚合队伍组合，"
                     << "当前允许方差: " << fixed << setprecision(2) << currentAllowedVariance << endl;
            }
        } else {
            // 使用普通队伍池
            if ((int)teamPool.size() < minTeams) {
                cout << "【" << modeName << "】等待队伍数不足 ("
                     << teamPool.size() << "/" << minTeams << ")" << endl;
                return matchedResults;
            }

            // 计算最长等待时间，用于动态调整
            double maxWaitTime = 0;
            for (const auto& team : teamPool) {
                maxWaitTime = max(maxWaitTime, team->getWaitTime());
            }
            double currentAllowedVariance = calculateDynamicVariance(maxWaitTime);

            // 寻找最佳队伍组合
            auto selectedTeams = findBalancedTeamCombination(teamPool, currentAllowedVariance);

            if (!selectedTeams.empty()) {
                // 从匹配池中移除选中的队伍
                for (const auto& team : selectedTeams) {
                    auto it = find(teamPool.begin(), teamPool.end(), team);
                    if (it != teamPool.end()) {
                        teamPool.erase(it);
                    }
                }

                auto result = make_shared<MatchResult>(selectedTeams, "battle_royale");
                matchedResults.push_back(result);

                string teamInfo;
                for (size_t i = 0; i < selectedTeams.size(); ++i) {
                    if (i > 0) teamInfo += ", ";
                    teamInfo += selectedTeams[i]->teamName + "(" + to_string(selectedTeams[i]->size) + "人)";
                }

                cout << "【" << modeName << "】大乱斗匹配成功！"
                     << "参与队伍: " << selectedTeams.size() << "个，"
                     << "总玩家: " << result->totalPlayers << "人，"
                     << "平均段位: " << fixed << setprecision(1) << result->avgTeamRank << "，"
                     << "段位方差: " << fixed << setprecision(2) << result->rankVariance << endl;
                cout << "   队伍详情: " << teamInfo << endl;

                stats.successfulMatches++;
            } else {
                cout << "【" << modeName << "】暂时无法找到平衡的队伍组合，"
                     << "当前允许方差: " << fixed << setprecision(2) << currentAllowedVariance << endl;
            }
        }

        stats.totalMatches++;
        cout << "【" << modeName << "】本轮匹配结束" << endl;

        return matchedResults;
    }

private:
    vector<shared_ptr<AggregatedTeam>> findBalancedAggregatedCombination(
        const deque<shared_ptr<AggregatedTeam>>& aggregatedTeams, double allowedVariance) {

        if ((int)aggregatedTeams.size() < minTeams) {
            return {};
        }

        // 按聚合队伍平均段位排序
        vector<shared_ptr<AggregatedTeam>> sortedAggTeams(aggregatedTeams.begin(), aggregatedTeams.end());
        sort(sortedAggTeams.begin(), sortedAggTeams.end(),
             [](const shared_ptr<AggregatedTeam>& a, const shared_ptr<AggregatedTeam>& b) {
                 return a->avgRank < b->avgRank;
             });

        // 尝试找到最佳聚合队伍组合
        vector<shared_ptr<AggregatedTeam>> bestCombination;
        double bestScore = numeric_limits<double>::max();

        for (size_t startIdx = 0; startIdx < sortedAggTeams.size(); ++startIdx) {
            vector<shared_ptr<AggregatedTeam>> currentAggTeams;
            int currentPlayers = 0;

            for (size_t i = startIdx; i < min(startIdx + maxTeams, sortedAggTeams.size()); ++i) {
                auto aggTeam = sortedAggTeams[i];
                currentAggTeams.push_back(aggTeam);
                currentPlayers += aggTeam->totalSize;

                // 检查是否满足条件
                if ((int)currentAggTeams.size() >= minTeams &&
                    currentPlayers >= targetTotalPlayers * 0.7) {

                    // 计算所有聚合队伍中玩家的方差
                    vector<shared_ptr<Player>> allPlayers;
                    for (const auto& agg : currentAggTeams) {
                        allPlayers.insert(allPlayers.end(), agg->allPlayers.begin(), agg->allPlayers.end());
                    }

                    if (allPlayers.size() > 1) {
                        double meanRank = 0;
                        for (const auto& player : allPlayers) {
                            meanRank += player->rank;
                        }
                        meanRank /= allPlayers.size();

                        double variance = 0;
                        for (const auto& player : allPlayers) {
                            variance += (player->rank - meanRank) * (player->rank - meanRank);
                        }
                        variance /= allPlayers.size();

                        if (variance <= allowedVariance) {
                            // 计算分数：人数偏差 + 方差权重
                            double playerDiff = abs(currentPlayers - targetTotalPlayers);
                            double score = playerDiff + variance * 0.1;

                            if (score < bestScore) {
                                bestScore = score;
                                bestCombination = currentAggTeams;
                            }
                        }
                    }
                }

                // 如果人数已经超出太多，停止添加
                if (currentPlayers > targetTotalPlayers * 1.3) {
                    break;
                }
            }
        }

        return bestCombination;
    }

    vector<shared_ptr<Team>> findBalancedTeamCombination(
        const deque<shared_ptr<Team>>& teams, double allowedVariance) {

        if ((int)teams.size() < minTeams) {
            return {};
        }

        // 按队伍平均段位排序
        vector<shared_ptr<Team>> sortedTeams(teams.begin(), teams.end());
        sort(sortedTeams.begin(), sortedTeams.end(),
             [](const shared_ptr<Team>& a, const shared_ptr<Team>& b) {
                 return a->avgRank < b->avgRank;
             });

        // 最优组合策略：寻找最接近目标人数且方差最小的组合
        vector<shared_ptr<Team>> bestTeams;
        double bestScore = numeric_limits<double>::max();

        for (size_t startIdx = 0; startIdx < sortedTeams.size(); ++startIdx) {
            vector<shared_ptr<Team>> currentTeams;
            int currentPlayers = 0;

            for (size_t i = startIdx; i < min(startIdx + maxTeams, sortedTeams.size()); ++i) {
                auto team = sortedTeams[i];
                currentTeams.push_back(team);
                currentPlayers += team->size;

                // 检查是否满足条件
                if ((int)currentTeams.size() >= minTeams &&
                    currentPlayers >= targetTotalPlayers * 0.7) {

                    // 计算方差
                    double variance = calculateTeamCombinationVariance(currentTeams);

                    if (variance <= allowedVariance) {
                        // 计算分数：人数偏差 + 方差权重
                        double playerDiff = abs(currentPlayers - targetTotalPlayers);
                        double score = playerDiff + variance * 0.1;

                        if (score < bestScore) {
                            bestScore = score;
                            bestTeams = currentTeams;
                        }
                    }
                }

                // 如果人数已经超出太多，停止添加
                if (currentPlayers > targetTotalPlayers * 1.3) {
                    break;
                }
            }
        }

        return bestTeams;
    }

    double calculateTeamCombinationVariance(const vector<shared_ptr<Team>>& teams) {
        vector<shared_ptr<Player>> allPlayers;
        for (const auto& team : teams) {
            allPlayers.insert(allPlayers.end(), team->players.begin(), team->players.end());
        }

        if (allPlayers.size() <= 1) return 0.0;

        double meanRank = 0;
        for (const auto& player : allPlayers) {
            meanRank += player->rank;
        }
        meanRank /= allPlayers.size();

        double variance = 0;
        for (const auto& player : allPlayers) {
            variance += (player->rank - meanRank) * (player->rank - meanRank);
        }
        return variance / allPlayers.size();
    }

    void handleTimeouts() {
        auto currentTime = steady_clock::now();
        vector<shared_ptr<Team>> timeoutTeams;
        deque<shared_ptr<Team>> remainingTeams;

        while (!teamPool.empty()) {
            auto team = teamPool.front();
            teamPool.pop_front();

            auto elapsed = duration_cast<seconds>(currentTime - team->enterPoolTime).count();
            if (elapsed > matchTimeoutSeconds) {
                timeoutTeams.push_back(team);
            } else {
                remainingTeams.push_back(team);
            }
        }

        teamPool = remainingTeams;

        if (!timeoutTeams.empty()) {
            stats.timeoutCount += timeoutTeams.size();
            cout << "【" << modeName << "】移除 " << timeoutTeams.size() << " 个超时队伍" << endl;
            for (const auto& team : timeoutTeams) {
                cout << "   超时队伍: " << team->teamName
                     << " (等待" << fixed << setprecision(1) << team->getWaitTime() << "s)" << endl;
            }
        }
    }

public:
    unordered_map<string, double> getStatistics() const override {
        lock_guard<mutex> lock(matcherLock);
        unordered_map<string, double> currentStats = {
            {"total_matches", (double)stats.totalMatches},
            {"successful_matches", (double)stats.successfulMatches},
            {"timeout_count", (double)stats.timeoutCount},
            {"current_waiting_teams", (double)(teamPool.size() + aggregatedPool.size())},
            {"success_rate", 0.0}
        };

        if (stats.totalMatches > 0) {
            currentStats["success_rate"] = (double)stats.successfulMatches / stats.totalMatches * 100;
        }

        return currentStats;
    }
};

// 演示函数
void demoTeamVsTeamMode() {
    cout << "=" << string(60, '=') << endl;
    cout << "团队对战模式演示 (5v5)" << endl;
    cout << "=" << string(60, '=') << endl;

    // 创建5v5对战匹配器
    auto teamMatcher = make_unique<TeamVsTeamMatcher>(
        "5v5团队对战", 2, 5, false, 30, 5, 0.5
    );

    // 模拟队伍加入
    vector<tuple<vector<string>, vector<int>, string>> teamsData = {
        {{"Alpha1", "Alpha2", "Alpha3", "Alpha4", "Alpha5"}, {25, 27, 26, 28, 24}, "Alpha队"},
        {{"Beta1", "Beta2", "Beta3", "Beta4", "Beta5"}, {23, 25, 24, 26, 22}, "Beta队"},
        {{"Gamma1", "Gamma2", "Gamma3", "Gamma4", "Gamma5"}, {30, 32, 29, 31, 28}, "Gamma队"},
        {{"Delta1", "Delta2", "Delta3", "Delta4", "Delta5"}, {20, 22, 21, 19, 23}, "Delta队"},
        {{"Echo1", "Echo2", "Echo3", "Echo4", "Echo5"}, {35, 37, 36, 34, 38}, "Echo队"},
        {{"Foxtrot1", "Foxtrot2", "Foxtrot3", "Foxtrot4", "Foxtrot5"}, {33, 31, 32, 35, 34}, "Foxtrot队"}
    };

    for (const auto& teamData : teamsData) {
        const auto& playerIds = get<0>(teamData);
        const auto& ranks = get<1>(teamData);
        const auto& teamName = get<2>(teamData);

        vector<shared_ptr<Player>> players;
        for (size_t i = 0; i < playerIds.size(); ++i) {
            players.push_back(make_shared<Player>(playerIds[i], ranks[i]));
        }

        auto team = make_shared<Team>(players, teamName);
        cout << "添加队伍 " << teamName << ": " << team->toString() << endl;
        teamMatcher->addTeamToPool(team);
        this_thread::sleep_for(chrono::milliseconds(500));
    }

    // 执行匹配
    for (int roundNum = 0; roundNum < 4; ++roundNum) {
        cout << "\n--- 第 " << (roundNum + 1) << " 轮匹配 ---" << endl;
        auto matches = teamMatcher->tryMatch();

        for (const auto& match : matches) {
            cout << "匹配成功: " << match->toString() << endl;
            string teamDetails;
            for (size_t i = 0; i < match->teams.size(); ++i) {
                if (i > 0) teamDetails += " vs ";
                teamDetails += match->teams[i]->getDetailedInfo();
            }
            cout << "   对战详情: " << teamDetails << endl;
        }

        // 显示统计
        auto stats = teamMatcher->getStatistics();
        cout << "统计: 成功" << (int)stats["successful_matches"] << "场对战, "
             << "成功率" << fixed << setprecision(1) << stats["success_rate"] << "%, "
             << "等待队伍" << (int)stats["current_waiting_teams"] << "个" << endl;

        this_thread::sleep_for(chrono::seconds(2));
    }
}

void demoBattleRoyaleMode() {
    cout << "\n" << "=" << string(60, '=') << endl;
    cout << "大乱斗模式演示 (20人混战 + 队伍聚合)" << endl;
    cout << "=" << string(60, '=') << endl;

    // 创建20人大乱斗匹配器（启用队伍聚合）
    auto battleMatcher = make_unique<BattleRoyaleMatcher>(
        "20人大乱斗", 20, 4, 8, 80.0, true, 6, 25, 8, 1.0
    );

    // 模拟不同大小的队伍陆续加入
    vector<tuple<vector<string>, vector<int>, string>> teamsData = {
        {{"Solo1"}, {25}, "独狼1队"},
        {{"Duo1", "Duo2"}, {23, 26}, "双人组1"},
        {{"Trio1", "Trio2", "Trio3"}, {28, 30, 29}, "三人组1"},
        {{"Squad1", "Squad2", "Squad3", "Squad4"}, {20, 22, 21, 24}, "四人组1"},
        {{"Solo2"}, {35}, "独狼2队"},
        {{"Duo3", "Duo4"}, {32, 34}, "双人组2"},
        {{"Trio2A", "Trio2B", "Trio2C"}, {18, 19, 17}, "三人组2"},
        {{"Solo3"}, {40}, "独狼3队"},
        {{"Duo5", "Duo6"}, {38, 36}, "双人组3"},
        {{"Trio3A", "Trio3B", "Trio3C"}, {42, 45, 43}, "三人组3"},
        {{"Solo4"}, {15}, "独狼4队"},
        {{"Duo7", "Duo8"}, {12, 16}, "双人组4"}
    };

    int teamsAdded = 0;
    for (const auto& teamData : teamsData) {
        const auto& playerIds = get<0>(teamData);
        const auto& ranks = get<1>(teamData);
        const auto& teamName = get<2>(teamData);

        vector<shared_ptr<Player>> players;
        for (size_t i = 0; i < playerIds.size(); ++i) {
            players.push_back(make_shared<Player>(playerIds[i], ranks[i]));
        }

        auto team = make_shared<Team>(players, teamName);
        cout << "添加队伍 " << teamName << ": " << team->toString() << endl;
        battleMatcher->addTeamToPool(team);
        teamsAdded++;

        // 每加入几个队伍就尝试匹配一次
        if (teamsAdded % 4 == 0) {
            cout << "\n--- 尝试匹配 (当前" << teamsAdded << "队) ---" << endl;
            auto matches = battleMatcher->tryMatch();

            for (const auto& match : matches) {
                cout << "大乱斗匹配: " << match->toString() << endl;
                string teamDetails;
                for (size_t i = 0; i < match->teams.size(); ++i) {
                    if (i > 0) teamDetails += "; ";
                    teamDetails += match->teams[i]->getDetailedInfo();
                }
                cout << "   参战队伍: " << teamDetails << endl;
                // 显示大乱斗特性：所有玩家都是独立个体
                cout << "   独立混战玩家: " << match->getBattleRoyaleInfo() << endl;
            }

            // 显示统计
            auto stats = battleMatcher->getStatistics();
            cout << "统计: 成功" << (int)stats["successful_matches"] << "场, "
                 << "等待队伍" << (int)stats["current_waiting_teams"] << "个" << endl;
        }

        this_thread::sleep_for(chrono::milliseconds(800));
    }

    // 最后再尝试一次匹配
    cout << "\n--- 最终匹配尝试 ---" << endl;
    auto matches = battleMatcher->tryMatch();
    for (const auto& match : matches) {
        cout << "大乱斗匹配: " << match->toString() << endl;
        cout << "   游戏开始后，所有玩家都是独立个体进行混战" << endl;
        cout << "   " << match->getBattleRoyaleInfo() << endl;
    }
}

int main() {
    cout << "游戏匹配系统 - 正确的双模式演示 (C++版本)" << endl;
    cout << "两种模式都是先组队，然后队伍进入匹配状态" << endl;

    try {
        // 演示团队对战模式
        demoTeamVsTeamMode();

        // 演示大乱斗模式
        demoBattleRoyaleMode();

        cout << "\n" << "=" << string(60, '=') << endl;
        cout << "所有演示完成！" << endl;
        cout << "=" << string(60, '=') << endl;

    } catch (const exception& e) {
        cout << "\n❌ 演示过程中出现错误: " << e.what() << endl;
    }

    return 0;
}