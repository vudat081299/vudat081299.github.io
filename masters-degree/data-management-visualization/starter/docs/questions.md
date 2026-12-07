# Questions

The overall question and the four business questions (BQ) of this project.
Wording is copied verbatim from the team's Part 1 document (`EPL Part 1 Problem Statement.md`, sections 3 and 4)
and from the product wording in Vietnamese kept on the build page (`bqs[].q`, `bqs[].q_detail`). Do not edit it.
Column names in Part 1 (`FTHG`, `HY`, `xGH`, `ManagerStartDate`, `HomeAdvantageIndex` ...) are not in the file:
the columns below are the real Zenodo names (`docs/data-dictionary.md`).
Scope and what is not answered: `docs/scope.md`.

## Overall question

> "What patterns of anomaly, structural change, and statistical bias have shaped English Premier League performance
> across 26 seasons (2000 – 2026), and how did two exogenous shocks—VAR (2019) and the COVID-19 fanless season
> (2020/21)—alter those patterns?"

- Framed by Part 1 as a retrospective audit, not a forecasting problem.
- Conclusions are observations or associations, never causal claims.

## Summary

| BQ | Method | Grain of the main gold table | Gold tables |
|---|---|---|---|
| BQ-1 | robust z per season + MCD Mahalanobis + Benjamini-Hochberg | one match | `bq1_outliers_a`, `bq1_outliers_b`, `bq1_summary` |
| BQ-2 | ANOM for rates, per era, overdispersion-adjusted | referee x era x card type | `bq2_referee_anom`, `bq2_summary` |
| BQ-3 | two-sided tabular CUSUM + permutation base rate | team-season x match x signal | `bq3_cusum_path`, `bq3_alarms`, `bq3_manager_vs_change`, `bq3_summary` |
| BQ-4 | Wald SPRT on home wins among decisive matches | one SPRT run (a season or a window) | `bq4_sprt_runs`, `bq4_home_table`, `bq4_oc_asn`, `bq4_summary` |

Parameters: `README.md`, "Locked analysis plan", and `results/run_meta.json`. Grain and keys of every table:
`docs/data-model.md`.

## BQ-1 · Matches unusual on several dimensions at once

Part 1:

> BQ-1: Which individual matches are statistically anomalous across multiple performance dimensions simultaneously?

Product wording:

> Trận đấu nào bất thường về mặt thống kê trên nhiều khía cạnh cùng lúc?
>
> Thay vì chỉ tìm trận có nhiều bàn thắng nhất (ví dụ 7-0) hay nhiều thẻ phạt nhất, câu hỏi này đi tìm những trận đấu "lệch pha" toàn tập, vừa bùng nổ bàn thắng/cú sút (xG cao), vừa phạm lỗi dày đặc, vừa mưa thẻ phạt.

- Method: per-match totals of both teams; robust z within each season (median, 1.4826 MAD); MCD location and
  scatter; squared Mahalanobis d2, p from chi2; Benjamini-Hochberg q = 0.05. "Multi-axis" = flagged and
  abs(z) >= 2 on >= 3 axes. Module `pipelines/analytics/outliers.py`.
- Grain: input one match (`gold_staging.bq1_match_totals`); output one match per variant (`gold.bq1_outliers_a`).
- Columns: `HomeGoal`, `AwayGoal`, `HomeOnTargetShot`, `AwayOnTargetShot`, `HomeFoul`, `AwayFoul`, `HomeYellow`,
  `AwayYellow`, `HomeRed`, `AwayRed`; match identity and order from `Season`, `Year`, `Month`, `Day`, `Time`,
  `HomeTeam`, `AwayTeam`.
- `XGHome`, `XGAway`: variant B only, on seasons that pass DQ-301. None pass, so variant B is empty and the
  "xG cao" part is measured with shots on target (`docs/limitations.md` L-08).
- Who decides what: broadcasters and journalists (Part 1, section 2) pick matches for a "statistics of the round"
  segment; an analyst checks each flagged match against a match report before calling it an anomaly or a
  recording error (L-01).

## BQ-2 · Referees whose card rates differ from the league

Part 1:

> BQ-2: Do individual referees issue yellow and red cards at rates that differ significantly from the league group mean?

Product wording:

> Tỷ lệ rút thẻ vàng/đỏ của từng trọng tài có khác biệt đáng kể so với mức trung bình của cả giải đấu không?
>
> Lấy mức rút thẻ trung bình của toàn bộ trọng tài làm chuẩn, vẽ ra một "vùng an toàn" (Decision Intervals). Ông trọng tài nào nằm vọt lên trên vùng này là quá nghiêm khắc, nằm tụt xuống dưới là quá hiền/dễ dãi.

- Method: ANOM on O/E per referee, eras pre-VAR 2000-01..2018-19 and VAR 2019-20..2025-26, yellow and red
  separately; expected count from season league means; referees with >= 30 matches in the era; limits from
  simulated quantiles under a negative binomial with the fitted phi. Module `pipelines/analytics/anom.py`.
