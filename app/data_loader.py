"""
データ読み込み・日本語ラベル定義モジュール (data_loader.py)
AIエンジニアリング実践講座 2026 最終課題 PJT02 マーケ数値管理 App
"""

import os
import pandas as pd
from typing import Dict, Tuple, Optional

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")

# 項目名 ➔ 日本語説明ラベルのマッピング辞書 (要件 3-① 対応)
COLUMN_LABELS: Dict[str, str] = {
    # 共通
    "date": "日付",
    "course_id": "講座ID",
    "course_name": "講座名",
    "term_id": "募集回ID",
    "term_name": "募集回名称",
    # 講座目標マスタ (course_master.csv)
    "landing_page": "LPパス",
    "recruitment_start": "募集開始日",
    "recruitment_end": "募集終了日",
    "course_start": "開講日",
    "target_applications": "目標申込数（件）",
    "ad_budget_jpy": "広告予算（円）",
    # GA4 流入・キーイベント (ga4_daily.csv)
    "landingPage": "LPパス",
    "sessionDefaultChannelGroup": "流入チャネル",
    "sessions": "セッション数（LP到達）",
    "totalUsers": "ユーザー数",
    "newUsers": "新規ユーザー数",
    "engagedSessions": "エンゲージメントセッション数",
    "keyEvents_form_start": "申込フォーム遷移数",
    "keyEvents_application_submit": "本申込数（GA4計測）",
    # 広告実績 (ads_daily.csv)
    "platform": "広告媒体",
    "campaign_name": "キャンペーン名",
    "impressions": "表示回数（imp）",
    "clicks": "クリック数",
    "cost_jpy": "費用（円）",
    "platform_conversions": "媒体計測コンバージョン数",
    # 申込実績 (applications_daily.csv)
    "applications": "本申込数（システム確定実数）",
    # 計算指標
    "cvr_form": "LP→フォーム遷移率 (%)",
    "cvr_click_to_form": "LP→フォーム遷移率 (%)",
    "cvr_form_to_submit": "フォーム→本申込完了率 (%)",
    "cvr_submit": "総合CVR：LP→申込完了 (%)",
    "overall_cvr": "総合CVR (%)",
    "cpa": "CPA（獲得単価・円）",
    "achievement_rate": "目標達成率 (%)",
    "progress_rate": "募集期間進捗率 (%)",
}

def get_label(column_name: str) -> str:
    """列名に対応する日本語説明ラベルを返す。未定義の場合は列名をそのまま返す"""
    return COLUMN_LABELS.get(column_name, column_name)

def load_data_readme() -> str:
    """同梱されているデータ説明README.mdを読み込む (要件 3-① プレビュー用)"""
    readme_path = os.path.join(DATA_DIR, "README.md")
    if os.path.exists(readme_path):
        with open(readme_path, "r", encoding="utf-8") as f:
            return f.read()
    return "README.md が見つかりません。"

def load_course_master() -> pd.DataFrame:
    """講座目標マスタの読み込み"""
    path = os.path.join(DATA_DIR, "course_master.csv")
    df = pd.read_csv(path)
    df["recruitment_start"] = pd.to_datetime(df["recruitment_start"])
    df["recruitment_end"] = pd.to_datetime(df["recruitment_end"])
    df["course_start"] = pd.to_datetime(df["course_start"])
    return df

def load_ga4_daily() -> pd.DataFrame:
    """GA4流入・キーイベントデータの読み込み (日付形式: YYYYMMDD -> datetime)"""
    path = os.path.join(DATA_DIR, "ga4_daily.csv")
    df = pd.read_csv(path)
    # GA4の日付形式(YYYYMMDD)をdatetimeに変換
    df["date"] = pd.to_datetime(df["date"].astype(str), format="%Y%m%d")
    return df

def load_ads_daily() -> pd.DataFrame:
    """広告実績データの読み込み"""
    path = os.path.join(DATA_DIR, "ads_daily.csv")
    df = pd.read_csv(path)
    df["date"] = pd.to_datetime(df["date"])
    return df

def load_applications_daily() -> pd.DataFrame:
    """申込実績データ（実数）の読み込み"""
    path = os.path.join(DATA_DIR, "applications_daily.csv")
    df = pd.read_csv(path)
    df["date"] = pd.to_datetime(df["date"])
    return df

