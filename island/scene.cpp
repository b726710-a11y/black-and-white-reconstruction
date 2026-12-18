#include "scene.hpp"
#include <random>

namespace island {
namespace {
constexpr Vec x{1,0,0}, y{0,1,0}, z{0,0,1};
constexpr int wood=0x875238, bark=0x653f33, linen=0xffefc6, brass=0xffbe53;
constexpr float tau=2*pi;
Vec radial(float t) { return x*std::cos(t)+z*std::sin(t); }
Vec rgb(int color) {
    return Vec{float(color>>16),float(color>>8 & 255),float(color & 255)}*(1/255.f);
}
struct Model {
    Mesh& mesh;
    const View& view;
    std::mt19937 rng{743};
    float random() { return (rng() & 65535)/65536.f; }

    void face(Vec a, Vec b, Vec c, Vec color) {
        mesh.push_back({a,color});
        mesh.push_back({b,color});
        mesh.push_back({c,color});
    }
    void tri(Vec a, Vec b, Vec c, int color, float gain=1) {
        Vec n=(b-a).cross(c-a).unit();
        // Keep sunlit planes warm, shadowed ones slightly blue.
        float d=n.dot({-.47f,.84f,.27f});
        float light=.79f+.28f*d+.07f*std::abs(n.y);
        face(a,b,c,rgb(color)*(gain*light)+Vec{.016f,.035f,.062f}*(1-d));
    }
    void quad(Vec a, Vec b, Vec c, Vec d, int color) {
        tri(a,b,c,color);
        tri(a,c,d,color);
    }

    // Extrude a polygon along an arbitrary segment, including tilted beams.
    void rod(Vec a, Vec b, float r, float end, int color, int sides=7, float spin=0) {
        Vec axis=(b-a).unit();
        Vec u=axis.cross(std::abs(axis.y)>.9f ? z : y).unit();
        Vec v=axis.cross(u);
        auto off=[&](float t){ return u*std::cos(t)+v*std::sin(t); };
        Vec prev=off(spin);
        for(int i=1;i<=sides;++i) {
            Vec p=off(spin+tau*i/sides);
            tri(a+prev*r,a+p*r,b+p*end,color);
            if(end>0) {
                tri(a+prev*r,b+p*end,b+prev*end,color);
                tri(b,b+prev*end,b+p*end,color);
            }
            prev=p;
        }
    }
    void box(Vec p,float w,float h,float d,int color) {
        Vec a=x*(w*.5f), b=z*(d*.5f), top=y*h;
        std::array<Vec,4> ring={p-a+b,p+a+b,p+a-b,p-a-b};
        for(int i=0;i<4;i++) {
            Vec l=ring[i], r=ring[(i+1)%4];
            quad(l,r,r+top,l+top,color);
        }
        quad(ring[0]+top,ring[1]+top,ring[2]+top,ring[3]+top,color);
    }
    void disc(Vec p,float w,float d,int color,int sides=14) {
        auto oval=[&](float t){return p+x*(w*std::cos(t))+z*(d*std::sin(t));};
        for(int i=0;i<sides;i++) face(p,oval(tau*i/sides),oval(tau*(i+1)/sides),rgb(color));
    }
    void stone(Vec p,Vec radii,int color,int sides=7) {
        auto vertex=[&](float t,float h){
            return p+(x*(radii.x*std::cos(t))+z*(radii.z*std::sin(t)))*.91f+y*(radii.y*h);
        };
        Vec top=p+y*radii.y, bottom=p-y*radii.y;
        for(int i=0;i<sides;i++) {
            float t=tau*i/sides, step=tau/sides;
            Vec a=vertex(t,-.38f), b=vertex(t+step,-.38f);
            Vec c=vertex(t+step*.5f,.39f), d=vertex(t-step*.5f,.39f);
            tri(a,c,b,color);
            tri(a,d,c,color);
            tri(d,top,c,color);
            tri(a,b,bottom,color);
        }
    }

