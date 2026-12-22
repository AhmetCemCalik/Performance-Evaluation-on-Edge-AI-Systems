"""Run from the repository root. The private archive is optional."""
import argparse
from math import ceil

from PIL import Image, ImageDraw, ImageFont
from matplotlib.font_manager import findfont, FontProperties

from . import ROOT, style, figures, curves, tables


def overview():
    font=ImageFont.truetype(findfont(FontProperties(family=style.FONT,weight="bold")),22)
    title=ImageFont.truetype(font.path,32)
    pages=[sorted(file for file in style.EXPORTS if "/"+kind+"/" in file and "transparent" not in file)
           for kind in ("poster","report")]
    w,h=660,407
    sheet=Image.new("RGB",(3*w+24,sum(ceil(len(p)/3)*h+89 for p in pages)+18),style.LIGHT)
    draw=ImageDraw.Draw(sheet)
    y=0
    for label,files in zip(("Poster selections","Report figures and tables"),pages):
        draw.text((30,y+28),label,font=title,fill=style.BLUE)
        y+=89
        for i,path in enumerate(files):
            x=24+i%3*w
            top=y+(i//3)*h
            draw.rectangle((x,top,x+w-24,top+h-18),fill=style.WHITE)
            draw.text((x+16,top+10),path.split("/")[-1],font=font,fill=style.ACCENT)
            with Image.open(ROOT/(path+".png")) as img:
                img.thumbnail((w-40,h-75),Image.Resampling.LANCZOS)
                sheet.paste(img,(x+(w-24-img.width)//2,top+43+(h-71-img.height)//2))
        y+=ceil(len(files)/3)*h
    sheet.save(ROOT/"contact-sheet.png")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit",action="store_true",help="Rebuild public extracts from local raw files")
    parser.add_argument("--scale",type=float,default=1.,help="Scale print dimensions and type proportionally")
    args=parser.parse_args()
    if not .8<=args.scale<=1.4:
        parser.error("Choose a scale between 0.8 and 1.4")
    style.SCALE=args.scale
    if args.audit:
        from .source import audit
        audit()
    db=figures.datasets()
    for poster in (True,False):
        figures.breakdown(db,poster)
        for metric in ("02-processing","03-resources"):
            figures.strips(db,poster,metric)
        curves.scaling(poster)
        curves.routes(db,poster)
        figures.quality(db,poster)
        figures.prompt(db,poster)
        figures.trade(db,poster)
    figures.heatmap(db)
    curves.local()
    curves.timeline(db)
    tables.render(db)
    overview()


if __name__=="__main__":
    main()
