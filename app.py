"""
講座LP マーケ数値管理 App (app.py)
東京大学松尾・岩澤研究室 AIエンジニアリング実践講座 2026 最終課題 (PJT02)
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime

import data_loader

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
# サイドバー: 共通フィルター & データ定義ヘルプ
# ==============================================================================
st.sidebar.title("🎛️ コントロールパネル")

# 1. 講座・募集回フィルター
course_list = ["すべての講座"] + sorted(df_courses["course_name"].unique().tolist())
selected_course = st.sidebar.selectbox("対象講座を選択", course_list)

if selected_course != "すべての講座":
    available_terms = df_courses[df_courses["course_name"] == selected_course]["term_id"].unique().tolist()
    selected_term = st.sidebar.selectbox("募集回を選択", ["すべての募集回"] + available_terms)
else:
    selected_term = "すべての募集回"

# 2. 期間フィルター
min_date = df_ga4["date"].min().date()
max_date = df_ga4["date"].max().date()
date_range = st.sidebar.date_input(
    "分析期間を選択",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date
)

start_date = date_range[0] if len(date_range) > 0 else min_date
end_date = date_range[1] if len(date_range) > 1 else max_date

# 3. データ定義ヘルプ (要件 3-①: READMEのプレビュー)
st.sidebar.markdown("---")
with st.sidebar.expander("📖 データ定義・説明 (READMEプレビュー)", expanded=False):
    readme_text = data_loader.load_data_readme()
    st.markdown(readme_text)

# ==============================================================================
# メイン画面ヘッダー
# ==============================================================================
st.title("📈 講座LP マーケティング数値管理ダッシュボード")
st.caption(f"データ集計基準日: 2026年10月31日 ｜ 選択期間: {start_date} 〜 {end_date}")

# タブ分割による直感的なUI (要件 2-②)
tab1, tab2, tab3 = st.tabs([
    "🎯 1. 目標進捗・ギャップ可視化 (M-3)",
    "📊 2. 流入・時系列分析 (M-2 / 自由可視化)",
    "📢 3. 広告パフォーマンス (M-2 / CPA分析)"
])

# ==============================================================================
# タブ 1: 目標進捗・ギャップ可視化 (要件 M-3)
# ==============================================================================
with tab1:
    st.header("🎯 講座ごとの目標達成進捗・ペース判定")
    st.write("各講座の目標申込数に対する現在実績、進捗ペース、CPA、広告予算消化率を一覧で確認できます。")

    # サマリー集計
    summary_df = data_loader.calculate_course_summary(df_courses, df_apps, df_ads, current_date="2026-10-31")

    # フィルター適用
    if selected_course != "すべての講座":
        filtered_summary = summary_df[summary_df["course_name"] == selected_course]
    else:
        filtered_summary = summary_df

    # 募集中講座のハイライトアラート
    recruiting_courses = filtered_summary[filtered_summary["status"] == "募集中"]
    if not recruiting_courses.empty:
        col_alert1, col_alert2 = st.columns(2)
        for idx, (_, row) in enumerate(recruiting_courses.iterrows()):
            with col_alert1 if idx % 2 == 0 else col_alert2:
                is_danger = "警告" in row["pace"] or "遅れ" in row["pace"]
                badge_color = "red" if is_danger else "green"
                st.markdown(f"""
                <div style="border: 2px solid {badge_color}; border-radius: 8px; padding: 12px; margin-bottom: 10px;">
                    <h4>{row['course_name']} ({row['term_id']}) - <span style="color: {badge_color};">{row['pace']}</span></h4>
                    <p><b>進捗:</b> {row['total_applications']}件 / 目標 {row['target_applications']}件 (達成率 {row['achievement_rate']}%)<br>
                    <b>残り日数:</b> {row['remaining_days']}日 ｜ <b>CPA:</b> 約 {int(row['cpa']):,}円</p>
                </div>
                """, unsafe_allow_html=True)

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
# タブ 2: 流入・時系列分析 (要件 M-2 / 自由可視化 1-①)
# ==============================================================================
with tab2:
    st.header("📊 流入チャネル別のアクセス・キーイベント推移")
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
                ("cvr_submit", "フォーム→申込完了率 (%)")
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
            "cvr_form": "フォーム遷移率(%)",
            "cvr_submit": "申込完了率(%)"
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
# タブ 3: 広告パフォーマンス (要件 M-2 / CPA分析)
# ==============================================================================
with tab3:
    st.header("📢 広告媒体別の実績と費用の推移")
    st.write("Google広告、Meta広告、X広告の費用、クリック数、媒体コンバージョン、CPAの推移を確認できます。")

    # 広告時系列データの集計
    ads_ts = data_loader.get_ad_timeseries(
        df_ads,
        term_id=selected_term,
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

# フッター
st.markdown("---")
st.caption("AIエンジニアリング実践講座 2026 最終課題 PJT02 マーケ数値管理 App ｜ Created with Streamlit & Plotly")