    void sea(float time) {
        // A single continuous wave field. Camera rotation also changes the visible reef.
        auto vertex=[&](int i,int j) {
            float u=i*.68f+.15f*std::sin(17.f*i+3*j), v=j*.68f+.14f*std::cos(5.f*i+11*j);
            float h=.044f*std::sin(1.7f*u+.9f*v+1.6f*time)+.032f*std::cos(3*v-time+u);
            return Vec{u,h,v};
        };
        for(int i=-34;i<34;i++) for(int j=-34;j<34;j++) {
            Vec a=vertex(i,j),b=vertex(i+1,j),c=vertex(i+1,j+1),d=vertex(i,j+1);
            float radius=std::sqrt(a.x*a.x+1.40f*a.z*a.z);
            float depth=std::clamp((radius-7.f)/6.7f,0.f,1.f);
            Vec col=rgb(0x51d4c3)*(1-depth)+rgb(0x126589)*depth;
            face(a,b,c,col*(.986f+.06f*random()+a.y*.80f));
            face(a,c,d,col*(.977f+.05f*random()+c.y*.85f));
            if(radius>6.8f && random()>.925f) {
                float t=std::sin(i*9+j*53+time*1.35f);
                if(t>0) {
                    Vec q=a+y*.043f;
                    face(q-x*.16f*t,q+x*.23f*t,q+z*.037f,col*.42f+rgb(0xbcfff2)*.58f);
                }
            }
        }
        for(int i=0;i<128;i++) {
            float t=tau*i/128;
            float r=7.65f+.23f*std::cos(time*1.8f+4*t)+.18f*std::sin(t*12);
            Vec a={r*std::cos(t),.086f,r*.825f*std::sin(t)};
            if(std::sin(35*t+time)>.02f)
                face(a, a+radial(t+pi*.5f)*.49f,a+radial(t)*.066f,rgb(0xbef5df));
        }
    }

    void land() {
        constexpr int edges=55;
        std::array<Vec,edges> coast;
        for(int i=0;i<edges;i++){
            float t=tau*i/edges;
            float r=6.4f+.32f*std::sin(t*5)+.19f*std::cos(t*9)+.32f*random();
            coast[i]={r*std::cos(t),0,r*.806f*std::sin(t)};
        }
        for(int i=0;i<edges;i++){
            Vec a=coast[i],b=coast[(i+1)%edges];
            auto strip=[&](float inner,float h0,float outer,float h1,int color){
                Vec p=a*inner+y*h0,q=b*inner+y*h0,r=b*outer+y*h1,s=a*outer+y*h1;
                tri(p,q,r,color,.95f+.09f*random());
                tri(p,r,s,color,.97f+.07f*random());
            };
            face(y*ground,a+y*ground,b+y*ground,rgb(0x9fcc66)*(.993f+random()*.014f));
            strip(1,ground,1.022f,.55f,0x86b554);
            strip(1.022f,.55f,1.034f,.32f,0xb67e52);
            strip(1.034f,.32f,1.075f,.22f,0xe5b573);
            strip(1.075f,.22f,1.16f,-.08f,0xffdb94);
        }
        for(int i=0;i<215;i++){
            float t=random()*tau, r=3.85f+random()*1.32f;
            Vec p={r*std::cos(t),ground+.005f,r*.86f*std::sin(t)};
            if(p.x>2.9f && p.z<.3f) continue;
            disc(p,.092f,.047f, i%3 ? 0x94c15d:0xb6d76c,6);
            if(i%4==0) {
                for(int j=-1;j<2;j++)
                    tri(p+x*(j*.025f-.024f),p+x*(j*.065f)+y*(.08f+.07f*random()),
                        p+x*(j*.025f+.024f),0x6da63f);
                if(i%8==0) stone(p+y*.14f,{.045f,.04f,.046f},i%16?0xfff0a3:0xff9f58,4);
            }
        }
    }

    void path(Vec a, Vec b, float w) {
        Vec across=(b-a).cross(y).unit()*w;
        a=a+y*.011f; b=b+y*.011f;
        quad(a-across,a+across,b+across,b-across,0xeac886);
        disc(a,w,w,0xe7c882);
        disc(b,w,w,0xe7c882);
        for(int i=1;i<13;i++) {
            Vec p=a+(b-a)*(i/13.f)+across*(random()*1.45f-.72f);
            disc(p+y*.004f,.055f,.038f,i%2 ? 0xf2da9c:0xd9b276,7);
        }
    }

