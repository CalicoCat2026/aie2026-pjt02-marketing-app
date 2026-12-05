"""
講座LP マーケ数値管理 App (app/main.py)
東京大学松尾・岩澤研究室 AIエンジニアリング実践講座 2026 最終課題 (PJT02)
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import importlib
from datetime import datetime

try:
    from app import data_loader, data_updater, ai_insights, tab_guides
except ImportError:
    import data_loader
    import data_updater
    import ai_insights
    import tab_guides

importlib.reload(data_loader)
importlib.reload(data_updater)
importlib.reload(ai_insights)
importlib.reload(tab_guides)

# ページ設定
st.set_page_config(
    page_title="講座LP マーケ数値管理 App",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# スタイル調整
st.markdown("""
<style>
    .metric-box {
        background-color: #f8f9fa;
        border-radius: 8px;
        padding: 12px;
        border-left: 4px solid #1f77b4;
    }
    .alert-danger {
        color: #d9534f;
        font-weight: bold;
    }
    .alert-success {
        color: #5cb85c;
        font-weight: bold;
    }
</style>
""", unsafe_allow_html=True)

# データの読み込み (キャッシュで高速化)
@st.cache_data
def get_cached_data():
    return data_loader.load_all_data()

df_courses, df_ga4, df_ads, df_apps = get_cached_data()

# ==============================================================================
# メイン画面ヘッダー & タブ切り替え (サイドバー連動のため先に評価)
# ==============================================================================
TAB_OPTIONS = [
    "🎯 1. 目標進捗・ギャップ可視化 (M-3)",
    "📅 2. 前回募集回比較 (R-3)",
    "📊 3. 流入・時系列分析 (M-2 / 自由可視化)",
    "🔻 4. ファネル・転換率分析 (R-1)",
    "📢 5. 広告パフォーマンス (M-2 / CPA分析)",
    "🤖 6. AIインサイト要約 (O-2)",
    "🔄 7. データ管理・更新 (M-4 / R-2)",
]

if "active_tab" not in st.session_state or st.session_state["active_tab"] not in TAB_OPTIONS:
    st.session_state["active_tab"] = TAB_OPTIONS[0]

st.title("📈 講座LP マーケティング数値管理ダッシュボード")

selected_tab = st.segmented_control(
    "表示メニュー",
    options=TAB_OPTIONS,
    default=st.session_state["active_tab"],
    selection_mode="single",
    label_visibility="collapsed",
    key="tab_selector"
)
if selected_tab is not None:
    st.session_state["active_tab"] = selected_tab
active_tab = st.session_state["active_tab"]

# タブ別のサイドバー有効/無効ルール
enable_course = active_tab not in (TAB_OPTIONS[5], TAB_OPTIONS[6])
enable_term = active_tab in (TAB_OPTIONS[0], TAB_OPTIONS[1], TAB_OPTIONS[4])
enable_date = active_tab in (TAB_OPTIONS[2], TAB_OPTIONS[3], TAB_OPTIONS[4])

# ==============================================================================
# サイドバー: 共通フィルター & データ定義ヘルプ (タブに応じて自動制御)
# ==============================================================================
st.sidebar.title("🎛️ コントロールパネル")

# 1. 講座・募集回フィルター
course_list = ["すべての講座"] + sorted(df_courses["course_name"].unique().tolist())
selected_course = st.sidebar.selectbox(
    "対象講座を選択",
    course_list,
    disabled=not enable_course
)
if not enable_course:
    st.sidebar.caption("※ このタブでは講座絞り込みは使用しません")

if selected_course != "すべての講座":
    available_terms = df_courses[df_courses["course_name"] == selected_course]["term_id"].unique().tolist()
else:
    available_terms = []

term_disabled = (not enable_term) or (selected_course == "すべての講座")
term_options = ["すべての募集回"] + available_terms
selected_term = st.sidebar.selectbox(
    "募集回を選択",
    term_options,
    disabled=term_disabled
)
if term_disabled:
    selected_term = "すべての募集回"
    if not enable_term:
        st.sidebar.caption("※ このタブでは募集回絞り込みは使用しません")
    else:
        st.sidebar.caption("※ 対象講座を選ぶと募集回を指定できます")

# 2. 期間フィルター
min_date = df_ga4["date"].min().date()
max_date = df_ga4["date"].max().date()
date_range = st.sidebar.date_input(
    "分析期間を選択",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date,
    disabled=not enable_date
)
if not enable_date:
    st.sidebar.caption("※ このタブでは分析期間指定は使用しません")

start_date = date_range[0] if len(date_range) > 0 else min_date
end_date = date_range[1] if len(date_range) > 1 else max_date

# 3. データ定義ヘルプ (要件 3-①: READMEのプレビュー)
st.sidebar.markdown("---")
with st.sidebar.expander("📖 データ定義・説明 (READMEプレビュー)", expanded=False):
    readme_text = data_loader.load_data_readme()
    st.markdown(readme_text)

# 4. 使い方ガイド検索 (案A: 全タブ横断 / 現在のタブのみ)
st.sidebar.markdown("---")
st.sidebar.subheader("🔍 使い方ガイドを検索")
guide_query = st.sidebar.text_input(
    "キーワードで機能・手順を検索",
    placeholder="例: CSV, CPA, 保存, ファネル",
    key="guide_search_query"
)
guide_scope = st.sidebar.radio(
    "検索範囲",
    options=["すべてのタブ", "現在のタブのみ"],
    horizontal=True,
    key="guide_search_scope"
)
if guide_query.strip():
    matched_guides = tab_guides.search_guides(guide_query, active_tab, scope=guide_scope)
    if matched_guides:
        st.sidebar.success(f"{len(matched_guides)} 件見つかりました")
        for m in matched_guides:
            with st.sidebar.expander(f"{m['tab']}｜{m['section']}", expanded=True):
                st.caption(m["text"])
    else:
        st.sidebar.info("該当する使い方ガイドが見つかりませんでした。")

if enable_date:
    st.caption(f"データ集計基準日: 2026年10月31日 ｜ 選択期間: {start_date} 〜 {end_date}")
else:
    st.caption("データ集計基準日: 2026年10月31日")
st.markdown("---")

# ==============================================================================
# タブ 1: 目標進捗・ギャップ可視化 (要件 M-3)
# ==============================================================================
if active_tab == TAB_OPTIONS[0]:
    st.header("🎯 講座ごとの目標達成進捗・ペース判定")
    tab_guides.render_tab_guide(active_tab, guide_query)
    st.write("各講座の目標申込数に対する現在実績、進捗ペース、CPA、広告予算消化率を一覧で確認できます。")

    # サマリー集計
    summary_df = data_loader.calculate_course_summary(df_courses, df_apps, df_ads, current_date="2026-10-31")

    # フィルター適用 (講座・募集回)
    filtered_summary = summary_df
    if selected_course != "すべての講座":
        filtered_summary = filtered_summary[filtered_summary["course_name"] == selected_course]
    if selected_term != "すべての募集回":
        filtered_summary = filtered_summary[filtered_summary["term_id"] == selected_term]

    # 募集中講座のハイライトアラート
    recruiting_courses = filtered_summary[filtered_summary["status"] == "募集中"]
    if not recruiting_courses.empty:
        col_alert1, col_alert2 = st.columns(2)
        for idx, (_, row) in enumerate(recruiting_courses.iterrows()):
            with col_alert1 if idx % 2 == 0 else col_alert2:
                is_danger = "警告" in row["pace"] or "遅れ" in row["pace"]
                badge_color = "#d9534f" if is_danger else "#5cb85c"
                bg_color = "#fff2f2" if is_danger else "#f2faf2"
                st.markdown(f"""
                <div style="border: 2px solid {badge_color}; background-color: {bg_color}; border-radius: 8px; padding: 12px; margin-bottom: 10px;">
                    <h4 style="margin:0; color: {badge_color};">📢 {row['course_name']} ({row['term_id']}) ｜ {row['pace']}</h4>
                    <p style="margin: 6px 0 0 0; font-size: 0.95rem;">
                    <b>申込実績:</b> {row['total_applications']}件 / 目標 {row['target_applications']}件 (<b>達成率 {row['achievement_rate']}%</b>)<br>
                    <b>期間進捗:</b> 募集日数経過率 <b>{row['period_progress_rate']}%</b> (残り {row['remaining_days']}日)<br>
                    <b>獲得単価 (CPA):</b> 約 {int(row['cpa']):,}円 ｜ <b>広告費消化率:</b> {row['budget_usage_rate']}%
                    </p>
                </div>
                """, unsafe_allow_html=True)

    # 判定基準・根拠の明示（要件 M-3 対応）
    with st.expander("💡 【受注者提案】進捗ペース・アラート判定の基準と根拠（クリックで展開）", expanded=False):
        st.markdown("""
        本アプリでは、発注書要件（M-3）に基づき、運用の現場担当者が直感的に判断できるよう以下の **「進捗ペース判定基準」** を提案・採用しています。

        ##### 1. なぜ「達成率」だけでなく「期間経過率」とのギャップを見るのか（根拠）
        * 単に「達成率50%」であっても、募集開始直後なら「大幅な前倒し好調」であり、募集終了3日前なら「未達の危機」です。
        * そこで、**「募集期間の経過割合（日数ベース）」に対して「申込の達成割合」が先行しているか・遅れているか** を評価軸としています。
        * **計算式**: `ペース乖離度 (Gap) ＝ 目標達成率(%) － 募集期間経過率(%)`

        ##### 2. ペース判定のしきい値基準
        | 判定ラベル | 条件（ペース乖離度 Gap） | 状態と推奨アクション |
        | :--- | :--- | :--- |
        | 🟢 **好調 (前倒し)** | `Gap ≧ +5.0%` | 計画ペースを前倒しで達成中。広告効果が非常に高い状態です。 |
        | 🟢 **順調 (予定通り)** | `-5.0% ≦ Gap ＜ +5.0%` | 募集日数の進み具合とほぼ同じペースで申込が集まっています。 |
        | 🟡 **要注意 (やや遅れ)**| `-15.0% ≦ Gap ＜ -5.0%` | ペースが遅延傾向。追加の広告出稿やメルマガ配信の検討を推奨します。 |
        | 🔴 **警告 (大幅遅れ)** | `Gap ＜ -15.0%` | 目標に対して大幅に遅延。LP改修や広告ターゲットの見直しなど緊急対策が必要です。 |

        ##### 3. 獲得単価（CPA）の算出基準（要件 M-2 根拠）
        * **算出式**: `累計広告費用 (ads_daily.csv) ÷ システム確定申込数 (applications_daily.csv)`
        * **根拠**: GA4のコンバージョン数はCookie同意や計測漏れで実際より少なくカウントされるため、ビジネス投資対効果の正確な指標として「申込システムの確定実数」を採用しています。
        """)

    # 比較グラフ: 目標 vs 実績申込数

    fig_summary = go.Figure()
    fig_summary.add_trace(go.Bar(
        x=filtered_summary["term_id"],
        y=filtered_summary["target_applications"],
        name="目標申込数",
        marker_color="#b0bec5"
    ))
    fig_summary.add_trace(go.Bar(
        x=filtered_summary["term_id"],
        y=filtered_summary["total_applications"],
        name="実績申込数",
        marker_color="#1f77b4"
    ))
    fig_summary.update_layout(
        title="講座・募集回ごとの目標 vs 実績申込数（件）",
        barmode="group",
        height=380,
        margin=dict(l=20, r=20, t=40, b=20)
    )
    st.plotly_chart(fig_summary, use_container_width=True)

    # 詳細テーブル表示 (日本語ラベル対応: 要件 3-①)
    st.subheader("📋 講座別進捗サマリー一覧")
    display_summary = filtered_summary.copy()
    display_summary = display_summary.rename(columns={
        "course_name": "講座名",
        "term_id": "募集回ID",
        "status": "募集状態",
        "pace": "進捗ペース",
        "target_applications": "目標申込数",
        "total_applications": "実績申込数",
        "achievement_rate": "目標達成率(%)",
        "period_progress_rate": "期間経過率(%)",
        "cpa": "獲得単価 CPA(円)",
        "ad_budget_jpy": "広告予算(円)",
        "total_cost_jpy": "消化広告費(円)",
        "budget_usage_rate": "予算消化率(%)",
        "remaining_days": "残り日数"
    })
    
    cols_to_show = ["講座名", "募集回ID", "募集状態", "進捗ペース", "実績申込数", "目標申込数", "目標達成率(%)", "獲得単価 CPA(円)", "予算消化率(%)", "残り日数"]
    st.dataframe(display_summary[cols_to_show], use_container_width=True, hide_index=True)

    # 保存・コピペ対応 (CSVダウンロードボタン)
    csv_summary = display_summary[cols_to_show].to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        label="💾 この目標進捗テーブルをCSV保存 (Excel対応)",
        data=csv_summary,
        file_name=f"course_goal_summary_{datetime.now().strftime('%Y%m%d')}.csv",
        mime="text/csv",
        key="dl_summary"
    )

# ==============================================================================
# タブ 2: 前回募集回比較 (推奨要件 R-3)
# ==============================================================================
elif active_tab == TAB_OPTIONS[1]:
    st.header("📅 前回の募集回との比較分析 (R-3)")
    tab_guides.render_tab_guide(active_tab, guide_query)
    st.write("募集開始日からの「経過日数（Day 1, Day 2...）」を揃えて、同じ講座の前回の募集回や他講座の実績と申込数・目標達成率・CPAを比較できます。")

    all_term_ids = df_courses["term_id"].tolist()
    # デフォルト比較対象の決定
    if selected_course != "すべての講座":
        course_terms = df_courses[df_courses["course_name"] == selected_course].sort_values("recruitment_start")["term_id"].tolist()
        if selected_term != "すべての募集回" and selected_term in course_terms:
            default_comp_terms = course_terms
        elif len(course_terms) >= 2:
            default_comp_terms = course_terms
        else:
            # 同じ講座に過去回がない場合は、現在の回＋参考用に他講座の最新完了回を添えるか、単体表示
            default_comp_terms = course_terms
            st.info(f"ℹ️ 「{selected_course}」は現在のところ募集回が1つのみ（{course_terms[0]}）です。下の選択欄から他講座の募集回を追加するとベンチマーク比較ができます。")
    else:
        # 全体時は比較しやすい講座Aの2回分を初期選択
        default_comp_terms = ["A-2026A", "A-2026S"] if all(t in all_term_ids for t in ["A-2026A", "A-2026S"]) else all_term_ids[:2]

    term_label_map = {
        row["term_id"]: f"{row['course_name']} ({row['term_id']}｜{row['term_name']})"
        for _, row in df_courses.iterrows()
    }

    c_r3_1, c_r3_2 = st.columns([2, 1])
    with c_r3_1:
        selected_comp_terms = st.multiselect(
            "🔍 比較する募集回を選択（2つ以上選ぶと並べて比較できます）",
            options=all_term_ids,
            default=default_comp_terms,
            format_func=lambda t: term_label_map.get(t, t),
            key="comp_terms_select"
        )
    with c_r3_2:
        comp_metric = st.selectbox(
            "📈 比較する指標 (Y軸)",
            options=[
                ("achievement_rate", "目標達成率 (%)"),
                ("cumulative_applications", "累計申込数 (件)"),
                ("cumulative_cpa", "累計CPA・獲得単価 (円)"),
                ("applications", "日次申込数 (件)")
            ],
            format_func=lambda x: x[1],
            key="comp_metric_select"
        )[0]

    comp_df, common_max_day = data_loader.get_term_comparison_data(
        df_courses, df_apps, df_ads, selected_comp_terms, current_date="2026-10-31"
    )

    if not comp_df.empty and common_max_day > 0:
        # 同日時点の比較スライダー
        compare_day = st.slider(
            "📆 経過日数を揃えて比較する時点を選択 (Day N)",
            min_value=1,
            max_value=int(common_max_day),
            value=int(common_max_day),
            help="募集中の回と過去の回を公平に比較するため、共通してデータが存在する経過日数までスライダーで指定できます。",
            key="comp_day_slider"
        )

        # 指定経過日数時点での比較サマリー
        snap_df = comp_df[comp_df["elapsed_day"] == compare_day].copy()
        snap_df = snap_df.merge(
            df_courses[["term_id", "recruitment_start"]], on="term_id", how="left"
        ).sort_values("recruitment_start", ascending=False)

        # 2つ以上比較している場合、最新回 vs 1つ前の回 で差分メッセージを表示
        if len(snap_df) >= 2:
            latest_row = snap_df.iloc[0]
            prev_row = snap_df.iloc[1]
            app_diff = int(latest_row["cumulative_applications"] - prev_row["cumulative_applications"])
            rate_diff = round(float(latest_row["achievement_rate"] - prev_row["achievement_rate"]), 2)
            cpa_diff = int(latest_row["cumulative_cpa"] - prev_row["cumulative_cpa"])

            st.subheader(f"📌 Day {compare_day} 時点の比較判定（{latest_row['term_label']} vs {prev_row['term_label']}）")
            mc1, mc2, mc3 = st.columns(3)
            with mc1:
                st.metric(
                    f"累計申込数 ({latest_row['term_id']})",
                    f"{int(latest_row['cumulative_applications']):,} 件",
                    f"{app_diff:+,} 件 (前回同日比)"
                )
            with mc2:
                st.metric(
                    f"目標達成率 ({latest_row['term_id']})",
                    f"{latest_row['achievement_rate']}%",
                    f"{rate_diff:+.2f} pt (前回同日比)"
                )
            with mc3:
                st.metric(
                    f"累計CPA ({latest_row['term_id']})",
                    f"{int(latest_row['cumulative_cpa']):,} 円",
                    f"{cpa_diff:+,} 円 (前回同日比)",
                    delta_color="inverse"
                )

            if rate_diff >= 3.0:
                st.success(f"🟢 **判定: 好調** — Day {compare_day} 時点で、比較対象（{prev_row['term_id']}）より目標達成率が **+{rate_diff:.2f} pt** 上回っています。")
            elif rate_diff <= -3.0:
                st.error(f"🔴 **判定: 遅れ傾向** — Day {compare_day} 時点で、比較対象（{prev_row['term_id']}）より目標達成率が **{rate_diff:.2f} pt** 下回っています。追加施策の検討を推奨します。")
            else:
                st.info(f"🟡 **判定: 前回並み** — Day {compare_day} 時点で、比較対象（{prev_row['term_id']}）とほぼ同水準（{rate_diff:+.2f} pt）で推移しています。")

        # 経過日数での重ね合わせ折れ線グラフ
        comp_metric_labels = {
            "achievement_rate": "目標達成率 (%)",
            "cumulative_applications": "累計申込数 (件)",
            "cumulative_cpa": "累計CPA (円)",
            "applications": "日次申込数 (件)"
        }
        y_label = comp_metric_labels[comp_metric]
        fig_comp = px.line(
            comp_df,
            x="elapsed_day",
            y=comp_metric,
            color="term_label",
            title=f"募集開始からの経過日数別 {y_label} 比較",
            labels={"elapsed_day": "募集開始からの経過日数 (Day)", comp_metric: y_label, "term_label": "募集回"}
        )
        fig_comp.add_vline(
            x=compare_day,
            line_dash="dash",
            line_color="gray",
            annotation_text=f"比較時点: Day {compare_day}",
            annotation_position="top right"
        )
        fig_comp.update_layout(height=420, margin=dict(l=20, r=20, t=40, b=20), hovermode="x unified")
        st.plotly_chart(fig_comp, use_container_width=True)
        st.caption("💡 右上のカメラアイコンをクリックすると、この比較グラフをPNG画像として保存できます。")

        # 同日時点の比較サマリーテーブル & CSV保存
        st.subheader(f"📋 Day {compare_day} 時点の比較サマリー表")
        snap_table = snap_df[[
            "term_label", "elapsed_day", "target_applications",
            "cumulative_applications", "achievement_rate", "cumulative_cost_jpy", "cumulative_cpa"
        ]].rename(columns={
            "term_label": "講座・募集回",
            "elapsed_day": "経過日数(Day)",
            "target_applications": "目標申込数(件)",
            "cumulative_applications": "累計申込数(件)",
            "achievement_rate": "目標達成率(%)",
            "cumulative_cost_jpy": "累計広告費(円)",
            "cumulative_cpa": "累計CPA(円)"
        })
        st.dataframe(snap_table, use_container_width=True, hide_index=True)

        csv_comp = comp_df[[
            "term_label", "elapsed_day", "date", "applications",
            "cumulative_applications", "achievement_rate", "cost_jpy", "cumulative_cost_jpy", "cumulative_cpa"
        ]].rename(columns={
            "term_label": "講座・募集回",
            "elapsed_day": "経過日数",
            "date": "日付",
            "applications": "日次申込数",
            "cumulative_applications": "累計申込数",
            "achievement_rate": "目標達成率(%)",
            "cost_jpy": "日次広告費(円)",
            "cumulative_cost_jpy": "累計広告費(円)",
            "cumulative_cpa": "累計CPA(円)"
        }).to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            label="💾 経過日数別の全比較データをCSV保存 (Excel対応)",
            data=csv_comp,
            file_name=f"term_comparison_{datetime.now().strftime('%Y%m%d')}.csv",
            mime="text/csv",
            key="dl_comp"
        )
    else:
        st.info("比較対象の募集回を1つ以上選択してください。")

# ==============================================================================
# タブ 3: 流入・時系列分析 (要件 M-2 / 自由可視化 1-①)
# ==============================================================================
elif active_tab == TAB_OPTIONS[2]:
    st.header("📊 流入チャネル別のアクセス・キーイベント推移")
    tab_guides.render_tab_guide(active_tab, guide_query)
    st.write("GA4データを元に、流入経路ごとのアクセス数、申込フォーム遷移数、CVRの推移を自由度高く可視化します。")

    # 対応するLPパスの取得
    if selected_course != "すべての講座":
        selected_lp = df_courses[df_courses["course_name"] == selected_course]["landing_page"].iloc[0]
    else:
        selected_lp = "すべてのLP"

    # GA4時系列データの集計
    ga4_ts = data_loader.get_channel_timeseries(
        df_ga4,
        landing_page=selected_lp,
        start_date=str(start_date),
        end_date=str(end_date)
    )

    # 自由可視化コントロール (要件 1-①)
    c_ctrl1, c_ctrl2, c_ctrl3 = st.columns(3)
    with c_ctrl1:
        metric_choice = st.selectbox(
            "📈 表示する指標を選択 (Y軸)",
            options=[
                ("sessions", "セッション数（LP到達）"),
                ("keyEvents_form_start", "申込フォーム遷移数"),
                ("keyEvents_application_submit", "本申込数（GA4計測）"),
                ("cvr_form", "LP→フォーム遷移率 (%)"),
                ("cvr_form_to_submit", "フォーム→本申込完了率 (%)"),
                ("cvr_submit", "総合CVR：LP→申込完了 (%)")
            ],
            format_func=lambda x: x[1]
        )[0]
    with c_ctrl2:
        chart_type = st.selectbox("📊 グラフの種類を選択", ["折れ線グラフ (トレンド推移)", "積み上げ棒グラフ (チャネル内訳)"])
    with c_ctrl3:
        all_channels = ga4_ts["sessionDefaultChannelGroup"].unique().tolist()
        chosen_channels = st.multiselect("🔍 流入チャネルで絞り込み", all_channels, default=all_channels)

    # 選択チャネルでフィルタ
    plot_ga4 = ga4_ts[ga4_ts["sessionDefaultChannelGroup"].isin(chosen_channels)]

    if not plot_ga4.empty:
        metric_label = data_loader.get_label(metric_choice)
        if "折れ線" in chart_type:
            fig_ga4 = px.line(
                plot_ga4,
                x="date",
                y=metric_choice,
                color="sessionDefaultChannelGroup",
                title=f"{metric_label} の時系列推移 ({selected_course})",
                labels={"date": "日付", metric_choice: metric_label, "sessionDefaultChannelGroup": "流入チャネル"}
            )
        else:
            fig_ga4 = px.bar(
                plot_ga4,
                x="date",
                y=metric_choice,
                color="sessionDefaultChannelGroup",
                title=f"{metric_label} の日次内訳 ({selected_course})",
                labels={"date": "日付", metric_choice: metric_label, "sessionDefaultChannelGroup": "流入チャネル"}
            )
        fig_ga4.update_layout(height=420, margin=dict(l=20, r=20, t=40, b=20), hovermode="x unified")
        st.plotly_chart(fig_ga4, use_container_width=True)
        st.caption("💡 右上のカメラアイコンをクリックすると、このグラフを高画質PNG画像として保存できます。")

        # 集計データのテーブル表示
        st.subheader("📋 流入チャネル別 集計テーブル")
        table_ga4 = plot_ga4.rename(columns={
            "date": "日付",
            "sessionDefaultChannelGroup": "流入チャネル",
            "sessions": "セッション数",
            "totalUsers": "ユーザー数",
            "engagedSessions": "エンゲージメント数",
            "keyEvents_form_start": "フォーム遷移数",
            "keyEvents_application_submit": "本申込数(GA4)",
            "cvr_form": "LP→フォーム遷移率(%)",
            "cvr_form_to_submit": "フォーム→申込完了率(%)",
            "cvr_submit": "総合CVR(%)"
        })
        st.dataframe(table_ga4, use_container_width=True, hide_index=True)

        # 保存・コピペ対応 (CSVダウンロード)
        csv_ga4 = table_ga4.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            label="💾 表示中の流入時系列データをCSV保存",
            data=csv_ga4,
            file_name=f"channel_traffic_{selected_course}_{datetime.now().strftime('%Y%m%d')}.csv",
            mime="text/csv",
            key="dl_ga4"
        )
    else:
        st.info("条件に一致するデータがありません。期間やチャネルの選択を変更してください。")

# ==============================================================================
# タブ 4: ファネル・転換率分析 (推奨要件 R-1)
# ==============================================================================
elif active_tab == TAB_OPTIONS[3]:
    st.header("🔻 キーイベント別 ファネル・転換率分析 (R-1)")
    tab_guides.render_tab_guide(active_tab, guide_query)
    st.write("「LP到達 ➔ 申込フォーム遷移（申込ボタンクリック） ➔ 本申込完了」のステップごとの転換率と推移をチャネル別に分析します。")

    if selected_course != "すべての講座":
        selected_lp = df_courses[df_courses["course_name"] == selected_course]["landing_page"].iloc[0]
    else:
        selected_lp = "すべてのLP"

    ga4_ts = data_loader.get_channel_timeseries(
        df_ga4,
        landing_page=selected_lp,
        start_date=str(start_date),
        end_date=str(end_date)
    )

    # 対象チャネルの絞り込み
    funnel_channels_all = sorted(df_ga4["sessionDefaultChannelGroup"].unique().tolist())
    funnel_selected_channels = st.multiselect(
        "🔍 分析対象の流入チャネルを選択",
        options=funnel_channels_all,
        default=funnel_channels_all,
        key="funnel_channels"
    )

    overall_funnel, ch_funnel = data_loader.get_funnel_summary(
        df_ga4,
        landing_page=selected_lp,
        start_date=str(start_date),
        end_date=str(end_date),
        channels=funnel_selected_channels
    )

    if not overall_funnel.empty and not ch_funnel.empty:
        # 上段KPIカード: 3段階の総数と各段階の転換率
        s_count = int(overall_funnel.iloc[0]["count"])
        f_count = int(overall_funnel.iloc[1]["count"])
        a_count = int(overall_funnel.iloc[2]["count"])
        f_cvr = overall_funnel.iloc[1]["step_cvr"]
        a_cvr = overall_funnel.iloc[2]["step_cvr"]
        total_cvr = overall_funnel.iloc[2]["total_cvr"]

        fc1, fc2, fc3, fc4 = st.columns(4)
        with fc1:
            st.metric("1️⃣ LP到達 (セッション)", f"{s_count:,} 件")
        with fc2:
            st.metric("2️⃣ フォーム遷移", f"{f_count:,} 件", f"遷移率 {f_cvr}%")
        with fc3:
            st.metric("3️⃣ 本申込 (GA4計測)", f"{a_count:,} 件", f"完了率 {a_cvr}%")
        with fc4:
            st.metric("🎯 総合CVR (LP→本申込)", f"{total_cvr}%")

        st.info("ℹ️ **計測仕様の補足**: GA4の本申込数はCookie同意や計測漏れにより、申込システムの実数（`applications_daily.csv`）より少なく計測されます。チャネル間の比較・ボトルネック発見には本タブ（GA4）を活用し、目標進捗にはタブ1の確定実数を使用しています。")

        # 中段: 左＝全体ファネル図、右＝チャネル別転換率比較
        col_f1, col_f2 = st.columns(2)
        with col_f1:
            fig_funnel = go.Figure(go.Funnel(
                y=overall_funnel["stage"],
                x=overall_funnel["count"],
                textposition="inside",
                textinfo="value+percent initial+percent previous",
                marker={"color": ["#1f77b4", "#4fa3d1", "#2ca02c"]}
            ))
            fig_funnel.update_layout(
                title=f"全体コンバージョンファネル ({selected_course})",
                height=420,
                margin=dict(l=20, r=20, t=40, b=20)
            )
            st.plotly_chart(fig_funnel, use_container_width=True)

        with col_f2:
            ch_melted = ch_funnel.melt(
                id_vars=["sessionDefaultChannelGroup"],
                value_vars=["cvr_click_to_form", "cvr_form_to_submit", "overall_cvr"],
                var_name="指標",
                value_name="転換率(%)"
            )
            ch_melted["指標"] = ch_melted["指標"].map({
                "cvr_click_to_form": "LP→フォーム遷移率 (%)",
                "cvr_form_to_submit": "フォーム→申込完了率 (%)",
                "overall_cvr": "総合CVR (%)"
            })
            fig_ch_cvr = px.bar(
                ch_melted,
                x="sessionDefaultChannelGroup",
                y="転換率(%)",
                color="指標",
                barmode="group",
                title="流入チャネル別 ステップ転換率比較 (%)",
                labels={"sessionDefaultChannelGroup": "流入チャネル"}
            )
            fig_ch_cvr.update_layout(height=420, margin=dict(l=20, r=20, t=40, b=20))
            st.plotly_chart(fig_ch_cvr, use_container_width=True)

        # 下段: 転換率の時系列推移（日次・週次切り替え）
        st.subheader("📈 チャネル別 キーイベント転換率の推移")
        f_col1, f_col2 = st.columns(2)
        with f_col1:
            funnel_metric_ts = st.selectbox(
                "推移を見る転換率指標",
                options=[
                    ("cvr_form", "LP→フォーム遷移率 (%)"),
                    ("cvr_form_to_submit", "フォーム→本申込完了率 (%)"),
                    ("cvr_submit", "総合CVR：LP→申込完了 (%)")
                ],
                format_func=lambda x: x[1],
                key="funnel_metric_ts"
            )[0]
        with f_col2:
            agg_unit = st.radio("集計単位", ["日次", "週次"], horizontal=True, key="funnel_agg_unit")

        ts_funnel_df = ga4_ts[ga4_ts["sessionDefaultChannelGroup"].isin(funnel_selected_channels)].copy()
        if agg_unit == "週次" and not ts_funnel_df.empty:
            ts_funnel_df["week"] = ts_funnel_df["date"].dt.to_period("W").apply(lambda r: r.start_time)
            ts_funnel_df = ts_funnel_df.groupby(["week", "sessionDefaultChannelGroup"], as_index=False).agg({
                "sessions": "sum",
                "keyEvents_form_start": "sum",
                "keyEvents_application_submit": "sum"
            }).rename(columns={"week": "date"})
            ts_funnel_df["cvr_form"] = (
                (ts_funnel_df["keyEvents_form_start"] / ts_funnel_df["sessions"].replace(0, pd.NA)) * 100
            ).fillna(0.0).astype(float).round(2)
            ts_funnel_df["cvr_form_to_submit"] = (
                (ts_funnel_df["keyEvents_application_submit"] / ts_funnel_df["keyEvents_form_start"].replace(0, pd.NA)) * 100
            ).fillna(0.0).astype(float).round(2)
            ts_funnel_df["cvr_submit"] = (
                (ts_funnel_df["keyEvents_application_submit"] / ts_funnel_df["sessions"].replace(0, pd.NA)) * 100
            ).fillna(0.0).astype(float).round(2)

        if not ts_funnel_df.empty:
            funnel_metric_label = data_loader.get_label(funnel_metric_ts)
            fig_funnel_ts = px.line(
                ts_funnel_df,
                x="date",
                y=funnel_metric_ts,
                color="sessionDefaultChannelGroup",
                title=f"{funnel_metric_label} の{agg_unit}推移",
                labels={"date": "日付", funnel_metric_ts: funnel_metric_label, "sessionDefaultChannelGroup": "流入チャネル"}
            )
            fig_funnel_ts.update_layout(height=380, margin=dict(l=20, r=20, t=40, b=20), hovermode="x unified")
            st.plotly_chart(fig_funnel_ts, use_container_width=True)

        # チャネル別ファネル集計表 & CSV保存
        st.subheader("📋 チャネル別 ファネル集計サマリー")
        table_funnel = ch_funnel.rename(columns={
            "sessionDefaultChannelGroup": "流入チャネル",
            "sessions": "1. LP到達 (セッション数)",
            "keyEvents_form_start": "2. 申込フォーム遷移数",
            "keyEvents_application_submit": "3. 本申込数 (GA4計測)",
            "cvr_click_to_form": "LP→フォーム遷移率 (%)",
            "cvr_form_to_submit": "フォーム→申込完了率 (%)",
            "overall_cvr": "総合CVR (%)"
        })
        st.dataframe(table_funnel, use_container_width=True, hide_index=True)

        csv_funnel = table_funnel.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            label="💾 このファネル分析テーブルをCSV保存 (Excel対応)",
            data=csv_funnel,
            file_name=f"funnel_analysis_{selected_course}_{datetime.now().strftime('%Y%m%d')}.csv",
            mime="text/csv",
            key="dl_funnel"
        )
    else:
        st.info("選択された条件に一致するファネルデータがありません。")

# ==============================================================================
# タブ 5: 広告パフォーマンス (要件 M-2 / CPA分析)
# ==============================================================================
elif active_tab == TAB_OPTIONS[4]:
    st.header("📢 広告媒体別の実績と費用の推移")
    tab_guides.render_tab_guide(active_tab, guide_query)
    st.write("Google広告、Meta広告、X広告の費用、クリック数、媒体コンバージョン、CPAの推移を確認できます。")

    # 広告時系列データの集計（講座・募集回・期間すべてに対応）
    ads_ts = data_loader.get_ad_timeseries(
        df_ads,
        term_id=selected_term,
        term_ids=available_terms if (selected_course != "すべての講座" and selected_term == "すべての募集回") else None,
        start_date=str(start_date),
        end_date=str(end_date)
    )

    if not ads_ts.empty:
        col_ad1, col_ad2 = st.columns(2)
        with col_ad1:
            fig_cost = px.bar(
                ads_ts,
                x="date",
                y="cost_jpy",
                color="platform",
                title="日次 広告費用（円）の推移",
                labels={"date": "日付", "cost_jpy": "広告費用 (円)", "platform": "媒体"}
            )
            fig_cost.update_layout(height=380, margin=dict(l=20, r=20, t=40, b=20))
            st.plotly_chart(fig_cost, use_container_width=True)

        with col_ad2:
            fig_clicks = px.line(
                ads_ts,
                x="date",
                y="clicks",
                color="platform",
                title="日次 クリック数の推移",
                labels={"date": "日付", "clicks": "クリック数", "platform": "媒体"}
            )
            fig_clicks.update_layout(height=380, margin=dict(l=20, r=20, t=40, b=20))
            st.plotly_chart(fig_clicks, use_container_width=True)

        # 広告サマリーテーブル
        st.subheader("📋 広告媒体別 集計テーブル")
        table_ads = ads_ts.rename(columns={
            "date": "日付",
            "platform": "広告媒体",
            "impressions": "表示回数",
            "clicks": "クリック数",
            "cost_jpy": "費用(円)",
            "platform_conversions": "媒体CV数",
            "ctr": "CTR(%)",
            "cpc": "CPC(円)",
            "cpa": "媒体CPA(円)"
        })
        st.dataframe(table_ads, use_container_width=True, hide_index=True)

        # 保存・コピペ対応 (CSVダウンロード)
        csv_ads = table_ads.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            label="💾 表示中の広告実績データをCSV保存",
            data=csv_ads,
            file_name=f"ads_performance_{selected_term}_{datetime.now().strftime('%Y%m%d')}.csv",
            mime="text/csv",
            key="dl_ads"
        )
    else:
        st.info("選択された条件の広告データはありません。")

# ==============================================================================
# タブ 6: AIインサイト要約 (任意要件 O-2)
# ==============================================================================
elif active_tab == TAB_OPTIONS[5]:
    st.header("🤖 AI（Gemini）によるインサイト自動要約 (O-2)")
    tab_guides.render_tab_guide(active_tab, guide_query)
    st.write("前週比（直近7日 vs 前週7日）や目標対比、タブ1〜5の集計データをもとに、インサイト要約を生成・検証します。")

    summary_for_ai = data_loader.calculate_course_summary(df_courses, df_apps, df_ads, current_date="2026-10-31")
    payload = ai_insights.build_insight_payload(
        df_courses, df_ga4, df_ads, df_apps, summary_for_ai, current_date="2026-10-31"
    )

    def _render_verification_panel(target_text: str, ref_data: dict, panel_id: str) -> None:
        """要約と数値の食い違い検証パネルを共通描画する"""
        st.subheader("🔍 要約と数値の食い違い確認・検証（ハルシネーション対策）")
        verify_res = ai_insights.verify_insight_numbers(target_text, ref_data)
        vc1, vc2, vc3 = st.columns(3)
        with vc1:
            st.metric("要約内の数値抽出数", f"{verify_res['total_extracted']} 箇所")
        with vc2:
            st.metric("元データとの一致数", f"{verify_res['matched_count']} 箇所")
        with vc3:
            st.metric("数値整合率", f"{verify_res['match_rate_pct']}%")

        with st.expander("📖 数値の食い違いを防ぐ3つの確認方法と照合詳細（クリックで展開）", expanded=False):
            st.markdown("""
            本アプリでは、O-2要件の「要約が数値と食い違わないかの確認方法」として以下の3重チェックを実装しています：
            1. **Grounding（計算をLLMにさせない）**: Python（Pandas）で事前集計・検証済みの確定数値JSONのみをプロンプトに渡し、LLMによる足し算・割り算ミスを防いでいます。
            2. **自動数値照合チェック（プログラム検証）**: 生成された要約文から単位付き数値（`%`, `件`, `円`, `pt` 等）を正規表現で自動抽出し、元データJSON内の数値と一致するかを自動照合しています。
            3. **根拠テーブルとの目視クロスチェック**: 下表の「根拠データ（前週比・目標対比）」を画面上に並記し、運用担当者が即座に裏付けを確認できるようにしています。
            """)
            if verify_res["details"]:
                st.dataframe(pd.DataFrame(verify_res["details"]), use_container_width=True, hide_index=True)

    subtab_browser, subtab_api = st.tabs([
        "🌐 ブラウザLLM連携（プロンプト作成＆貼付プレビュー）",
        "🔑 APIキー自動生成（Gemini API / ルールベース）"
    ])

    # --------------------------------------------------------------------------
    # サブタブ 1: ブラウザLLM連携（API不要・確実）
    # --------------------------------------------------------------------------
    with subtab_browser:
        st.subheader("1️⃣ タブ1〜5の統合プロンプトを作成・コピー")
        st.caption("APIサーバーの混雑やエラーに影響されず、普段ブラウザでお使いの Gemini / ChatGPT 等に貼り付けて高品質な要約を作成できます。")

        tab_choices = {
            1: "タブ1: 目標進捗・ギャップ",
            2: "タブ2: 前回募集回比較",
            3: "タブ3: 流入チャネル推移（前週比）",
            4: "タブ4: ファネル・転換率",
            5: "タブ5: 広告パフォーマンス"
        }
        selected_prompt_tabs = st.multiselect(
            "プロンプトに含めるタブのデータを選択",
            options=list(tab_choices.keys()),
            default=list(tab_choices.keys()),
            format_func=lambda k: tab_choices[k],
            key="browser_prompt_tabs"
        )

        if selected_prompt_tabs:
            prompt_str, full_ref_data = ai_insights.build_full_dashboard_prompt(
                df_courses, df_ga4, df_ads, df_apps, summary_for_ai,
                include_tabs=selected_prompt_tabs, current_date="2026-10-31"
            )
            with st.expander("📋 生成された入力プロンプト（クリックで折りたたみ／展開）", expanded=True):
                st.info("💡 下の枠の **右上にあるコピーアイコン（📋）** をクリックすると、プロンプト全体をワンクリックでコピーできます。")
                st.code(prompt_str, language="markdown")
                st.download_button(
                    label="💾 このプロンプトをテキストファイルとして保存",
                    data=prompt_str.encode("utf-8"),
                    file_name=f"marketing_prompt_{datetime.now().strftime('%Y%m%d')}.txt",
                    mime="text/plain",
                    key="dl_browser_prompt"
                )
        else:
            full_ref_data = payload
            st.warning("プロンプトに含めるタブを1つ以上選択してください。")

        st.markdown("---")
        st.subheader("2️⃣ 外部LLMの要約結果（Markdown）を貼り付けてプレビュー・数値検証")
        pasted_summary = st.text_area(
            "ブラウザのLLMが出力したMarkdown要約をここに貼り付けてください",
            height=220,
            placeholder="### 1. 全体の総括...\n- 講座Dは...",
            key="pasted_llm_summary"
        )

        if pasted_summary.strip():
            st.markdown("#### 📄 プレビュー表示")
            with st.container(border=True):
                st.markdown(pasted_summary)

            st.download_button(
                label="💾 プレビュー中の要約をMarkdownファイルとして保存",
                data=pasted_summary.encode("utf-8"),
                file_name=f"browser_llm_insight_{datetime.now().strftime('%Y%m%d')}.md",
                mime="text/markdown",
                key="dl_pasted_insight"
            )
            st.markdown("---")
            _render_verification_panel(pasted_summary, full_ref_data, panel_id="browser")

    # --------------------------------------------------------------------------
    # サブタブ 2: APIキー自動生成（Gemini API / ルールベース）
    # --------------------------------------------------------------------------
    with subtab_api:
        # APIキー保存確認ポップアップ (要望3)
        @st.dialog("🔐 Gemini API キーの保存確認")
        def confirm_save_api_key_dialog(entered_key: str):
            st.write("入力された API キーを `.env` ファイルに `GEMINI_API_KEY` として保存しますか？")
            st.caption("※ `.env` ファイルは `.gitignore` で除外されているため、GitHub へ公開されることはありません。")
            d_col1, d_col2 = st.columns(2)
            with d_col1:
                if st.button("✅ .env に設定する", type="primary", use_container_width=True, key="dialog_save_env"):
                    ai_insights.save_gemini_api_key_to_env(entered_key)
                    st.session_state["handled_temp_key"] = entered_key
                    st.rerun()
            with d_col2:
                if st.button("保存しない（今回のみ使用）", use_container_width=True, key="dialog_skip_env"):
                    st.session_state["handled_temp_key"] = entered_key
                    st.rerun()

        # APIキー確認 (M-6: 環境変数管理)
        env_key_exists = bool(ai_insights.get_gemini_api_key())
        col_api1, col_api2 = st.columns([2, 1])
        with col_api1:
            if env_key_exists:
                st.success("✅ 環境変数（`.env`）に `GEMINI_API_KEY` が設定済みです（`.gitignore` により GitHub へは公開されません）。")
                temp_api_key = ""
                if st.button("🗑️ .env から API キーを削除する（未設定状態に戻す）", key="clear_env_key_btn"):
                    ai_insights.clear_gemini_api_key_from_env()
                    st.session_state.pop("handled_temp_key", None)
                    st.rerun()
            else:
                st.info("ℹ️ `.env` に `GEMINI_API_KEY` が未設定のため、現在は確定数値ベースの自動要約モードで動作します。Gemini API を試す場合は下欄に一時入力してください（保存されません）。")
                temp_api_key = st.text_input(
                    "Gemini API キー（任意・一時入力用）",
                    type="password",
                    autocomplete="one-time-code",
                    placeholder="AIza...",
                    help="入力して Enter を押すと、.env に保存するかどうかの確認ダイアログが開きます。",
                    key="temp_gemini_key"
                )
                cleaned_temp = temp_api_key.strip()
                if cleaned_temp and st.session_state.get("handled_temp_key") != cleaned_temp:
                    confirm_save_api_key_dialog(cleaned_temp)
        with col_api2:
            model_options = [
                ("gemini-3.8-flash", "gemini-3.8-flash（推奨・公式最新）"),
                ("custom", "その他（モデル名を手入力）"),
            ]
            selected_model_opt = st.selectbox(
                "使用モデル",
                options=model_options,
                format_func=lambda x: x[1],
                key="gemini_model_select"
            )[0]
            if selected_model_opt == "custom":
                model_choice = st.text_input("モデル名を入力", value="gemini-3.8-flash", key="custom_gemini_model").strip()
            else:
                model_choice = selected_model_opt

        if st.button("✨ 最新データからインサイト要約を生成する", type="primary", key="run_ai_insight"):
            with st.spinner("データを分析して要約を生成しています..."):
                try:
                    insight_text, mode = ai_insights.generate_ai_insight(
                        payload, api_key=temp_api_key, model_name=model_choice
                    )
                    st.session_state["ai_insight_text"] = insight_text
                    st.session_state["ai_insight_mode"] = mode
                except Exception as exc:
                    st.warning(ai_insights.format_gemini_error(exc))
                    st.session_state["ai_insight_text"] = ai_insights.generate_rule_based_insight(payload)
                    st.session_state["ai_insight_mode"] = "rule_based"

        # 初回表示時は自動でルールベース要約を生成して見せる
        if "ai_insight_text" not in st.session_state:
            st.session_state["ai_insight_text"] = ai_insights.generate_rule_based_insight(payload)
            st.session_state["ai_insight_mode"] = "rule_based"

        insight_text = st.session_state["ai_insight_text"]
        insight_mode = st.session_state.get("ai_insight_mode", "rule_based")

        # 要約結果の表示
        mode_badge = "🤖 Gemini API 生成" if insight_mode == "gemini" else "📐 確定数値ルールベース生成"
        st.markdown(f"**生成エンジン:** `{mode_badge}`")
        with st.container(border=True):
            st.markdown(insight_text)

        # 保存・コピペ用ダウンロードボタン
        st.download_button(
            label="💾 この要約レポートをMarkdownファイルとして保存",
            data=insight_text.encode("utf-8"),
            file_name=f"ai_marketing_insight_{datetime.now().strftime('%Y%m%d')}.md",
            mime="text/markdown",
            key="dl_ai_insight"
        )

        st.markdown("---")
        _render_verification_panel(insight_text, payload, panel_id="api")

    with st.expander("📊 根拠データ（前週比チャネル集計・広告媒体集計）を見る", expanded=False):
        st.markdown("**① 流入チャネル別 前週比（直近7日 vs 前週7日）**")
        st.dataframe(pd.DataFrame(payload["channel_wow"]), use_container_width=True, hide_index=True)
        st.markdown("**② 広告媒体別 前週比（直近7日 vs 前週7日）**")
        st.dataframe(pd.DataFrame(payload["ad_platform_wow"]), use_container_width=True, hide_index=True)

# ==============================================================================
# タブ 7: データ管理・更新 (要件 M-4 / 推奨要件 R-2)
# ==============================================================================
elif active_tab == TAB_OPTIONS[6]:
    st.header("🔄 データ管理・日次・週次更新 (M-4 / R-2)")
    tab_guides.render_tab_guide(active_tab, guide_query)
    st.write("CSVファイルのアップロードによる日次・週次データの取り込み（検証・バックアップ付き）および、講座目標マスタのノーコード編集を行えます。")

    # 1. 現在のデータ状態・品質チェック
    st.subheader("1️⃣ 現在のデータ品質ステータス")
    status_dict = data_updater.check_all_existing_data()
    status_rows = []
    for dtype, info in status_dict.items():
        status_rows.append({
            "データ種別": info["label"],
            "状態": "✅ 正常" if info["is_valid"] else "❌ 要確認",
            "行数": f"{info['rows']:,} 行",
            "収録期間": info["date_range"],
            "警告・エラー": " / ".join(info["errors"] + info["warnings"]) if (info["errors"] or info["warnings"]) else "なし"
        })
    st.dataframe(pd.DataFrame(status_rows), use_container_width=True, hide_index=True)

    st.markdown("---")

    # 2. CSVアップロードによるデータ更新 (M-4)
    st.subheader("2️⃣ 日次・週次データの取り込み・更新 (M-4)")
    st.caption("新しい日次・週次CSVファイルをアップロードすると、必須列・日付形式・異常値を自動検証したうえで安全に統合します（更新前に `data/backups/` へ自動バックアップされます）。")

    up_col1, up_col2 = st.columns([1, 2])
    with up_col1:
        target_dtype = st.selectbox(
            "更新対象のデータ種別を選択",
            options=list(data_updater.DATASET_SCHEMAS.keys()),
            format_func=lambda k: data_updater.DATASET_SCHEMAS[k]["label"],
            key="upload_dtype"
        )
        replace_mode = st.checkbox(
            "既存データをすべて置き換える（通常はOFF＝同日・同キーを上書き追記）",
            value=(target_dtype == "course_master"),
            key="upload_replace"
        )

    with up_col2:
        uploaded_file = st.file_uploader(
            "CSVファイルを選択（UTF-8）",
            type=["csv"],
            key="csv_uploader"
        )

    if uploaded_file is not None:
        try:
            new_df = pd.read_csv(uploaded_file)
            is_valid, errs, warns = data_updater.validate_dataframe(new_df, target_dtype)

            if is_valid:
                st.success(f"✅ 検証OK: {len(new_df):,} 行のデータが仕様に適合しています。")
                for w in warns:
                    st.warning(f"⚠️ 警告: {w}")
                with st.expander("取り込みデータのプレビュー（先頭5行）", expanded=True):
                    st.dataframe(new_df.head(5), use_container_width=True, hide_index=True)

                if st.button("🚀 検証済みデータを反映・保存する", type="primary", key="apply_csv_btn"):
                    res = data_updater.merge_and_save_dataset(
                        new_df,
                        target_dtype,
                        replace_all=replace_mode,
                        create_backup=True
                    )
                    if res["success"]:
                        st.cache_data.clear()
                        st.success(
                            f"🎉 更新が完了しました！ ({res['before_rows']:,}行 ➔ {res['after_rows']:,}行 / 純増 {res['net_added_rows']:+,}行)"
                        )
                        if res["backup_path"]:
                            st.caption(f"バックアップ保存先: `{res['backup_path']}`")
                        st.info("画面全体へ反映するため、必要に応じてページを再読み込み（Rerun）してください。")
                    else:
                        for e in res["errors"]:
                            st.error(f"❌ 保存エラー: {e}")
            else:
                st.error("❌ データ検証に失敗しました。以下のエラーを修正してください。")
                for e in errs:
                    st.error(f"• {e}")
        except Exception as exc:
            st.error(f"❌ CSV読み込み中にエラーが発生しました: {exc}")

    st.markdown("---")

    # 3. 講座目標マスタのノーコード編集・新規追加 (R-2)
    st.subheader("3️⃣ 講座目標マスタの追加・目標値変更 (R-2)")
    st.caption("コードや設定ファイルを直接編集することなく、表のセルをダブルクリックして目標申込数・広告予算の変更や、最下行（＋）からの新しい講座の追加ができます。")

    editable_courses = df_courses.copy()
    edited_courses = st.data_editor(
        editable_courses,
        num_rows="dynamic",
        use_container_width=True,
        column_config={
            "course_id": st.column_config.TextColumn("講座ID", required=True),
            "course_name": st.column_config.TextColumn("講座名", required=True),
            "landing_page": st.column_config.TextColumn("LPパス", required=True),
            "term_id": st.column_config.TextColumn("募集回ID", required=True),
            "term_name": st.column_config.TextColumn("募集回名称", required=True),
            "recruitment_start": st.column_config.DateColumn("募集開始日", format="YYYY-MM-DD", required=True),
            "recruitment_end": st.column_config.DateColumn("募集終了日", format="YYYY-MM-DD", required=True),
            "course_start": st.column_config.DateColumn("開講日", format="YYYY-MM-DD", required=True),
            "target_applications": st.column_config.NumberColumn("目標申込数", min_value=1, step=1, required=True),
            "ad_budget_jpy": st.column_config.NumberColumn("広告予算(円)", min_value=0, step=10000, required=True),
        },
        key="course_master_editor"
    )

    if st.button("💾 講座目標マスタの変更を保存する", key="save_course_master_btn"):
        res_master = data_updater.save_course_master(edited_courses, create_backup=True)
        if res_master["success"]:
            st.cache_data.clear()
            st.success(f"🎉 講座目標マスタを保存しました！（全 {res_master['after_rows']} 件）")
        else:
            for e in res_master["errors"]:
                st.error(f"❌ マスタ保存エラー: {e}")

# フッター
st.markdown("---")
st.caption("AIエンジニアリング実践講座 2026 最終課題 PJT02 マーケ数値管理 App ｜ Created with Streamlit & Plotly")
