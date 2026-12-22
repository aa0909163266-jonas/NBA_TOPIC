import pandas as pd
import numpy as np
from nba_api.stats.endpoints import leaguegamefinder, playbyplayv3, shotchartdetail
from nba_api.stats.static import teams

# =====================================================================
# [學術解析] run_check: 資料型別與綱要 (Schema) 檢查模組
# 目的：使用 Pandas 的 DataFrame.columns 屬性，列印出結構化表格的特徵欄位，
#       用於除錯 (Debugging) 確保資料清理步驟沒有遺失關鍵變數。
# =====================================================================
def run_check():
    print("文字直播欄位：", pd.read_csv("warriors_game_test.csv").columns.tolist())
    print("幾何空間欄位：", pd.read_csv("warriors_shots_with_zones.csv").columns.tolist())

# =====================================================================
# [學術解析] run_test_nba_api: RESTful API 端點連通性測試 (文字轉播)
# 目的：透過向遠端伺服器發送單次 HTTP 請求，驗證網路連通性與 API 接口穩定度。
# 邏輯：展示了 List Comprehension (串列生成式) 以及 Try-Except 例外處理的高級語法。
# =====================================================================
def run_test_nba_api():
    print("正在尋找金州勇士隊的 Team ID...")
    
    # [靜態資料庫調用] 從本地靜態函式庫中取得 NBA 30 支球隊的雜湊表 (Hash Table)
    nba_teams = teams.get_teams()
    
    # [串列生成式 (List Comprehension)]
    # 這是 Python 語言中極具表達力的函數式程式設計 (Functional Programming) 語法。
    # 它的等價數學集合表示法為： { team ∈ nba_teams | team['abbreviation'] == 'GSW' }
    # 最後的 [0] 提取該單元素集合中的唯一解。
    warriors = [team for team in nba_teams if team['abbreviation'] == 'GSW'][0]
    warriors_id = warriors['id']
    print(f"成功找到！勇士隊的 Team ID 是: {warriors_id}\n")
    
    # [例外處理機制 (Exception Handling)]
    # 使用 try-catch 結構。在分散式系統或爬蟲應用中，網路斷線與 403 Forbidden 是常態。
    # 此結構能確保在遇到 OSError 或 JSONDecodeError 時，程式流程 (Control Flow) 得以優雅地(gracefully)跳出，而非直接崩潰 (Crash)。
    try:
        pbp = playbyplayv3.PlayByPlayV3(game_id='0022100414')
        pbp_df = pbp.get_data_frames()[0]
    
        print("\n--- 成功抓取數據！以下為前 10 筆事件試閱 ---")
        # [多維度切片 (Multi-dimensional Slicing)] 只選取特定的特徵子集 (Feature Subset) 並顯示前 10 筆觀測值
        print(pbp_df[['period', 'clock', 'actionType', 'description']].head(10))
        pbp_df.to_csv("warriors_game_test.csv", index=False)
    
    except Exception as e:
        print(f"抓取失敗，錯誤訊息：{e}")

# =====================================================================
# [學術解析] run_test_shot_chart: RESTful API 端點連通性測試 (投籃空間)
# 目的：測試 ShotChartDetail 端點，確保能獲取帶有 (LOC_X, LOC_Y) 歐幾里得座標的連續幾何數據。
# =====================================================================
def run_test_shot_chart():
    print("正在抓取勇士隊的投籃幾何坐標數據...")
    try:
        # [API 參數化設計 (Parameterization)]
        # 透過指定 context_measure_simple='FGA'，指示伺服器過濾掉罰球 (FTA) 或失誤，
        # 只回傳 Field Goal Attempts (包含命中與未命中的所有出手事件)。
        shot_chart = shotchartdetail.ShotChartDetail(
            team_id=1610612744,
            player_id=0,  
            season_nullable='2021-22',
            season_type_all_star='Regular Season',
            context_measure_simple='FGA'  
        )
        shot_df = shot_chart.get_data_frames()[0]
        print("\n--- 成功抓取幾何數據！ ---")
        print(shot_df[['PLAYER_NAME', 'EVENT_TYPE', 'LOC_X', 'LOC_Y', 'SHOT_ZONE_AREA']].head())
        shot_df.to_csv("warriors_shots.csv", index=False)
    
    except Exception as e:
        print(f"抓取失敗：{e}")

# =====================================================================
# [學術解析] run_frequency_correlation_test: 傳球頻率與進攻期望關聯度檢定模組
# 目的：檢定單場戰術傳球/助攻頻率 (Passing & Assist Frequency) 與全隊得分 (PTS) 之關聯程度。
# 產出：皮爾森相關係數 (Pearson r)、p-value 統計顯著性與樣本數 N。
# =====================================================================
def run_frequency_correlation_test(db_name="nba_master.db", season_id="22023"):
    import sqlite3
    from scipy import stats
    
    print("\n=======================================================")
    print(f"[STATISTICAL HYPOTHESIS TEST] Passing Frequency vs PTS (Season: {season_id})")
    print("=======================================================")
    teams = ['nuggets', 'warriors', 'celtics']
    
    try:
        with sqlite3.connect(db_name) as conn:
            for team in teams:
                try:
                    game_ids = pd.read_sql(f"SELECT GAME_ID, PTS FROM {team}_{season_id}_game_ids", conn)
                    game_ids['GAME_ID'] = game_ids['GAME_ID'].astype(str)
                    pbp = pd.read_sql(f"SELECT gameId, actionType, description FROM {team}_{season_id}_pbp", conn)
                    pbp['gameId'] = pbp['gameId'].astype(str)
                    
                    # 計算單場助攻傳導頻率
                    ast_per_game = pbp[pbp['description'].str.contains('AST', na=False)].groupby('gameId').size().rename('Assists')
                    merged = game_ids.merge(ast_per_game, left_on='GAME_ID', right_index=True)
                    
                    r, p_val = stats.pearsonr(merged['Assists'], merged['PTS'])
                    sig = "(p < 0.001 ***)" if p_val < 0.001 else f"(p = {p_val:.4f})"
                    print(f"[{team.upper()}] N = {len(merged)} games | Pearson r = {r:+.4f} | p-value = {p_val:.4e} {sig}")
                except Exception as e:
                    print(f"[{team.upper()}] Error: {e}")
    except Exception as e:
        print(f"DB Error: {e}")

