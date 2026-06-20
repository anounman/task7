"""Data cleaning & quality assessment.

Detects missing values, duplicate customers, invalid records, outliers (IQR),
and inconsistencies, then produces a structured data-quality report plus a
cleaned DataFrame ready for import.
"""
from __future__ import annotations

import re
from typing import Any

import numpy as np
import pandas as pd

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _outlier_mask(series: pd.Series) -> pd.Series:
    s = pd.to_numeric(series, errors="coerce")
    q1, q3 = s.quantile(0.25), s.quantile(0.75)
    iqr = q3 - q1
    if iqr == 0 or np.isnan(iqr):
        return pd.Series(False, index=series.index)
    lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    return (s < lower) | (s > upper)


def assess_quality(df: pd.DataFrame) -> dict[str, Any]:
    """Return a structured data-quality report for a customer DataFrame."""
    total = len(df)
    report: dict[str, Any] = {
        "total_rows": total,
        "total_columns": len(df.columns),
        "issues": [],
        "missing_by_column": {},
        "outliers_by_column": {},
    }
    if total == 0:
        report["quality_score"] = 0.0
        report["issues"].append({"type": "empty", "severity": "error",
                                  "message": "Dataset is empty."})
        return report

    # Missing values
    missing = df.isna().sum()
    # Treat blank strings as missing too
    blank = (df.astype(str).apply(lambda c: c.str.strip() == "")).sum()
    missing_total = (missing + blank).to_dict()
    for col, n in missing_total.items():
        if n > 0:
            report["missing_by_column"][col] = int(n)

    # Duplicates (by customer_id if present, else full-row)
    dup_count = 0
    if "customer_id" in df.columns:
        dup_count = int(df.duplicated(subset=["customer_id"]).sum())
    else:
        dup_count = int(df.duplicated().sum())

    # Invalid records
    invalid_emails = 0
    if "email" in df.columns:
        non_null = df["email"].dropna().astype(str)
        non_null = non_null[non_null.str.strip() != ""]
        invalid_emails = int((~non_null.apply(lambda x: bool(EMAIL_RE.match(x)))).sum())

    invalid_age = 0
    if "age" in df.columns:
        age = pd.to_numeric(df["age"], errors="coerce")
        invalid_age = int(((age < 0) | (age > 120)).sum())

    # Outliers on numeric columns
    numeric_cols = df.select_dtypes(include=[np.number]).columns
    total_outliers = 0
    for col in numeric_cols:
        mask = _outlier_mask(df[col])
        n = int(mask.sum())
        if n > 0:
            report["outliers_by_column"][col] = n
            total_outliers += n

    # Assemble issues with severities
    def add(type_, severity, message, count):
        if count > 0:
            report["issues"].append({
                "type": type_, "severity": severity,
                "message": message, "count": int(count),
            })

    add("missing_values", "warning",
        "Records with missing/blank values", int(sum(report["missing_by_column"].values())))
    add("duplicate_customers", "error", "Duplicate customer records", dup_count)
    add("invalid_email", "error", "Records with invalid email", invalid_emails)
    add("invalid_age", "warning", "Records with invalid age (<0 or >120)", invalid_age)
    add("outliers", "info", "Outlier values detected (IQR rule)", total_outliers)

    # Quality score: 1 - weighted penalty share.
    penalties = (
        dup_count * 1.0
        + invalid_emails * 1.0
        + invalid_age * 0.5
        + sum(report["missing_by_column"].values()) * 0.3
        + total_outliers * 0.1
    )
    denom = max(total * 2.0, 1.0)
    report["quality_score"] = round(max(0.0, 1.0 - penalties / denom), 3)
    report["duplicate_count"] = dup_count
    report["invalid_email_count"] = invalid_emails
    report["invalid_age_count"] = invalid_age
    report["outlier_count"] = total_outliers
    return report


def clean(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Clean the DataFrame and return (cleaned_df, actions_taken)."""
    actions: dict[str, Any] = {}
    out = df.copy()

    # Drop duplicate customers
    before = len(out)
    if "customer_id" in out.columns:
        out = out.drop_duplicates(subset=["customer_id"], keep="first")
    else:
        out = out.drop_duplicates()
    actions["duplicates_removed"] = before - len(out)

    # Normalize blanks to NaN
    out = out.replace(r"^\s*$", np.nan, regex=True)

    # Clip impossible ages
    if "age" in out.columns:
        age = pd.to_numeric(out["age"], errors="coerce")
        out["age"] = age.where((age >= 0) & (age <= 120))
        actions["ages_clipped"] = int(((age < 0) | (age > 120)).sum())

    # Fill numeric missing with median, categorical with mode/"unknown"
    for col in out.columns:
        if out[col].isna().any():
            if pd.api.types.is_numeric_dtype(out[col]):
                out[col] = out[col].fillna(out[col].median())
            else:
                mode = out[col].mode()
                out[col] = out[col].fillna(mode.iloc[0] if not mode.empty else "unknown")

    actions["rows_after_clean"] = len(out)
    return out, actions
