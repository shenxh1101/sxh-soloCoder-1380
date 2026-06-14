import pandas as pd
from typing import List, Dict, Any
from .models import ChangeRecord, DataAnalysis
from .analyzer import analyze_dataframe
import json
from datetime import datetime


def generate_quality_report(
    original_df: pd.DataFrame,
    cleaned_df: pd.DataFrame,
    change_log: List[ChangeRecord],
    filename: str
) -> Dict[str, Any]:
    original_analysis = analyze_dataframe(original_df)
    cleaned_analysis = analyze_dataframe(cleaned_df)
    
    operations_summary = []
    for record in change_log:
        operations_summary.append({
            'operation': record.operation,
            'description': record.description,
            'timestamp': datetime.fromtimestamp(record.timestamp).strftime('%Y-%m-%d %H:%M:%S'),
            'affected_rows': record.affected_rows,
            'affected_columns': record.affected_columns,
            'details': record.details
        })
    
    quality_metrics = {
        'original': {
            'rows': original_analysis.rows_count,
            'columns': original_analysis.columns_count,
            'missing_cells': original_analysis.total_missing_cells,
            'missing_percentage': round(
                (original_analysis.total_missing_cells / (original_analysis.rows_count * original_analysis.columns_count)) * 100,
                2
            ) if original_analysis.rows_count > 0 and original_analysis.columns_count > 0 else 0.0,
            'duplicate_rows': original_analysis.duplicate_rows_count,
            'outliers': original_analysis.total_outliers_count,
            'memory_mb': original_analysis.memory_usage
        },
        'cleaned': {
            'rows': cleaned_analysis.rows_count,
            'columns': cleaned_analysis.columns_count,
            'missing_cells': cleaned_analysis.total_missing_cells,
            'missing_percentage': round(
                (cleaned_analysis.total_missing_cells / (cleaned_analysis.rows_count * cleaned_analysis.columns_count)) * 100,
                2
            ) if cleaned_analysis.rows_count > 0 and cleaned_analysis.columns_count > 0 else 0.0,
            'duplicate_rows': cleaned_analysis.duplicate_rows_count,
            'outliers': cleaned_analysis.total_outliers_count,
            'memory_mb': cleaned_analysis.memory_usage
        }
    }
    
    improvements = {
        'rows_removed': original_analysis.rows_count - cleaned_analysis.rows_count,
        'missing_cells_fixed': original_analysis.total_missing_cells - cleaned_analysis.total_missing_cells,
        'duplicates_removed': original_analysis.duplicate_rows_count - cleaned_analysis.duplicate_rows_count,
        'memory_saved_mb': round(original_analysis.memory_usage - cleaned_analysis.memory_usage, 2)
    }
    
    column_changes = {}
    for col in original_analysis.columns:
        if col in cleaned_analysis.columns:
            orig_col = original_analysis.columns[col]
            clean_col = cleaned_analysis.columns[col]
            column_changes[col] = {
                'original_type': orig_col.inferred_type.value,
                'cleaned_type': clean_col.inferred_type.value,
                'original_missing': orig_col.missing_count,
                'cleaned_missing': clean_col.missing_count,
                'missing_fixed': orig_col.missing_count - clean_col.missing_count,
                'type_changed': orig_col.inferred_type != clean_col.inferred_type
            }
    
    new_columns = [col for col in cleaned_analysis.columns if col not in original_analysis.columns]
    removed_columns = [col for col in original_analysis.columns if col not in cleaned_analysis.columns]
    
    report = {
        'filename': filename,
        'generated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'quality_metrics': quality_metrics,
        'improvements': improvements,
        'operations_performed': operations_summary,
        'total_operations': len(change_log),
        'column_changes': column_changes,
        'new_columns': new_columns,
        'removed_columns': removed_columns
    }
    
    return report


def generate_report_text(report: Dict[str, Any]) -> str:
    lines = []
    lines.append("=" * 60)
    lines.append("DATA QUALITY REPORT")
    lines.append("=" * 60)
    lines.append(f"File: {report['filename']}")
    lines.append(f"Generated at: {report['generated_at']}")
    lines.append("")
    
    lines.append("-" * 60)
    lines.append("QUALITY METRICS")
    lines.append("-" * 60)
    
    metrics = report['quality_metrics']
    lines.append(f"{'Metric':<30} {'Original':>15} {'Cleaned':>15}")
    lines.append("-" * 60)
    lines.append(f"{'Rows':<30} {metrics['original']['rows']:>15} {metrics['cleaned']['rows']:>15}")
    lines.append(f"{'Columns':<30} {metrics['original']['columns']:>15} {metrics['cleaned']['columns']:>15}")
    lines.append(f"{'Missing cells':<30} {metrics['original']['missing_cells']:>15} {metrics['cleaned']['missing_cells']:>15}")
    lines.append(f"{'Missing %':<30} {metrics['original']['missing_percentage']:>14}% {metrics['cleaned']['missing_percentage']:>14}%")
    lines.append(f"{'Duplicate rows':<30} {metrics['original']['duplicate_rows']:>15} {metrics['cleaned']['duplicate_rows']:>15}")
    lines.append(f"{'Outliers':<30} {metrics['original']['outliers']:>15} {metrics['cleaned']['outliers']:>15}")
    lines.append(f"{'Memory (MB)':<30} {metrics['original']['memory_mb']:>15} {metrics['cleaned']['memory_mb']:>15}")
    lines.append("")
    
    lines.append("-" * 60)
    lines.append("IMPROVEMENTS")
    lines.append("-" * 60)
    improvements = report['improvements']
    lines.append(f"Rows removed: {improvements['rows_removed']}")
    lines.append(f"Missing cells fixed: {improvements['missing_cells_fixed']}")
    lines.append(f"Duplicates removed: {improvements['duplicates_removed']}")
    lines.append(f"Memory saved: {improvements['memory_saved_mb']} MB")
    lines.append("")
    
    lines.append("-" * 60)
    lines.append(f"OPERATIONS PERFORMED ({report['total_operations']} total)")
    lines.append("-" * 60)
    
    for i, op in enumerate(report['operations_performed'], 1):
        lines.append(f"{i}. [{op['timestamp']}] {op['description']}")
        lines.append(f"   Affected rows: {op['affected_rows']}")
        if op['affected_columns']:
            lines.append(f"   Affected columns: {', '.join(op['affected_columns'])}")
        lines.append("")
    
    if report['new_columns']:
        lines.append(f"New columns: {', '.join(report['new_columns'])}")
    if report['removed_columns']:
        lines.append(f"Removed columns: {', '.join(report['removed_columns'])}")
    lines.append("")
    
    lines.append("-" * 60)
    lines.append("COLUMN CHANGES")
    lines.append("-" * 60)
    
    for col, changes in report['column_changes'].items():
        if changes['missing_fixed'] > 0 or changes['type_changed']:
            lines.append(f"Column: {col}")
            if changes['type_changed']:
                lines.append(f"  Type: {changes['original_type']} -> {changes['cleaned_type']}")
            if changes['missing_fixed'] > 0:
                lines.append(f"  Missing values: {changes['original_missing']} -> {changes['cleaned_missing']} (fixed: {changes['missing_fixed']})")
            lines.append("")
    
    lines.append("=" * 60)
    lines.append("END OF REPORT")
    lines.append("=" * 60)
    
    return "\n".join(lines)


def report_to_json(report: Dict[str, Any]) -> str:
    return json.dumps(report, indent=2, ensure_ascii=False)
