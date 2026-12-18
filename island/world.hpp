#pragma once
#include "chl.hpp"
#include "timing.hpp"
#include "challenge.hpp"
#include <algorithm>
#include <array>
#include <cmath>
#include <numbers>
#include <sstream>

namespace island {
using chl::require;
constexpr float pi = std::numbers::pi_v<float>;
struct Rules {
    int capacity, goal, version;
    std::uint64_t tag;
    std::array<int,31> irrigate{}, refill{};
    int growth = 5 * chl::Clock::hz, interval = 6 * chl::Clock::hz;
    int cost = 1;
};

inline Rules rules(const chl::File& file, const Challenge* challenge=nullptr) {
    auto output = chl::execute(file);
    const auto water = output.returned["waterYield"], goal = output.locals["groves"];
    require(output.called == "Collect" && water >= 2 && water <= 30 && water == std::floor(water) &&
            goal >= 1 && goal <= 6 && goal == std::floor(goal), "Parametri invalizi pentru livadă.");
    Rules config{int(water), int(goal), int(file.version), file.tag};
    auto seconds = [&](const char* key, int fallback) {
        auto found=output.locals.find(key);
        if(found==output.locals.end()) return fallback;
        const auto value=found->second;
        require(value==std::floor(value) && value>=1 && value<=60,
                "Durata trebuie să fie un număr întreg între 1 și 60 de secunde.");
        return int(value)*chl::Clock::hz;
    };
    config.growth=seconds("growthSeconds",config.growth);
    config.interval=seconds("refillSeconds",config.interval);
    int plus=1;
    if(challenge) {
        challenge->validate();
        config.tag=chl::tag(std::to_string(file.tag)+" "+challenge->text());
        config.capacity=challenge->capacity;
        config.goal=challenge->goal;
        config.growth=challenge->growthSeconds*chl::Clock::hz;
        config.interval=challenge->refillSeconds*chl::Clock::hz;
        config.cost=challenge->cost;
        plus=challenge->refill;
    }
    // Validate the entire finite set of transitions before touching a save.
    // Script execution stays out of the rendering loop.
    for (int level=0;level<=config.capacity;++level) {
        for (int delta : {-config.cost,plus}) {
            auto result=chl::invoke(file,"AdjustWater",{float(level),float(config.capacity),float(delta)});
            require(result.locals.contains("unitsLeft"),"Lipsește unitsLeft din AdjustWater.");
            float value=result.locals.at("unitsLeft");
            require(value>=0 && value<=config.capacity && value==std::floor(value) &&
                    (delta<0 ? (level ? value<level : value==0) :
                               (level<config.capacity ? value>level : value==config.capacity)),
                    "AdjustWater trebuie să scadă apa la udare și să o crească la alimentare.");
            (delta<0 ? config.irrigate : config.refill)[level]=int(value);
        }
    }
    return config;
}

// Each tick has at most one refill and one harvest-ready event per bed.
struct Events {
    static constexpr int reservoir = -1;
    std::array<int,7> order{};
    int size=0;
    void add(int id) { order.at(size++)=id; }
};
enum Phase { Empty, Seed, Growing, Ripe, Harvested };
struct Plot {
    int phase = Empty, ticks = 0;
    bool operator==(const Plot&) const = default;
};

struct World {
    Rules config;
    int water, pump = 0;
    std::array<Plot, 6> plots{};
    explicit World(Rules r): config(r), water(r.capacity) {}

    int count(int phase) const {
        return std::count_if(plots.begin(), plots.end(), [phase](Plot p){ return p.phase == phase; });
    }
    bool won() const { return count(Harvested) >= config.goal; }

    Events advance() {
        Events events;
        if (won()) return events;
        if (water < config.capacity && ++pump >= config.interval) {
            pump = 0;
            water=config.refill.at(water);
            events.add(Events::reservoir);
        }
        for (int i=0;i<int(plots.size());++i) {
            auto& p=plots[i];
            if (p.phase == Growing && ++p.ticks == config.growth) {
                p.phase = Ripe;
                events.add(i);
            }
        }
        return events;
    }

    std::string action(int index) {
        auto& p = plots.at(index);
        if (won()) return "Livada este gata";
        switch (p.phase) {
            case Empty:
                p.phase = Seed;
                return "Ai plantat un puiet. Udă-l ca să crească.";
            case Seed:
                if (water<config.cost) return "Așteaptă să se umple rezervorul morii.";
                water=config.irrigate.at(water);
                p.phase = Growing;
                return "Puietul crește. Poți continua pe altă parcelă.";
            case Growing: return "Mai lasă pomul să crească.";
            case Ripe:
                p.phase = Harvested;
                return won() ? "Ai strâns recolta!" : "Ai umplut un coș cu mere.";
            default: return "Ai cules deja merele din acest pom.";
        }
    }

    std::string save() const {
        std::ostringstream stream;
        stream << "ORCHARD1 " << config.tag << ' ' << water << ' ' << pump;
        for (auto p : plots) stream << ' ' << p.phase << ' ' << p.ticks;
        auto raw = stream.str();
        return raw + " " + std::to_string(chl::tag(raw)) + "\n";
    }

    static World load(Rules r, const std::string& raw) {
        World w(r);
        std::istringstream in(raw);
        std::string ident;
        std::uint64_t script;
        require((in >> ident >> script >> w.water >> w.pump) && ident == "ORCHARD1" &&
                script == r.tag && w.water >= 0 && w.water <= r.capacity &&
                w.pump >= 0 && w.pump < r.interval && (w.water<r.capacity || w.pump==0),
                "Salvare incompatibilă.");
        for (auto& p : w.plots) {
            require((in >> p.phase >> p.ticks) && p.phase >= Empty && p.phase <= Harvested &&
                    (p.phase <= Seed ? p.ticks == 0 :
                     p.phase == Growing ? p.ticks >= 0 && p.ticks < r.growth : p.ticks == r.growth),
                    "Parcelă invalidă.");
        }
        require(w.count(Harvested) <= r.goal && w.save() == raw, "Salvare deteriorată.");
        return w;
    }
};
}
