"""
日次・週次データ更新・検証モジュール (data_updater.py)
AIエンジニアリング実践講座 2026 最終課題 PJT02 マーケ数値管理 App (要件 M-4 / R-2 対応)

用途:
1. CLIバッチ実行: python app/data_updater.py --check
   または        python app/data_updater.py --update-dir ./new_data
2. Streamlit画面（データ管理・更新タブ）からの呼び出し
"""

import os
import shutil
import argparse
from datetime import datetime
from typing import Dict, List, Tuple, Optional, Any
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
BACKUP_DIR = os.path.join(DATA_DIR, "backups")

# 4種類のデータセットのスキーマ定義
DATASET_SCHEMAS: Dict[str, Dict[str, Any]] = {
    "ga4_daily": {
        "label": "① 流入・キーイベント (ga4_daily.csv)",
        "filename": "ga4_daily.csv",
        "required_columns": [
            "date", "landingPage", "sessionDefaultChannelGroup",
            "sessions", "totalUsers", "newUsers", "engagedSessions",
            "keyEvents_form_start", "keyEvents_application_submit"
        ],
        "key_columns": ["date", "landingPage", "sessionDefaultChannelGroup"],
        "date_column": "date",
        "date_format": "%Y%m%d",
        "numeric_columns": [
            "sessions", "totalUsers", "newUsers", "engagedSessions",
            "keyEvents_form_start", "keyEvents_application_submit"
        ],
    },
    "ads_daily": {
        "label": "② 広告実績 (ads_daily.csv)",
        "filename": "ads_daily.csv",
        "required_columns": [
            "date", "platform", "campaign_name", "course_id", "term_id",
            "impressions", "clicks", "cost_jpy", "platform_conversions"
        ],
        "key_columns": ["date", "platform", "campaign_name"],
        "date_column": "date",
        "date_format": "%Y-%m-%d",
        "numeric_columns": ["impressions", "clicks", "cost_jpy", "platform_conversions"],
    },
    "applications_daily": {
        "label": "③ 申込実績実数 (applications_daily.csv)",
        "filename": "applications_daily.csv",
        "required_columns": ["date", "course_id", "term_id", "applications"],
        "key_columns": ["date", "term_id"],
        "date_column": "date",
        "date_format": "%Y-%m-%d",
        "numeric_columns": ["applications"],
    },
    "course_master": {
        "label": "④ 講座目標マスタ (course_master.csv)",
        "filename": "course_master.csv",
        "required_columns": [
            "course_id", "course_name", "landing_page", "term_id", "term_name",
            "recruitment_start", "recruitment_end", "course_start",
            "target_applications", "ad_budget_jpy"
        ],
        "key_columns": ["term_id"],
        "date_column": None,
        "date_format": "%Y-%m-%d",
        "numeric_columns": ["target_applications", "ad_budget_jpy"],
    },
}


