#pragma once
#include "scene.hpp"
#include <epoxy/gl.h>
#include <SDL3/SDL.h>
#include <memory>

namespace island {
struct Renderer {
    GLuint vao=0,vbo=0,sceneProgram=0,uiProgram=0,texture=0;
    Mesh mesh;
    using Surface=std::unique_ptr<cairo_surface_t,decltype(&cairo_surface_destroy)>;
    Surface surface{nullptr,cairo_surface_destroy};
    using Context=std::unique_ptr<cairo_t,decltype(&cairo_destroy)>;
    std::string last;

    static GLuint program(const char* vert, const char* frag) {
        auto compile=[](GLenum kind,const char* src) {
            GLuint object=glCreateShader(kind);
            glShaderSource(object,1,&src,nullptr);
            glCompileShader(object);
            GLint ok=0;
            glGetShaderiv(object,GL_COMPILE_STATUS,&ok);
            if(!ok) {
                char msg[512]{};
                glGetShaderInfoLog(object,sizeof(msg),nullptr,msg);
                throw std::runtime_error(std::string("OpenGL · ")+msg);
            }
            return object;
        };
        GLuint id=glCreateProgram();
        for(GLuint shader:{compile(GL_VERTEX_SHADER,vert),compile(GL_FRAGMENT_SHADER,frag)}) {
            glAttachShader(id,shader);
            glDeleteShader(shader);
        }
        glLinkProgram(id);
        GLint ok=0;
        glGetProgramiv(id,GL_LINK_STATUS,&ok);
        require(ok,"OpenGL nu a legat programul de randare.");
        return id;
    }

