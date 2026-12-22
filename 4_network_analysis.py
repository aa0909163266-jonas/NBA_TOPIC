import itertools
import pandas as pd
import networkx as nx
import matplotlib.pyplot as plt
import sqlite3

DB_NAME = "nba_master.db"

# 基本場上位置角色對照 (G: 後衛, F: 鋒線, C: 中鋒, F/C: 鋒線/小球中鋒)
PLAYER_ROLES = {
    'Jamal Murray': 'G', 'Kentavious Caldwell-Pope': 'G', 'Reggie Jackson': 'G', 'Christian Braun': 'G', 'Collin Gillespie': 'G', 'Justin Holiday': 'G',
    'Aaron Gordon': 'F', 'Michael Porter Jr.': 'F', 'Peyton Watson': 'F', 'Julian Strawther': 'F',
    'Nikola Jokić': 'C', 'DeAndre Jordan': 'C', 'Zeke Nnaji': 'C',
    'Stephen Curry': 'G', 'Klay Thompson': 'G', 'Chris Paul': 'G', 'Brandin Podziemski': 'G', 'Gary Payton II': 'G', 'Moses Moody': 'G', 'Cory Joseph': 'G', 'Lester Quiñones': 'G',
    'Andrew Wiggins': 'F', 'Jonathan Kuminga': 'F', 'Gui Santos': 'F',
    'Draymond Green': 'F/C', 'Kevon Looney': 'C', 'Dario Saric': 'C', 'Trayce Jackson-Davis': 'C',
    'Derrick White': 'G', 'Jrue Holiday': 'G', 'Payton Pritchard': 'G', 'Jaden Springer': 'G', 'Dalano Banton': 'G',
    'Jayson Tatum': 'F', 'Jaylen Brown': 'F', 'Sam Hauser': 'F', 'Oshae Brissett': 'F', 'Svi Mykhailiuk': 'F',
    'Kristaps Porziņģis': 'C', 'Al Horford': 'C', 'Luke Kornet': 'C', 'Neemias Queta': 'C', 'Xavier Tillman': 'C'
}

