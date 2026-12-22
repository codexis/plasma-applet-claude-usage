.pragma library

// Turns the JSON object printed by fetch_usage.py into the values main.qml shows.
// No Qt objects here, so Jest and qmltestrunner both load this file.

// The row of usage_report.rate_limits.limits with this kind, or null when the
// server sent none or its percent is not a number: a missing window is unknown, not 0%.
function _window(limits, kind) {
    for (let i = 0; i < limits.length; i++) {
        const row = limits[i]
        if (!row || row.kind !== kind) continue
        if (typeof row.percent !== "number" || !isFinite(row.percent)) return null
        return {
            value:    row.percent / 100,
            percent:  Math.round(row.percent),
            resetsAt: row.resets_at || ""
        }
    }
    return null
}

// extra_usage amounts are in minor units: monthly_limit 1700 means 17.00.
function _extra(ex) {
    if (ex === null || ex === undefined) return null
    return {
        enabled:  ex.is_enabled === true,
        value:    (ex.utilization   || 0) / 100,
        limit:    (ex.monthly_limit || 0) / 100,
        used:     (ex.used_credits  || 0) / 100,
        currency: ex.currency || ""
    }
}

// Returns { error } when the script reported an error or printed something
// without a list of limits, otherwise { error: "", session, weekly, extra }.
// session / weekly: null when the window is absent, else
//   { value: 0–1 for the arc and color, percent: integer label, resetsAt: ISO or "" }.
// extra: null when the report has no extra_usage, else { enabled, value, limit, used, currency }.
function parseUsage(obj) {
    if (obj === null || typeof obj !== "object") return { error: "parse error" }
    if (obj.error) return { error: String(obj.error) }
    if (!Array.isArray(obj.limits)) return { error: "parse error" }
    return {
        error:   "",
        session: _window(obj.limits, "session"),
        weekly:  _window(obj.limits, "weekly_all"),
        extra:   _extra(obj.extra_usage)
    }
}

// Errors that may pass by themselves: poll less often and keep the last values.
function isTransient(error) {
    return error === "unavailable" || error === "timeout" || error === "cli_error"
}

// True when the window has already reset, so a percentage read before that is no longer valid.
function hasReset(resetsAt, now) {
    return !!resetsAt && new Date(resetsAt) <= (now || new Date())
}

// Holiday 2026 offer: usage counts half toward the session and weekly limits.
// /usage does not report it, so the dates are fixed here:
// https://support.claude.com/en/articles/19096155-holiday-2026-usage-promotion
const DOUBLE_USAGE_FROM  = "2026-12-21T19:00:00Z"   // Dec 21, 11am PT
const DOUBLE_USAGE_UNTIL = "2027-01-04T00:00:00Z"   // Jan 3, 4pm PT

function isDoubleUsage(now) {
    const t = now || new Date()
    return t >= new Date(DOUBLE_USAGE_FROM) && t < new Date(DOUBLE_USAGE_UNTIL)
}

function doubleUsageUntil() {
    return DOUBLE_USAGE_UNTIL
}