def validate_dataframe(df: pd.DataFrame, dataset_type: str) -> Tuple[bool, List[str], List[str]]:
    """
    DataFrameが指定データセットの仕様（必須列・日付形式・数値範囲・異常値）を満たすか検証する。
    戻り値: (is_valid, errors, warnings)
    """
    if dataset_type not in DATASET_SCHEMAS:
        return False, [f"未知のデータ種別です: {dataset_type}"], []

    schema = DATASET_SCHEMAS[dataset_type]
    errors: List[str] = []
    warnings: List[str] = []

    if df is None or df.empty:
        errors.append("データが空（0行）です。")
        return False, errors, warnings

    # 1. 必須列チェック
    missing_cols = [c for c in schema["required_columns"] if c not in df.columns]
    if missing_cols:
        errors.append(f"必須の列が不足しています: {', '.join(missing_cols)}")
        return False, errors, warnings

    # 2. 日付形式チェック
    date_col = schema["date_column"]
    if date_col:
        parsed_dates = pd.to_datetime(df[date_col].astype(str), format=schema["date_format"], errors="coerce")
        invalid_count = int(parsed_dates.isna().sum())
        if invalid_count > 0:
            errors.append(
                f"列 '{date_col}' に書式エラー（期待形式: {schema['date_format']}）が {invalid_count} 件あります。"
            )
    elif dataset_type == "course_master":
        for dcol in ["recruitment_start", "recruitment_end", "course_start"]:
            parsed = pd.to_datetime(df[dcol].astype(str), format="%Y-%m-%d", errors="coerce")
            invalid_count = int(parsed.isna().sum())
            if invalid_count > 0:
                errors.append(f"列 '{dcol}' に日付書式エラー (YYYY-MM-DD) が {invalid_count} 件あります。")

    # 3. 数値列の欠損・負数チェック
    for ncol in schema["numeric_columns"]:
        num_series = pd.to_numeric(df[ncol], errors="coerce")
        na_count = int(num_series.isna().sum())
        if na_count > 0:
            errors.append(f"数値列 '{ncol}' に数値以外の値または欠損が {na_count} 件あります。")
        elif (num_series < 0).any():
            neg_count = int((num_series < 0).sum())
            errors.append(f"数値列 '{ncol}' に負の値（マイナス）が {neg_count} 件あります。")

    # 4. 論理整合性・異常値の警告チェック（エラーにはせず運用者へ通知）
    if not errors:
        if dataset_type == "ads_daily":
            invalid_clicks = int((df["clicks"] > df["impressions"]).sum())
            if invalid_clicks > 0:
                warnings.append(f"表示回数よりクリック数が多い行が {invalid_clicks} 件あります。")
        elif dataset_type == "ga4_daily":
            zero_sessions = int((df["sessions"] == 0).sum())
            if zero_sessions > 0:
                warnings.append(f"セッション数が0の行が {zero_sessions} 件含まれています。")
            over_engaged = int((df["engagedSessions"] > df["sessions"]).sum())
            if over_engaged > 0:
                warnings.append(f"エンゲージメントセッション数が総セッション数を上回る行が {over_engaged} 件あります。")

        # 重複キーチェック
        dup_count = int(df.duplicated(subset=schema["key_columns"]).sum())
        if dup_count > 0:
            warnings.append(f"取り込みデータ内にキー重複（{', '.join(schema['key_columns'])}）が {dup_count} 件あります（最新行で統合されます）。")

    is_valid = len(errors) == 0
    return is_valid, errors, warnings


