import pandas as pd
import numpy as np
import re
from typing import List, Optional, Any, Dict, Tuple
from .models import (
    FillMethod, DataType, FillMissingParams, FilterCondition,
    BatchReplaceParams, RegexExtractParams, ColumnSplitParams,
    ColumnMergeParams, PivotParams, ChangeDtypeParams,
    StandardizeDateParams, TrimSpacesParams, OneClickCleanParams
)


OPERATOR_MAP = {
    '==': lambda s, v: s == v,
    '!=': lambda s, v: s != v,
    '>': lambda s, v: s > v,
    '<': lambda s, v: s < v,
    '>=': lambda s, v: s >= v,
    '<=': lambda s, v: s <= v,
    'contains': lambda s, v: s.astype(str).str.contains(str(v), case=False, na=False),
    'startswith': lambda s, v: s.astype(str).str.startswith(str(v), na=False),
    'endswith': lambda s, v: s.astype(str).str.endswith(str(v), na=False),
    'isnull': lambda s, v: s.isna(),
    'notnull': lambda s, v: s.notna(),
}


def apply_filters(df: pd.DataFrame, conditions: List[FilterCondition]) -> pd.Series:
    mask = pd.Series([True] * len(df))
    for cond in conditions:
        if cond.column not in df.columns:
            continue
        op_func = OPERATOR_MAP.get(cond.operator)
        if op_func:
            col_mask = op_func(df[cond.column], cond.value)
            mask &= col_mask
    return mask


def fill_missing_values(df: pd.DataFrame, params: FillMissingParams) -> Tuple[pd.DataFrame, int, Dict[str, Any]]:
    result_df = df.copy()
    columns = params.columns if params.columns else df.columns[df.isna().any()].tolist()
    total_filled = 0
    fill_details = {}
    
    for col in columns:
        if col not in result_df.columns or result_df[col].isna().sum() == 0:
            continue
        
        missing_count = result_df[col].isna().sum()
        fill_value = None
        
        if params.method == FillMethod.MEAN:
            if pd.api.types.is_numeric_dtype(result_df[col]):
                fill_value = result_df[col].mean()
            else:
                continue
        elif params.method == FillMethod.MEDIAN:
            if pd.api.types.is_numeric_dtype(result_df[col]):
                fill_value = result_df[col].median()
            else:
                continue
        elif params.method == FillMethod.MODE:
            mode_values = result_df[col].mode()
            if len(mode_values) > 0:
                fill_value = mode_values.iloc[0]
        elif params.method == FillMethod.CUSTOM:
            fill_value = params.custom_value
        
        if fill_value is not None:
            result_df[col] = result_df[col].fillna(fill_value)
            total_filled += missing_count
            fill_details[col] = {
                'method': params.method.value,
                'fill_value': fill_value,
                'filled_count': int(missing_count)
            }
    
    return result_df, total_filled, fill_details


def remove_duplicates(df: pd.DataFrame) -> Tuple[pd.DataFrame, int]:
    result_df = df.drop_duplicates()
    removed_count = len(df) - len(result_df)
    return result_df, removed_count


def change_dtype(df: pd.DataFrame, params: ChangeDtypeParams) -> Tuple[pd.DataFrame, int]:
    result_df = df.copy()
    col = params.column
    if col not in result_df.columns:
        return result_df, 0
    
    try:
        if params.new_type == DataType.INTEGER:
            result_df[col] = pd.to_numeric(result_df[col], errors='coerce').astype('Int64')
        elif params.new_type == DataType.FLOAT:
            result_df[col] = pd.to_numeric(result_df[col], errors='coerce')
        elif params.new_type == DataType.DATETIME:
            result_df[col] = pd.to_datetime(result_df[col], errors='coerce')
        elif params.new_type == DataType.STRING:
            result_df[col] = result_df[col].astype(str).replace('nan', np.nan)
        elif params.new_type == DataType.BOOLEAN:
            result_df[col] = result_df[col].map({'True': True, 'False': False, '1': True, '0': False, True: True, False: False}).astype('boolean')
    except (ValueError, TypeError):
        return df, 0
    
    converted_count = len(result_df)
    return result_df, converted_count


