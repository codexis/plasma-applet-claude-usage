import QtQuick
import QtTest
import "../../package/contents/code/usage.js" as Usage

// Proves usage.js loads and behaves the same in Qt's JS engine as in Jest.
TestCase {
    name: "UsageTests"

    readonly property var current: ({
        five_hour: { utilization: 47.0, utilization_precise: 46.5, resets_at: "2026-12-20T14:10:00+00:00" },
        seven_day: { utilization: 82.0, utilization_precise: 81.1, resets_at: "2026-12-24T22:00:00+00:00" },
        extra_usage: { is_enabled: false, monthly_limit: null, used_credits: null, utilization: null, currency: null }
    })

    readonly property var older: ({
        five_hour: { utilization: 80.0, resets_at: "2026-04-23T22:00:00+00:00" },
        seven_day: { utilization: 9.0, resets_at: "2026-04-23T22:00:00+00:00" },
        extra_usage: { is_enabled: true, monthly_limit: 1700, used_credits: 877.0, utilization: 51.59, currency: "EUR" }
    })

    function test_error_passthrough() {
        compare(Usage.parseUsage({ error: "http_429" }).error, "http_429")
    }

    function test_not_an_object() {
        compare(Usage.parseUsage(null).error, "parse error")
    }

    function test_precise_for_arc_integer_for_label() {
        var r = Usage.parseUsage(current)
        compare(r.error, "")
        fuzzyCompare(r.session.value, 0.465, 1e-9)
        compare(r.session.percent, 47)
        fuzzyCompare(r.weekly.value, 0.811, 1e-9)
        compare(r.weekly.percent, 82)
        compare(r.session.resetsAt, "2026-12-20T14:10:00+00:00")
    }

    function test_without_precise() {
        var r = Usage.parseUsage(older)
        fuzzyCompare(r.session.value, 0.8, 1e-9)
        compare(r.session.percent, 80)
    }

    function test_missing_window() {
        var r = Usage.parseUsage({ five_hour: null })
        compare(r.session.value, 0)
        compare(r.session.percent, 0)
        compare(r.session.resetsAt, "")
    }

    function test_extra_enabled() {
        var r = Usage.parseUsage(older)
        compare(r.extra.enabled, true)
        fuzzyCompare(r.extra.limit, 17.0, 1e-9)
        fuzzyCompare(r.extra.used, 8.77, 1e-9)
        compare(r.extra.currency, "EUR")
    }

    function test_extra_disabled() {
        var r = Usage.parseUsage(current)
        compare(r.extra.enabled, false)
        compare(r.extra.limit, 0)
        compare(r.extra.currency, "")
    }

    function test_resets() {
        var r = Usage.parseUsage({ cedar_ember: { grants: [
            { resets_left: 1, paused: false, ends_at: "2026-12-25T07:59:00+00:00" }
        ] } })
        compare(r.resets.left, 1)
        compare(r.resets.endsAt, "2026-12-25T07:59:00+00:00")
        compare(Usage.parseUsage(current).resets, null)
    }

    function test_extra_absent() {
        compare(Usage.parseUsage({ five_hour: older.five_hour }).extra, null)
    }
}
