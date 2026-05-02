# Batter Hit Feature Analysis

Source file: `/Users/jameslyons/projects/mlb-model/reports/batter_hit_feature_table_latest.csv`

Features analyzed: 42

## Top Features by Absolute Correlation

| Feature | Sample Size | Non-null % | Corr | Abs Corr | Mean When Hit | Mean When No Hit | Gap |
|---|---:|---:|---:|---:|---:|---:|---:|
| is_bottom_4_batter | 381 | 100.0% | -0.1093 | 0.1093 | 0.3850 | 0.4940 | -0.1091 |
| is_top_5_batter | 381 | 100.0% | 0.1093 | 0.1093 | 0.6150 | 0.5060 | 0.1091 |
| batter_recent_xwoba_5game_std | 152 | 39.9% | -0.1085 | 0.1085 | 0.0265 | 0.0314 | -0.0049 |
| batter_recent_xwoba_3game_std | 152 | 39.9% | -0.1081 | 0.1081 | 0.0265 | 0.0314 | -0.0049 |
| matchup_batter_recent_vs_pitcher_split_xwoba_minus | 322 | 84.5% | 0.0881 | 0.0881 | 0.0110 | -0.0068 | 0.0178 |
| matchup_batter_recent_vs_pitcher_season_xwoba_times | 335 | 87.9% | 0.0879 | 0.0879 | 0.1010 | 0.0956 | 0.0054 |
| matchup_batter_recent_vs_pitcher_season_xwoba_plus | 335 | 87.9% | 0.0873 | 0.0873 | 0.6356 | 0.6184 | 0.0172 |
| matchup_batter_season_vs_pitcher_season_xwoba_plus | 335 | 87.9% | 0.0820 | 0.0820 | 0.6293 | 0.6213 | 0.0079 |
| matchup_batter_recent_vs_pitcher_split_xwoba_times | 322 | 84.5% | 0.0818 | 0.0818 | 0.1013 | 0.0963 | 0.0050 |
| matchup_batter_recent_vs_pitcher_season_xwoba_minus | 335 | 87.9% | 0.0787 | 0.0787 | 0.0147 | -0.0005 | 0.0153 |
| batter_recent_weighted_xwoba | 377 | 99.0% | 0.0785 | 0.0785 | 0.3221 | 0.3110 | 0.0111 |
| matchup_batter_season_vs_pitcher_season_xwoba_times | 335 | 87.9% | 0.0783 | 0.0783 | 0.0989 | 0.0966 | 0.0024 |
| batter_recent_xwoba_3game_avg | 377 | 99.0% | 0.0776 | 0.0776 | 0.3232 | 0.3089 | 0.0143 |
| batter_recent_xwoba_10game_avg | 377 | 99.0% | 0.0776 | 0.0776 | 0.3232 | 0.3089 | 0.0143 |
| batter_recent_xwoba_5game_avg | 377 | 99.0% | 0.0776 | 0.0776 | 0.3232 | 0.3089 | 0.0143 |
| matchup_batter_recent_vs_pitcher_split_xwoba_plus | 322 | 84.5% | 0.0756 | 0.0756 | 0.6364 | 0.6216 | 0.0149 |
| batter_last_7_games_xwoba | 377 | 99.0% | 0.0752 | 0.0752 | 0.3241 | 0.3098 | 0.0142 |
| batter_season_xwoba_trend_3_vs_10 | 377 | 99.0% | 0.0727 | 0.0727 | 0.0000 | -0.0000 | 0.0000 |
| matchup_batter_season_vs_pitcher_split_xwoba_minus | 322 | 84.5% | 0.0694 | 0.0694 | 0.0054 | -0.0026 | 0.0080 |
| batter_season_xwoba_before | 377 | 99.0% | 0.0629 | 0.0629 | 0.3185 | 0.3133 | 0.0053 |