"""Playwright full-analysis refresh contract; run against local CostLeak only."""
import json, os, re
from pathlib import Path
from playwright.sync_api import expect, sync_playwright

base = os.getenv('QA_URL', 'http://127.0.0.1:5173')
out = Path(os.getenv('QA_OUT', 'session-regression.json'))
key = 'costleak-active-analysis-v1'
outcomes = {}

with sync_playwright() as p:
    args = ['--no-sandbox','--disable-dev-shm-usage']
    opts = {'executable_path': os.environ['QA_CHROMIUM']} if 'QA_CHROMIUM' in os.environ else {}
    browser = p.chromium.launch(args=args, **opts)
    ctx = browser.new_context(viewport={'width':1440,'height':900})
    page = ctx.new_page()
    page.set_default_timeout(6000)
    nav = page.get_by_role('navigation', name='Main navigation')
    def start():
        page.goto(base + '/datasets')
        with page.expect_response(lambda r: r.url.endswith('/api/v1/analysis/demo')) as response:
            page.get_by_role('button', name='Run demo analysis').click()
        assert response.value.status == 200
        expect(page.get_by_text('10,700 transactions · Synthetic demonstration',exact=True)).to_be_visible()
        return response.value.json()['analysis_id']
    def datasets():
        nav.get_by_role('link',name='Datasets',exact=True).click()
        expect(page.get_by_role('heading',name='Dataset management')).to_be_visible()
    none = 'No dataset is currently active.'
    try:
        analysis_id = start()
        datasets()
        expect(page.get_by_role('button',name='Clear active analysis')).to_be_visible(timeout=8000)
        # Before the fix the button disappears when the provider is recreated.
        page.reload()
        expect(page.get_by_role('button',name='Clear active analysis')).to_be_visible(timeout=6000)
        pointer = page.evaluate('(key) => JSON.parse(sessionStorage.getItem(key))', key)
        assert pointer == {'id':analysis_id,'currency':'INR'},pointer
        outcomes['reload_restores_same_analysis_with_pointer_only'] = True
        other = ctx.new_page()
        other.goto(base+'/datasets')
        expect(other.get_by_text(none,exact=True)).to_be_visible()
        other.close()
        outcomes['isolated_from_independent_tab'] = True
        page.get_by_role('button',name='Clear active analysis').click()
        page.reload()
        expect(page.get_by_text(none,exact=True)).to_be_visible()
        assert page.evaluate('(key) => sessionStorage.getItem(key)',key) is None
        outcomes['intentional_clear_stays_cleared'] = True
        # Verify handling of a genuine expired ID: replace only the local pointer
        # with a well-formed but never issued UUID; the real backend returns 404.
        page.evaluate('([key]) => sessionStorage.setItem(key, JSON.stringify({id:"00000000-0000-0000-0000-000000000000",currency:"INR"}))',[key])
        with page.expect_response(lambda r: '/00000000-0000-0000-0000-000000000000/overview' in r.url) as expired:
            page.reload()
        assert expired.value.status == 404
        expect(page.get_by_text(none,exact=True)).to_be_visible()
        page.wait_for_function('(key) => sessionStorage.getItem(key) === null',arg=key)
        outcomes['expired_server_pointer_discarded'] = True
    except Exception as exc:
        outcomes['failed'] = str(exc)
    finally:
        out.write_text(json.dumps(outcomes,indent=2))
        browser.close()
assert 'failed' not in outcomes, outcomes
