"""End-to-end Chromium smoke: interaction, results, bad input, exports, mobile."""
import json,os,threading,tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from app import server
from engine import demo
s=server(port=0);threading.Thread(target=s.serve_forever,daemon=True).start()
try:
    with sync_playwright() as p:
        opts={'headless':True,'args':['--no-sandbox']}
        if os.getenv('CHROMIUM_PATH'):opts['executable_path']=os.environ['CHROMIUM_PATH']
        browser=p.chromium.launch(**opts)
        page=browser.new_page(viewport={'width':1440,'height':920},accept_downloads=True)
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(f'http://127.0.0.1:{s.server_port}/')
        expect(page.locator("#metrics .metric").first).to_be_visible(timeout=90000)
        assert page.locator('#traceList li').count()>0 and page.locator('#tables table').count()>0
        assert page.locator('#chart .bar').count()>0
        with page.expect_download() as d:page.locator('#download').click()
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)/'output.json';d.value.save_as(target);assert json.loads(target.read_text())['metrics']
            with page.expect_download() as d2:page.locator('#downloadInput').click()
            input_path=Path(tmp)/'input.json';d2.value.save_as(input_path);assert json.loads(input_path.read_text())==demo()
            page.locator('details summary').click();page.locator('#input').fill('{}');page.locator('#run').click();expect(page.locator("#notice.error")).to_be_visible(timeout=90000)
            page.locator('#upload').set_input_files(str(input_path));expect(page.locator("#notice")).to_contain_text("Input loaded")
            page.locator('#run').click();expect(page.locator("#notice")).to_contain_text("Experiment finished",timeout=90000)
            page.locator('#reset').click();expect(page.locator("#notice")).to_contain_text("Demo configuration restored")
        page.locator('details summary').click()
        if os.getenv('SCREENSHOT_PATH'):page.screenshot(path=os.environ['SCREENSHOT_PATH'],full_page=True)
        page.set_viewport_size({'width':390,'height':844})
        assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth+1'), page.evaluate("Array.from(document.querySelectorAll('*')).filter(e=>e.getBoundingClientRect().right>window.innerWidth+1 && !e.closest('.table-scroll')).map(e=>[e.tagName,e.className,e.getBoundingClientRect().right]).slice(0,20)")
        assert not errors,errors
        browser.close()
    print('Chromium E2E: dashboard, invalid input, upload, exports, reset, mobile passed')
finally:s.shutdown();s.server_close()
