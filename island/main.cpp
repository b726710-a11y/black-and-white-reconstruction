#include "renderer.hpp"
#include "orchard.hpp"
#include <filesystem>
#include <fstream>
#include <iostream>
#include <fcntl.h>
#include <sys/file.h>
#include <sys/stat.h>
#include <unistd.h>

namespace island {
namespace fs=std::filesystem;
using Path=fs::path;

Path data_home() {
    if(const char* xdg=std::getenv("XDG_DATA_HOME"); xdg && *xdg=='/') return xdg;
    const auto* home=std::getenv("HOME");
    require(home && *home,"Directorul personal lipsește.");
    return Path(home)/".local/share";
}

struct Store {
    Path dir;
    int handle=-1;
    Store(const Store&)=delete;
    Store& operator=(const Store&)=delete;
    explicit Store(Path root,Rules config,bool exclusive):dir(root/std::to_string(config.tag)) {
        fs::create_directories(dir);
        require(!fs::is_symlink(dir) && fs::is_directory(dir),"Director de salvări invalid.");
        if(exclusive) {
            handle=open(dir.c_str(),O_RDONLY|O_DIRECTORY|O_CLOEXEC|O_NOFOLLOW);
            require(handle>=0,"Nu pot deschide directorul salvărilor.");
            if(flock(handle,LOCK_EX|LOCK_NB)!=0) {
                close(handle);
                throw std::runtime_error("Această variantă a livezii este deja deschisă.");
            }
        }
    }
    ~Store() { if(handle>=0) close(handle); }

    void write(const World& world,bool automatic=false) const {
        auto slot=dir/(automatic?"auto.sav":"manual.sav");
        require(!fs::is_symlink(slot) && (!fs::exists(slot) || fs::is_regular_file(slot)),
                "Destinație de salvare invalidă.");
        const auto text=world.save();
        auto temp=slot.string()+".tmp-XXXXXX";
        const int fd=mkstemp(temp.data());
        require(fd>=0,"Nu pot crea fișierul de salvare.");
        const bool ok=::write(fd,text.data(),text.size())==ssize_t(text.size()) && fsync(fd)==0;
        std::error_code error;
        if(close(fd)==0 && ok) {
            fs::rename(temp,slot,error);
            if(!error) return;
        }
        fs::remove(temp,error);
        throw std::runtime_error("Scriere incompletă. Am păstrat ultima salvare.");
    }

    // Keep the original in place until the next atomic save replaces its name.
    bool preserve_auto() const {
        const auto slot=dir/"auto.sav";
        std::error_code error;
        if(!fs::is_regular_file(fs::symlink_status(slot,error))) return false;
        for(int i=0;i<100;++i) {
            auto copy=slot.string()+".damaged"+(i ? "."+std::to_string(i) : "");
            fs::create_hard_link(slot,copy,error);
            if(!error) return true;
            if(error!=std::errc::file_exists) return false;
        }
        return false;
    }

    bool read(World& world,bool automatic=false) const {
        const auto slot=dir/(automatic?"auto.sav":"manual.sav");
        require(!fs::is_symlink(slot),"Legătură de salvare invalidă.");
        if(!fs::exists(slot)) return false;
        require(fs::is_regular_file(slot) && fs::file_size(slot)<512,
                "Fișier de salvare invalid.");
        std::ifstream input(slot,std::ios::binary);
        std::array<char,512> data;
        input.read(data.data(),data.size());
        require(input.eof() && !input.bad(),"Salvare prea lungă.");
        world=World::load(world.config,std::string(data.data(),input.gcount()));
        return true;
    }
};

struct Game {
    View view;
    World world;
    Store storage;
    bool running=true, dragging=false, automatic=true;
    int logicalW=1280, logicalH=800;
    float mouseX=-100,mouseY=-100;

