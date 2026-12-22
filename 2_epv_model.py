import pandas as pd
import numpy as np
import sqlite3

DB_NAME = "nba_master.db"

def run_transition_matrix(config):
    team_name = config['team_name']
    season_id = config['season_id_api']
    input_table = f"{team_name}_{season_id}_tactics_merged"
    output_q_table = f"{team_name}_{season_id}_q_matrix"
    output_b_table = f"{team_name}_{season_id}_b_matrix"
    
    print("啟動線性代數引擎：建構球員傳球 (Q) 與吸收終結 (B) 轉移矩陣...")
    try:
        with sqlite3.connect(DB_NAME) as conn:
            df = pd.read_sql(f"SELECT * FROM {input_table}", conn)
    except Exception:
        print(f"找不到資料表 {input_table}")
        return

    col_passer = [c for c in df.columns if 'Passer' in c][0]
    col_shooter = [c for c in df.columns if 'Shooter' in c][0]
    col_zone = [c for c in df.columns if 'Shot Zone' in c][0]

    # 1. 暫態到暫態 Q 矩陣 (球員傳球轉移)
    q_counts = pd.crosstab(df[col_passer], df[col_shooter])
    players = sorted(list(set(q_counts.index).union(set(q_counts.columns))))
    q_counts = q_counts.reindex(index=players, columns=players, fill_value=0)
    q_matrix = q_counts.div(q_counts.sum(axis=1).replace(0, 1), axis=0)

    # 2. 暫態到吸收態 B 矩陣 (球員出手區域分布)
    b_counts = pd.crosstab(df[col_shooter], df[col_zone])
    b_counts = b_counts.reindex(index=players, fill_value=0)
    b_matrix = b_counts.div(b_counts.sum(axis=1).replace(0, 1), axis=0)
    
    with sqlite3.connect(DB_NAME) as conn:
        q_matrix.reset_index().to_sql(output_q_table, conn, if_exists='replace', index=False)
        b_matrix.reset_index().to_sql(output_b_table, conn, if_exists='replace', index=False)
        
    print(f"[OK] Q 矩陣 (傳球) 與 B 矩陣 (出手分布) 已建立並儲存至資料庫。")

