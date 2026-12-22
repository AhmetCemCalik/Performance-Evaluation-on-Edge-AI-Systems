"""Physical page geometry in inches, shared by tables and figures."""
import os
import matplotlib as mpl
mpl.use("Agg")
from matplotlib import pyplot as plt, font_manager
from matplotlib.patches import Rectangle
from matplotlib.text import Text

from . import ROOT

BLUE, ACCENT, INK, MUTED = "#004B87", "#007BC3", "#172B3A", "#526575"
GRID, LIGHT, WHITE = "#DFE6EC", "#F2F5F8", "#FFFFFF"
MODELS = {"0.5B":"#008C95","3B":"#2864AE","7B":"#D17A32"}
PHASES = ("#2864AE", "#008C95", "#A0AAB5")
QUALITY = dict(Hit="#C4E5D9",Pass="#C4E5D9", Review="#F6E3AA",Miss="#F0C8C4",
               Fail="#F0C8C4",Pending="#D7E5F6",Missing="#E8EDF2")
FONT = "Arial" if any(f.name=="Arial" for f in font_manager.fontManager.ttflist) else "DejaVu Sans"
os.environ.setdefault("SOURCE_DATE_EPOCH", "1797811200")
mpl.rcParams.update({"font.family":FONT,"text.color":INK,"axes.labelcolor":INK,"xtick.color":MUTED,
    "ytick.color":MUTED,"axes.edgecolor":GRID,"axes.spines.top":False,"axes.spines.right":False,
    "axes.spines.left":False,"axes.axisbelow":True,"axes.labelpad":4,"grid.color":GRID,
    "grid.linewidth":.65,"xtick.major.size":0,"ytick.major.size":0,
    "pdf.fonttype":42,"svg.fonttype":"path","svg.hashsalt":"edge-publication",
    "legend.frameon":False,"hatch.linewidth":.55,"savefig.dpi":600})
SCALE = 1.
EXPORTS = []


class Page:
    def __init__(self, name, title, subtitle, w, h, poster=False, kind="figures", root=ROOT):
        self.name, self.w, self.h, self.poster = name, w, h, poster
        self.root = root
        self.path = root/kind/("poster" if poster else "report")
        self.path.mkdir(exist_ok=True, parents=True)
        self.fig = plt.figure(figsize=(w*SCALE,h*SCALE), dpi=110)
        self.size = 10.6 if poster else 9.6
        self.text(.16,.23,title,16 if poster else 15,BLUE,True)
        self.text(.16,.50,subtitle,self.size-.5,MUTED)

    def text(self,x,y,label,size=None,color=INK,bold=False,align="left"):
        return self.fig.text(x/self.w,1-y/self.h,label,ha=align,va="center",
                             color=color,fontsize=(size or self.size)*SCALE,
                             weight="bold" if bold else "normal",linespacing=1.09)

    def box(self,x,y,w,h,color,edge="none",hatch=None):
        self.fig.add_artist(Rectangle((x/self.w,1-(y+h)/self.h),w/self.w,h/self.h,
                            transform=self.fig.transFigure,facecolor=color,edgecolor=edge,
                            linewidth=.55,hatch=hatch))

    def axis(self,x,y,w,h):
        a = self.fig.add_axes([x/self.w,1-(y+h)/self.h,w/self.w,h/self.h])
        a.tick_params(labelsize=(self.size-1)*SCALE,pad=4)
        a.grid(axis="y")
        return a

    def save(self, clear=False):
        # Inspect visible text extents before committing large raster exports.
        self.fig.canvas.draw()
        renderer = self.fig.canvas.get_renderer()
        rects = []
        for t in self.fig.findobj(Text):
            if not t.get_visible() or not t.get_text():
                continue
            b = t.get_window_extent(renderer)
            if not b.width:
                continue
            if b.x0 < 0 or b.y0 < 0 or b.x1>self.fig.bbox.width or b.y1>self.fig.bbox.height:
                raise ValueError((self.name, "text outside page", t.get_text()))
            for old, label in rects:
                if b.expanded(.97,.84).overlaps(old.expanded(.97,.84)):
                    raise ValueError((self.name, "overlap", t.get_text(),label))
            rects.append((b,t.get_text()))
        for transparent in ([False,True] if clear and self.poster else [False]):
            base = self.path/(self.name+("-transparent" if transparent else ""))
            for ext in ("pdf","svg","png"):
                self.fig.savefig(base.with_suffix("."+ext), transparent=transparent)
            EXPORTS.append(base.relative_to(self.root).as_posix())
        plt.close(self.fig)
        print(self.path.name,self.name,flush=True)