- Grain: input one match (`gold_staging.bq2_referee_cards`); output one referee x era x card type
  (`gold.bq2_referee_anom`); summary one era x card type (`gold.bq2_summary`).
- Columns: `Referee`, `HomeYellow`, `AwayYellow`, `HomeRed`, `AwayRed`, `Season` (era).
- `HomeFoul`/`AwayFoul`, listed by Part 1 for BQ-2, are not used: the question is about cards.
- Who decides what: the referees' governing body (PGMOB in Part 1) chooses which referees to review.
  A result means "more or fewer cards than the league in the same seasons", not bias (L-02).
  Referees are shown by letter, never by name.

## BQ-3 · When a team's form shifted, and manager changes

Part 1:

> BQ-3: At what exact point in the season or multi-season arc did a team's performance structurally shift—and was that shift associated with a managerial change?

Product wording:

> Tại thời điểm chính xác nào trong mùa giải, phong độ của một đội bóng thay đổi mang tính cấu trúc và sự thay đổi đó có trùng với lúc thay HLV không?
>
> Nhiều đội bóng sa sút từ từ (thua sát nút, sút kém hiệu quả dần) mà nhìn từng trận không thấy rõ. CUSUM cộng dồn các sai lệch nhỏ này lại để chỉ ra đúng vòng đấu (change-point) mà đội bóng bắt đầu "rơi tự do" hoặc "hồi sinh". Sau đó đối chiếu mốc thời gian đó với ngày bổ nhiệm HLV mới để xem "thay tướng có đổi vận" thật không.

- Method: two-sided tabular CUSUM on goal difference per team match, k = 0.5, h for ARL0 = 200; baseline from
  the previous season; change point within +/- 3 matches of a manager event = "coincides"; base rate by 5,000
  permutations. Module `pipelines/analytics/cusum.py`.
- Grain: input one team match (`gold_staging.bq3_team_signal`); outputs one team-season x monitored match x signal
  (`bq3_cusum_path`), one alarm (`bq3_alarms`), one manager event (`bq3_manager_vs_change`), one signal
  (`bq3_summary`).
- Columns DS-01: `HomeTeam`, `AwayTeam`, `HomeGoal`, `AwayGoal`, `Season`, `Year`, `Month`, `Day`, `Time`
  (match order by date, not `Round`; a team plays once a day).
- Columns DS-02 (Wikipedia "Managerial changes"): team, outgoing manager, manner of departure, date of vacancy,
  incoming manager, date of appointment. The file has no appointment date.
- `HomeManager`, `AwayManager` are used only for the cross-check DQ-201 (they change only at New Year).
- `XGHome`/`XGAway` (xG difference signal): dropped, no season passes DQ-301.
- Who decides what: a club's performance analysts (Part 1, section 2) judge whether a form shift lines up with a
  manager change. The answer is an association; a decline before a sacking is expected (L-03).

## BQ-4 · Home advantage, and the fanless season

Part 1:

> BQ-4: Is home advantage a statistically real effect—and did it collapse to chance level during the 2020/21 COVID fanless season?

Product wording:

> Lợi thế sân nhà có thực sự tồn tại về mặt thống kê không và nó có sụp đổ về mức may rủi (50-50) trong mùa giải COVID 2020/21 không có khán giả hay không?
>
> Thay vì đợi hết cả mùa giải 380 trận mới tổng kết, SPRT kiểm định tuần tự qua từng trận đấu: cộng dồn bằng chứng sau mỗi trận cho đến khi chạm ngưỡng kết luận (chấp nhận hay bác bỏ giả thuyết). Ta chạy thử nghiệm này tách biệt cho mùa COVID (Attendance = 0) và các mùa bình thường để xem mất khán giả thì đội chủ nhà mất lợi thế nhanh đến mức nào.

- Method: Wald SPRT on y = 1 home win, 0 away win, decisive matches only; H0 p = 0.5, H1 p = p1 (share of home
  wins among decisive matches 2000-01..2018-19); alpha 0.05, beta 0.10; boundaries checked after each match date;
  runs per season, for the closed-doors period, and for the whole restricted window. Module
  `pipelines/analytics/sprt.py`.
- Grain: input one decisive match; outputs one run (`bq4_sprt_runs`), one season (`bq4_home_table`), one value of p
  (`bq4_oc_asn`), one row of constants (`bq4_summary`).
- Columns: `Result`, `Season`, `Year`, `Month`, `Day`, `Time`. Crowd status comes from the date calendar
  (`pipelines/common/calendar.py`), not `Attendance` (L-07). `FTR` and `HomeAdvantageIndex` do not exist.
- Who decides what: Part 1 names no single user for BQ-4; it closes the story (Act 4). Club analysts and
  journalists use it to decide whether home advantage is a real effect to account for, and whether the
  closed-doors matches belong in a baseline. An H0 stop means "fits 0.5 better than p1 so far" (L-10).
