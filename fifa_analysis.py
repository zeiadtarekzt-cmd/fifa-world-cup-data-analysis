"""
FIFA Men's World Cup 1930-2026 — Data Analysis
Author: Zeiad Tarek
Tools: Python (pandas, matplotlib, openpyxl)

Cleans the training dataset (duplicates, stray spaces, inconsistent case,
missing values), validates score/goal reconciliation, computes key
insights, and exports: cleaned CSVs, an Excel workbook with summary
tables, 4 dashboard-style chart images, and insights.json.
"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import FancyBboxPatch

BASE = os.path.expanduser(
    "~/workspace/projects/new-project/drive-download/FIFA_World_Cup_Final")
OUT = os.path.dirname(os.path.abspath(__file__))
CHARTS = os.path.join(OUT, "charts")
CLEAN = os.path.join(OUT, "data_cleaned")
os.makedirs(CHARTS, exist_ok=True)
os.makedirs(CLEAN, exist_ok=True)

# ---------------------------------------------------------------- load/clean
TABLES = ["Goals", "Matches", "Participations", "Player_Appearances",
          "Players", "Squads", "Stadiums", "Team_Matches", "Teams",
          "Tournaments"]
raw, data, quality = {}, {}, []
for name in TABLES:
    df = pd.read_csv(os.path.join(BASE, name + ".csv"), low_memory=False)
    raw[name] = df
    d = df.copy()
    for c in d.select_dtypes(include="object").columns:      # trim spaces
        d[c] = d[c].astype("string").str.strip()
    dups = int(d.duplicated().sum())
    d = d.drop_duplicates().reset_index(drop=True)          # exact dup rows
    data[name] = d
    quality.append({"table": name, "rows_raw": len(df), "rows_clean": len(d),
                    "duplicate_rows_removed": dups,
                    "missing_cells_raw": int(df.isna().sum().sum())})
    d.to_csv(os.path.join(CLEAN, name + "_clean.csv"), index=False)
quality = pd.DataFrame(quality)

tournaments, matches, goals = data["Tournaments"], data["Matches"], data["Goals"]
teams, players = data["Teams"], data["Players"]
team_matches, appearances = data["Team_Matches"], data["Player_Appearances"]
team_name = dict(zip(teams.team_id, teams.team_name))

# normalise text case quirks found in the data
tournaments["host_country"] = tournaments["host_country"].replace(
    {"mexico": "Mexico"})
tournaments.loc[tournaments.year == 1966, "host_country"] = "England"  # missing
matches["stage_name"] = (matches["stage_name"].str.strip().str.lower()
                         .replace({"first stage": "group stage",
                                   "bronze final": "third-place match"}))
players["player_name"] = players["player_name"].str.title().replace(
    {"Erling Haaland": "Erling Haaland"})

matches["year"] = matches["tournament_id"].str.extract(r"(\d{4})").astype(int)
matches["total_goals"] = matches.home_team_score + matches.away_team_score
matches["home_team"] = matches.home_team_id.map(team_name)
matches["away_team"] = matches.away_team_id.map(team_name)
goals["year"] = goals["match_id"].str.extract(r"(\d{4})").astype(int)
goals["minute"] = goals["minute_label"].str.extract(r"(\d+)").astype(float)

# ------------------------------------------------------------- validation
assert len(matches) == 1068, len(matches)
assert matches.total_goals.sum() == len(goals) == 3028  # scores reconcile

# ---------------------------------------------------------------- insights
# titles (West Germany + Germany combined for the headline count)
titles = tournaments.winner.replace({"West Germany": "Germany"}).value_counts()
titles_df = titles.rename_axis("team").reset_index(name="titles")

per_tournament = (matches.groupby("year")
                  .agg(matches=("match_id", "count"),
                       goals=("total_goals", "sum"),
                       attendance=("attendance", "sum"))
                  .reset_index())
per_tournament["goals_per_match"] = (per_tournament.goals
                                     / per_tournament.matches).round(2)
per_tournament = per_tournament.merge(
    tournaments[["year", "host_country", "winner", "count_teams"]], on="year")

scorers = (goals[goals.own_goal == 0].groupby("player_id").size()
           .sort_values(ascending=False).rename("goals").reset_index()
           .merge(players[["player_id", "player_name"]], on="player_id"))
scorers_2026 = (goals[(goals.own_goal == 0) & (goals.year == 2026)]
                .groupby("player_id").size().sort_values(ascending=False)
                .rename("goals_2026").reset_index()
                .merge(players[["player_id", "player_name"]], on="player_id"))

tm = team_matches.copy()
tm["team"] = tm.team_id.map(team_name)
tm["year"] = tm.match_id.str.extract(r"(\d{4})").astype(int)
team_record = (tm.groupby("team")
               .agg(played=("match_id", "count"),
                    wins=("result", lambda s: (s == "Win").sum()),
                    draws=("result", lambda s: (s == "Draw").sum()),
                    losses=("result", lambda s: (s == "Loss").sum()),
                    goals_for=("goals_for", "sum"),
                    goals_against=("goals_against", "sum"))
               .reset_index())
team_record["goal_diff"] = team_record.goals_for - team_record.goals_against
team_record["win_pct"] = (100 * team_record.wins
                          / team_record.played).round(1)
team_record = team_record.sort_values(["wins", "goal_diff"],
                                      ascending=False).reset_index(drop=True)

egypt = tm[tm.team == "Egypt"].copy()
egypt_by_year = (egypt.groupby("year")
                 .agg(played=("match_id", "count"),
                      wins=("result", lambda s: (s == "Win").sum()),
                      draws=("result", lambda s: (s == "Draw").sum()),
                      losses=("result", lambda s: (s == "Loss").sum()),
                      goals_for=("goals_for", "sum"),
                      goals_against=("goals_against", "sum"))
                 .reset_index())
egypt_matches = matches[(matches.home_team == "Egypt")
                        | (matches.away_team == "Egypt")][
    ["year", "match_date", "stage_name", "home_team", "home_team_score",
     "away_team_score", "away_team"]].copy()

host_wins = tournaments[tournaments.apply(
    lambda r: str(r.winner).lower() in str(r.host_country).lower(), axis=1)]

minute_bins = pd.cut(goals.minute, [0, 15, 30, 45, 60, 75, 90, 130],
                     labels=["1-15", "16-30", "31-45", "46-60", "61-75",
                             "76-90", "90+"]).value_counts().sort_index()

att26 = matches[matches.year == 2026].attendance
final26 = matches[(matches.year == 2026)
                  & (matches.stage_name == "final")].iloc[0]

insights = {
    "tournaments": int(len(tournaments)),
    "matches": int(len(matches)),
    "goals": int(len(goals)),
    "goals_per_match_all_time": round(len(goals) / len(matches), 2),
    "teams_all_time": int(teams.shape[0]),
    "players_all_time": int(players.player_id.nunique()),
    "titles": titles.to_dict(),
    "top_scorer": {"name": scorers.iloc[0].player_name,
                   "goals": int(scorers.iloc[0].goals)},
    "second_scorer": {"name": scorers.iloc[1].player_name,
                      "goals": int(scorers.iloc[1].goals)},
    "top_scorer_2026": {"name": scorers_2026.iloc[0].player_name,
                        "goals": int(scorers_2026.iloc[0].goals_2026)},
    "winner_2026": tournaments.loc[tournaments.year == 2026, "winner"].iloc[0],
    "final_2026": (f"{final26.home_team} {int(final26.home_team_score)}-"
                   f"{int(final26.away_team_score)} {final26.away_team}"),
    "goals_2026": int(per_tournament.loc[per_tournament.year == 2026,
                                         "goals"].iloc[0]),
    "gpm_2026": float(per_tournament.loc[per_tournament.year == 2026,
                                         "goals_per_match"].iloc[0]),
    "attendance_2026_total": int(att26.sum()),
    "attendance_2026_avg": int(round(att26.mean())),
    "host_won_titles": host_wins[["year", "winner"]].values.tolist(),
    "penalty_goals": int((goals.penalty == 1).sum()),
    "own_goals": int((goals.own_goal == 1).sum()),
    "shootouts": int(matches.penalty_shootout.sum()),
    "extra_time_matches": int(matches.extra_time.sum()),
    "egypt": {
        "participations": sorted(egypt_by_year.year.tolist()),
        "played": int(len(egypt)),
        "wins": int((egypt.result == "Win").sum()),
        "draws": int((egypt.result == "Draw").sum()),
        "losses": int((egypt.result == "Loss").sum()),
        "goals_for": int(egypt.goals_for.sum()),
        "goals_against": int(egypt.goals_against.sum()),
    },
    "data_quality": quality.to_dict("records"),
}
with open(os.path.join(OUT, "output", "insights.json"), "w",
          encoding="utf-8") as f:
    json.dump(insights, f, ensure_ascii=False, indent=2, default=str)

# ------------------------------------------------------------------- excel
with pd.ExcelWriter(os.path.join(OUT, "output",
                                 "FIFA_World_Cup_Analysis.xlsx"),
                    engine="openpyxl") as xl:
    per_tournament.to_excel(xl, "Per Tournament", index=False)
    titles_df.to_excel(xl, "Titles", index=False)
    scorers.head(25)[["player_name", "goals"]].to_excel(
        xl, "Top Scorers All-Time", index=False)
    scorers_2026.head(15)[["player_name", "goals_2026"]].to_excel(
        xl, "Top Scorers 2026", index=False)
    team_record.to_excel(xl, "Team Records", index=False)
    egypt_by_year.to_excel(xl, "Egypt By Year", index=False)
    egypt_matches.to_excel(xl, "Egypt Matches", index=False)
    minute_bins.rename_axis("minute_range").reset_index(name="goals").to_excel(
        xl, "Goals By Minute", index=False)
    quality.to_excel(xl, "Data Quality", index=False)

# ------------------------------------------------------------------ charts
BG, PANEL, GOLD, GREEN, WHITE, GREY = ("#0B3D2E", "#11503C", "#F2C14E",
                                       "#2ECC71", "#FFFFFF", "#C9D6CF")
plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": WHITE,
                     "axes.edgecolor": GREY, "axes.labelcolor": WHITE,
                     "xtick.color": GREY, "ytick.color": GREY,
                     "axes.titlesize": 15, "axes.titleweight": "bold"})


def canvas(title, subtitle):
    fig = plt.figure(figsize=(16, 9), facecolor=BG)
    fig.text(0.04, 0.94, title, fontsize=27, fontweight="bold", color=WHITE)
    fig.text(0.04, 0.905, subtitle, fontsize=14, color=GOLD)
    fig.text(0.04, 0.025, "Data: FIFA World Cup 1930-2026  |  "
             "Analysis by Zeiad Tarek (Python · SQL · Excel · Power BI)",
             fontsize=11, color=GREY)
    return fig


def kpi(fig, x, y, value, label, w=0.20):
    ax = fig.add_axes([x, y, w, 0.13]); ax.axis("off")
    ax.add_patch(FancyBboxPatch((0, 0), 1, 1, boxstyle="round,pad=0.02",
                                fc=PANEL, ec=GOLD, lw=1.2,
                                transform=ax.transAxes))
    ax.text(0.5, 0.62, value, ha="center", va="center", fontsize=25,
            fontweight="bold", color=GOLD, transform=ax.transAxes)
    ax.text(0.5, 0.24, label, ha="center", va="center", fontsize=12,
            color=WHITE, transform=ax.transAxes)


def style_ax(ax, title):
    ax.set_facecolor(PANEL); ax.set_title(title, loc="left", color=WHITE)
    for s in ["top", "right"]:
        ax.spines[s].set_visible(False)
    ax.grid(axis="x", color=GREY, alpha=0.25); ax.set_axisbelow(True)


# 1 — overview
fig = canvas("FIFA World Cup 1930-2026: The Big Picture",
             "23 tournaments · 96 years of football history in numbers")
kpi(fig, 0.04, 0.74, "1,068", "Matches played")
kpi(fig, 0.27, 0.74, "3,028", "Goals scored")
kpi(fig, 0.50, 0.74, "2.84", "Goals per match")
kpi(fig, 0.73, 0.74, "90", "National teams")
ax = fig.add_axes([0.05, 0.12, 0.42, 0.52]); style_ax(ax, "World Cup titles by team")
t = titles.head(8).iloc[::-1]
ax.barh(t.index, t.values, color=[GOLD if v == t.max() else GREEN
                                  for v in t.values])
for i, v in enumerate(t.values):
    ax.text(v + 0.08, i, str(v), va="center", fontweight="bold", color=WHITE)
ax.set_xlim(0, 5.8)
ax2 = fig.add_axes([0.56, 0.12, 0.40, 0.52])
style_ax(ax2, "Goals per match by tournament")
ax2.grid(axis="y", color=GREY, alpha=0.25)
ax2.plot(per_tournament.year, per_tournament.goals_per_match, color=GOLD,
         lw=2.5, marker="o", ms=4)
ax2.fill_between(per_tournament.year, per_tournament.goals_per_match,
                 color=GREEN, alpha=0.25)
peak = per_tournament.loc[per_tournament.goals_per_match.idxmax()]
ax2.annotate(f"Peak {int(peak.year)}: {peak.goals_per_match}",
             (peak.year, peak.goals_per_match), xytext=(8, 8),
             textcoords="offset points", color=WHITE, fontsize=11)
ax2.annotate("2026: 2.96", (2026, 2.96), xytext=(-62, 10),
             textcoords="offset points", color=GOLD, fontsize=11,
             fontweight="bold")
fig.savefig(f"{CHARTS}/01_overview.png", dpi=150, facecolor=BG); plt.close(fig)

# 2 — scorers
fig = canvas("The Greatest Goalscorers in World Cup History",
             "Mbappé (22) overtakes Messi (21) after the 2026 tournament")
top = scorers.head(10).iloc[::-1]
ax = fig.add_axes([0.16, 0.12, 0.38, 0.72])
style_ax(ax, "All-time top scorers (excl. own goals)")
ax.barh(top.player_name, top.goals,
        color=[GOLD if v >= 21 else GREEN for v in top.goals])
for i, v in enumerate(top.goals):
    ax.text(v + 0.3, i, str(v), va="center", fontweight="bold", color=WHITE)
ax.set_xlim(0, 25)
ax2 = fig.add_axes([0.63, 0.12, 0.33, 0.72])
style_ax(ax2, "When are goals scored? (minute of goal)")
ax2.bar(minute_bins.index, minute_bins.values,
        color=[GOLD if i == 5 else GREEN for i in range(len(minute_bins))])
for i, v in enumerate(minute_bins.values):
    ax2.text(i, v + 12, str(v), ha="center", fontweight="bold", color=WHITE)
ax2.set_ylim(0, 760)
fig.text(0.63, 0.885, "Most goals arrive late: 660 in minutes 76-90",
         fontsize=12, color=GREY)
fig.savefig(f"{CHARTS}/02_top_scorers.png", dpi=150, facecolor=BG)
plt.close(fig)

# 3 — Egypt
fig = canvas("Egypt at the World Cup: A Historic 2026",
             "First-ever World Cup win and a Round-of-16 run in 2026")
kpi(fig, 0.04, 0.74, "4", "Participations")
kpi(fig, 0.27, 0.74, "12", "Matches played")
kpi(fig, 0.50, 0.74, "13", "Goals scored")
kpi(fig, 0.73, 0.74, "R16", "Best finish (2026)")
ax = fig.add_axes([0.06, 0.14, 0.40, 0.48])
style_ax(ax, "Egypt results by tournament (W-D-L)")
yrs = egypt_by_year.year.astype(str)
ax.bar(yrs, egypt_by_year.wins, color=GREEN, label="Wins")
ax.bar(yrs, egypt_by_year.draws, bottom=egypt_by_year.wins, color=GOLD,
       label="Draws")
ax.bar(yrs, egypt_by_year.losses,
       bottom=egypt_by_year.wins + egypt_by_year.draws, color="#E4572E",
       label="Losses")
ax.legend(facecolor=PANEL, labelcolor=WHITE, frameon=False, loc="upper left")
ax2 = fig.add_axes([0.54, 0.14, 0.42, 0.48]); ax2.axis("off")
ax2.set_title("Egypt's 2026 journey", loc="left", color=WHITE)
journey = ["Belgium 1-1 Egypt  (group stage)",
           "New Zealand 1-3 Egypt  — first World Cup win ever",
           "Egypt 1-1 Iran  (group stage)",
           "Australia 1-1 Egypt  — Egypt win 4-2 on penalties (R32)",
           "Argentina 3-2 Egypt  (Round of 16)"]
for i, line in enumerate(journey):
    ax2.text(0.02, 0.88 - i * 0.19, "•  " + line, fontsize=13.5,
             color=GOLD if i in (1, 3) else WHITE, va="center",
             fontweight="bold" if i in (1, 3) else "normal")
fig.savefig(f"{CHARTS}/03_egypt.png", dpi=150, facecolor=BG); plt.close(fig)

# 4 — 2026 edition
fig = canvas("World Cup 2026 in Numbers",
             "The biggest edition ever: 48 teams, 104 matches, Spain champions")
kpi(fig, 0.04, 0.74, "308", "Goals in 2026")
kpi(fig, 0.27, 0.74, "2.96", "Goals per match")
kpi(fig, 0.50, 0.74, "6.81M", "Total attendance")
kpi(fig, 0.73, 0.74, "65,490", "Avg. attendance")
ax = fig.add_axes([0.06, 0.14, 0.40, 0.48])
style_ax(ax, "Goals by tournament (last 8 editions)")
last8 = per_tournament.tail(8)
ax.bar(last8.year.astype(str), last8.goals,
       color=[GOLD if y == 2026 else GREEN for y in last8.year])
for i, v in enumerate(last8.goals):
    ax.text(i, v + 6, str(v), ha="center", fontweight="bold", color=WHITE)
ax.set_ylim(0, 345)
ax2 = fig.add_axes([0.56, 0.14, 0.38, 0.48])
style_ax(ax2, "Top scorers — 2026")
t26 = scorers_2026.head(6).iloc[::-1]
ax2.barh(t26.player_name, t26.goals_2026,
         color=[GOLD if v == t26.goals_2026.max() else GREEN
                for v in t26.goals_2026])
for i, v in enumerate(t26.goals_2026):
    ax2.text(v + 0.15, i, str(v), va="center", fontweight="bold", color=WHITE)
ax2.set_xlim(0, 11.5)
fig.text(0.56, 0.665, "Final: Spain 1-0 Argentina (after extra time)",
         fontsize=12.5, color=GREY)
fig.savefig(f"{CHARTS}/04_world_cup_2026.png", dpi=150, facecolor=BG)
plt.close(fig)

print(json.dumps(insights, ensure_ascii=False, indent=1, default=str))
print("Done:", os.listdir(CHARTS))
