"""UI stylesheets for PySide6 application.

Contains QSS (Qt Style Sheets) for consistent UI appearance.
"""

# Base button style
BUTTON_STYLE = """
QPushButton {
    border-style: outset;
    padding: 1px;
    font: 12px;
    border: 1px solid #ababab;
}
QPushButton:hover {
    background-color: lightgreen;
}
"""

# Active button style (selected/pressed state)
BUTTON_ACTIVE_STYLE = """
QPushButton {
    background-color: green;
    border-style: outset;
    padding: 1px;
    font: 12px;
    border: 1px solid #ababab;
}
"""

# Input button style (for capture/input operations)
BUTTON_INPUT_STYLE = """
background-color: white;
QPushButton {
    background-color: rgba(144, 238, 144, 0.7);
    border-style: outset;
    padding: 1px;
    font: 16px;
    border: 1px solid #ffff00;
}
"""

# Output button style (for results/output)
BUTTON_OUTPUT_STYLE = """
background: white;
QPushButton {
    background-color: rgba(255, 0, 0, 0.7);
    border-style: outset;
    padding: 1px;
    font: 16px;
    border: 1px solid #0000ff;
}
"""

# Program selection button style
BUTTON_PROGRAM_STYLE = """
QPushButton {
    background-color: rgba(200, 0, 0, 0.7);
    border-style: outset;
    padding: 1px;
    font: 32px;
    border: 1px solid #0000ff;
}
"""

# OK result label style (green)
LABEL_OK_STYLE = """
QLabel {
    color: white;
    background: green;
    font: 36px;
}
"""

# NG result label style (red)
LABEL_NG_STYLE = """
QLabel {
    color: white;
    background: red;
    font: 36px;
}
"""

# Frame/panel style
FRAME_STYLE = """
QFrame {
    border: 1px solid #ababab;
    border-radius: 3px;
    padding: 5px;
}
"""

# Main window style
MAIN_WINDOW_STYLE = """
QMainWindow {
    background-color: #f0f0f0;
}
"""


class StyleHelper:
    """Helper class for applying styles to widgets."""

    @staticmethod
    def apply_ok_style(widget):
        """Apply OK (success) style to widget.

        Args:
            widget: Qt widget to style
        """
        widget.setStyleSheet(LABEL_OK_STYLE)

    @staticmethod
    def apply_ng_style(widget):
        """Apply NG (failure) style to widget.

        Args:
            widget: Qt widget to style
        """
        widget.setStyleSheet(LABEL_NG_STYLE)

    @staticmethod
    def apply_result_style(widget, is_ok: bool):
        """Apply result style based on OK/NG status.

        Args:
            widget: Qt widget to style
            is_ok: True for OK, False for NG
        """
        if is_ok:
            widget.setStyleSheet(LABEL_OK_STYLE)
        else:
            widget.setStyleSheet(LABEL_NG_STYLE)

    @staticmethod
    def apply_button_style(widget, active: bool = False):
        """Apply button style.

        Args:
            widget: Qt widget to style
            active: True for active/selected state
        """
        if active:
            widget.setStyleSheet(BUTTON_ACTIVE_STYLE)
        else:
            widget.setStyleSheet(BUTTON_STYLE)

    @staticmethod
    def apply_program_style(widget):
        """Apply program button style.

        Args:
            widget: Qt widget to style
        """
        widget.setStyleSheet(BUTTON_PROGRAM_STYLE)
