#pragma once
#include "chl.hpp"
#include <bit>
#include <optional>
#include <ostream>

namespace chl::entry {

// A request is observable independently of movement. The immediate
// PLAYED query returned false only for the measured busy actor. The
// empty stack on the next dispatch says nothing about completion.
struct CiSiteAction {
    enum class Kind { wood,scratch,named };
    Kind kind=Kind::wood;
    Word actor=0,action=0,target=0,started=0,owner=0;
    bool queried=false,parked=false;
    Word repeated=0,reparked=0;
    Word timer=0;

    template<class Values>
    bool accepts(const Values& input,Word member,Word site,Word task,Word tick) const {
        const bool self=kind==Kind::scratch;
        return !actor && member && site && member!=site && task && tick==17 && input.size()==4 &&
               input[0].type==4 && input[0].bits==member && input[1].type==1 && input[1].bits==(self?75u:kind==Kind::named?163u:248u) &&
               input[2].type==4 && input[2].bits==(self?member:site) && input[3].type==4 && !input[3].bits;
    }
    template<class Values>
    bool begin(Values& input,Word member,Word site,Word task,Word tick) {
        if (!accepts(input,member,site,task,tick)) return false;
        actor=member;
        action=input[1].bits;
        target=input[2].bits;
        started=tick;
        owner=task;
        input.clear();
        return true;
    }
    template<class Values>
    bool poll(Values& input,Word task,Word tick) {
        if (!actor || task!=owner || input.size()!=1 || input[0].type!=4 || input[0].bits!=actor)
            return false;
        if (tick==started) {
            if (queried || kind==Kind::named) return false;
        } else {
            // Ordered busy reads only. The first two actors must reenter
            // SLEEP before another poll. The named worker owns a timer.
            if (repeated>=2 || tick!=started+repeated+1 ||
                (kind==Kind::named ? !timer : !parked || reparked!=repeated)) return false;
            ++repeated;
        }
        queried=true;
        input[0]={6,0};
        return true;
    }
    template<class Values>
    bool park(const Values& input,Word task,Word tick) {
        if (kind==Kind::named || !queried || task!=owner ||
            tick!=started+repeated || (parked ? reparked+1!=repeated : repeated!=0) ||
            input.size()!=2 ||
            input[0].type!=6 || input[0].bits || input[1].type!=2 ||
            input[1].bits!=std::bit_cast<Word>(20.f)) return false;
        reparked=repeated;
        parked=true;
        return true;
    }
    bool waiting(Word previous,Word member,Word site,Word tick) const {
        return parked && previous==owner && member==actor && target==site && started==tick;
    }
    bool waiting_again(Word tick) const {
        return parked && reparked && repeated==reparked && tick==started+reparked;
    }
    // Only the named worker sets a separate 20-second timer. It is
    // independent of PLAYED and cannot establish action completion.
    template<class Values>
    bool arm(Values& input,Word handle,Word task,Word tick) {
        if (kind!=Kind::named || !actor || timer || task!=owner || tick!=started ||
            !handle || handle==actor || handle==target || input.size()!=2 ||
            input[0].type!=4 || input[0].bits!=handle ||
            input[1].type!=2 || input[1].bits!=std::bit_cast<Word>(20.f)) return false;
        timer=handle;
        input.clear();
        return true;
    }
    std::optional<Word> remaining(Word handle,Word task,Word tick) const {
        if (!timer || handle!=timer || task!=owner || tick<started || tick-started>40)
            return std::nullopt;
        return std::bit_cast<Word>(float(20000-100*(tick-started))*.001f);
    }
    void describe(std::ostream& out) const {
        if (!actor) return;
        out << "{\"actor\":" << actor << ",\"action\":" << action
            << ",\"target\":" << target << ",\"started\":" << started;
        if (queried) out << ",\"completed\":false";
        out << '}';
    }
};

} // namespace chl::entry
