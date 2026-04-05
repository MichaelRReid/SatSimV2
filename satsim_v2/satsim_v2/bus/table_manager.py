"""Table management service - manages configurable data tables for FSW apps."""

import copy
import logging
from typing import Any, Optional

logger = logging.getLogger(__name__)


class TableManager:
    """Manages runtime-updateable data tables for FSW applications."""

    def __init__(self):
        self._tables: dict = {}       # table_id -> current data
        self._defaults: dict = {}     # table_id -> default data
        self._validation_fns: dict = {}  # table_id -> validation function
        self._update_count: dict = {}    # table_id -> count

    def register_table(self, table_id: str, default_data: Any,
                       validation_fn=None) -> None:
        """Register a new table with default data."""
        self._tables[table_id] = copy.deepcopy(default_data)
        self._defaults[table_id] = copy.deepcopy(default_data)
        self._update_count[table_id] = 0
        if validation_fn:
            self._validation_fns[table_id] = validation_fn

    def get_table(self, table_id: str) -> Optional[Any]:
        """Get current table data."""
        if table_id in self._tables:
            return copy.deepcopy(self._tables[table_id])
        return None

    def update_table(self, table_id: str, new_data: Any) -> bool:
        """Update table data. Returns True on success."""
        if table_id not in self._tables:
            logger.warning(f"Table {table_id} not registered")
            return False
        if table_id in self._validation_fns:
            if not self._validation_fns[table_id](new_data):
                logger.warning(f"Table {table_id} validation failed")
                return False
        self._tables[table_id] = copy.deepcopy(new_data)
        self._update_count[table_id] = self._update_count.get(table_id, 0) + 1
        return True

    def reset_table(self, table_id: str) -> bool:
        """Reset table to default values."""
        if table_id in self._defaults:
            self._tables[table_id] = copy.deepcopy(self._defaults[table_id])
            return True
        return False

    def list_tables(self) -> list:
        return list(self._tables.keys())

    def get_update_count(self, table_id: str) -> int:
        return self._update_count.get(table_id, 0)
