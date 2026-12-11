"""Generate a deterministic QR card with the website's name, URL and quiet zone.

Only asset regeneration needs qrcode and Pillow. Normal website builds use the
committed PNG/SVG assets and do not require these dependencies.
"""
from html import escape
from pathlib import Path
import qrcode
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
URL = 'https://wlxlx666.github.io/rb87-e1-atlas/'
TITLE = 'Rb-87 能级与 E1 跃迁图'
FONT = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'


def generate():
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_Q, box_size=16, border=4)
    qr.add_data(URL); qr.make(fit=True)
    matrix = qr.get_matrix()
    module = 16
    size = len(matrix) * module
    width = 1100
    top = 250
    footer = top + size + 55
    height = footer + 160
    left = (width-size)//2
    out = ROOT/'src/assets'
    out.mkdir(exist_ok=True)
    image = Image.new('RGB', (width,height), 'white')
    draw = ImageDraw.Draw(image)
    def text(y, value, size, fill='#183047'):
        draw.text((width//2,y),value,font=ImageFont.truetype(FONT,size),anchor='mm',fill=fill)
    text(94,TITLE,58)
    text(178,'扫码打开网站 · 无需登录',32,'#52677c')
    for y,row in enumerate(matrix):
        for x,on in enumerate(row):
            if on:
                draw.rectangle((left+x*module,top+y*module,left+(x+1)*module-1,top+(y+1)*module-1),fill='black')
    text(footer,'n ≤ 10 · 能级、跃迁偶极矩与自发辐射速率',30)
    text(footer+68,URL,24,'#52677c')
    image.save(out/'rb87-website-qr.png')
    path=''.join(f'M{left+x*module} {top+y*module}h{module}v{module}h-{module}z'
                 for y,row in enumerate(matrix) for x,on in enumerate(row) if on)
    svg=f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">
<title id="title">{escape(TITLE)} · 网站二维码</title>
<desc id="desc">扫码访问 {escape(URL)}</desc>
<rect width="{width}" height="{height}" fill="white"/>
<g font-family="Noto Sans CJK SC, system-ui, sans-serif" text-anchor="middle" dominant-baseline="middle">
<text x="550" y="94" font-size="58" fill="#183047">{escape(TITLE)}</text>
<text x="550" y="178" font-size="32" fill="#52677c">扫码打开网站 · 无需登录</text>
<text x="550" y="{footer}" font-size="30" fill="#183047">n ≤ 10 · 能级、跃迁偶极矩与自发辐射速率</text>
<text x="550" y="{footer+68}" font-size="24" fill="#52677c">{escape(URL)}</text>
</g><path d="{path}" fill="black" shape-rendering="crispEdges"/>
</svg>'''
    (out/'rb87-website-qr.svg').write_text(svg,encoding='utf-8')
    print(f'Generated named QR card: {width}×{height}, {len(matrix)} modules with 4-module quiet zone')


if __name__=='__main__':
    generate()
