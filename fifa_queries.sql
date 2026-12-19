/* ============================================================
   FIFA Men's World Cup 1930-2026 — SQL Analysis (T-SQL / SQL Server)
   Author: Zeiad Tarek
   Tables: Tournaments, Matches, Teams, Players, Goals,
           Team_Matches, Participations, Player_Appearances, Stadiums
   Note: remove exact duplicate rows before aggregating (training data).
   ============================================================ */

-- Q1: How many titles has each team won? (West Germany merged into Germany)
SELECT CASE WHEN winner = 'West Germany' THEN 'Germany' ELSE winner END AS team,
       COUNT(*) AS titles
FROM Tournaments
GROUP BY CASE WHEN winner = 'West Germany' THEN 'Germany' ELSE winner END
ORDER BY titles DESC;

-- Q2: Goals and goals-per-match trend by tournament
SELECT t.year, t.host_country, t.winner,
       COUNT(m.match_id) AS matches,
       SUM(m.home_team_score + m.away_team_score) AS goals,
       CAST(1.0 * SUM(m.home_team_score + m.away_team_score)
            / COUNT(m.match_id) AS DECIMAL(5,2)) AS goals_per_match
FROM Tournaments t
JOIN Matches m ON m.tournament_id = t.tournament_id
GROUP BY t.year, t.host_country, t.winner
ORDER BY t.year;

-- Q3: All-time top 10 scorers (own goals excluded)
SELECT TOP 10 p.player_name, COUNT(*) AS goals
FROM Goals g
JOIN Players p ON p.player_id = g.player_id
WHERE g.own_goal = 0
GROUP BY p.player_name
ORDER BY goals DESC;

-- Q4: Top scorers of the 2026 tournament
SELECT TOP 10 p.player_name, COUNT(*) AS goals_2026
FROM Goals g
JOIN Players p ON p.player_id = g.player_id
JOIN Matches m ON m.match_id = g.match_id
WHERE g.own_goal = 0 AND m.tournament_id = 'WC-2026'
GROUP BY p.player_name
ORDER BY goals_2026 DESC;

-- Q5: All-time team records (played, W-D-L, goals, win %)
SELECT t.team_name,
       COUNT(*) AS played,
       SUM(CASE WHEN tm.result = 'Win'  THEN 1 ELSE 0 END) AS wins,
       SUM(CASE WHEN tm.result = 'Draw' THEN 1 ELSE 0 END) AS draws,
       SUM(CASE WHEN tm.result = 'Loss' THEN 1 ELSE 0 END) AS losses,
       SUM(tm.goals_for) AS goals_for,
       SUM(tm.goals_against) AS goals_against,
       CAST(100.0 * SUM(CASE WHEN tm.result = 'Win' THEN 1 ELSE 0 END)
            / COUNT(*) AS DECIMAL(5,1)) AS win_pct
FROM Team_Matches tm
JOIN Teams t ON t.team_id = tm.team_id
GROUP BY t.team_name
ORDER BY wins DESC, goals_for DESC;

-- Q6: Egypt's record by tournament
SELECT t.year,
       COUNT(*) AS played,
       SUM(CASE WHEN tm.result = 'Win'  THEN 1 ELSE 0 END) AS wins,
       SUM(CASE WHEN tm.result = 'Draw' THEN 1 ELSE 0 END) AS draws,
       SUM(CASE WHEN tm.result = 'Loss' THEN 1 ELSE 0 END) AS losses,
       SUM(tm.goals_for) AS goals_for,
       SUM(tm.goals_against) AS goals_against
FROM Team_Matches tm
JOIN Matches m ON m.match_id = tm.match_id
JOIN Tournaments t ON t.tournament_id = m.tournament_id
JOIN Teams te ON te.team_id = tm.team_id
WHERE te.team_name = 'Egypt'
GROUP BY t.year
ORDER BY t.year;

-- Q7: When are goals scored? Distribution by minute range
SELECT CASE
         WHEN minute <= 15 THEN '01-15'
         WHEN minute <= 30 THEN '16-30'
         WHEN minute <= 45 THEN '31-45'
         WHEN minute <= 60 THEN '46-60'
         WHEN minute <= 75 THEN '61-75'
         WHEN minute <= 90 THEN '76-90'
         ELSE '90+' END AS minute_range,
       COUNT(*) AS goals
FROM (SELECT CAST(LEFT(minute_label, LEN(minute_label) - 1) AS INT) AS minute
      FROM Goals) g
GROUP BY CASE
         WHEN minute <= 15 THEN '01-15'
         WHEN minute <= 30 THEN '16-30'
         WHEN minute <= 45 THEN '31-45'
         WHEN minute <= 60 THEN '46-60'
         WHEN minute <= 75 THEN '61-75'
         WHEN minute <= 90 THEN '76-90'
         ELSE '90+' END
ORDER BY minute_range;

-- Q8: Host nations that won the tournament on home soil
SELECT year, host_country, winner
FROM Tournaments
WHERE host_country LIKE '%' + winner + '%'
ORDER BY year;

-- Q9: Biggest wins in World Cup history
SELECT TOP 10 m.match_date, ht.team_name AS home_team,
       m.home_team_score, m.away_team_score, at.team_name AS away_team,
       ABS(m.home_team_score - m.away_team_score) AS goal_margin
FROM Matches m
JOIN Teams ht ON ht.team_id = m.home_team_id
JOIN Teams at ON at.team_id = m.away_team_id
ORDER BY goal_margin DESC,
         (m.home_team_score + m.away_team_score) DESC;

-- Q10: 2026 attendance summary (attendance is only supplied for 2026)
SELECT COUNT(*) AS matches,
       SUM(attendance) AS total_attendance,
       CAST(AVG(CAST(attendance AS FLOAT)) AS INT) AS avg_attendance,
       MAX(attendance) AS max_attendance
FROM Matches
WHERE tournament_id = 'WC-2026';

-- Q11: Penalty goals, own goals, shootouts and extra-time matches
SELECT (SELECT COUNT(*) FROM Goals WHERE penalty = 1) AS penalty_goals,
       (SELECT COUNT(*) FROM Goals WHERE own_goal = 1) AS own_goals,
       (SELECT COUNT(*) FROM Matches WHERE penalty_shootout = 1) AS shootouts,
       (SELECT COUNT(*) FROM Matches WHERE extra_time = 1) AS extra_time_matches;

-- Q12: Most World Cup appearances by a player (data from 1970 onwards)
SELECT TOP 10 p.player_name, COUNT(*) AS appearances
FROM Player_Appearances a
JOIN Players p ON p.player_id = a.player_id
GROUP BY p.player_name
ORDER BY appearances DESC;
