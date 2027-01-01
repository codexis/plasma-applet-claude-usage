import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components 3.0 as PlasmaComponents3

// ── RingGauge ────────────────────────────────────────────────────────────────
// A circular arc progress gauge matching the screenshot aesthetic.
// Properties:
//   value     – 0.0 to 1.0, length of the arc
//   percent   – number shown in the centre, in percent (independent of value)
//   label     – "session" / "weekly"
//   accent    – arc color
//   ringBg    – background ring color
//   resetIn   – reset time string
//   errMode   – show dashes instead of value
//   subColor  – dim text color
//   textColor – main text color
//   badge     – short mark at the top right of the number, hidden when empty
//   badgeTip  – tooltip of the badge
//   badgeColor – text and border color of the badge

Item {
    id: gauge

    property real   value:         0.0
    property real   percent:       0
    property string label:         ""
    property color  accent:        "#38bdf8"
    property color  ringBg:        "#1e2535"
    property string resetIn:       "–"
    property bool   errMode:       false
    property color  subColor:      "#64748b"
    property color  textColor:     "#e2e8f0"
    property string centerOverride:    ""   // when set, replaces the percentage in the center
    property string centerOverrideSub: ""   // fractional part — rendered smaller + dimmer beside centerOverride
    property string badge:             ""
    property string badgeTip:          ""
    property color  badgeColor:        "#22c55e"

    // smooth value animation
    property real animValue: 0.0
    Behavior on animValue { NumberAnimation { duration: 800; easing.type: Easing.OutCubic } }
    onValueChanged: animValue = value

    // the centre number counts up together with the arc
    property real animPercent: 0
    Behavior on animPercent { NumberAnimation { duration: 800; easing.type: Easing.OutCubic } }
    onPercentChanged: animPercent = percent

    // ring geometry
    readonly property real strokeW:     8
    readonly property real startAngle: -220   // degrees clockwise from 3 o'clock: bottom left, the gap is at the bottom
    readonly property real sweepTotal:  260   // degrees of arc total
    readonly property real ringPadding:  12   // from the stroke to the canvas edge: room for the glow
    // The ends of the arc are higher than a full circle would reach, so the ring is lower and larger.
    readonly property real endsY:      Math.sin(startAngle * Math.PI / 180)   // in radii below the centre
    readonly property real ringRadius: Math.max(0, Math.min(canvas.width / 2 - ringPadding - strokeW / 2,
                                                            (canvas.height - 2 * ringPadding - strokeW) / (1 + endsY)))
    readonly property real ringShift:  ringRadius * (1 - endsY) / 2           // centre below the canvas centre

    readonly property string monoFamily: (Kirigami.Theme.fixedWidthFont && Kirigami.Theme.fixedWidthFont.family)
                                         ? Kirigami.Theme.fixedWidthFont.family : "monospace"

    function gaugeFont(scale, fallback) {
        return Math.max(Math.min(canvas.width, canvas.height) * scale, fallback)
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 2

        // ── Canvas ring ──────────────────────────────────────────────────────
        Canvas {
            id: canvas
            Layout.fillWidth:  true
            Layout.fillHeight: true
            renderTarget: Canvas.FramebufferObject

            onPaint: {
                const ctx = getContext("2d")
                ctx.clearRect(0, 0, width, height)
                ctx.shadowBlur  = 0
                ctx.shadowColor = "transparent"

                const cx     = width  / 2
                const cy     = height / 2 + gauge.ringShift
                const r      = gauge.ringRadius
                const sw     = gauge.strokeW
                const toRad  = Math.PI / 180

                const startDeg = gauge.startAngle
                const sweepDeg = gauge.sweepTotal

                // ── Background ring ──────────────────────────────────────────
                ctx.beginPath()
                ctx.arc(cx,
                        cy,
                        r,
                        startDeg * toRad,
                        (startDeg + sweepDeg) * toRad,
                        false
                )
                ctx.strokeStyle = "" + gauge.ringBg
                ctx.lineWidth   = sw
                ctx.lineCap     = "round"
                ctx.stroke()

                // ── Foreground arc ───────────────────────────────────────────
                if (!gauge.errMode && gauge.animValue > 0) {
                    const filledDeg = sweepDeg * gauge.animValue

                    // subtle glow
                    ctx.shadowColor = "" + gauge.accent
                    ctx.shadowBlur  = 8

                    ctx.beginPath()
                    ctx.arc(cx,
                            cy,
                            r,
                            startDeg * toRad,
                            (startDeg + filledDeg) * toRad,
                            false
                    )
                    ctx.strokeStyle = "" + gauge.accent
                    ctx.lineWidth   = sw
                    ctx.lineCap     = "round"
                    ctx.stroke()
                }
            }

            // redraw when animated value / color / state changes
            Connections {
                target: gauge
                function onAnimValueChanged() { canvas.requestPaint() }
                function onAccentChanged()    { canvas.requestPaint() }
                function onRingBgChanged()    { canvas.requestPaint() }
                function onErrModeChanged()   { canvas.requestPaint() }
            }

            // ── Centre text overlay ──────────────────────────────────────────
            Column {
                anchors.centerIn: parent
                anchors.verticalCenterOffset: gauge.ringShift
                spacing: 0

                Item {
                    anchors.horizontalCenter: parent.horizontalCenter
                    implicitWidth:  mainLabel.implicitWidth + (subLabel.visible ? subLabel.implicitWidth : 0)
                    implicitHeight: mainLabel.implicitHeight

                    PlasmaComponents3.Label {
                        id: mainLabel
                        anchors.left: parent.left
                        text: gauge.errMode ? "–" : (gauge.centerOverride !== "" ? gauge.centerOverride : Math.round(gauge.animPercent) + "%")
                        color: gauge.errMode ? gauge.subColor : gauge.textColor
                        font.pixelSize: gauge.gaugeFont(0.22, Kirigami.Theme.defaultFont.pixelSize)
                        font.weight: Font.Bold
                        font.family: gauge.monoFamily

                        Behavior on color { ColorAnimation { duration: 800 } }
                    }

                    PlasmaComponents3.Label {
                        id: subLabel
                        anchors.left:     mainLabel.right
                        anchors.baseline: mainLabel.baseline
                        visible: !gauge.errMode && gauge.centerOverrideSub !== ""
                        text: gauge.centerOverrideSub
                        color: gauge.subColor
                        font.pixelSize: gauge.gaugeFont(0.13, Kirigami.Theme.smallFont.pixelSize)
                        font.weight: Font.Normal
                        font.family: gauge.monoFamily
                        opacity: 0.9
                    }

                    // outside the width of the item, so the number stays centred
                    Rectangle {
                        visible: !gauge.errMode && gauge.badge !== ""
                        anchors.left:           parent.right
                        anchors.verticalCenter: parent.top
                        implicitWidth:  badgeLabel.implicitWidth + Kirigami.Units.smallSpacing * 2
                        implicitHeight: badgeLabel.implicitHeight
                        radius: height / 2
                        color: "transparent"
                        border.color: gauge.badgeColor
                        border.width: 1

                        PlasmaComponents3.Label {
                            id: badgeLabel
                            anchors.centerIn: parent
                            text: gauge.badge
                            color: gauge.badgeColor
                            font.pixelSize: gauge.gaugeFont(0.08, Kirigami.Theme.smallFont.pixelSize)
                            font.weight: Font.Bold
                            font.family: gauge.monoFamily
                        }

                        HoverHandler { id: badgeHover }

                        PlasmaComponents3.ToolTip {
                            visible: badgeHover.hovered && gauge.badgeTip !== ""
                            text: gauge.badgeTip
                        }
                    }
                }

                PlasmaComponents3.Label {
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: gauge.errMode ? "" : gauge.resetIn
                    color: gauge.subColor
                    font.pixelSize: gauge.gaugeFont(0.10, Kirigami.Theme.smallFont.pixelSize)
                    font.weight: Font.Normal
                    font.family: gauge.monoFamily
                    opacity: 0.9
                }
            }
        }

        Rectangle {
            Layout.alignment: Qt.AlignHCenter
            // not opacity: it would fade the label too
            color: Qt.alpha(Kirigami.Theme.alternateBackgroundColor, 0.3)
            radius: Kirigami.Units.smallSpacing / 2
            implicitWidth:  labelText.implicitWidth  + Kirigami.Units.smallSpacing * 2
            implicitHeight: labelText.implicitHeight + Kirigami.Units.smallSpacing

            PlasmaComponents3.Label {
                id: labelText
                anchors.centerIn: parent
                text: gauge.label
                color: gauge.subColor
                font.pixelSize: Kirigami.Theme.smallFont.pixelSize
                font.family: gauge.monoFamily
                opacity: 0.8
            }
        }
    }
}