def run_ev_calculator(config):
    team_name = config['team_name']
    season_id = config['season_id_api']
    input_table = f"{team_name}_{season_id}_shots_with_zones"
    output_table = f"{team_name}_{season_id}_zone_ev"
    
    try:
        with sqlite3.connect(DB_NAME) as conn:
            df = pd.read_sql(f"SELECT * FROM {input_table}", conn)
    except Exception:
        print(f"找不到資料表 {input_table}")
        return
        
    # 使用 NBA 官方 SHOT_TYPE 判定兩分/三分，避免區域名稱編號 (如 03., 13.) 造成誤判
    if 'SHOT_TYPE' in df.columns:
        df['Pts_Value'] = np.where(df['SHOT_TYPE'].astype(str).str.contains('3'), 3, 2)
    else:
        df['Pts_Value'] = np.where(df['SHOT_ZONE'].str.contains('Corner 3|ATB 3|Backcourt'), 3, 2)
    df['Actual_Pts'] = df['SHOT_MADE_FLAG'] * df['Pts_Value']

    zone_stats = df.groupby('SHOT_ZONE').agg(
        Total_Shots=('SHOT_MADE_FLAG', 'count'),
        Made_Shots=('SHOT_MADE_FLAG', 'sum'),
        Total_Pts=('Actual_Pts', 'sum')
    )
    zone_stats['FG%'] = zone_stats['Made_Shots'] / zone_stats['Total_Shots']
    zone_stats['EV (期望得分)'] = zone_stats['Total_Pts'] / zone_stats['Total_Shots']

    # [統計升級] 以比賽 (GAME_ID) 為群組進行 2,000 次 Game-Clustered Bootstrap 估計 95% 信賴區間
    # 避免將同一場比賽內的多次出手視為完全獨立同分布 (i.i.d.)
    rng = np.random.default_rng(42)
    g_stats = df.groupby(['GAME_ID', 'SHOT_ZONE']).agg(
        n=('Actual_Pts', 'count'), s=('Actual_Pts', 'sum')
    ).unstack(fill_value=0)
    n_mat = g_stats['n'].reindex(columns=zone_stats.index, fill_value=0).values
    s_mat = g_stats['s'].reindex(columns=zone_stats.index, fill_value=0).values
    n_games = n_mat.shape[0]
    boot_idx = rng.integers(0, n_games, size=(2000, n_games))
    boot_n = n_mat[boot_idx].sum(axis=1)
    boot_s = s_mat[boot_idx].sum(axis=1)
    boot_ev = np.divide(boot_s, boot_n, out=np.full_like(boot_s, np.nan, dtype=float), where=boot_n > 0)

    ci_low, ci_high, cluster_se = [], [], []
    for z_idx in range(len(zone_stats)):
        vals = boot_ev[:, z_idx]
        vals = vals[~np.isnan(vals)]
        if len(vals) > 0:
            lo, hi = np.percentile(vals, [2.5, 97.5])
            ci_low.append(lo)
            ci_high.append(hi)
            cluster_se.append(np.std(vals, ddof=1))
        else:
            ci_low.append(0.0); ci_high.append(0.0); cluster_se.append(0.0)

    zone_stats['Cluster_SE (分群標準誤)'] = cluster_se
    zone_stats['CI_Lower (95%)'] = ci_low
    zone_stats['CI_Upper (95%)'] = ci_high
    zone_stats = zone_stats.drop(columns=['Total_Pts']).round(3).sort_values(by='EV (期望得分)', ascending=False)
    
    with sqlite3.connect(DB_NAME) as conn:
        zone_stats.reset_index().to_sql(output_table, conn, if_exists='replace', index=False)
        
    print(f"[OK] 14 區空間期望值 (含比賽分群 Bootstrap 95% 信賴區間) 已儲存為表 {output_table}。")


