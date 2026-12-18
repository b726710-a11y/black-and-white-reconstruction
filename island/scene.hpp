#pragma once
#include "world.hpp"
#include <cairo.h>
namespace island {

struct Vec {
    float x,y,z;
    Vec operator+(Vec p) const { return {x+p.x,y+p.y,z+p.z}; }
    Vec operator-(Vec p) const { return {x-p.x,y-p.y,z-p.z}; }
    Vec operator*(float f) const { return {x*f,y*f,z*f}; }
    float dot(Vec v) const { return x*v.x+y*v.y+z*v.z; }
    Vec cross(Vec v) const { return {y*v.z-z*v.y, z*v.x-x*v.z, x*v.y-y*v.x}; }
    Vec unit() const { return *this * (1/std::sqrt(std::max(.0000001f, dot(*this)))); }
};
constexpr float ground=.65f;
constexpr std::array<Vec,6> beds{{
    {-2.25f,ground,.32f}, {-.12f,ground,.32f}, {2.01f,ground,.32f},
    {-1.97f,ground,2.38f}, {.16f,ground,2.38f}, {2.29f,ground,2.38f}
}};
struct Point { float x,y; };
enum Button { None=-1, Pause=6, Save, Load, Reset, Help };

struct View {
    int width=1280, height=800;
    float angle=-.08f, zoom=1, time=0;
    int hover=None;
    bool paused=false, help=false, confirm=false;
    std::string notice;
    float timeout=0;
    float scale() const { return std::min(width/17.7f,height/12.3f) * zoom; }
    float ui() const { return std::min(width/1200.f,height/720.f); }
    Vec right() const { return {std::cos(angle),0,std::sin(angle)}; }
    Vec down() const { return {-.65f*std::sin(angle),-.759934f,.65f*std::cos(angle)}; }
    Point project(Vec p) const {
        return {.5f*width+scale()*p.dot(right()), .548f*height+scale()*p.dot(down())};
    }
    void say(std::string text) { notice=std::move(text); timeout=2.6f; }
};
struct Vertex { Vec position, color; };
using Mesh=std::vector<Vertex>;
void draw_world(Mesh&, const View&, const World&);
void hud(cairo_t*, const View&, const World&);
int hit(const View&, float, float);
}
