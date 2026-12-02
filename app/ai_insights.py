"""
Gemini API によるマーケティングインサイト自動要約・数値検証モジュール (ai_insights.py)
AIエンジニアリング実践講座 2026 最終課題 PJT02 (任意要件 O-2 / 必須要件 M-6 対応)
"""

import os
import re
import json
from typing import Dict, Any, List, Tuple, Optional
import pandas as pd
from dotenv import load_dotenv

# .env から環境変数を読み込み (M-6 機密情報管理)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(BASE_DIR, ".env"))


def get_gemini_api_key(override_key: Optional[str] = None) -> str:
    """環境変数または一時入力から Gemini API キーを取得する（ダミー値は無効扱い）"""
    key = (override_key or os.environ.get("GEMINI_API_KEY", "")).strip()
    if not key or key == "your_gemini_api_key_here":
        return ""
    return key


def save_gemini_api_key_to_env(api_key: str) -> str:
    """
    入力された Gemini API キーをプロジェクトルートの .env ファイルに保存し、
    現在のプロセスの環境変数にも即座に反映する。
    """
    clean_key = api_key.strip()
    env_path = os.path.join(BASE_DIR, ".env")

    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
    else:
        lines = [
            "# Gemini API キー（O-2 AIインサイト自動要約機能で使用）\n",
            "GEMINI_MODEL=gemini-3.8-flash\n",
        ]

    updated = False
    new_lines = []
    for line in lines:
        if line.strip().startswith("GEMINI_API_KEY="):
            new_lines.append(f"GEMINI_API_KEY={clean_key}\n")
            updated = True
        else:
            new_lines.append(line)

    if not updated:
        if new_lines and not new_lines[-1].endswith("\n"):
            new_lines[-1] += "\n"
        new_lines.append(f"GEMINI_API_KEY={clean_key}\n")

    with open(env_path, "w", encoding="utf-8") as f:
        f.writelines(new_lines)

    os.environ["GEMINI_API_KEY"] = clean_key
    return env_path


def clear_gemini_api_key_from_env() -> None:
    """
    .env ファイルおよび環境変数から GEMINI_API_KEY を削除する。
    """
    env_path = os.path.join(BASE_DIR, ".env")
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
        new_lines = [line for line in lines if not line.strip().startswith("GEMINI_API_KEY=")]
        with open(env_path, "w", encoding="utf-8") as f:
            f.writelines(new_lines)
    os.environ.pop("GEMINI_API_KEY", None)