def load_all_data() -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """4つのデータセットを一括読み込みして返す"""
    df_courses = load_course_master()
    df_ga4 = load_ga4_daily()
    df_ads = load_ads_daily()
    df_apps = load_applications_daily()
    return df_courses, df_ga4, df_ads, df_apps

def calculate_course_summary(
    df_courses: pd.DataFrame,
    df_apps: pd.DataFrame,
    df_ads: pd.DataFrame,
    current_date: Optional[str] = "2026-10-31"
) -> pd.DataFrame:
    """
    全講座・募集回ごとの目標進捗・広告消化サマリーを計算する (要件 M-3 対応)
    """
    c_date = pd.to_datetime(current_date)
    rows = []

    for _, c in df_courses.iterrows():
        term_id = c["term_id"]
        c_start = c["recruitment_start"]
        c_end = c["recruitment_end"]
        target_app = c["target_applications"]
        ad_budget = c["ad_budget_jpy"]

        # 申込実績の集計
        app_sub = df_apps[(df_apps["term_id"] == term_id) & (df_apps["date"] <= c_date)]
        total_apps = int(app_sub["applications"].sum()) if not app_sub.empty else 0

        # 広告実績の集計
        ads_sub = df_ads[(df_ads["term_id"] == term_id) & (df_ads["date"] <= c_date)]
        total_cost = int(ads_sub["cost_jpy"].sum()) if not ads_sub.empty else 0
        total_clicks = int(ads_sub["clicks"].sum()) if not ads_sub.empty else 0
        total_imp = int(ads_sub["impressions"].sum()) if not ads_sub.empty else 0

        # 達成率・CPA
        achievement_rate = (total_apps / target_app * 100) if target_app > 0 else 0.0
        cpa = (total_cost / total_apps) if total_apps > 0 else 0.0
        budget_usage_rate = (total_cost / ad_budget * 100) if ad_budget > 0 else 0.0

        # 期間進捗とペース判定
        total_days = max(1, (c_end - c_start).days + 1)
        elapsed_days = max(0, min(total_days, (min(c_date, c_end) - c_start).days + 1))
        remaining_days = max(0, (c_end - c_date).days)
        period_progress_rate = (elapsed_days / total_days * 100)

        # 状態判定
        if c_date < c_start:
            status = "募集前"
            pace = "開始待ち"
        elif c_date > c_end:
            status = "募集終了"
            pace = "目標達成" if total_apps >= target_app else "未達終了"
        else:
            status = "募集中"
            # ペース差: 申込達成率 - 期間進捗率
            gap = achievement_rate - period_progress_rate
            if gap >= 5.0:
                pace = "好調 (前倒し)"
            elif gap >= -5.0:
                pace = "順調 (予定通り)"
            elif gap >= -15.0:
                pace = "要注意 (やや遅れ)"
            else:
                pace = "警告 (大幅遅れ)"

        rows.append({
            "course_id": c["course_id"],
            "course_name": c["course_name"],
            "term_id": term_id,
            "term_name": c["term_name"],
            "status": status,
            "recruitment_start": c_start.strftime("%Y-%m-%d"),
            "recruitment_end": c_end.strftime("%Y-%m-%d"),
            "target_applications": target_app,
            "total_applications": total_apps,
            "achievement_rate": round(achievement_rate, 1),
            "period_progress_rate": round(period_progress_rate, 1),
            "pace": pace,
            "ad_budget_jpy": ad_budget,
            "total_cost_jpy": total_cost,
            "budget_usage_rate": round(budget_usage_rate, 1),
            "cpa": round(cpa, 0),
            "total_clicks": total_clicks,
            "remaining_days": remaining_days,
        })

    return pd.DataFrame(rows)

