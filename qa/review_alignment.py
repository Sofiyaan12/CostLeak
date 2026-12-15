from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from qa.release_browser import service
import os
out=Path("qa-output/align")
out.mkdir(exist_ok=True,parents=True)
with service('align',None,out) as url,sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=os.environ.get('QA_CHROMIUM'))
    p=b.new_page(viewport=dict(width=1460,height=796))
    p.set_default_timeout(6000)
    p.goto(url+'/datasets')
    p.locator('input[type=file]').first.set_input_files('examples/seasonal_demo.csv')
    p.get_by_role('button',name='Review dataset').click()
    r=p.locator('.ci-review-controls')
    expect(r).to_be_visible()
    for w in (1460,1280,820,390):
        p.set_viewport_size(dict(width=w,height=796))
        p.wait_for_timeout(300)
        r.scroll_into_view_if_needed()
        boxes=r.locator('button').evaluate_all('els=>els.map(e=>[e.offsetLeft,e.offsetTop,e.offsetWidth,e.offsetHeight])')
        print(w,boxes,p.locator('aside nav').first.evaluate('e=>e.scrollHeight-e.clientHeight'))
        assert p.evaluate('document.documentElement.scrollWidth<=window.innerWidth')
        assert len(boxes)==3 and (w<1200 or len({a[1] for a in boxes})==1)
        assert w>820 or len({a[0] for a in boxes})==1
        r.screenshot(path=out/f'{w}.png')
    p.get_by_role('button',name='Back to columns').click()
    p.get_by_role('button',name='Review dataset').click()
    p.get_by_role('button',name='Analyze dataset').click()
    expect(p.get_by_role('heading',name='Executive overview')).to_be_visible()
    print('PASS')
    b.close()
