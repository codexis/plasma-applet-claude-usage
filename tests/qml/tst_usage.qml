import QtQuick
import QtTest
import "../../package/contents/code/usage.js" as Usage

// Proves usage.js loads and behaves the same in Qt's JS engine as in Jest.
TestCase {
    name: "UsageTests"

    readonly property var report: ({
        limits: [
            { kind: "weekly_scoped", percent: 90, resets_at: null },
            { kind: "weekly_all", percent: 81.1, resets_at: "2026-12-24T22:00:00+00:00" },
            { kind: "session", percent: 38, resets_at: "2026-12-22T13:20:00+00:00" }
        ],
        extra_usage: { is_enabled: true, monthly_limit: 1700, used_credits: 877.0, utilization: 51.59, currency: "EUR" }
    })

    function test_error_passthrough() {
        compare(Usage.parseUsage({ error: "unavailable" }).error, "unavailable")
    }

    function test_no_limits() {
        compare(Usage.parseUsage(null).error, "parse error")
        compare(Usage.parseUsage({ limits: null }).error, "parse error")
    }

    // main.qml passes the result of JSON.parse, so the array check must hold for it too.
    function test_windows_by_kind() {
        var r = Usage.parseUsage(JSON.parse(JSON.stringify(report)))
        compare(r.error, "")
        fuzzyCompare(r.session.value, 0.38, 1e-9)
        compare(r.session.percent, 38)
        compare(r.session.resetsAt, "2026-12-22T13:20:00+00:00")
        fuzzyCompare(r.weekly.value, 0.811, 1e-9)
        compare(r.weekly.percent, 81)
    }

    function test_missing_window() {
        var r = Usage.parseUsage({ limits: [] })
        compare(r.session, null)
        compare(r.weekly, null)
        compare(r.extra, null)
    }

    function test_extra() {
        var r = Usage.parseUsage(report)
        compare(r.extra.enabled, true)
        fuzzyCompare(r.extra.limit, 17.0, 1e-9)
        fuzzyCompare(r.extra.used, 8.77, 1e-9)
        compare(r.extra.currency, "EUR")
    }

    function test_has_reset() {
        var now = new Date("2026-12-22T13:20:00Z")
        compare(Usage.hasReset("2026-12-22T14:20:00+01:00", now), true)
        compare(Usage.hasReset("2026-12-22T13:20:01+00:00", now), false)
        compare(Usage.hasReset("", now), false)
    }

    function test_double_usage() {
        compare(Usage.isDoubleUsage(new Date("2026-12-21T18:59:59Z")), false)
        compare(Usage.isDoubleUsage(new Date("2026-12-21T19:00:00Z")), true)
        compare(Usage.isDoubleUsage(new Date("2027-01-04T00:00:00Z")), false)
    }

    function test_is_transient() {
        compare(Usage.isTransient("unavailable"), true)
        compare(Usage.isTransient("no_report"), false)
    }
}
