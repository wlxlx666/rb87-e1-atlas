"""Validate that the named QR assets scan and the dialog works on phone/desktop."""
import functools
import json
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from PIL import Image
import numpy as np
import zxingcpp
from playwright.sync_api import sync_playwright
from check_website import Handler

ROOT = Path(__file__).resolve().parent
URL = 'https://wlxlx666.github.io/rb87-e1-atlas/'
TITLE = 'Rb-87 能级与 E1 跃迁图'


def decoded(path):
    result = zxingcpp.read_barcode(np.asarray(Image.open(path).convert('RGB')))
    assert result and result.text == URL, f'Incorrect or unreadable QR: {path}'


def check():
    decoded(ROOT/'assets/rb87-website-qr.png')
    server = ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(ROOT)))
    thread = threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    base = f'http://127.0.0.1:{server.server_port}/'
    out=ROOT/'qa-artifacts';out.mkdir(exist_ok=True)
    errors=[]
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(headless=True,args=['--no-sandbox'])
            for width in [1440,390]:
                page=browser.new_page(viewport={'width':width,'height':900 if width>700 else 844})
                page.on('pageerror',lambda err:errors.append(str(err)))
                page.goto(base)
                assert page.locator('#rows tr').count()==32
                assert not page.locator('#qrDialog').is_visible()
                page.click('#showQr')
                assert page.locator('#qrDialog').is_visible()
                assert page.locator('#qrTitle').inner_text()==TITLE
                assert page.locator('#websiteQr').evaluate('el=>el.complete && el.naturalWidth===1100')
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                assert page.locator('#qrDialog').evaluate('el=>el.getBoundingClientRect().right<=innerWidth')
                page.screenshot(path=str(out/f'qr-dialog-{width}.png'))
                with page.expect_download() as dl:page.click('#downloadQrPng')
                decoded(dl.value.path())
                with page.expect_download() as dl:page.click('#downloadQrSvg')
                svg=Path(dl.value.path()).read_text()
                assert TITLE in svg and URL in svg
                page.press('#qrDialog','Escape')
                assert not page.locator('#qrDialog').is_visible()
                page.click('#showQr');page.click('#closeQr')
                assert not page.locator('#qrDialog').is_visible()
                # Original controls remain usable after closing the QR dialog.
                page.select_option('#metric','both')
                assert '|D| / ea₀' in page.locator('#tableHead').inner_text()
                page.close()
            # Render and decode the vector download, independent of the PNG.
            page=browser.new_page(viewport={'width':1100,'height':1121},device_scale_factor=1)
            page.goto(base)
            page.set_content(f'<style>body{{margin:0}}</style><img src="{base}assets/rb87-website-qr.svg" width="1100" height="1121">')
            page.locator('img').screenshot(path=str(out/'qr-vector-render.png'))
            decoded(out/'qr-vector-render.png')
            browser.close()
        assert not errors,errors
        report={'passed':True,'encoded_url':URL,'label':TITLE,'viewport_widths':[1440,390],
                'checks':['independent QR decoding of PNG and rendered SVG','desktop and mobile dialog',
                          'PNG/SVG downloads','close button and Escape','unchanged parameter controls',
                          'no page overflow or browser errors']}
        (out/'qr-validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
        print(json.dumps(report,ensure_ascii=False,indent=2))
    finally:
        server.shutdown();server.server_close();thread.join()


if __name__=='__main__':check()