def build_insight_payload(
    df_courses: pd.DataFrame,
    df_ga4: pd.DataFrame,
    df_ads: pd.DataFrame,
    df_apps: pd.DataFrame,
    course_summary_df: pd.DataFrame,
    current_date: str = "2026-10-31"
) -> Dict[str, Any]:
    """
    LLMによるハルシネーション（数値の計算ミス）を防ぐため、
    Python側で「目標対比」「前週比」「チャネル別CVR」「広告CPA」を事前集計した確定データを作成する。
    """
    c_date = pd.to_datetime(current_date)
    this_week_start = c_date - pd.Timedelta(days=6)     # 直近7日間 (例: 10/25〜10/31)
    prev_week_end = this_week_start - pd.Timedelta(days=1)
    prev_week_start = prev_week_end - pd.Timedelta(days=6)  # 前週7日間 (例: 10/18〜10/24)

    # 1. 目標対比サマリー（募集中および主要講座）
    goal_records = []
    for _, r in course_summary_df.iterrows():
        goal_records.append({
            "course_name": r["course_name"],
            "term_id": r["term_id"],
            "status": r["status"],
            "pace": r["pace"],
            "total_applications": int(r["total_applications"]),
            "target_applications": int(r["target_applications"]),
            "achievement_rate_pct": float(r["achievement_rate"]),
            "period_progress_rate_pct": float(r["period_progress_rate"]),
            "cpa_jpy": int(r["cpa"]),
            "remaining_days": int(r["remaining_days"]),
        })

    # 2. GA4 チャネル別 前週比（直近7日 vs 前週7日）
    ga4_tw = df_ga4[(df_ga4["date"] >= this_week_start) & (df_ga4["date"] <= c_date)]
    ga4_pw = df_ga4[(df_ga4["date"] >= prev_week_start) & (df_ga4["date"] <= prev_week_end)]

    tw_ch = ga4_tw.groupby("sessionDefaultChannelGroup", as_index=False).agg({
        "sessions": "sum",
        "keyEvents_form_start": "sum",
        "keyEvents_application_submit": "sum"
    }).rename(columns={
        "sessions": "tw_sessions",
        "keyEvents_form_start": "tw_form_start",
        "keyEvents_application_submit": "tw_submit"
    })

    pw_ch = ga4_pw.groupby("sessionDefaultChannelGroup", as_index=False).agg({
        "sessions": "sum",
        "keyEvents_form_start": "sum",
        "keyEvents_application_submit": "sum"
    }).rename(columns={
        "sessions": "pw_sessions",
        "keyEvents_form_start": "pw_form_start",
        "keyEvents_application_submit": "pw_submit"
    })

    ch_wow = tw_ch.merge(pw_ch, on="sessionDefaultChannelGroup", how="outer").fillna(0)
    channel_wow_records = []
    for _, row in ch_wow.iterrows():
        tw_s = int(row["tw_sessions"])
        pw_s = int(row["pw_sessions"])
        tw_f = int(row["tw_form_start"])
        pw_f = int(row["pw_form_start"])
        tw_sub = int(row["tw_submit"])
        pw_sub = int(row["pw_submit"])

        sess_wow_pct = round(((tw_s - pw_s) / pw_s * 100), 1) if pw_s > 0 else 0.0
        tw_cvr_pct = round((tw_sub / tw_s * 100), 2) if tw_s > 0 else 0.0
        pw_cvr_pct = round((pw_sub / pw_s * 100), 2) if pw_s > 0 else 0.0
        cvr_diff_pt = round(tw_cvr_pct - pw_cvr_pct, 2)

        channel_wow_records.append({
            "channel": row["sessionDefaultChannelGroup"],
            "this_week_sessions": tw_s,
            "prev_week_sessions": pw_s,
            "sessions_wow_pct": sess_wow_pct,
            "this_week_form_start": tw_f,
            "this_week_submit_ga4": tw_sub,
            "this_week_cvr_pct": tw_cvr_pct,
            "prev_week_cvr_pct": pw_cvr_pct,
            "cvr_wow_diff_pt": cvr_diff_pt,
        })

    # 3. 広告媒体別 前週比
    ads_tw = df_ads[(df_ads["date"] >= this_week_start) & (df_ads["date"] <= c_date)]
    ads_pw = df_ads[(df_ads["date"] >= prev_week_start) & (df_ads["date"] <= prev_week_end)]

    tw_ad = ads_tw.groupby("platform", as_index=False).agg({
        "cost_jpy": "sum", "clicks": "sum", "platform_conversions": "sum"
    }).rename(columns={"cost_jpy": "tw_cost", "clicks": "tw_clicks", "platform_conversions": "tw_cv"})

    pw_ad = ads_pw.groupby("platform", as_index=False).agg({
        "cost_jpy": "sum", "clicks": "sum", "platform_conversions": "sum"
    }).rename(columns={"cost_jpy": "pw_cost", "clicks": "pw_clicks", "platform_conversions": "pw_cv"})

    ad_wow = tw_ad.merge(pw_ad, on="platform", how="outer").fillna(0)
    ad_wow_records = []
    for _, row in ad_wow.iterrows():
        tw_c = int(row["tw_cost"])
        pw_c = int(row["pw_cost"])
        tw_cv = int(row["tw_cv"])
        pw_cv = int(row["pw_cv"])
        tw_cpa = round(tw_c / tw_cv, 0) if tw_cv > 0 else 0
        pw_cpa = round(pw_c / pw_cv, 0) if pw_cv > 0 else 0
        cost_wow_pct = round(((tw_c - pw_c) / pw_c * 100), 1) if pw_c > 0 else 0.0

        ad_wow_records.append({
            "platform": row["platform"],
            "this_week_cost_jpy": tw_c,
            "prev_week_cost_jpy": pw_c,
            "cost_wow_pct": cost_wow_pct,
            "this_week_platform_cv": tw_cv,
            "this_week_cpa_jpy": int(tw_cpa),
            "prev_week_cpa_jpy": int(pw_cpa),
        })

    return {
        "analysis_period": {
            "current_date": current_date,
            "this_week": f"{this_week_start.strftime('%Y-%m-%d')} 〜 {c_date.strftime('%Y-%m-%d')}",
            "prev_week": f"{prev_week_start.strftime('%Y-%m-%d')} 〜 {prev_week_end.strftime('%Y-%m-%d')}",
        },
        "course_goals": goal_records,
        "channel_wow": channel_wow_records,
        "ad_platform_wow": ad_wow_records,
    }