def standardize_date_formats(df: pd.DataFrame, params: StandardizeDateParams) -> Tuple[pd.DataFrame, List[str], int]:
    result_df = df.copy()
    columns = params.columns or []
    affected_cols = []
    total_affected = 0
    
    if not columns:
        for col in result_df.columns:
            try:
                pd.to_datetime(result_df[col].dropna().head(100), errors='raise')
                columns.append(col)
            except (ValueError, TypeError):
                continue
    
    for col in columns:
        if col not in result_df.columns:
            continue
        try:
            original = result_df[col].copy()
            parsed = pd.to_datetime(result_df[col], errors='coerce')
            formatted = parsed.dt.strftime(params.target_format)
            
            changed_mask = (original.astype(str) != formatted.astype(str)) & original.notna()
            changed_count = int(changed_mask.sum())
            
            if changed_count > 0:
                result_df[col] = formatted
                affected_cols.append(col)
                total_affected += changed_count
        except (ValueError, TypeError):
            continue
    
    return result_df, affected_cols, total_affected


def trim_spaces(df: pd.DataFrame, params: TrimSpacesParams) -> Tuple[pd.DataFrame, List[str], int]:
    result_df = df.copy()
    columns = params.columns or result_df.select_dtypes(include=['object']).columns.tolist()
    affected_cols = []
    total_trimmed = 0
    
    for col in columns:
        if col not in result_df.columns or not pd.api.types.is_string_dtype(result_df[col]):
            continue
        
        original = result_df[col].copy()
        trimmed = result_df[col].astype(str).str.strip()
        trimmed = trimmed.where(original.notna(), np.nan)
        
        changed_mask = (original.astype(str) != trimmed) & original.notna()
        changed_count = int(changed_mask.sum())
        
        if changed_count > 0:
            result_df[col] = trimmed
            affected_cols.append(col)
            total_trimmed += changed_count
    
    return result_df, affected_cols, total_trimmed


def batch_replace(df: pd.DataFrame, params: BatchReplaceParams) -> Tuple[pd.DataFrame, int]:
    result_df = df.copy()
    mask = apply_filters(result_df, params.filter_conditions)
    replaced_count = int(mask.sum())
    
    if replaced_count > 0 and params.replace_column in result_df.columns:
        result_df.loc[mask, params.replace_column] = params.new_value
    
    return result_df, replaced_count


def regex_extract(df: pd.DataFrame, params: RegexExtractParams) -> Tuple[pd.DataFrame, int]:
    result_df = df.copy()
    if params.source_column not in result_df.columns:
        return result_df, 0
    
    try:
        extracted = result_df[params.source_column].astype(str).str.extract(
            params.pattern, expand=True
        )
        
        if params.group >= len(extracted.columns):
            return result_df, 0
        
        result_df[params.new_column] = extracted.iloc[:, params.group]
        result_df[params.new_column] = result_df[params.new_column].where(
            result_df[params.source_column].notna(), np.nan
        )
        
        extracted_count = int(result_df[params.new_column].notna().sum())
        return result_df, extracted_count
    except re.error:
        return result_df, 0


def split_column(df: pd.DataFrame, params: ColumnSplitParams) -> Tuple[pd.DataFrame, int]:
    result_df = df.copy()
    if params.source_column not in result_df.columns:
        return result_df, 0
    
    try:
        split_data = result_df[params.source_column].astype(str).str.split(
            params.delimiter, n=len(params.new_columns)-1, expand=True
        )
        
        for i, new_col in enumerate(params.new_columns):
            if i < len(split_data.columns):
                result_df[new_col] = split_data.iloc[:, i]
                result_df[new_col] = result_df[new_col].where(
                    result_df[params.source_column].notna(), np.nan
                )
            else:
                result_df[new_col] = np.nan
        
        if not params.keep_original:
            result_df = result_df.drop(columns=[params.source_column])
        
        split_count = len(result_df)
        return result_df, split_count
    except Exception:
        return result_df, 0