def _backup_existing_file(target_path: str) -> Optional[str]:
    """既存ファイルを data/backups/ にタイムスタンプ付きでバックアップする"""
    if not os.path.exists(target_path):
        return None
    os.makedirs(BACKUP_DIR, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base_name = os.path.basename(target_path)
    backup_name = f"{os.path.splitext(base_name)[0]}_{timestamp}.csv"
    backup_path = os.path.join(BACKUP_DIR, backup_name)
    shutil.copy2(target_path, backup_path)
    return backup_path


def merge_and_save_dataset(
    new_df: pd.DataFrame,
    dataset_type: str,
    replace_all: bool = False,
    create_backup: bool = True
) -> Dict[str, Any]:
    """
    新規データを検証のうえ既存データと安全に統合（キー重複は新規データで上書き）して保存する。
    """
    is_valid, errors, warnings = validate_dataframe(new_df, dataset_type)
    if not is_valid:
        return {
            "success": False,
            "errors": errors,
            "warnings": warnings,
            "added_rows": 0,
            "total_rows": 0,
            "backup_path": None,
        }

    schema = DATASET_SCHEMAS[dataset_type]
    target_path = os.path.join(DATA_DIR, schema["filename"])
    backup_path = _backup_existing_file(target_path) if create_backup else None

    # 既存データの読み込み
    if not replace_all and os.path.exists(target_path):
        existing_df = pd.read_csv(target_path)
        before_count = len(existing_df)
        # 日付・キーの型を揃えて結合
        if schema["date_column"] == "date":
            existing_df["date"] = existing_df["date"].astype(str)
            new_df = new_df.copy()
            new_df["date"] = new_df["date"].astype(str)
        combined = pd.concat([existing_df, new_df], ignore_index=True)
        combined = combined.drop_duplicates(subset=schema["key_columns"], keep="last")
    else:
        before_count = 0
        combined = new_df.drop_duplicates(subset=schema["key_columns"], keep="last").copy()

    # ソートして保存
    sort_cols = [c for c in schema["key_columns"] if c in combined.columns]
    if sort_cols:
        combined = combined.sort_values(sort_cols).reset_index(drop=True)

    combined.to_csv(target_path, index=False, encoding="utf-8")
    after_count = len(combined)

    return {
        "success": True,
        "errors": [],
        "warnings": warnings,
        "before_rows": before_count,
        "after_rows": after_count,
        "net_added_rows": after_count - before_count,
        "backup_path": backup_path,
        "target_path": target_path,
    }


def save_course_master(df_courses: pd.DataFrame, create_backup: bool = True) -> Dict[str, Any]:
    """
    講座目標マスタを画面から直接更新・保存する (推奨要件 R-2 対応)
    """
    df_save = df_courses.copy()
    for dcol in ["recruitment_start", "recruitment_end", "course_start"]:
        if dcol in df_save.columns:
            df_save[dcol] = pd.to_datetime(df_save[dcol]).dt.strftime("%Y-%m-%d")
    return merge_and_save_dataset(df_save, "course_master", replace_all=True, create_backup=create_backup)


def check_all_existing_data() -> Dict[str, Dict[str, Any]]:
    """
    現在の data/ ディレクトリにある4つのCSVファイルを一括検証して状態を返す
    """
    results: Dict[str, Dict[str, Any]] = {}
    for dtype, schema in DATASET_SCHEMAS.items():
        path = os.path.join(DATA_DIR, schema["filename"])
        if not os.path.exists(path):
            results[dtype] = {
                "label": schema["label"],
                "exists": False,
                "is_valid": False,
                "rows": 0,
                "date_range": "-",
                "errors": [f"ファイルが見つかりません: {schema['filename']}"],
                "warnings": [],
            }
            continue

        df = pd.read_csv(path)
        is_valid, errors, warnings = validate_dataframe(df, dtype)
        date_range = "-"
        if schema["date_column"] and schema["date_column"] in df.columns and not df.empty:
            parsed = pd.to_datetime(df[schema["date_column"]].astype(str), format=schema["date_format"], errors="coerce")
            if parsed.notna().any():
                date_range = f"{parsed.min().strftime('%Y-%m-%d')} 〜 {parsed.max().strftime('%Y-%m-%d')}"

        results[dtype] = {
            "label": schema["label"],
            "exists": True,
            "is_valid": is_valid,
            "rows": len(df),
            "date_range": date_range,
            "errors": errors,
            "warnings": warnings,
        }
    return results


def main():
    parser = argparse.ArgumentParser(description="PJT02 マーケ数値管理 App データ検証・更新ツール (M-4)")
    parser.add_argument("--check", action="store_true", help="現在の data/ 内のCSVファイルを検証します")
    parser.add_argument("--update-dir", type=str, help="更新用CSVが入ったフォルダを指定して data/ にマージ反映します")
    args = parser.parse_args()

    if args.check:
        print("=== データ品質チェック開始 ===")
        res = check_all_existing_data()
        has_error = False
        for dtype, info in res.items():
            status = "OK" if info["is_valid"] else "NG"
            if not info["is_valid"]:
                has_error = True
            print(f"[{status}] {info['label']}: {info['rows']}行 (期間: {info['date_range']})")
            for err in info["errors"]:
                print(f"  [ERROR] {err}")
            for warn in info["warnings"]:
                print(f"  [WARN]  {warn}")
        print("=== チェック完了 ===")
        if has_error:
            exit(1)

    elif args.update_dir:
        if not os.path.isdir(args.update_dir):
            print(f"エラー: 指定されたフォルダが見つかりません: {args.update_dir}")
            exit(1)

        print(f"=== バッチ更新開始 (ソース: {args.update_dir}) ===")
        updated_any = False
        for dtype, schema in DATASET_SCHEMAS.items():
            src_file = os.path.join(args.update_dir, schema["filename"])
            if os.path.exists(src_file):
                updated_any = True
                new_df = pd.read_csv(src_file)
                replace_all = (dtype == "course_master")
                res = merge_and_save_dataset(new_df, dtype, replace_all=replace_all)
                if res["success"]:
                    print(f"[SUCCESS] {schema['filename']}: {res['before_rows']}行 -> {res['after_rows']}行 (純増 {res['net_added_rows']}行)")
                    if res["backup_path"]:
                        print(f"  バックアップ保存: {res['backup_path']}")
                else:
                    print(f"[FAILED]  {schema['filename']}: {res['errors']}")
        if not updated_any:
            print("更新対象のCSVファイルが見つかりませんでした。")
        print("=== バッチ更新完了 ===")
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