    void pine(Vec p,float h,int species) {
        float r=.219f*h;
        disc(p+x*.14f+y*.019f,r*1.18f,r*.89f,0x699d56);
        rod(p,p+y*h*.47f,.055f*h,.04f*h,bark);
        constexpr int colors[]={0x16695a,0x228566,0x438e54,0x72ad4b,0x96bb46};
        for(int i=0;i<3;i++)
            rod(p+y*(h*(.21f+i*.182f)),p+y*(h*(.655f+i*.18f)),r*(1-.12f*i),0,
                colors[i+species],8,.21f*i);
    }

    void fence(Vec a, Vec b, int n) {
        for(int i=0;i<=n;i++) {
            Vec post=a+(b-a)*(float(i)/n);
            box(post,.102f,.45f,.104f,wood);
            box(post+y*.45f,.11f,.05f,.11f,0xe5b673);
        }
        for(float t : {.14f,.34f}) rod(a+y*t,b+y*t,.059f,.059f,0xc88d53,4,pi*.25f);
    }

    void cottage(Vec p, int roof) {
        disc(p+y*.022f+x*.14f,1.27f,.87f,0x80a650);
        box(p,1.8f,.23f,1.36f,0xa98d72);
        box(p+y*.23f,1.7f,.9f,1.25f,linen);
        for(int i : {-1,1}) {
            Vec front=p+z*(.625f*i);
            tri(front-x*.85f+y*1.12f,front+x*.85f+y*1.12f,front+y*1.97f,linen);
            box(front+y*.21f,.36f,.69f,.12f,0x714330);
            box(front+y*.88f,.49f,.07f,.17f,wood);
            for(int j : {-1,1}) {
                Vec window=front+x*(j*.505f)+y*.49f;
                box(window,.338f,.37f,.12f,0x385459);
                box(window+y*.055f,.235f,.25f,.148f,0xffcf6e);
                box(window,.046f,.35f,.159f,wood);
                box(window-y*.05f,.39f,.075f,.198f,wood);
            }
            Vec a=p+y*2.05f,b=p+x*(1.07f*i)+y*.99f;
            quad(a+z*.87f,b+z*.87f,b-z*.87f,a-z*.87f,roof);
            for(int j=0;j<=5;j++) {
                Vec t=a+(b-a)*(j/5.f);
                rod(t-z*.88f,t+z*.88f,.043f,.043f,roof,6);
            }
            for(int j : {-1,1})
                rod(a+z*(j*.895f),b+z*(j*.895f),.078f,.077f,bark,5);
        }
        box(p+y*1.27f+x*.47f-z*.22f,.28f,.8f,.29f,0xc69872);
        box(p+y*2.03f+x*.47f-z*.22f,.35f,.13f,.34f,0x954732);
        for(int i=0;i<5;i++) {
            float t=std::fmod(view.time*.4f+.2f*i,1.f);
            float s=.10f*(1.f-t);
            stone(p+y*(2.24f+.91f*t)+x*(.47f+t*t*.85f)-z*.22f,{s,s,s},0xfcebd6,6);
        }
        rod(p+y*2.06f+z*.91f,p+y*2.06f-z*.91f,.074f,.074f,0xe87243);
        box(p+z*.79f,.58f,.113f,.37f,0xc3ac88);
    }