def get_channel_timeseries(
    df_ga4: pd.DataFrame,
    landing_page: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None
) -> pd.DataFrame:
    """
    指定条件（LPパス・期間）で絞り込んだGA4チャネル別の日次推移データを集計する (要件 M-2 対応)
    """
    df = df_ga4.copy()
    if landing_page and landing_page != "すべてのLP":
        df = df[df["landingPage"] == landing_page]
    if start_date:
        df = df[df["date"] >= pd.to_datetime(start_date)]
    if end_date:
        df = df[df["date"] <= pd.to_datetime(end_date)]

    # 日付 × 流入チャネル ごとに集計
    grouped = df.groupby(["date", "sessionDefaultChannelGroup"]).agg({
        "sessions": "sum",
        "totalUsers": "sum",
        "engagedSessions": "sum",
        "keyEvents_form_start": "sum",
        "keyEvents_application_submit": "sum"
    }).reset_index()

    # CVR（転換率）の計算
    grouped["cvr_form"] = (
        (grouped["keyEvents_form_start"] / grouped["sessions"].replace(0, pd.NA)) * 100
    ).fillna(0.0).astype(float).round(2)
    grouped["cvr_form_to_submit"] = (
        (grouped["keyEvents_application_submit"] / grouped["keyEvents_form_start"].replace(0, pd.NA)) * 100
    ).fillna(0.0).astype(float).round(2)
    grouped["cvr_submit"] = (
        (grouped["keyEvents_application_submit"] / grouped["sessions"].replace(0, pd.NA)) * 100
    ).fillna(0.0).astype(float).round(2)

    return grouped

