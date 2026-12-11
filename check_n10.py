"""Validate the extended scientific data, preserved edits and high-L UI paths."""
import csv
import functools
import hashlib
import io
import itertools
import json
import math
import subprocess
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
import xml.etree.ElementTree as ET
from playwright.sync_api import sync_playwright
from check_website import Handler

ROOT=Path(__file__).resolve().parent
BASELINE='f17193811b9e157835a7dbdaca183d7d66401167'


def validate_data():
    data=json.loads((ROOT/'src/data.json').read_text())
    base=json.loads(subprocess.check_output(['git','-C',str(ROOT),'show',BASELINE+':src/data.json']))
    levels=data['levels'];transitions=data['transitions'];by={a['id']:a for a in levels}
    assert len(levels)==len(by)==88 and len(transitions)==681
    for a in base['levels']:assert by[a['id']]==a
    by_pair={(t['lower'],t['upper']):t for t in transitions}
    for t in base['transitions']:assert by_pair[t['lower'],t['upper']]==t
    allowed={tuple(a['id'] for a in sorted((lo,hi),key=lambda a:a['E']))
             for lo,hi in itertools.combinations(levels,2)
             if abs(lo['l']-hi['l'])==1 and abs(lo['j2']-hi['j2'])<=2}
    assert set(by_pair)==allowed and len(by_pair)==len(transitions)
    assert max(a['n'] for a in levels)==10
    for n,count in [(9,17),(10,19)]:
        states=[a for a in levels if a['n']==n];assert len(states)==count
        assert {a['l'] for a in states}==set(range(n))
        for a in states:
            assert a['F']==list(range(abs(a['j2']-3)//2,(a['j2']+3)//2+1))
            assert a['source'] and a['energy_reference'] and a['energy_method']
    for t in transitions:
        assert 'einstein_A_s_1' not in t
        assert set(t)==set(base['transitions'][0])
        for field in ['lambda_nm','frequency_GHz','delta_cm','dipole_matrix_element_au','dipole_ratio_to_D2','gamma_over_2pi_Hz']:
            assert math.isfinite(t[field]) and t[field]>0
        delta=by[t['upper']]['E']-by[t['lower']]['E']
        assert math.isclose(t['lambda_nm'],1e7/delta,rel_tol=1e-12)
    # The new UI is built on the user's updated theme and gamma representation.
    template=(ROOT/'src/atlas_template.html').read_text()
    original=subprocess.check_output(['git','-C',str(ROOT),'show',BASELINE+':src/atlas_template.html']).decode()
    assert template.split('<style>')[1].split('</style>')[0]==original.split('<style>')[1].split('</style>')[0]
    assert 'n ≤ 10' in template and '88 个' in template and '681 条' in template
    print('Data passed: full E1 coverage, original 52/287 records and user theme preserved',flush=True)
    return data


def check():
    data=validate_data()
    server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(ROOT)))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    base=f'http://127.0.0.1:{server.server_port}/'
    errors=[];out=ROOT/'qa-artifacts';out.mkdir(exist_ok=True)
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(headless=True,args=['--no-sandbox'])
            for width in [1440,390]:
                context=browser.new_context(viewport={'width':width,'height':1000 if width>700 else 844},is_mobile=width==390,has_touch=width==390)
                page=context.new_page();page.set_default_timeout(5000)
                page.on('pageerror',lambda e:errors.append(str(e)))
                page.goto(base)
                assert page.locator('#metric').input_value()=='all'
                assert page.locator('#dipoleUnit').input_value()=='D2'
                assert page.locator('.hero').count()==1
                assert page.locator('#lev option').count()==89
                assert page.locator('#grp option').count()==10
                assert page.locator('#lev option[value="9L17/2"]').count()==1
                assert page.locator('#lev option[value="10M19/2"]').count()==1
                page.select_option('#grp','all')
                assert page.locator('#rows tr').count()==681
                for axis in ['E','n']:
                    page.select_option('#axis',axis)
                    # Every energy line and its text is inside the exported viewBox.
                    assert page.locator('#energyLevels').evaluate('''g=>{
                      const box=g.getBBox(),v=g.ownerSVGElement.viewBox.baseVal;
                      return box.x>=0 && box.y>=60 && box.x+box.width<=v.width && box.y+box.height<=750;
                    }''')
                # Find and restore a genuinely new high-L transition.
                page.select_option('#grp','L-M');page.select_option('#lev','10M19/2')
                assert page.locator('#rows tr').count()==2
                page.locator('#rows tr').first.click()
                name=page.locator('#detail strong').inner_text()
                assert '10M19/2' in name
                assert 'γ = 2π ×' in page.locator('#detail').inner_text()
                assert 'ARC 模型积分' in page.locator('#detail').inner_text()
                page.select_option('#labels','selected')
                with page.expect_download() as dl:page.click('#exportCsv')
                rows=list(csv.DictReader(io.StringIO(Path(dl.value.path()).read_text(encoding='utf-8-sig'))))
                assert len(rows)==2 and 'n10' in dl.value.suggested_filename
                expected=[t for t in data['transitions'] if t['group']=='L-M' and (t['lower']=='10M19/2' or t['upper']=='10M19/2')]
                assert [float(t['gamma_over_2pi_Hz']) for t in rows]==[t['gamma_over_2pi_Hz'] for t in expected]
                assert 'einstein_A_s_1' not in rows[0]
                with page.expect_download() as dl:page.click('#exportSvg')
                svg=ET.fromstring(Path(dl.value.path()).read_text())
                assert int(svg.attrib['width'])==1976 and 'n10' in dl.value.suggested_filename
                assert '10M19/2' in ET.tostring(svg,encoding='unicode')
                second=context.new_page();second.goto(page.url)
                assert second.locator('#detail strong').inner_text()==name
                assert second.locator('#lev').input_value()=='10M19/2'
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                page.locator('.scroll').first.evaluate('el=>el.scrollLeft=el.scrollWidth')
                page.locator('#plot').evaluate("el=>el.scrollIntoView({block:'start'})")
                page.screenshot(path=str(out/f'n10-high-L-{width}.png'))
                context.close()
            browser.close()
        assert not errors,errors
        report={'passed':True,'levels':88,'transitions':681,'preserved_n8_levels':52,'preserved_n8_transitions':287,
                'viewport_widths':[1440,390],'checks':['complete E1 pair enumeration','old records and user theme unchanged',
                'all 19 angular-momentum columns inside both axes','n9/n10 and L/M controls','new gamma values in CSV',
                'full-width SVG export','new high-L view restored from URL','no mobile overflow or browser errors']}
        (out/'n10-validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
        print(json.dumps(report,ensure_ascii=False,indent=2))
    finally:server.shutdown();server.server_close()

if __name__=='__main__':check()