    Game(Rules config,Path dir,bool exclusive=true):world(config),storage(dir,config,exclusive) {
        try {
            if(storage.read(world,true)) view.say("Am reluat ultima rundă.");
        } catch(const std::exception&) {
            automatic=storage.preserve_auto();
            bool restored=false;
            try { restored=storage.read(world); }
            catch(const std::exception&) { restored=false; }
            if(!automatic)
                view.say(restored ? "Reluare manuală. Salvează cu F5." : "Salvarea automată e oprită. Folosește F5.");
            else
                view.say(restored ? "Am recuperat salvarea manuală." : "Salvare deteriorată păstrată. Rundă nouă.");
        }
    }

    void update_hover() { view.hover=hit(view,mouseX,mouseY); }
    void click(int id) {
        if(id==Help) {view.help=!view.help; view.confirm=false;}
        else if(id==Reset) {
            if(view.confirm) {
                world=World(world.config);
                view.paused=view.confirm=false;
                view.say("Livadă nouă. Alege o parcelă.");
            } else view.confirm=true;
            view.help=false;
        } else if(!view.help && !view.confirm) {
            try {
                if(id==Pause && !world.won()) view.paused=!view.paused;
                if(id==Save) {
                    storage.write(world);
                    view.say("Rundă salvată. Apasă F9 ca să o reiei.");
                }
                if(id==Load) {
                    if(storage.read(world)) {
                        view.paused=false;
                        view.say("Am încărcat runda salvată.");
                    } else view.say("Nu ai salvat încă o rundă cu F5.");
                }
                if(id>=0 && id<6 && !view.paused) view.say(world.action(id));
            } catch(const std::exception&) { view.say("Eroare de salvare. Progresul curent este păstrat."); }
        }
        update_hover();
    }

    void key(SDL_Keycode k) {
        if(k>=SDLK_1 && k<=SDLK_6) click(int(k-SDLK_1));
        else switch(k) {
            case SDLK_ESCAPE:
                if(view.help || view.confirm) view.help=view.confirm=false;
                else if(!world.won()) click(Pause);
                break;
            case SDLK_RETURN: if(view.confirm) click(Reset); break;
            case SDLK_SPACE: click(Pause); break;
            case SDLK_F5: click(Save); break;
            case SDLK_F9: click(Load); break;
            case SDLK_F1: case SDLK_H: click(Help); break;
            case SDLK_N: click(Reset); break;
            case SDLK_R: view.angle=View{}.angle; view.zoom=1; break;
            case SDLK_A: case SDLK_LEFT: view.angle-=.19f; break;
            case SDLK_D: case SDLK_RIGHT: view.angle+=.19f; break;
        }
        update_hover();
    }

    void event(const SDL_Event& e) {
        switch(e.type) {
            case SDL_EVENT_QUIT: case SDL_EVENT_WINDOW_CLOSE_REQUESTED: running=false; break;
            case SDL_EVENT_KEY_DOWN:
                if(e.key.key==SDLK_Q && (e.key.mod&SDL_KMOD_CTRL)) running=false;
                else if(!e.key.repeat || e.key.key==SDLK_A || e.key.key==SDLK_D) key(e.key.key);
                break;
            case SDL_EVENT_MOUSE_BUTTON_DOWN:
                if(e.button.button==SDL_BUTTON_RIGHT) dragging=true;
                if(e.button.button==SDL_BUTTON_LEFT)
                    click(hit(view,e.button.x*view.width/logicalW,e.button.y*view.height/logicalH));
                break;
            case SDL_EVENT_MOUSE_BUTTON_UP:
                if(e.button.button==SDL_BUTTON_RIGHT) dragging=false;
                break;
            case SDL_EVENT_WINDOW_FOCUS_LOST: dragging=false; break;
            case SDL_EVENT_MOUSE_MOTION:
                mouseX=e.motion.x*view.width/logicalW;
                mouseY=e.motion.y*view.height/logicalH;
                if(dragging) view.angle+=e.motion.xrel*.006f;
                update_hover();
                break;
            case SDL_EVENT_MOUSE_WHEEL:
                view.zoom=std::clamp(view.zoom+e.wheel.y*.064f,.72f,1.52f);
                update_hover();
                break;
        }
    }