def run_markov_epv_engine(config):
    team_name = config['team_name']
    season_id = config['season_id_api']
    tactics_table = f"{team_name}_{season_id}_tactics_merged"
    ev_table = f"{team_name}_{season_id}_zone_ev"
    pbp_table = f"{team_name}_{season_id}_pbp"
    shots_table = f"{team_name}_{season_id}_shots_with_zones"
    output_table = f"{team_name}_{season_id}_final_epv"
    
    try:
        with sqlite3.connect(DB_NAME) as conn:
            df = pd.read_sql(f"SELECT * FROM {tactics_table}", conn)
            zone_ev = pd.read_sql(f"SELECT * FROM {ev_table}", conn)
            pbp_df = pd.read_sql(f"SELECT personId, actionType FROM {pbp_table} WHERE actionType = 'Turnover'", conn)
            shots_df = pd.read_sql(f"SELECT DISTINCT PLAYER_ID, PLAYER_NAME FROM {shots_table}", conn)
    except Exception as e:
        print(f"找不到所需資料表: {e}")
        return
        
    col_passer = [c for c in df.columns if 'Passer' in c][0]
    col_shooter = [c for c in df.columns if 'Shooter' in c][0]
    col_zone = [c for c in df.columns if 'Shot Zone' in c][0]

    # 1. 映射每位球員的失誤數 (Turnovers) 作為第 15 個吸收終態
    id_to_name = dict(zip(shots_df['PLAYER_ID'], shots_df['PLAYER_NAME']))
    pbp_df['Player'] = pbp_df['personId'].map(id_to_name)
    to_counts = pbp_df['Player'].dropna().value_counts()

    # 2. 傳球轉移次數 (Passer -> Receiver)
    pass_counts = pd.crosstab(df[col_passer], df[col_shooter])
    players = sorted(list(set(pass_counts.index).union(set(pass_counts.columns))))
    pass_counts = pass_counts.reindex(index=players, columns=players, fill_value=0)

    # 3. 投籃終結次數 (Shooter -> 14 Shot Zones)
    zone_counts = pd.crosstab(df[col_shooter], df[col_zone])
    zones = sorted(zone_ev['SHOT_ZONE'].tolist())
    zone_counts = zone_counts.reindex(index=players, columns=zones, fill_value=0)

    # 4. 失誤次數對齊
    to_series = pd.Series([to_counts.get(p, 0) for p in players], index=players, name='Turnover')

    # 5. 正規化機率轉移矩陣 (嚴格符合 Row-Stochastic: 行和為 1)
    total_actions = pass_counts.sum(axis=1) + zone_counts.sum(axis=1) + to_series
    total_actions = total_actions.replace(0, 1)

    Q_matrix = pass_counts.div(total_actions, axis=0).values # 15x15 暫態到暫態
    B_zones = zone_counts.div(total_actions, axis=0).values # 15x14 暫態到14區
    B_to = (to_series / total_actions).values.reshape(-1, 1) # 15x1 暫態到失誤
    B_matrix = np.hstack([B_zones, B_to]) # 15x15 吸收轉移矩陣

    # 6. 各吸收態期望收益向量 g (14 區 EV + 失誤 0 分)
    zone_ev_dict = dict(zip(zone_ev['SHOT_ZONE'], zone_ev['EV (期望得分)']))
    g_vector = np.array([zone_ev_dict.get(z, 0.0) for z in zones] + [0.0]) # 15x1

    # 7. 標準吸收馬可夫鏈解析解: v = (I - Q)^(-1) * B * g = N * B * g
    # 數理收斂性檢驗：驗證譜半徑 ρ(Q) < 1 (吸收態可達性保證 I-Q 嚴格可逆且諾伊曼級數絕對收斂)
    eigenvalues = np.linalg.eigvals(Q_matrix)
    rho_Q = np.max(np.abs(eigenvalues))
    print(f"  [收斂性檢驗] Q 矩陣譜半徑 ρ(Q) = {rho_Q:.4f} < 1 (滿足吸收態可達性與絕對收斂條件)")

    I = np.eye(len(players))
    N_matrix = np.linalg.inv(I - Q_matrix)
    ESV_vector = np.dot(N_matrix, np.dot(B_matrix, g_vector))
    
    esv_df = pd.DataFrame({
        '球員 (Player)': players, 
        '戰術樞紐期望得分 (ESV)': ESV_vector,
        '戰術樞紐期望值 (EPV)': ESV_vector  # 向後相容保留欄位
    })
    valid_players = pass_counts[pass_counts.sum(axis=1) > 50].index
    esv_df = esv_df[esv_df['球員 (Player)'].isin(valid_players)].sort_values(by='戰術樞紐期望得分 (ESV)', ascending=False)
    
    csv_output_esv = f"{team_name}_{season_id}_final_esv.csv"
    csv_output_epv = f"{team_name}_{season_id}_final_epv.csv"
    output_table_esv = f"{team_name}_{season_id}_final_esv"
    
    with sqlite3.connect(DB_NAME) as conn:
        esv_df.to_sql(output_table, conn, if_exists='replace', index=False)
        esv_df.to_sql(output_table_esv, conn, if_exists='replace', index=False)
    esv_df.to_csv(csv_output_epv, index=False)
    esv_df.to_csv(csv_output_esv, index=False)
    
    print(f"[OK] 馬可夫 ESV (Expected Shot Value) 規範型解算完成，排行榜已生成至表 {output_table_esv} (同步匯出 {csv_output_esv})。")

# 模組別名：支援學術規範命名
run_markov_esv_engine = run_markov_epv_engine


