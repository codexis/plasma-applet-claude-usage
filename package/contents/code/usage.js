.pragma library

// Turns the JSON object printed by fetch_usage.py into the values main.qml shows.
// No Qt objects here, so Jest and qmltestrunner both load this file.

function _number(v) {
    return typeof v === "number" && isFinite(v) ? v : null
}

function _firstNumber(a, b) {
    const x = _number(a)
    if (x !== null) return x
    const y = _number(b)
    return y !== null ? y : 0
}

// A usage window (five_hour, seven_day). The arc and its color follow
// utilization_precise; the number shows utilization, the integer claude.ai shows.
// Each falls back to the other field when its own is missing or null.
function _window(w) {
    if (!w) return { value: 0, percent: 0, resetsAt: "" }
    return {
        value:    _firstNumber(w.utilization_precise, w.utilization) / 100,
        percent:  Math.round(_firstNumber(w.utilization, w.utilization_precise)),
        resetsAt: w.resets_at || ""
    }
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

// cedar_ember.grants are the limit resets the account holds. Returns how many
// are left and when the first of them expires, or null when there are none.
function _resets(ce) {
    const grants = ce && ce.grants || []
    let left = 0
    let endsAt = ""
    for (let i = 0; i < grants.length; i++) {
        const g = grants[i]
        const n = _number(g.resets_left)
        if (g.paused || n === null || n <= 0) continue
        left += n
        if (g.ends_at && (!endsAt || new Date(g.ends_at) < new Date(endsAt))) endsAt = g.ends_at
    }
    return left > 0 ? { left: left, endsAt: endsAt } : null
}

// Returns { error } when the script reported an error or printed something
// that is not an object, otherwise { error: "", session, weekly, extra, resets }.
// session / weekly: { value: 0–1 for the arc and color, percent: integer label, resetsAt: ISO or "" }.
// extra: null when the response has no extra_usage, else { enabled, value, limit, used, currency }.
// resets: null when no limit reset is available, else { left, endsAt: ISO or "" }.
function parseUsage(obj) {
    if (obj === null || typeof obj !== "object") return { error: "parse error" }
    if (obj.error) return { error: String(obj.error) }
    return {
        error:   "",
        session: _window(obj.five_hour),
        weekly:  _window(obj.seven_day),
        extra:   _extra(obj.extra_usage),
        resets:  _resets(obj.cedar_ember)
    }
}
