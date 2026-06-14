import pandas as pd
import copy
import time
import uuid
from typing import Optional, List, Dict, Any
from collections import deque
from .models import ChangeRecord


class DataSession:
    def __init__(self, df: pd.DataFrame, filename: str):
        self.session_id = str(uuid.uuid4())
        self.filename = filename
        self._history = deque(maxlen=50)
        self._redo_stack = deque(maxlen=50)
        self._current_df = df.copy()
        self._original_df = df.copy()
        self._change_log: List[ChangeRecord] = []
    
    @property
    def current_df(self) -> pd.DataFrame:
        return self._current_df
    
    @property
    def original_df(self) -> pd.DataFrame:
        return self._original_df
    
    @property
    def change_log(self) -> List[ChangeRecord]:
        return list(self._change_log)
    
    @property
    def can_undo(self) -> bool:
        return len(self._history) > 0
    
    @property
    def can_redo(self) -> bool:
        return len(self._redo_stack) > 0
    
    def _save_state(self):
        self._history.append(copy.deepcopy(self._current_df))
        self._redo_stack.clear()
    
    def apply_operation(self, operation_name: str, description: str,
                        affected_rows: int = 0, affected_columns: Optional[List[str]] = None,
                        details: Optional[Dict[str, Any]] = None) -> ChangeRecord:
        record = ChangeRecord(
            operation=operation_name,
            description=description,
            timestamp=time.time(),
            affected_rows=affected_rows,
            affected_columns=affected_columns,
            details=details
        )
        self._change_log.append(record)
        return record
    
    def update_dataframe(self, new_df: pd.DataFrame, operation_name: str,
                         description: str, affected_rows: Optional[int] = None,
                         affected_columns: Optional[List[str]] = None,
                         details: Optional[Dict[str, Any]] = None) -> ChangeRecord:
        self._save_state()
        
        if affected_rows is None:
            affected_rows = abs(len(new_df) - len(self._current_df))
            if len(new_df.columns) != len(self._current_df.columns):
                affected_rows = len(new_df)
        
        self._current_df = new_df.copy()
        
        return self.apply_operation(
            operation_name=operation_name,
            description=description,
            affected_rows=affected_rows,
            affected_columns=affected_columns,
            details=details
        )
    
    def undo(self) -> Optional[ChangeRecord]:
        if not self.can_undo:
            return None
        
        self._redo_stack.append(copy.deepcopy(self._current_df))
        self._current_df = self._history.pop()
        
        if self._change_log:
            return self._change_log.pop()
        return None
    
    def redo(self) -> Optional[ChangeRecord]:
        if not self.can_redo:
            return None
        
        self._history.append(copy.deepcopy(self._current_df))
        self._current_df = self._redo_stack.pop()
        
        return None
    
    def reset(self) -> None:
        self._history.clear()
        self._redo_stack.clear()
        self._current_df = self._original_df.copy()
        self._change_log.clear()


class SessionManager:
    def __init__(self):
        self._sessions: Dict[str, DataSession] = {}
    
    def create_session(self, df: pd.DataFrame, filename: str) -> DataSession:
        session = DataSession(df, filename)
        self._sessions[session.session_id] = session
        return session
    
    def get_session(self, session_id: str) -> Optional[DataSession]:
        return self._sessions.get(session_id)
    
    def remove_session(self, session_id: str) -> None:
        if session_id in self._sessions:
            del self._sessions[session_id]


session_manager = SessionManager()