    void tick() {
        view.timeout-=1.f/60;
        if(!view.paused && !view.confirm && !view.help) {
            view.time+=1.f/60;
            world.advance();
        }
    }
};

Rules embedded(int version, const Challenge* challenge=nullptr) {
    auto bytes=version==7 ? bw120:ci;
    std::istringstream input(std::string(reinterpret_cast<const char*>(bytes),
                                        version==7 ? sizeof(bw120):sizeof(ci)));
    return rules(chl::read(input,version),challenge);
}

void check_game(Game& game, Renderer& renderer, Path folder) {
    View& v=game.view;
    World& w=game.world;
    Rules r=w.config;
    auto image=[&](std::string name) {
        renderer.render(v,w,name=="start.png");
        return renderer.capture(v,name.empty()? std::string{}:(folder/name).string());
    };
    auto tick=[&](int n){ for(int i=0;i<n;++i) game.tick(); };
    auto press=[&](SDL_Keycode key) {
        SDL_Event e{};
        e.type=SDL_EVENT_KEY_DOWN;
        e.key.key=key;
        game.event(e);
    };
    auto click=[&](int i) {
        auto p=v.project(beds.at(i)+Vec{0,.23f,0});
        SDL_Event e{};
        e.type=SDL_EVENT_MOUSE_BUTTON_DOWN;
        e.button.button=SDL_BUTTON_LEFT;
        e.button.x=p.x*game.logicalW/v.width;
        e.button.y=p.y*game.logicalH/v.height;
        game.event(e);
    };
    require(w.count(Empty)==6 && w.water==r.capacity,"Scena nu a pornit de la zero.");
    auto first=image("start.png");
    tick(60);
    require(first!=image(""),"Animația este oprită.");
    for(float a : {0.f, .75f, 1.57f, 3.14f, 5.85f}) for(float zoom:{.72f,1.f,1.52f}) {
        v.angle=a; v.zoom=zoom;
        for(int i=0;i<6;i++) {
            auto p=v.project(beds[i]+Vec{0,.13f,0});
            require(hit(v,p.x,p.y)==i,"Selecție eronată.");
        }
    }
    press(SDLK_R);
    press(SDLK_D);
    SDL_Event wheel{};
    wheel.type=SDL_EVENT_MOUSE_WHEEL; wheel.wheel.y=1;
    game.event(wheel);
    renderer.render(v,w,true);
    click(0);
    require(w.plots[0].phase==Seed,"Nu s-a plantat.");
    press(SDLK_1);
    int waited=std::min({120,r.growth/2,r.interval/2});
    tick(waited);
    const int afterWatering=w.water;
    require(w.water==r.irrigate.at(r.capacity) && w.plots[0].ticks==waited,"Eroare de irigare.");
    auto snapshot=w.save();
    press(SDLK_F5);
    press(SDLK_SPACE);
    tick(390);
    click(2);
    require(w.save()==snapshot,"Pauză invalidă.");
    press(SDLK_SPACE);
    tick(std::max(r.growth,r.interval)-waited-1);
    require(w.plots[0].phase==(r.growth>=r.interval ? Growing : Ripe),"Termen de creștere incorect.");
    tick(1);
    int expected=afterWatering;
    for(int i=0;i<std::max(r.growth,r.interval)/r.interval;++i) expected=r.refill.at(expected);
    require(w.plots[0].phase==Ripe && w.water==expected,
            "Eroare de creștere sau de alimentare.");
    press(SDLK_F9);
    require(snapshot==w.save(),"Reluare manuală incorectă.");
    game.storage.write(w,true);
    auto parent=game.storage.dir.parent_path();
    bool locked=false;
    try { Game duplicate(r,parent); } catch(const std::runtime_error&) { locked=true; }
    require(locked,"Profil deschis de două ori.");
    Game restarted(r,parent,false);
    require(restarted.world.save()==snapshot,"Reluare automată incorectă.");
    Game other(embedded(r.version==7 ? 8:7),parent);
    require(other.world.count(Empty)==6,"Salvările s-au amestecat.");
    auto rejected=[&](Rules config,std::string data){
        try { World::load(config,data); } catch(const std::runtime_error&) { return true; }
        return false;
    };
    require(rejected(other.world.config,snapshot) && rejected(r,snapshot+"x"),"Salvare invalidă acceptată.");
    press(SDLK_R);
    for(int i=1;i<r.goal;i++) {
        while(w.water<r.cost) tick(r.interval);
        click(i);
        click(i);
    }
    tick(std::max(r.growth,r.interval));
    require(w.count(Ripe)==r.goal,"Nu a crescut toată livada.");
    auto grown=image("livada.png");
    for(int i=0;i<r.goal;i++) click(i);
    require(w.won() && w.count(Harvested)==r.goal,"Obiectiv incomplet.");
    auto won=image("recolta.png");
    require(won!=first && grown!=won,"Imagini identice după recoltare.");
    press(SDLK_N);
    press(SDLK_ESCAPE);
    require(w.won(),"Anularea a șters progresul.");
    press(SDLK_N);
    press(SDLK_RETURN);
    require(!w.won() && w.count(Empty)==6,"Joc nou invalid.");
    press(SDLK_F1);
    require(v.help,"Lipsește ajutorul.");
    image("ajutor.png");
    press(SDLK_ESCAPE);
    std::cout<<"{\"version\":"<<r.version<<",\"capacity\":"<<r.capacity<<",\"goal\":"<<r.goal
             <<",\"growth_ticks\":"<<r.growth<<",\"refill_ticks\":"<<r.interval<<",\"cost\":"<<r.cost
             <<",\"water_after_first_irrigation\":"<<afterWatering
             <<",\"triangles\":"<<renderer.mesh.size()/3<<",\"selection_checks\":90,\"gpu_soil_checks\":12"
               ",\"manual_resume\":true,\"automatic_resume\":true,\"completed\":true"
               ",\"separate_saves\":true,\"exclusive\":true,\"frame_hashes\":["<<first<<','<<grown<<','<<won<<"]}\n";
}

int start(int argc,char** argv) {
    std::vector<std::string> args(argv+1,argv+argc);
    Path check,custom,level;
    int version=7;
    for(std::size_t i=0;i<args.size();++i) {
        if(args[i]=="--check" && i+1<args.size()) check=args[++i];
        else if(args[i]=="--ci") version=8;
        else if(args[i]=="--livada" && i+1<args.size()) {
            require(level.empty() && !args[i+1].empty(),"Alege o singură provocare.");
            level=args[++i];
        }
        else if(args[i]=="--script" && i+2<args.size()) {
            auto profile=args[++i];
            require(profile=="bw120" || profile=="ci","Profil invalid.");
            version=profile=="ci"?8:7;
            custom=args[++i];
        } else throw std::runtime_error("insula [--ci] [--livada FIȘIER | --script bw120|ci FIȘIER] [--check DIRECTOR_NOU]");
    }
    Rules config=embedded(version);
    if(!level.empty()) {
        require(custom.empty() && level.extension()==".livada" && !fs::is_symlink(level) &&
                fs::is_regular_file(level) && fs::file_size(level)<=64, "Fișier de provocare invalid.");
        std::ifstream input(level,std::ios::binary);
        std::array<char,65> data{};
        input.read(data.data(),data.size());
        require(input.eof() && !input.bad(),"Provocarea nu a putut fi citită.");
        const auto challenge=Challenge::read(std::string(data.data(),input.gcount()));
        config=embedded(version,&challenge);
    }
    if(!custom.empty()) {
        require(fs::is_regular_file(custom) && !fs::is_symlink(custom),"Fișier CHL invalid.");
        std::ifstream input(custom,std::ios::binary);
        config=rules(chl::read(input,version));
    }
    const bool test=!check.empty();
    if(test) require(fs::create_directory(check),"Proba cere un dosar nou.");
    Game game(config,test? check/"salvari":data_home()/"black-and-white/insula");
    SDL_SetAppMetadata("Insula izvoarelor","1.1.1","ro.insula.livada");
    if(!SDL_Init(SDL_INIT_VIDEO)) throw std::runtime_error(SDL_GetError());
    SDL_GL_SetAttribute(SDL_GL_CONTEXT_MAJOR_VERSION,3);
    SDL_GL_SetAttribute(SDL_GL_CONTEXT_MINOR_VERSION,3);
    SDL_GL_SetAttribute(SDL_GL_CONTEXT_PROFILE_MASK,SDL_GL_CONTEXT_PROFILE_CORE);
    SDL_GL_SetAttribute(SDL_GL_DEPTH_SIZE,24);
    SDL_GL_SetAttribute(SDL_GL_DOUBLEBUFFER,1);
    SDL_GL_SetAttribute(SDL_GL_MULTISAMPLEBUFFERS,1);
    SDL_GL_SetAttribute(SDL_GL_MULTISAMPLESAMPLES,4);
    auto create=[&](){
        return SDL_CreateWindow("Insula izvoarelor",1280,800,SDL_WINDOW_OPENGL|SDL_WINDOW_RESIZABLE|
                                SDL_WINDOW_HIGH_PIXEL_DENSITY|(test?SDL_WINDOW_HIDDEN:0));
    };
    auto window=create();
    if(!window) {
        SDL_GL_SetAttribute(SDL_GL_MULTISAMPLEBUFFERS,0);
        SDL_GL_SetAttribute(SDL_GL_MULTISAMPLESAMPLES,0);
        window=create();
    }
    if(!window) throw std::runtime_error(SDL_GetError());
    SDL_SetWindowMinimumSize(window,840,510);
    auto gl=SDL_GL_CreateContext(window);
    if(!gl) throw std::runtime_error(SDL_GetError());
    SDL_GL_SetSwapInterval(test?0:1);
    auto size=[&]() {
        SDL_GetWindowSize(window,&game.logicalW,&game.logicalH);
        SDL_GetWindowSizeInPixels(window,&game.view.width,&game.view.height);
    };
    size();
    {
        Renderer renderer;
        if(test) {
            std::cerr<<SDL_GetCurrentVideoDriver()<<" · "<<glGetString(GL_RENDERER)
                     <<" · "<<glGetString(GL_VERSION)<<'\n';
            check_game(game,renderer,check);
        } else {
            auto before=SDL_GetTicksNS();
            chl::Clock clock;
            while(game.running) {
                auto now=SDL_GetTicksNS();
                auto pending=clock.frames(now-before);
                before=now;
                SDL_Event e;
                while(SDL_PollEvent(&e)) {
                    if(e.type==SDL_EVENT_WINDOW_RESIZED || e.type==SDL_EVENT_WINDOW_PIXEL_SIZE_CHANGED) size();
                    if(game.view.width>0 && game.view.height>0 && game.logicalW>0 && game.logicalH>0)
                        game.event(e);
                    else if(e.type==SDL_EVENT_QUIT || e.type==SDL_EVENT_WINDOW_CLOSE_REQUESTED) game.running=false;
                }
                for(unsigned i=0;i<pending;++i) game.tick();
                if(SDL_GetWindowFlags(window)&SDL_WINDOW_MINIMIZED ||
                   game.view.width<=0 || game.view.height<=0) { SDL_Delay(80); continue; }
                renderer.render(game.view,game.world);
                SDL_GL_SwapWindow(window);
                const auto elapsed=SDL_GetTicksNS()-now;
                if(elapsed<16000000) SDL_DelayNS(16000000-elapsed);
            }
            if(game.automatic) game.storage.write(game.world,true);
        }
    }
    SDL_GL_DestroyContext(gl);
    SDL_DestroyWindow(window);
    return 0;
}
}

int main(int argc,char** argv) {
    umask(0077);
    try {
        auto code=island::start(argc,argv);
        SDL_Quit();
        return code;
    } catch(const std::exception& e) {
        std::cerr<<e.what()<<'\n';
        if(std::none_of(argv+1,argv+argc,[](const char* a){ return std::string_view(a)=="--check"; }))
            SDL_ShowSimpleMessageBox(SDL_MESSAGEBOX_ERROR,"Insula izvoarelor",e.what(),nullptr);
        SDL_Quit();
        return 2;
    }
}
