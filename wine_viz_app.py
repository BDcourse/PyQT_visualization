import sys
import os
import sqlite3
import traceback
from datetime import datetime

import pandas as pd
import seaborn as sns

from PyQt5 import QtWidgets
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QFileDialog, QTabWidget, QWidget, QVBoxLayout,
    QPushButton, QLabel, QComboBox, QTableWidget, QTableWidgetItem, QListWidget,
    QListWidgetItem, QHBoxLayout, QTextEdit, QCheckBox, QMessageBox
)
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

DB_FILENAME = "data.db"


def log_msg(window, text):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        window.log_text.append(f"[{ts}] {text}")
    except Exception:
        print(f"[{ts}] {text}")

def df_to_qtable(df: pd.DataFrame, table_widget: QTableWidget):
    table_widget.clear()
    table_widget.setRowCount(len(df.index))
    table_widget.setColumnCount(len(df.columns))
    table_widget.setHorizontalHeaderLabels(list(df.columns.astype(str)))
    for i, row in enumerate(df.itertuples(index=False)):
        for j, val in enumerate(row):
            item = QTableWidgetItem(str(val))
            table_widget.setItem(i, j, item)
    table_widget.resizeColumnsToContents()

#Виджет
class MplCanvas(FigureCanvas):
    def __init__(self, width=6, height=4, dpi=100):
        self.fig = Figure(figsize=(width, height), dpi=dpi)
        super().__init__(self.fig)

