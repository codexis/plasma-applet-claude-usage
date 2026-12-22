import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasma5support as PlasmaCore
import org.kde.plasma.plasmoid
import org.kde.kirigami as Kirigami
import org.kde.plasma.components 3.0 as PlasmaComponents3
import "../code/timeUtils.js" as TimeUtils
import "../code/usage.js" as Usage


PlasmoidItem {
    id: root

    Kirigami.Theme.inherit: true
    Kirigami.Theme.colorSet: Kirigami.Theme.Window

    toolTipMainText: i18n("Claude AI Usage")
    toolTipSubText: {
        if (!root.loaded) return root.computeStatusText() || i18n("Loading…")
        const session = root.valid5h ? root.percent5h + "%" : "–"
        const weekly  = root.valid7d ? root.percent7d + "%" : "–"
        const usage = root.extraPresent
            ? i18n("Session: %1 · Weekly: %2 · Extra usage: %3%",
                   session,
                   weekly,
                   Math.round(root.usageExtra * 100))
            : i18n("Session: %1 · Weekly: %2", session, weekly)
        return root.stale ? usage + "\n" + root.computeStatusText() : usage
    }

    // ── Size ────────────────────────────────────────────────────────────────
    preferredRepresentation: fullRepresentation
    Layout.minimumWidth: 580
    Layout.minimumHeight: 220
    Layout.preferredWidth: 720
    Layout.preferredHeight: 300

    // ── State ────────────────────────────────────────────────────────────────
    property real usage5h:  0.0   // 0.0 – 1.0: arc and color
    property real usage7d:  0.0
    property bool present5h: false   // the report may lack a window
    property bool present7d: false
    property int  percent5h: 0    // the integer shown
    property int  percent7d: 0
    property string reset5h: ""
    property string reset7d: ""
    property string errorMsg: ""
    property bool   loaded:   false
    property bool   stale:    false   // the last fetch failed, the values are from updatedAt
    property string updatedAt: ""

    // A stale percentage stops being true once its window has reset.
    readonly property bool valid5h: {
        root._tick  // re-evaluates each minute
        return root.loaded && root.present5h && !(root.stale && Usage.hasReset(root.reset5h))
    }
    readonly property bool valid7d: {
        root._tick
        return root.loaded && root.present7d && !(root.stale && Usage.hasReset(root.reset7d))
    }

    readonly property bool doubleUsage: {
        root._tick  // re-evaluates each minute
        return root.loaded && Usage.isDoubleUsage()
    }

    // ×2 next to the session and weekly percentages: see isDoubleUsage() in usage.js
    readonly property string usageBadge: root.doubleUsage ? "×2" : ""
    readonly property string usageBadgeTip: i18n("Double usage limits until %1",
        TimeUtils.formatResetTime(Usage.doubleUsageUntil(), Qt.locale()))

    property bool   extraPresent:  false
    property bool   extraEnabled:  false
    property real   usageExtra:    0.0
    property real   extraLimit:    0.0
    property real   extraUsed:     0.0
    property string extraCurrency: ""

    readonly property int kPollBase:     300000   // 5 min
    readonly property int kPollMax:     1800000   // 30 min
    readonly property int kTickInterval:  60000   // 1 min

    property int  _pollInterval: kPollBase
    property int  _tick: 0               // cycles 0–1439, triggers time-label re-eval each minute
    property bool _fetching: false       // guard against concurrent fetches
    property int  _retryIn: 0            // minutes until the next poll after a transient error

    readonly property var usageColorThresholds: ({
        green: 0.7,
        yellow: 0.75,
        orange: 0.9
    })

    ThemeAdapter {
        id: themeAdapter
    }

    function currencySymbol(code) {
        if (code === "EUR") return "€"
        if (code === "USD") return "$"
        return code
    }

    function _extraAmount() {
        return plasmoid.configuration.extraUsageDisplay === "remaining"
            ? (root.extraLimit - root.extraUsed)
            : root.extraUsed
    }

    function _formattedExtraAmountParts() {
        const [intPart, fracPart = "00"] = _extraAmount().toFixed(2).split(".")
        return { intPart, fracPart }
    }

    function computeExtraCenterText() {
        if (!root.extraPresent) return ""
        const { intPart } = _formattedExtraAmountParts()
        return currencySymbol(root.extraCurrency) + intPart
    }

    function computeExtraCenterSubText() {
        if (!root.extraPresent) return ""
        const { intPart, fracPart } = _formattedExtraAmountParts()
        if (Math.abs(parseInt(intPart, 10)) >= 100) return ""
        return "." + fracPart
    }

    function computeExtraLimitText() {
        if (!root.extraPresent) return ""
        return "/ " + currencySymbol(root.extraCurrency) + root.extraLimit.toFixed(0)
    }

    function colorFor(pct) {
        const thresholds = usageColorThresholds
        if (pct < thresholds.green) return themeAdapter.green
        if (pct < thresholds.yellow) return themeAdapter.yellow
        if (pct < thresholds.orange) return themeAdapter.orange
        return themeAdapter.red
    }

    function computeResetIn5h() {
        root._tick  // read to establish reactive dependency; re-evaluates each minute
        const locale = Qt.locale()
        return plasmoid.configuration.session5hResetMode === "exactTime"
            ? TimeUtils.formatResetTime(root.reset5h, locale)
            : TimeUtils.formatTimeLeft(root.reset5h)
    }

    function computeResetIn7d() {
        root._tick  // read to establish reactive dependency; re-evaluates each minute
        const locale = Qt.locale()
        return plasmoid.configuration.session1wResetMode === "timeLeft"
            ? TimeUtils.formatTimeLeftWeekly(root.reset7d)
            : TimeUtils.formatResetDate(root.reset7d, locale)
    }

    function computeErrorText() {
        switch (root.errorMsg) {
            case "":            return ""
            case "no_cli":      return i18n("⚠  Claude Code not found — install it to see your usage")
            case "no_report":   return i18n("⚠  No subscription limits — run “claude auth login” or update Claude Code")
            case "unavailable": return i18n("⚠  Usage data unavailable — retry in %1 min", root._retryIn)
            case "timeout":     return i18n("⚠  Claude Code timed out — retry in %1 min", root._retryIn)
            case "cli_error":   return i18n("⚠  Claude Code failed — retry in %1 min", root._retryIn)
            default:            return i18n("⚠  %1", root.errorMsg)
        }
    }

    function computeStatusText() {
        const text = computeErrorText()
        return root.stale
            ? i18n("%1 · data from %2", text, TimeUtils.formatResetTime(root.updatedAt, Qt.locale()))
            : text
    }

    function applyError(code) {
        root.errorMsg = code
        if (Usage.isTransient(code)) {
            // back off: double the interval, cap at 30 min; keep the last values
            root._pollInterval = Math.min(root._pollInterval * 2, root.kPollMax)
            pollTimer.restart()
            root._retryIn = Math.round(root._pollInterval / 60000)
            root.stale    = root.loaded
        } else {
            root.loaded = false
            root.stale  = false
        }
    }

    function applyWindows(session, weekly) {
        root.present5h = session !== null
        root.usage5h   = session ? session.value    : 0
        root.percent5h = session ? session.percent  : 0
        root.reset5h   = session ? session.resetsAt : ""
        root.present7d = weekly !== null
        root.usage7d   = weekly ? weekly.value    : 0
        root.percent7d = weekly ? weekly.percent  : 0
        root.reset7d   = weekly ? weekly.resetsAt : ""
    }

    // ── DataSource — runs Python script via shell ─────────────────────────────
    PlasmaCore.DataSource {
        id: ds
        engine: "executable"
        connectedSources: []

        onNewData: function(source, data) {
            const out = (data["stdout"] || "").trim()
            disconnectSource(source)
            root._fetching = false
            if (!out) return
            try {
                const r = Usage.parseUsage(JSON.parse(out))
                if (r.error) {
                    applyError(r.error)
                } else {
                    applyWindows(r.session, r.weekly)
                    if (r.extra !== null) {
                        root.extraPresent  = true
                        root.extraEnabled  = r.extra.enabled
                        root.usageExtra    = r.extra.value
                        root.extraLimit    = r.extra.limit
                        root.extraUsed     = r.extra.used
                        root.extraCurrency = r.extra.currency
                    } else {
                        root.extraPresent = false
                    }
                    root.errorMsg  = ""
                    root.stale     = false
                    root.updatedAt = new Date().toISOString()
                    root.loaded    = true
                    root._pollInterval = root.kPollBase
                    pollTimer.restart()
                }
            } catch(e) {
                applyError("parse error")
            }
        }
    }

    function doFetch() {
        if (root._fetching) return
        root._fetching = true
        const script  = Qt.resolvedUrl("../code/fetch_usage.py").toString().replace(/^file:\/\//, "")
        // Shell-safe: wrap in single quotes and escape any embedded single quotes.
        const escaped = script.replace(/'/g, "'\\''")
        ds.connectSource("python3 '" + escaped + "'")
    }

    // ── Timers ───────────────────────────────────────────────────────────────
    Timer {
        id: pollTimer
        interval: root._pollInterval
        repeat:   true
        running:  true
        onTriggered: doFetch()
    }

    Timer {
        interval: root.kTickInterval
        repeat:   true
        running:  true
        onTriggered: {
            root._tick = (root._tick + 1) % 1440
            if (root._retryIn > 0) root._retryIn -= 1
        }
    }

    Component.onCompleted: doFetch()

    // ── Full representation ──────────────────────────────────────────────────
    fullRepresentation: Item {
        id: card
        anchors.fill: parent

        ColumnLayout {
            anchors.fill: parent
            anchors.topMargin:    Kirigami.Units.smallSpacing
            anchors.leftMargin:   Kirigami.Units.gridUnit
            anchors.rightMargin:  Kirigami.Units.gridUnit
            anchors.bottomMargin: Kirigami.Units.gridUnit
            spacing: Kirigami.Units.smallSpacing

            // ── Header ───────────────────────────────────────────────────────
            RowLayout {
                Layout.fillWidth: true
                spacing: Kirigami.Units.smallSpacing

                Rectangle {
                    color: root.loaded && !root.stale ? themeAdapter.green : themeAdapter.subText
                    Behavior on color { ColorAnimation { duration: 600 } }
                    width: Kirigami.Units.smallSpacing; height: Kirigami.Units.smallSpacing; radius: width / 2
                }

                PlasmaComponents3.Label {
                    color: themeAdapter.text
                    font.pixelSize: Kirigami.Theme.defaultFont.pixelSize
                    font.weight: Font.Medium
                    font.family: themeAdapter.monoFamily
                    Layout.fillWidth: true
                    horizontalAlignment: Text.AlignHCenter
                    text: i18n("Claude AI Usage")
                }

                PlasmaComponents3.ToolButton {
                    icon.name: "view-refresh"
                    onClicked: doFetch()
                }
            }

            // ── Rings row ────────────────────────────────────────────────────
            RowLayout {
                Layout.fillWidth:  true
                Layout.fillHeight: true
                spacing: Kirigami.Units.gridUnit

                RingGauge {
                    accent: root.colorFor(root.usage5h)
                    errMode:  !root.valid5h
                    label:    i18n("Session")
                    Layout.fillHeight: true
                    Layout.fillWidth:  true
                    percent:  root.percent5h
                    resetIn:  root.computeResetIn5h()
                    ringBg:   themeAdapter.ring
                    subColor: themeAdapter.subText
                    textColor: themeAdapter.text
                    value:    root.usage5h
                    badge:     root.usageBadge
                    badgeTip:  root.usageBadgeTip
                    badgeColor: themeAdapter.green
                    visible:  plasmoid.configuration.showRing5h
                }

                Rectangle {
                    color: themeAdapter.separator
                    Layout.fillHeight: true
                    width: 1
                    visible: plasmoid.configuration.showRing5h && plasmoid.configuration.showRing7d
                }

                RingGauge {
                    accent:    root.colorFor(root.usage7d)
                    errMode:   !root.valid7d
                    label:     i18n("Weekly")
                    Layout.fillHeight: true
                    Layout.fillWidth: true
                    percent:   root.percent7d
                    resetIn:   root.computeResetIn7d()
                    ringBg:    themeAdapter.ring
                    subColor:  themeAdapter.subText
                    textColor: themeAdapter.text
                    value:     root.usage7d
                    badge:     root.usageBadge
                    badgeTip:  root.usageBadgeTip
                    badgeColor: themeAdapter.green
                    visible:   plasmoid.configuration.showRing7d
                }

                Rectangle {
                    color: themeAdapter.separator
                    Layout.fillHeight: true
                    width: 1
                    visible: (plasmoid.configuration.showRing5h || plasmoid.configuration.showRing7d)
                             && root.extraPresent && plasmoid.configuration.showRingExtra
                }

                RingGauge {
                    accent:            root.extraEnabled ? root.colorFor(root.usageExtra) : themeAdapter.subText
                    centerOverride:    root.computeExtraCenterText()
                    centerOverrideSub: root.computeExtraCenterSubText()
                    errMode:           !root.loaded
                    label:          i18n("Extra")
                    Layout.fillHeight: true
                    Layout.fillWidth:  true
                    resetIn:        root.computeExtraLimitText()
                    ringBg:         themeAdapter.ring
                    subColor:       themeAdapter.subText
                    textColor:      themeAdapter.text
                    value:          root.usageExtra
                    visible:        root.extraPresent && plasmoid.configuration.showRingExtra
                }
            }

            // ── Error / status strip ─────────────────────────────────────────
            PlasmaComponents3.Label {
                color: themeAdapter.error
                font.pixelSize: Kirigami.Theme.smallFont.pixelSize
                font.family: themeAdapter.monoFamily
                Layout.fillWidth: true
                text: root.computeStatusText()
                visible: root.errorMsg !== ""
                wrapMode: Text.Wrap
            }
        }
    }

    // ── Compact representation (panel icon) ──────────────────────────────────
    compactRepresentation: Item {
        MouseArea {
            anchors.fill: parent
            onClicked: root.expanded = !root.expanded
        }
        PlasmaComponents3.Label {
            anchors.centerIn: parent
            color: root.valid5h && !root.stale ? root.colorFor(root.usage5h) : themeAdapter.subText
            font.pixelSize: Kirigami.Theme.smallFont.pixelSize
            font.weight: Font.Bold
            font.family: themeAdapter.monoFamily
            text: root.valid5h ? root.percent5h + "%" : "…"
        }
    }
}