    Renderer() {
        sceneProgram=program(R"(#version 330 core
          layout(location=0) in vec3 point;
          layout(location=1) in vec3 color;
          uniform mat3 camera;
          out vec3 tint;
          void main(){
              gl_Position=vec4(camera*point+vec3(0,-.096,0),1);
              tint=color;
          })", R"(#version 330 core
          in vec3 tint;
          out vec4 pixel;
          void main(){ pixel=vec4(tint,1); })");
        uiProgram=program(R"(#version 330 core
          out vec2 uv;
          void main(){
              vec2 pos=vec2((gl_VertexID<<1)&2,gl_VertexID&2);
              uv=vec2(pos.x,1-pos.y);
              gl_Position=vec4(pos*2-1,0,1);
          })", R"(#version 330 core
          uniform sampler2D overlay;
          in vec2 uv;
          out vec4 pixel;
          void main(){ pixel=texture(overlay,uv); })");
        glGenVertexArrays(1,&vao);
        glBindVertexArray(vao);
        glGenBuffers(1,&vbo);
        glBindBuffer(GL_ARRAY_BUFFER,vbo);
        glVertexAttribPointer(0,3,GL_FLOAT,GL_FALSE,sizeof(Vertex),nullptr);
        glVertexAttribPointer(1,3,GL_FLOAT,GL_FALSE,sizeof(Vertex),
                              reinterpret_cast<void*>(offsetof(Vertex,color)));
        for(int i:{0,1}) glEnableVertexAttribArray(i);
        glGenTextures(1,&texture);
        glBindTexture(GL_TEXTURE_2D,texture);
        glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_LINEAR);
        glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_LINEAR);
        glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_WRAP_S,GL_CLAMP_TO_EDGE);
        glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_WRAP_T,GL_CLAMP_TO_EDGE);
        mesh.reserve(90000);
    }

    void overlay(const View& view, const World& world) {
        int w=view.width,h=view.height;
        // The text layer only changes when the camera or the displayed game state changes.
        std::ostringstream key;
        key<<w<<','<<h<<','<<view.angle<<','<<view.zoom<<','<<view.hover<<','<<view.help
           <<view.paused<<view.confirm<<','<<world.water<<','<<world.pump/6<<','
           <<(view.timeout>0 ? view.notice : "");
        for(auto p:world.plots) key<<'/'<<p.phase<<'.'<<p.ticks/3;
        if(last!=key.str()) {
            last=key.str();
            if(!surface || cairo_image_surface_get_width(surface.get())!=w ||
               cairo_image_surface_get_height(surface.get())!=h)
                surface.reset(cairo_image_surface_create(CAIRO_FORMAT_ARGB32,w,h));
            require(cairo_surface_status(surface.get())==CAIRO_STATUS_SUCCESS,"Imagine HUD invalidă.");
            Context ctx(cairo_create(surface.get()),cairo_destroy);
            cairo_set_operator(ctx.get(),CAIRO_OPERATOR_CLEAR);
            cairo_paint(ctx.get());
            cairo_set_operator(ctx.get(),CAIRO_OPERATOR_OVER);
            hud(ctx.get(),view,world);
            require(cairo_status(ctx.get())==CAIRO_STATUS_SUCCESS,"Eroare de afișare.");
            cairo_surface_flush(surface.get());
            glTexImage2D(GL_TEXTURE_2D,0,GL_RGBA8,w,h,0,GL_BGRA,GL_UNSIGNED_BYTE,
                         cairo_image_surface_get_data(surface.get()));
        }
        glUseProgram(uiProgram);
        glDisable(GL_DEPTH_TEST);
        glEnable(GL_BLEND);
        glBlendFunc(GL_ONE,GL_ONE_MINUS_SRC_ALPHA);
        glDrawArrays(GL_TRIANGLES,0,3);
        glDisable(GL_BLEND);
    }

    void render(const View& view, const World& world, bool verifyBeds=false) {
        draw_world(mesh,view,world);
        glViewport(0,0,view.width,view.height);
        glClearColor(.08f,.38f,.51f,1);
        glClear(GL_COLOR_BUFFER_BIT|GL_DEPTH_BUFFER_BIT);
        glEnable(GL_DEPTH_TEST);
        glUseProgram(sceneProgram);
        Vec a=view.right()*(2*view.scale()/view.width);
        Vec b=view.down()*(-2*view.scale()/view.height);
        Vec c=view.right().cross(view.down())*(1.f/60);
        GLfloat camera[]={a.x,b.x,c.x,a.y,b.y,c.y,a.z,b.z,c.z};
        glUniformMatrix3fv(glGetUniformLocation(sceneProgram,"camera"),1,GL_FALSE,camera);
        glBufferData(GL_ARRAY_BUFFER,mesh.size()*sizeof(Vertex),mesh.data(),GL_STREAM_DRAW);
        glDrawArrays(GL_TRIANGLES,0,GLsizei(mesh.size()));
        // Check the actual soil under each click target before compositing the UI.
        // A transposed GPU matrix can pass a CPU-only projection round trip.
        if(verifyBeds) {
            for(Vec bed : beds) {
                auto p=view.project(bed+Vec{0,.23f,0});
                std::array<unsigned char,4> sample{};
                glReadPixels(int(p.x),view.height-1-int(p.y),1,1,GL_RGBA,GL_UNSIGNED_BYTE,sample.data());
                require(sample[0]>sample[1]+24 && sample[1]>sample[2]+10,
                        "Marcajul proiectat deasupra parcelei nu coincide cu solul randat.");
            }
        }
        overlay(view,world);
        require(glGetError()==GL_NO_ERROR,"Eroare la randarea OpenGL.");
    }

    std::uint64_t capture(const View& v,const std::string& path) {
        const int stride=4*v.width;
        std::vector<unsigned char> data(std::size_t(stride)*v.height);
        glReadPixels(0,0,v.width,v.height,GL_BGRA,GL_UNSIGNED_BYTE,data.data());
        require(glGetError()==GL_NO_ERROR,"Citirea ecranului a eșuat.");
        Surface shot(cairo_image_surface_create(CAIRO_FORMAT_RGB24,v.width,v.height),cairo_surface_destroy);
        auto pixels=cairo_image_surface_get_data(shot.get());
        require(pixels,"Nu am putut crea imaginea.");
        for(int i=0;i<v.height;i++)
            std::copy_n(data.data()+(v.height-1-i)*stride,stride,pixels+i*stride);
        cairo_surface_mark_dirty(shot.get());
        if(!path.empty())
            require(cairo_surface_write_to_png(shot.get(),path.c_str())==CAIRO_STATUS_SUCCESS,
                    "Nu am putut scrie imaginea de control.");
        return chl::tag({reinterpret_cast<const char*>(pixels),data.size()});
    }

    ~Renderer() {
        glDeleteTextures(1,&texture);
        glDeleteBuffers(1,&vbo);
        glDeleteVertexArrays(1,&vao);
        glDeleteProgram(sceneProgram);
        glDeleteProgram(uiProgram);
    }
};
}
