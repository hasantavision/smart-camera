# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'auto_dual.ui'
##
## Created by: Qt User Interface Compiler version 6.10.1
##
## WARNING! All changes made in this file will be lost when recompiling UI file!
################################################################################

from PySide6.QtCore import (QCoreApplication, QDate, QDateTime, QLocale,
    QMetaObject, QObject, QPoint, QRect,
    QSize, QTime, QUrl, Qt)
from PySide6.QtGui import (QBrush, QColor, QConicalGradient, QCursor,
    QFont, QFontDatabase, QGradient, QIcon,
    QImage, QKeySequence, QLinearGradient, QPainter,
    QPalette, QPixmap, QRadialGradient, QTransform)
from PySide6.QtWidgets import (QApplication, QFrame, QGridLayout, QHBoxLayout,
    QLCDNumber, QLabel, QPushButton, QSizePolicy,
    QWidget)

class Ui_Auto_window(object):
    def setupUi(self, Auto_window):
        if not Auto_window.objectName():
            Auto_window.setObjectName(u"Auto_window")
        Auto_window.resize(800, 610)
        sizePolicy = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(Auto_window.sizePolicy().hasHeightForWidth())
        Auto_window.setSizePolicy(sizePolicy)
        self.gridLayout = QGridLayout(Auto_window)
        self.gridLayout.setObjectName(u"gridLayout")
        self.auto_frame = QFrame(Auto_window)
        self.auto_frame.setObjectName(u"auto_frame")
        sizePolicy.setHeightForWidth(self.auto_frame.sizePolicy().hasHeightForWidth())
        self.auto_frame.setSizePolicy(sizePolicy)
        self.auto_frame.setMinimumSize(QSize(300, 300))
        self.auto_frame.setMaximumSize(QSize(10001, 10001))
        self.auto_frame.setStyleSheet(u"background: white")
        self.auto_frame.setFrameShape(QFrame.StyledPanel)
        self.auto_frame.setFrameShadow(QFrame.Raised)
        self.gridLayout_2 = QGridLayout(self.auto_frame)
        self.gridLayout_2.setObjectName(u"gridLayout_2")
        self.auto_cam_1 = QLabel(self.auto_frame)
        self.auto_cam_1.setObjectName(u"auto_cam_1")
        self.auto_cam_1.setStyleSheet(u"background: #cecece")

        self.gridLayout_2.addWidget(self.auto_cam_1, 0, 0, 1, 1)

        self.auto_cam_2 = QLabel(self.auto_frame)
        self.auto_cam_2.setObjectName(u"auto_cam_2")
        self.auto_cam_2.setStyleSheet(u"background: #cecece")

        self.gridLayout_2.addWidget(self.auto_cam_2, 0, 2, 1, 1)


        self.gridLayout.addWidget(self.auto_frame, 0, 0, 1, 1)

        self.frame_2 = QFrame(Auto_window)
        self.frame_2.setObjectName(u"frame_2")
        self.frame_2.setMaximumSize(QSize(16777215, 60))
        self.frame_2.setFrameShape(QFrame.StyledPanel)
        self.frame_2.setFrameShadow(QFrame.Raised)
        self.horizontalLayout_2 = QHBoxLayout(self.frame_2)
        self.horizontalLayout_2.setObjectName(u"horizontalLayout_2")
        self.judge1 = QLabel(self.frame_2)
        self.judge1.setObjectName(u"judge1")
        self.judge1.setStyleSheet(u"background: transparent;")
        self.judge1.setAlignment(Qt.AlignCenter)

        self.horizontalLayout_2.addWidget(self.judge1)

        self.judge2 = QLabel(self.frame_2)
        self.judge2.setObjectName(u"judge2")
        self.judge2.setStyleSheet(u"background: transparent;")
        self.judge2.setAlignment(Qt.AlignCenter)

        self.horizontalLayout_2.addWidget(self.judge2)


        self.gridLayout.addWidget(self.frame_2, 1, 0, 1, 1)

        self.frame = QFrame(Auto_window)
        self.frame.setObjectName(u"frame")
        sizePolicy1 = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        sizePolicy1.setHorizontalStretch(0)
        sizePolicy1.setVerticalStretch(0)
        sizePolicy1.setHeightForWidth(self.frame.sizePolicy().hasHeightForWidth())
        self.frame.setSizePolicy(sizePolicy1)
        self.frame.setMinimumSize(QSize(0, 80))
        self.frame.setMaximumSize(QSize(16777215, 80))
        self.frame.setFrameShape(QFrame.StyledPanel)
        self.frame.setFrameShadow(QFrame.Raised)
        self.horizontalLayout = QHBoxLayout(self.frame)
        self.horizontalLayout.setObjectName(u"horizontalLayout")
        self.b_auto_setting = QPushButton(self.frame)
        self.b_auto_setting.setObjectName(u"b_auto_setting")
        sizePolicy2 = QSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        sizePolicy2.setHorizontalStretch(0)
        sizePolicy2.setVerticalStretch(0)
        sizePolicy2.setHeightForWidth(self.b_auto_setting.sizePolicy().hasHeightForWidth())
        self.b_auto_setting.setSizePolicy(sizePolicy2)
        self.b_auto_setting.setStyleSheet(u"border: none")
        icon = QIcon()
        icon.addFile(u"SETING.png", QSize(), QIcon.Mode.Normal, QIcon.State.Off)
        self.b_auto_setting.setIcon(icon)
        self.b_auto_setting.setIconSize(QSize(40, 40))

        self.horizontalLayout.addWidget(self.b_auto_setting)

        self.b_auto_setting_frame = QFrame(self.frame)
        self.b_auto_setting_frame.setObjectName(u"b_auto_setting_frame")
        sizePolicy2.setHeightForWidth(self.b_auto_setting_frame.sizePolicy().hasHeightForWidth())
        self.b_auto_setting_frame.setSizePolicy(sizePolicy2)
        self.b_auto_setting_frame.setMinimumSize(QSize(160, 50))
        self.b_auto_setting_frame.setFrameShape(QFrame.StyledPanel)
        self.b_auto_setting_frame.setFrameShadow(QFrame.Raised)
        self.horizontalLayout_3 = QHBoxLayout(self.b_auto_setting_frame)
        self.horizontalLayout_3.setObjectName(u"horizontalLayout_3")
        self.b_go_main_menu = QPushButton(self.b_auto_setting_frame)
        self.b_go_main_menu.setObjectName(u"b_go_main_menu")

        self.horizontalLayout_3.addWidget(self.b_go_main_menu)

        self.b_test_capture = QPushButton(self.b_auto_setting_frame)
        self.b_test_capture.setObjectName(u"b_test_capture")

        self.horizontalLayout_3.addWidget(self.b_test_capture)


        self.horizontalLayout.addWidget(self.b_auto_setting_frame)

        self.label = QLabel(self.frame)
        self.label.setObjectName(u"label")
        font = QFont()
        font.setPointSize(32)
        self.label.setFont(font)
        self.label.setStyleSheet(u"color: green")
        self.label.setAlignment(Qt.AlignCenter)

        self.horizontalLayout.addWidget(self.label)

        self.counter_ok = QLCDNumber(self.frame)
        self.counter_ok.setObjectName(u"counter_ok")

        self.horizontalLayout.addWidget(self.counter_ok)

        self.label_2 = QLabel(self.frame)
        self.label_2.setObjectName(u"label_2")
        self.label_2.setFont(font)
        self.label_2.setStyleSheet(u"color: red")
        self.label_2.setAlignment(Qt.AlignCenter)

        self.horizontalLayout.addWidget(self.label_2)

        self.counter_ng = QLCDNumber(self.frame)
        self.counter_ng.setObjectName(u"counter_ng")

        self.horizontalLayout.addWidget(self.counter_ng)


        self.gridLayout.addWidget(self.frame, 2, 0, 1, 1)


        self.retranslateUi(Auto_window)

        QMetaObject.connectSlotsByName(Auto_window)
    # setupUi

    def retranslateUi(self, Auto_window):
        Auto_window.setWindowTitle(QCoreApplication.translate("Auto_window", u"Auto", None))
        self.auto_cam_1.setText("")
        self.auto_cam_2.setText("")
        self.judge1.setText("")
        self.judge2.setText("")
        self.b_auto_setting.setText("")
        self.b_go_main_menu.setText(QCoreApplication.translate("Auto_window", u"Menu", None))
        self.b_test_capture.setText(QCoreApplication.translate("Auto_window", u"Capture", None))
        self.label.setText(QCoreApplication.translate("Auto_window", u"OK", None))
        self.label_2.setText(QCoreApplication.translate("Auto_window", u"NG", None))
    # retranslateUi