    void mill(Vec p) {
        disc(p+x*.24f+y*.016f,1.34f,.95f,0x7ca353);
        rod(p,p+y*2.36f,.82f,.55f,linen,12);
        for (auto h : {.03f,.25f,1.29f,2.24f}) {
            float r=.855f-h*.114f;
            rod(p+y*h,p+y*(h+.106f),r+.034f,r,wood,12);
        }
        rod(p+y*2.36f,p+y*3.13f,.84f,.07f,0x185570,12);
        rod(p+y*3.12f,p+y*3.5f,.033f,.027f,bark);
        tri(p+y*3.51f,p+y*3.24f,p+y*3.32f+x*.54f,0xf25f3e);
        box(p+z*.77f,.41f,.84f,.108f,wood);
        for(int j: {-1,1}) box(p+x*(j*.62f)+y*1.61f,.07f,.34f,.22f,0x23505b);
        Vec hub=p+y*2.04f+z*1;
        rod(hub-z*.65f,hub+z*.13f,.146f,.136f,bark,10);
        for(int i=0;i<4;i++) {
            float t=i*pi*.5f+view.time*.57f+.38f;
            Vec dir=x*std::cos(t)+y*std::sin(t), side=z.cross(dir);
            Vec end=hub+dir*1.72f;
            rod(hub,end,.056f,.036f,wood,6);
            Vec a=hub+dir*.43f,b=a+side*.22f,c=end+side*.4f;
            quad(a,end,c,b,0xfff3d9);
            rod(b,c,.021f,.021f,bark,5);
            for(int j=0;j<=4;j++) {
                float q=j*.25f;
                rod(a+(end-a)*q,b+(c-b)*q,.014f,.014f,0xb46a32,5);
            }
        }
        stone(hub+z*.16f,{.16f,.16f,.13f},brass);
    }

    void boat(float t) {
        Vec p={7.69f+.48f*std::sin(.34f*t),.17f+.045f*std::sin(1.7f*t),2.64f+.37f*std::cos(.47f*t)};
        for(int i:{-1,1}) {
            Vec d=x*(.94f*i)+y*.14f;
            quad(p+d,p+z*.39f,p-y*.22f+z*.25f,p+d*.73f-y*.21f,wood);
            quad(p-z*.39f,p+d,p+d*.73f-y*.21f,p-y*.22f-z*.25f,wood);
            for(int j:{-1,1}) rod(p+d,p+z*(j*.39f),.044f,.044f,linen);
        }
        rod(p-y*.1f,p+y*1.94f,.038f,.025f,bark);
        tri(p+y*1.75f,p+y*.34f-x*.84f,p+y*.22f,0xffedc4);
        tri(p+y*1.5f+x*.064f,p+y*.24f+x*.064f,p+y*.41f+x*.72f,0xf56b46);
        tri(p+y*1.96f,p+y*1.71f,p+y*1.81f+x*.49f,brass);
    }

    void plot(int id, Plot state, int growth) {
        Vec p=beds[id];
        bool active=view.hover==id;
        box(p,1.73f,.074f,1.58f, active?0xffdc74:0xb27943);
        box(p+y*.074f,1.54f,.023f,1.39f, active?0xc48652:0x995836);
        for(int i=-2;i<=2;i++)
            box(p+y*.096f+z*(.26f*i),1.44f,.039f,.165f,active?0xb5613e:0xae693e);
        for(int i:{-1,1}) for(int j:{-1,1}) {
            Vec corner=p+x*(.82f*i)+z*(.74f*j);
            box(corner,.14f,.17f,.14f,wood);
            box(corner+y*.17f,.14f,.02f,.14f,0xe8be7b);
        }
        if(state.phase==Empty) return;
        p=p+y*.14f;
        float progress=float(state.ticks)/growth, size=.26f+.74f*progress;
        disc(p,.54f*size,.44f*size,0x81482f);
        rod(p,p+y*size,.095f*size,.056f*size,bark);
        Vec center=p+y*(1.17f*size);
        for(int i=0;i<5;i++) {
            Vec crown=center+radial(i*2.39f)*(.31f*size)+y*(i==4?.32f*size:0);
            stone(crown,Vec{.44f,.48f,.44f}*size,i==4?0x9ecb34:i%2?0x559d37:0x70b438);
            if(state.phase==Ripe) {
                Vec a=crown+radial(i*2.39f)*.38f;
                stone(a,{.129f,.136f,.13f},0xf5412a);
                stone(crown+z*.37f+y*.12f,{.121f,.13f,.13f},0xff6833);
            }
        }
        if(state.phase==Harvested) {
            Vec basket=p+z*.42f+x*.47f;
            rod(basket,basket+y*.29f,.18f,.24f,0xdb9944,9);
            for(int i=0;i<4;i++)
                stone(basket+y*.29f+radial(i*1.57f)*.113f,{.09f,.1f,.09f},0xff5030,6);
        }
    }

