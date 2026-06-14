from fastapi import FastAPI, UploadFile, File, HTTPException, Header, Depends
from fastapi.responses import FileResponse, JSONResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
import pandas as pd
import io
import os
import tempfile
from typing import Optional
from core.models import (
    FillMissingParams, BatchReplaceParams, RegexExtractParams,
    ColumnSplitParams, ColumnMergeParams, PivotParams,
    ChangeDtypeParams, StandardizeDateParams, TrimSpacesParams,
    OneClickCleanParams, ExportFormat
)
from core.session import session_manager
from core.analyzer import analyze_dataframe, df_to_dict_records
from core.cleaner import (
    fill_missing_values, remove_duplicates, change_dtype,
    standardize_date_formats, trim_spaces, batch_replace,
    regex_extract, split_column, merge_columns, create_pivot_table,
    one_click_clean
)
from core.report import generate_quality_report, generate_report_text, report_to_json


app = FastAPI(title="CSV Data Cleaning Tool", version="1.0.0")

app.mount("/static", StaticFiles(directory="static"), name="static")


def get_session(session_id: str):
    session = session_manager.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


def get_session_header(x_session_id: Optional[str] = Header(None)):
    if not x_session_id:
        raise HTTPException(status_code=400, detail="Session ID required")
    return get_session(x_session_id)


@app.get("/", response_class=HTMLResponse)
async def root():
    with open("templates/index.html", "r", encoding="utf-8") as f:
        return f.read()


@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...)):
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file selected")
    
    if not file.filename.endswith('.csv'):
        raise HTTPException(status_code=400, detail="Please upload a CSV file")
    
    try:
        contents = await file.read()
        df = pd.read_csv(io.BytesIO(contents))
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to parse CSV: {str(e)}")
    
    session = session_manager.create_session(df, file.filename)
    analysis = analyze_dataframe(df)
    
    return {
        "session_id": session.session_id,
        "filename": session.filename,
        "analysis": analysis.model_dump(),
        "preview": df_to_dict_records(df, limit=100)
    }


@app.get("/api/data")
async def get_data(session = Depends(get_session_header), limit: int = 100):
    df = session.current_df
    analysis = analyze_dataframe(df)
    
    return {
        "analysis": analysis.model_dump(),
        "preview": df_to_dict_records(df, limit=limit),
        "can_undo": session.can_undo,
        "can_redo": session.can_redo,
        "change_log": [record.model_dump() for record in session.change_log]
    }


@app.post("/api/clean/fill-missing")
async def api_fill_missing(params: FillMissingParams, session = Depends(get_session_header)):
    df = session.current_df
    new_df, filled_count, details = fill_missing_values(df, params)
    
    if filled_count == 0:
        return {"affected_rows": 0, "preview": df_to_dict_records(new_df)}
    
    record = session.update_dataframe(
        new_df,
        operation_name="fill_missing",
        description=f"Filled {filled_count} missing values using {params.method.value} method",
        affected_rows=filled_count,
        affected_columns=params.columns if params.columns else list(details.keys()),
        details=details
    )
    
    return {
        "change_record": record.model_dump(),
        "affected_rows": filled_count,
        "analysis": analyze_dataframe(new_df).model_dump(),
        "preview": df_to_dict_records(new_df),
        "can_undo": session.can_undo,
        "can_redo": session.can_redo
    }


@app.post("/api/clean/remove-duplicates")
async def api_remove_duplicates(session = Depends(get_session_header)):
    df = session.current_df
    new_df, removed_count = remove_duplicates(df)
    
    if removed_count == 0:
        return {"affected_rows": 0, "preview": df_to_dict_records(new_df)}
    
    record = session.update_dataframe(
        new_df,
        operation_name="remove_duplicates",
        description=f"Removed {removed_count} duplicate rows",
        affected_rows=removed_count
    )
    
    return {
        "change_record": record.model_dump(),
        "affected_rows": removed_count,
        "analysis": analyze_dataframe(new_df).model_dump(),
        "preview": df_to_dict_records(new_df),
        "can_undo": session.can_undo,
        "can_redo": session.can_redo
    }


@app.post("/api/clean/change-dtype")
async def api_change_dtype(params: ChangeDtypeParams, session = Depends(get_session_header)):
    df = session.current_df
    new_df, converted_count = change_dtype(df, params)
    
    if converted_count == 0:
        return {"affected_rows": 0, "preview": df_to_dict_records(new_df)}
    
    record = session.update_dataframe(
        new_df,
        operation_name="change_dtype",
        description=f'Changed column "{params.column}" data type to {params.new_type.value}',
        affected_rows=converted_count,
        affected_columns=[params.column]
    )
    
    return {
        "change_record": record.model_dump(),
        "affected_rows": converted_count,
        "analysis": analyze_dataframe(new_df).model_dump(),
        "preview": df_to_dict_records(new_df),
        "can_undo": session.can_undo,
        "can_redo": session.can_redo
    }


