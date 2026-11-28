"""Model bảng hiển thị DataFrame lớn: chỉ định dạng các ô đang hiện trên màn hình."""

from __future__ import annotations

import numpy as np
import pandas as pd
from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt

TIME_FORMAT_LEN = 23  # 'YYYY-MM-DD hh:mm:ss.mmm'


def format_times(values: np.ndarray) -> np.ndarray:
    if len(values) == 0:  # np.char.replace lỗi với mảng rỗng (numpy 2)
        return np.array([], dtype=str)
    s = np.datetime_as_string(values.astype("datetime64[ms]"), unit="ms")
    return np.char.replace(s, "T", " ")


def format_number(v) -> str:
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return ""
    if isinstance(v, (float, np.floating)):
        return format(float(v), ".12g")  # giữ đủ chữ số như file gốc, bỏ '.0' thừa
    return str(v)


class DataFrameModel(QAbstractTableModel):
    def __init__(self, df: pd.DataFrame | None = None, headers: dict[str, str] | None = None,
                 tooltips: dict[str, str] | None = None, parent=None):
        super().__init__(parent)
        self._headers = headers or {}
        self._tooltips = tooltips or {}
        self.set_frame(df if df is not None else pd.DataFrame())

    def set_frame(self, df: pd.DataFrame, headers: dict[str, str] | None = None,
                  tooltips: dict[str, str] | None = None, background: list | None = None,
                  foreground: list | None = None) -> None:
        """background / foreground: màu theo từng dòng (QColor hoặc None), cùng độ dài với df."""
        # Chuẩn bị hết trước, rồi mới báo cho bảng: nếu có lỗi thì bảng giữ nguyên dữ liệu cũ
        new_df = df.reset_index(drop=True)
        cols = list(new_df.columns)
        time_text = {c: format_times(new_df[c].to_numpy()) for c in cols
                     if pd.api.types.is_datetime64_any_dtype(new_df[c])}
        arrays = {c: new_df[c].to_numpy() for c in cols}
        self.beginResetModel()
        try:
            self._df, self._cols, self._time_text, self._arrays = new_df, cols, time_text, arrays
            self._bg = list(background) if background is not None else None
            self._fg = list(foreground) if foreground is not None else None
            if headers is not None:
                self._headers = headers
            if tooltips is not None:
                self._tooltips = tooltips
        finally:
            self.endResetModel()

    @property
    def frame(self) -> pd.DataFrame:
        return self._df

    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._df)

    def columnCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._cols)

    def data(self, index: QModelIndex, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        col = self._cols[index.column()]
        if role == Qt.DisplayRole:
            if col in self._time_text:
                return str(self._time_text[col][index.row()])
            return format_number(self._arrays[col][index.row()])
        if role == Qt.BackgroundRole and self._bg is not None:
            return self._bg[index.row()]
        if role == Qt.ForegroundRole and self._fg is not None:
            return self._fg[index.row()]
        if role == Qt.TextAlignmentRole:
            v = self._arrays[col][index.row()]
            if isinstance(v, (float, int, np.number)) and col not in self._time_text:
                return int(Qt.AlignRight | Qt.AlignVCenter)
            return int(Qt.AlignLeft | Qt.AlignVCenter)
        return None

    def headerData(self, section: int, orientation, role=Qt.DisplayRole):
        if orientation == Qt.Horizontal:
            col = self._cols[section]
            if role == Qt.DisplayRole:
                return self._headers.get(col, col)
            if role == Qt.ToolTipRole:
                return self._tooltips.get(col)
        elif role == Qt.DisplayRole:
            return section + 1
        return None

    def sort(self, column: int, order=Qt.AscendingOrder) -> None:
        if not self._cols:
            return
        col = self._cols[column]
        self.layoutAboutToBeChanged.emit()
        df = self._df.sort_values(col, ascending=(order == Qt.AscendingOrder), kind="stable",
                                  na_position="last")
        perm = df.index.to_numpy()
        df = df.reset_index(drop=True)
        self._df = df
        if self._bg is not None:
            self._bg = [self._bg[i] for i in perm]
        if self._fg is not None:
            self._fg = [self._fg[i] for i in perm]
        self._time_text = {c: format_times(df[c].to_numpy()) for c in self._time_text}
        self._arrays = {c: df[c].to_numpy() for c in self._cols}
        self.layoutChanged.emit()
