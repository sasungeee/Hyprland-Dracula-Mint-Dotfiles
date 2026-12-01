import Quickshell
import Quickshell.Wayland
import Quickshell.Hyprland
import QtQuick

// Equivalent of config-second.jsonc: this instance is only shown on eDP-1.
Scope {
    Variants {
        model: Quickshell.screens

        Scope {
            id: screenScope
            property var modelData
            property var barRef: null

            IdleMonitor {
                id: batteryIdleMonitor
                timeout: 90
                respectInhibitors: true
                enabled: panelWindow.visible && bar.maxSaverActive && bar.batteryState === "discharging"
                    && bar.idleManagementActive && !bar.mediaPlaying

                property bool screenBlanked: false
                readonly property bool shouldBlank: enabled && isIdle
                onShouldBlankChanged: {
                    if (shouldBlank) {
                        Hyprland.dispatch('hl.dsp.dpms({ monitor = "eDP-1", action = "disable" })');
                        screenBlanked = true;
                    } else if (screenBlanked) {
                        Hyprland.dispatch('hl.dsp.dpms({ monitor = "eDP-1", action = "enable" })');
                        screenBlanked = false;
                    }
                }
                Component.onDestruction: {
                    if (screenBlanked)
                        Quickshell.execDetached(["hyprctl", "dispatch", 'hl.dsp.dpms({ monitor = "eDP-1", action = "enable" })']);
                }
            }

            PanelWindow {
                id: panelWindow
                screen: screenScope.modelData
                visible: screenScope.modelData.name === "eDP-1"

                anchors {
                    top: true
                    left: true
                    right: true
                }

                // Keep the bar and its click-open menus on a stable Top layer. OSD uses Overlay.
                implicitHeight: screenScope.modelData.height
                exclusiveZone: 37 // keep the original top-bar reservation
                exclusionMode: ExclusionMode.Normal
                WlrLayershell.layer: WlrLayer.Top
                WlrLayershell.keyboardFocus: (bar.keyboardInputRequested || bar.keyboardFocusReleasePending || bar.anyMenuOpen) ? WlrKeyboardFocus.OnDemand : WlrKeyboardFocus.None
                color: "transparent"

                // The window is tall enough for both popup animations, but only the
                // visible bar and an open popup receive pointer input. The rest remains
                // click-through to windows underneath.
                mask: Region {
                    regions: [
                        Region { item: bar.panelItem },
                        Region {
                            x: bar.batteryExpansionOpen ? bar.batteryPopupX : 0
                            y: bar.batteryExpansionOpen ? bar.batteryPopupY : 0
                            width: bar.batteryExpansionOpen ? bar.batteryPopupWidth : 0
                            height: bar.batteryExpansionOpen ? bar.batteryPopupHeight : 0
                        },
                        Region {
                            x: bar.calendarPopupVisible ? bar.calendarPopupX : 0
                            y: bar.calendarPopupVisible ? bar.calendarPopupY : 0
                            width: bar.calendarPopupVisible ? bar.calendarPopupWidth : 0
                            height: bar.calendarPopupVisible ? bar.calendarPopupHeight : 0
                        },
                        Region {
                            x: bar.calculatorPopupVisible ? bar.calculatorPopupX : 0
                            y: bar.calculatorPopupVisible ? bar.calculatorPopupY : 0
                            width: bar.calculatorPopupVisible ? bar.calculatorPopupWidth : 0
                            height: bar.calculatorPopupVisible ? bar.calculatorPopupHeight : 0
                        },
                        Region {
                            x: bar.powerPopupVisible ? bar.powerPopupX : 0
                            y: bar.powerPopupVisible ? bar.powerPopupY : 0
                            width: bar.powerPopupVisible ? bar.powerPopupWidth : 0
                            height: bar.powerPopupVisible ? bar.powerPopupHeight : 0
                        },
                        Region {
                            x: bar.brightnessPopupVisible ? bar.brightnessPopupX : 0
                            y: bar.brightnessPopupVisible ? bar.brightnessPopupY : 0
                            width: bar.brightnessPopupVisible ? bar.brightnessPopupWidth : 0
                            height: bar.brightnessPopupVisible ? bar.brightnessPopupHeight : 0
                        },
                        Region {
                            x: bar.volumePopupVisible ? bar.volumePopupX : 0
                            y: bar.volumePopupVisible ? bar.volumePopupY : 0
                            width: bar.volumePopupVisible ? bar.volumePopupWidth : 0
                            height: bar.volumePopupVisible ? bar.volumePopupHeight : 0
                        },
                        Region {
                            x: bar.musicPreviewPopupVisible ? bar.musicPreviewPopupX : 0
                            y: bar.musicPreviewPopupVisible ? bar.musicPreviewPopupY : 0
                            width: bar.musicPreviewPopupVisible ? bar.musicPreviewPopupWidth : 0
                            height: bar.musicPreviewPopupVisible ? bar.musicPreviewPopupHeight : 0
                        },
                        Region {
                            x: bar.bluetoothPopupVisible ? bar.bluetoothPopupX : 0
                            y: bar.bluetoothPopupVisible ? bar.bluetoothPopupY : 0
                            width: bar.bluetoothPopupVisible ? bar.bluetoothPopupWidth : 0
                            height: bar.bluetoothPopupVisible ? bar.bluetoothPopupHeight : 0
                        },
                        Region {
                            x: bar.networkPopupVisible ? bar.networkPopupX : 0
                            y: bar.networkPopupVisible ? bar.networkPopupY : 0
                            width: bar.networkPopupVisible ? bar.networkPopupWidth : 0
                            height: bar.networkPopupVisible ? bar.networkPopupHeight : 0
                        },
                        Region {
                            x: bar.appLauncherPopupVisible ? bar.appLauncherPopupX : 0
                            y: bar.appLauncherPopupVisible ? bar.appLauncherPopupY : 0
                            width: bar.appLauncherPopupVisible ? bar.appLauncherPopupWidth : 0
                            height: bar.appLauncherPopupVisible ? bar.appLauncherPopupHeight : 0
                        }
                    ]
                }

                Bar {
                    id: bar
                    anchors.fill: parent
                    targetScreen: screenScope.modelData
                    shellWindow: panelWindow
                    // Export the completed Bar instance to the separate overlay OSD window.
                    Component.onCompleted: screenScope.barRef = bar
                }
            }

            // Arm the dismissal grab after the opening pointer event has completed.
            // Activating it synchronously inside the click handler can consume that
            // same click and immediately dismiss the popup on some Hyprland builds.
            Timer {
                id: popupFocusGrabArmTimer
                interval: 90
                repeat: false
                onTriggered: {
                    if (bar !== null && bar.anyMenuOpen && panelWindow.visible)
                        popupFocusGrab.active = true;
                }
            }
            Connections {
                target: bar
                function onAnyMenuOpenChanged() {
                    if (!bar)
                        return;
                    if (bar.anyMenuOpen) {
                        popupFocusGrabArmTimer.restart();
                    } else {
                        popupFocusGrabArmTimer.stop();
                        popupFocusGrab.active = false;
                    }
                }
            }
            HyprlandFocusGrab {
                id: popupFocusGrab
                windows: [panelWindow]
                active: false
                onCleared: {
                    Qt.callLater(function() {
                        if (bar !== null && bar.anyMenuOpen)
                            bar.closeAllPopups();
                    });
                }
            }

            // Independent OSD surface: Overlay is above fullscreen clients but has no input region.
            PanelWindow {
                id: osdWindow
                screen: screenScope.modelData
                visible: screenScope.modelData.name === "eDP-1"
                anchors { top: true; left: true; right: true; bottom: true }
                implicitWidth: screenScope.modelData.width
                implicitHeight: screenScope.modelData.height
                exclusiveZone: 0
                exclusionMode: ExclusionMode.Ignore
                WlrLayershell.layer: WlrLayer.Overlay
                WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
                color: "transparent"
                mask: Region { }

                Osd {
                    anchors.fill: parent
                    bar: screenScope.barRef
                }
            }

        }
    }
}
