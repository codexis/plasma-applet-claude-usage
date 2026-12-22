const fs = require('fs');
const path = require('path');

const jsPath = path.join(__dirname, '../../package/contents/code/usage.js');
let content = fs.readFileSync(jsPath, 'utf8');

// Remove .pragma library for Node.js
content = content.replace('.pragma library', '');

const moduleWrapper = { exports: {} };
const script = new Function('module', 'exports', content + '\nmodule.exports = { parseUsage, isTransient, hasReset, isDoubleUsage };');
script(moduleWrapper, moduleWrapper.exports);

const { parseUsage, isTransient, hasReset, isDoubleUsage } = moduleWrapper.exports;

// Shape of usage_report.rate_limits, see docs/usage-report.json. The rows are
// deliberately not in display order.
const row = (kind, percent, resets_at = '2026-12-24T22:00:00+00:00') => ({
    kind, percent, resets_at, group: kind === 'session' ? 'session' : 'weekly',
    scope: null, severity: 'normal', is_active: false,
});
const report = {
    limits: [row('weekly_all', 67), row('session', 38, '2026-12-22T14:20:00+01:00')],
    extra_usage: {
        is_enabled: false,
        monthly_limit: null, used_credits: null, utilization: null, currency: null,
    },
};
const extraOn = {
    is_enabled: true,
    monthly_limit: 1700,
    used_credits: 877.0,
    utilization: 51.588235294117645,
    currency: 'EUR',
};

describe('parseUsage', () => {
    describe('errors', () => {
        test('passes an error from fetch_usage.py through', () => {
            expect(parseUsage({ error: 'no_cli' })).toEqual({ error: 'no_cli' });
            expect(parseUsage({ error: 'unavailable' })).toEqual({ error: 'unavailable' });
        });

        test('reports "parse error" for output without a list of limits', () => {
            for (const v of [null, 42, 'limits', {}, { limits: null }]) {
                expect(parseUsage(v)).toEqual({ error: 'parse error' });
            }
        });
    });

    describe('session and weekly windows', () => {
        test('rows are picked by kind, not by order', () => {
            const r = parseUsage(report);
            expect(r.error).toBe('');
            expect(r.session.value).toBeCloseTo(0.38, 10);
            expect(r.session.percent).toBe(38);
            expect(r.weekly.value).toBeCloseTo(0.67, 10);
            expect(r.weekly.percent).toBe(67);
        });

        test('passes resets_at through; null reads as ""', () => {
            expect(parseUsage(report).session.resetsAt).toBe('2026-12-22T14:20:00+01:00');
            expect(parseUsage({ limits: [row('session', 5, null)] }).session.resetsAt).toBe('');
        });

        test.each([[0, 0, 0], [100, 1, 100], [46.5, 0.465, 47], [81.1, 0.811, 81]])(
            'percent %p gives arc %p and label %p', (percent, value, label) => {
                const { session } = parseUsage({ limits: [row('session', percent)] });
                expect(session.value).toBeCloseTo(value, 10);
                expect(session.percent).toBe(label);
            });

        test('a missing window is null, not 0%', () => {
            const r = parseUsage({ limits: [row('weekly_all', 9)] });
            expect(r.session).toBeNull();
            expect(r.weekly.percent).toBe(9);
            expect(parseUsage({ limits: [] })).toEqual({
                error: '', session: null, weekly: null, extra: null,
            });
        });

        test('a percent that is not a number makes the window null', () => {
            for (const percent of [null, undefined, '38', NaN]) {
                expect(parseUsage({ limits: [{ ...row('session', 0), percent }] }).session).toBeNull();
            }
        });

        test('scoped, unknown and damaged rows do not affect the others', () => {
            const r = parseUsage({ limits: [
                null, row('weekly_scoped', 90), row('weekly_scoped', 95), row('monthly_new', 50),
                ...report.limits,
            ] });
            expect(r.session.percent).toBe(38);
            expect(r.weekly.percent).toBe(67);
        });
    });

    describe('extra usage', () => {
        test('amounts are divided by 100', () => {
            const { extra } = parseUsage({ ...report, extra_usage: extraOn });
            expect(extra.enabled).toBe(true);
            expect(extra.limit).toBeCloseTo(17.0, 10);
            expect(extra.used).toBeCloseTo(8.77, 10);
            expect(extra.value).toBeCloseTo(0.51588, 4);
            expect(extra.currency).toBe('EUR');
        });

        test('credits off: nulls read as zero and no currency', () => {
            expect(parseUsage(report).extra).toEqual({
                enabled: false, value: 0, limit: 0, used: 0, currency: '',
            });
        });

        test('null or missing extra_usage gives null', () => {
            expect(parseUsage({ ...report, extra_usage: null }).extra).toBeNull();
            expect(parseUsage({ limits: [] }).extra).toBeNull();
        });
    });
});

test('isTransient: only errors that may pass by themselves', () => {
    expect(['unavailable', 'timeout', 'cli_error'].every(isTransient)).toBe(true);
    expect(['no_cli', 'no_report', 'parse error', ''].some(isTransient)).toBe(false);
});

test('hasReset compares moments, whatever the time zone', () => {
    const now = new Date('2026-12-22T13:20:00Z');
    expect(hasReset('2026-12-22T14:20:00+01:00', now)).toBe(true);
    expect(hasReset('2026-12-22T13:20:01+00:00', now)).toBe(false);
    expect(hasReset('2026-12-22T13:20:00-05:00', now)).toBe(false);
    expect(hasReset('', now)).toBe(false);
});

test('isDoubleUsage: from Dec 21 11am PT until Jan 3 4pm PT', () => {
    const at = iso => isDoubleUsage(new Date(iso));
    expect(at('2026-12-21T18:59:59Z')).toBe(false);
    expect(at('2026-12-21T19:00:00Z')).toBe(true);
    expect(at('2027-01-03T23:59:59Z')).toBe(true);
    expect(at('2027-01-04T00:00:00Z')).toBe(false);
});
