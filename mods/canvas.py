"""Interactive planning layer, computed locally from dry-cell and slope constraints."""
import math
from PySide6 import QtCore as C, QtGui as G, QtWidgets as W
from .model import piece

Qt = C.Qt
P = C.QPointF
R = C.QRectF
Color = G.QColor
LABELS = {"temple":"Templu", "home":"Satul tău", "village":"Sat liber", "forest":"Pădure", "field":"Ogor"}
COLORS = {"temple":"#ffcb71", "home":"#f38357","village":"#ffdfb1","forest":"#4e9371","field":"#efbd59"}


def marker(p, kind, x, y, size=1, selected=False):
    """Original vector symbols, shared between canvas markers and tools."""
    p.save()
    p.translate(x,y)
    p.scale(size,size)
    p.setRenderHint(G.QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    def circle(a,b,r,color):
        p.setBrush(Color(color))
        p.drawEllipse(P(a,b),r,r)
    def poly(points,color):
        p.setBrush(Color(color))
        p.drawPolygon(G.QPolygonF([P(*q) for q in points]))
    ink="#112f32"
    cream="#fff1d2"
    circle(0,2,16,"#58313b2c")
    if selected:
        circle(0,0,20,"#fff9e9")
        circle(0,0,18,"#f59052")
    circle(0,0,15,ink)
    if kind=="forest":
        for a,b,col in [(-5,3,"#76bd7d"),(5,2,"#b5d17b"),(0,-2,"#c8dc86")]:
            p.fillRect(R(a-1,b,2,5),Color(cream))
            poly([(a-5,b+3),(a,b-8),(a+5,b+3)],col)
    elif kind=="field":
        for i in range(-1,2):
            a=5*i
            poly([(a-4,6),(a,6),(a+4,-6),(a,-6)],COLORS[kind])
    elif kind=="temple":
        p.fillRect(R(-8,6,16,2),Color(cream))
        for a in (-6,-1,4):
            p.fillRect(R(a,-2,2,7),Color(cream))
        poly([(-10,-3),(0,-10),(10,-3)],COLORS[kind])
    else:
        p.fillRect(R(-7,-2,14,9),Color(cream))
        p.fillRect(R(-2,1,4,6),Color(ink))
        poly([(-11,-1),(0,-10),(11,-1)],COLORS[kind])
    p.restore()


def icon(kind):
    pm=G.QPixmap(64,64)
    pm.fill(Qt.transparent)
    paint=G.QPainter(pm)
    marker(paint,kind,32,31,1.9)
    paint.end()
    return G.QIcon(pm)


class Canvas(W.QWidget):
    select = C.Signal(int)
    put = C.Signal(str,int,int)
    moved = C.Signal(int,int,int)
    hint = C.Signal(str)
    hover = C.Signal(str)
    zoomed = C.Signal(int)

    def __init__(self):
        super().__init__()
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMinimumSize(360,340)
        self.project=self.grid=self.bitmap=None
        self.tool=""
        self.focus=-1
        self.cursor_pos=self.drag=self.pan_start=None
        self.factor=1.
        self.offset=P()
        self.setAccessibleName("Hartă interactivă")

    def change(self, project, grid):
        if grid is not self.grid:
            self.bitmap=None
            self.reset()
        self.project,self.grid=project,grid
        self.drag=self.pan_start=self.cursor_pos=None
        self.update()

    def reset(self):
        self.offset=P()
        self.factor=1.
        self.zoomed.emit(100)
        self.update()

    def zoom(self, multiplier, anchor=None):
        anchor=anchor or P(self.width()/2,self.height()/2)
        center=P(self.width()/2,self.height()/2)
        current=self.factor
        self.factor=max(1.,min(6.,self.factor*multiplier))
        self.offset=(anchor-center)-(anchor-center-self.offset)*(self.factor/current)
        if self.factor==1:
            self.offset=P()
        self.zoomed.emit(round(self.factor*100))
        self.update()

    def wheelEvent(self,event):
        self.zoom(1.25 if event.angleDelta().y()>0 else .8,event.position())
        event.accept()

    def transform(self):
        x,z,right,bottom=self.grid.bounds
        s=min((self.width()-24)/(right-x),(self.height()-24)/(bottom-z))*self.factor
        return s, P((self.width()-(x+right)*s)/2,(self.height()-(z+bottom)*s)/2)+self.offset

    def screen(self,x,z):
        scale,origin=self.transform()
        return origin+P(x,z)*scale

    def world(self,pos):
        scale,origin=self.transform()
        pt=(pos-origin)/scale
        return 10*round(pt.x()/10),10*round(pt.y()/10)

    def nearest(self,pos):
        matches=[]
        for i,item in enumerate(self.project.items):
            d=(self.screen(item.x,item.z)-pos)
            matches.append((math.hypot(d.x(),d.y()),i))
        dist,idx=min(matches,default=(100,-1))
        return idx if dist<17 else -1

    def mousePressEvent(self,event):
        if not self.grid:
            return
        pos=event.position()
        if event.button() in (Qt.RightButton,Qt.MiddleButton):
            self.pan_start=pos
            self.setCursor(Qt.ClosedHandCursor)
        elif event.button()==Qt.LeftButton:
            if self.tool:
                self.put.emit(self.tool,*self.world(pos))
            else:
                i=self.nearest(pos)
                self.select.emit(i)
                if i>=0:
                    item=self.project.items[i]
                    self.drag=(i,pos,self.screen(item.x,item.z))
        self.update()

    def mouseMoveEvent(self,event):
        if not self.grid:
            return
        pos=event.position()
        if self.pan_start is not None:
            self.offset+=pos-self.pan_start
            self.pan_start=pos
        else:
            self.setCursor(Qt.CrossCursor if self.tool else
                           Qt.OpenHandCursor if self.nearest(pos)>=0 else Qt.ArrowCursor)
        self.cursor_pos=pos
        x,z=self.world(pos)
        self.hover.emit(f"X  {x}     Z  {z}")
        self.update()

    def mouseReleaseEvent(self,event):
        if event.button()==Qt.LeftButton and self.drag:
            idx,first,origin=self.drag
            self.drag=None
            if (event.position()-first).manhattanLength()>3:
                self.moved.emit(idx,*self.world(origin+event.position()-first))
        if event.button() in (Qt.RightButton,Qt.MiddleButton):
            self.pan_start=None
        self.unsetCursor()
        self.update()

    def leaveEvent(self,event):
        self.cursor_pos=None
        self.hover.emit("")
        self.update()

    def layer(self):
        if self.bitmap:
            return self.bitmap
        x,z,right,bottom=self.grid.bounds
        image=G.QImage(int((right-x)/10),int((bottom-z)/10),G.QImage.Format_ARGB32)
        image.fill(Qt.transparent)
        palette=["#f5da99","#d4d490","#adc37a","#94b273","#729769","#588673","#466e66"]
        for (u,v),alt in self.grid.cells.items():
            pos=int((u-x)/10),int((v-z)/10)
            shade=sum(alt>level for level in (6,13,28,58,98,142))
            image.setPixelColor(*pos,Color(palette[shade]))
        self.bitmap=image
        return image

    def paintEvent(self,event):
        painter=G.QPainter(self)
        try:
            self.paint(painter)
        finally:
            painter.end()

    def paint(self,p):
        grad=G.QLinearGradient(0,0,0,self.height())
        grad.setColorAt(0,Color("#174653"))
        grad.setColorAt(1,Color("#247478"))
        p.fillRect(self.rect(),grad)
        if not self.grid:
            p.setPen(Color("#e8f4e3"))
            p.drawText(self.rect(),Qt.AlignCenter,"Alege directorul Data/Landscape")
            return
        p.setRenderHint(G.QPainter.SmoothPixmapTransform)
        p.setRenderHint(G.QPainter.Antialiasing)
        factor,_=self.transform()
        x,z,right,bottom=self.grid.bounds
        p.drawImage(R(self.screen(x,z),self.screen(right,bottom)),self.layer())
        spacing=100 if factor>=.55 else 200
        p.setPen(G.QPen(Color("#22f6ffec"),1,Qt.DotLine))
        start=self.world(P())
        finish=self.world(P(self.width(),self.height()))
        for i in range(start[0]//spacing,finish[0]//spacing+1):
            u=self.screen(i*spacing,0).x()
            p.drawLine(P(u,0),P(u,self.height()))
        for i in range(start[1]//spacing,finish[1]//spacing+1):
            v=self.screen(0,i*spacing).y()
            p.drawLine(P(0,v),P(self.width(),v))
        for idx,obj in enumerate(self.project.items):
            pos=self.screen(obj.x,obj.z)
            if self.focus==idx or self.tool or self.drag:
                p.setPen(G.QPen(Color("#cefffaee") if idx==self.focus else Color("#77405850"),1.3,Qt.DashLine))
                p.setBrush(Color("#30fff4ba"))
                p.drawEllipse(pos,factor*obj.radius,factor*obj.radius)
            marker(p,obj.kind,pos.x(),pos.y(),.97,self.focus==idx)
        if self.cursor_pos is not None and (self.tool or self.drag) and self.pan_start is None:
            if self.drag:
                idx,first,old=self.drag
                skip=self.project.items[idx]
                tool=skip.kind
                pos=old+self.cursor_pos-first
            else:
                skip=None
                tool=self.tool
                pos=self.cursor_pos
            obj=piece(tool,*self.world(pos))
            ok=not self.project.placement(obj,self.grid,skip)
            center=self.screen(obj.x,obj.z)
            p.setPen(G.QPen(Color("#f6ffe0" if ok else "#ffd0bb"),2))
            p.setBrush(Color("#9947ad71" if ok else "#c5e45443"))
            radius=max(13.,obj.radius*factor)
            p.drawEllipse(center,radius,radius)
            p.setPen(Color("white"))
            p.drawText(R(center.x()-10,center.y()-11,20,22),Qt.AlignCenter,"+" if ok else "×")
        p.setPen(Color("#d8ecde"))
        p.drawText(R(15,9,180,22),Qt.AlignLeft|Qt.AlignVCenter,"N  ↑")
        length=100*factor
        p.drawLine(P(20,self.height()-22),P(20+length,self.height()-22))
        p.drawText(P(22+length,self.height()-17)," 100")
