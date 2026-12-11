"""Exercise real mouse/touch hits beside lines and in crowded diagram regions."""
import functools
import json
import math
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright
from check_website import Handler

ROOT=Path(__file__).resolve().parent

def geometry(page):
    return page.locator('#transitionLinks line').evaluate_all('''lines=>lines.map(line=>{
      const m=line.getScreenCTM(), p=(x,y)=>({x:m.a*x+m.c*y+m.e,y:m.b*x+m.d*y+m.f});
      return {a:p(line.x1.baseVal.value,line.y1.baseVal.value),b:p(line.x2.baseVal.value,line.y2.baseVal.value),
              name:line.querySelector('title').textContent.split('\\n')[0]};
    })''')

def point(line,offset):
    a,b=line['a'],line['b'];dx=b['x']-a['x'];dy=b['y']-a['y'];length=math.hypot(dx,dy)
    return (a['x']+.3*dx-dy/length*offset,a['y']+.3*dy+dx/length*offset)

def distance(line,x,y):
    a,b=line['a'],line['b'];dx=b['x']-a['x'];dy=b['y']-a['y'];length=dx*dx+dy*dy
    u=max(0,min(1,((x-a['x'])*dx+(y-a['y'])*dy)/length)) if length else 0
    return math.hypot(x-a['x']-u*dx,y-a['y']-u*dy)

def prepare(page,base,query=''):
    page.goto(base+query)
    page.locator('#plot').evaluate("el=>el.scrollIntoView({block:'start',inline:'start'})")
    page.locator('.scroll').first.evaluate('el=>el.scrollLeft=0')

def check():
    server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(ROOT)))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    base=f'http://127.0.0.1:{server.server_port}/'
    errors=[];checks=[]
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(headless=True,args=['--no-sandbox'])
            for width in [1440,1920]:
                page=browser.new_page(viewport={'width':width,'height':1000})
                page.on('pageerror',lambda e:errors.append(str(e)))
                page.set_default_timeout(4000)
                for axis in ['E','n']:
                    print(f'Checking {width}px, axis={axis}',flush=True)
                    query=f'?grp=all&min=779&max=781&axis={axis}'
                    prepare(page,base,query)
                    line=geometry(page)[0];x,y=point(line,6)
                    # This position is six CSS pixels off the stroke, including
                    # after SVG scaling. It missed the original 1.2px-wide line.
                    page.mouse.move(x,y)
                    assert page.locator('#plot').evaluate('el=>el.style.cursor')=='pointer'
                    page.mouse.click(x,y)
                    assert page.locator('#detail strong').inner_text()==line['name']
                    # Outside the tolerance, a blank click must not select.
                    prepare(page,base,query);x,y=point(geometry(page)[0],12)
                    page.mouse.click(x,y)
                    assert page.locator('#detail strong').count()==0
                checks.append(f'{width}px desktop: both axes, 6px near miss, blank outside tolerance')
                # At a crowded point the closest segment must win even if a
                # later-drawn segment is also inside the hit radius.
                prepare(page,base,'?grp=all')
                lines=geometry(page);candidate=None
                for line in lines:
                    for offset in [0,2,-2,5]:
                        x,y=point(line,offset)
                        if not (0<x<width and 0<y<950):continue
                        if page.evaluate("([x,y])=>!!document.elementFromPoint(x,y)?.closest('#energyLevels')",[x,y]):continue
                        ranked=sorted((distance(other,x,y),i) for i,other in enumerate(lines))
                        inside=[i for i,other in enumerate(lines) if distance(other,x,y)<8]
                        if len(inside)>1 and ranked[0][0]<7 and ranked[1][0]-ranked[0][0]>.2 and inside[-1]!=ranked[0][1]:
                            candidate=(x,y,lines[ranked[0][1]]['name']);break
                    if candidate:break
                assert candidate,'No crowded test point found'
                x,y,name=candidate;page.mouse.click(x,y)
                assert page.locator('#detail strong').inner_text()==name
                checks.append(f'{width}px desktop: nearest line wins in crowded region')
                # Existing level filtering must still take precedence.
                prepare(page,base,'?grp=all&min=779&max=781')
                page.locator('#energyLevels text').filter(has_text='5S1/2').first.click()
                assert page.locator('#lev').input_value()=='5S1/2'
                assert page.locator('#detail strong').count()==0
                # Changing filters must invalidate the old clickable segments.
                prepare(page,base,'?grp=all&min=779&max=781')
                x,y=point(geometry(page)[0],6)
                page.fill('#min','999999999999')
                page.mouse.click(x,y)
                assert page.locator('#detail strong').count()==0
                page.close()
            phone=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
            page=phone.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
            prepare(page,base,'?grp=all&min=779&max=781')
            line=geometry(page)[0];x,y=point(line,14)
            page.touchscreen.tap(x,y)
            assert page.locator('#detail strong').inner_text()==line['name']
            checks.append('390px touch: tap 14px beside line selects transition')
            # Scroll horizontally to another series; screen-space selection
            # must account for the shifted SVG origin.
            prepare(page,base,'?grp=all&lev=4D3/2')
            page.locator('.scroll').first.evaluate('el=>el.scrollLeft=250')
            lines=geometry(page)
            line=next(line for line in lines if 40<point(line,10)[0]<350 and 30<point(line,10)[1]<800)
            x,y=point(line,10)
            ranked=sorted((distance(other,x,y),i) for i,other in enumerate(lines))
            page.touchscreen.tap(x,y)
            assert page.locator('#detail strong').inner_text()==lines[ranked[0][1]]['name']
            checks.append('390px touch: nearest transition after horizontal scroll')
            assert not errors,errors
            browser.close()
        report={'passed':True,'checks':checks,'browser_errors':errors}
        (ROOT/'qa-artifacts/line-selection-validation.json').write_text(json.dumps(report,indent=2))
        print(json.dumps(report,indent=2))
    finally:
        server.shutdown();server.server_close()

if __name__=='__main__':check()