@app.post("/api/clean/standardize-dates")
async def api_standardize_dates(params: StandardizeDateParams, session = Depends(get_session_header)):
    df = session.current_df
    new_df, affected_cols, total_affected = standardize_date_formats(df, params)
    
    if total_affected == 0:
        return {"affected_rows": 0, "preview": df_to_dict_records(new_df)}
    
    record = session.update_dataframe(
        new_df,
        operation_name="standardize_dates",
        description=f'Standardized date format in {len(affected_cols)} columns using format "{params.target_format}"',
        affected_rows=total_affected,
        affected_columns=affected_cols
    )
    
    return {
        "change_record": record.model_dump(),
        "affected_rows": total_affected,
        "analysis": analyze_dataframe(new_df).model_dump(),
        "preview": df_to_dict_records(new_df),
        "can_undo": session.can_undo,
        "can_redo": session.can_redo
    }


@app.post("/api/clean/trim-spaces")
async def api_trim_spaces(params: TrimSpacesParams, session = Depends(get_session_header)):
    df = session.current_df
    new_df, affected_cols, total_trimmed = trim_spaces(df, params)
    
    if total_trimmed == 0:
        return {"affected_rows": 0, "preview": df_to_dict_records(new_df)}
    
    record = session.update_dataframe(
        new_df,
        operation_name="trim_spaces",
        description=f"Removed leading/trailing spaces from {len(affected_cols)} columns",
        affected_rows=total_trimmed,
        affected_columns=affected_cols
    )
    
    return {
        "change_record": record.model_dump(),
        "affected_rows": total_trimmed,
        "analysis": analyze_dataframe(new_df).model_dump(),
        "preview": df_to_dict_records(new_df),
        "can_undo": session.can_undo,
        "can_redo": session.can_redo
    }


@app.post("/api/clean/one-click")
async def api_one_click_clean(params: OneClickCleanParams, session = Depends(get_session_header)):
    df = session.current_df
    new_df, operations = one_click_clean(df, params)
    
    if not operations:
        return {"affected_rows": 0, "preview": df_to_dict_records(new_df)}
    
    total_affected = sum(op['affected_count'] for op in operations)
    
    record = session.update_dataframe(
        new_df,
        operation_name="one_click_clean",
        description=f"One-click cleaning: {len(operations)} operations performed, affecting {total_affected} cells/rows",
        affected_rows=total_affected,
        details={"operations": operations}
    )
    
    return {
        "change_record": record.model_dump(),
        "affected_rows": total_affected,
        "operations": operations,
        "analysis": analyze_dataframe(new_df).model_dump(),
        "preview": df_to_dict_records(new_df),
        "can_undo": session.can_undo,
        "can_redo": session.can_redo
    }


@app.post("/api/advanced/batch-replace")
async def api_batch_replace(params: BatchReplaceParams, session = Depends(get_session_header)):
    df = session.current_df
    new_df, replaced_count = batch_replace(df, params)
    
    if replaced_count == 0:
        return {"affected_rows": 0, "preview": df_to_dict_records(new_df)}
    
    record = session.update_dataframe(
        new_df,
        operation_name="batch_replace",
        description=f'Batch replaced {replaced_count} values in column "{params.replace_column}"',
        affected_rows=replaced_count,
        affected_columns=[params.replace_column]
    )
    
    return {
        "change_record": record.model_dump(),
        "affected_rows": replaced_count,
        "analysis": analyze_dataframe(new_df).model_dump(),
        "preview": df_to_dict_records(new_df),
        "can_undo": session.can_undo,
        "can_redo": session.can_redo
    }


@app.post("/api/advanced/regex-extract")
async def api_regex_extract(params: RegexExtractParams, session = Depends(get_session_header)):
    df = session.current_df
    new_df, extracted_count = regex_extract(df, params)
    
    if extracted_count == 0:
        return {"affected_rows": 0, "preview": df_to_dict_records(new_df)}
    
    record = session.update_dataframe(
        new_df,
        operation_name="regex_extract",
        description=f'Extracted {extracted_count} values using regex into new column "{params.new_column}"',
        affected_rows=extracted_count,
        affected_columns=[params.source_column, params.new_column]
    )
    
    return {
        "change_record": record.model_dump(),
        "affected_rows": extracted_count,
        "analysis": analyze_dataframe(new_df).model_dump(),
        "preview": df_to_dict_records(new_df),
        "can_undo": session.can_undo,
        "can_redo": session.can_redo
    }


@app.post("/api/advanced/split-column")
async def api_split_column(params: ColumnSplitParams, session = Depends(get_session_header)):
    df = session.current_df
    new_df, split_count = split_column(df, params)
    
    if split_count == 0:
        return {"affected_rows": 0, "preview": df_to_dict_records(new_df)}
    
    record = session.update_dataframe(
        new_df,
        operation_name="split_column",
        description=f'Split column "{params.source_column}" into {len(params.new_columns)} columns: {", ".join(params.new_columns)}',
        affected_rows=split_count,
        affected_columns=params.new_columns + ([params.source_column] if params.keep_original else [])
    )
    
    return {
        "change_record": record.model_dump(),
        "affected_rows": split_count,
        "analysis": analyze_dataframe(new_df).model_dump(),
        "preview": df_to_dict_records(new_df),
        "can_undo": session.can_undo,
        "can_redo": session.can_redo
    }


