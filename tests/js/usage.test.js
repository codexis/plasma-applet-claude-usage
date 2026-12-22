const fs = require('fs');
const path = require('path');

const jsPath = path.join(__dirname, '../../package/contents/code/usage.js');
let content = fs.readFileSync(jsPath, 'utf8');

// Remove .pragma library for Node.js
content = content.replace('.pragma library', '');

const moduleWrapper = { exports: {} };
const script = new Function('module', 'exports', content + '\nmodule.exports = { parseUsage };');
script(moduleWrapper, moduleWrapper.exports);

const { parseUsage } = moduleWrapper.exports;

// Trimmed from a real response, 2026-12-20 (extra usage credits off).
const current = {
    five_hour: {
        utilization: 47.0, utilization_precise: 46.5,
        resets_at: '2026-12-20T14:10:00+00:00',
        limit_dollars: null, used_dollars: null, remaining_dollars: null, locked_reason: null,
    },
    seven_day: {
        utilization: 82.0, utilization_precise: 81.1,
        resets_at: '2026-12-24T22:00:00+00:00',
        limit_dollars: null, used_dollars: null, remaining_dollars: null, locked_reason: null,
    },
    seven_day_omelette: null,
    extra_usage: {
        is_enabled: false,
        monthly_limit: null, used_credits: null, utilization: null,
        currency: null, decimal_places: null,
        disabled_reason: null, user_disabled: true,
    },
    meter: { show_from: 70.0, warning: 75.0, critical: 90.0 },
};

// Shape before utilization_precise, 2026-04-23 (extra usage credits on).
const older = {
    five_hour: { utilization: 80.0, resets_at: '2026-04-23T22:00:00+00:00' },
    seven_day: { utilization: 9.0, resets_at: '2026-04-23T22:00:00+00:00' },
    extra_usage: {
        is_enabled: true,
        monthly_limit: 1700,
        used_credits: 877.0,
        utilization: 51.588235294117645,
        currency: 'EUR',
    },
};

describe('parseUsage', () => {
    describe('errors', () => {
        test('passes an error from fetch_usage.py through', () => {
            expect(parseUsage({ error: 'no_token' })).toEqual({ error: 'no_token' });
            expect(parseUsage({ error: 'http_429' })).toEqual({ error: 'http_429' });
        });

        test('reports "parse error" for output that is not an object', () => {
            expect(parseUsage(null)).toEqual({ error: 'parse error' });
            expect(parseUsage(42)).toEqual({ error: 'parse error' });
            expect(parseUsage('five_hour')).toEqual({ error: 'parse error' });
        });
    });

    describe('session and weekly windows', () => {
        test('arc follows utilization_precise, the number follows utilization', () => {
            const r = parseUsage(current);
            expect(r.error).toBe('');
            expect(r.session.value).toBeCloseTo(0.465, 10);
            expect(r.session.percent).toBe(47);
            expect(r.weekly.value).toBeCloseTo(0.811, 10);
            expect(r.weekly.percent).toBe(82);
        });

        test('passes resets_at through', () => {
            const r = parseUsage(current);
            expect(r.session.resetsAt).toBe('2026-12-20T14:10:00+00:00');
            expect(r.weekly.resetsAt).toBe('2026-12-24T22:00:00+00:00');
        });

        test('without utilization_precise the arc uses utilization', () => {
            const r = parseUsage(older);
            expect(r.session.value).toBeCloseTo(0.8, 10);
            expect(r.session.percent).toBe(80);
            expect(r.weekly.value).toBeCloseTo(0.09, 10);
            expect(r.weekly.percent).toBe(9);
        });

        test('null utilization_precise falls back to utilization', () => {
            const r = parseUsage({ five_hour: { utilization: 12.0, utilization_precise: null } });
            expect(r.session.value).toBeCloseTo(0.12, 10);
            expect(r.session.percent).toBe(12);
        });

        test('without utilization the number is utilization_precise rounded', () => {
            const r = parseUsage({ five_hour: { utilization_precise: 46.4 } });
            expect(r.session.value).toBeCloseTo(0.464, 10);
            expect(r.session.percent).toBe(46);
        });

        test('a missing or null window reads as zero with no reset time', () => {
            const r = parseUsage({ five_hour: null });
            expect(r.session).toEqual({ value: 0, percent: 0, resetsAt: '' });
            expect(r.weekly).toEqual({ value: 0, percent: 0, resetsAt: '' });
        });

        test('null utilization and null resets_at read as zero and ""', () => {
            const r = parseUsage({ five_hour: { utilization: null, resets_at: null } });
            expect(r.session).toEqual({ value: 0, percent: 0, resetsAt: '' });
        });
    });

    describe('extra usage', () => {
        test('amounts are divided by 100', () => {
            const r = parseUsage(older);
            expect(r.extra.enabled).toBe(true);
            expect(r.extra.limit).toBeCloseTo(17.0, 10);
            expect(r.extra.used).toBeCloseTo(8.77, 10);
            expect(r.extra.value).toBeCloseTo(0.51588, 4);
            expect(r.extra.currency).toBe('EUR');
        });

        test('credits off: nulls read as zero and no currency', () => {
            expect(parseUsage(current).extra).toEqual({
                enabled: false, value: 0, limit: 0, used: 0, currency: '',
            });
        });

        test('null or missing extra_usage gives null', () => {
            expect(parseUsage({ ...older, extra_usage: null }).extra).toBeNull();
            expect(parseUsage({ five_hour: older.five_hour }).extra).toBeNull();
        });
    });

    describe('limit resets', () => {
        const grant = { resets_left: 1, paused: false, ends_at: '2026-12-25T07:59:00+00:00' };
        const resets = (...grants) => parseUsage({ cedar_ember: { grants } }).resets;

        test('reads the number left and the expiry', () => {
            expect(resets(grant)).toEqual({ left: 1, endsAt: grant.ends_at });
        });

        test('adds grants up and keeps the earliest expiry', () => {
            const earlier = { resets_left: 2, ends_at: '2026-12-23T00:00:00+00:00' };
            expect(resets(grant, earlier)).toEqual({ left: 3, endsAt: earlier.ends_at });
        });

        test('skips used up and paused grants', () => {
            expect(resets({ ...grant, resets_left: 0 }, { ...grant, paused: true })).toBeNull();
        });

        test('null without cedar_ember or grants', () => {
            expect(parseUsage({}).resets).toBeNull();
            expect(parseUsage({ cedar_ember: null }).resets).toBeNull();
            expect(resets()).toBeNull();
        });
    });
});
