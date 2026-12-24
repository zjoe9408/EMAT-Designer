import os
os.environ['QT_QPA_PLATFORM'] = 'offscreen'

from PySide6.QtWidgets import QApplication
from designer import App


def test_mode_shape_page_draws_selected_mode_and_frequency():
    app = QApplication.instance() or QApplication([])
    win = App()
    try:
        assert win.tabs.count() == 4
        assert win.tabs.tabText(3) == '波结构'
        win.tabs.setCurrentIndex(3)
        win.shape_mode.setCurrentText('A0')
        win.shape_frequency.setText('1.0')
        win.run_shapes()
        assert win.shape_table.rowCount() >= 1
        assert len(win.shape_plot.listDataItems()) >= 2
        assert win.shape_table.item(0, 0).text() == 'A0'
        assert float(win.shape_table.item(0, 1).text()) == 1.0
    finally:
        win.close()
