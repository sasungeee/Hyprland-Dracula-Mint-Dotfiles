import QtQuick

Item {
    id: osdRoot
    z: 10000
    property var bar: null
    // Safe startup state: the sibling Bar reference is assigned when its
    // PanelWindow completes. Avoid transient null-property warnings meanwhile.
    readonly property var displayState: bar !== null ? bar : fallbackState

    QtObject {
        id: fallbackState
        property string osdMode: ""
        property bool osdVisible: false
        property color barBg: "#1e1f29"
        property color groupBg: "#2a2c39"
        property color textColor: "#C5C8C6"
        property color accent: "#25A487"
        property color emptyColor: "#878887"
        property string volumeState: "muted"
        property string volumeIcon: ""
        property int volumePercent: 0
        property string languageShort: ""
        property var languageFields: []
        property string osdLastCapsLockState: "no"
    }

Item {
    id: osdToast
    width: 300
    height: displayState.osdMode === "volume" ? 88 : 78
    x: (osdRoot.width - width) / 2
    // Keep every OSD (layout, Caps Lock, and volume) centered in the
    // lower half of the monitor: the toast's center sits at 75% screen height.
    y: Math.round(osdRoot.height * 0.75 - height / 2)
    opacity: displayState.osdVisible ? 1 : 0
    scale: displayState.osdVisible ? 1 : 0.96
    visible: opacity > 0.01
    z: 10000

    Behavior on opacity {
        NumberAnimation { duration: 75; easing.type: Easing.OutCubic }
    }
    Behavior on y {
        NumberAnimation { duration: 90; easing.type: Easing.OutCubic }
    }
    Behavior on scale {
        NumberAnimation { duration: 90; easing.type: Easing.OutCubic }
    }

    Rectangle {
        anchors.fill: parent
        radius: 5
        color: displayState.barBg
        border.width: 1
        border.color: "#25a487"
    }

    // Volume OSD
    Row {
        visible: displayState.osdMode === "volume"
        x: 17
        y: 12
        width: parent.width - 34
        height: 36
        spacing: 12
        Text {
            width: 32
            height: parent.height
            text: displayState.volumeIcon
            color: displayState.volumeState === "muted" ? displayState.emptyColor : displayState.accent
            font.family: "JetBrainsMono Nerd Font"
            font.pixelSize: 24
            verticalAlignment: Text.AlignVCenter
            horizontalAlignment: Text.AlignHCenter
        }
        Column {
            anchors.verticalCenter: parent.verticalCenter
            spacing: 1
            Text {
                text: "Volume"
                color: displayState.textColor
                opacity: 0.72
                font.family: "JetBrainsMono Nerd Font"
                font.pixelSize: 11
            }
            Text {
                text: displayState.volumeState === "muted" ? "Muted" : displayState.volumePercent + "%"
                color: displayState.textColor
                font.family: "JetBrainsMono Nerd Font"
                font.pixelSize: 18
            }
        }
    }
    Rectangle {
        visible: displayState.osdMode === "volume"
        x: 17
        y: 63
        width: parent.width - 34
        height: 5
        radius: 3
        color: displayState.groupBg
        Rectangle {
            width: parent.width * (displayState.volumeState === "muted" ? 0 : Math.max(0, Math.min(100, displayState.volumePercent)) / 100)
            height: parent.height
            radius: 3
            color: displayState.accent
            Behavior on width { NumberAnimation { duration: 45; easing.type: Easing.OutCubic } }
        }
    }

    // Keyboard layout OSD
    Row {
        visible: displayState.osdMode === "layout"
        x: 18
        y: 9
        width: parent.width - 36
        height: parent.height - 18
        spacing: 16
        Text {
            width: 72
            height: parent.height
            text: displayState.languageShort.toUpperCase()
            color: displayState.textColor
            font.family: "JetBrainsMono Nerd Font"
            font.pixelSize: 28
            font.bold: true
            verticalAlignment: Text.AlignVCenter
            horizontalAlignment: Text.AlignHCenter
        }
        Column {
            anchors.verticalCenter: parent.verticalCenter
            spacing: 3
            Text {
                text: "Keyboard Layout"
                color: displayState.textColor
                opacity: 0.72
                font.family: "JetBrainsMono Nerd Font"
                font.pixelSize: 11
            }
            Text {
                text: displayState.languageFields.length > 1 ? displayState.languageFields[1] : displayState.languageShort.toUpperCase()
                color: displayState.textColor
                font.family: "JetBrainsMono Nerd Font"
                font.pixelSize: 14
                elide: Text.ElideRight
                width: 176
            }
        }
    }

    // Caps Lock OSD
    Row {
        visible: displayState.osdMode === "caps"
        x: 18
        y: 8
        width: parent.width - 36
        height: parent.height - 16
        spacing: 16
        Text {
            width: 72
            height: parent.height
            text: "⇪"
            color: displayState.osdLastCapsLockState === "yes" ? displayState.accent : displayState.textColor
            font.family: "JetBrainsMono Nerd Font"
            font.pixelSize: 30
            verticalAlignment: Text.AlignVCenter
            horizontalAlignment: Text.AlignHCenter
        }
        Column {
            anchors.verticalCenter: parent.verticalCenter
            spacing: 3
            Text {
                text: "Caps Lock"
                color: displayState.textColor
                opacity: 0.72
                font.family: "JetBrainsMono Nerd Font"
                font.pixelSize: 11
            }
            Text {
                text: displayState.osdLastCapsLockState === "yes" ? "ON" : "OFF"
                color: displayState.textColor
                font.family: "JetBrainsMono Nerd Font"
                font.pixelSize: 18
            }
        }
    }
}
}