def get_funnel_summary(
    df_ga4: pd.DataFrame,
    landing_page: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    channels: Optional[list] = None
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    キーイベント別のファネル分析データを集計する (推奨要件 R-1 対応)
    戻り値: (全体ファネルDataFrame, チャネル別ファネルDataFrame)
    """
    df = df_ga4.copy()
    if landing_page and landing_page != "すべてのLP":
        df = df[df["landingPage"] == landing_page]
    if start_date:
        df = df[df["date"] >= pd.to_datetime(start_date)]
    if end_date:
        df = df[df["date"] <= pd.to_datetime(end_date)]
    if channels:
        df = df[df["sessionDefaultChannelGroup"].isin(channels)]

    if df.empty:
        return pd.DataFrame(), pd.DataFrame()

    # 1. 全体ファネルの集計
    total_sessions = int(df["sessions"].sum())
    total_form = int(df["keyEvents_form_start"].sum())
    total_submit = int(df["keyEvents_application_submit"].sum())

    overall_funnel = pd.DataFrame([
        {
            "stage": "1. LP到達 (セッション数)",
            "count": total_sessions,
            "step_cvr": 100.0,
            "total_cvr": 100.0,
        },
        {
            "stage": "2. 申込フォーム遷移",
            "count": total_form,
            "step_cvr": round((total_form / total_sessions * 100), 2) if total_sessions > 0 else 0.0,
            "total_cvr": round((total_form / total_sessions * 100), 2) if total_sessions > 0 else 0.0,
        },
        {
            "stage": "3. 本申込完了 (GA4計測)",
            "count": total_submit,
            "step_cvr": round((total_submit / total_form * 100), 2) if total_form > 0 else 0.0,
            "total_cvr": round((total_submit / total_sessions * 100), 2) if total_sessions > 0 else 0.0,
        },
    ])

    # 2. チャネル別ファネルの集計
    ch_df = df.groupby("sessionDefaultChannelGroup", as_index=False).agg({
        "sessions": "sum",
        "keyEvents_form_start": "sum",
        "keyEvents_application_submit": "sum",
    })
    ch_df["cvr_click_to_form"] = (
        (ch_df["keyEvents_form_start"] / ch_df["sessions"].replace(0, pd.NA)) * 100
    ).fillna(0.0).astype(float).round(2)
    ch_df["cvr_form_to_submit"] = (
        (ch_df["keyEvents_application_submit"] / ch_df["keyEvents_form_start"].replace(0, pd.NA)) * 100
    ).fillna(0.0).astype(float).round(2)
    ch_df["overall_cvr"] = (
        (ch_df["keyEvents_application_submit"] / ch_df["sessions"].replace(0, pd.NA)) * 100
    ).fillna(0.0).astype(float).round(2)

    ch_df = ch_df.sort_values("sessions", ascending=False).reset_index(drop=True)
    return overall_funnel, ch_df

def get_ad_timeseries(
    df_ads: pd.DataFrame,
    term_id: Optional[str] = None,
    term_ids: Optional[list] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None
) -> pd.DataFrame:
    """
    指定条件（募集回ID・募集回リスト・期間）で絞り込んだ広告媒体別の日次推移データを集計する (要件 M-2 対応)
    """
    df = df_ads.copy()
    if term_id and term_id != "すべての募集回":
        df = df[df["term_id"] == term_id]
    elif term_ids is not None:
        df = df[df["term_id"].isin(term_ids)]
    if start_date:
        df = df[df["date"] >= pd.to_datetime(start_date)]
    if end_date:
        df = df[df["date"] <= pd.to_datetime(end_date)]

    grouped = df.groupby(["date", "platform"]).agg({
        "impressions": "sum",
        "clicks": "sum",
        "cost_jpy": "sum",
        "platform_conversions": "sum"
    }).reset_index()

    # CTR, CPC, 媒体CPAの計算
    grouped["ctr"] = (grouped["clicks"] / grouped["impressions"] * 100).fillna(0.0).round(2)
    grouped["cpc"] = (grouped["cost_jpy"] / grouped["clicks"]).fillna(0.0).round(1)
    grouped["cpa"] = (grouped["cost_jpy"] / grouped["platform_conversions"]).fillna(0.0).round(0)

    return grouped

def get_term_comparison_data(
    df_courses: pd.DataFrame,
    df_apps: pd.DataFrame,
    df_ads: pd.DataFrame,
    term_ids: list,
    current_date: str = "2026-10-31"
) -> Tuple[pd.DataFrame, int]:
    """
    複数の募集回について、募集開始日からの経過日数（Day 1, Day 2...）を揃えて
    申込数・目標達成率・累計CPAの推移を比較用データとして集計する (推奨要件 R-3 対応)
    """
    if not term_ids:
        return pd.DataFrame(), 0

    c_date = pd.to_datetime(current_date)
    all_frames = []
    max_days_per_term = []

    for tid in term_ids:
        course_rows = df_courses[df_courses["term_id"] == tid]
        if course_rows.empty:
            continue
        c = course_rows.iloc[0]
        r_start = c["recruitment_start"]
        r_end = min(c["recruitment_end"], c_date)
        if r_end < r_start:
            continue

        # 募集開始から終了（または基準日）までの連続した日付フレームを作成
        date_grid = pd.DataFrame({"date": pd.date_range(start=r_start, end=r_end, freq="D")})
        date_grid["elapsed_day"] = (date_grid["date"] - r_start).dt.days + 1

        # 申込実績を日次マージ
        app_sub = df_apps[df_apps["term_id"] == tid][["date", "applications"]].groupby("date", as_index=False).sum()
        merged = date_grid.merge(app_sub, on="date", how="left")
        merged["applications"] = merged["applications"].fillna(0).astype(int)

        # 広告費を日次マージ
        ads_sub = df_ads[df_ads["term_id"] == tid][["date", "cost_jpy"]].groupby("date", as_index=False).sum()
        merged = merged.merge(ads_sub, on="date", how="left")
        merged["cost_jpy"] = merged["cost_jpy"].fillna(0).astype(int)

        # 累計値・目標達成率・累計CPAを計算
        merged["cumulative_applications"] = merged["applications"].cumsum()
        merged["cumulative_cost_jpy"] = merged["cost_jpy"].cumsum()
        target_app = int(c["target_applications"])
        merged["achievement_rate"] = (
            (merged["cumulative_applications"] / target_app * 100) if target_app > 0 else 0.0
        ).round(2)
        merged["cumulative_cpa"] = (
            (merged["cumulative_cost_jpy"] / merged["cumulative_applications"].replace(0, pd.NA))
        ).fillna(0.0).astype(float).round(0)

        merged["term_id"] = tid
        merged["course_name"] = c["course_name"]
        merged["term_label"] = f"{c['course_name']} ({tid})"
        merged["target_applications"] = target_app

        max_days_per_term.append(int(merged["elapsed_day"].max()))
        all_frames.append(merged)

    if not all_frames:
        return pd.DataFrame(), 0

    combined = pd.concat(all_frames, ignore_index=True)
    common_max_day = min(max_days_per_term) if max_days_per_term else 0
    return combined, common_max_day