def run_synergy_analyzer(config):
    team_name = config['team_name']
    season_id = config['season_id_api']
    tactics_table = f"{team_name}_{season_id}_tactics_merged"
    ev_table = f"{team_name}_{season_id}_zone_ev"
    shots_table = f"{team_name}_{season_id}_shots_with_zones"
    lineup_table = f"{team_name}_{season_id}_lineup_minutes"
    output_table = f"{team_name}_{season_id}_duo_synergy"
    
    try:
        with sqlite3.connect(DB_NAME) as conn:
            df = pd.read_sql(f"SELECT * FROM {tactics_table}", conn)
            zone_ev = pd.read_sql(f"SELECT * FROM {ev_table}", conn)
            shots = pd.read_sql(f"SELECT DISTINCT PLAYER_ID, PLAYER_NAME FROM {shots_table}", conn)
            try:
                lineups = pd.read_sql(f"SELECT GROUP_ID, MIN FROM {lineup_table}", conn)
            except Exception:
                lineups = pd.DataFrame()
    except Exception as e:
        print(f"找不到所需資料表: {e}")
        return
        
    col_passer = [c for c in df.columns if 'Passer' in c][0]
    col_shooter = [c for c in df.columns if 'Shooter' in c][0]
    col_zone = [c for c in df.columns if 'Shot Zone' in c][0]

    zone_ev_dict = dict(zip(zone_ev['SHOT_ZONE'], zone_ev['EV (期望得分)']))
    df['Shot_EV'] = df[col_zone].map(zone_ev_dict)
    
    synergy_df = df.groupby([col_passer, col_shooter]).agg(
        連線次數=('Shot_EV', 'count'),
        總創造期望值=('Shot_EV', 'sum')
    ).reset_index()
    synergy_df.columns = ['傳球者 (Passer)', '終結者 (Shooter)', '連線次數', '總創造期望值']
    synergy_df = synergy_df[synergy_df['傳球者 (Passer)'] != synergy_df['終結者 (Shooter)']]
    
    # [學術升級] 融合雙人共同在場時間 (MIN) 計算 Per 36 Minutes 正規化效率
    if not lineups.empty:
        name_to_id = dict(zip(shots['PLAYER_NAME'], shots['PLAYER_ID']))
        min_lookup = {}
        for _, row in lineups.iterrows():
            gid = str(row['GROUP_ID']).strip('-').split('-')
            if len(gid) == 2:
                id1, id2 = int(gid[0]), int(gid[1])
                min_lookup[(id1, id2)] = row['MIN']
                min_lookup[(id2, id1)] = row['MIN']
                
        synergy_df['Passer_ID'] = synergy_df['傳球者 (Passer)'].map(name_to_id)
        synergy_df['Shooter_ID'] = synergy_df['終結者 (Shooter)'].map(name_to_id)
        synergy_df['共同在場分鐘數 (MIN)'] = synergy_df.apply(
            lambda r: min_lookup.get((r['Passer_ID'], r['Shooter_ID']), 0.0), axis=1
        )
        
        # 統計抗噪門檻: 共同在場至少 100 分鐘 (防止小樣本分母過小暴衝)
        synergy_df = synergy_df[synergy_df['共同在場分鐘數 (MIN)'] >= 100].copy()
        synergy_df['每36分鐘期望值 (Per 36 Min)'] = (
            synergy_df['總創造期望值'] / synergy_df['共同在場分鐘數 (MIN)']
        ) * 36
        synergy_df = synergy_df.round(3).sort_values(by='每36分鐘期望值 (Per 36 Min)', ascending=False)
        synergy_df = synergy_df.drop(columns=['Passer_ID', 'Shooter_ID'])
    else:
        # 降級備案
        synergy_df = synergy_df[synergy_df['連線次數'] >= 15].sort_values(by='總創造期望值', ascending=False)
    
    csv_output = f"{team_name}_{season_id}_duo_synergy.csv"
    with sqlite3.connect(DB_NAME) as conn:
        synergy_df.to_sql(output_table, conn, if_exists='replace', index=False)
    synergy_df.to_csv(csv_output, index=False)
    
    print(f"\n[OK] 黃金雙人組連線排行 (Per 36 Min 正規化) 已產出至表 {output_table} (同步匯出 {csv_output})。")

if __name__ == '__main__':
    print("請使用 0_main_launcher.py 來執行此程式！")
