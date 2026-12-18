#include "scene.hpp"

namespace island {
namespace {
constexpr int ink=0x143939, gold=0xffce68, cream=0xfff6dc, sea=0x55dfd5, muted=0xb9d7c7;
struct Rect {
    float x,y,w,h;
    bool contains(float u,float v) const { return u>=x && u<x+w && v>=y && v<y+h; }
};
Rect rect(int id,float w,float h) {
    switch(id) {
        case Pause: return {w-134,26,48,48};
        case Help: return {w-76,26,48,48};
        case Save: return {w-361,h-75,112,46};
        case Load: return {w-240,h-75,116,46};
        default: return {w-115,h-75,87,46};
    }
}
Point marker(const View& v, int id) {
    auto p=v.project(beds.at(id)+Vec{0,.23f,0});
    return {p.x/v.ui(), p.y/v.ui()};
}

struct Paint {
    cairo_t* c;
    void color(int col,double alpha=1) {
        cairo_set_source_rgba(c,(col>>16)/255.,((col>>8)&255)/255.,(col&255)/255.,alpha);
    }
    void circle(float x,float y,float radius,int col,double alpha=1) {
        color(col,alpha);
        cairo_arc(c,x,y,radius,0,2*pi);
        cairo_fill(c);
    }
    void pill(Rect b,int col,float alpha=.96f,float r=17) {
        color(col,alpha);
        cairo_new_sub_path(c);
        cairo_arc(c,b.x+b.w-r,b.y+r,r,-pi/2,0);
        cairo_arc(c,b.x+b.w-r,b.y+b.h-r,r,0,pi/2);
        cairo_arc(c,b.x+r,b.y+b.h-r,r,pi/2,pi);
        cairo_arc(c,b.x+r,b.y+r,r,pi,pi*1.5);
        cairo_close_path(c);
        cairo_fill(c);
    }
    void label(float x,float y,const std::string& str,int size,int col,bool bold=true,
               bool center=false,bool serif=false) {
        cairo_select_font_face(c,serif?"Liberation Serif":"Noto Sans",CAIRO_FONT_SLANT_NORMAL,
                               bold?CAIRO_FONT_WEIGHT_BOLD:CAIRO_FONT_WEIGHT_NORMAL);
        cairo_set_font_size(c,size);
        cairo_text_extents_t ext;
        cairo_text_extents(c,str.c_str(),&ext);
        color(col);
        cairo_move_to(c,x-(center ? ext.width*.5+ext.x_bearing : 0),y);
        cairo_show_text(c,str.c_str());
    }
    void drop(float x,float y,int col) {
        color(col);
        cairo_move_to(c,x,y-13);
        cairo_curve_to(c,x+3,y-9,x+9,y-2,x+9,y+2);
        cairo_arc(c,x,y+2,9,0,pi);
        cairo_curve_to(c,x-9,y-2,x-3,y-9,x,y-13);
        cairo_fill(c);
        circle(x-3,y+3,2,cream);
    }
    void apple(float x,float y) {
        circle(x-3.5f,y+2,8,0xff7960);
        circle(x+3.5f,y+2,8,0xff7960);
        circle(x-5,y,2,cream);
        color(0xa6da77);
        cairo_move_to(c,x,y-6);
        cairo_curve_to(c,x,y-12,x+3,y-13,x+9,y-13);
        cairo_curve_to(c,x+6,y-8,x+4,y-6,x,y-6);
        cairo_fill(c);
    }
    void paint(const View& v,const World& world) {
        float s=v.ui(), w=v.width/s, h=v.height/s;
        cairo_scale(c,s,s);
        pill({28,24,356,78},ink,.94f,22);
        circle(69,63,26,0x245750);
        circle(69,58,12,gold);
        for(int i=0;i<3;i++) {
            float half=16.f-i*3;
            pill({69-half,64.f+i*5,2*half,3},i==1?cream:sea,1,1.5f);
        }
        label(108,60,"Insula izvoarelor",30,cream,true,false,true);
        label(109,83,"Umple " + std::to_string(world.config.goal) +
              (world.config.goal==1 ? " coș cu mere" : " coșuri cu mere"),15,muted,false);

        pill({w-426,26,282,48},ink);
        drop(w-400,50,sea);
        label(w-378,57,std::to_string(world.water)+" / "+std::to_string(world.config.capacity),19,cream);
        if(world.water<world.config.capacity)
            pill({w-379,64,3+58.f*world.pump/world.config.interval,3},sea,1,1.5f);
        pill({w-285,37,1,26},muted,.4f,.5f);
        apple(w-253,50);
        label(w-230,57,std::to_string(world.count(Harvested))+" / "+std::to_string(world.config.goal),19,cream);
        for(int id=Pause;id<=Help;id++) {
            Rect r=rect(id,w,h);
            bool on=v.hover==id || (id==Pause && v.paused) || (id==Help && v.help);
            pill(r,on?gold:ink,.95f,16);
            const int fg=on?ink:cream;
            float mid=r.x+r.w/2;
            if(id==Help) label(mid,r.y+32,"?",24,fg,true,true);
            if(id==Pause) {
                if(v.paused) {
                    color(fg);
                    cairo_move_to(c,mid-6,r.y+14);
                    cairo_line_to(c,mid+10,r.y+24);
                    cairo_line_to(c,mid-6,r.y+34);
                    cairo_fill(c);
                } else for(float x:{mid-7,mid+2}) pill({x,r.y+15,5,18},fg,1,2);
            }
            if(id>=Save && id<=Reset) {
                const char* text[]={"Salvează","Încarcă","Nou"};
                label(mid,r.y+29,text[id-Save],16,fg,true,true);
            }
        }
        if(!world.won() && !v.paused && !v.confirm && !v.help) for(int i=0;i<6;i++) {
            Plot p=world.plots[i];
            if(p.phase==Harvested && i!=v.hover) continue;
            Point pos=marker(v,i);
            float a=pos.x, b=pos.y;
            bool focus=v.hover==i;
            circle(a,b+3,focus?23:19,ink,.38);
            circle(a,b,focus?23:19,focus?gold:cream);
            circle(a,b,focus?20:16,p.phase==Empty ? (focus?gold:cream):ink);
            if(p.phase==Seed) drop(a,b,sea);
            else if(p.phase==Ripe) apple(a,b);
            else if(p.phase==Growing) {
                const int growth=world.config.growth;
                color(gold);
                cairo_set_line_width(c,4);
                cairo_arc(c,a,b,12,-pi/2,2*pi*p.ticks/growth-pi/2);
                cairo_stroke(c);
                label(a,b+5,std::to_string((growth-p.ticks+59)/60),14,cream,true,true);
            } else label(a,b+6,p.phase==Empty?"+":"✓",22,p.phase==Empty?ink:cream,true,true);
        }

        std::string hint="Apasă pe + ca să plantezi, apoi pe picătură ca să uzi.";
        if(world.count(Ripe)) hint="Apasă pe un măr copt ca să umpli coșul.";
        else if(world.count(Seed)) hint="Apasă pe picătură ca să uzi puietul.";
        else if(world.count(Growing)) hint="Pomul crește. Poți planta între timp.";
        if(v.hover>=0 && v.hover<6) {
            const char* verb[]={"Plantează un pom","Udă puietul","Pomul crește","Culege merele","Recoltă strânsă"};
            hint="Parcela "+std::to_string(v.hover+1)+"   ·   "+verb[world.plots[v.hover].phase];
        }
        if(world.water<world.config.cost && world.count(Seed))
            hint="Moara adaugă apă în "+std::to_string((world.config.interval-world.pump+59)/60)+" s.";
        else if(v.timeout>0) hint=v.notice;
        pill({28,h-86,529,63},ink,.94f,18);
        label(50,h-58,hint,16,cream);
        label(50,h-36,"Click dreapta și trage pentru rotire    ·    Rotița pentru zoom",14,muted,false);
        if(v.help || v.confirm || v.paused || world.won()) {
            float mid=w/2, cy=h/2;
            bool info=v.help && !v.confirm;
            float height=info?300:166;
            pill({mid-274,cy-height/2,548,height},ink,.966f,27);
            std::string title=v.confirm?"Începi o livadă nouă?":info?"Cum se joacă":
                              v.paused?"Pauză":"Ai cules toate merele!";
            label(mid,cy-height/2+57,title,33,gold,true,true,true);
            if(info) {
                label(mid,cy-43,"Alege o parcelă cu mouse-ul sau cu tastele 1–6.",17,cream,true,true);
                label(mid,cy-9,"Creștere   "+std::to_string(world.config.growth/60)+
                    " s     ·     Cost udare   "+std::to_string(world.config.cost),16,cream,false,true);
                label(mid,cy+21,"Moara reface rezerva de apă la "+std::to_string(world.config.interval/60)+
                    " s.",16,cream,false,true);
                label(mid,cy+55,"Spațiu   Pauză      F5   Salvează      F9   Încarcă",16,muted,true,true);
                label(mid,cy+86,"A / D   Rotește      R   Cameră inițială      N   Joc nou",15,muted,false,true);
                label(mid,cy+123,"CHL "+std::to_string(world.config.version)+"     ·     Esc   Înapoi     ·     Ctrl+Q   Ieșire",15,gold,true,true);
            } else {
                label(mid,cy+16,v.confirm?"Progresul nesalvat va fi pierdut.":v.paused?
                    "Timpul este oprit.":"Livada ta a umplut toate coșurile.",17,cream,false,true);
                label(mid,cy+53,v.confirm?"Enter sau Nou pentru confirmare    ·    Esc anulează":
                    v.paused?"Apasă Spațiu pentru a continua.":"Alege Nou pentru încă o rundă.",16,muted,true,true);
            }
        }
    }
};
}

int hit(const View& v,float u,float t) {
    float scale=v.ui(), w=v.width/scale,h=v.height/scale;
    u/=scale; t/=scale;
    for(int id=Pause;id<=Help;id++) if(rect(id,w,h).contains(u,t)) return id;
    if(v.confirm || v.paused || v.help) return None;
    for(int id=0;id<6;id++) {
        Point p=marker(v,id);
        if(std::hypot(u-p.x,t-p.y)<26) return id;
    }
    // Invert the orthographic projection on the surface of each raised bed.
    float dx=(u*scale-.5f*v.width)/v.scale(), dz=((t*scale-.548f*v.height)/v.scale()+.759934f*(ground+.13f))/.65f;
    float x=dx*std::cos(v.angle)-dz*std::sin(v.angle), z=dx*std::sin(v.angle)+dz*std::cos(v.angle);
    for(int i=0;i<6;i++)
        if(std::abs(x-beds[i].x)<.86f && std::abs(z-beds[i].z)<.79f) return i;
    return None;
}

void hud(cairo_t* c,const View& v,const World& w) { Paint{c}.paint(v,w); }
}