def merge_columns(df: pd.DataFrame, params: ColumnMergeParams) -> Tuple[pd.DataFrame, int]:
    result_df = df.copy()
    for col in params.source_columns:
        if col not in result_df.columns:
            return result_df, 0
    
    try:
        merged = result_df[params.source_columns].astype(str).agg(
            params.separator.join, axis=1
        )
        
        for col in params.source_columns:
            merged = merged.where(
                ~(result_df[col].isna() & result_df[params.source_columns].isna().all(axis=1)),
                np.nan
            )
        
        result_df[params.new_column] = merged
        
        if not params.keep_original:
            result_df = result_df.drop(columns=params.source_columns)
        
        merge_count = int(result_df[params.new_column].notna().sum())
        return result_df, merge_count
    except Exception:
        return result_df, 0


def create_pivot_table(df: pd.DataFrame, params: PivotParams) -> Tuple[pd.DataFrame, int]:
    try:
        pivot_df = df.pivot_table(
            index=params.index,
            columns=params.columns,
            values=params.values,
            aggfunc=params.aggfunc,
            fill_value=np.nan
        ).reset_index()
        
        if isinstance(pivot_df.columns, pd.MultiIndex):
            pivot_df.columns = ['_'.join(filter(None, map(str, col))) for col in pivot_df.columns.values]
        
        return pivot_df, len(pivot_df)
    except Exception:
        return df, 0


def one_click_clean(df: pd.DataFrame, params: OneClickCleanParams) -> Tuple[pd.DataFrame, List[Dict[str, Any]]]:
    result_df = df.copy()
    operations = []
    
    if params.trim_spaces:
        result_df, affected_cols, trimmed_count = trim_spaces(result_df, TrimSpacesParams())
        if trimmed_count > 0:
            operations.append({
                'operation': 'trim_spaces',
                'description': f'Removed leading/trailing spaces from {len(affected_cols)} columns, {trimmed_count} cells affected',
                'affected_count': trimmed_count
            })
    
    if params.standardize_dates:
        result_df, affected_cols, date_count = standardize_date_formats(
            result_df, StandardizeDateParams()
        )
        if date_count > 0:
            operations.append({
                'operation': 'standardize_dates',
                'description': f'Standardized date format in {len(affected_cols)} columns, {date_count} cells affected',
                'affected_count': date_count
            })
    
    if params.fix_dtypes:
        for col in result_df.columns:
            series = result_df[col]
            non_null = series.dropna()
            if len(non_null) == 0:
                continue
            
            try:
                if pd.api.types.is_float_dtype(series):
                    converted = pd.to_numeric(series, errors='coerce')
                    if converted.dropna().apply(lambda x: x.is_integer() if pd.notna(x) else True).all():
                        result_df[col] = converted.astype('Int64')
                        operations.append({
                            'operation': 'fix_dtype',
                            'description': f'Converted column "{col}" from float to integer',
                            'affected_count': len(result_df)
                        })
                    continue
            except (ValueError, TypeError):
                pass
            
            try:
                pd.to_datetime(non_null.head(100), errors='raise')
                if not pd.api.types.is_datetime64_any_dtype(series):
                    result_df[col] = pd.to_datetime(series, errors='coerce')
                    operations.append({
                        'operation': 'fix_dtype',
                        'description': f'Converted column "{col}" to datetime type',
                        'affected_count': len(result_df)
                    })
                    continue
            except (ValueError, TypeError):
                pass
            
            try:
                pd.to_numeric(non_null.head(100), errors='raise')
                if not pd.api.types.is_numeric_dtype(series):
                    result_df[col] = pd.to_numeric(series, errors='coerce')
                    operations.append({
                        'operation': 'fix_dtype',
                        'description': f'Converted column "{col}" to numeric type',
                        'affected_count': len(result_df)
                    })
            except (ValueError, TypeError):
                pass
    
    fill_params = FillMissingParams(
        method=params.fill_method,
        custom_value=params.custom_fill_value
    )
    result_df, filled_count, fill_details = fill_missing_values(result_df, fill_params)
    if filled_count > 0:
        operations.append({
            'operation': 'fill_missing',
            'description': f'Filled {filled_count} missing values using {params.fill_method.value} method',
            'affected_count': filled_count,
            'details': fill_details
        })
    
    if params.remove_duplicates:
        result_df, removed_count = remove_duplicates(result_df)
        if removed_count > 0:
            operations.append({
                'operation': 'remove_duplicates',
                'description': f'Removed {removed_count} duplicate rows',
                'affected_count': removed_count
            })
    
    return result_df, operations