    void compose(const World& world) {
        float t=view.time;
        auto at=[](float u,float v){ return Vec{u,ground,v}; };
        sea(t);
        land();
        path(at(-3.85f,-.21f),at(-1.61f,-1.34f),.275f);
        path(at(-1.61f,-1.34f),at(3.55f,-1.17f),.29f);
        path(at(-3.85f,-.21f),at(-3.67f,2.13f),.31f);
        path(at(-3.67f,2.13f),at(-2.87f,3.54f),.31f);
        path(at(3.55f,-1.17f),at(3.83f,1.08f),.32f);
        path(at(-3.7f,1.35f),at(3.86f,1.35f),.22f);
        for(int i=0;i<18;i++) {
            float a=3.41f+2.55f*i/17.f;
            Vec p=at(5.28f*std::cos(a),4.37f*std::sin(a));
            float height=.67f+.99f*random();
            if(i>=5 && i<=10)
                stone(p,{1.27f,height*1.41f,1.08f},i%2?0x748f86:0x9aa699);
            if(i%3==0 || i==10 || i==7) pine(p+z*.55f,1.82f+random()*.81f,i%2);
        }
        for(int i=0;i<23;i++){
            float a=tau*random(), r=7.15f+random()*.74f;
            float size=.10f+random()*.35f;
            stone({r*std::cos(a),.045f,.84f*r*std::sin(a)},{size,.85f*size,size*1.25f},
                  i%3?0x879995:0xa8ac9b);
        }
        for(int i=0;i<5;i++) {
            pine(at(-5.43f+i*.29f,.07f+i*.69f),2.21f-i*.24f,i%3);
            pine(at(5.4f-i*.35f,.2f+i*.637f),1.81f-i*.23f,(i+2)%3);
        }
        fence(at(-2.96f,3.67f),at(2.94f,3.67f),9);
        fence(at(3.32f,-.6f),at(3.32f,1.f),3);
        fence(at(-3.26f,-.57f),at(-3.26f,1.f),3);
        cottage(at(2.54f,-2.36f),0xc44126);
        cottage(at(.05f,-2.64f),0xe47035);
        mill(at(-3.28f,-1.93f));
        boat(t);
        for(int i=0;i<6;i++) plot(i,world.plots[i],world.config.growth);
        for(int i=0;i<3;i++) {
            float phase=t*.29f+i*2.08f;
            Vec p=at(3.52f*std::cos(phase),i==0?1.35f:-1.22f);
            disc(p+y*.024f,.164f,.12f,0xb1915b);
            float walk=.057f*std::sin(t*6+i);
            for(float leg:{-1.f,1.f})
                rod(p+x*(leg*walk)+z*(leg*.045f),p+y*.18f,.035f,.03f,bark,5);
            rod(p+y*.134f,p+y*.34f,.106f,.071f,i==0?0x186a81:0xe25641);
            stone(p+y*.394f,{.086f,.107f,.092f},0xeea568);
            rod(p+y*.45f,p+y*.5f,.142f,.123f,brass);
            rod(p+y*.5f,p+y*.566f,.088f,.063f,0xf9c962);
        }
        for(int i=0;i<5;i++) {
            float a=.26f*t+i*.31f, h=2.3f+i*.147f;
            Vec p={7.8f*std::cos(a),h,5.23f*std::sin(a)};
            Vec b=radial(a)*.3f,c=radial(a+1.57f)*.194f;
            for(float d:{1.f,-1.f})
                tri(p,p+b*d+y*(.17f*std::sin(5*t+i)),p+c,linen);
        }
    }
};
}
void draw_world(Mesh& mesh, const View& view, const World& world) {
    mesh.clear();
    Model{mesh,view}.compose(world);
}
}