#Главное окно
class WineVizApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Приложения для визуализации данных")
        self.resize(1100, 700)
        self.conn = None
        self.tables = []
        self.current_df = None
        self.current_table = None

        #центральный виджет со вкладками
        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)

        #Загрузка датасета
        load_btn = QPushButton("Загрузить файл")
        load_btn.clicked.connect(self.load_csv)
        refresh_btn = QPushButton("Обновить список таблиц")
        refresh_btn.clicked.connect(self.refresh_tables)
        toolbar = QtWidgets.QToolBar()
        toolbar.addWidget(load_btn)
        toolbar.addWidget(refresh_btn)
        self.addToolBar(toolbar)

        #Создание вкладок
        self.create_tab_stats()
        self.create_tab_correlation()
        self.create_tab_heatmap()
        self.create_tab_lineplot()
        self.create_tab_log()

        #Подключение
        self.ensure_db()

        #Обновление таблиц
        self.refresh_tables()
        log_msg(self, "Приложение запущено.")

    def ensure_db(self):
        if not os.path.exists(DB_FILENAME):
            conn = sqlite3.connect(DB_FILENAME)
            conn.close()
            log_msg(self, f"Создана БД: {DB_FILENAME}")
        self.conn = sqlite3.connect(DB_FILENAME, check_same_thread=False)

    def refresh_tables(self):
        try:
            cur = self.conn.cursor()
            cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
            rows = cur.fetchall()
            self.tables = [r[0] for r in rows]
            #Обновление выпадающих списков
            self.combo_table_stats.clear()
            self.combo_table_stats.addItems(self.tables)
            self.combo_table_corr.clear()
            self.combo_table_corr.addItems(self.tables)
            self.combo_table_heat.clear()
            self.combo_table_heat.addItems(self.tables)
            self.combo_table_line.clear()
            self.combo_table_line.addItems(self.tables)
            log_msg(self, "Список таблиц обновлён.")
        except Exception as e:
            log_msg(self, f"Ошибка при обновлении списка таблиц: {e}")

    def load_csv(self):
        path, _ = QFileDialog.getOpenFileName(self, "Выберите датасет", "", "CSV Files (*.csv);;All Files (*)")
        if not path:
            return
        try:
            df = pd.read_csv(path)
        except Exception as e:
            QMessageBox.critical(self, "Ошибка чтения файла", str(e))
            log_msg(self, f"Ошибка чтения файла {path}: {e}")
            return

        #очистка
        base = os.path.basename(path)
        table_name = os.path.splitext(base)[0].replace("-", "_").replace(" ", "_")

        try:
            df.to_sql(table_name, self.conn, if_exists="replace", index=False)
            log_msg(self, f"Файл '{path}' загружен в таблицу '{table_name}'. Размер: {df.shape}")
            self.refresh_tables()
            # auto-select loaded table
            idx = self.combo_table_stats.findText(table_name)
            if idx >= 0:
                self.combo_table_stats.setCurrentIndex(idx)
            idx2 = self.combo_table_corr.findText(table_name)
            if idx2 >= 0:
                self.combo_table_corr.setCurrentIndex(idx2)
            idx3 = self.combo_table_heat.findText(table_name)
            if idx3 >= 0:
                self.combo_table_heat.setCurrentIndex(idx3)
            idx4 = self.combo_table_line.findText(table_name)
            if idx4 >= 0:
                self.combo_table_line.setCurrentIndex(idx4)
            # set current df
            self.current_table = table_name
            self.current_df = df
            self.update_after_table_change()
        except Exception as e:
            log_msg(self, f"Ошибка записи в БД: {e}\n{traceback.format_exc()}")
            QMessageBox.critical(self, "Ошибка записи в БД", str(e))

    #Вкладка 1
    def create_tab_stats(self):
        tab = QWidget()
        layout = QVBoxLayout()
        hl = QHBoxLayout()

        hl.addWidget(QLabel("Выберите таблицу:"))
        self.combo_table_stats = QComboBox()
        self.combo_table_stats.currentIndexChanged.connect(self.on_stats_table_changed)
        hl.addWidget(self.combo_table_stats)

        btn_reload = QPushButton("Показать статистику")
        btn_reload.clicked.connect(self.show_stats)
        hl.addWidget(btn_reload)

        layout.addLayout(hl)

        #виджет с отображением статистики
        self.stats_table = QTableWidget()
        layout.addWidget(self.stats_table)

        #кнопка сохранения
        export_btn = QPushButton("Сохранить статистику в формате CSV")
        export_btn.clicked.connect(self.export_stats_csv)
        layout.addWidget(export_btn)

        tab.setLayout(layout)
        self.tabs.addTab(tab, "1. Статистика")

    def on_stats_table_changed(self):
        t = self.combo_table_stats.currentText()
        if t:
            self.current_table = t
            self.load_table_to_df(t)
            log_msg(self, f"Выбрана таблица для статистики: {t}")

    def load_table_to_df(self, table_name):
        try:
            df = pd.read_sql_query(f"SELECT * FROM '{table_name}'", self.conn)
            self.current_df = df
            return df
        except Exception as e:
            log_msg(self, f"Ошибка чтения таблицы {table_name}: {e}")
            return None

    def show_stats(self):
        if not self.current_table:
            QMessageBox.warning(self, "Таблица не выбрана", "Сначала выберите таблицу")
            return
        df = self.load_table_to_df(self.current_table)
        if df is None:
            return
        desc = df.describe(include='all').T
        desc = desc.fillna("").astype(str)
        desc.reset_index(inplace=True)
        desc.rename(columns={"index": "column"}, inplace=True)
        df_to_qtable(desc, self.stats_table)
        log_msg(self, f"Показана статистика таблицы '{self.current_table}'")

    def export_stats_csv(self):
        if self.stats_table.rowCount() == 0:
            QMessageBox.warning(self, "Нет данных", "Сначала сформируйте статистику")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить статистику в формате CSV", "stats.csv", "CSV Files (*.csv)")
        if not path:
            return
        cols = [self.stats_table.horizontalHeaderItem(i).text() for i in range(self.stats_table.columnCount())]
        rows = []
        for r in range(self.stats_table.rowCount()):
            row = []
            for c in range(self.stats_table.columnCount()):
                item = self.stats_table.item(r, c)
                row.append(item.text() if item else "")
            rows.append(row)
        df = pd.DataFrame(rows, columns=cols)
        df.to_csv(path, index=False)
        log_msg(self, f"Статистика сохранена в {path}")

    #Вкладка 2
    def create_tab_correlation(self):
        tab = QWidget()
        layout = QVBoxLayout()

        top = QHBoxLayout()
        top.addWidget(QLabel("Таблица:"))
        self.combo_table_corr = QComboBox()
        self.combo_table_corr.currentIndexChanged.connect(self.on_corr_table_changed)
        top.addWidget(self.combo_table_corr)

        top.addWidget(QLabel("Выберите колонки (Ctrl/Shift для множественного выбора):"))
        self.cols_list_corr = QListWidget()
        self.cols_list_corr.setSelectionMode(QtWidgets.QAbstractItemView.ExtendedSelection)
        self.cols_list_corr.setMaximumWidth(350)
        top.addWidget(self.cols_list_corr)

        vside = QVBoxLayout()
        btn_plot = QPushButton("Построить pairplot")
        btn_plot.clicked.connect(self.plot_pairplot)
        vside.addWidget(btn_plot)

        btn_scatter = QPushButton("Построить pairgrid")
        btn_scatter.clicked.connect(self.plot_pairgrid)
        vside.addWidget(btn_scatter)

        btn_save = QPushButton("Сохранить изображение")
        btn_save.clicked.connect(self.save_current_figure)
        vside.addWidget(btn_save)
        vside.addStretch()
        top.addLayout(vside)

        layout.addLayout(top)

        self.canvas_corr = MplCanvas(width=8, height=5)
        layout.addWidget(self.canvas_corr)

        tab.setLayout(layout)
        self.tabs.addTab(tab, "2. Корреляция")

    def on_corr_table_changed(self):
        t = self.combo_table_corr.currentText()
        if not t:
            return
        df = self.load_table_to_df(t)
        if df is None:
            return
        numeric_cols = df.select_dtypes(include=[float, int]).columns.tolist()
        self.cols_list_corr.clear()
        for c in numeric_cols:
            item = QListWidgetItem(c)
            self.cols_list_corr.addItem(item)
        log_msg(self, f"Обновлены колонки для корреляции (таблица {t})")

    def plot_pairplot(self):
        sel = [it.text() for it in self.cols_list_corr.selectedItems()]
        if not sel:
            QMessageBox.warning(self, "Нет колонок", "Выберите хотя бы одну числовую колонку")
            return
        # limit to avoid UI freeze
        MAX_COLS = 8
        if len(sel) > MAX_COLS:
            QMessageBox.information(self, "Слишком много колонок", f"Выбрано {len(sel)} колонок — будет использовано только первые {MAX_COLS}")
            sel = sel[:MAX_COLS]

        df = self.current_df[sel].dropna()
        n = len(sel)
        if n == 0:
            QMessageBox.warning(self, "Нет данных", "После удаления NaN не осталось строк")
            return

        self.canvas_corr.fig.clf()
        fig = self.canvas_corr.fig
        # create n x n axes
        axes = fig.subplots(n, n, squeeze=False)
        fig.set_tight_layout(True)

        for i in range(n):
            for j in range(n):
                ax = axes[i][j]
                xcol = sel[j]
                ycol = sel[i]
                if i == j:
                    ax.hist(df[ycol], bins=20, alpha=0.7)
                    try:
                        sns.kdeplot(df[ycol], ax=ax, fill=False)
                    except Exception:
                        pass
                    ax.set_xlabel("")
                    ax.set_ylabel("")
                elif i > j:
                    ax.scatter(df[xcol], df[ycol], s=8, alpha=0.6)
                    ax.set_xlabel("")
                    ax.set_ylabel("")
                else:
                    try:
                        sns.kdeplot(x=df[xcol], y=df[ycol], ax=ax, fill=True, levels=5)
                    except Exception:
                        ax.scatter(df[xcol], df[ycol], s=8, alpha=0.6)
                    ax.set_xlabel("")
                    ax.set_ylabel("")
                if i < n - 1:
                    ax.set_xticklabels([])
                if j > 0:
                    ax.set_yticklabels([])

        for idx, col in enumerate(sel):
            axes[n - 1][idx].set_xlabel(col, rotation=45)
            axes[idx][0].set_ylabel(sel[idx], rotation=0)
        fig.suptitle("Pairplot (matrix)")
        self.canvas_corr.draw()
        log_msg(self, f"Построен pairplot для колонок: {sel}")

    def plot_pairgrid(self):
        sel = [it.text() for it in self.cols_list_corr.selectedItems()]
        if not sel:
            QMessageBox.warning(self, "Нет колонок", "Выберите хотя бы одну числовую колонку")
            return
        MAX_COLS = 8
        if len(sel) > MAX_COLS:
            QMessageBox.information(self, "Слишком много колонок", f"Выбрано {len(sel)} колонок — будет использовано только первые {MAX_COLS}")
            sel = sel[:MAX_COLS]

        df = self.current_df[sel].dropna()
        n = len(sel)
        if n == 0:
            QMessageBox.warning(self, "Нет данных", "После удаления NaN не осталось строк")
            return

        self.canvas_corr.fig.clf()
        fig = self.canvas_corr.fig
        axes = fig.subplots(n, n, squeeze=False)
        fig.set_tight_layout(True)

        for i in range(n):
            for j in range(n):
                ax = axes[i][j]
                xcol = sel[j]
                ycol = sel[i]
                if i == j:
                    ax.hist(df[ycol], bins=20, alpha=0.7)
                    try:
                        sns.kdeplot(df[ycol], ax=ax, fill=False)
                    except Exception:
                        pass
                    ax.set_xlabel("")
                    ax.set_ylabel("")
                elif i > j:
                    ax.scatter(df[xcol], df[ycol], s=8, alpha=0.6)
                    ax.set_xlabel("")
                    ax.set_ylabel("")
                else:
                    try:
                        sns.kdeplot(x=df[xcol], y=df[ycol], ax=ax, fill=True, levels=5)
                    except Exception:
                        ax.scatter(df[xcol], df[ycol], s=8, alpha=0.6)
                    ax.set_xlabel("")
                    ax.set_ylabel("")
                if i < n - 1:
                    ax.set_xticklabels([])
                if j > 0:
                    ax.set_yticklabels([])

        for idx, col in enumerate(sel):
            axes[n - 1][idx].set_xlabel(col, rotation=45)
            axes[idx][0].set_ylabel(sel[idx], rotation=0)
        fig.suptitle("PairGrid-like matrix")
        self.canvas_corr.draw()
        log_msg(self, f"Построена pairgrid-подобная матрица для колонок: {sel}")

    #Вкладка 3
    def create_tab_heatmap(self):
        tab = QWidget()
        layout = QVBoxLayout()
        top = QHBoxLayout()
        top.addWidget(QLabel("Таблица:"))
        self.combo_table_heat = QComboBox()
        self.combo_table_heat.currentIndexChanged.connect(self.on_heat_table_changed)
        top.addWidget(self.combo_table_heat)

        self.checkbox_annot = QCheckBox("Показывать значения на клетках")
        self.checkbox_annot.setChecked(True)
        top.addWidget(self.checkbox_annot)

        btn_heat = QPushButton("Построить тепловую карту")
        btn_heat.clicked.connect(self.plot_heatmap)
        top.addWidget(btn_heat)

        btn_save = QPushButton("Сохранить изображение")
        btn_save.clicked.connect(self.save_current_figure)
        top.addWidget(btn_save)

        layout.addLayout(top)

        self.canvas_heat = MplCanvas(width=8, height=5)
        layout.addWidget(self.canvas_heat)

        tab.setLayout(layout)
        self.tabs.addTab(tab, "3. Тепловая карта")

    def on_heat_table_changed(self):
        t = self.combo_table_heat.currentText()
        if t:
            self.current_table = t
            self.current_df = self.load_table_to_df(t)
            log_msg(self, f"Выбрана таблица для тепловой карты: {t}")

    def plot_heatmap(self):
        if self.current_df is None:
            QMessageBox.warning(self, "Нет данных", "Загрузите таблицу и выберите её")
            return
        df_num = self.current_df.select_dtypes(include=[float, int])
        if df_num.shape[1] == 0:
            QMessageBox.warning(self, "Нет числовых колонок", "В таблице нет числовых колонок")
            return
        corr = df_num.corr()
        self.canvas_heat.fig.clf()
        ax = self.canvas_heat.fig.add_subplot(111)
        sns.heatmap(corr, annot=self.checkbox_annot.isChecked(), ax=ax, fmt=".2f", square=True, cbar=True)
        ax.set_title("Корреляционная матрица")
        self.canvas_heat.draw()
        log_msg(self, f"Построена тепловая карта (таблица {self.current_table})")

    #Вкладка 4
    def create_tab_lineplot(self):
        tab = QWidget()
        layout = QVBoxLayout()

        top = QHBoxLayout()
        top.addWidget(QLabel("Таблица:"))
        self.combo_table_line = QComboBox()
        self.combo_table_line.currentIndexChanged.connect(self.on_line_table_changed)
        top.addWidget(self.combo_table_line)

        top.addWidget(QLabel("Y:"))
        self.combo_line_y = QComboBox()
        top.addWidget(self.combo_line_y)

        top.addWidget(QLabel("X:"))
        self.combo_line_x = QComboBox()
        self.combo_line_x.setEditable(True)
        top.addWidget(self.combo_line_x)

        btn_plot = QPushButton("Построить линейный график")
        btn_plot.clicked.connect(self.plot_line)
        top.addWidget(btn_plot)

        btn_save = QPushButton("Сохранить изображение")
        btn_save.clicked.connect(self.save_current_figure)
        top.addWidget(btn_save)

        layout.addLayout(top)

        self.canvas_line = MplCanvas(width=8, height=4)
        layout.addWidget(self.canvas_line)

        tab.setLayout(layout)
        self.tabs.addTab(tab, "4. Линейный график")

    def on_line_table_changed(self):
        t = self.combo_table_line.currentText()
        if not t:
            return
        df = self.load_table_to_df(t)
        if df is None:
            return
        numeric_cols = df.select_dtypes(include=[float, int]).columns.tolist()
        cols = df.columns.tolist()
        self.combo_line_y.clear()
        self.combo_line_y.addItems(numeric_cols)
        self.combo_line_x.clear()
        self.combo_line_x.addItems([""] + cols)  # allow empty -> use index
        log_msg(self, f"Обновлены колонки для линейного графика (таблица {t})")

    def plot_line(self):
        t = self.combo_table_line.currentText()
        if not t:
            QMessageBox.warning(self, "Нет таблицы", "Выберите таблицу")
            return
        df = self.load_table_to_df(t)
        if df is None:
            return
        ycol = self.combo_line_y.currentText()
        if not ycol:
            QMessageBox.warning(self, "Нет Y", "Выберите числовую колонку для Y")
            return
        xcol = self.combo_line_x.currentText().strip()
        self.canvas_line.fig.clf()
        ax = self.canvas_line.fig.add_subplot(111)
        try:
            if xcol == "" or xcol not in df.columns:
                ax.plot(df.index, df[ycol], marker='o')
                ax.set_xlabel("Index")
            else:
                ax.plot(df[xcol], df[ycol], marker='o')
                ax.set_xlabel(xcol)
            ax.set_ylabel(ycol)
            ax.set_title(f"Линейный график: {ycol} {'по ' + xcol if xcol else 'по индексу'}")
            ax.grid(True)
            self.canvas_line.draw()
            log_msg(self, f"Построен линейный график Y={ycol} X={'index' if xcol=='' else xcol}")
        except Exception as e:
            log_msg(self, f"Ошибка построения линейного графика: {e}")
            QMessageBox.critical(self, "Ошибка", str(e))

    #Вкладка 5
    def create_tab_log(self):
        tab = QWidget()
        layout = QVBoxLayout()
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        layout.addWidget(self.log_text)
        btn_clear = QPushButton("Очистить лог")
        btn_clear.clicked.connect(lambda: self.log_text.clear())
        btn_save = QPushButton("Сохранить лог в файл")
        btn_save.clicked.connect(self.save_log)
        h = QHBoxLayout()
        h.addWidget(btn_clear)
        h.addWidget(btn_save)
        layout.addLayout(h)
        tab.setLayout(layout)
        self.tabs.addTab(tab, "5. Лог действий")

    def save_log(self):
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить лог как", "actions_log.txt", "Text Files (*.txt);;All Files (*)")
        if not path:
            return
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.log_text.toPlainText())
        log_msg(self, f"Лог сохранён в {path}")

    def save_current_figure(self):
        fig = None
        for c in (self.canvas_corr, self.canvas_heat, self.canvas_line):
            if getattr(c, "fig", None) is not None:
                fig = c.fig
                break
        if fig is None:
            QMessageBox.information(self, "Нет рисунка", "Нет активного рисунка для сохранения")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить изображение как", "plot.png", "PNG Files (*.png);;All Files (*)")
        if not path:
            return
        fig.savefig(path, bbox_inches='tight')
        log_msg(self, f"Изображение сохранено в {path}")

    #Обновление виджетов
    def update_after_table_change(self):
        if self.current_table:
            self.on_corr_table_changed()
            self.on_heat_table_changed()
            self.on_line_table_changed()
            self.on_stats_table_changed()

    def closeEvent(self, event):
        try:
            if self.conn:
                self.conn.close()
        except:
            pass
        event.accept()

def main():
    app = QApplication(sys.argv)
    win = WineVizApp()
    win.show()
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()
