#include "world.hpp"
#include "orchard.hpp"
#include <iostream>

using namespace island;

namespace {
template<class F> void reject(F fn) {
    try { fn(); }
    catch (const std::runtime_error&) { return; }
    throw std::runtime_error("Date nevalide acceptate.");
}

std::string simulate(const Rules& rules, int hz, bool reload) {
    World world(rules);
    // Plant in reverse order. Equal deadlines must fire in ascending plot order.
    for(int id : {4,2,0}) {
        world.action(id);
        world.action(id);
    }
    const auto initial=world.save();
    chl::Clock clock;
    int tick=0;
    std::ostringstream trace;
    for(std::uint64_t frame=1;frame<=std::uint64_t(6*hz);++frame) {
        auto ns=[hz](std::uint64_t i){return (i*1'000'000'000)/hz;};
        auto count=clock.frames(ns(frame)-ns(frame-1));
        for(unsigned n=0;n<count;++n) {
            // Pause for exactly one simulated second, midway to the first deadline.
            if(tick==60 && reload) {
                auto data=world.save();
                world=World::load(rules,data);
                require(data==world.save(),"Starea a divergit după încărcare.");
            }
            ++tick;
            if(tick>60 && tick<=120) {
                require(world.plots[0].ticks==60 && world.pump==60,"Timp scurs în pauză.");
                continue;
            }
            auto events=world.advance();
            for(int j=0;j<events.size;++j) trace<<tick<<'/'<<events.order[j]<<' ';
            if(tick==179) require(world.count(Growing)==3,"Eveniment prematur.");
            if(tick==180) require(world.count(Ripe)==3 && world.water==6,"Termen comun incorect.");
        }
    }
    require(tick==360 && trace.str()=="180/-1 180/0 180/2 180/4 300/-1 ","Ordine incorectă.");
    require(world.water==8 && world.save()!=initial,"Rezervor incorect.");
    return trace.str()+world.save();
}

template<std::size_t N> void verify(const unsigned char (&bytes)[N],int version) {
    std::istringstream input(std::string(reinterpret_cast<const char*>(bytes),N));
    auto file=chl::read(input,version);
    auto normal=rules(file);
    auto pack=Challenge::read("LIVADA1 10 4 2 2 2 2\n");
    auto r=rules(file,&pack);
    require(normal.tag==file.tag && r.tag!=file.tag,"Identificator de salvare greșit.");
    const auto reference=simulate(r,60,false);
    for(int hz:{24,30,60,90,120,144}) {
        for(bool reload:{false,true})
            require(simulate(r,hz,reload)==reference,"Frecvență diferită, rezultat diferit.");
    }
    World normalWorld(normal), other(r);
    reject([&]{World::load(r,normalWorld.save());});
    reject([&]{World::load(normal,other.save());});
    other.pump=r.interval;
    reject([&]{World::load(r,other.save());});
    other.pump=0;
    other.plots[0]={Growing,r.growth};
    reject([&]{World::load(r,other.save());});
    auto dry=Challenge::read("LIVADA1 3 6 1 1 3 1\n");
    World scarce(rules(file,&dry));
    for(int i:{0,1}) { scarce.action(i); scarce.action(i); }
    for(int j=0;j<120;++j) scarce.advance();
    scarce.action(1);
    require(scarce.water==2 && scarce.plots[1].phase==Seed,"Apa s-a consumat fără suficientă rezervă.");
    for(int j=0;j<60;++j) scarce.advance();
    scarce.action(1);
    require(scarce.water==0 && scarce.plots[1].phase==Growing,"Irigare eșuată.");
}
}

int main() {
    try {
        verify(bw120,7);
        verify(ci,8);
        for(auto raw:{"", "LIVADA1 10 4 0 2 2 2\n","LIVADA1 10 4 61 2 2 2\n",
                      "LIVADA1 3 2 1 1 4 1\n","LIVADA1 3 2 1 1 1 0\n",
                      "LIVADA1 3 2 1 1 1 1\nextra","LIVADA1 003 2 1 1 1 1\n"})
            reject([&]{Challenge::read(raw);});
        require(chl::Clock().frames(10'000'000'000)==12,"Salt de timp nesigur.");
        std::cout<<R"({"profiles":[7,8],"fps":[24,30,60,90,120,144],"runs":24,"resume":true,"pause_ticks":60,"simultaneous_order":["refill",1,3,5],"invalid_recipes_rejected":7})"<<"\n";
    } catch (const std::exception& e) { std::cerr<<e.what()<<'\n'; return 1; }
}
