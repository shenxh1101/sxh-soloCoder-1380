import pandas as pd
import numpy as np
from typing import Dict, List, Any
from .models import ColumnInfo, DataAnalysis, DataType


def infer_data_type(series: pd.Series) -> DataType:
    if pd.api.types.is_bool_dtype(series):
        return DataType.BOOLEAN
    elif pd.api.types.is_integer_dtype(series):
        return DataType.INTEGER
    elif pd.api.types.is_float_dtype(series):
        return DataType.FLOAT
    elif pd.api.types.is_datetime64_any_dtype(series):
        return DataType.DATETIME
    
    non_null = series.dropna()
    if len(non_null) == 0:
        return DataType.UNKNOWN
    
    try:
        pd.to_datetime(non_null.head(100), errors='raise')
        return DataType.DATETIME
    except (ValueError, TypeError):
        pass
    
    try:
        pd.to_numeric(non_null.head(100), errors='raise')
        return DataType.FLOAT
    except (ValueError, TypeError):
        pass
    
    unique_ratio = non_null.nunique() / len(non_null)
    if unique_ratio < 0.1 and non_null.nunique() <= 20:
        return DataType.CATEGORICAL
    
    return DataType.STRING


def detect_outliers_iqr(series: pd.Series) -> int:
    if not pd.api.types.is_numeric_dtype(series):
        return 0
    
    non_null = series.dropna()
    if len(non_null) < 4:
        return 0
    
    q1 = non_null.quantile(0.25)
    q3 = non_null.quantile(0.75)
    iqr = q3 - q1
    lower_bound = q1 - 1.5 * iqr
    upper_bound = q3 + 1.5 * iqr
    
    outliers = ((non_null < lower_bound) | (non_null > upper_bound)).sum()
    return int(outliers)


def analyze_column(name: str, series: pd.Series) -> ColumnInfo:
    inferred_type = infer_data_type(series)
    missing_count = int(series.isna().sum())
    total_count = len(series)
    
    unique_count = int(series.nunique(dropna=True))
    non_null = series.dropna()
    sample_values = non_null.head(5).tolist()
    sample_values = [v.item() if hasattr(v, 'item') else v for v in sample_values]
    
    outlier_count = detect_outliers_iqr(series) if inferred_type in (DataType.INTEGER, DataType.FLOAT) else None
    
    return ColumnInfo(
        name=name,
        inferred_type=inferred_type,
        nullable=missing_count > 0,
        unique_count=unique_count,
        missing_count=missing_count,
        missing_percentage=round((missing_count / total_count) * 100, 2) if total_count > 0 else 0.0,
        sample_values=sample_values,
        outlier_count=outlier_count
    )


def analyze_dataframe(df: pd.DataFrame) -> DataAnalysis:
    columns_info: Dict[str, ColumnInfo] = {}
    total_missing = 0
    total_outliers = 0
    
    for col in df.columns:
        col_info = analyze_column(col, df[col])
        columns_info[col] = col_info
        total_missing += col_info.missing_count
        if col_info.outlier_count is not None:
            total_outliers += col_info.outlier_count
    
    duplicate_count = int(df.duplicated().sum())
    memory_usage = round(df.memory_usage(deep=True).sum() / (1024 * 1024), 2)
    
    return DataAnalysis(
        rows_count=len(df),
        columns_count=len(df.columns),
        columns=columns_info,
        duplicate_rows_count=duplicate_count,
        total_missing_cells=total_missing,
        total_outliers_count=total_outliers,
        memory_usage=memory_usage
    )


def df_to_dict_records(df: pd.DataFrame, limit: int = 100) -> List[Dict[str, Any]]:
    result = []
    for _, row in df.head(limit).iterrows():
        row_dict = {}
        for col in df.columns:
            val = row[col]
            if pd.isna(val):
                row_dict[col] = None
            elif hasattr(val, 'item'):
                row_dict[col] = val.item()
            else:
                row_dict[col] = val
        result.append(row_dict)
    return result