# =====================================================================
# [學術解析] run_model_validation_experiment: 時間序列劃分與基準模型驗證模組
# 目的：使用前 60 場比賽建構模型，後 22 場比賽 (Test Set) 進行預測，
#       並與 Baseline 1 (球員歷史命中率) 及 Baseline 2 (球隊歷史平均得分) 比較 MAE 與 RMSE。
# =====================================================================
def run_model_validation_experiment(db_name="nba_master.db", season_id="22023"):
    import sqlite3
    print("\n=======================================================")
    print(f"[MODEL VALIDATION EXPERIMENT] Train (60 games) vs Test (22 games)")
    print("=======================================================")
    teams = ['nuggets', 'warriors', 'celtics']
    
    try:
        with sqlite3.connect(db_name) as conn:
            for team in teams:
                game_ids_df = pd.read_sql(f"SELECT GAME_ID FROM {team}_{season_id}_game_ids ORDER BY GAME_DATE", conn)
                game_ids = game_ids_df['GAME_ID'].astype(str).tolist()
                
                train_games = set(game_ids[:60])
                test_games = set(game_ids[60:])
                
                shots = pd.read_sql(f"SELECT GAME_ID, PLAYER_NAME, SHOT_MADE_FLAG, SHOT_TYPE, SHOT_ZONE FROM {team}_{season_id}_shots_with_zones", conn)
                shots['GAME_ID'] = shots['GAME_ID'].astype(str)
                shots['Pts_Value'] = np.where(shots['SHOT_TYPE'].str.contains('3'), 3, 2)
                shots['Actual_Pts'] = shots['SHOT_MADE_FLAG'] * shots['Pts_Value']
                
                train_shots = shots[shots['GAME_ID'].isin(train_games)].copy()
                test_shots = shots[shots['GAME_ID'].isin(test_games)].copy()
                
                team_mean_pts = train_shots['Actual_Pts'].mean()
                player_ev = train_shots.groupby('PLAYER_NAME')['Actual_Pts'].mean().to_dict()
                train_zone_ev = train_shots.groupby('SHOT_ZONE')['Actual_Pts'].mean().to_dict()
                
                y_true = test_shots['Actual_Pts'].values
                y_pred_base2 = np.full_like(y_true, team_mean_pts, dtype=float)
                y_pred_base1 = test_shots['PLAYER_NAME'].map(player_ev).fillna(team_mean_pts).values
                
                # [前瞻點估計 (Forward Point Prediction)]
                # 定義：各投籃回合之預測值為空間分區條件期望收益：
                # \hat{Y}_k \equiv g(Zone_k) = E[Points | Shot in Zone z_k]
                # 若少數罕見分區無訓練記錄，則回退至球員整體平均 Baseline 1
                mapped_zone = test_shots['SHOT_ZONE'].map(train_zone_ev)
                y_pred_model = np.where(mapped_zone.notnull(), mapped_zone.values, y_pred_base1)
                
                mae_base2 = np.mean(np.abs(y_true - y_pred_base2))
                mae_base1 = np.mean(np.abs(y_true - y_pred_base1))
                mae_model = np.mean(np.abs(y_true - y_pred_model))
                
                rmse_base2 = np.sqrt(np.mean((y_true - y_pred_base2)**2))
                rmse_base1 = np.sqrt(np.mean((y_true - y_pred_base1)**2))
                rmse_model = np.sqrt(np.mean((y_true - y_pred_model)**2))
                
                impr = (mae_base2 - mae_model) / mae_base2 * 100
                
                # Paired bootstrap (B=5,000) for 95% CI on MAE reduction vs Baseline 2
                rng = np.random.default_rng(42)
                abs_err_base2 = np.abs(y_true - y_pred_base2)
                abs_err_model = np.abs(y_true - y_pred_model)
                n_test = len(y_true)
                boot_idx = rng.integers(0, n_test, size=(5000, n_test))
                boot_base2 = abs_err_base2[boot_idx].mean(axis=1)
                boot_model = abs_err_model[boot_idx].mean(axis=1)
                boot_impr = (boot_base2 - boot_model) / boot_base2 * 100
                ci_low, ci_high = np.percentile(boot_impr, [2.5, 97.5])
                
                print(f"[{team.upper()}] Test Shots: {n_test} (22 games)")
                print(f"  Baseline 2 (Team PPP):    MAE = {mae_base2:.4f}, RMSE = {rmse_base2:.4f}")
                print(f"  Baseline 1 (Player FG%):  MAE = {mae_base1:.4f}, RMSE = {rmse_base1:.4f}")
                print(f"  Spatial ESV Model (Ours): MAE = {mae_model:.4f}, RMSE = {rmse_model:.4f}")
                print(f"  -> MAE Reduction: +{impr:.2f}% (95% Paired Bootstrap CI: [{ci_low:.2f}%, {ci_high:.2f}%])\n")
    except Exception as e:
        print(f"Validation Error: {e}")

# [主程式進入點 (Main Execution Block)]
if __name__ == '__main__':
    run_check()
    run_test_nba_api()
    run_test_shot_chart()
    run_frequency_correlation_test()
    run_model_validation_experiment()