def _collect_ground_truth_numbers(payload: Dict[str, Any]) -> set:
    """
    ペイロード内のすべての確定数値（整数・小数・絶対値）を収集し、整合性検証用の基準セットを作る。
    """
    truth = set()

    def _extract(obj):
        if isinstance(obj, dict):
            for v in obj.values():
                _extract(v)
        elif isinstance(obj, list):
            for item in obj:
                _extract(item)
        elif isinstance(obj, (int, float)) and not isinstance(obj, bool):
            val = float(obj)
            truth.add(round(val, 2))
            truth.add(round(abs(val), 2))
            truth.add(round(val, 1))
            truth.add(round(abs(val), 1))
            truth.add(float(int(round(val))))
            truth.add(float(int(round(abs(val)))))

    _extract(payload)
    return truth


def verify_insight_numbers(insight_text: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    生成された要約テキスト内の数値（%・件・円など）を抽出し、
    元データの確定数値と食い違いがないか自動照合する（O-2 補足要件: 食い違い確認方法）。
    """
    truth_numbers = _collect_ground_truth_numbers(payload)

    # 単位付き数値（例: 42.7%, 1,234件, 515円, +12.3pt など）を抽出
    pattern = r"([+-]?\d{1,3}(?:,\d{3})*(?:\.\d+)?|\d+(?:\.\d+)?)\s*(%|％|pt|件|円|日)"
    matches = re.findall(pattern, insight_text)

    checked_items = []
    matched_count = 0
    unmatched_items = []

    for num_str, unit in matches:
        clean_num = float(num_str.replace(",", ""))
        # 基準数値セットに存在するか（丸め誤差 0.1 以内を許容）
        is_found = any(abs(clean_num - t) <= 0.11 for t in truth_numbers)
        item_label = f"{num_str}{unit}"
        checked_items.append({
            "抽出された数値": item_label,
            "元データ照合": "✅ 根拠データと一致" if is_found else "⚠️ 要確認（計算値・日付等の可能性）"
        })
        if is_found:
            matched_count += 1
        else:
            unmatched_items.append(item_label)

    total = len(checked_items)
    match_rate = round((matched_count / total * 100), 1) if total > 0 else 100.0

    return {
        "total_extracted": total,
        "matched_count": matched_count,
        "match_rate_pct": match_rate,
        "unmatched_items": unmatched_items,
        "details": checked_items,
    }


def generate_rule_based_insight(payload: Dict[str, Any]) -> str:
    """
    APIキー未設定時やオフライン検証時に動作する、確定数値ベースの要約テンプレート生成
    """
    period = payload["analysis_period"]
    goals = payload["course_goals"]
    ch_wow = payload["channel_wow"]
    ad_wow = payload["ad_platform_wow"]

    recruiting = [g for g in goals if g["status"] == "募集中"]
    best_ch = max(ch_wow, key=lambda x: x["this_week_cvr_pct"]) if ch_wow else None
    top_growth_ch = max(ch_wow, key=lambda x: x["sessions_wow_pct"]) if ch_wow else None
    worst_drop_ch = min(ch_wow, key=lambda x: x["sessions_wow_pct"]) if ch_wow else None

    lines = [
        f"### 📊 マーケティング・インサイト要約（集計基準日: {period['current_date']}）",
        f"- **比較対象期間**: 直近週（{period['this_week']}） vs 前週（{period['prev_week']}）",
        "",
        "#### 1. 目標対比の進捗状況（募集中の講座）",
    ]
    for g in recruiting:
        lines.append(
            f"- **{g['course_name']} ({g['term_id']})**: 実績 **{g['total_applications']:,}件** / 目標 {g['target_applications']:,}件"
            f"（達成率 **{g['achievement_rate_pct']}%**、期間経過率 {g['period_progress_rate_pct']}%、残り {g['remaining_days']}日、CPA {g['cpa_jpy']:,}円）"
            f" ➔ 判定: **{g['pace']}**"
        )

    lines.append("")
    lines.append("#### 2. 注力すべきチャネル")
    if best_ch:
        lines.append(
            f"- **最もCVRが高いチャネル**: **{best_ch['channel']}**（直近週 CVR **{best_ch['this_week_cvr_pct']}%**、"
            f"セッション {best_ch['this_week_sessions']:,}件 / 本申込 {best_ch['this_week_submit_ga4']:,}件）"
        )
    if top_growth_ch:
        lines.append(
            f"- **流入が伸びているチャネル**: **{top_growth_ch['channel']}**（前週比 **{top_growth_ch['sessions_wow_pct']:+}%**、"
            f"直近週 {top_growth_ch['this_week_sessions']:,}件）"
        )

    lines.append("")
    lines.append("#### 3. 特筆すべき数値の変化（前週比・広告媒体）")
    if worst_drop_ch and worst_drop_ch["sessions_wow_pct"] < 0:
        lines.append(
            f"- **流入減少チャネル**: **{worst_drop_ch['channel']}** が前週比 **{worst_drop_ch['sessions_wow_pct']}%**"
            f"（{worst_drop_ch['prev_week_sessions']:,}件 ➔ {worst_drop_ch['this_week_sessions']:,}件）に減少しています。"
        )
    for ad in ad_wow:
        lines.append(
            f"- **{ad['platform']}**: 直近週費用 {ad['this_week_cost_jpy']:,}円（前週比 {ad['cost_wow_pct']:+}%）、"
            f"媒体CV {ad['this_week_platform_cv']:,}件、直近週CPA **{ad['this_week_cpa_jpy']:,}円**（前週 {ad['prev_week_cpa_jpy']:,}円）"
        )

    return "\n".join(lines)


def generate_ai_insight(
    payload: Dict[str, Any],
    api_key: Optional[str] = None,
    model_name: Optional[str] = None
) -> Tuple[str, str]:
    """
    Gemini API を呼び出して自然言語インサイト要約を生成する。
    APIキー未設定時はルールベース要約にフォールバックする。
    戻り値: (要約テキスト, 実行モード "gemini" | "rule_based")
    """
    resolved_key = get_gemini_api_key(api_key)
    if not resolved_key:
        return generate_rule_based_insight(payload), "rule_based"

    model = model_name or os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")

    prompt = f"""あなたは東京大学松尾・岩澤研究室の教育講座マーケティングを支援するデータアナリストです。
以下の集計済みJSONデータのみを根拠として、運用担当者向けの日本語インサイト要約レポートを作成してください。

【厳守事項】
1. 下記のJSONに含まれる数値のみを使用し、独自の推測や捏造した数値を絶対に含めないでください。
2. 数値を引用する際は、JSON記載の単位（件、%、円、日、pt）を正確に記載してください。
3. 以下の4見出し構成で簡潔かつ実務に役立つレポートを作成してください：
   - ### 1. 目標対比の総括（特に募集中の講座の遅れ・好調状況）
   - ### 2. 注力すべきチャネル（CVR・流入成長の観点から）
   - ### 3. 特筆すべき数値の変化（前週比の急増・急減、広告CPAの変化）
   - ### 4. 推奨される改善アクション

【確定集計データ（JSON）】
{json.dumps(payload, ensure_ascii=False, indent=2)}
"""

    from google import genai
    from google.genai import types
    client = genai.Client(
        api_key=resolved_key,
        http_options=types.HttpOptions(
            timeout=25000,
            retry_options=types.HttpRetryOptions(attempts=2)
        )
    )
    response = client.models.generate_content(
        model=model,
        contents=prompt,
    )
    text = response.text.strip() if getattr(response, "text", None) else ""
    if not text:
        return generate_rule_based_insight(payload), "rule_based"
    return text, "gemini"


def format_gemini_error(exc: Exception) -> str:
    """
    APIエラーを非エンジニアの運用担当者にも分かりやすい日本語メッセージに変換する。
    """
    msg = str(exc)
    msg_upper = msg.upper()

    if "TIMEOUT" in msg_upper or "TIMED OUT" in msg_upper:
        return (
            "⏱️ AIサーバーからの応答がタイムアウトしました（混雑中の可能性があります）。"
            "少し時間を置いて再試行するか、別のモデルをお試しください。（※下には確定数値ベースの自動要約を表示しています）"
        )
    if "503" in msg or "UNAVAILABLE" in msg_upper or "HIGH DEMAND" in msg_upper:
        return (
            "⏳ 現在、AIサーバーへのアクセス集中により混み合っています（503）。"
            "少し時間を置いてから再度お試しください。（※下には確定数値ベースの自動要約を表示しています）"
        )
    if "429" in msg or "RESOURCE_EXHAUSTED" in msg_upper or "QUOTA" in msg_upper:
        return (
            "⚠️ AIの無料枠・利用回数上限に達しました（429）。"
            "少し時間を置いてから再試行するか、軽量モデルへ切り替えてお試しください。"
        )
    if "401" in msg or "403" in msg or "API_KEY_INVALID" in msg_upper or "PERMISSION_DENIED" in msg_upper:
        return (
            "🔑 APIキーが無効、または利用権限がありません。"
            "APIキーの入力内容に誤りや余分なスペースがないかご確認ください。"
        )
    if "404" in msg or "NOT_FOUND" in msg_upper:
        return (
            "❓ 選択されたAIモデルが現在利用できません（404）。"
            "上の「使用モデル」プルダウンから別のモデルをお選びください。"
        )
    return (
        "⚠️ AIとの通信中に一時的なエラーが発生しました。"
        "少し時間を置いて再試行するか、別のモデルをお試しください。（※下には確定数値ベースの自動要約を表示しています）"
    )

