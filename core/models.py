from pydantic import BaseModel, Field
from typing import Any, Optional, Dict, List, Union
from enum import Enum


class FillMethod(str, Enum):
    MEAN = "mean"
    MEDIAN = "median"
    MODE = "mode"
    CUSTOM = "custom"


class DataType(str, Enum):
    INTEGER = "integer"
    FLOAT = "float"
    DATETIME = "datetime"
    STRING = "string"
    BOOLEAN = "boolean"
    CATEGORICAL = "categorical"
    UNKNOWN = "unknown"


class ColumnInfo(BaseModel):
    name: str
    inferred_type: DataType
    nullable: bool
    unique_count: int
    missing_count: int
    missing_percentage: float
    sample_values: List[Any]
    outlier_count: Optional[int] = None


class DataAnalysis(BaseModel):
    rows_count: int
    columns_count: int
    columns: Dict[str, ColumnInfo]
    duplicate_rows_count: int
    total_missing_cells: int
    total_outliers_count: int
    memory_usage: float


class FillMissingParams(BaseModel):
    columns: Optional[List[str]] = None
    method: FillMethod = FillMethod.MEAN
    custom_value: Optional[Any] = None


class ChangeRecord(BaseModel):
    operation: str
    description: str
    timestamp: float
    affected_rows: int
    affected_columns: Optional[List[str]] = None
    details: Optional[Dict[str, Any]] = None


class FilterCondition(BaseModel):
    column: str
    operator: str
    value: Any


class BatchReplaceParams(BaseModel):
    filter_conditions: List[FilterCondition]
    replace_column: str
    new_value: Any


class RegexExtractParams(BaseModel):
    source_column: str
    pattern: str
    new_column: str
    group: int = 0


class ColumnSplitParams(BaseModel):
    source_column: str
    delimiter: str
    new_columns: List[str]
    keep_original: bool = False


class ColumnMergeParams(BaseModel):
    source_columns: List[str]
    new_column: str
    separator: str = ""
    keep_original: bool = False


class PivotParams(BaseModel):
    index: List[str]
    columns: List[str]
    values: List[str]
    aggfunc: str = "mean"


class ChangeDtypeParams(BaseModel):
    column: str
    new_type: DataType


class StandardizeDateParams(BaseModel):
    columns: Optional[List[str]] = None
    target_format: str = "%Y-%m-%d"


class TrimSpacesParams(BaseModel):
    columns: Optional[List[str]] = None


class OneClickCleanParams(BaseModel):
    fill_method: FillMethod = FillMethod.MEAN
    custom_fill_value: Optional[Any] = None
    remove_duplicates: bool = True
    fix_dtypes: bool = True
    standardize_dates: bool = True
    trim_spaces: bool = True


class ExportFormat(str, Enum):
    CSV = "csv"
    EXCEL = "excel"
