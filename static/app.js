(() => {
    'use strict';

    const API_EVALUATE = '/api/v1/evaluate';
    const API_PDF = '/api/v1/report/pdf';
    const MIN_PLOT_MS = 900;

    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
    const SVG_NS = 'http://www.w3.org/2000/svg';
    const nf = new Intl.NumberFormat('sv-SE', { maximumFractionDigits: 0 });
    const nf1 = new Intl.NumberFormat('sv-SE', { maximumFractionDigits: 1 });
    const kr = (n) => nf.format(Math.round(n));

    const RISK = {
        Low: { label: 'Låg risk', tone: 'safe' },
        Medium: { label: 'Måttlig risk', tone: 'caution' },
        High: { label: 'Hög risk', tone: 'stress' },
        Critical: { label: 'Kritisk risk', tone: 'critical' },
    };

    const $ = (sel, root = document) => root.querySelector(sel);
    const form = $('#analysis-form');
    const region = $('#result-region');
    const runButton = $('#run');

    /* ---------- tiny DOM helpers ---------- */
    function h(tag, attrs, ...children) {
        const el = document.createElement(tag);
        applyAttrs(el, attrs);
        appendKids(el, children);
        return el;
    }
    function s(tag, attrs, ...children) {
        const el = document.createElementNS(SVG_NS, tag);
        applyAttrs(el, attrs);
        appendKids(el, children);
        return el;
    }
    function applyAttrs(el, attrs) {
        for (const [key, value] of Object.entries(attrs || {})) {
            if (value === undefined || value === null || value === false) continue;
            if (key === 'text') el.textContent = value;
            else el.setAttribute(key, value === true ? '' : String(value));
        }
    }
    function appendKids(el, children) {
        for (const child of children.flat()) {
            if (child === undefined || child === null || child === false) continue;
            el.append(child instanceof Node ? child : document.createTextNode(String(child)));
        }
    }
    function icon(name) {
        return s('svg', { class: 'icon', 'aria-hidden': 'true', focusable: 'false' }, s('use', { href: `#i-${name}` }));
    }

    /* ---------- tooltip ---------- */
    let tip = null;
    function showTip(target, { title, value, text }) {
        hideTip();
        const host = target.closest('.chart-sheet');
        tip = h('div', { class: 'tip', role: 'tooltip' }, h('strong', { text: title }), h('b', { text: value }), text);
        host.append(tip);
        const hostBox = host.getBoundingClientRect();
        const box = target.getBoundingClientRect();
        const tipBox = tip.getBoundingClientRect();
        let left = box.left - hostBox.left + box.width / 2 - tipBox.width / 2;
        left = Math.max(8, Math.min(left, hostBox.width - tipBox.width - 8));
        let top = box.top - hostBox.top - tipBox.height - 10;
        if (top < 8) top = box.bottom - hostBox.top + 10;
        tip.style.left = `${left}px`;
        tip.style.top = `${top}px`;
    }
    function hideTip() {
        if (tip) tip.remove();
        tip = null;
    }
    function attachTip(el, info) {
        el.addEventListener('mouseenter', () => showTip(el, info));
        el.addEventListener('focus', () => showTip(el, info));
        el.addEventListener('mouseleave', hideTip);
        el.addEventListener('blur', hideTip);
    }
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape') hideTip(); });

    /* ---------- form handling ---------- */
    const MESSAGES = {
        valueMissing: () => 'Fyll i ett värde.',
        badInput: () => 'Ange ett tal.',
        rangeUnderflow: (i) => `Värdet måste vara minst ${i.min}.`,
        rangeOverflow: (i) => `Värdet får vara högst ${i.max}.`,
        stepMismatch: () => 'Ange ett heltal.',
    };

    function setFieldError(input, message) {
        const field = input.closest('.field');
        let err = field.querySelector('.field-error');
        if (!message) {
            if (err) err.remove();
            field.removeAttribute('data-invalid');
            input.removeAttribute('aria-invalid');
            restoreDescribedBy(input);
            return;
        }
        if (!err) {
            err = h('p', { class: 'field-error', id: `${input.id}-error` });
            field.append(err);
        }
        err.textContent = message;
        field.setAttribute('data-invalid', '');
        input.setAttribute('aria-invalid', 'true');
        const hint = field.querySelector('.hint');
        input.setAttribute('aria-describedby', [hint && hint.id, err.id].filter(Boolean).join(' '));
    }
    function restoreDescribedBy(input) {
        const hint = input.closest('.field').querySelector('.hint');
        if (hint) input.setAttribute('aria-describedby', hint.id);
        else input.removeAttribute('aria-describedby');
    }

    function validateForm() {
        let first = null;
        for (const input of form.querySelectorAll('input[type="number"]')) {
            let message = '';
            for (const key of Object.keys(MESSAGES)) {
                if (input.validity[key]) { message = MESSAGES[key](input); break; }
            }
            setFieldError(input, message);
            if (message && !first) first = input;
        }
        const price = form.elements.price;
        const down = form.elements.down_payment;
        if (!price.validity.badInput && !down.validity.badInput && Number(down.value) > Number(price.value) && !down.getAttribute('aria-invalid')) {
            setFieldError(down, 'Kontantinsatsen kan inte vara större än köpeskillingen.');
            first = first || down;
        }
        if (first) first.focus();
        return !first;
    }

    form.addEventListener('input', (e) => {
        if (e.target.matches('input[type="number"]') && e.target.getAttribute('aria-invalid')) setFieldError(e.target, '');
    });

    function readInput() {
        const num = (name) => Number(form.elements[name].value);
        const year = form.elements.building_year.value.trim();
        const data = {
            price: num('price'),
            down_payment: num('down_payment'),
            monthly_fee: num('monthly_fee'),
            monthly_gross_income: num('monthly_gross_income'),
            current_interest: Number((num('current_interest') / 100).toFixed(6)),
            borrowers: num('borrowers'),
            adults_in_household: num('adults_in_household'),
            children_in_household: num('children_in_household'),
            association_debt_per_sqm: num('association_debt_per_sqm'),
            apartment_sqm: num('apartment_sqm'),
            is_tomtratt: form.elements.is_tomtratt.checked,
            has_commercial_revenue: form.elements.has_commercial_revenue.checked,
            has_rental_apartments: form.elements.has_rental_apartments.checked,
        };
        if (year) data.building_year = Number(year);
        return data;
    }

    /* ---------- API ---------- */
    let inflight = null;

    async function evaluate(payload, signal) {
        let response;
        try {
            response = await fetch(API_EVALUATE, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
                body: JSON.stringify(payload),
                signal,
            });
        } catch (err) {
            if (err.name === 'AbortError') throw err;
            throw new ApiError('Kunde inte nå servern. Kontrollera anslutningen och försök igen.');
        }
        let body = null;
        try { body = await response.json(); } catch { /* non-JSON error body */ }
        if (!response.ok) throw new ApiError(null, describeErrors(body, response.status));
        return body;
    }

    class ApiError extends Error {
        constructor(message, details = []) {
            super(message || 'Beräkningen misslyckades.');
            this.details = details;
        }
    }

    function describeErrors(body, status) {
        const detail = body && body.detail;
        if (Array.isArray(detail)) {
            return detail.map((item) => {
                const name = item.loc && item.loc[item.loc.length - 1];
                const label = form.querySelector(`label[for="${CSS.escape(String(name))}"]`);
                const field = label ? label.textContent : name;
                return `${field}: ${item.msg}`;
            });
        }
        if (typeof detail === 'string') return [detail];
        return [`Servern svarade med fel ${status}.`];
    }

    /* ---------- result region states ---------- */
    function setBusy(busy) {
        region.setAttribute('aria-busy', String(busy));
        runButton.setAttribute('aria-disabled', String(busy));
        runButton.querySelector('.cta__label').textContent = busy ? 'Simulerar …' : 'Kör simulerad riskanalys';
    }

    function bellPath(width, height, base) {
        const pts = [];
        for (let i = 0; i <= 60; i++) {
            const t = i / 60;
            const y = Math.exp(-Math.pow((t - 0.42) / 0.17, 2) / 2);
            pts.push(`${i === 0 ? 'M' : 'L'}${(t * width).toFixed(1)} ${(base - y * (height - 24)).toFixed(1)}`);
        }
        return pts.join(' ');
    }

    function buildPlotter() {
        const svg = s('svg', { 'aria-hidden': 'true' });
        const canvas = h('div', { class: 'plotter__canvas' }, svg);

        // Paint after insertion so the viewBox matches real pixels and the sample dots stay round
        const paint = () => {
            const W = Math.max(canvas.clientWidth, 200);
            const H = canvas.clientHeight;
            svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
            svg.append(s('path', { class: 'plotter__line', d: bellPath(W, H, H - 8), pathLength: '1' }));
            const samples = 34;
            for (let i = 0; i < samples; i++) {
                const t = 0.04 + (0.92 * i) / (samples - 1);
                const y = Math.exp(-Math.pow((t - 0.42) / 0.17, 2) / 2);
                const dot = s('circle', { class: 'plotter__sample', cx: (t * W).toFixed(1), cy: (H - 8 - y * (H - 24) - 5).toFixed(1), r: 3 });
                if (t > 0.72) dot.setAttribute('data-tail', '');
                dot.style.animationDelay = `${((i * 37) % 34) * 40}ms`;
                svg.append(dot);
            }
        };

        const out = h('output', { 'aria-hidden': 'true' }, '0', h('small', { text: ' / 10 000' }));
        const plotter = h('section', { class: 'sheet plotter', 'aria-label': 'Beräkning pågår' },
            h('p', { class: 'visually-hidden', role: 'status', text: 'Simulerar 10 000 scenarier …' }),
            canvas,
            h('div', { class: 'plotter__count' }, h('span', { text: 'Simulerar framtida räntor, avgifter och renoveringar' }), out),
        );
        return { plotter, out, paint };
    }

    function runCounter(out) {
        const start = performance.now();
        let target = 9900;
        let frame = 0;
        const tick = (now) => {
            const t = Math.min(1, (now - start) / MIN_PLOT_MS);
            const value = Math.floor(target * (1 - Math.pow(1 - t, 3)));
            out.firstChild.textContent = nf.format(value);
            if (t < 1 || target < 10000) frame = requestAnimationFrame(tick);
        };
        frame = requestAnimationFrame(tick);
        return () => { target = 10000; cancelAnimationFrame(frame); out.firstChild.textContent = nf.format(10000); };
    }

    function showError(error) {
        region.replaceChildren();
        const details = error.details && error.details.length ? h('ul', null, error.details.map((d) => h('li', { text: d }))) : null;
        const sheet = h('section', { class: 'error-sheet', role: 'alert', tabindex: '-1' },
            h('h2', { text: 'Det gick inte att beräkna' }),
            h('p', { text: error.details && error.details.length ? 'Kontrollera uppgifterna och försök igen.' : error.message }),
            details,
        );
        region.append(sheet);
        sheet.focus({ preventScroll: true });
        sheet.scrollIntoView({ behavior: reduceMotion.matches ? 'auto' : 'smooth', block: 'center' });
    }

    /* ---------- analysis flow ---------- */
    form.addEventListener('submit', async (event) => {
        event.preventDefault();
        if (runButton.getAttribute('aria-disabled') === 'true') return;
        if (!validateForm()) return;

        const input = readInput();
        if (inflight) inflight.abort();
        inflight = new AbortController();
        const { signal } = inflight;

        setBusy(true);
        hideTip();
        const { plotter, out, paint } = buildPlotter();
        region.replaceChildren(plotter);
        paint();
        const finishCounter = runCounter(out);
        plotter.scrollIntoView({ behavior: reduceMotion.matches ? 'auto' : 'smooth', block: 'center' });

        try {
            const [res] = await Promise.all([
                evaluate(input, signal),
                new Promise((resolve) => setTimeout(resolve, reduceMotion.matches ? 0 : MIN_PLOT_MS)),
            ]);
            finishCounter();
            await new Promise((resolve) => setTimeout(resolve, reduceMotion.matches ? 0 : 180));
            if (signal.aborted) return;
            renderResult(res, input);
        } catch (err) {
            if (err.name === 'AbortError') return;
            showError(err instanceof ApiError ? err : new ApiError(null, [String(err.message || err)]));
        } finally {
            if (!signal.aborted) setBusy(false);
        }
    });

    /* ---------- distribution maths (client-side approximation) ----------
       The API returns summary figures, not the 10 000 samples. The curve is a log-normal
       with median = base case and 95th percentile = P95, so it is right-skewed and positive. */
    function lognormal(base, p95) {
        const sigma = Math.max(Math.log(p95 / base) / 1.645, 0.03);
        const mu = Math.log(base);
        const pdf = (x) => (x <= 0 ? 0 : Math.exp(-Math.pow(Math.log(x) - mu, 2) / (2 * sigma * sigma)) / (x * sigma));
        return { sigma, pdf };
    }

    /* ---------- result rendering ---------- */
    let current = null;

    function renderResult(res, input) {
        const risk = RISK[res.risk_level] || { label: String(res.risk_level), tone: 'caution' };
        const base = res.monthly_cost_base;
        const p95 = res.p95_cost;
        const budget = res.max_safe_budget;
        const loan = Math.max(0, input.price - input.down_payment);
        const ltv = input.price > 0 ? (loan / input.price) * 100 : 0;

        current = { res, input, base, p95, budget, view: 'bars' };

        const title = h('h2', { class: 'result-title', id: 'result-title', text: 'Resultat av simuleringen' });
        const root = h('section', { class: 'result', 'aria-labelledby': 'result-title', tabindex: '-1' },
            h('header', { class: 'result-head' },
                h('div', null, h('p', { class: 'eyebrow', text: 'Din riskprofil' }), title),
                h('div', { class: 'verdict-pill', 'data-tone': risk.tone },
                    h('span', { class: 'verdict-pill__dot', 'aria-hidden': 'true' }),
                    h('div', null, h('small', { text: 'Samlad bedömning' }), h('strong', { text: risk.label })),
                ),
            ),
            h('p', { class: 'result-lede' },
                `${res.verdict} Bostadslånet blir `,
                h('strong', { text: `${kr(loan)} kr` }),
                ' med en belåningsgrad på ',
                h('strong', { text: `${nf1.format(ltv)} %` }),
                '.',
            ),
            h('div', { class: 'stats' },
                statCard('base', 'Månadskostnad', 'wallet', kr(base), 'kr/mån', 'Bas · ränta, amortering & avgift'),
                statCard('stress', 'P95-kostnad', 'bars', kr(p95), 'kr/mån', `Stress · ${p95 >= base ? '+' : '−'}${kr(Math.abs(p95 - base))} kr mot bas`),
                statCard('safe', 'Säkerhetsmarginal', 'shield', nf1.format(res.probability_safe), '%',
                    budget > 0 ? `Chans att kostnaden ryms i budgeten på ${kr(budget)} kr/mån` : 'Efter levnadskostnader finns inget utrymme kvar för boendet'),
            ),
            buildChartSheet(),
            buildReading(res),
            buildFoot(),
        );

        region.replaceChildren(root);
        root.focus({ preventScroll: true });
        root.scrollIntoView({ behavior: reduceMotion.matches ? 'auto' : 'smooth', block: 'start' });
    }

    function statCard(kind, label, iconName, value, unit, note) {
        return h('div', { class: 'stat', 'data-kind': kind },
            h('div', { class: 'stat__top' },
                h('span', { class: 'stat__label', text: label }),
                h('span', { class: 'tile', 'aria-hidden': 'true' }, icon(iconName)),
            ),
            h('div', { class: 'stat__value' }, value, h('small', { text: unit })),
            h('p', { class: 'stat__note', text: note }),
        );
    }

    function buildChartSheet() {
        const tabs = [
            { id: 'bars', label: 'Kostnadsjämförelse', tag: 'staplar' },
            { id: 'curve', label: 'Monte Carlo-fördelning', tag: 'kurva' },
        ];
        const tablist = h('div', { class: 'tabs', role: 'tablist', 'aria-label': 'Diagramvy' },
            tabs.map((t, i) => h('button', {
                type: 'button', class: 'tab', role: 'tab', id: `tab-${t.id}`,
                'aria-controls': `panel-${t.id}`, 'aria-selected': String(i === 0), tabindex: i === 0 ? '0' : '-1',
            }, t.label, h('small', { text: t.tag }))),
        );
        const panelBars = h('div', { class: 'panel', role: 'tabpanel', id: 'panel-bars', 'aria-labelledby': 'tab-bars' }, buildBars());
        const panelCurve = h('div', { class: 'panel', role: 'tabpanel', id: 'panel-curve', 'aria-labelledby': 'tab-curve', hidden: true });

        const legend = h('ul', { class: 'legend' },
            h('li', null, h('span', { class: 'swatch', 'data-tone': 'stress' }), 'Stressgräns'),
        );

        const sheet = h('section', { class: 'sheet chart-sheet', 'aria-labelledby': 'chart-title' },
            h('div', { class: 'chart-head' },
                h('div', null,
                    h('h2', { class: 'result-title', id: 'chart-title', text: 'Kostnad mot trygg budget' }),
                    h('p', { class: 'sub', text: 'Månadskostnad i kronor' }),
                ),
                legend,
            ),
            tablist, panelBars, panelCurve,
            h('p', { class: 'chart-note' }, icon('info'), h('span', { text: 'Håll muspekaren över eller fokusera en datapunkt för detaljer.' })),
        );

        const tabEls = [...tablist.children];
        const select = (index, focus) => {
            tabEls.forEach((tab, i) => {
                tab.setAttribute('aria-selected', String(i === index));
                tab.tabIndex = i === index ? 0 : -1;
            });
            panelBars.hidden = index !== 0;
            panelCurve.hidden = index !== 1;
            current.view = tabs[index].id;
            hideTip();
            if (index === 0) { panelBars.replaceChildren(buildBars()); }
            else { drawCurve(panelCurve); setLegend(legend, true); }
            if (index === 0) setLegend(legend, false);
            if (focus) tabEls[index].focus();
        };
        tabEls.forEach((tab, i) => {
            tab.addEventListener('click', () => select(i, false));
            tab.addEventListener('keydown', (e) => {
                const last = tabEls.length - 1;
                const next = { ArrowRight: (i + 1) % tabEls.length, ArrowLeft: (i + last) % tabEls.length, Home: 0, End: last }[e.key];
                if (next === undefined) return;
                e.preventDefault();
                select(next, true);
            });
        });
        return sheet;
    }

    function setLegend(legend, curveView) {
        legend.replaceChildren(
            ...(curveView
                ? [
                    h('li', null, h('span', { class: 'swatch' }), 'Basfall'),
                    h('li', null, h('span', { class: 'swatch', 'data-tone': 'stress' }), 'Stressviktad svans'),
                    h('li', null, h('span', { class: 'swatch', 'data-tone': 'safe' }), 'Trygg budget'),
                ]
                : [h('li', null, h('span', { class: 'swatch', 'data-tone': 'stress' }), 'Stressgräns')]),
        );
    }

    function buildBars() {
        const { base, p95, budget } = current;
        const rows = [
            { label: 'Bas', tone: 'base', value: base, tipTitle: 'Basfall', text: 'Förväntad kostnad per månad med dagens ränta och avgift.' },
            { label: 'P95 stress', tone: 'stress', value: p95, tipTitle: 'P95 stress', text: 'I 95 av 100 simulerade scenarier blir kostnaden lägre än så här.' },
            { label: 'Trygg budget', tone: 'safe', value: budget, tipTitle: 'Trygg budget', text: budget > 0 ? 'Högsta månadskostnad som ryms efter hushållets levnadskostnader.' : 'Negativt värde: inkomsten räcker inte till levnadskostnader och boende.' },
        ];
        const max = Math.max(...rows.map((r) => r.value), 1) * 1.04;
        return h('ul', { class: 'bars' }, rows.map((row, i) => {
            const pctWidth = Math.max(0, (row.value / max) * 100);
            const outside = pctWidth < 22;
            const fill = h('div', {
                class: 'fill', 'data-tone': row.tone, 'data-outside': outside, 'data-empty': row.value <= 0, tabindex: '0', role: 'img',
                'aria-label': `${row.tipTitle}: ${kr(row.value)} kronor per månad. ${row.text}`,
            }, h('span', { text: `${kr(row.value)} kr` }));
            fill.style.width = `${pctWidth}%`;
            fill.style.setProperty('--delay', `${i * 0.12}s`);
            attachTip(fill, { title: row.tipTitle, value: `${kr(row.value)} kr/mån`, text: row.text });
            return h('li', { class: 'bar-row' }, h('span', { class: 'bar-row__label', text: row.label }), h('div', { class: 'track' }, fill));
        }));
    }

    function drawCurve(panel) {
        const { base, p95, budget } = current;
        const { sigma, pdf } = lognormal(base, p95);

        const budgetOnChart = budget >= base * 0.25 && budget <= p95 * 2;
        const lo = Math.max(0, Math.min(base * Math.exp(-2.4 * sigma), budgetOnChart ? budget * 0.88 : Infinity));
        const hi = Math.max(p95 * 1.1, budgetOnChart ? budget * 1.08 : 0);
        const N = 120;
        const xs = Array.from({ length: N + 1 }, (_, i) => lo + ((hi - lo) * i) / N);
        const ys = xs.map(pdf);
        const peak = Math.max(...ys, 1e-12);

        const wrap = h('div', { class: 'curve' });
        const plot = h('div', { class: 'curve__plot' });
        wrap.append(plot);
        panel.replaceChildren(wrap);

        const W = Math.max(plot.clientWidth, 200);
        const H = plot.clientHeight;
        const top = 22;
        const toX = (x) => ((x - lo) / (hi - lo)) * W;
        const toY = (y) => H - (y / peak) * (H - top);

        const line = xs.map((x, i) => `${i ? 'L' : 'M'}${toX(x).toFixed(1)} ${toY(ys[i]).toFixed(1)}`).join(' ');
        const svg = s('svg', { viewBox: `0 0 ${W} ${H}`, width: W, height: H, 'aria-hidden': 'true' },
            s('defs', null,
                s('pattern', { id: 'tail-hatch', width: 7, height: 7, patternUnits: 'userSpaceOnUse', patternTransform: 'rotate(135)' },
                    s('rect', { width: 7, height: 7, class: 'curve__tail-bg' }),
                    s('line', { x1: 0, y1: 0, x2: 0, y2: 7, class: 'curve__tail-line' }))));
        svg.append(s('path', { class: 'curve__area', d: `${line} L${W} ${H} L0 ${H} Z` }));

        const tailStart = xs.findIndex((x) => x >= p95);
        if (tailStart > -1) {
            const tail = xs.slice(tailStart).map((x, i) => `${i ? 'L' : 'M'}${toX(x).toFixed(1)} ${toY(ys[tailStart + i]).toFixed(1)}`).join(' ');
            svg.append(s('path', { class: 'curve__tail', d: `M${toX(p95).toFixed(1)} ${H} L${tail.slice(1)} L${W} ${H} Z` }));
        }
        svg.append(s('path', { class: 'curve__line', d: line, pathLength: '1' }));

        const markers = [
            { name: 'Bas', tone: 'base', x: base, text: 'Basfallet: förväntad månadskostnad med dagens ränta och avgift.' },
            { name: 'P95 stress', tone: 'stress', x: p95, text: 'Till höger om den här linjen ligger de dyraste 5 % av scenarierna.' },
            budgetOnChart && { name: 'Trygg budget', tone: 'safe', x: budget, text: 'Högsta månadskostnad som ryms efter hushållets levnadskostnader.' },
        ].filter(Boolean).sort((a, b) => a.x - b.x);

        const lane = h('div', { class: 'curve__lane' });
        let lastEdge = -Infinity;
        let level = 0;
        for (const m of markers) {
            const px = toX(m.x);
            const py = toY(pdf(m.x));
            svg.append(s('line', { class: 'curve__stem', x1: px, x2: px, y1: py, y2: H }));

            const dot = h('button', { type: 'button', class: 'dot', 'data-tone': m.tone, 'aria-label': `${m.name}: ${kr(m.x)} kronor per månad. ${m.text}` });
            dot.style.left = `${px}px`;
            dot.style.top = `${py}px`;
            attachTip(dot, { title: m.name, value: `${kr(m.x)} kr/mån`, text: m.text });
            plot.append(dot);

            // Stagger labels onto a second line when neighbours would collide
            level = px - lastEdge < 96 ? 1 - level : 0;
            lastEdge = px;
            const label = h('div', { class: 'lane-label', 'data-tone': m.tone, 'data-level': level }, m.name, h('span', { text: `${kr(m.x)} kr` }));
            label.style.left = `${px}px`;
            if (px < 56) label.setAttribute('data-edge', 'start');
            else if (px > W - 56) label.setAttribute('data-edge', 'end');
            lane.append(label);
        }
        plot.prepend(svg);
        if (!markers.length || lane.querySelector('[data-level="1"]') === null) lane.style.height = '2.7rem';

        wrap.append(
            lane,
            h('div', { class: 'axis' }, h('span', { text: `${kr(lo)} kr` }), h('span', { text: `${kr((lo + hi) / 2)} kr` }), h('span', { text: `${kr(hi)} kr` })),
            h('div', { class: 'curve__foot' },
                h('span', { text: 'Approximerad kurva anpassad till bas och P95' }),
                h('span', { text: 'n = 10 000' }),
            ),
        );
        if (!budgetOnChart) {
            wrap.append(h('p', { class: 'chart-note' }, icon('info'), h('span', { text: `Trygg budget (${kr(budget)} kr/mån) ligger utanför kurvans visningsintervall. Se kostnadsjämförelsen.` })));
        }
    }

    let resizeTimer = 0;
    let lastWidth = region.clientWidth;
    new ResizeObserver(() => {
        if (region.clientWidth === lastWidth) return;
        lastWidth = region.clientWidth;
        clearTimeout(resizeTimer);
        resizeTimer = setTimeout(() => {
            const panel = $('#panel-curve');
            if (current && panel && !panel.hidden) { hideTip(); drawCurve(panel); }
        }, 120);
    }).observe(region);

    function buildReading(res) {
        const actions = Array.isArray(res.recommended_actions) ? res.recommended_actions : [];
        return h('section', { class: `sheet reading${actions.length ? '' : ' reading--single'}`, 'aria-label': 'Tolkning och nästa steg' },
            h('div', null,
                h('h3', { text: 'Det här driver risken' }),
                h('p', { class: 'driver', text: res.main_driver }),
                h('p', { text: res.risk_reason }),
                h('div', { class: 'worst' }, h('span', { text: 'Värsta rimliga fall' }), h('span', { text: `${kr(res.max_possible_cost)} kr/mån` })),
            ),
            actions.length ? h('div', null,
                h('h3', { text: 'Gör innan du lägger bud' }),
                h('ol', { class: 'questions' }, actions.map((a) => h('li', null, h('span', { text: a })))),
            ) : null,
        );
    }

    function buildFoot() {
        const status = h('p', { class: 'status-line', role: 'status' });
        const pdfBtn = h('button', { type: 'button', class: 'btn btn--solid' }, icon('download'), h('span', { text: 'Spara PDF-rapport' }));
        const resetBtn = h('button', { type: 'button', class: 'btn btn--ghost' }, icon('redo'), 'Börja om');

        pdfBtn.addEventListener('click', async () => {
            if (pdfBtn.getAttribute('aria-disabled') === 'true') return;
            pdfBtn.setAttribute('aria-disabled', 'true');
            pdfBtn.lastChild.textContent = 'Skapar rapport …';
            status.textContent = '';
            try {
                await downloadPdf(current.input);
            } catch (err) {
                status.textContent = err.message;
            } finally {
                pdfBtn.removeAttribute('aria-disabled');
                pdfBtn.lastChild.textContent = 'Spara PDF-rapport';
            }
        });
        resetBtn.addEventListener('click', () => {
            if (inflight) inflight.abort();
            region.replaceChildren();
            current = null;
            form.reset();
            for (const input of form.querySelectorAll('input[aria-invalid]')) setFieldError(input, '');
            window.scrollTo({ top: 0, behavior: reduceMotion.matches ? 'auto' : 'smooth' });
            form.elements.price.focus({ preventScroll: true });
        });

        return h('footer', { class: 'result-foot' },
            h('p', { class: 'result-foot__note' }, icon('info'), h('span', { text: 'Rapporten sammanfattar dina inmatade värden och simulerade utfall.' })),
            h('div', { class: 'result-foot__actions' }, resetBtn, pdfBtn),
            status,
        );
    }

    async function downloadPdf(input) {
        const body = new URLSearchParams();
        for (const [key, value] of Object.entries(input)) {
            body.set(key === 'current_interest' ? 'current_interest_fraction' : key, String(value));
        }
        let response;
        try {
            response = await fetch(API_PDF, { method: 'POST', body });
        } catch {
            throw new Error('Kunde inte nå servern. Försök igen.');
        }
        if (!response.ok) throw new Error('Rapporten kunde inte skapas just nu.');
        const url = URL.createObjectURL(await response.blob());
        const link = h('a', { href: url, download: 'kopblick_analys.pdf' });
        document.body.append(link);
        link.click();
        link.remove();
        setTimeout(() => URL.revokeObjectURL(url), 10000);
    }

    /* ---------- dialogs (FAQ / About) with real URLs ---------- */
    const DIALOG_BY_PATH = { '/faq': 'dlg-faq', '/about': 'dlg-about' };
    const dialogs = [...document.querySelectorAll('dialog.paper-dialog')];

    function syncDialogsToPath() {
        const wanted = DIALOG_BY_PATH[location.pathname];
        for (const dlg of dialogs) {
            if (dlg.id === wanted) { if (!dlg.open) dlg.showModal(); }
            else if (dlg.open) dlg.close();
        }
    }

    document.addEventListener('click', (e) => {
        const link = e.target.closest('a[data-dialog]');
        if (!link || e.metaKey || e.ctrlKey || e.shiftKey) return;
        e.preventDefault();
        history.pushState(null, '', link.getAttribute('href'));
        syncDialogsToPath();
    });
    for (const dlg of dialogs) {
        dlg.addEventListener('click', (e) => {
            if (e.target === dlg || e.target.closest('[data-close]')) dlg.close();
        });
        dlg.addEventListener('keydown', (e) => {
            if (e.key === 'Escape') { e.preventDefault(); dlg.close(); }
        });
        dlg.addEventListener('close', () => {
            if (DIALOG_BY_PATH[location.pathname] === dlg.id) history.pushState(null, '', '/');
        });
    }
    window.addEventListener('popstate', syncDialogsToPath);
    syncDialogsToPath();
})();
