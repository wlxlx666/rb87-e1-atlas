"""Check desktop/mobile controls and restoring a URL in a separate browser."""
import csv
import functools
import io
import json
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parent


class Handler(SimpleHTTPRequestHandler):
    def log_message(self,*args):
        pass


def check():
    server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(ROOT)))
    worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
    base=f'http://127.0.0.1:{server.server_port}/'
    out=ROOT/'qa-artifacts';out.mkdir(exist_ok=True)
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(headless=True,args=['--no-sandbox'])
            errors=[]
            context=browser.new_context(viewport={'width':1440,'height':1000})
            context.on('page',lambda page:page.on('pageerror',lambda err:errors.append(str(err))))
            page=context.new_page()
            response=page.goto(base);assert response.status==200
            assert page.locator('#rows tr').count()==32
            page.select_option('#grp','all')
            assert page.locator('#rows tr').count()==287
            page.fill('#min','779');page.fill('#max','781')
            assert page.locator('#rows tr').count()==1
            page.locator('#rows tr').click()
            assert '5P3/2 → 5S1/2' in page.locator('#detail').inner_text()
            for axis in ['E','n']:
                page.select_option('#axis',axis)
                for unit in ['au','D2']:
                    page.select_option('#dipoleUnit',unit)
                    for metric in ['wavelength','dipole','rate','both','all','none']:
                        page.select_option('#metric',metric)
                        text=page.locator('#transitionLabels').text_content()
                        assert ('|D| =' in text)==(metric in ['dipole','both','all'])
                        assert ('γ =' in text)==(metric in ['rate','both','all'])
                        if metric in ['dipole','both','all']:
                            assert ('1 D₂' if unit=='D2' else '5.9783 ea₀') in text
            page.select_option('#metric','both');page.select_option('#axis','E')
            page.select_option('#labels','selected');page.select_option('#dipoleUnit','D2')
            # Reject clipboard access to exercise the portable copy fallback.
            page.evaluate("Object.defineProperty(navigator,'clipboard',{value:{writeText:()=>Promise.reject(new Error('denied'))},configurable:true})")
            page.click('#copyView')
            assert page.locator('#sharePanel').is_visible()
            url=page.locator('#shareLink').input_value()
            assert 'transition=' in url and 'metric=both' in url
            assert '请复制' in page.locator('#shareStatus').inner_text()
            # New device/browser context: no stored state, cookies, or sessions.
            mobile=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,device_scale_factor=1)
            mobile.on('page',lambda page:page.on('pageerror',lambda err:errors.append(str(err))))
            phone=mobile.new_page();phone.goto(url)
            for key,value in {'grp':'all','min':'779','max':'781','axis':'E','metric':'both','labels':'selected','dipoleUnit':'D2'}.items():
                assert phone.locator('#'+key).input_value()==value,(key,value)
            assert '5P3/2 → 5S1/2' in phone.locator('#detail').inner_text()
            assert '1 D₂' in phone.locator('#transitionLabels').text_content()
            assert phone.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'Page overflows phone screen'
            graph=phone.locator('.scroll').first
            assert graph.evaluate('el=>el.scrollWidth>el.clientWidth')
            assert phone.locator('.table-scroll').evaluate('el=>el.scrollWidth>el.clientWidth')
            phone.screenshot(path=str(out/'mobile.png'),full_page=True)
            with phone.expect_download() as dl:phone.click('#exportCsv')
            rows=list(csv.DictReader(io.StringIO(Path(dl.value.path()).read_text(encoding='utf-8-sig'))))
            assert len(rows)==1 and rows[0]['upper']=='5P3/2'
            assert 'gamma_over_2pi_Hz' in rows[0] and 'einstein_A_s_1' not in rows[0]
            with page.expect_download() as dl:page.click('#exportSvg')
            assert '2π × 6.0659e+6 Hz' in Path(dl.value.path()).read_text(encoding='utf-8')
            page.evaluate('window.scrollTo(0,0)');page.screenshot(path=str(out/'desktop.png'),full_page=True)
            # Malformed link fields cannot introduce invalid options or numbers.
            phone.goto(base+'?grp=bad&metric=invalid&min=NaN&max=-1&transition=missing')
            assert phone.locator('#grp').input_value()=='S-P'
            assert phone.locator('#metric').input_value()=='all'
            assert phone.locator('#dipoleUnit').input_value()=='D2'
            assert phone.locator('#min').input_value()==''
            assert phone.locator('#max').input_value()==''
            assert phone.locator('#rows tr').count()==32
            phone.select_option('#grp','all');phone.fill('#min','900');phone.fill('#max','800')
            assert phone.locator('#rows tr').count()==0
            phone.click('#clear');assert phone.locator('#rows tr').count()==287
            assert not errors,errors
            browser.close()
            result={'passed':True,'parameter_combinations':24,'viewport_widths':[1440,390],
                    'checks':['all display modes and both axes','D2 units and rate values',
                              'clipboard fallback','view restored in independent mobile browser context',
                              'URL validation','mobile layout and panel scrolling',
                              'CSV and SVG downloads','filter and clear','no browser errors']}
            (out/'validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
            print(json.dumps(result,ensure_ascii=False,indent=2))
    finally:
        server.shutdown();server.server_close();worker.join()


if __name__=='__main__':check()