@app.post("/api/advanced/merge-columns")
async def api_merge_columns(params: ColumnMergeParams, session = Depends(get_session_header)):
    df = session.current_df
    new_df, merge_count = merge_columns(df, params)
    
    if merge_count == 0:
        return {"affected_rows": 0, "preview": df_to_dict_records(new_df)}
    
    record = session.update_dataframe(
        new_df,
        operation_name="merge_columns",
        description=f'Merged columns {", ".join(params.source_columns)} into new column "{params.new_column}"',
        affected_rows=merge_count,
        affected_columns=params.source_columns + [params.new_column]
    )
    
    return {
        "change_record": record.model_dump(),
        "affected_rows": merge_count,
        "analysis": analyze_dataframe(new_df).model_dump(),
        "preview": df_to_dict_records(new_df),
        "can_undo": session.can_undo,
        "can_redo": session.can_redo
    }


@app.post("/api/advanced/pivot")
async def api_pivot_table(params: PivotParams, session = Depends(get_session_header)):
    df = session.current_df
    pivot_df, row_count = create_pivot_table(df, params)
    
    if row_count == 0:
        return {"affected_rows": 0, "preview": df_to_dict_records(pivot_df)}
    
    record = session.update_dataframe(
        pivot_df,
        operation_name="pivot_table",
        description=f'Created pivot table with {row_count} rows',
        affected_rows=row_count,
        affected_columns=list(pivot_df.columns)
    )
    
    return {
        "change_record": record.model_dump(),
        "affected_rows": row_count,
        "analysis": analyze_dataframe(pivot_df).model_dump(),
        "preview": df_to_dict_records(pivot_df),
        "can_undo": session.can_undo,
        "can_redo": session.can_redo
    }


@app.post("/api/undo")
async def api_undo(session = Depends(get_session_header)):
    record = session.undo()
    df = session.current_df
    
    return {
        "undone": record is not None,
        "undone_record": record.model_dump() if record else None,
        "analysis": analyze_dataframe(df).model_dump(),
        "preview": df_to_dict_records(df),
        "can_undo": session.can_undo,
        "can_redo": session.can_redo,
        "change_log": [r.model_dump() for r in session.change_log]
    }


@app.post("/api/redo")
async def api_redo(session = Depends(get_session_header)):
    session.redo()
    df = session.current_df
    
    return {
        "analysis": analyze_dataframe(df).model_dump(),
        "preview": df_to_dict_records(df),
        "can_undo": session.can_undo,
        "can_redo": session.can_redo
    }


@app.post("/api/reset")
async def api_reset(session = Depends(get_session_header)):
    session.reset()
    df = session.current_df
    
    return {
        "analysis": analyze_dataframe(df).model_dump(),
        "preview": df_to_dict_records(df),
        "can_undo": session.can_undo,
        "can_redo": session.can_redo,
        "change_log": []
    }


@app.get("/api/export")
async def api_export(format: ExportFormat = ExportFormat.CSV, session = Depends(get_session_header)):
    df = session.current_df
    base_name = os.path.splitext(session.filename)[0]
    
    if format == ExportFormat.CSV:
        output = io.StringIO()
        df.to_csv(output, index=False)
        output.seek(0)
        filename = f"{base_name}_cleaned.csv"
        media_type = "text/csv"
    elif format == ExportFormat.EXCEL:
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            df.to_excel(writer, index=False, sheet_name='Cleaned Data')
        output.seek(0)
        filename = f"{base_name}_cleaned.xlsx"
        media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    else:
        raise HTTPException(status_code=400, detail="Unsupported export format")
    
    temp_dir = tempfile.gettempdir()
    temp_file = os.path.join(temp_dir, filename)
    
    with open(temp_file, 'wb') as f:
        if format == ExportFormat.CSV:
            f.write(output.getvalue().encode('utf-8-sig'))
        else:
            f.write(output.getvalue())
    
    return FileResponse(
        temp_file,
        media_type=media_type,
        filename=filename
    )


@app.get("/api/report")
async def api_get_report(format: str = "json", session = Depends(get_session_header)):
    report = generate_quality_report(
        session.original_df,
        session.current_df,
        session.change_log,
        session.filename
    )
    
    if format == "text":
        return JSONResponse(
            content={"report_text": generate_report_text(report)}
        )
    elif format == "download":
        report_text = generate_report_text(report)
        filename = f"{os.path.splitext(session.filename)[0]}_quality_report.txt"
        
        temp_dir = tempfile.gettempdir()
        temp_file = os.path.join(temp_dir, filename)
        
        with open(temp_file, 'w', encoding='utf-8') as f:
            f.write(report_text)
        
        return FileResponse(
            temp_file,
            media_type="text/plain",
            filename=filename
        )
    else:
        return JSONResponse(content=report)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