def run_network_analysis(config):
    team_name = config['team_name']
    season_id = config['season_id_api']
    input_table = f"{team_name}_{season_id}_tactics_merged"
    
    print(f"🕸️ 啟動 {team_name.capitalize()} 戰術網路與圖論中心性分析...")
    
    try:
        with sqlite3.connect(DB_NAME) as conn:
            df = pd.read_sql(f"SELECT * FROM {input_table}", conn)
    except Exception:
        print(f"找不到資料表 {input_table}")
        return
        
    df = df[df['傳球者 (Passer)'] != df['終結者 (Shooter)']]
    pass_counts = df.groupby(['傳球者 (Passer)', '終結者 (Shooter)']).size().reset_index(name='Pass_Count')
    
    pass_counts = pass_counts[pass_counts['Pass_Count'] >= 15]
    
    G = nx.DiGraph()
    for _, row in pass_counts.iterrows():
        G.add_edge(row['傳球者 (Passer)'], row['終結者 (Shooter)'], weight=row['Pass_Count'])
        
    try:
        centrality = nx.pagerank(G, weight='weight')
    except Exception as e:
        print(f"計算中心性時發生錯誤: {e}")
        return
        
    centrality_df = pd.DataFrame(list(centrality.items()), columns=['球員 (Player)', '戰術樞紐指數 (Centrality)'])
    centrality_df = centrality_df.sort_values(by='戰術樞紐指數 (Centrality)', ascending=False)
    
    print("\n🏆 --- 球隊戰術樞紐 (PageRank Centrality) 排行榜 ---")
    print(centrality_df.head(10).to_string(index=False))
    
    # =====================================================================
    # [學術解析] 模型推薦陣容 (Model-Recommended Lineup)：受限精確枚舉 (Exact Enumeration)
    # 邏輯：
    # 1. 可用球員限制 (Availability)：自雙人共同在場時間篩選常規輪替核心名單 V_avail
    #    (最大共同在場分鐘數 >= 800；若資料不足則回退為全體雙人表球員)。
    # 2. 位置／角色限制 (Positional Constraints)：須滿足基本場上配置
    #    (至少 1 名後衛 G、至少 1 名鋒線 F、恰好 1 名中鋒/內線 C、後衛不超過 3 名)，
    #    且 5 人內所有 10 組雙人連線皆具備可觀測共同在場門檻 (MIN >= 100)。
    # 3. 精確枚舉 (Exact Enumeration)：在可行集合 F 內逐一枚舉求解成對 Per 36 Min 加總最大之組合。
    # =====================================================================
    synergy_table = f"{team_name}_{season_id}_duo_synergy"
    try:
        with sqlite3.connect(DB_NAME) as conn:
            synergy_df = pd.read_sql(f"SELECT * FROM {synergy_table}", conn)

        synergy_metric = '每36分鐘期望值 (Per 36 Min)' if '每36分鐘期望值 (Per 36 Min)' in synergy_df.columns else '總創造期望值'

        pair_score = {}
        for _, row in synergy_df.iterrows():
            key = tuple(sorted([row['傳球者 (Passer)'], row['終結者 (Shooter)']]))
            pair_score[key] = pair_score.get(key, 0.0) + float(row[synergy_metric])

        if '共同在場分鐘數 (MIN)' in synergy_df.columns:
            p_max_min = synergy_df.groupby('傳球者 (Passer)')['共同在場分鐘數 (MIN)'].max()
            avail_players = sorted(p_max_min[p_max_min >= 800].index.tolist())
            if len(avail_players) < 5:
                avail_players = sorted(set(synergy_df['傳球者 (Passer)']).union(set(synergy_df['終結者 (Shooter)'])))
        else:
            avail_players = sorted(set(synergy_df['傳球者 (Passer)']).union(set(synergy_df['終結者 (Shooter)'])))

        best_lineup, best_score = None, -1.0
        feasible_count = 0
        for comb in itertools.combinations(avail_players, 5):
            roles = [PLAYER_ROLES.get(p, 'F') for p in comb]
            n_g = sum(1 for r in roles if 'G' in r)
            n_f = sum(1 for r in roles if 'F' in r)
            n_c = sum(1 for r in roles if 'C' in r)
            # 位置限制：僅在球員皆具已知位置對照時套用嚴格 G/F/C 平衡
            has_roles = all(p in PLAYER_ROLES for p in comb)
            if has_roles and not (n_g >= 1 and n_f >= 1 and n_c == 1 and n_g <= 3):
                continue
            pairs = [tuple(sorted([u, v])) for u, v in itertools.combinations(comb, 2)]
            if not all(k in pair_score for k in pairs):
                continue
            feasible_count += 1
            score = sum(pair_score[k] for k in pairs)
            if score > best_score:
                best_score, best_lineup = score, comb

        if best_lineup:
            print(f"\n🚀 【模型推薦先發五人陣容 (Model-Recommended Lineup | Exact Enumeration, |F|={feasible_count})】")
            print("   推薦組合:", ", ".join(best_lineup))
            print(f"   成對協同加總分數 (Pairwise Per 36 Min Sum): {best_score:.2f}")
        else:
            print("\n⚠️ 在目前位置與共同在場門檻下查無滿足所有限制的五人組合。")
    except Exception:
        print("\n⚠️ 無法計算推薦陣容，資料庫缺少 synergy 資料表，請先確認步驟 8 已執行。")
    
    
    plt.figure(figsize=(14, 12))
    
    node_sizes = [centrality[node] * 6000 for node in G.nodes()]
    edges = G.edges()
    weights = [G[u][v]['weight'] / 15 for u, v in edges]
    
    pos = nx.spring_layout(G, k=1.2, seed=42)
    
    nx.draw_networkx_nodes(G, pos, node_size=node_sizes, node_color='gold', alpha=0.9, edgecolors='darkblue', linewidths=2)
    nx.draw_networkx_edges(G, pos, width=weights, edge_color='gray', alpha=0.5, arrowsize=20, connectionstyle="arc3,rad=0.15")
    nx.draw_networkx_labels(G, pos, font_size=11, font_family='sans-serif', font_weight='bold')
    
    plt.title(f"NBA {config['season_str_api']} {team_name.capitalize()} Passing Network & Tactical Hubs", fontsize=20, fontweight='bold')
    plt.axis('off')
    
    output_img = f"{team_name}_{season_id}_passing_network.png"
    plt.savefig(output_img, dpi=300, bbox_inches='tight')
    print(f"🖼️ 拓撲圖已儲存為 {output_img}")

if __name__ == "__main__":
    print("請使用 0_main_launcher.py 來執行此程式！")
