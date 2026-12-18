#pragma once
#include "chl.hpp"
#include "entry_objects.hpp"
#include "ci_worker_watch.hpp"
#include "ci_site_retry.hpp"
#include "ci_offset_loop.hpp"
#include "ci_recipient_retry.hpp"
#include "script_state.hpp"
#include <charconv>
#include <deque>
#include <sstream>

namespace chl::entry {
// This interpreter makes progress only on typed operations it understands.
// It never loads an external library, fakes SYS results or invokes the graphical host.
struct Frame {
    const Script& script;
    Word pc;
    Word handler = 0, resume = 0, outer_handler = 0, loop_start = 0, iterations = 0;
    Word started = 0, retry_pc = 0, deadline = 0, condition_turn = 0;
    Word speaker_turn=0;
    std::size_t wait_index = 0;
    Word marker_workers = 0, marker_siblings = 0;
    Word marker_retries = 0, marker_parent = 0, marker_dispatch = 0, marker_writer = 0;
    Word companion_child = 0;
    Word town_first_pc=0, town_first_marker=0, town_second_pc=0;
    Word opening_first_pc=0, opening_starts=0, home_child=0, timer_child=0;
    Word opening_retry_turn=0,site_retry=0;
    CiWorkerWatch worker_watch;
    Word opening_worker=0,watch_signal=0,watch_member=0;
    bool town_worker=false,selection_worker=false;
    Word link_stride=0;
    Word abode_start=0,abode_town=0;
    Word transferred_companion = 0, transferred_marker = 0;
    Word transfer_pause_pc = 0;
    bool transfer_block=false, opening_guard=false;
    bool countdown=false;
    bool can_chain_pause=false;
    bool chained_pause=false;
    Word later_returns=0;
    bool relative_timer=false;
    Word relative_turn=0, follow_start=0;
    bool relative_argument=false;
    bool relative_follower=false;
    Word follower_limit=0, follower_guard=0, relative_guard=0;
    Word primary_pc=0,primary_marker=0;
    Word recipient_reads=0;
    bool placed_argument=false;
    Word placed_call=0, placed_task=0, placed_at=0, placed_pause=0, placed_checked=0, placed_dispatch=0;
    Word search_at=0, search_marker=0, search_target=0, skipped_at=0;
    Word cycle_pause=0, cycle_at=0;
    Word animation_load=0, animation_id=0, animation_clip=0, animation_repeats=0;
    bool listener=false,welcome=false;
    std::array<Word,2> poll_flags{};
    Word reference = 0, offset_bits = 0;
    LocalQuery local_query = LocalQuery::none;
    Word point_slot=0, array_base=0, marker_placements=0;
    Word dojo_pc=0;
    bool owns_direct=false;
    bool placing_markers=false,offset_placements=false;
    std::vector<Value> locals, stack;
    explicit Frame(const Script& s): script(s), pc(s.start), locals(s.locals.size()) {}
};

// Only the two measured task headers. Both consume the typed arguments
// in declaration order, then yield before any task-specific operation.
inline bool town_worker_header(const File& file,const Script& child,bool second) {
    const Word count=second ? 11 : 2;
    const auto at=child.start;
    const auto pause=at+1+count+(second?2:0);
    if (child.kind!=1 || child.parameters!=count || child.locals.size()!=count+unsigned(second) ||
        pause>=file.code.size() || file.code[at].op!=Except || file.code[at].mode!=1 ||
        file.code[at].type!=1 || file.code[at].arg<=pause)
        return false;
    auto is=[&](Word pc,Word op,Word mode,Word type,Word arg) {
        const auto& ins=file.code[pc];
        return ins.op==op && ins.mode==mode && ins.type==type && ins.arg==arg;
    };
    for (Word i=0;i<child.locals.size();++i)
        if (child.locals[i]=="LHVMA") return false;
    for (Word i=1;i<=count;++i)
        if (!is(at+i,Pop,2,2,child.globals+i)) return false;
    if (second && (!is(pause-2,Push,1,2,0) || !is(pause-1,Pop,2,2,child.globals+count+1))) return false;
    return is(pause,EndExcept,2,1,0);
}

// Both opening workers bind three typed arguments before their first
// yield. The shared worker also clears seven ordinary scalar locals.
inline bool opening_worker_header(const File& file,const Script& child,bool shared) {
    const Word count=shared ? 10u : 3u;
    const auto at=child.start;
    const auto pause=at+4+2*(count-3);
    if (child.kind!=1 || child.parameters!=3 || child.locals.size()!=count ||
        pause>=file.code.size() || file.code[at].op!=Except || file.code[at].mode!=1 ||
        file.code[at].type!=1 || file.code[at].arg<=pause || file.code[at].arg>=file.code.size())
        return false;
    auto is=[&](Word pc,Word op,Word mode,Word type,Word arg) {
        const auto& ins=file.code[pc];
        return ins.op==op && ins.mode==mode && ins.type==type && ins.arg==arg;
    };
    for (Word i=0;i<count;++i) {
        if (child.locals[i]=="LHVMA") return false;
        const Word pop=i<3 ? at+1+i : at+5+2*(i-3);
        if (!is(pop,Pop,2,2,child.globals+i+1) || (i>=3 && !is(pop-1,Push,1,2,0))) return false;
    }
    return is(pause,EndExcept,2,1,0) && is(file.code[at].arg,IterExcept,1,1,0);
}

// Only the single-argument worker seen after the distance command.
// Its reference is bound before the first yield, on the same update.
inline bool home_worker_header(const File& file,const Script& child) {
    const auto at=child.start;
    if (child.kind!=1 || child.parameters!=1 || child.locals.size()!=1 ||
        child.locals[0]=="LHVMA" || at+3>=file.code.size()) return false;
    auto match=[&](Word pc,Word op,Word mode,Word type,Word arg) {
        const auto& ins=file.code[pc];
        return ins.op==op && ins.mode==mode && ins.type==type && ins.arg==arg;
    };
    const Word handler=file.code[at].arg;
    return handler>at+2 && handler<file.code.size() && match(at,Except,1,1,handler) &&
           match(at+1,Pop,2,2,child.globals+1) && match(at+2,EndExcept,2,1,0) &&
           match(handler,IterExcept,1,1,0);
}

// Validate all three starts before queuing the first. These sources
// are ordinary locals of one caller, not global or numeric handles.
template<class Definitions>
inline const char* opening_start_block(const File& file,const Frame& frame,const Definitions& definitions,
                                      const std::array<Word,5>& handles) {
    const Word batch=frame.opening_starts;
    const Word first=batch ? frame.opening_first_pc : frame.pc;
    if (batch>=3 || frame.pc!=first+4*batch || frame.script.kind!=1 ||
        first<frame.script.start+4 || first+8>=frame.handler || first+8>=file.code.size())
        return "opening_start_sequence";
    const auto& action=file.code[first-4];
    if (action.op!=Sys || action.mode!=1 || action.type || action.arg!=68)
        return "opening_start_sequence";
    auto slot=[&](Word pc,Word expected) {
        const auto& op=file.code[pc];
        const float value=std::bit_cast<float>(op.arg);
        if (op.op!=Push || op.mode!=2 || op.type!=7 ||
            !(value>frame.script.globals && value<=frame.script.globals+frame.locals.size()) ||
            std::trunc(value)!=value) return false;
        const auto i=Word(value)-frame.script.globals-1;
        return frame.script.locals[i]!="LHVMA" && frame.locals[i].type==4 && frame.locals[i].bits==expected;
    };
    for (Word i=0;i<3;++i) {
        const auto& call=file.code[first+4*i];
        if (call.op!=Call || call.mode!=2 || call.type!=1 || call.arg==frame.script.id ||
            !definitions.contains(call.arg) || (i==2 && call.arg!=file.code[first+4].arg) ||
            !opening_worker_header(file,*definitions.at(call.arg),i!=0)) return "opening_start_target";
        if (!slot(first-3+i,handles[i])) return "opening_start_source";
    }
    for (Word i=0;i<2;++i) {
        const Word at=first+4*i+1;
        const auto& scalar=file.code[at+2];
        if (file.code[at].arg!=file.code[first-3+i].arg || !slot(at,handles[i]) ||
            !slot(at+1,handles[3+i]) || scalar.op!=Push || scalar.mode!=1 || scalar.type!=2 ||
            scalar.arg!=std::bit_cast<Word>(float(i+1))) return "opening_start_source";
    }
    const auto& stack=frame.stack;
    if (stack.size()!=3) return "opening_start_arguments";
    for (Word i=0;i<3;++i) {
        if (batch && i==2) {
            if (stack[i].type!=2 || stack[i].bits!=std::bit_cast<Word>(float(batch)))
                return "opening_start_arguments";
        } else if (stack[i].type!=4 || stack[i].bits!=handles[batch ? batch-1+3*i : i])
            return "opening_start_arguments";
    }
    return nullptr;
}

// On the first wake a follower may test an empty slot and two scalar
// flags. Check all operations of the guard before admitting the cast. The
// unselected body remains outside the supported path.
inline Word empty_follower_guard(const File& file,const Frame& frame) {
    const Word at=frame.pc;
    if (!at || at+10>=frame.handler || frame.handler>=file.code.size() ||
        frame.stack.size()!=1 || frame.stack[0].type!=2 || frame.stack[0].bits) return 0;
    auto is=[&](Word pc,Word op,Word type,Word arg=0) {
        const auto& i=file.code[pc];
        return i.op==op && i.mode==1 && i.type==type && i.arg==arg;
    };
    auto variable=[&](Word pc) {
        const auto& i=file.code[pc];
        if (i.op!=Push || i.mode!=2 || i.type!=7) return false;
        const auto slot=std::bit_cast<float>(i.arg);
        return slot>=1 && slot<=frame.script.globals+frame.locals.size() && std::trunc(slot)==slot;
    };
    auto flag=[&](Word pc) {
        return variable(pc) && is(pc+1,Push,2,std::bit_cast<Word>(1.f)) &&
               is(pc+2,Eq,2) && is(pc+3,And,1);
    };
    const auto& branch=file.code[at+10];
    if (!variable(at-1) || !is(at,Cast,4) || !is(at+1,Sys,0,249) ||
        !flag(at+2) || !flag(at+6) || branch.op!=Jz || branch.mode!=2 || branch.type!=1 ||
        branch.arg<=at+10 || branch.arg>frame.handler-5 ||
        !is(branch.arg,Push,2,std::bit_cast<Word>(.1f)) || !is(branch.arg+1,Sleep,2) ||
        !is(branch.arg+2,Jz,1,branch.arg)) return 0;
    return branch.arg;
}

// A child which has reached its marker can suspend under two handlers.
// Validate the full path taken on retry before yielding. The alternative
// (a nonzero global) is not an observed cancellation path.
inline bool transfer_handler(const File& file,const Frame& frame) {
    const auto at=frame.handler, end=frame.outer_handler;
    if (at>=end || end>=file.code.size()) return false;
    auto is=[&](Word pc,Word op,Word type,Word arg=0) {
        if (pc>=end) return false;
        const auto& i=file.code[pc];
        return i.op==op && i.mode==1 && i.type==type && i.arg==arg;
    };
    if (is(at,Push,1,7) && is(at+1,Pop,1)) return is(at+2,IterExcept,1);
    auto reference=[&](Word pc) {
        const auto& i=file.code[pc];
        return i.op==Push && i.mode==2 && i.type==7 ? std::bit_cast<float>(i.arg) : 0.f;
    };
    const float slot=reference(at);
    if (!(slot>=1 && slot<=frame.script.globals && std::trunc(slot)==slot) ||
        at+3>=end || !is(at+1,Push,2) || !is(at+2,Ne,2)) return false;
    const auto& jump=file.code[at+3];
    const auto target=jump.arg;
    if (jump.op!=Jz || jump.mode!=2 || jump.type!=1 || target<=at+3 || target>=end) return false;
    if (is(target,IterExcept,1)) return true;
    // The instrumented control reads the third argument on each retry.
    return target+5<end && reference(target)==frame.script.globals+3 &&
           is(target+1,Sys,0,20) && is(target+2,Pop,3) && is(target+3,Pop,3) &&
           is(target+4,Pop,3) && is(target+5,IterExcept,1);
}

// CHL 8 stores an integral base and displacement as two binary32 words.
// Never let an indexed write run into the next named slot or a local.
inline Word reference_slot(const File& file,const Frame& frame,Word base,Word displacement,
                           LocalQuery direct=LocalQuery::none) {
    const float ref=std::bit_cast<float>(base), offset=std::bit_cast<float>(displacement);
    const Word globals=frame.script.globals;
    if (!(ref>=1 && ref<=globals+frame.locals.size() && std::trunc(ref)==ref &&
          offset>=0 && offset<=18 && std::trunc(offset)==offset) || std::signbit(offset)) return 0;
    const auto index=static_cast<Word>(ref);
    if (index>globals) {
        const auto local=index-globals-1;
        const auto& names=frame.script.locals;
        if (names[local]=="LHVMA") return 0;
        const auto span=std::find_if(names.begin()+local+1,names.end(),
                                     [](const auto& name){return name!="LHVMA";})-(names.begin()+local);
        if (frame.offset_placements && index==frame.array_base)
            return span==4 && offset<4 && offset==frame.iterations ? index+frame.iterations : 0;
        if (frame.placing_markers && index==frame.array_base+14)
            return span==14 && offset<14 && offset==frame.iterations ? index+frame.iterations : 0;
        if (direct==LocalQuery::indexed)
            return span==10 && offset<10 ? index+static_cast<Word>(offset) : 0;
        if (direct==LocalQuery::marker_array)
            return (span==3 || span==5) && offset<span ? index+static_cast<Word>(offset) : 0;
        if (direct==LocalQuery::relative_marker)
            return (span==1 || span==3 || span==14) && offset<span ? index+static_cast<Word>(offset) : 0;
        return span==1 && !offset && (frame.outer_handler ||
            ((direct==LocalQuery::animated || direct==LocalQuery::placement) && index==globals+1) ||
            direct==LocalQuery::marker_placement || direct==LocalQuery::companion || direct==LocalQuery::town_id ||
            direct==LocalQuery::create_town || direct==LocalQuery::companion_subtype ||
            direct==LocalQuery::islander || direct==LocalQuery::ci_feature || direct==LocalQuery::highlight ||
            direct==LocalQuery::point || direct==LocalQuery::radius || direct==LocalQuery::pier ||
            direct==LocalQuery::stadium) ? index : 0;
    }
    if (index+offset>globals || file.global_continuation.at(index-1)) return 0;
    for (Word i=0;i<static_cast<Word>(offset);++i)
        if (!file.global_continuation.at(index+i)) return 0;
    return index+static_cast<Word>(offset);
}

// The first town worker tested an initially empty global. Its forward
// branch creates one building and attaches it before any possible yield.
// Verify both the reference source and the whole assignment in advance.
inline bool abode_assignment(const File& file,Frame& frame,const std::vector<Value>& globals,
                             const ObjectTable& objects,Word update) {
    const auto at=frame.pc,h=file.code[at].arg,g=frame.script.globals;
    if (file.version!=8 || !frame.town_worker || frame.abode_start || frame.retry_pc ||
        frame.array_base || frame.reference || frame.resume || !frame.started ||
        frame.started+1!=update || at!=frame.script.start+4 ||
        !town_worker_header(file,frame.script,false) || h>=frame.handler ||
        frame.handler>=file.code.size() || (h!=at+51 && h!=at+33 && h!=at+37)) return false;
    auto is=[&](Word pc,Word op,Word mode,Word type,Word arg=0) {
        const auto& i=file.code[pc];
        return i.op==op && i.mode==mode && i.type==type && i.arg==arg;
    };
    auto index=[](Word i){return std::bit_cast<Word>(float(i));};
    const Word raw=file.code[at+1].arg;
    const auto site=reference_slot(file,frame,raw,0);
    const bool loop=h==at+51;
    const bool timed=h==at+37;
    const Word p=at+(loop ? 23 : 8);
    if (!site || site>g || globals[site-1].type!=2 || globals[site-1].bits ||
        !is(at+1,Push,2,7,raw) || !is(at+2,Cast,1,4) || !is(at+3,Sys,1,0,249) ||
        !is(at+4,Jz,2,1,p-2) || !is(p-3,Jmp,2,1,p+23) ||
        !is(p-2,Push,1,6,1) || !is(p-1,Jz,2,1,p+23+Word(loop || timed))) return false;
    if (loop || timed) {
        if (site>=g || globals[site].type!=2 || globals[site].bits ||
            file.global_continuation.at(site) || h+(loop?11:5)>=frame.handler ||
            !is(p+23,Jmp,2,1,p+24) || !is(p+24,Push,1,2,index(1)) ||
            !is(p+25,Sleep,1,2) || !is(p+26,Jz,1,1,p+24) ||
            !is(h,Push,2,7,index(site+1)) || !is(h+1,Push,1,2,index(1)) || !is(h+2,Eq,1,2) ||
            !is(h+3,Jz,2,1,h+(loop?11:5)) || !is(h+(loop?11:5),IterExcept,1,1)) return false;
        if (loop ? !is(p+27,Jmp,1,1,at+1) :
            (!is(p+27,EndExcept,1,1) || !is(p+28,Jmp,2,1,h+6) || !is(h+4,Jmp,2,1,h+5)))
            return false;
    } else if (!is(p+23,EndExcept,1,1) || !is(p+24,Jmp,2,1,h+1) ||
               !is(h,IterExcept,1,1)) return false;
    const auto source=file.code[p+19].arg;
    if (!is(p,Push,1,2) || !is(p+1,Push,1,7,raw) || !is(p+2,OffsetPush,2,7) || !is(p+3,Pop,1,1) ||
        !is(p+4,Push,1,1,2) || !is(p+5,Push,1,1,42) || !is(p+6,Push,2,7,index(g+1)) ||
        !is(p+7,Sys,1,0,20) || !is(p+8,Sys,1,0,24) || !is(p+9,OffsetPop,2,2) ||
        !is(p+10,Push,1,1,1) || !is(p+11,Push,2,7,raw) || !is(p+12,Dup,0,0,1) ||
        !is(p+13,Dup,0,0,1) || !is(p+14,Sys,1,2,18) || !is(p+15,Pop,1,1) ||
        !is(p+16,Push,1,2,std::bit_cast<Word>(.3f)) || !is(p+17,Sys,1,2,19) ||
        !is(p+18,Push,2,7,raw) || !is(p+19,Push,2,7,source) || !is(p+20,Push,1,6) ||
        !is(p+21,Sys,1,0,34) || !is(p+22,Pop,1,4)) return false;
    // The alternate target is confined to the straight-line control.
    const bool alternate=!loop && !timed && source==index(site+2) && site+2<=g &&
        !file.global_continuation.at(site+1);
    if (!alternate && source!=index(g+2)) return false;
    const auto& town=alternate ? globals[site+1] : frame.locals[1];
    if (town.type!=4 || frame.locals[0].type!=4 || frame.locals[1].type!=4 ||
        !objects.abode_source(frame.locals[0].bits,frame.locals[1].bits,town.bits,alternate))
        return false;
    frame.abode_start=p;
    frame.abode_town=town.bits;
    return true;
}

// These two statements preserve the setting on each independently
// retained creature. Reject another source, setter or literal up front.
inline bool watch_pairs(const File& file,const Frame& frame,Word p,bool reread) {
    auto is=[&](Word pc,Word op,Word type,Word arg=0,Word mode=1) {
        const auto& i=file.code.at(pc);
        return i.op==op && i.mode==mode && i.type==type && i.arg==arg;
    };
    if (p+(reread?24:16)>frame.handler) return false;
    const Word local=std::bit_cast<Word>(float(frame.script.globals+1));
    for (Word key:{32u,35u}) {
        if (!is(p,Push,1,key) || !is(p+1,Push,7,local,2) || !is(p+2,Dup,0,1,0) || !is(p+3,Dup,0,1,0) ||
            !is(p+4,Sys,2,18) || !is(p+5,Pop,1) || !is(p+6,Push,2,ObjectTable::initial_stage_bits(key)) ||
            !is(p+7,Sys,2,19)) return false;
        p+=8;
    }
    if (reread) for (Word key:{32u,35u}) {
        if (!is(p,Push,1,key) || !is(p+1,Push,7,local,2) || !is(p+2,Sys,0,18) || !is(p+3,Pop,1))
            return false;
        p+=4;
    }
    return true;
}

// Only the small clock control terminates both shared children and the
// home child in the same dispatch. Check all three bodies before assigning
// a deadline to their older sibling.
inline bool watch_readback(const File& file,const Frame& frame,bool home) {
    const auto& child=frame.script;
    const auto g=child.globals;
    const Word at=child.start+(home?3:19),end=frame.handler;
    if (frame.resume!=at || frame.pc!=end || frame.outer_handler || frame.started!=16 ||
        end>=file.code.size() || end+1>=file.code.size()) return false;
    auto is=[&](Word pc,Word op,Word type,Word arg=0,Word mode=1) {
        const auto& i=file.code.at(pc);
        return i.op==op && i.mode==mode && i.type==type && i.arg==arg;
    };
    auto ref=[&](Word pc,Word local){return is(pc,Push,7,std::bit_cast<Word>(float(g+local)),2);};
    if (!is(end-2,EndExcept,1) || !is(end-1,Jmp,1,end+1,2) || !is(end+1,End,0,0,0)) return false;
    if (home) return end==at+5 && ref(at,1) && is(at+1,Sys,0,213) && is(at+2,Pop,1);
    const bool pairs=end==at+48;
    if ((pairs && !watch_pairs(file,frame,at+3,true)) || (!pairs && end!=at+24) ||
        !ref(at,1) || !is(at+1,Sys,0,163) || !is(at+2,Pop,1)) return false;
    for (Word i=0;i<2;++i) {
        const Word p=end-21+i*7;
        if (!ref(p,3) || !is(p+1,Push,2,std::bit_cast<Word>(float(i+1))) || !is(p+2,Eq,2) ||
            !is(p+3,Jz,1,p+7,2) || !ref(p+4,1) || !is(p+5,Sys,0,213+i) || !is(p+6,Pop,1))
            return false;
    }
    return ref(end-7,2) && is(end-6,Sys,0,20) && is(end-5,Pop,3) && is(end-4,Pop,3) && is(end-3,Pop,3);
}

// Both opening observers install a nested guard after the first yield.
// Only the initial park of the long loop and the fully measured small
// group have an established scheduling order.
inline Word opening_watch(const File& file,const Frame& frame,const std::vector<Value>& globals,
                          const ObjectTable& objects,Word task) {
    const Word at=frame.pc,h=file.code[at].arg,g=frame.script.globals;
    const bool shared=frame.opening_worker>1;
    auto is=[&](Word pc,Word op,Word type,Word arg=0,Word mode=1) {
        const auto& i=file.code.at(pc);
        return i.op==op && i.mode==mode && i.type==type && i.arg==arg;
    };
    auto index=[](Word i){return std::bit_cast<Word>(float(i));};
    auto ref=[&](Word pc,Word slot){return is(pc,Push,7,index(slot),2);};
    auto clear=[&](Word slot) {
        return slot && slot<=g && !file.global_continuation.at(slot-1) &&
               globals.at(slot-1).type==2 && !globals.at(slot-1).bits;
    };
    if (file.version!=8 || frame.started!=16 || at!=frame.script.start+(shared?19:5) ||
        frame.retry_pc || frame.reference || frame.handler>=file.code.size() ||
        h<at+6 || h+5>=frame.handler || !opening_worker_header(file,frame.script,shared) ||
        !objects.opening_observer(frame.opening_worker,frame.locals)) return 0;
    const Word signal=reference_slot(file,frame,file.code[h].arg,0);
    if (!clear(signal) || !ref(h,signal) || !is(h+1,Push,2,index(1)) || !is(h+2,Eq,2)) return 0;
    if (!shared && (!is(at+1,Push,2,index(1)) || !is(at+2,Sleep,2) || !is(at+3,Jz,1,at+1))) return 0;
    if (h==at+6) {
        if (shared || signal!=g || h+20!=frame.handler || !is(at+4,EndExcept,1) ||
            !is(at+5,Jmp,1,h+6,2) || !is(h+3,Jz,1,h+5,2) || !is(h+4,Jmp,1,h+5,2) ||
            !is(h+5,IterExcept,1)) return 0;
        for (Word i=0;i<3;++i) {
            const Word p=h+6+i*4;
            if (!is(p,Push,1,1) || !ref(p+1,g+i+1) || !is(p+2,Sys,0,18) || !is(p+3,Pop,1)) return 0;
        }
        return is(h+18,EndExcept,1) && is(h+19,Jmp,1,h+21,2) ? signal : 0;
    }
    if (h+14!=frame.handler || !is(h-1,Jmp,1,at+1) || !is(h+3,Jz,1,h+11,2) ||
        !is(h+4,Push,6) || !is(h+5,Sys,0,29) || !is(h+6,Sys,0,123) ||
        !is(h+7,Sys,0,115) || !is(h+8,Sys,0,28) || !is(h+9,BreakExcept,1) ||
        !is(h+10,Jmp,1,h+12,2) || !is(h+11,IterExcept,1) || !is(h+12,EndExcept,1) ||
        !is(h+13,Jmp,1,h+15,2)) return 0;
    if (!shared) return signal;
    const bool second=frame.opening_worker==3;
    if (signal<=3 || signal+3>g || at+218>=h || !clear(signal-3) || !clear(signal+3) ||
        file.global_continuation.at(signal-3) || globals[signal-3].type!=2 ||
        globals[signal-3].bits!=index(unsigned(second)) || (second && !objects.wood_pending(task-1)))
        return 0;
    const Word site=signal-1;
    if (globals[site-1].type!=4 || !objects.watched_site(task,globals[site-1].bits,false)) return 0;
    auto test=[&](Word i,Word slot,Word value) {
        return ref(at+i,slot) && is(at+i+1,Push,2,index(value)) && is(at+i+2,Eq,2);
    };
    auto target=[&](Word i,Word slot) {
        return is(at+i,Push,2) && is(at+i+1,Push,7,index(slot)) &&
               is(at+i+2,OffsetPush,7,0,2) && is(at+i+3,Pop,1);
    };
    auto store=[&](Word i){return is(at+i,OffsetPop,2,0,2);};
    auto fire=[&](Word i,Word slot) {
        return ref(at+i,slot) && is(at+i+1,Sys,0,163) && is(at+i+2,Jz,1,at+i+34,2);
    };
    // Empty pile, no active fires. The other arms remain unverified.
    if (!test(1,signal+3,1) || !test(4,signal+3,3) || !is(at+7,Or,1) ||
        !is(at+8,Jz,1,at+10,2) || !is(at+9,Jmp,1,file.code[at+9].arg,2) ||
        !test(10,signal-3,0) || !is(at+13,Jz,1,file.code[at+9].arg+1,2) ||
        file.code[at+9].arg<=at+174 || file.code[at+9].arg>=h-1 ||
        !target(14,g+10) || !is(at+18,Push,2) || !store(19) || !target(20,g+8) ||
        !is(at+24,Push,1,1) || !ref(at+25,site) || !is(at+26,Sys,0,18) || !store(27) ||
        !target(28,g+4) || !ref(at+32,site) || !is(at+33,Sys,0,485) || !store(34) ||
        !ref(at+35,g+4) || !is(at+36,Cast,4) || !is(at+37,Sys,0,249) ||
        !is(at+38,Jz,1,at+48,2) || !is(at+48,Push,6,1) || !is(at+49,Jz,1,at+57,2) ||
        !target(50,g+7) || !is(at+54,Push,2) || !store(55) || !is(at+56,Jmp,1,at+57,2) ||
        !fire(57,g+1) || !fire(91,site) || !fire(125,g+4) ||
        !ref(at+159,g+4) || !is(at+160,Cast,4) || !is(at+161,Sys,0,249) || !is(at+162,Not,1) ||
        !test(163,signal-2,0) || !is(at+166,And,1) || !is(at+167,Jz,1,at+218,2) ||
        !target(168,signal-2) || !is(at+172,Push,2,index(1)) || !store(173) ||
        !watch_pairs(file,frame,at+174,false) || !ref(at+190,g+1) || !is(at+191,Push,1,248) ||
        !ref(at+192,site) || !is(at+193,Push,4) || !is(at+194,Sys,0,72)) return 0;
    // First request, immediate PLAYED and the initial park of the
    // OR-with-SLEEP expression. No later retry has been established.
    if (!ref(at+195,g+1) || !is(at+196,Sys,0,61) || !is(at+197,Push,2,index(20)) ||
        !is(at+198,Sleep,2) || !is(at+199,Or,1) || !is(at+200,Jz,1,at+195)) return 0;
    if (second) {
        // The first actor already claimed the job. The second can test
        // distance only when the quantity and assignment guard permit it.
        auto amount=[&](Word p,Word limit) {
            return ref(at+p,g+7) && is(at+p+1,Push,2,index(limit)) && is(at+p+2,Lt,2);
        };
        if (at+301>=h || !amount(218,400) || !ref(at+221,g+7) || !is(at+222,Push,2) ||
            !is(at+223,Ge,2) || !is(at+224,And,1) || !test(225,signal-2,0) || !is(at+228,And,1) ||
            !is(at+229,Jz,1,at+273,2) || !test(273,signal-2,1) || !amount(276,100) ||
            !is(at+279,And,1) || !ref(at+280,g+1) || !is(at+281,Sys,0,20) ||
            !ref(at+282,site) || !is(at+283,Sys,0,20) || !is(at+284,Sys,0,22) ||
            !is(at+285,Push,2,index(100)) || !is(at+286,Lt,2) || !is(at+287,And,1) ||
            !is(at+288,Jz,1,at+301,2) || !ref(at+289,g+1) || !is(at+290,Push,1,75) ||
            !ref(at+291,g+1) || !is(at+292,Push,4) || !is(at+293,Sys,0,72) ||
            !ref(at+294,g+1) || !is(at+295,Sys,0,61) || !is(at+296,Push,2,index(20)) ||
            !is(at+297,Sleep,2) || !is(at+298,Or,1) || !is(at+299,Jz,1,at+294)) return 0;
    }
    return signal;
}

// The readback controls query all ten buildings, yield and repeat.
// Their membership check asks for any abode, without an exact match.
inline bool selection_readback(const File& file,const Frame& frame,Word at,Word first) {
    const bool cast=at+415==frame.handler;
    const bool pile=cast || at+397==frame.handler;
    if (at+375!=frame.handler && !pile) return false;
    if (pile && (first!=5 || at!=frame.script.start+185)) return false;
    auto match=[&](Word op,Word type,Word arg=0,Word mode=1) {
        const auto& i=file.code.at(at++);
        return i.op==op && i.mode==mode && i.type==type && i.arg==arg;
    };
    auto ref=[&](Word slot){return match(Push,7,std::bit_cast<Word>(float(slot)),2);};
    for (unsigned pass=0;pass<2;++pass) {
        if (pass && !match(EndExcept,1,0,2)) return false;
        if (pile) {
            if (!match(Push,1,1) || !ref(1) || !match(Sys,0,18) || !match(Pop,1)) return false;
            if (cast && (!ref(1) || !match(Sys,0,485) || !match(Cast,4) || !match(Sys,0,249) ||
                !match(Pop,1) || !ref(1) || !match(Sys,0,485) || !match(Sys,0,163) || !match(Pop,1)))
                return false;
            if (!ref(1) || !match(Sys,0,485) || !match(Sys,0,249) || !match(Pop,1) ||
                !ref(1) || !match(Sys,0,163) || !match(Pop,1)) return false;
        }
        for (Word n=first;n<first+10;++n) {
            for (Word call:{249u,213u,214u})
                if (!ref(n) || !match(Sys,0,call) || !match(Pop,1)) return false;
            if (!ref(n) || !match(Sys,0,20) || !match(Pop,3) || !match(Pop,3) || !match(Pop,3) ||
                !match(Push,1,1) || !ref(n) || !match(Sys,0,18) || !match(Pop,1)) return false;
        }
        if (!match(Push,1,10) || !ref(frame.script.globals+11) || !match(Push,2) ||
            !match(Push,6) || !match(Sys,0,368) || !match(Pop,4)) return false;
    }
    return match(EndExcept,1) && match(Jmp,1,frame.handler+1,2);
}

// The second town worker retained ten markers and a distinct town.
// Validate all ten destinations and both subtype filters before the
// first lookup can allocate a handle.
inline Word selection_stride(const File& file,const Frame& frame,const std::vector<Value>& globals,
                             ObjectTable& objects,Word update,Word task) {
    const auto at=frame.script.start+15,g=frame.script.globals;
    if (file.version!=8 || !frame.selection_worker || !frame.started || update!=frame.started+1 ||
        frame.pc!=at+10 || !frame.reference || frame.outer_handler || frame.resume ||
        !town_worker_header(file,frame.script,true) || frame.handler>=file.code.size() ||
        at+120>=frame.handler || frame.locals[11].type!=2 || frame.locals[11].bits)
        return 0;
    auto is=[&](Word pc,Word op,Word type,Word arg=0,Word mode=1) {
        const auto& i=file.code[pc];
        return i.op==op && i.mode==mode && i.type==type && i.arg==arg;
    };
    auto index=[](Word i){return std::bit_cast<Word>(float(i));};
    const Word first=reference_slot(file,frame,frame.reference,0);
    const Word stride=is(at+12,Push,7,frame.reference,2) ? 17 : 12;
    if (!first || first+9>g || at+10*stride>=frame.handler) return 0;
    for (Word i=0;i<10;++i) {
        const Word p=at+stride*i,slot=first+i;
        if (file.global_continuation.at(slot-1) || globals[slot-1].type!=2 || globals[slot-1].bits ||
            !is(p,Push,2) || !is(p+1,Push,7,index(slot)) || !is(p+2,OffsetPush,7,0,2) ||
            !is(p+3,Pop,1) || !is(p+4,Push,1,2) || !is(p+5,Push,1,(i==3 || i==8)?58:5000) ||
            !is(p+6,Push,7,index(g+1+i),2) || !is(p+7,Sys,0,20) ||
            !is(p+8,Push,2,index(10)) || !is(p+9,Push,6) ||
            !is(p+10,Sys,0,48) || !is(p+11,OffsetPop,2,0,2)) return 0;
        if (stride==17 && (!is(p+12,Push,7,index(slot),2) || !is(p+13,Push,7,index(g+11),2) ||
            !is(p+14,Push,6) || !is(p+15,Sys,0,34) || !is(p+16,Pop,4))) return 0;
    }
    const Word after=at+10*stride;
    const bool waiting=is(after,Except,1,file.code[after].arg);
    const bool control=!waiting || file.code[after].arg==after+6;
    if ((waiting && stride!=17) ||
        (control && !selection_readback(file,frame,after+(waiting?12:0),first))) return 0;
    return objects.prepare_links(frame.locals,task,stride==17,control) ? stride : 0;
}

inline bool selection_wait(const File& file,const Frame& frame,const std::vector<Value>& globals) {
    const auto at=frame.pc,h=file.code[at].arg;
    if (frame.link_stride!=17 || at!=frame.script.start+185 || frame.retry_pc ||
        frame.reference || frame.handler>=file.code.size() || h<at+6 ||
        h+5>=frame.handler || frame.started==0) return false;
    auto is=[&](Word pc,Word op,Word type,Word arg=0,Word mode=1) {
        const auto& i=file.code[pc];
        return i.op==op && i.mode==mode && i.type==type && i.arg==arg;
    };
    const auto signal=reference_slot(file,frame,file.code[h].arg,0);
    const auto first=reference_slot(file,frame,file.code[frame.script.start+16].arg,0);
    if (!signal || signal+1!=first || signal>frame.script.globals ||
        globals[signal-1].type!=2 || globals[signal-1].bits ||
        !is(at+1,Push,2,std::bit_cast<Word>(2.f)) || !is(at+2,Sleep,2) || !is(at+3,Jz,1,at+1) ||
        !is(h,Push,7,file.code[h].arg,2) || !is(h+1,Push,2,std::bit_cast<Word>(1.f)) ||
        !is(h+2,Eq,2)) return false;
    if (h==at+6)
        return is(at+4,EndExcept,1) && is(at+5,Jmp,1,h+6,2) && is(h+3,Jz,1,h+5,2) &&
               is(h+4,Jmp,1,h+5,2) && is(h+5,IterExcept,1);
    // Only the initial park has been observed with a larger task group.
    return h+11<frame.handler && is(h-1,Jmp,1,at+1) && is(h+3,Jz,1,h+11,2) &&
           is(h+11,IterExcept,1);
}

// Only the measured stadium/dojo pair. Check every slot and the placement
// of the distinct fire switch before dispatching the first radius query.
inline bool isle_group(const File& file,Frame& frame,const std::vector<Value>& globals,
                       ObjectTable& objects,Word task) {
    if (frame.pc<=frame.script.start || frame.pc+27>=frame.handler || frame.handler>=file.code.size() ||
        frame.script.parameters || frame.script.kind!=1 || frame.outer_handler || frame.resume ||
        frame.reference || frame.retry_pc || frame.dojo_pc) return false;
    const auto at=frame.pc-1;
    auto is=[&](Word i,Word op,Word type,Word arg=0,Word mode=1) {
        const auto& ins=file.code[at+i];
        return ins.op==op && ins.mode==mode && ins.type==type && ins.arg==arg;
    };
    auto arg=[&](Word i){return file.code[at+i].arg;};
    auto lhs=[&](Word i) {
        return is(i,Push,2) && is(i+1,Push,7,arg(i+1)) && is(i+2,OffsetPush,7,0,2) &&
               is(i+3,Pop,1) && is(i+4,Push,1,44);
    };
    auto end=[&](Word i) {
        return is(i,Push,2,std::bit_cast<Word>(50.f)) && is(i+1,Push,6) &&
               is(i+2,Sys,0,48) && is(i+3,OffsetPop,2,0,2);
    };
    if (!lhs(0) || !is(5,Push,1,1) || !end(12)) return false;
    const auto bound=frame.script.globals;
    const auto site=reference_slot(file,frame,arg(1),0,LocalQuery::stadium);
    if (site<=bound || frame.locals[site-bound-1].type!=2 || frame.locals[site-bound-1].bits)
        return false;
    std::array<Word,3> first{arg(6),arg(8),arg(10)};
    for (unsigned i=0;i<3;++i)
        if (!is(6+i*2,Push,2,first[i]) || !is(7+i*2,Cast,3)) return false;
    const bool write=is(16,Push,6,1);
    const Word second=write?40:16;
    if (at+(write?58:28)>frame.handler || !lhs(second) || !is(second+5,Push,1) ||
        !is(second+7,Sys,0,20) || !end(second+8)) return false;
    const auto global=reference_slot(file,frame,arg(second+1),0);
    if (!global || global>bound || globals[global-1].type!=2 || globals[global-1].bits) return false;
    auto held=[&](Word i) -> Word {
        if (!is(i,Push,7,arg(i),2)) return 0;
        const auto slot=reference_slot(file,frame,arg(i),0,LocalQuery::point);
        if (slot<=bound) return 0;
        const auto& v=frame.locals[slot-bound-1];
        return v.type==4 ? v.bits : 0;
    };
    const auto marker=held(second+6);
    std::array<Word,3> ids{};
    if (write) {
        for (unsigned i=0;i<5;++i) {
            const auto p=i==4 ? 52u : 16u+6*i;
            const auto target=arg(p+1);
            if (!is(p,Push,6,1) || !is(p+1,Push,7,target,2) || !is(p+2,Sys,0,291) ||
                !is(p+3,Push,6) || !is(p+4,Push,7,target,2) || !is(p+5,Sys,0,i==2 ? 314 : 418) ||
                (!i && target!=arg(1)) || (i==4 && target!=arg(second+1))) return false;
            if (i && i<4) ids[i-1]=held(p+1);
        }
    } else {
        // The independent read-only control holds the same three abodes.
        if (at+98>frame.handler) return false;
        for (unsigned i=0;i<5;++i) {
            const auto p=28u+14*i;
            const auto target=arg(p);
            if ((!i && target!=arg(1)) || (i==4 && target!=arg(second+1))) return false;
            if (i && i<4) ids[i-1]=held(p);
            constexpr Word services[]={249,213,214,20};
            for (unsigned j=0;j<4;++j)
                if (!is(p+3*j,Push,7,target,2) || !is(p+3*j+1,Sys,0,services[j]) ||
                    !is(p+3*j+2,Pop,j==3?3:1)) return false;
            if (!is(p+12,Pop,3) || !is(p+13,Pop,3)) return false;
        }
    }
    if (!objects.prepare_buildings(marker,ids,first,task,write)) return false;
    frame.dojo_pc=at+second+1;
    return true;
}

// Check the complete group before writing to its single local. All six
// lookups must have distinct, independently identified world records.
inline bool pier_group(const File& file,const Frame& frame,const ObjectTable& objects) {
    const auto at=frame.pc;
    const auto count=objects.pier_count();
    if (count>=6 || frame.script.parameters || frame.script.kind!=1 || frame.outer_handler ||
        frame.resume || frame.reference || frame.retry_pc || frame.stack[0].bits ||
        at<frame.script.start+1+22*count || frame.handler>=file.code.size()) return false;
    const auto base=at-1-22*count;
    const auto target=file.code[at].arg;
    if (base+6*22>frame.handler || std::bit_cast<float>(target)<=frame.script.globals ||
        !reference_slot(file,frame,target,0,LocalQuery::pier)) return false;
    std::set<Word> rows;
    for (auto pc=base;pc<base+6*22;pc+=22) {
        auto is=[&](unsigned i,Word op,Word type,Word arg=0,Word mode=1) {
            const auto& ins=file.code[pc+i];
            return ins.op==op && ins.mode==mode && ins.type==type && ins.arg==arg;
        };
        const auto x=file.code[pc+6].arg,z=file.code[pc+10].arg;
        if (!is(0,Push,2) || !is(1,Push,7,target) || !is(2,OffsetPush,7,0,2) || !is(3,Pop,1) ||
            !is(4,Push,1,3) || !is(5,Push,1,73) || !is(6,Push,2,x) || !is(7,Cast,3) ||
            !is(8,Push,2) || !is(9,Cast,3) || !is(10,Push,2,z) || !is(11,Cast,3) ||
            !is(12,Push,2,std::bit_cast<Word>(30.f)) || !is(13,Push,6) || !is(14,Sys,0,48) ||
            !is(15,OffsetPop,2,0,2) || !is(16,Push,6,1) || !is(17,Push,7,target,2) ||
            !is(18,Sys,0,291) || !is(19,Push,6) || !is(20,Push,7,target,2) || !is(21,Sys,0,418))
            return false;
        const auto row=objects.pier_row(std::bit_cast<float>(x),std::bit_cast<float>(z));
        if (!row || !rows.insert(row).second) return false;
    }
    return true;
}

// Only the pending global feature assignment. Consume the sign on
// the bearing without disturbing the reference beneath it.
inline bool feature_bearing(const File& file,const Frame& frame,
                            const std::vector<Value>& globals,const ObjectTable& objects) {
    const auto at=frame.pc;
    if (file.version!=8 || frame.script.parameters || frame.script.kind!=1 ||
        frame.locals.size()!=3 || frame.outer_handler || frame.resume || frame.retry_pc ||
        frame.local_query!=LocalQuery::none || frame.offset_bits || frame.stack.size()!=3 ||
        at<frame.script.start+12 || at+7>=frame.handler || frame.handler>=file.code.size()) return false;
    auto is=[&](Word pc,Word op,Word type,Word arg=0,Word mode=1) {
        const auto& i=file.code[pc];
        return i.op==op && i.mode==mode && i.type==type && i.arg==arg;
    };
    const auto source=file.code[at-10].arg;
    const auto from=reference_slot(file,frame,source,0);
    const auto to=reference_slot(file,frame,frame.reference,0);
    const auto local=frame.script.globals+3;
    const auto marker=std::bit_cast<Word>(float(local));
    const auto angle=std::bit_cast<Word>(90.f);
    if (at+11>=frame.handler || !is(at+8,Push,1,26) || !is(at+9,Push,7,frame.reference,2))
        return false;
    // The local controls differ only in the signed write and two
    // switches. Validate the entire statement before allocating an ID.
    const bool read=is(at+10,Sys,2,18) && is(at+11,Pop,1);
    const bool write=at+22<frame.handler && is(at+10,Dup,0,1,0) && is(at+11,Dup,0,1,0) &&
        is(at+12,Sys,2,18) && is(at+13,Pop,1) && is(at+14,Push,2,std::bit_cast<Word>(3.f)) &&
        is(at+15,Neg,2) && is(at+16,Sys,2,19) && is(at+17,Push,6,1) &&
        is(at+18,Push,7,frame.reference,2) && is(at+19,Sys,0,291) && is(at+20,Push,6) &&
        is(at+21,Push,7,frame.reference,2) && is(at+22,Sys,0,418);
    return (read || write) && from && from<=frame.script.globals && to && to<=frame.script.globals && from!=to &&
           globals[to-1].type==2 && !globals[to-1].bits &&
           globals[from-1].type==4 && objects.marker(globals[from-1].bits) &&
           frame.locals[2].type==4 && objects.marker(frame.locals[2].bits) &&
           frame.locals[2].bits!=globals[from-1].bits &&
           reference_slot(file,frame,marker,0,LocalQuery::point)==local &&
           is(at-12,Push,1,1) && is(at-11,Push,1) && is(at-10,Push,7,source,2) &&
           is(at-9,Sys,0,20) && is(at-8,Sys,0,24) && is(at-7,Pop,2,local,2) &&
           is(at-6,EndExcept,1,0,2) && is(at-5,Push,2) && is(at-4,Push,7,frame.reference) &&
           is(at-3,OffsetPush,7,0,2) && is(at-2,Pop,1) && is(at-1,Push,2,angle) &&
           frame.stack[2].type==2 && frame.stack[2].bits==angle && is(at,Neg,2) &&
           is(at+1,Push,2,std::bit_cast<Word>(.8f)) && is(at+2,Push,1,3) &&
           is(at+3,Push,1,95) && is(at+4,Push,7,marker,2) &&
           is(at+5,Sys,0,20) && is(at+6,Sys,0,245) && is(at+7,OffsetPop,2,0,2);
}

// On the second wake the follower tests the relative held by its
// sleeping sibling. The positive fire branch remains unsupported.
// Recognize the read-only alternative in the control and the scene's
// position request without executing either one.
inline Word relative_follower_guard(const File& file,const Frame& frame) {
    const auto at=frame.pc-1;
    if (at+15>=frame.handler || frame.handler>=file.code.size()) return 0;
    auto is=[&](Word pc,Word op,Word type,Word arg=0,Word mode=1) {
        const auto& i=file.code[pc];
        return i.op==op && i.mode==mode && i.type==type && i.arg==arg;
    };
    const auto source=file.code[at].arg;
    const auto slot=reference_slot(file,frame,source,0);
    const auto pause=file.code[at+3].arg;
    if (!slot || slot>frame.script.globals || (pause!=at+13 && pause!=at+14) ||
        pause+2>=frame.handler || !is(at,Push,7,source,2) || !is(at+1,Cast,4) ||
        !is(at+2,Sys,0,249) || !is(at+3,Jz,1,pause,2) || !is(at+4,Push,7,source,2) ||
        !is(at+5,Sys,0,163) || !is(at+6,Jz,1,pause-1,2) ||
        !is(at+7,Push,7,source,2) || !is(at+8,Sys,0,20)) return 0;
    const bool body=pause==at+13 ?
        is(at+9,Push,2,std::bit_cast<Word>(10.f)) && is(at+10,Sys,0,465) :
        is(at+9,Pop,3) && is(at+10,Pop,3) && is(at+11,Pop,3);
    return body && is(pause-2,Jmp,1,pause-1,2) && is(pause-1,Jmp,1,pause,2) &&
           is(pause,Push,2,std::bit_cast<Word>(.1f)) && is(pause+1,Sleep,2) &&
           is(pause+2,Jz,1,pause) ? pause : 0;
}

// Enter the protected block after the home worker's release request.
// EXCEPT registers a target, it does not run the guard on this update.
// Validate the two resets and the guard's shape before changing either slot.
inline bool opening_prologue(const File& file,const Frame& frame,
                             const std::vector<Value>& globals,const ObjectTable& objects) {
    const auto at=frame.pc, h=file.code[at].arg;
    if (file.version!=8 || !frame.home_child || frame.opening_starts!=3 ||
        at!=frame.opening_first_pc+23 || frame.retry_pc || frame.reference || frame.array_base ||
        frame.script.parameters || frame.script.kind!=1 || at+15>=h ||
        h+16>=frame.handler || frame.handler>=file.code.size()) return false;
    auto is=[&](Word pc,Word op,Word mode,Word type,Word arg=0) {
        const auto& i=file.code[pc];
        return i.op==op && i.mode==mode && i.type==type && i.arg==arg;
    };
    auto scalar=[&](Word pc) {
        const auto slot=reference_slot(file,frame,file.code[pc].arg,0);
        return slot && slot<=frame.script.globals && globals[slot-1].type==2 &&
               !globals[slot-1].bits ? slot : 0u;
    };
    auto reset=[&](Word pc) {
        return is(pc,Push,1,2) && is(pc+1,Push,1,7,file.code[pc+1].arg) &&
               is(pc+2,OffsetPush,2,7) && is(pc+3,Pop,1,1) &&
               is(pc+4,Push,1,2) && is(pc+5,OffsetPop,2,2);
    };
    auto test=[&](Word pc) {
        return is(pc,Push,2,7,file.code[pc].arg) &&
               is(pc+1,Push,1,2,std::bit_cast<Word>(1.f)) && is(pc+2,Eq,1,2);
    };
    const auto first=scalar(at+2), second=scalar(at+8), other=scalar(h+3);
    const auto load=file.code[at+13].arg;
    const auto slot=reference_slot(file,frame,load,0,LocalQuery::point);
    if (!first || second!=first+1 || !other || other==first || other==second ||
        !is(at-1,Sys,1,0,152) || !reset(at+1) || !reset(at+7) ||
        !is(at+13,Push,2,7,load) || slot<=frame.script.globals ||
        !is(at+14,Call,2,1,file.code[at+14].arg)) return false;
    const auto& marker=frame.locals[slot-frame.script.globals-1];
    return marker.type==4 && objects.marker(marker.bits) &&
           is(h-1,Jmp,1,1,at+1) && test(h) && scalar(h)==second && test(h+3) &&
           is(h+6,Or,1,1) && is(h+7,Jz,2,1,h+15) && is(h+8,Push,1,6) &&
           is(h+9,Sys,1,0,29) && is(h+10,Sys,1,0,123) &&
           is(h+11,Sys,1,0,115) && is(h+12,Sys,1,0,28) &&
           is(h+13,BreakExcept,1,1) && is(h+14,Jmp,2,1,h+16) && is(h+15,IterExcept,1,1);
}

// First pass only. A single marker goes to a worker that binds it,
// initializes a scalar and allocates two zero-duration timers before
// yielding. Its parent tests a separate signal after the START.
inline bool opening_timer_worker(const File& file,const Frame& frame,const Script& child,
                                 const std::vector<Value>& globals,const ObjectTable& objects) {
    const auto at=frame.pc, start=child.start;
    if (at+4>=frame.handler || frame.handler>=file.code.size() || frame.locals.empty() ||
        child.kind!=1 || child.id==frame.script.id || child.parameters!=1 ||
        child.locals.size()!=4 || start+10>=file.code.size() ||
        std::find(child.locals.begin(),child.locals.end(),"LHVMA")!=child.locals.end()) return false;
    auto is=[&](Word pc,Word op,Word mode,Word type,Word arg=0) {
        const auto& i=file.code[pc];
        return i.op==op && i.mode==mode && i.type==type && i.arg==arg;
    };
    const auto& marker=frame.locals.front();
    const auto flag=file.code[at+1].arg;
    const auto slot=reference_slot(file,frame,flag,0);
    if (!is(at-1,Push,2,7,std::bit_cast<Word>(float(frame.script.globals+1))) ||
        frame.stack.size()!=1 || frame.stack[0].type!=4 || marker.type!=4 ||
        marker.bits!=frame.stack[0].bits || !objects.marker(marker.bits) ||
        !slot || slot>frame.script.globals || globals[slot-1].type!=2 || globals[slot-1].bits ||
        flag==file.code[frame.loop_start+1].arg || flag==file.code[frame.loop_start+7].arg ||
        flag==file.code[frame.handler+3].arg || !is(at+1,Push,2,7,flag) ||
        !is(at+2,Push,1,2,std::bit_cast<Word>(1.f)) ||
        !is(at+3,Eq,1,2) || !is(at+4,Jz,1,1,at+1)) return false;
    const auto end=file.code[start].arg, first=child.globals+1;
    return end>start+10 && end<file.code.size() && is(start,Except,1,1,end) &&
           is(start+1,Pop,2,2,first) && is(start+2,Push,1,2) && is(start+3,Pop,2,2,first+1) &&
           is(start+4,Push,1,2) && is(start+5,Sys,1,0,139) && is(start+6,Pop,2,2,first+2) &&
           is(start+7,Push,1,2) && is(start+8,Sys,1,0,139) && is(start+9,Pop,2,2,first+3) &&
           is(start+10,EndExcept,2,1) && is(end,IterExcept,1,1);
}

// On first resumption the child is at its initial yield. Only its
// measured request, flag write and timer reset justify a second visit.
inline bool opening_retry(const File& file,const Frame& parent,const Frame& worker,
                          const std::vector<Value>& globals,const ObjectTable& objects,Word turn) {
    if (file.version!=8 || !parent.stack.empty() || parent.reference || parent.retry_pc ||
        parent.resume!=parent.loop_start+14 || !parent.outer_handler ||
        worker.script.id!=file.code.at(parent.loop_start+13).arg || worker.pc!=worker.handler ||
        !worker.stack.empty() || worker.locals.size()!=4 || parent.locals.empty()) return false;
    const auto& local=worker.locals;
    const bool second=parent.opening_retry_turn!=0;
    if (second) {
        if (!worker.worker_watch.awaiting_retry(worker,parent.opening_retry_turn,turn) ||
            !objects.named_pending(parent.timer_child,local[0].bits,local[2].bits,turn)) return false;
    } else if (worker.started+1!=turn || worker.resume!=worker.script.start+11) return false;
    if (local[0].type!=4 || parent.locals.front().type!=4 || local[0].bits!=parent.locals.front().bits ||
        !objects.marker(local[0].bits) || (!second && (local[1].type!=2 || local[1].bits)) ||
        local[2].type!=4 || local[3].type!=4 || !objects.scene_timer(local[2].bits) ||
        !objects.scene_timer(local[3].bits) || local[2].bits+1!=local[3].bits) return false;
    // The prologue and START validated the three distinct scalar loads.
    // Recheck the values after the other tasks ran. Neither the interrupt
    // path nor leaving the wait with a raised signal has been measured.
    for (Word pc:{parent.handler,parent.handler+3,parent.resume}) {
        const auto slot=reference_slot(file,parent,file.code.at(pc).arg,0);
        if (!slot || slot>parent.script.globals || globals[slot-1].type!=2 || globals[slot-1].bits)
            return false;
    }
    return true;
}

// Prove the whole assignment before allowing direct access outside the
// indexed loop. Only declared arrays can accept nonzero local offsets.
inline LocalQuery local_lookup(const File& file,const Frame& frame) {
    const auto at=static_cast<std::size_t>(frame.pc);
    if (frame.outer_handler || frame.resume ||
        at+8>=frame.handler || at+8>=file.code.size()) return LocalQuery::none;
    auto is=[&](unsigned i,Word op,Word type,Word arg=0,Word mode=1) {
        const auto& ins=file.code[at+i];
        return ins.op==op && ins.mode==mode && ins.type==type && ins.arg==arg;
    };
    if (!is(1,OffsetPush,7,0,2) || !is(2,Pop,1)) return LocalQuery::none;
    // Both global and local scalar destinations were measured for these
    // marker-based assignments. Keep array and parameter writes separate.
    const bool from_marker=is(5,Push,7,file.code[at+5].arg,2) && is(6,Sys,0,20) &&
                           is(7,Sys,0,24) && is(8,OffsetPop,2,0,2);
    if (!frame.script.parameters && from_marker) {
        if (is(3,Push,1,41) && is(4,Push,1,16)) return LocalQuery::ci_feature;
        if (is(3,Push,1,47) && (is(4,Push,1,8) || is(4,Push,1,16))) return LocalQuery::companion;
    }
    if (frame.locals.empty() || !(std::bit_cast<float>(file.code[at].arg)>frame.script.globals))
        return LocalQuery::none;
    if (frame.script.parameters) {
        // The shared entry point has one object argument and one
        // independent scalar per call. Check the producer and the cast.
        if (frame.script.kind==1 && frame.script.parameters==1 && frame.locals.size()==2 &&
            std::bit_cast<float>(file.code[at].arg)==frame.script.globals+2 &&
            is(3,Push,7,std::bit_cast<Word>(float(frame.script.globals+1)),2) &&
            is(4,Sys,0,214) && is(5,Cast,2) && is(6,OffsetPop,2,0,2))
            return LocalQuery::companion_subtype;
        // A three-argument task can retain an independent highlight at
        // the position of its first argument. Arguments are read-only here.
        if (frame.script.kind==2 && frame.script.parameters==3 &&
            std::bit_cast<float>(file.code[at].arg)>frame.script.globals+3 &&
            is(3,Push,1) && is(4,Push,1) &&
            is(5,Push,7,std::bit_cast<Word>(float(frame.script.globals+1)),2) &&
            is(6,Sys,0,20) && is(7,Sys,0,265) && is(8,OffsetPop,2,0,2))
            return LocalQuery::highlight;
        return LocalQuery::none;
    }
    // Retain a town only through a fresh scalar local, using a distinct
    // local marker. Validate the entire producer before touching either.
    if (frame.script.kind==1 && is(3,Push,2) && is(4,Push,7,file.code[at+4].arg,2) &&
        is(5,Sys,0,20) && is(6,Push,1,3) && is(7,Sys,0,478) && is(8,OffsetPop,2,0,2)) {
        const auto src=file.code[at+4].arg;
        if (src!=file.code[at].arg && std::bit_cast<float>(src)>frame.script.globals &&
            reference_slot(file,frame,src,0,LocalQuery::create_town)) return LocalQuery::create_town;
    }
    if (is(3,Push,2,file.code[at+3].arg) && is(4,Sys,0,361) && is(5,OffsetPop,2,0,2))
        return LocalQuery::town_id;
    if (is(3,Push,1,3) && (is(4,Push,1,68) || is(4,Push,1,70)) && is(5,Push,2,file.code[at+5].arg)) {
        const unsigned sign=is(6,Neg,2) ? 1 : 0;
        if (sign && is(4,Push,1,70)) return LocalQuery::none;
        if (at+12+sign<frame.handler && at+12+sign<file.code.size() &&
            is(6+sign,Cast,3) && is(7+sign,Push,2,file.code[at+7+sign].arg) &&
            is(8+sign,Cast,3) && is(9+sign,Push,2,file.code[at+9+sign].arg) &&
            is(10+sign,Cast,3) && is(11+sign,Sys,0,24) && is(12+sign,OffsetPop,2,0,2))
            return LocalQuery::ci_feature;
    }
    if (at+12<frame.handler && at+12<file.code.size() && is(3,Push,1,4) &&
        is(4,Push,1,file.code[at+4].arg) && is(11,Sys,0,24) && is(12,OffsetPop,2,0,2)) {
        for (unsigned i:{5u,7u,9u})
            if (!is(i,Push,2,file.code[at+i].arg) || !is(i+1,Cast,3)) return LocalQuery::none;
        return LocalQuery::islander;
    }
    if (is(3,Push,1,1) && is(4,Push,1)) {
        if (at+13<frame.handler && at+13<file.code.size() &&
            is(5,Push,7,file.code[at+5].arg,2) && is(6,Sys,0,20) &&
            is(7,Push,7,file.code[at+7].arg,2) && is(8,Sys,0,20) &&
            is(10,Push,2,file.code[at+10].arg)) {
            const auto arg=file.code[at+9].arg;
            if (!is(9,Push,2,arg)) {
                if (!is(9,Push,7,arg,2)) return LocalQuery::none;
                const float source=std::bit_cast<float>(arg);
                const auto globals=frame.script.globals;
                const auto& names=frame.script.locals;
                if (!(source>globals && source<=globals+names.size() && std::trunc(source)==source))
                    return LocalQuery::none;
                const auto i=static_cast<Word>(source)-globals-1;
                if (names[i]=="LHVMA" || (i+1<names.size() && names[i+1]=="LHVMA") ||
                    frame.locals[i].type!=2 || arg==file.code[at].arg) return LocalQuery::none;
            }
            const unsigned sign=is(11,Neg,2) ? 1 : 0;
            if (at+13+sign<frame.handler && at+13+sign<file.code.size() &&
                is(11+sign,Sys,0,130) && is(12+sign,Sys,0,24) && is(13+sign,OffsetPop,2,0,2))
                return LocalQuery::relative_marker;
        }
        if (is(5,Push,7,file.code[at+5].arg,2) && is(6,Sys,0,20) &&
            is(7,Sys,0,24) && is(8,OffsetPop,2,0,2)) return LocalQuery::marker_array;
        if (at+12<frame.handler && at+12<file.code.size() &&
            is(11,Sys,0,24) && is(12,OffsetPop,2,0,2)) {
            for (unsigned i:{5u,7u,9u})
                if (!is(i,Push,2,file.code[at+i].arg) || !is(i+1,Cast,3)) return LocalQuery::none;
            return LocalQuery::marker_array;
        }
    }
    if (from_marker && is(3,Push,1,8) && is(4,Push,1,7)) return LocalQuery::marker_placement;
    if (at+13>=frame.handler || at+13>=file.code.size()) return LocalQuery::none;
    if (is(3,Push,1,8) && is(4,Push,1,7) && is(11,Sys,0,24) && is(12,OffsetPop,2,0,2)) {
        for (unsigned i:{5u,7u,9u})
            if (!is(i,Push,2,file.code[at+i].arg) || !is(i+1,Cast,3)) return LocalQuery::none;
        return LocalQuery::placement;
    }
    if (!is(3,Push,1,3)) return LocalQuery::none;
    for (unsigned i:{5u,7u})
        if (!is(i,Push,2,file.code[at+i].arg) || !is(i+1,Cast,3)) return LocalQuery::none;
    if (is(9,Push,3) && is(10,Swap,1) && is(11,Push,6) &&
        is(12,Sys,0,23) && is(13,OffsetPop,2,0,2)) {
        if (is(4,Push,1,90)) return LocalQuery::point;
        if (is(4,Push,1,43) || is(4,Push,1,44)) return LocalQuery::indexed;
    }
    if (at+14<frame.handler && at+14<file.code.size() &&
        is(9,Push,2,file.code[at+9].arg) && is(10,Cast,3) &&
        is(12,Push,6) && is(13,Sys,0,48) && is(14,OffsetPop,2,0,2)) {
        if (is(4,Push,1,5000) && is(11,Push,2,std::bit_cast<Word>(10.f))) return LocalQuery::animated;
        if (is(4,Push,1,89) && is(11,Push,2,std::bit_cast<Word>(15.f))) return LocalQuery::radius;
    }
    return LocalQuery::none;
}

// Validate the full indexed property loop before its first side effect.
// A local array must be populated, followed by its own fresh scalar counter.
inline bool offset_loop(const File& file,const Frame& frame,const ObjectTable& objects) {
    const auto at=static_cast<std::size_t>(frame.pc)+1;
    if (!frame.array_base || at+24>=file.code.size() || at+24!=file.code.at(frame.pc).arg)
        return false;
    const auto first=frame.array_base-frame.script.globals-1;
    if (first+10>=frame.locals.size() || frame.script.locals[first+10]=="LHVMA" ||
        (first+11<frame.locals.size() && frame.script.locals[first+11]=="LHVMA") ||
        frame.locals[first+10].type!=2 || frame.locals[first+10].bits) return false;
    for (unsigned i=0;i<10;++i)
        if (frame.locals[first+i].type!=4 || !objects.indexed(frame.locals[first+i].bits)) return false;
    auto is=[&](unsigned i,Word op,Word type,Word arg=0,Word mode=1) {
        const auto& ins=file.code[at+i];
        return ins.op==op && ins.mode==mode && ins.type==type && ins.arg==arg;
    };
    auto bits=[](float v){return std::bit_cast<Word>(v);};
    const auto cursor=bits(static_cast<float>(frame.array_base+10));
    return is(0,Push,7,cursor,2) && is(1,Push,2,bits(10)) && is(2,Lt,2) &&
        is(3,Jz,1,at+22,2) && is(4,Push,1,26) && is(5,Push,7,cursor,2) &&
        is(6,Push,2,bits(static_cast<float>(frame.array_base))) && is(7,Add,2) &&
        is(8,RefPush,7,0,2) && is(9,Dup,0,1,0) && is(10,Dup,0,1,0) &&
        is(11,Sys,2,18) && (is(12,Push,2,bits(2)) || is(12,Push,2,bits(8))) &&
        is(13,Sub,2) && is(14,Sys,2,19) && is(15,Push,2) && is(16,Push,7,cursor) &&
        is(17,OffsetPush,7,0,2) && is(18,Push,2,bits(1)) && is(19,Add,2) &&
        is(20,OffsetPop,2,0,2) && is(21,Jmp,1,at) && is(22,EndExcept,1) &&
        is(23,Jmp,1,at+25,2) && is(24,IterExcept,1);
}

// In the measured placement loop two separate arrays own the input
// markers and output objects. Prove both declarations and all array
// accesses before consuming the first reference.
inline bool placement_loop(const File& file,const Frame& frame,const ObjectTable& objects) {
    if (frame.locals.size()!=30 || frame.script.parameters || frame.array_base) return false;
    const auto& names=frame.script.locals;
    for (Word i=0;i<14;++i) {
        const auto src=frame.locals[i],dst=frame.locals[i+14];
        if ((names[i]=="LHVMA")!=(i!=0) || (names[i+14]=="LHVMA")!=(i!=0) ||
            src.type!=4 || !objects.marker(src.bits) || dst.type!=2 || dst.bits) return false;
    }
    if (names[28]=="LHVMA" || names[29]=="LHVMA" || frame.locals[28].type!=2 ||
        frame.locals[29].type!=2 || frame.locals[29].bits) return false;
    const Word start=frame.pc+1,end=file.code.at(frame.pc).arg;
    Word pc=start;
    auto take=[&](Word op,Word type,Word arg=0,Word mode=1) {
        if (pc>=end || pc>=file.code.size()) return false;
        const auto& row=file.code[pc++];
        return row.op==op && row.type==type && row.arg==arg && row.mode==mode;
    };
    auto bits=[](float v){return std::bit_cast<Word>(v);};
    const Word src=frame.script.globals+1,dst=src+14,cursor=bits(src+29);
    auto indexed=[&](Word base) {
        return take(Push,7,cursor,2) && take(Push,2,bits(base)) && take(Add,2) && take(RefPush,7,0,2);
    };
    if (!(take(Push,7,cursor,2) && take(Push,2,bits(14)) && take(Lt,2) && take(Jz,1,end-2,2) &&
          take(Push,7,cursor,2) && take(Push,7,bits(dst)) && take(OffsetPush,7,0,2) && take(Pop,1) &&
          take(Push,2) && take(Push,2,bits(1)) && take(Push,1,8) && take(Push,1,59) &&
          indexed(src) && take(Sys,0,20) && take(Sys,0,245) && take(OffsetPop,2,0,2))) return false;
    if (pc<end && file.code.at(pc).type==6) {
        const auto first=file.code.at(pc).arg;
        if (first>1) return false;
        for (const Word service:{291u,162u,161u})
            if (!take(Push,6,service==291 ? first : 1-first) || !indexed(dst) || !take(Sys,0,service))
                return false;
    }
    return take(Push,2) && take(Push,7,cursor) && take(OffsetPush,7,0,2) &&
           take(Push,2,bits(1)) && take(Add,2) && take(OffsetPop,2,0,2) &&
           take(Jmp,1,start) && take(EndExcept,1) && take(Jmp,1,end+1,2) && pc==end;
}

// A single saved sleeper with an empty handler can be advanced in isolation.
// Validate the full loop before consuming anything. No host time passes.
inline const char* plan_wake(const File& file, const ScriptState& state,
                             const SavedTask& task, Word& updates) {
    if (state.tasks.size()!=1 || task.waiting || task.previous || task.handler_index!=1 ||
        task.handlers.size()!=1 || task.flags!=std::array<unsigned char,4>{0,0,255,255})
        return "wake_context";
    const Word plain=file.version-7;
    const auto pc=static_cast<std::size_t>(task.pc);
    const auto handler=static_cast<std::size_t>(task.handlers.front());
    if (pc+3>=handler || handler>=file.code.size()) return "wake_sequence";
    auto matches=[&](std::size_t index, Word op, Word type, Word arg) {
        const auto& ins=file.code[index];
        return ins.op==op && ins.mode==plain && ins.type==type && ins.arg==arg;
    };
    const auto literal=file.code[pc].arg;
    if (!matches(handler,IterExcept,1,0) || !matches(pc,Push,2,literal) ||
        !matches(pc+1,Sleep,2,0) || !matches(pc+2,Jz,1,task.pc))
        return "wake_sequence";
    const auto seconds=std::bit_cast<float>(literal);
    // The short delay sweep and the 18- and 24-second restarts are independent
    // observations. Keep the unmeasured gap outside this probe.
    const bool child=file.version==8 && task.id==2 && state.last_task==3 && task.script==2 &&
        task.locals.empty() && state.ticks>=7 && state.ticks<91 && task.timer==state.ticks+1;
    if (!std::isfinite(seconds) || seconds<=0 ||
        (seconds>2 && seconds!=18 && seconds!=24 && !(child && seconds==9)))
        return "wake_duration";
    const auto duration=static_cast<Word>(seconds*10.0f);
    if (task.timer<2 || task.timer-2>=duration) return "wake_timer";
    updates=duration-(task.timer-2);
    return nullptr;
}

// Resume a single yielded scalar worker. A saved world and script sharing
// the same tick are insufficient: also verify the last completed interval.
inline void validate_draw_cursor(const File& file,const ScriptState& saved,
                                 const SavedTask& task,const SavedDrawState& world) {
    const detail::Diagnostic diag{8,"verify"};
    diag.expect("draw_ticks",saved.ticks,world.ticks,"Script and world clocks differ.");
    diag.expect("draw_session",world.session_ticks,world.ticks,"Expected a first-session slot.");
    diag.check(file.version==8 && file.scripts.size()==1 && file.globals==1 &&
               file.autorun.size()==1 && file.autorun.front()==task.script &&
               file.scripts.front().start==0 && !file.scripts.front().parameters &&
               saved.tasks.size()==1 && saved.last_task==1 && saved.globals.size()==2 &&
               saved.globals[1].type==2 && !task.waiting && !task.previous &&
               task.id==1 && task.kind==1 && task.locals.empty() && task.timer==saved.ticks+1 &&
               task.handlers.size()==1 && task.handler_index==1 &&
               task.flags==std::array<unsigned char,4>{0,0,255,0},
               "draw_task",task.id,"one_scalar_worker","Unsupported saved task layout.");
    const Word pc=task.pc,handler=task.handlers[0];
    auto is=[&](Word at,Word op,Word type,Word arg=0,Word mode=1) {
        if (at>=file.code.size()) return false;
        const auto& ins=file.code[at];
        return ins.op==op && ins.mode==mode && ins.arg==arg && ins.type==type;
    };
    diag.check(pc>=10 && pc<handler && is(0,Except,1,handler) && is(handler,IterExcept,1) &&
               is(pc-1,EndExcept,1,0,2) && is(pc-2,OffsetPop,2,0,2) && is(pc-3,Sys,0,25) &&
               is(pc-6,Pop,1) && is(pc-7,OffsetPush,7,0,2) &&
               is(pc-8,Push,7,std::bit_cast<Word>(1.f)) && is(pc-9,Push,2),
               "draw_cursor",pc,"yield_after_draw","Unverified draw cursor or handler.");
    auto bound=[&](Word at) {
        const Word arg=file.code[at].arg;
        const float x=std::bit_cast<float>(arg);
        diag.check(is(at,Push,2,arg) && x>=0 && x<=65534 && x==std::trunc(x),
                   "draw_interval",at,"integral","Unmeasured saved interval.");
        return static_cast<Word>(x);
    };
    const auto low=bound(pc-5), high=bound(pc-4);
    diag.check(low<high,"draw_interval",low,"nonconstant","No independent draw check.");
    const Word result=GameRandom{world.state}.current(low,high);
    diag.check(saved.globals[1].bits==std::bit_cast<Word>(static_cast<float>(result)),
               "draw_pair",pc,"matching_last_draw","Saved draw and last script value differ.");
}

// A host may suspend the very same interpreter between dispatches. A dispatch
// can run several tasks and can advance the world's own clock by more than one.
struct Cursor {
    Word dispatch, instructions, task, script, pc, operand;
};
inline constexpr Word max_live_updates=4096;
struct UpdatePort {
    virtual void before_update(Cursor cursor)=0;
    virtual void before_extension(Cursor,std::string_view) {}
    virtual void finished(Cursor cursor,const char* reason)=0;
    virtual ~UpdatePort()=default;
};

inline int begin(const File& file, std::string_view selector, std::ostream& out, std::ostream& err,
                 ObjectTable* objects=nullptr,const ScriptState* snapshot=nullptr,bool wake=false,
                 const ScriptState* resident_checkpoint=nullptr, UpdatePort* port=nullptr) {
    require(!wake || snapshot,"A wake probe needs a matching snapshot.");
    const detail::Diagnostic diag{file.version,"execute"};
    const Word plain=file.version-7;
    Word id=0;
    const SavedTask* restored=nullptr;
    const bool draw_resume=objects && objects->draw_snapshot().has_value();
    const bool resident_resume=objects && objects->has_residents();
    if (resident_checkpoint) {
        const auto& state=*resident_checkpoint;
        diag.check(objects && !snapshot && file.version==7 && file.scripts.size()==1 &&
                   file.autorun.size()==1 && file.globals==3 && !file.scripts[0].start &&
                   state.tasks.size()==1 && state.globals.size()==4 && state.last_task==1 &&
                   state.ticks>3 && state.ticks<64,
                   "resident_checkpoint",state.ticks,"one_worker","Unsupported resident snapshot.");
        const auto& task=state.tasks[0];
        diag.check(task.id==1 && task.script==file.autorun[0] && task.kind==1 && task.locals.empty() &&
                   !task.waiting && !task.previous && task.offset==3 && task.timer==state.ticks+1 &&
                   task.handlers.size()==1 && task.handler_index==1 &&
                   task.flags==std::array<unsigned char,4>{0,0,255,0},
                   "resident_task",task.id,"one_yield","Unexpected saved resident worker.");
    }
    if (selector=="auto" && !snapshot) {
        diag.expect("autorun",file.autorun.size(),1,"Choose a specific entry ID.");
        id=file.autorun.front();
    } else {
        const auto end=selector.data()+selector.size();
        const auto result=std::from_chars(selector.data(),end,id);
        diag.check(result.ec==std::errc{} && result.ptr==end && id, snapshot?"task_id":"entry",0,
                   "positive_id","Expected a positive decimal ID.");
    }
    if (snapshot) {
        diag.expect("snapshot_version",snapshot->version,file.version,"Wrong program profile.");
        diag.check(!objects || (objects->has_fields() && wake) || ((draw_resume || resident_resume) && !wake),"host_bindings",1,0,
                   "Only the isolated world probe may restore host fields.");
        for (const auto& task:snapshot->tasks)
            if (task.id==id) restored=&task;
        diag.check(restored!=nullptr,"task_id",id,"saved_task","Unknown saved task.");
        id=restored->script;
    }
    diag.expect("tasks",file.tasks,0,"Task variable bindings are not available.");
    std::vector<Value> globals(file.globals);
    if (restored) {
        for (Word i=0;i<file.globals;++i) {
            const auto& value=snapshot->globals.at(i+1);
            globals[i]={value.type,value.bits};
        }
    } else if (file.version==8) {
        diag.expect("initializers",file.initializers,file.globals+1,"Missing initializer slots.");
        diag.check(file.initializer_names_match,"initializer_names",0,1,"Initializer order is ambiguous.");
        for (Word i=0; i<file.globals; ++i) globals[i].bits=file.initializer_bits.at(i+1);
    }
    std::map<Word,const Script*> definitions;
    for (const auto& script:file.scripts) definitions.emplace(script.id,&script);
    std::vector<Frame> frames;
    auto enter = [&](Word target) {
        const auto found=definitions.find(target);
        diag.check(found!=definitions.end(),"entry",target,"script_id","Unknown script ID.");
        const auto& script=*found->second;
        if (!restored)
            diag.expect("parameters",script.parameters,0,"Only argument-free entry frames are supported.");
        if (!restored) diag.expect("script_kind",script.kind,1,"Unsupported execution context.");
        diag.maximum("frames",frames.size()+1,32,"Entry call depth exceeded.");
        frames.emplace_back(script);
    };
    enter(id);
    if (restored) {
        auto& frame=frames.back();
        frame.pc=restored->pc;
        if (draw_resume || resident_resume) {
            if (draw_resume) validate_draw_cursor(file,*snapshot,*restored,*objects->draw_snapshot());
            frame.handler=restored->handlers.front();
            frame.resume=frame.pc;
            frame.pc=frame.handler;
        }
        diag.expect("saved_locals",restored->locals.size(),frame.locals.size(),"Incomplete saved frame.");
        for (std::size_t i=0;i<frame.locals.size();++i) {
            const auto& value=restored->locals[i];
            frame.locals[i]={value.type,value.bits};
        }
        if (objects) {
            for (const auto& slots:{&globals,&frame.locals})
                for (auto v:*slots)
                    diag.check(v.type!=4 || (resident_resume && slots==&globals && objects->restored_resident(v.bits)),
                               "saved_handle",v.bits,"scalar","Saved handles cannot alias new objects.");
        }
    }
    Word steps=0, handler_steps=0, calls=0, yields=0, wake_updates=0;
    struct Runnable { Word task; std::vector<Frame> frames; };
    std::deque<Runnable> ready,next;
    std::vector<Word> starts;
    Word active=1, update=1, parameter_starts=0, guard_retries=0;
    Word guard_pc=0, guard_deadline=0, loop_updates=0;
    Word next_task=2;
    Word town_batch=0;
    Word marker_waits=0;
    // Each synchronous child owns its caller until END. Other runnable
    // tasks (including siblings calling the same script) keep their slots.
    std::map<Word,Runnable> callers;
    auto child_of=[&](Word task) -> Word {
        for (const auto& [child,caller]:callers)
            if (caller.task==task) return child;
        return 0;
    };
    // The last marker child's second pause covers its entire wake update.
    // A listener can run after that child but before the signalling sibling.
    // A single timer or a different parent's worker cannot extend the loop.
    auto pending_countdown=[&](Word parent) {
        auto pending=[&](const Runnable& task) {
            if (task.frames.size()!=1) return false;
            const auto& child=task.frames.front();
            return child.marker_parent==parent && child.countdown &&
                   ((child.retry_pc && child.deadline>=update) ||
                    (child.chained_pause && child.deadline==update));
        };
        return parent && (std::any_of(ready.begin(),ready.end(),pending) ||
                          std::any_of(next.begin(),next.end(),pending));
    };
    // On the update after a chained sleep, a marker child can still have
    // its loop test queued. Its exit writes a scalar the parent polls. Do
    // not predict the test or write the signal here. Let the same VM run it.
    auto queued_marker_writer=[&](Word first,Word second) -> Word {
        if (!port || file.version!=7 || !objects || objects->world_tick()!=update ||
            first==second) return 0;
        const auto writer=std::find_if(ready.begin(),ready.end(),[&](const Runnable& task) {
            if (task.frames.size()!=1) return false;
            const auto& child=task.frames.front();
            const auto h=child.handler;
            if (child.marker_parent!=active || !child.countdown || !child.chained_pause ||
                child.retry_pc || child.deadline+1!=update || !child.iterations ||
                child.pc!=h || !child.loop_start || child.resume!=child.loop_start ||
                !child.stack.empty() || h<3 || h+4>=child.outer_handler ||
                child.outer_handler>=file.code.size()) return false;
            auto is=[&](Word pc,Word op,Word mode,Word type,Word arg=0) {
                const auto& inst=file.code.at(pc);
                return inst.op==op && inst.mode==mode && inst.type==type && inst.arg==arg;
            };
            const auto slot=file.code.at(h+1).arg;
            return (slot==first || slot==second) && slot<=child.script.globals &&
                   is(h-3,Jmp,0,1,child.loop_start) && is(h-2,EndExcept,0,1) &&
                   is(h-1,Jmp,1,1,h+1) && is(h,IterExcept,0,1) &&
                   is(h+1,Push,1,2,slot) && is(h+2,Pop,0,1) &&
                   is(h+3,Push,0,2,std::bit_cast<Word>(1.f)) && is(h+4,Pop,1,2,slot);
        });
        return writer==ready.end() ? 0 : writer->task;
    };
    auto marker_parent_parked=[&](Word parent,Word writer=0,Word since=0) {
        return port && parent && std::any_of(next.begin(),next.end(),[&](const Runnable& task) {
            return task.task==parent && task.frames.size()==1 &&
                   task.frames.front().marker_dispatch==(since ? since : update) &&
                   (!writer || task.frames.front().marker_writer==writer);
        });
    };
    bool typed_calls=false;
    auto schedule=[&](bool suspended) {
        if (objects && ready.empty()) objects->end_batch([&](Word id) {
            auto held=[id](const Value& v) { return v.type==4 && v.bits==id; };
            auto uses=[&](const std::vector<Frame>& list) {
                for (const auto& f:list)
                    if (std::any_of(f.locals.begin(),f.locals.end(),held) ||
                        std::any_of(f.stack.begin(),f.stack.end(),held)) return true;
                return false;
            };
            if (std::any_of(globals.begin(),globals.end(),held) || uses(frames)) return true;
            for (const auto& task:next) if (uses(task.frames)) return true;
            for (const auto& caller:callers) if (uses(caller.second.frames)) return true;
            return false;
        });
        if (suspended && ready.empty() && next.empty()) {
            ++update;
            if (objects) objects->next_update();
            return;
        }
        if (suspended) next.push_back({active,std::move(frames)});
        if (ready.empty() && !next.empty()) {
            ready.swap(next);
            ++update;
            if (objects) objects->next_update();
        }
        if (!ready.empty()) {
            active=ready.front().task;
            frames=std::move(ready.front().frames);
            ready.pop_front();
        }
    };
    // The historical probe counts 32 intervals, including completed ones.
    // In a live BW journal a recurring listener reuses its task across
    // hundreds of intervals. Keep its history bounded by the journal size.
    const auto wait_capacity=port && file.version==7 ? max_live_updates : 32u;
    // The full BW scene includes the post-film actors. Its first
    // animation query would otherwise exhaust the ordinary limit while
    // polling. Preserve all earlier and non-live limits.
    const auto step_budget=[&]() {
        return port && file.version==7 && objects && objects->hand_started()
            ? 150000u : detail::max_steps;
    };
    std::vector<Word> wait_updates;
    struct ParkedRecipient {
        Word turn,task,pc,object,duration;
        Word follower=0, later_exits=0;
        bool follower_done=false;
    };
    std::optional<ParkedRecipient> parked;
    // Retry PUSH, SLEEP, JZ through the task's own handler. A dispatch
    // stays open until its last sibling yields.
    auto observer_sleep=[&](Frame& frame,bool awake) {
        diag.maximum("steps",steps+handler_steps+2,step_budget(),"Entry instruction budget exceeded.");
        frame.stack.pop_back();
        steps+=2;
        if (awake) {
            frame.retry_pc=0;
            frame.pc+=2;
        } else {
            frame.retry_pc=frame.pc;
            frame.resume=frame.pc-1;
            frame.pc=frame.handler;
            schedule(true);
        }
    };
    // In a BW placement batch, termination of a later task advances
    // the already sleeping countdown by one extra tick. Multiple
    // completions can coincide. A task that yielded in this update
    // cannot run again until the next dispatch.
    auto finish_marker_task=[&](Word group) {
        if (!group) return;
        for (auto& queued:next) {
            if (queued.task>=active || queued.frames.size()!=1) continue;
            auto& sleeper=queued.frames.front();
            if (sleeper.marker_parent!=group || !sleeper.countdown ||
                !sleeper.retry_pc || sleeper.deadline<=update+1) continue;
            --sleeper.deadline;
            --wait_updates.at(sleeper.wait_index);
        }
    };
    // While an argument-free CI child is itself waiting for a call, or
    // has yielded, later synchronous completions advance its one-second
    // wait. An earlier async helper ending is not another such return.
    constexpr Word max_relative_returns=6;
    auto note_return=[&](Runnable& task) {
        if (task.task>=active || task.frames.size()!=1 || !callers.contains(task.task)) return;
        auto& pending=task.frames.back();
        if (pending.script.parameters || !pending.started) return;
        if (!pending.relative_timer) {
            if (pending.later_returns<=max_relative_returns) ++pending.later_returns;
        } else if (pending.retry_pc && pending.deadline>update+1) {
            ++pending.later_returns;
            --pending.deadline;
            --wait_updates.at(pending.wait_index);
        }
    };
    std::vector<std::array<Word,2>> x_dispatch;
    bool child_wake=false;
    const auto profile=file.version==7 ? "bw120" : "ci";
    auto cursor = [&]() -> Cursor {
        Cursor c{update,steps+handler_steps,active,0,0,0};
        if (!frames.empty()) {
            c.script=frames.back().script.id;
            c.pc=frames.back().pc;
            c.operand=file.code.at(c.pc).arg;
        }
        return c;
    };
    auto report = [&](const char* reason) {
        if (port) {
            port->finished(cursor(),reason);
            return reason ? 3 : 0;
        }
        std::ostringstream result;
        result << "{\"profile\":\"" << profile << "\",\"entry\":" << id << ",\"steps\":" << steps
               << ",\"handler_steps\":" << handler_steps << ",\"instructions\":" << steps+handler_steps
               << ",\"yields\":" << yields
               << ",\"calls\":" << calls << ",\"completed\":" << (reason?"false":"true")
               << ",\"stack\":[";
        if (reason) {
            const auto& frame=frames.back();
            const auto& op=file.code.at(frame.pc);
            bool comma=false;
            for (auto v:frame.stack) {
                if (comma) result << ',';
                result << '[' << v.type << ',' << v.bits << ']';
                comma=true;
            }
            result << "],\"stop\":{\"reason\":\"" << reason << "\",\"script\":" << frame.script.id
                   << ",\"pc\":" << frame.pc << ",\"line\":" << op.line << ",\"op\":" << op.op
                   << ",\"mode\":" << op.mode << ",\"type\":" << op.type << ",\"operand\":" << op.arg << '}';
            err << "CHL profile=" << profile << " stage=execute cause=" << reason << " script="
                << frame.script.id << " pc=" << frame.pc << " observed=" << op.arg
                << " limit=implemented_operation\n";
        } else result << "],\"stop\":null";
        if (parked)
            result << ",\"parked_recipient\":{\"update\":" << parked->turn << ",\"task\":" << parked->task
                   << ",\"pc\":" << parked->pc << ",\"handle\":" << parked->object
                   << ",\"seconds_bits\":" << parked->duration << ",\"wake_verified\":false}";
        if (restored) {
            result << ",\"task\":" << restored->id << ",\"saved_pc\":" << restored->pc
                   << ",\"snapshot_ticks\":" << snapshot->ticks << ",\"snapshot_instructions\":" << snapshot->instructions
                   << ",\"waiting_for\":" << restored->waiting
                   << ",\"scheduler_advanced\":false";
            if (!objects) result << ",\"world_loaded\":false";
            if (wake) result << ",\"wake_updates\":" << wake_updates;
            if (draw_resume || resident_resume) result << ",\"script_updates\":" << update;
        }
        if (!wait_updates.empty()) {
            result << ",\"wait_updates\":[";
            for (std::size_t i=0;i<wait_updates.size();++i) result << (i?",":"") << wait_updates[i];
            result << ']';
        }
        if (!starts.empty() || typed_calls) {
            result << ",\"async_starts\":[";
            for (std::size_t i=0;i<starts.size();++i) result << (i?",":"") << starts[i];
            result << "],\"dispatch_update\":" << update << ",\"queued_tasks\":" << ready.size()+next.size()
                   << ",\"guard_retries\":" << guard_retries;
            if (!frames.empty()) result << ",\"active_task\":" << active;
            if (const auto root_wait=child_of(1)) result << ",\"root_waiting_for\":" << root_wait;
            if (typed_calls) {
                result << ",\"blocked_calls\":[";
                bool comma=false;
                for (const auto& [child,caller]:callers) {
                    if (comma) result << ',';
                    result << '[' << caller.task << ',' << child << ']';
                    comma=true;
                }
                result << ']';
            }
        }
        if (loop_updates) result << ",\"loop_updates\":" << loop_updates;
        if (marker_waits) result << ",\"marker_waits\":" << marker_waits;
        if (typed_calls || child_wake || (loop_updates && objects->measures_waits()) || (!starts.empty() && !wait_updates.empty())) {
            result << ",\"x_dispatch\":[";
            for (std::size_t i=0;i<x_dispatch.size();++i)
                result << (i?",":"") << '[' << x_dispatch[i][0] << ',' << x_dispatch[i][1] << ']';
            result << ']';
        }
        if (objects) objects->describe(result,globals);
        result << "}\n";
        out << result.str();
        return out.flush() ? (reason ? 3 : 0) : 2;
    };
    // The cursor probe steps one private copy, never the scheduler or a host.
    // A suspended parent may not reissue its CALL on its own.
    if (restored && restored->waiting) return report("waiting_for_task");
    if (restored && restored->kind!=1) return report("unsupported_task_kind");
    if (wake) {
        if (auto stop=plan_wake(file,*snapshot,*restored,wake_updates)) return report(stop);
        // Per update the no-op handler returns once and the task executes
        // PUSH, SLEEP and JZ. Only the final branch falls through.
        handler_steps=wake_updates;
        steps=3*wake_updates;
        frames.back().pc+=3;
        if (objects) {
            child_wake=std::bit_cast<float>(file.code.at(restored->pc).arg)==9.0f;
            if (child_wake) {
                active=restored->id;
                update=wake_updates;
            }
            frames.back().handler=restored->handlers.front();
            objects->next_update();
        }
    }
    Word published=0;
    while (!frames.empty()) {
        if (objects && objects->path_finished()) return report("whale_path_duration");
        if (port && published!=update) {
            published=update;
            port->before_update(cursor());
            // The first sample beyond the trail calls into a different
            // model and animation. Do not extrapolate the sprites here.
            if (objects && objects->needs_intro_hand()) {
                port->before_extension(cursor(),"intro_hand_model_required");
                if (!objects->show_intro_hand()) return report("intro_hand_model_required");
            }
        }
        if (port && objects && objects->awaiting_intro()) {
            // This suspension belongs to the current dispatch. On resume,
            // continue at the next instruction without a synthetic tick.
            port->before_update(cursor());
            if (objects->awaiting_intro()) return report("intro_confirmation_required");
        }
        diag.maximum("steps",steps+handler_steps+1,step_budget(),"Entry instruction budget exceeded.");
        auto& frame=frames.back();
        const auto& op=file.code.at(frame.pc);
        if (objects && !objects->redirect_allows(active,op)) return report("resident_redirect_sequence");
        if (objects && !objects->shore_allows(active,op)) return report("resident_shore_sequence");
        if (objects && objects->pending_camera_focus() && op.op!=Push && op.op!=Cast &&
            !(op.op==Sys && !op.type && op.arg==4)) return report("camera_move_order");
        if (objects && objects->pending_static() && op.op!=Push && op.op!=Sys)
            return report("static_sequence");
        if (resident_checkpoint || resident_resume) {
            const bool setup=resident_checkpoint && (op.op==Except || op.op==Cast ||
                (op.op==Sys && (op.arg==22 || op.arg==27)));
            if (!setup && op.op!=Push && op.op!=Pop && op.op!=EndExcept && op.op!=IterExcept &&
                op.op!=End && !(op.op==Jmp && op.mode==1 && op.arg>frame.pc) &&
                !(op.op==Sys && op.arg==21 && op.type==2)) return report("resident_scope");
        } else if (draw_resume) {
            if (op.op!=Push && op.op!=Pop && op.op!=OffsetPush && op.op!=OffsetPop &&
                op.op!=EndExcept && op.op!=IterExcept && op.op!=End &&
                !(op.op==Jmp && op.mode==plain+1 && op.arg>frame.pc) &&
                !(op.op==Sys && op.arg==25 && !op.type)) return report("draw_scope");
        } else if (restored) {
            if (op.op==Call || op.op==Sleep || (op.op==Jmp && op.arg<=frame.pc))
                return report("scheduler_required");
            const bool final_yield=child_wake && !yields && op.mode==plain+1;
            const bool empty_return=child_wake && yields==1 && frame.resume && frame.pc==frame.handler;
            if (op.op==Except || (op.op==EndExcept && (!objects || (op.mode!=plain && !final_yield))) ||
                (op.op==IterExcept && !empty_return) ||
                op.op==ReturnExcept || op.op==BreakExcept)
                return report("saved_handler_boundary");
        }
        const bool visiting=frame.resume!=0;
        auto& stack=frame.stack;
        auto variable = [&](Word slot) -> Value& {
            diag.check(slot && slot<=frame.script.globals+frame.locals.size(),
                       "slot",slot,"declared_variable","Variable outside the current frame.");
            if (slot<=frame.script.globals) return globals.at(slot-1);
            return frame.locals.at(slot-frame.script.globals-1);
        };
        // The measured property statements on a placed companion read a shared
        // variable directly, in the caller, after the setup task returns.
        auto shared_property=[&](Word property,bool allow_local=false) {
            if (frame.pc<frame.script.start+2 || frame.outer_handler || visiting || restored) return false;
            const auto& key=file.code[frame.pc-2];
            const auto& load=file.code[frame.pc-1];
            const float slot=std::bit_cast<float>(load.arg);
            return key.op==Push && key.mode==plain && key.type==1 && key.arg==property &&
                   load.op==Push && load.mode==2 && load.type==7 && slot>=1 &&
                   slot<=frame.script.globals+(allow_local ? frame.locals.size() : 0) && std::trunc(slot)==slot &&
                   (slot>frame.script.globals || !file.global_continuation.at(static_cast<Word>(slot)-1)) &&
                   variable(static_cast<Word>(slot)).type==4 &&
                   variable(static_cast<Word>(slot)).bits==stack[1].bits;
        };
        // A CHL 8 marker expression keeps a two-word reference underneath
        // its creation operands. Arithmetic must not consume this prefix.
        const bool marker_expression=frame.reference && !frame.outer_handler && !visiting &&
            frame.local_query==LocalQuery::none && file.version==8 && stack.size()>=8 &&
            stack[2].type==1 && stack[2].bits==1 && stack[3].type==1 && !stack[3].bits &&
            stack[4].type==3 && stack[5].type==3 && stack[6].type==3;
        const bool feature_sign=frame.local_query==LocalQuery::ci_feature && stack.size()==5 &&
                                op.op==Neg && op.type==2;
        const bool bearing=op.op==Neg && frame.reference && objects && !restored &&
            feature_bearing(file,frame,globals,*objects);
        const bool marker_sign=frame.local_query==LocalQuery::relative_marker && stack.size()==12 &&
                               op.op==Neg && op.type==2;
        const bool placement_op=frame.offset_placements && !visiting && frame.reference &&
            ((op.op==Swap && stack.size()==7) || (op.op==Neg && stack.size()==6) ||
             (op.op==Add && op.type==3 && stack.size()==12));
        const bool coordinate_op=placement_op || (marker_expression &&
            ((op.op==Neg && stack.size()<=10) || (stack.size()==10 &&
             (op.op==Swap || ((op.op==Add || op.op==Sub) && op.type==3)))));
        if (frame.reference && (stack.size()<2 || stack[0].type!=2 || stack[0].bits!=frame.offset_bits ||
            stack[1].type!=7 ||
            stack[1].bits!=frame.reference || (op.op!=Push && op.op!=Pop && op.op!=Cast &&
            op.op!=Sys && op.op!=OffsetPop && !((frame.local_query==LocalQuery::point ||
            frame.local_query==LocalQuery::indexed) && op.op==Swap) &&
            !coordinate_op && !feature_sign && !bearing && !marker_sign && !(frame.placing_markers && op.op==RefPush) &&
            !(frame.outer_handler && op.op==Add))))
            return report("reference_context");
        if (bearing) {
            if (port) port->before_extension(cursor(),"reference_context");
            frame.local_query=LocalQuery::oriented_feature;
        }
        // A BW worker with an empty nested handler may poll a town between
        // sleeps. Keep the allowed body independent of CI reference loops.
        const bool bw_loop=file.version==7 && frame.outer_handler;
        const bool placing=bw_loop && frame.script.parameters==6;
        const bool countdown=placing && frame.countdown;
        const bool listening=bw_loop && frame.listener;
        const bool either=bw_loop && frame.poll_flags[0];
        const bool polling=bw_loop && !placing && !listening && !either && !frame.welcome;
        if (frame.welcome && !visiting &&
            (frame.pc<frame.loop_start || frame.pc>=frame.handler || frame.iterations>12 ||
             !(op.op==Push || op.op==Pop || op.op==Neg || op.op==Cast || op.op==Swap ||
               op.op==Add || op.op==Lt || op.op==Jz || op.op==Jmp || op.op==EndExcept ||
               (op.op==Sys && (op.arg==23 || op.arg==24 || op.arg==28 || op.arg==37 || op.arg==55)))))
            return report("welcome_loop");
        const bool start_placed=countdown && op.op==Call && op.mode==1;
        const bool marker_search=port && countdown && !visiting && !frame.retry_pc &&
            frame.iterations && frame.placed_call && frame.placed_pause && frame.deadline+1==update &&
            marker_parent_parked(frame.marker_parent,active);
        if (either && !visiting && op.op!=Push && op.op!=Pop && op.op!=Eq &&
            op.op!=Or && op.op!=Cast && op.op!=Jmp && op.op!=Jz && op.op!=EndExcept &&
            !(op.op==Sys && op.arg==256)) return report("dual_guard_context");
        if (listening && !visiting && op.op!=Push && op.op!=Pop && op.op!=Eq &&
            op.op!=Add && op.op!=Jmp && op.op!=Jz && op.op!=EndExcept &&
            !(op.op==Sys && (op.arg==16 || op.arg==23 || op.arg==43 || op.arg==53 || op.arg==156)))
            return report("listener_context");
        const bool counter_op=(!countdown && (op.op==Ge || op.op==Neg)) ||
            (marker_search && op.op==Ge);
        if (placing && !visiting && !counter_op && !start_placed &&
            op.op!=Push && op.op!=Pop && op.op!=Cast &&
            op.op!=Eq && op.op!=Not && op.op!=Add && op.op!=Jmp &&
            op.op!=Jz && op.op!=EndExcept &&
            !(countdown && (op.op==Ne || op.op==Or || op.op==Sleep || op.op==Sub)) &&
            !(marker_search && op.op==Sys && (op.arg==51 || op.arg==24)) &&
            !(op.op==Sys && (op.arg==23 || op.arg==27 || op.arg==34 || op.arg==60 ||
                             op.arg==159 || op.arg==256))) return report("worker_context");
        if (polling && !visiting && op.op!=Push && op.op!=Eq && op.op!=Ge &&
            op.op!=Jmp && op.op!=Jz && op.op!=Sleep && op.op!=EndExcept &&
            !(op.op==Sys && (op.arg==247 || op.arg==325 ||
              (op.arg==445 && frame.pc>frame.loop_start && file.code.at(frame.pc-1).op==Eq))))
            return report("poll_context");
        if (port && !restored && visiting && frame.outer_handler && frame.pc==frame.handler &&
            (update==18 || update==19) && frames.size()==1 && !callers.contains(active) && objects) {
            const Word first=objects->retry_group();
            if (first && active>=first && active-first<7) {
                using Role=CiSiteRetry::Role;
                const auto role=static_cast<Role>(active-first);
                const auto slot=reference_slot(file,frame,file.code[frame.handler].arg,0);
                if (!CiSiteRetry::parked(frame,role,update) || !slot || slot>frame.script.globals ||
                    globals[slot-1].type!=2 || globals[slot-1].bits ||
                    !CiSiteRetry::handler(file,frame.handler,frame.outer_handler,slot) ||
                    (frame.watch_signal && frame.watch_signal!=slot) ||
                    (role==Role::home && (frame.worker_watch.role!=CiWorkerWatch::Role::home ||
                                         slot!=frame.worker_watch.signal)) ||
                    (role==Role::timer && (frame.worker_watch.role!=CiWorkerWatch::Role::timer ||
                                          slot+3!=frame.worker_watch.signal)) ||
                    (active>first && (next.empty() || next.back().task!=active-1 ||
                     next.back().frames.size()!=1 || next.back().frames.front().site_retry!=update)) ||
                    (role!=Role::timer && (ready.empty() || ready.front().task!=active+1 ||
                     ready.front().frames.size()!=1))) return report("site_retry_order");
                if (role==Role::site) port->before_extension(cursor(),"abode_wait_order");
                frame.site_retry=update;
            }
        }
        const bool site_retry=frame.site_retry && frame.site_retry==update;
        if (site_retry && visiting && frame.pc!=frame.outer_handler && frame.pc!=frame.handler+11 &&
            (frame.pc<frame.handler || frame.pc>frame.handler+3)) return report("site_retry_order");
        if (frame.abode_start && visiting && frame.outer_handler && !site_retry) {
            // The first park is shared. Only the two straight-line clock
            // controls establish when this child is allowed to wake.
            if (frame.handler!=frame.abode_start+29 || frame.retry_pc!=frame.abode_start+25 ||
                (frame.pc!=frame.outer_handler && (frame.pc<frame.handler || frame.pc>frame.handler+5)))
                return report("abode_wait_order");
        }
        if (!site_retry && frame.watch_signal && visiting && frame.outer_handler &&
            (frame.opening_worker!=1 || frame.handler!=frame.loop_start+5 || frame.retry_pc!=frame.loop_start+1 ||
             (frame.pc!=frame.outer_handler && (frame.pc<frame.handler || frame.pc>frame.handler+5))))
            return report("watch_wait_order");
        if (!site_retry && frame.link_stride && visiting && frame.outer_handler &&
            (frame.handler!=frame.loop_start+5 || frame.retry_pc!=frame.loop_start+1 ||
             (frame.pc!=frame.outer_handler && (frame.pc<frame.handler || frame.pc>frame.handler+5))))
            return report("town_wait_order");
        if (frame.abode_start && !frame.outer_handler && op.op==Push &&
            !(objects && objects->paired_abode_wait(active) &&
              (frame.pc==frame.abode_start+35 || frame.pc==frame.abode_start+36)))
            return report("abode_observation_required");
        if (frame.opening_guard && visiting) {
            if (frame.pc==frame.handler) {
                const auto child=std::find_if(ready.begin(),ready.end(),[&](const auto& task){
                    return task.task==frame.timer_child;
                });
                if (!objects || restored || child==ready.end() ||
                    child->frames.size()!=1 ||
                    !opening_retry(file,frame,child->frames.front(),globals,*objects,update))
                    return report("handler_context");
                if (port && (!frame.opening_retry_turn || frame.opening_retry_turn==18))
                    port->before_extension(cursor(),"handler_context");
                frame.opening_retry_turn=update;
            } else if (frame.opening_retry_turn!=update ||
                       !((frame.pc>frame.handler && frame.pc<=frame.handler+7) ||
                         frame.pc==frame.handler+15 || frame.pc==frame.outer_handler))
                return report("handler_context");
        }
        if (frame.transfer_block && visiting &&
            (!frame.retry_pc || frame.retry_pc!=frame.transfer_pause_pc ||
             frame.pc<frame.handler || frame.pc>frame.outer_handler))
            return report("transfer_handler");
        if (frame.transfer_block && !visiting &&
            (frame.pc<frame.loop_start || frame.pc>=frame.handler ||
             !(op.op==Push || op.op==Dup || (op.op==Pop && op.mode==plain) ||
               op.op==Sys || op.op==Lt || op.op==Sleep ||
               (op.op==EndExcept && op.mode==plain))))
            return report("transfer_block");
        const bool recipient=frame.outer_handler && frame.relative_argument;
        const bool observer_retry=port && parked && frame.retry_pc && frame.outer_handler &&
            (recipient ? active==parked->task && frame.retry_pc==parked->pc :
             frame.relative_follower && active==parked->follower && frame.retry_pc==frame.follower_limit+1);
        const bool second_empty=port && parked && active==parked->follower &&
            CiRecipientRetry::accepts(*parked,frame,update) && !next.empty() &&
            next.back().task==parked->task && next.back().frames.size()==1 &&
            next.back().frames.front().resume+1==parked->pc;
        if (observer_retry && !visiting && frame.pc==frame.retry_pc) {
            if (stack.size()!=1 || stack[0].type!=2 || stack[0].bits!=file.code.at(frame.pc-1).arg)
                return report("observer_retry");
            if (!recipient) {
                if (second_empty ? frame.follower_limit+4!=frame.follower_guard :
                    update!=parked->turn+(frame.relative_guard ? 3u : frame.follower_guard ? 2u : 1u))
                    return report("follower_clock_required");
                observer_sleep(frame,true);
                continue;
            }
            if (parked->later_exits==5 && !ready.empty() && ready.front().task==parked->follower &&
                ready.front().frames.size()==1 &&
                CiRecipientRetry::queued(*parked,ready.front().frames.front(),update)) {
                port->before_extension(cursor(),"recipient_clock_required");
                observer_sleep(frame,false);
                continue;
            }
            // In the four closed controls the later exits include the
            // follower, optionally one peer and up to two immediate callees.
            if (!parked->follower || parked->later_exits>4)
                return report("recipient_clock_required");
            const auto deadline=parked->turn+30-parked->later_exits;
            if (update>deadline || (update==deadline && !parked->follower_done))
                return report("recipient_clock_required");
            const bool awake=update==deadline;
            observer_sleep(frame,awake);
            if (awake) parked.reset();
            continue;
        }
        if (recipient && !observer_retry) {
            if (frame.retry_pc) return report("recipient_clock_required");
            if (visiting || frame.pc<frame.loop_start || frame.pc>=frame.handler)
                return report("recipient_context");
            if (op.op==Sleep) {
                // Only paired live observers have a measured retry path.
                if (op.mode!=plain || op.type!=2 || op.arg || frame.pc+2>=frame.handler ||
                    frame.recipient_reads!=7 || stack.size()!=1 || stack[0].type!=2 ||
                    stack[0].bits!=std::bit_cast<Word>(3.f))
                    return report("recipient_timer");
                const auto& literal=file.code.at(frame.pc-1);
                const auto& retry=file.code.at(frame.pc+1);
                if (literal.op!=Push || literal.mode!=plain || literal.type!=2 || literal.arg!=stack[0].bits ||
                    retry.op!=Jz || retry.mode!=plain || retry.type!=1 || retry.arg!=frame.pc-1)
                    return report("recipient_retry");
                if (parked) return report("recipient_overlap");
                parked=ParkedRecipient{update,active,frame.pc,frame.locals.front().bits,stack[0].bits};
                if (port && !ready.empty() && ready.front().frames.size()==1 &&
                    ready.front().frames.front().relative_follower &&
                    ready.front().frames.front().started==frame.started) {
                    observer_sleep(frame,false);
                    continue;
                }
                frame.retry_pc=frame.pc;
                schedule(true);
                continue;
            }
            if (op.op==Jz && (op.arg<=frame.pc || op.arg>frame.handler-2))
                return report("recipient_branch");
            const bool scalar=op.mode==plain && (op.type==1 || op.type==2);
            const bool local=op.mode==plain+1 && op.type==7 &&
                op.arg==std::bit_cast<Word>(float(frame.script.globals+1));
            if (!((op.op==Push && (scalar || local)) || op.op==Sys || op.op==Lt || op.op==Gt || op.op==Jz ||
                  (op.op==Cast && frame.pc==frame.loop_start+1) ||
                  (op.op==Pop && op.mode==plain && op.type==1) ||
                  (op.op==EndExcept && op.mode==plain))) return report("recipient_operation");
        }
        // A separate follower can validate the assigned object in the same
        // turn. Its query is distinct from the recipient's property reads.
        const bool repeat=port && parked && active==parked->follower && !parked->follower_done &&
            frame.relative_follower && frame.outer_handler && !visiting && !frame.retry_pc &&
            frame.iterations==1 && frame.started+1==parked->turn && update==parked->turn+4 &&
            frame.follower_guard && frame.relative_guard && frame.primary_pc && frame.primary_marker &&
            frame.pc>=frame.primary_pc-4 && frame.pc<frame.relative_guard && !next.empty() &&
            next.back().task==parked->task && next.back().frames.size()==1 &&
            next.back().frames.front().resume+1==parked->pc && objects->repeat_companion(parked->object);
        const bool follower=repeat || (frame.relative_follower && frame.outer_handler && !visiting &&
            parked && active!=parked->task && parked->turn==update && frame.started+1==update &&
            frame.pc>=frame.loop_start && frame.pc<frame.handler && !frame.iterations);
        const bool primary=follower && stack.size()==1 && stack[0].type==4 && objects->assigned(stack[0].bits);
        const bool follows_read=primary && op.op==Sys && op.mode==plain && !op.type &&
            (op.arg==249 || op.arg==163);
        const bool follows_cast=primary && op.op==Cast && op.type==4 && frame.pc+1<frame.handler &&
            file.code.at(frame.pc+1).op==Sys && file.code.at(frame.pc+1).arg==249;
        // AND evaluates the distance expression even when the fire test
        // returned false. Keep its boolean below both sets of vector words.
        const bool condition=follower && frame.pc<frame.follower_limit && !stack.empty() &&
            stack.front().type==6 && stack.front().bits<=1;
        const bool position=condition && op.op==Sys && op.mode==plain && !op.type && op.arg==20 &&
            stack.back().type==4 && ((stack.size()==2 && objects->assigned(stack.back().bits)) ||
                                     (stack.size()==5 && objects->marker(stack.back().bits)));
        if (repeat && position && stack.size()==5 && frame.primary_marker!=stack.back().bits)
            return report("follower_marker");
        const bool distance=condition && op.op==Sys && op.mode==plain && !op.type &&
            op.arg==22 && stack.size()==7;
        const bool resumed=port && parked && active==parked->follower && frame.relative_follower &&
            frame.outer_handler && !visiting && !frame.retry_pc && frame.follower_limit &&
            (second_empty || (!frame.iterations && update==parked->turn+1));
        if (resumed && (!frame.follower_guard || second_empty) &&
            frame.pc==frame.follower_limit+4 && op.op==Cast) {
            const auto target=empty_follower_guard(file,frame);
            if (!target || (second_empty && (frame.follower_guard!=frame.pc || target+4!=frame.relative_guard)))
                return report("follower_guard");
            frame.follower_guard=frame.pc;
            frame.follower_limit=target;
        }
        const bool guarded=resumed && frame.follower_guard && frame.pc>=frame.follower_guard &&
            frame.pc<=frame.follower_guard+10;
        const bool second_wake=port && parked && active==parked->follower && frame.relative_follower &&
            frame.outer_handler && !frame.iterations && !visiting && !frame.retry_pc &&
            update==parked->turn+2 && frame.follower_guard && frame.follower_limit;
        if (second_wake && !frame.relative_guard && frame.pc==frame.follower_limit+4 && op.op==Cast) {
            const auto pause=relative_follower_guard(file,frame);
            if (!pause || stack.size()!=1 || stack[0].type!=4 || stack[0].bits!=parked->object ||
                !objects->watched_relative(parked->object) || next.empty() || next.back().task!=parked->task ||
                next.back().frames.size()!=1 || next.back().frames.front().resume+1!=parked->pc)
                return report("relative_follower_guard");
            port->before_extension(cursor(),"loop_context");
            frame.relative_guard=frame.pc;
            frame.follower_limit=pause;
        }
        const bool relative_read=second_wake && frame.relative_guard &&
            frame.pc>=frame.relative_guard && frame.pc<=frame.relative_guard+5;
        if ((follower || (resumed && frame.follower_guard) || (second_wake && frame.relative_guard)) &&
            frame.follower_limit && frame.pc==frame.follower_limit+1 && op.op==Sleep) {
            // Strict probes still expose the pending request and both stacks.
            if (op.mode!=plain || op.type!=2 || op.arg || stack.size()!=1 || stack[0].type!=2 ||
                frame.pc+1>=frame.handler) return report("follower_timer");
            const auto& literal=file.code.at(frame.pc-1);
            const auto& retry=file.code.at(frame.pc+1);
            const auto seconds=std::bit_cast<float>(stack[0].bits);
            if (!std::isfinite(seconds) || seconds<0 || literal.op!=Push || literal.mode!=plain ||
                literal.type!=2 || literal.arg!=stack[0].bits || retry.op!=Jz || retry.mode!=plain ||
                retry.type!=1 || retry.arg!=frame.pc-1) return report("follower_retry");
            if (!port || seconds!=.1f || (follower && parked->follower && !repeat) ||
                next.empty() || next.back().task!=parked->task || next.back().frames.size()!=1 ||
                next.back().frames.front().resume+1!=parked->pc)
                return report("follower_clock_required");
            parked->follower=active;
            observer_sleep(frame,false);
            continue;
        }
        const bool start_timers=frame.opening_guard && !frame.timer_child && !visiting &&
            op.op==Call && op.mode==2 && op.type==1 && frame.pc==frame.loop_start+13 &&
            frame.home_child && !ready.empty() && ready.back().task==frame.home_child;
        const bool test_signal=frame.opening_guard && frame.timer_child && !visiting &&
            op.op==Eq && frame.pc==frame.loop_start+16;
        const bool attaching=frame.abode_start && frame.outer_handler && !visiting &&
            frame.pc>=frame.loop_start && frame.pc<frame.handler && frame.pc<=frame.abode_start+25;
        const bool watching=frame.watch_signal && frame.opening_worker>=2 && !visiting &&
            frame.outer_handler && frame.pc>=frame.loop_start &&
            frame.pc<=frame.loop_start+(frame.opening_worker==2?199:298);
        if (frame.watch_signal && frame.opening_worker>=2 && !watching && !site_retry)
            return report("watch_order");
        const bool late_watch=frame.worker_watch.signal && frame.outer_handler && !visiting &&
            frame.pc>=frame.loop_start && frame.pc<frame.handler &&
            (!frame.iterations || (site_retry && frame.iterations==update-17));
        if (frame.worker_watch.signal && !late_watch && !site_retry) return report("worker_retry");
        if (frame.outer_handler && !start_timers && !test_signal && !attaching && !watching && !late_watch &&
            !recipient && !follows_read && !follows_cast && !guarded && !relative_read &&
            !position && !distance && !(condition && op.op==And && stack.size()==2) &&
            !frame.transfer_block && !visiting &&
            (frame.pc<frame.loop_start || frame.pc>=frame.handler ||
             (!bw_loop && !frame.array_base && op.op!=Push && op.op!=Pop && op.op!=OffsetPush && op.op!=OffsetPop &&
              op.op!=Add && op.op!=Lt && op.op!=Jmp && op.op!=Jz && op.op!=EndExcept &&
              !(op.op==Sleep && frame.pc==frame.loop_start+1) &&
              !(frame.locals.size()==1 && (op.op==Eq || (op.op==Sys && op.arg==484))))))
            return report("loop_context");
        switch (op.op) {
        case End:
            if (resident_checkpoint) return report("resident_checkpoint_unreached");
            if (visiting) return report("unterminated_handler");
            if (op.mode || op.arg || op.type || !stack.empty()) return report("return_state");
            if (objects) for (const auto& value:frame.locals)
                if (!objects->end_local(value)) return report("reference_budget");
            if (objects && frame.owns_direct) {
                for (const auto& value:frame.locals)
                    if (value.type==4 && objects->direct_handle(value.bits))
                        objects->change_local(value.bits,0);
            }
            if (frames.size()==1) finish_marker_task(frame.marker_parent);
            if (frames.size()==1 && parked && parked->follower && active>=parked->follower) {
                ++parked->later_exits;
                if (active==parked->follower) parked->follower_done=true;
            }
            if (frame.relative_timer && callers.contains(active))
                callers.at(active).frames.back().relative_turn=update+1;
            frames.pop_back();
            ++steps;
            if (frames.empty()) {
                if (objects) objects->finish_task(active,globals);
                if (auto it=callers.find(active);it!=callers.end()) {
                    if (file.version==8) {
                        for (auto& queued:next) note_return(queued);
                        for (auto& item:callers) note_return(item.second);
                    }
                    auto& caller=it->second;
                    auto& parent=caller.frames.back();
                    parent.resume=parent.pc;
                    parent.pc=parent.handler;
                    // A returning task regains its original place on the
                    // following update, even after nested or concurrent calls.
                    auto where=std::lower_bound(next.begin(),next.end(),caller.task,
                        [](const Runnable& r, Word task){return r.task<task;});
                    next.insert(where,std::move(caller));
                    callers.erase(it);
                }
                schedule(false);
            }
            continue;
        case Call:
            if (visiting) return report("handler_call");
            if (op.type!=1) return report("call_context");
            if (classify_call(file.version,op.mode)==CallKind::async) {
                // A woken second task can queue children at the end of this
                // update. Older siblings retain their place ahead of them.
                const bool after_wait=file.version==8 && active==2 && !restored &&
                    frames.size()==1 && frame.started==2 && !frame.retry_pc &&
                    (frame.deadline==5 || (guard_deadline==6 && frame.deadline==6)) &&
                    update==frame.deadline && !parameter_starts &&
                    wait_updates.size()==1 && wait_updates[0]==frame.deadline-3 &&
                    (callers.empty() || (child_of(3) && calls==1));
                // After the guarded worker returns, the root can hand one
                // town to a new child. The synchronous child and its three
                // siblings must keep their place. Count only this batch.
                const bool handoff=file.version==8 && active==1 && !restored && frames.size()==1 &&
                    !parameter_starts && calls==1 && child_of(3) && guard_retries+1==guard_deadline &&
                    (guard_deadline==5 || guard_deadline==6) && update==guard_deadline+1 &&
                    wait_updates.size()==1 && wait_updates.front()==guard_deadline-3 &&
                    next.empty() && ready.size()==4+town_batch &&
                    ready.front().task==4 && starts.size()==5+town_batch && next_task==8+town_batch;
                const bool bw_caller=file.version==7 && objects && objects->measures_waits() &&
                    callers.contains(active) && frame.started && frame.started<=update &&
                    frames.size()==1 && !frame.retry_pc;
                const bool bw_group=file.version==7 && objects && objects->measures_waits() &&
                    !restored && active!=1 && !callers.contains(active) && frames.size()==1 &&
                    frame.started && update==frame.started+1 && !frame.retry_pc && !frame.outer_handler &&
                    !frame.script.parameters && (stack.size()==6 || frame.marker_workers);
                const auto opening_handles=file.version==8 && objects && objects->measures_waits() &&
                    !restored && frames.size()==1 && !callers.contains(active) && frame.handler &&
                    !frame.outer_handler && !frame.retry_pc && !frame.script.parameters &&
                    !frame.companion_child && frame.opening_starts<3 && stack.size()==3 &&
                    stack[0].type==4 ? objects->opening_start_handles(active) : std::nullopt;
                const bool opening_start=opening_handles &&
                    (frame.opening_starts || stack[0].bits==(*opening_handles)[0]);
                const bool transfer=!opening_start && file.version==8 && objects && objects->measures_waits() && !restored &&
                    active!=1 && !callers.contains(active) && frame.started && frame.handler &&
                    !frame.outer_handler && frames.size()==1 && !frame.script.parameters &&
                    !frame.companion_child && stack.size()==3 && stack[0].type==4 &&
                    objects->placement105(stack[0].bits);
                const bool town_start=file.version==8 && objects && objects->measures_waits() && !restored &&
                    frames.size()==1 && frame.handler && !frame.outer_handler && !frame.script.parameters &&
                    !frame.retry_pc && !frame.town_second_pc && !stack.empty() && stack.back().type==4 &&
                    objects->created_town(stack.back().bits);
                const bool relative=file.version==8 && objects && !restored && frames.size()==1 &&
                    frame.relative_turn==update && !frame.outer_handler && !frame.retry_pc &&
                    objects->after_relative_pause() && (!frame.follow_start || frame.follow_start==frame.pc);
                const bool home_start=file.version==8 && objects && objects->measures_waits() && !restored &&
                    !callers.contains(active) && frames.size()==1 && frame.handler && !frame.outer_handler &&
                    !frame.retry_pc && !frame.script.parameters && frame.opening_starts==3 && !frame.home_child &&
                    frame.pc==frame.opening_first_pc+20 && frame.pc<frame.handler;
                if (!objects || (!after_wait && !handoff && !bw_group && !start_placed && !transfer && !relative &&
                    !town_start && !opening_start && !home_start && !start_timers &&
                    ((active!=1 && !bw_caller) || !wait_updates.empty())))
                    return report("call_context");
                const auto found=definitions.find(op.arg);
                if (found==definitions.end()) return report("start_target");
                const auto& target=*found->second;
                const bool triple=target.kind==2 && target.parameters==3;
                if ((after_wait || handoff) && (triple || op.arg==id ||
                    (handoff && op.arg==ready.front().frames.back().script.id) ||
                    std::find(starts.begin(),starts.end(),op.arg)!=starts.end()))
                    return report("child_target");
                const bool receives_town=handoff && !town_batch;
                if (start_timers) {
                    if (starts.size()>=32 || !objects->measures_waits() || restored ||
                        frames.size()!=1 || callers.contains(active) ||
                        std::find(starts.begin(),starts.end(),target.id)!=starts.end() ||
                        !opening_timer_worker(file,frame,target,globals,*objects)) return report("loop_context");
                    if (port) port->before_extension(cursor(),"loop_context");
                } else if (home_start) {
                    const auto& load=file.code.at(frame.pc-1);
                    if (load.op!=Push || load.mode!=2 || load.type!=7 ||
                        load.arg!=file.code.at(frame.opening_first_pc-1).arg || stack.size()!=1 ||
                        stack[0].type!=4 || !objects->can_start_home_worker(active,stack[0].bits))
                        return report("home_start_argument");
                    if (target.id==frame.script.id || !home_worker_header(file,target) ||
                        std::find(starts.begin(),starts.end(),target.id)!=starts.end())
                        return report("home_start_target");
                } else if (opening_start) {
                    if (auto stop=opening_start_block(file,frame,definitions,*opening_handles)) return report(stop);
                } else if (town_start) {
                    const bool second=frame.town_first_pc!=0;
                    if (target.id==frame.script.id || !town_worker_header(file,target,second))
                        return report("town_start_target");
                    if (stack.size()!=target.parameters || frame.pc<frame.script.start+stack.size() ||
                        (second && frame.pc!=frame.town_first_pc+12) ||
                        !objects->town_arguments(active,stack,frame.town_first_marker))
                        return report("town_start_arguments");
                    for (Word i=0;i<stack.size();++i) {
                        const auto& load=file.code.at(frame.pc-stack.size()+i);
                        if (load.op!=Push || load.mode!=2 || load.type!=7 ||
                            !(std::bit_cast<float>(load.arg)>frame.script.globals) ||
                            !reference_slot(file,frame,load.arg,0,LocalQuery::create_town))
                            return report("town_start_source");
                    }
                    if (!second) {
                        if (frame.pc+12>=frame.handler || frame.pc+12>=file.code.size())
                            return report("town_start_sequence");
                        const auto& sibling=file.code[frame.pc+12];
                        if (sibling.op!=Call || sibling.mode!=2 || sibling.type!=1 ||
                            sibling.arg==target.id || !definitions.contains(sibling.arg) ||
                            !town_worker_header(file,*definitions.at(sibling.arg),true))
                            return report("town_start_sequence");
                    }
                } else if (relative) {
                    if (target.kind!=1 || target.id==frame.script.id ||
                        target.parameters!=unsigned(!frame.follow_start) || target.start+2>=file.code.size() ||
                        file.code.at(target.start).op!=Except) return report("start_target");
                    if (!frame.follow_start) {
                        if (stack.size()!=1 || stack[0].type!=4 || !objects->relative_creature(stack[0].bits))
                            return report("relative_start_argument");
                        const auto& pop=file.code.at(target.start+1);
                        const auto& yield=file.code.at(target.start+2);
                        if (target.locals.size()!=1 || pop.op!=Pop || pop.mode!=plain+1 || pop.type!=2 ||
                            pop.arg!=target.globals+1 || yield.op!=EndExcept || yield.mode!=plain+1 ||
                            yield.type!=1 || yield.arg) return report("start_parameter_slot");
                    }
                } else if (transfer) {
                    if (target.kind!=1 || target.parameters!=3 || target.locals.size()<3 ||
                        target.id==frame.script.id || target.start+3>=file.code.size() ||
                        file.code.at(target.start).op!=Except) return report("start_target");
                    if (!objects->transferable_companion(stack[0].bits) || stack[1].type!=4 || stack[2].type!=4 ||
                        !objects->marker(stack[1].bits) || !objects->marker(stack[2].bits) ||
                        stack[1].bits==stack[2].bits) return report("start_arguments");
                    for (Word i=0;i<3;++i) {
                        const auto& pop=file.code.at(target.start+1+i);
                        if (pop.op!=Pop || pop.mode!=plain+1 || pop.type!=2 || pop.arg!=target.globals+1+i)
                            return report("start_parameter_slot");
                    }
                } else if (start_placed) {
                    if (!frame.marker_parent || frame.retry_pc || frames.size()!=1 || restored)
                        return report("placed_start_scope");
                    if (frame.placed_call) {
                        // The same worker can send a new object on its next
                        // pass. An outstanding invocation still owns its slot.
                        auto previous=[&](const Runnable& task) { return task.task==frame.placed_task; };
                        const bool resumed=frame.cycle_at && frame.can_chain_pause && frame.deadline==update;
                        if (!frame.iterations || frame.pc!=frame.placed_call || frame.placed_at==update ||
                            !frame.placed_pause || (!resumed && frame.deadline+1!=update) ||
                            frame.condition_turn!=update ||
                            !frame.placed_checked || stack.size()!=1 || stack[0].bits!=frame.placed_checked ||
                            !marker_parent_parked(frame.marker_parent,active,resumed ? frame.cycle_at : 0) ||
                            child_of(frame.placed_task) ||
                            std::any_of(ready.begin(),ready.end(),previous) ||
                            std::any_of(next.begin(),next.end(),previous))
                            return report("placed_start_scope");
                    } else if (frame.iterations || frame.deadline!=update) return report("placed_start_scope");
                    if (target.kind!=1 || target.parameters!=1 || target.id==frame.script.id)
                        return report("start_target");
                } else if (bw_group) {
                    if (target.kind!=1 || target.id==frame.script.id ||
                        (target.parameters!=6 && target.parameters)) return report("start_target");
                } else if (!triple && (target.kind!=1 || target.parameters!=unsigned(receives_town)))
                    return report("start_target");
                if (stack.size()!=target.parameters) return report("start_arity");
                if (bw_group && target.parameters) {
                    if (frame.marker_workers>=2 || frame.marker_siblings) return report("start_scope");
                    if (target.locals.size()<6 || target.start+6>=file.code.size() ||
                        file.code.at(target.start).op!=Except) return report("start_parameter_slot");
                    for (Word i=0;i<6;++i) {
                        const auto& pop=file.code.at(target.start+1+i);
                        if (pop.op!=Pop || pop.mode!=1 || pop.type!=2 || pop.arg!=target.globals+1+i)
                            return report("start_parameter_slot");
                        if (stack[i].type!=4 || !objects->marker(stack[i].bits))
                            return report("start_marker_required");
                    }
                }
                if (receives_town || start_placed) {
                    if (start_placed && (stack.front().type!=4 || !objects->placed_subtype5(stack.front().bits)))
                        return report("start_placed_required");
                    if (receives_town && (stack.front().type!=4 || !objects->town(stack.front().bits)))
                        return report("start_town_required");
                    if (target.locals.empty() || target.start+1>=file.code.size())
                        return report("start_parameter_slot");
                    const auto& bind=file.code.at(target.start+1);
                    if (file.code.at(target.start).op!=Except || bind.op!=Pop ||
                        bind.mode!=plain+1 || bind.type!=2 || bind.arg!=target.globals+1)
                        return report("start_parameter_slot");
                }
                if (triple && (stack[0].type!=4 || !objects->marker(stack[0].bits) ||
                    stack[1].type!=2 || stack[2].type!=2 ||
                    !std::isfinite(std::bit_cast<float>(stack[1].bits)) ||
                    !std::isfinite(std::bit_cast<float>(stack[2].bits)))) return report("start_arguments");
                if (opening_start) {
                    if (starts.size()>29+frame.opening_starts) return report("start_scope");
                    if (!frame.opening_starts) frame.opening_first_pc=frame.pc;
                    ++frame.opening_starts;
                } else if (town_start) {
                    if (starts.size()>=32) return report("start_scope");
                    if (frame.town_first_pc) frame.town_second_pc=frame.pc;
                    else {
                        frame.town_first_pc=frame.pc;
                        frame.town_first_marker=stack.front().bits;
                    }
                } else if (transfer || start_placed || relative || home_start || start_timers) {
                    // This is a history of calls, including finished tasks.
                    // A repeat dispatch already proved the old child left
                    // both queues, and consumes at least one world tick.
                    const bool repeat=port && file.version==7 && start_placed && frame.placed_call;
                    if (starts.size()>=(repeat ? max_live_updates : 32u)) return report("start_scope");
                    if (home_start) frame.home_child=next_task;
                    if (start_timers) frame.timer_child=next_task;
                    if (start_placed) {
                        frame.placed_call=frame.pc;
                        frame.placed_task=next_task;
                        frame.placed_at=update;
                    }
                } else if (bw_group) {
                    // Budgets per parent and for the entire scheduler. A
                    // peer's pending timer cannot block a ready worker.
                    if (starts.size()>=32) return report("start_scope");
                    if (target.parameters) ++frame.marker_workers;
                    else if (frame.marker_workers!=2 || frame.marker_siblings>=3) return report("start_scope");
                    else ++frame.marker_siblings;
                } else if (handoff) {
                    if (town_batch>=8) return report("start_scope");
                } else if (triple ? parameter_starts>=11 :
                           starts.size()-parameter_starts>=(after_wait ? 5u : 2u))
                    return report("start_scope");
                if (handoff) ++town_batch;
                if (triple) ++parameter_starts;
                const Word task=next_task++;
                if (transfer) frame.companion_child=task;
                ready.push_back({task,{}});
                ready.back().frames.emplace_back(target);
                auto& child=ready.back().frames.back();
                if (relative) {
                    child.relative_argument=!frame.follow_start;
                    child.relative_follower=frame.follow_start!=0;
                    if (frame.follow_start) frame.relative_turn=0;
                    else frame.follow_start=frame.pc+1;
                }
                if (transfer) {
                    child.transferred_companion=stack.front().bits;
                    child.transferred_marker=stack[1].bits;
                }
                if (opening_start) child.opening_worker=frame.opening_starts;
                if (home_start) child.worker_watch.role=CiWorkerWatch::Role::home;
                if (start_timers) child.worker_watch.role=CiWorkerWatch::Role::timer;
                child.placed_argument=start_placed;
                if (town_start && !frame.town_second_pc) child.town_worker=true;
                if (town_start && frame.town_second_pc) child.selection_worker=true;
                if (bw_group) child.marker_parent=active;
                if (start_placed) child.marker_parent=frame.marker_parent;
                child.started=update;
                child.stack.assign(stack.rbegin(),stack.rend());
                stack.clear();
                starts.push_back(op.arg);
                ++frame.pc;
                ++steps;
                continue;
            }
            if (guard_deadline || (objects && objects->measures_waits() &&
                (!stack.empty() || !starts.empty() || typed_calls || objects->companion_setup(active) ||
                 (file.version==7 && frame.handler)))) {
                if (frames.size()!=1 || !frame.handler || frame.outer_handler || frame.retry_pc)
                    return report("call_context");
                const auto& handler=file.code.at(frame.handler);
                if (handler.op!=IterExcept || handler.mode!=plain || handler.type!=1 || handler.arg)
                    return report("call_context");
                const auto found=definitions.find(op.arg);
                if (found==definitions.end() || op.arg==id || op.arg==frame.script.id ||
                    std::find(starts.begin(),starts.end(),op.arg)!=starts.end())
                    return report("child_target");
                const auto& child=*found->second;
                const bool triple=child.kind==2 && child.parameters==3;
                const bool companion=file.version==8 && child.kind==1 && child.parameters==1;
                const bool no_arguments=child.kind==1 && !child.parameters;
                if (!triple && !no_arguments && !companion) return report("child_target");
                if (stack.size()!=child.parameters) return report("call_arity");
                if (companion && (stack[0].type!=4 || !objects->named_companion(stack[0].bits)))
                    return report("call_companion_required");
                if (!triple) for (const auto& sibling:ready) {
                    const auto& pending=sibling.frames.back();
                    if (pending.script.id!=op.arg) continue;
                    // A sibling may still have the incoming argument on
                    // its stack, or have bound it before its first yield.
                    if (!companion || !callers.contains(sibling.task)) return report("child_target");
                    const Value* other=nullptr;
                    if (pending.started==update && pending.pc==child.start && pending.stack.size()==1)
                        other=&pending.stack[0];
                    else if (pending.started+1==update && pending.handler && pending.pc==pending.handler &&
                             pending.resume==child.start+5 && pending.stack.empty() &&
                             pending.locals.size()==2 && !pending.retry_pc && !pending.outer_handler &&
                             !pending.deadline && objects->named_companion(pending.locals[0].bits))
                        other=&pending.locals[0];
                    if (!other || other->type!=4 || other->bits==stack[0].bits) return report("child_target");
                }
                if (triple) {
                    if (stack[0].type!=4 || !objects->marker(stack[0].bits) ||
                        stack[1].type!=2 || stack[2].type!=2 ||
                        !std::isfinite(std::bit_cast<float>(stack[1].bits)) ||
                        !std::isfinite(std::bit_cast<float>(stack[2].bits)))
                        return report("call_arguments");
                }
                if (triple || companion) {
                    if (child.locals.size()<child.parameters ||
                        std::size_t(child.start)+child.parameters>=file.code.size() ||
                        file.code.at(child.start).op!=Except) return report("call_parameter_slot");
                    for (Word i=1;i<=child.parameters;++i) {
                        const auto& bind=file.code.at(child.start+i);
                        if (bind.op!=Pop || bind.mode!=plain+1 || bind.type!=2 ||
                            bind.arg!=child.globals+i) return report("call_parameter_slot");
                    }
                }
                // Validate the entire transfer before consuming the caller's
                // stack. The first parameter must be the first POP in the callee.
                if (callers.size()>=32) return report("call_depth");
                const Word task=next_task++;
                ready.push_back({task,{}});
                auto& callee=ready.back().frames.emplace_back(child);
                callee.started=update;
                callee.stack.assign(stack.rbegin(),stack.rend());
                stack.clear();
                ++frame.pc;
                callers.emplace(task,Runnable{active,std::move(frames)});
                typed_calls|=(triple || companion);
                ++steps;
                ++calls;
                schedule(false);
                continue;
            }
            if (!stack.empty()) return report("call_context");
            ++frame.pc;
            enter(op.arg);
            ++steps;
            ++calls;
            continue;
        case Except: {
            if (op.mode!=plain || op.type!=1 || op.arg<=frame.pc || visiting)
                return report("handler_context");
            if (frame.handler) {
                auto empty=[&](Word pc) {
                    const auto& terminal=file.code.at(pc);
                    return terminal.op==IterExcept && terminal.mode==plain &&
                           terminal.type==1 && !terminal.arg;
                };
                // Only the measured 12-member Land1 loop. A valid
                // script and town were matched before enabling the group.
                if (port && objects && file.version==7 && !restored && !frame.outer_handler &&
                    frame.script.id==185 && frame.pc==46545 && op.arg==frame.pc+42 &&
                    op.arg<frame.handler && empty(op.arg) && !frame.iterations && stack.empty() &&
                    variable(181).type==4 && variable(237).type==4 && variable(196).type==2 &&
                    !variable(196).bits && objects->welcome_invitation(active,variable(181).bits,
                                                                       variable(237).bits)) {
                    frame.welcome=true;
                    frame.outer_handler=frame.handler;
                    frame.loop_start=frame.pc+1;
                    frame.handler=op.arg;
                    break;
                }
                const bool marker_worker=file.version==7 && frame.script.parameters==6 && frame.locals.size()>=6 &&
                    objects && std::all_of(frame.locals.begin(),frame.locals.begin()+6,[&](const auto& v){
                        return v.type==4 && objects->marker(v.bits);
                    });
                const bool listener=file.version==7 && !frame.script.parameters && frame.locals.size()==2 &&
                    std::all_of(frame.locals.begin(),frame.locals.end(),[](const auto& v){
                        return v.type==2 && !v.bits;
                    });
                const bool worker=file.version==7 && objects && objects->measures_waits() && active!=1 &&
                    frames.size()==1 && !callers.contains(active) &&
                    (listener || marker_worker || (frame.locals.empty() && !frame.script.parameters)) &&
                    frame.started && update==frame.started+1;
                if (!objects || restored || (!worker && file.version!=8) || !stack.empty() || frame.outer_handler ||
                    op.arg>=frame.handler || !empty(frame.handler) ||
                    frame.iterations) return report("handler_context");
                if (frame.transferred_companion &&
                    objects->can_read_transfer(frame.transferred_companion)) {
                    if (frame.array_base || frame.reference || frame.pc+2>=op.arg)
                        return report("transfer_block");
                    frame.transfer_block=true;
                } else if (frame.home_child && file.version==8) {
                    if (frames.size()!=1 || ready.empty() || ready.back().task!=frame.home_child ||
                        !opening_prologue(file,frame,globals,*objects)) return report("handler_context");
                    if (port) port->before_extension(cursor(),"handler_context");
                    frame.opening_guard=true;
                } else if (frame.opening_worker) {
                    if (frames.size()!=1 || callers.contains(active) || update!=frame.started+1 ||
                        !(frame.watch_signal=opening_watch(file,frame,globals,*objects,active)))
                        return report("handler_context");
                    if (frame.opening_worker==1) {
                        if (ready.size()<3 || ready[0].task!=active+1 || ready[1].task!=active+2 ||
                            ready[2].task!=active+3 || ready[0].frames.size()!=1 || ready[1].frames.size()!=1 ||
                            ready[0].frames[0].opening_worker!=2 || ready[1].frames[0].opening_worker!=3 ||
                            ready[2].frames.size()!=1 || !home_worker_header(file,ready[2].frames.front().script))
                            return report("watch_order");
                        if (port) port->before_extension(cursor(),"handler_context");
                    } else if (next.empty() || next.back().task!=active-1 || next.back().frames.size()!=1 ||
                        next.back().frames.front().opening_worker+1!=frame.opening_worker ||
                        next.back().frames.front().watch_signal!=frame.watch_signal ||
                        !next.back().frames.front().retry_pc) return report("watch_order");
                } else if (frame.worker_watch.role!=CiWorkerWatch::Role::none) {
                    const bool home=frame.worker_watch.role==CiWorkerWatch::Role::home;
                    if (frames.size()!=1 || callers.contains(active) || !objects->measures_waits() ||
                        frame.started!=16 || update!=17 || frame.reference || frame.array_base ||
                        next.empty() || next.back().task!=active-1 || next.back().frames.size()!=1)
                        return report("handler_context");
                    const auto& previous=next.back().frames.front();
                    const auto signal=home ? previous.watch_signal : previous.worker_watch.signal;
                    if (!frame.worker_watch.accepts(file,frame.script,frame.pc,frame.handler,signal) ||
                        signal>=globals.size() || globals[signal-1].type!=2 || globals[signal-1].bits ||
                        globals[signal-2].type!=4 || globals[signal].type!=4)
                        return report("handler_context");
                    if (home) {
                        if (previous.opening_worker!=3 || !previous.retry_pc || ready.empty() ||
                            ready.front().task!=active+1 || ready.front().frames.size()!=1 ||
                            ready.front().frames.front().worker_watch.role!=CiWorkerWatch::Role::timer ||
                            frame.locals[0].type!=4 || !objects->home_watch_ready(active,frame.locals[0].bits))
                            return report("handler_context");
                        if (port) port->before_extension(cursor(),"handler_context");
                    } else if (previous.worker_watch.role!=CiWorkerWatch::Role::home || previous.iterations!=1 ||
                               previous.resume!=previous.loop_start || globals[signal-4].type!=2 ||
                               globals[signal-4].bits || !objects->named_watch_ready(active,globals[signal].bits,
                               globals[signal-2].bits,frame.locals)) return report("handler_context");
                    frame.worker_watch.signal=signal;
                } else if (frame.link_stride) {
                    if (frames.size()!=1 || callers.contains(active) || !selection_wait(file,frame,globals))
                        return report("handler_context");
                } else if (frame.town_worker) {
                    if (frames.size()!=1 || callers.contains(active) ||
                        !abode_assignment(file,frame,globals,*objects,update))
                        return report("handler_context");
                    if (port) port->before_extension(cursor(),"handler_context");
                } else if (!empty(op.arg)) return report("handler_context");
                else if (frame.relative_argument) {
                    // This task has already bound the only parameter and
                    // yielded once. Only enter a forward validity guard.
                    if (frame.pc!=frame.script.start+3 || frame.started+1!=update ||
                        frame.locals.size()!=1 || frame.locals[0].type!=4 ||
                        !objects->initial_recipient(frame.locals[0].bits) ||
                        frame.reference || frame.array_base || frame.pc+6>=op.arg)
                        return report("recipient_context");
                    const auto& load=file.code.at(frame.pc+1);
                    const auto& cast=file.code.at(frame.pc+2);
                    const auto& valid=file.code.at(frame.pc+3);
                    const auto& branch=file.code.at(frame.pc+4);
                    if (load.op!=Push || load.mode!=plain+1 || load.type!=7 ||
                        load.arg!=std::bit_cast<Word>(float(frame.script.globals+1)) ||
                        cast.op!=Cast || cast.mode!=plain || cast.type!=4 || cast.arg ||
                        valid.op!=Sys || valid.mode!=plain || valid.type || valid.arg!=249 ||
                        branch.op!=Jz || branch.mode!=plain+1 || branch.type!=1 || branch.arg!=op.arg-2)
                        return report("recipient_validity");
                } else if (frame.array_base) {
                    if (!offset_loop(file,frame,*objects)) return report("array_loop");
                } else if (worker || frame.locals.size()==1) {
                    // Scalar guard with optional local countdown or second global signal.
                    if (frame.pc+4>=op.arg || file.code.at(frame.pc+1).op!=Push ||
                        file.code.at(frame.pc+2).op!=Push || file.code.at(frame.pc+3).op!=Eq)
                        return report("handler_context");
                    Word branch=frame.pc+4;
                    if (worker && (marker_worker || listener || file.code.at(branch).op==Push)) {
                        const auto& flag=file.code.at(frame.pc+1);
                        const auto& zero=file.code.at(frame.pc+2);
                        if (flag.mode!=1 || flag.type!=2 || !flag.arg || flag.arg>frame.script.globals ||
                            zero.mode || zero.type!=2 || zero.arg) return report("worker_guard");
                        const auto& count=file.code.at(branch);
                        if (marker_worker && count.op==Push) {
                            if (branch+4>=op.arg || count.mode!=1 || count.type!=2 ||
                                count.arg<=frame.script.globals+6 ||
                                count.arg>frame.script.globals+frame.locals.size())
                                return report("worker_countdown");
                            const auto& initial=variable(count.arg);
                            const auto number=std::bit_cast<float>(initial.bits);
                            const auto& rhs=file.code.at(branch+1);
                            if (initial.type!=2 || !(number>=1 && number<=16 && std::trunc(number)==number) ||
                                rhs.op!=Push || rhs.mode || rhs.type!=2 || rhs.arg ||
                                file.code.at(branch+2).op!=Ne || file.code.at(branch+3).op!=Or)
                                return report("worker_countdown");
                            frame.countdown=true;
                            branch+=4;
                        } else if (!listener && count.op==Push) {
                            if (branch+4>=op.arg || count.mode!=1 || count.type!=2 ||
                                !count.arg || count.arg>frame.script.globals || count.arg==flag.arg)
                                return report("dual_guard_slot");
                            const auto& one=file.code.at(branch+1);
                            if (one.op!=Push || one.mode || one.type!=2 || one.arg!=std::bit_cast<Word>(1.f) ||
                                file.code.at(branch+2).op!=Eq || file.code.at(branch+3).op!=Or)
                                return report("dual_guard_shape");
                            frame.poll_flags={flag.arg,count.arg};
                            branch+=4;
                        }
                    }
                    if (file.code.at(branch).op!=Jz || file.code.at(branch).arg!=op.arg-2)
                        return report("handler_context");
                    frame.listener=listener;
                } else if (port && file.version==8 && frame.locals.size()==7 && update==18 &&
                           frame.started+1==update && frames.size()==1 && callers.contains(active) &&
                           !frame.reference && !frame.array_base && objects->offset_ready(active)) {
                    const auto& suspended=callers.at(active);
                    if (suspended.task>=active || suspended.frames.size()!=1) return report("handler_context");
                    const auto& parent=suspended.frames.front();
                    if (parent.script.globals!=frame.script.globals || parent.script.parameters ||
                        parent.locals.size()!=6 || !parent.stack.empty() || parent.reference ||
                        parent.pc<parent.script.start+3 || parent.pc+2>=parent.handler)
                        return report("handler_context");
                    for (Word i=parent.pc-3;i<=parent.pc+2;++i) {
                        const auto& call=file.code.at(i);
                        if (call.op!=Call || call.mode!=1 || call.type!=1 ||
                            (call.arg==frame.script.id)!=(i==parent.pc-1)) return report("handler_context");
                    }
                    const auto slots=CiOffsetLoop::anchors(file,frame.script,frame.pc,frame.handler);
                    if (!slots || !std::all_of(frame.locals.begin(),frame.locals.end(),
                            [](const Value& v){return v.type==2 && !v.bits;})) return report("handler_context");
                    for (Word i:*slots)
                        if (i>globals.size() || file.global_continuation.at(i-1) ||
                            globals[i-1].type!=4 || !objects->marker(globals[i-1].bits))
                            return report("handler_context");
                    if (globals[(*slots)[0]-1].bits==globals[(*slots)[1]-1].bits) return report("handler_context");
                    port->before_extension(cursor(),"handler_context");
                    frame.offset_placements=true;
                    frame.array_base=frame.script.globals+1;
                } else if (placement_loop(file,frame,*objects)) {
                    frame.placing_markers=true;
                    frame.array_base=frame.script.globals+1;
                } else if (frame.locals.size()!=2) return report("handler_context");
                frame.outer_handler=frame.handler;
                frame.loop_start=frame.pc+1;
            } else if (frame.pc!=frame.script.start) return report("handler_context");
            frame.handler=op.arg;
            break;
        }
        case EndExcept:
            if (visiting || !frame.handler || op.arg || op.type!=1 || (op.mode!=plain && op.mode!=plain+1))
                return report("handler_context");
            if (op.mode==plain+1) {
                if (frame.outer_handler) return report("loop_context");
                if (!stack.empty()) return report("yield_stack");
                if (resident_checkpoint && update==resident_checkpoint->ticks) {
                    // Replay just the bounded setup on the temporary host. Bind
                    // handles only after reaching exactly the saved yield.
                    const auto& task=resident_checkpoint->tasks.front();
                    diag.expect("resident_pc",frame.pc+1,task.pc,"Different suspended instruction.");
                    diag.expect("resident_handler",frame.handler,task.handlers[0],"Different saved handler.");
                    diag.expect("resident_steps",steps+handler_steps+1,resident_checkpoint->instructions,
                                "Different instruction history.");
                    for (std::size_t i=0;i<globals.size();++i) {
                        const auto& value=resident_checkpoint->globals[i+1];
                        diag.check(value.type==4 && value.bits==i+1 && globals[i].type==value.type &&
                                   globals[i].bits==value.bits,"resident_slot",i+1,"matched",
                                   "Different saved resident handle.");
                    }
                    return 0;
                }
                frame.resume=frame.pc+1;
                frame.pc=frame.handler;
                ++yields;
                ++steps;
                schedule(true);
                continue;
            }
            if (frame.outer_handler && (!stack.empty() || frame.pc+2!=frame.handler))
                return report("loop_context");
            if (frame.transfer_block) frame.transferred_companion=frame.transferred_marker=0;
            frame.handler=frame.outer_handler;
            frame.outer_handler=0;
            frame.transfer_block=false;
            frame.opening_guard=false;
            frame.transfer_pause_pc=0;
            if (frame.placing_markers || frame.offset_placements) {
                frame.offset_placements=false;
                frame.placing_markers=false;
                frame.array_base=0;
            }
            frame.countdown=false;
            frame.listener=false;
            frame.welcome=false;
            frame.poll_flags={};
            break;
        case IterExcept:
            if (!visiting || op.arg || op.type!=1 || op.mode!=plain || !stack.empty())
                return report("handler_return");
            if (frame.outer_handler && (frame.pc==frame.handler ||
                (frame.transfer_block && frame.pc<frame.outer_handler) ||
                (site_retry && frame.pc==frame.handler+11) ||
                ((frame.abode_start || frame.link_stride || frame.watch_signal) && frame.pc==frame.handler+5) ||
                (frame.opening_guard && frame.pc==frame.handler+15))) {
                frame.pc=frame.outer_handler;
                ++handler_steps;
                continue;
            }
            frame.pc=frame.resume;
            frame.resume=0;
            ++handler_steps;
            continue;
        case Push:
            diag.maximum("stack",stack.size()+1,128,"Operand stack budget exceeded.");
            if (op.mode==plain && (op.type==1 || op.type==2 || ((op.type==3 || op.type==4) && !op.arg)
                                   || (op.type==6 && op.arg<=1)))
                stack.push_back({op.type,op.arg});
            else if (objects && file.version==8 && op.mode==plain && op.type==7) {
                if (stack.size()!=1 || stack.back().type!=2) return report("reference_index");
                auto direct=!restored ? local_lookup(file,frame) : LocalQuery::none;
                if (!restored && direct==LocalQuery::none && pier_group(file,frame,*objects))
                    direct=LocalQuery::pier;
                if (!restored && direct==LocalQuery::none && !stack[0].bits) {
                    if (frame.dojo_pc && frame.dojo_pc==frame.pc) direct=LocalQuery::dojo;
                    else if (isle_group(file,frame,globals,*objects,active)) direct=LocalQuery::stadium;
                }
                if ((direct==LocalQuery::ci_feature || direct==LocalQuery::companion) &&
                    stack.back().bits) return report("reference_index");
                const auto slot=reference_slot(file,frame,op.arg,stack[0].bits,direct);
                if (!slot) return report("reference_index");
                if (direct==LocalQuery::companion_subtype) {
                    if (frame.locals[0].type!=4 || !objects->named_companion(frame.locals[0].bits) ||
                        variable(slot).type!=2 || variable(slot).bits) return report("local_target");
                } else if (direct==LocalQuery::stadium || direct==LocalQuery::dojo) {
                    if (variable(slot).type!=2 || variable(slot).bits) return report("local_target");
                    if (direct==LocalQuery::stadium && port)
                        port->before_extension(cursor(),"reference_index");
                } else if (direct==LocalQuery::marker_array || direct==LocalQuery::relative_marker) {
                    if (variable(slot).type!=2 || variable(slot).bits) return report("local_target");
                } else if (direct!=LocalQuery::none) {
                    if ((direct==LocalQuery::indexed && !objects->has_feature_type(file.code.at(frame.pc+4).arg)) ||
                        (direct==LocalQuery::point && !objects->has_feature_type(90)) ||
                        (direct==LocalQuery::radius && !objects->has_feature_type(89)))
                        return report("feature_types_required");
                    if (direct==LocalQuery::point && frame.point_slot && frame.point_slot!=slot)
                        return report("point_alias");
                    // This is a pair of local destinations per invocation.
                    // Siblings do not share the caller's slots.
                    if (direct==LocalQuery::marker_placement && frame.marker_placements>=2)
                        return report("local_target");
                    const auto& old=variable(slot);
                    if ((old.bits ? old.type!=4 || !objects->direct_handle(old.bits) : old.type!=2) ||
                        !objects->local_slot_available(old.bits,direct)) return report("local_target");
                    if (direct==LocalQuery::pier && port && !objects->pier_count())
                        port->before_extension(cursor(),"reference_index");
                    if (direct==LocalQuery::point) frame.point_slot=slot;
                    if (direct==LocalQuery::indexed) {
                        const auto base=static_cast<Word>(std::bit_cast<float>(op.arg));
                        if (frame.array_base && base!=frame.array_base) return report("array_alias");
                        frame.array_base=base;
                    }
                }
                frame.local_query=direct;
                if (frame.pc+1>=file.code.size() || file.code[frame.pc+1].op!=OffsetPush)
                    return report("reference_context");
                stack.push_back({7,op.arg});
            }
            else if (op.mode==plain+1 && file.version==7 && op.type==2)
                stack.push_back(variable(op.arg));
            else if (port && objects && !restored && !visiting && !frame.outer_handler &&
                     file.version==7 && op.mode==1 && op.type==4) {
                // PUSHV reads the stored tag and value. The animation
                // request loads one resident twice, once for each SYS.
                const auto& value=variable(op.arg);
                if (value.type!=4 || !objects->bw_resident(value.bits))
                    return report("resident_animation_target");
                if (frame.pc<=frame.script.start || frame.pc+6>=frame.handler || frame.animation_load ||
                    stack.size()!=1 || stack[0].type!=4 || stack[0].bits!=value.bits)
                    return report("resident_animation_pair");
                const auto& prior=file.code.at(frame.pc-1);
                auto is=[&](Word offset,Word kind,Word type,std::optional<Word> arg={}) {
                    const auto& step=file.code.at(frame.pc+offset);
                    return step.op==kind && !step.mode && step.type==type && (!arg || step.arg==*arg);
                };
                const Word sign=is(3,Neg,2,0);
                if (prior.op!=Push || prior.mode!=1 || prior.type!=2 || prior.arg!=op.arg ||
                    !is(1,Push,1) || !is(2,Push,2) || frame.pc+6+sign>=frame.handler ||
                    (sign && (!is(2,Push,2,std::bit_cast<Word>(1.f)) ||
                     (!objects->listener_replacement(active,value.bits,file.code.at(frame.pc+1).arg) &&
                      !objects->shore_loop(active,value.bits,file.code.at(frame.pc+1).arg) &&
                      !objects->intro_clip(active,value.bits,file.code.at(frame.pc+1).arg)))) ||
                    !is(3+sign,Cast,1,0) || !is(4+sign,Sys,0,20) ||
                    !is(5+sign,Push,1,200) || !is(6+sign,Sys,0,17))
                    return report("resident_animation_sequence");
                frame.animation_load=frame.pc+sign;
                frame.animation_id=value.bits;
                stack.push_back(value);
            }
            else if (op.mode==plain+1 && file.version==8 && op.type==7) {
                const auto index=std::bit_cast<float>(op.arg);
                diag.check(index>=1 && index<=frame.script.globals+frame.locals.size() && std::trunc(index)==index,
                           "slot",op.arg,"binary32_variable_index","Invalid CHL 8 PUSHV slot.");
                stack.push_back(variable(static_cast<Word>(index)));
            } else return report("push_encoding");
            break;
        case OffsetPush: case OffsetPop: {
            const bool push=op.op==OffsetPush;
            if (!objects || (restored && !draw_resume) || file.version!=8 ||
                op.mode!=2 || op.type!=(push?7u:2u) ||
                op.arg || stack.size()!=(push?2u:3u) || stack[0].type!=2 ||
                stack[1].type!=7) return report("reference_context");
            const float offset=std::bit_cast<float>(stack[0].bits);
            const Word slot=reference_slot(file,frame,stack[1].bits,stack[0].bits,frame.local_query);
            if (!slot) return report("reference_index");
            auto& target=variable(slot);
            if (push) {
                frame.reference=stack[1].bits;
                frame.offset_bits=stack[0].bits;
                stack.push_back(target);
            } else {
                if (frame.reference!=stack[1].bits) return report("reference_context");
                const bool missing=!stack[2].bits && objects->null_reference() && frame.pc>0 &&
                    file.code.at(frame.pc-1).op==Sys && file.code.at(frame.pc-1).arg==190;
                const bool timer=objects->scene_timer(stack[2].bits) && frame.pc>0 &&
                    file.code.at(frame.pc-1).op==Sys && file.code.at(frame.pc-1).arg==139;
                const bool requested=objects->fallback(stack[2].bits) && !target.bits && frame.pc>0 &&
                    file.code.at(frame.pc-1).op==Sys && file.code.at(frame.pc-1).arg==24;
                const bool refresh=slot<=frame.script.globals && target.type==4 &&
                    target.bits==stack[2].bits && objects->assigned(stack[2].bits) && frame.pc>0 &&
                    file.code.at(frame.pc-1).op==Sys && file.code.at(frame.pc-1).arg==190;
                const bool building=objects->building(stack[2].bits) && target.type==2 &&
                    !target.bits && frame.pc>0 && file.code.at(frame.pc-1).op==Sys &&
                    file.code.at(frame.pc-1).arg==23;
                const bool highlight=objects->highlight(stack[2].bits) && !target.bits &&
                    target.type==2 && frame.pc>0 && file.code.at(frame.pc-1).op==Sys &&
                    file.code.at(frame.pc-1).arg==265;
                const bool relative=objects->relative_creature(stack[2].bits) && !target.bits &&
                    target.type==2 && frame.pc>0 && file.code.at(frame.pc-1).op==Sys &&
                    file.code.at(frame.pc-1).arg==66;
                const bool zone=file.version==8 && objects->field(stack[2].bits) && !target.bits &&
                    target.type==2 && frame.pc>0 && file.code.at(frame.pc-1).op==Sys &&
                    file.code.at(frame.pc-1).arg==58;
                if (frame.local_query==LocalQuery::companion_subtype) {
                    if (target.type!=2 || target.bits || stack[2].type!=2) return report("local_result");
                    frame.local_query=LocalQuery::none;
                } else if (frame.local_query==LocalQuery::highlight) {
                    if (stack[2].type!=4 || !highlight) return report("local_result");
                    frame.local_query=LocalQuery::none;
                } else if (frame.local_query==LocalQuery::stadium || frame.local_query==LocalQuery::dojo) {
                    if (target.type!=2 || target.bits || stack[2].type!=4 ||
                        !objects->isle_result(stack[2].bits,frame.local_query)) return report("local_result");
                    if (frame.local_query==LocalQuery::dojo) frame.dojo_pc=0;
                    frame.local_query=LocalQuery::none;
                } else if (frame.local_query==LocalQuery::oriented_feature) {
                    if (target.type!=2 || target.bits || stack[2].type!=4 ||
                        !objects->oriented_feature(stack[2].bits)) return report("local_result");
                    frame.local_query=LocalQuery::none;
                } else if (frame.local_query==LocalQuery::ci_feature) {
                    if (stack[2].type!=4 || !objects->ci_feature(stack[2].bits)) return report("local_result");
                    frame.local_query=LocalQuery::none;
                } else if (frame.local_query==LocalQuery::islander) {
                    if (stack[2].type!=4 || !objects->islander(stack[2].bits)) return report("local_result");
                    frame.local_query=LocalQuery::none;
                } else if (frame.local_query==LocalQuery::create_town) {
                    if (target.type!=2 || target.bits || stack[2].type!=4 ||
                        !objects->created_town(stack[2].bits)) return report("local_result");
                    frame.local_query=LocalQuery::none;
                } else if (frame.local_query==LocalQuery::town_id) {
                    if (stack[2].type!=4 || !objects->town(stack[2].bits)) return report("local_result");
                    frame.local_query=LocalQuery::none;
                } else if (frame.local_query==LocalQuery::companion) {
                    if (stack[2].type!=4 || !objects->placement105(stack[2].bits)) return report("local_result");
                    frame.local_query=LocalQuery::none;
                } else if (frame.local_query==LocalQuery::marker_array || frame.local_query==LocalQuery::relative_marker) {
                    if (stack[2].type!=4 || !objects->marker(stack[2].bits)) return report("local_result");
                    frame.local_query=LocalQuery::none;
                } else if (frame.local_query!=LocalQuery::none) {
                    if (stack[2].type!=4 || !objects->direct_handle(stack[2].bits))
                        return report("local_result");
                    objects->change_local(target.bits,stack[2].bits);
                    if (frame.local_query==LocalQuery::marker_placement) ++frame.marker_placements;
                    frame.owns_direct=true;
                    frame.local_query=LocalQuery::none;
                } else if (frame.offset_placements && slot==frame.array_base+4) {
                    const bool previous=frame.iterations ? target.type==4 && objects->marker(target.bits)
                                                         : target.type==2 && !target.bits;
                    if (!previous || offset || stack[2].type!=4 || !objects->marker(stack[2].bits))
                        return report("offset_marker_result");
                } else if (frame.offset_placements && slot==frame.array_base+frame.iterations) {
                    if (target.type!=2 || target.bits || stack[2].type!=4 ||
                        !objects->offset_result(active,stack[2].bits,frame.iterations))
                        return report("offset_placement_result");
                } else if (frame.placing_markers && slot==frame.array_base+14+frame.iterations) {
                    if (target.type!=2 || target.bits || stack[2].type!=4 ||
                        (stack[2].bits && !objects->scaled_object(stack[2].bits))) return report("placement_result");
                } else if (frame.link_stride && frame.pc>=frame.script.start+26 &&
                           frame.pc<frame.script.start+15+frame.link_stride*10) {
                    if (offset || slot>frame.script.globals || target.type!=2 || target.bits ||
                        stack[2].type!=4 || !objects->link_result(active,stack[2].bits,false))
                        return report("town_selection_assignment");
                } else if (watching) {
                    const Word at=frame.pc-frame.loop_start;
                    const Word kind=at==33?4:2;
                    const Word bits=at==26 ? std::bit_cast<Word>(.3f) : at==172 ? std::bit_cast<Word>(1.f) : 0;
                    if (offset || target.type!=2 || target.bits || stack[2].type!=kind || stack[2].bits!=bits ||
                        (at!=18 && at!=26 && at!=33 && at!=54 && at!=172))
                        return report("watch_assignment");
                } else if (attaching && frame.pc==frame.abode_start+9) {
                    if (offset || slot>frame.script.globals || target.type!=2 || target.bits ||
                        stack[2].type!=4 || !objects->new_abode(active,stack[2].bits))
                        return report("abode_assignment");
                } else if (late_watch && frame.worker_watch.role==CiWorkerWatch::Role::timer) {
                    if (frame.pc!=frame.handler-26 || offset || slot!=frame.script.globals+2 ||
                        target.type!=2 || target.bits || stack[2].type!=2 ||
                        stack[2].bits!=std::bit_cast<Word>(1.f)) return report("worker_assignment");
                } else if (frame.opening_guard) {
                    if (offset || slot>frame.script.globals || target.type!=2 || target.bits ||
                        stack[2].type!=2 || stack[2].bits ||
                        (frame.pc!=frame.loop_start+5 && frame.pc!=frame.loop_start+11))
                        return report("loop_scalar_required");
                } else if (frame.outer_handler) {
                    const bool local=slot>frame.script.globals;
                    const auto& producer=file.code.at(frame.pc-1);
                    const float value=std::bit_cast<float>(stack[2].bits);
                    const float old=std::bit_cast<float>(target.bits);
                    if (target.type!=2 || stack[2].type!=2 || !(value>=0 && value<=18) ||
                        value!=std::trunc(value) || (local && (producer.op!=Add || value!=old+1)) ||
                        (!local && (target.bits || producer.op!=Push || producer.mode!=plain+1 ||
                                    producer.type!=7 || std::bit_cast<float>(producer.arg)<=frame.script.globals)))
                        return report("loop_scalar_required");
                } else if (stack[2].type==2 && target.type==2 && frame.pc>=2) {
                    // The scalar witness writes through zero-initialized globals
                    // using PUSH integer followed by CAST to binary32.
                    const auto& number=file.code.at(frame.pc-2);
                    const auto& cast=file.code.at(frame.pc-1);
                    const bool initial=!target.bits && number.op==Push && number.mode==plain &&
                        number.type==1 && number.arg<=18 && cast.op==Cast && cast.mode==plain &&
                        cast.type==2 && !cast.arg &&
                        stack[2].bits==std::bit_cast<Word>(static_cast<float>(number.arg));
                    const auto old=std::bit_cast<float>(target.bits);
                    const bool reset=number.op==Pop && number.mode==plain && number.type==1 &&
                        !number.arg && cast.op==Push && cast.mode==plain && cast.type==2 &&
                        !cast.arg && !stack[2].bits && old>=0 && old<=18 && std::trunc(old)==old;
                    const bool draw=file.version==8 && !offset && cast.op==Sys &&
                        cast.mode==plain && cast.arg==25 && cast.type==0;
                    if (!initial && !reset && !draw) return report("reference_scalar_required");
                } else if (offset || stack[2].type!=4 ||
                           (!objects->marker(stack[2].bits) && !missing && !timer && !requested &&
                            !refresh && !building && !highlight && !relative && !zone))
                    return report("reference_marker_required");
                if (!objects->assign_reference(target,stack[2])) return report("trace_budget");
                target=stack[2];
                frame.reference=0;
                frame.offset_bits=0;
                stack.clear();
            }
            break;
        }
        case RefPush: {
            if (frame.offset_placements) {
                const Word slot=frame.array_base+frame.iterations;
                if (!objects || !frame.outer_handler || visiting || frame.iterations>=4 || frame.reference ||
                    stack.size()!=2 || stack[0].type!=6 || stack[1].type!=2 ||
                    stack[1].bits!=std::bit_cast<Word>(float(slot))) return report("offset_reference");
                const auto ref=variable(slot);
                if (ref.type!=4 || !objects->offset_result(active,ref.bits,frame.iterations))
                    return report("offset_element");
                stack.back()=ref;
                break;
            }
            if (frame.placing_markers) {
                const bool input=frame.reference!=0;
                const Word slot=frame.array_base+(input?0:14)+frame.iterations;
                if (!objects || !frame.outer_handler || visiting || frame.iterations>=14 ||
                    stack.size()!=(input ? 7u : 2u) || stack.back().type!=2 ||
                    std::bit_cast<float>(stack.back().bits)!=slot) return report("placement_reference");
                const auto ref=variable(slot);
                if (ref.type!=4 || (input ? !objects->marker(ref.bits) :
                    (ref.bits && !objects->scaled_object(ref.bits)))) return report("placement_element");
                stack.back()=ref;
                break;
            }
            if (!objects || !frame.outer_handler || !frame.array_base || visiting ||
                frame.iterations>=10 || stack.size()!=2 || stack[0].type!=1 || stack[0].bits!=26 ||
                stack[1].type!=2 || std::bit_cast<float>(stack[1].bits)!=frame.array_base+frame.iterations)
                return report("array_reference");
            auto value=variable(frame.array_base+frame.iterations);
            if (value.type!=4 || !objects->indexed(value.bits)) return report("array_element");
            stack.back()=value;
            break;
        }
        case Dup: {
            // Only the measured pair which preserves a key and opaque handle
            // across a property query. A lone DUP is still unsupported.
            if (!objects || restored || visiting || file.version!=8 || op.mode || op.type ||
                op.arg!=1 || stack.size()!=2 || stack[0].type!=1 ||
                stack[1].type!=4 || frame.pc+2>=file.code.size())
                return report("unsupported_operation");
            const bool indexed=frame.outer_handler && frame.array_base && stack[0].bits==26 &&
                               objects->indexed(stack[1].bits);
            const bool moved=!frame.outer_handler && stack[0].bits==26 && objects->relocated(stack[1].bits);
            const bool lowered=!frame.outer_handler && stack[0].bits==26 &&
                objects->can_lower_feature(stack[1].bits,active);
            const bool rotating=!frame.outer_handler && stack[0].bits==2 && objects->rotatable(stack[1].bits);
            const bool companion=!frame.outer_handler && stack[0].bits==8 &&
                                 objects->companion_scalar(stack[1].bits).has_value();
            const bool transfer=frame.transfer_block && stack[0].bits==32 &&
                                stack[1].bits==frame.transferred_companion;
            if (frame.transfer_block && !transfer) return report("transfer_property_target");
            const bool relative=!frame.outer_handler && objects->relative_property(stack[0].bits,stack[1].bits);
            const bool alignment=!frame.outer_handler && stack[0].bits==19 &&
                objects->alignment_target(stack[1].bits);
            // Recognize the strength statement independently of whether
            // a verified constructor clock is available for its getter.
            const bool strength=stack[0].bits==18 && objects->scaled_alignment(stack[1].bits);
            const auto opening=objects->opening_write(stack[0].bits,stack[1].bits);
            const bool health=attaching && frame.pc==frame.abode_start+12 &&
                stack[0].bits==1 && objects->new_abode(active,stack[1].bits);
            const bool observer=frame.watch_member && stack[1].bits==frame.watch_member &&
                (stack[0].bits==32 || stack[0].bits==35);
            if (!observer && !health && !indexed && !moved && !lowered && !rotating && !companion && !relative && !transfer &&
                !alignment && !strength && !opening &&
                            ((stack[0].bits!=20 && !objects->stage_key(stack[0].bits)) ||
                             !objects->assigned(stack[1].bits)))
                return report("unsupported_operation");
            const auto& second=file.code.at(frame.pc+1);
            const auto& read=file.code.at(frame.pc+2);
            if (second.op!=Dup || second.mode || second.type || second.arg!=1 ||
                read.op!=Sys || read.mode!=plain || read.type!=2 || read.arg!=18)
                return report("duplicate_sequence");
            if (opening) {
                if (!shared_property(stack[0].bits,true) || frame.pc+5>=frame.handler ||
                    frame.pc+5>=file.code.size()) return report("opening_property_source");
                const auto& discard=file.code[frame.pc+3];
                const auto& value=file.code[frame.pc+4];
                const auto& sign=file.code[frame.pc+5];
                const bool negative=*opening>>31;
                const auto end=frame.pc+5+unsigned(negative);
                if (discard.op!=Pop || discard.mode!=plain || discard.type!=1 || discard.arg ||
                    value.op!=Push || value.mode!=plain || value.type!=2 || value.arg!=(*opening&0x7fffffffu) ||
                    (negative && (sign.op!=Neg || sign.mode!=plain || sign.type!=2 || sign.arg)) ||
                    end>=frame.handler || end>=file.code.size()) return report("opening_property_pair");
                const auto& write=file.code[end];
                if (write.op!=Sys || write.mode!=plain || write.type!=2 || write.arg!=19)
                    return report("opening_property_pair");
                if (port && stack[0].bits==20)
                    port->before_extension(cursor(),"unsupported_operation");
                objects->begin_opening_write(stack[1].bits);
            }
            if (alignment) {
                if (!shared_property(19)) return report("alignment_source");
                // In the signed statement the script negates a positive
                // literal. Never admit a stray DUP, NEG or unrelated setter.
                if (frame.pc+5>=frame.handler || frame.pc+5>=file.code.size()) return report("alignment_pair");
                const auto& discard=file.code[frame.pc+3];
                const auto& value=file.code[frame.pc+4];
                const auto& sign=file.code[frame.pc+5];
                const bool negative=sign.op==Neg;
                const auto end=frame.pc+5+unsigned(negative);
                if (discard.op!=Pop || discard.mode!=plain || discard.type!=1 || discard.arg ||
                    value.op!=Push || value.mode!=plain || value.type!=2 ||
                    value.arg!=std::bit_cast<Word>(negative ? .7f : .25f) ||
                    (negative && (sign.mode!=plain || sign.type!=2 || sign.arg)) ||
                    end>=frame.handler || end>=file.code.size()) return report("alignment_pair");
                const auto& write=file.code[end];
                if (write.op!=Sys || write.mode!=plain || write.type!=2 || write.arg!=19)
                    return report("alignment_pair");
                objects->begin_alignment_pair(stack[1].bits);
            }
            if (companion || relative || transfer || strength) {
                // The discarded getter and literal setter must be part of the
                // same uninterrupted statement on the same pair of words.
                if (frame.pc+5>=file.code.size()) return report("companion_property_pair");
                const auto& discard=file.code.at(frame.pc+3);
                const auto& value=file.code.at(frame.pc+4);
                const auto& write=file.code.at(frame.pc+5);
                if (discard.op!=Pop || discard.mode!=plain || discard.type!=1 || discard.arg ||
                    value.op!=Push || value.mode!=plain || value.type!=2 ||
                    write.op!=Sys || write.mode!=plain || write.type!=2 || write.arg!=19)
                    return report("companion_property_pair");
                const bool unit_scale=companion && value.arg==std::bit_cast<Word>(1.f) &&
                                      objects->negative_alignment(stack[1].bits);
                if (unit_scale || strength) {
                    if (frame.pc+5>=frame.handler || value.arg!=std::bit_cast<Word>(1.f) ||
                        !shared_property(stack[0].bits)) return report("companion_property_pair");
                    if (unit_scale) objects->begin_unit_scale();
                    if (strength) objects->begin_strength_pair(stack[1].bits);
                }
                if (relative) objects->begin_relative_pair(stack[0].bits);
                if (transfer) objects->begin_transfer_pair(stack[1].bits);
            }
            diag.maximum("steps",steps+handler_steps+2,step_budget(),"Entry instruction budget exceeded.");
            const auto key=stack[0],value=stack[1];
            stack.push_back(key);
            stack.push_back(value);
            frame.pc+=2;
            steps+=2;
            continue;
        }
        case Swap:
            if (op.mode!=plain || op.type!=1 || op.arg || stack.size()<2 ||
                stack.back().type!=3 || stack[stack.size()-2].type!=3)
                return report("coordinate_swap");
            std::swap(stack.back(),stack[stack.size()-2]);
            break;
        case Sleep: {
            if (watching) {
                const bool second=frame.opening_worker==3;
                if (!objects || !objects->measures_waits() || frame.pc!=frame.loop_start+(second?296:197) ||
                    (site_retry ? frame.retry_pc!=frame.pc : frame.retry_pc!=0) ||
                    !objects->park_site_action(active,stack,second))
                    return report("watch_action_wait");
                // SLEEP, OR and the false back edge are one scheduling
                // point. Do not advance this wait before the next dispatch.
                diag.maximum("steps",steps+handler_steps+3,detail::max_steps,"Entry instruction budget exceeded.");
                stack.clear();
                frame.retry_pc=frame.pc;
                frame.resume=frame.pc-3;
                frame.pc=frame.handler;
                steps+=3;
                schedule(true);
                continue;
            }
            if (frame.watch_signal && frame.opening_worker==1 && frame.outer_handler) {
                if (!objects || !objects->measures_waits() || frame.pc!=frame.loop_start+1 ||
                    stack.size()!=1 || stack.back().type!=2 || stack.back().bits!=std::bit_cast<Word>(1.f))
                    return report("watch_wait_required");
                if (frame.handler==frame.loop_start+5) {
                    // In the small group all three later children ended
                    // in the first dispatch. No such deduction for the loop.
                    if (!frame.retry_pc) {
                        if (ready.size()!=3 || !next.empty() || !callers.empty() ||
                            wait_updates.size()>=wait_capacity || !watch_readback(file,ready[0].frames.front(),false) ||
                            !watch_readback(file,ready[1].frames.front(),false) ||
                            !watch_readback(file,ready[2].frames.front(),true)) return report("watch_wait_order");
                        frame.deadline=frame.started+10u-Word(ready.size());
                        wait_updates.push_back(frame.deadline-update);
                    } else if (!ready.empty() || !next.empty() || !callers.empty() || update>frame.deadline)
                        return report("watch_wait_order");
                }
                observer_sleep(frame,frame.deadline && update==frame.deadline);
                continue;
            }
            if (frame.link_stride && frame.outer_handler) {
                if (!objects || !objects->measures_waits() || frame.pc!=frame.loop_start+1 ||
                    stack.size()!=1 || stack.back().type!=2 || stack.back().bits!=std::bit_cast<Word>(2.f) ||
                    wait_updates.size()>=wait_capacity) return report("town_wait_required");
                if (!frame.retry_pc && frame.handler==frame.loop_start+5) {
                    // Both measured final workers woke at start+20.
                    frame.deadline=frame.started+20;
                    wait_updates.push_back(frame.deadline-update);
                }
                observer_sleep(frame,frame.deadline && update==frame.deadline);
                continue;
            }
            if (attaching) {
                if (!objects || !objects->measures_waits() || frame.pc!=frame.abode_start+25 ||
                    stack.size()!=1 || stack.back().type!=2 || stack.back().bits!=std::bit_cast<Word>(1.f))
                    return report("abode_wait_required");
                // Both observed retries are asleep. The campaign wake
                // deadline remains unknown.
                if (!frame.retry_pc || site_retry) {
                    observer_sleep(frame,false);
                    continue;
                }
                // A terminating sibling shortened this specific one-second
                // wait by one dispatch. Inspect the next turn, after that
                // sibling had a chance to finish. No extrapolation to a crowd.
                const bool alone=ready.empty();
                if (!next.empty() || !callers.empty() || wait_updates.size()>=wait_capacity ||
                    (!alone && (ready.size()!=1 || ready.front().task!=active+1 ||
                     ready.front().frames.size()!=1 ||
                     !town_worker_header(file,ready.front().frames.front().script,true))))
                    return report("abode_wait_order");
                const Word delay=alone ? 9 : 10;
                if (!frame.deadline && update==frame.started+2) {
                    frame.deadline=frame.started+1+delay;
                    wait_updates.push_back(delay);
                }
                if (frame.deadline!=frame.started+1+delay || update>frame.deadline)
                    return report("abode_wait_order");
                observer_sleep(frame,update==frame.deadline);
                continue;
            }
            if (!objects || !objects->measures_waits()) return report("scheduler_required");
            const bool transfer_pause=frame.transfer_block && frame.pc==frame.transfer_pause_pc;
            if (frame.transfer_block && !transfer_pause) {
                // The distance guard can fall through on this very update.
                // Do not infer a timer result, retry or execute the nested
                // handler when the first comparison is false.
                const auto pc=frame.pc;
                if (stack.size()!=2 || stack[0].type!=6 || stack[1].type!=2 ||
                    pc<frame.loop_start+8 || pc+2>=frame.handler)
                    return report("transfer_wait_required");
                auto matches=[&](Word at,Word code,Word type,Word arg=0) {
                    const auto& ins=file.code.at(at);
                    return ins.op==code && ins.mode==plain && ins.type==type && ins.arg==arg;
                };
                if (!matches(pc-4,Sys,0,22) || !matches(pc-3,Push,2,std::bit_cast<Word>(1.f)) ||
                    !matches(pc-2,Lt,2) || !matches(pc-1,Push,2,std::bit_cast<Word>(20.f)) ||
                    !matches(pc,Sleep,2) || !matches(pc+1,Or,1) || !matches(pc+2,Jz,1,pc-8))
                    return report("transfer_guard");
                if (stack[0].bits!=1) return report("transfer_wait_required");
                diag.maximum("steps",steps+handler_steps+3,step_budget(),"Entry instruction budget exceeded.");
                stack.clear();
                frame.pc+=3;
                frame.transfer_pause_pc=frame.pc+1;
                steps+=3;
                continue;
            }
            const bool nested=file.version==8 && !restored && active!=1 && frames.size()==1 &&
                frame.outer_handler && !frame.array_base && !frame.iterations &&
                frame.pc==frame.loop_start+1 && frame.started &&
                (frame.retry_pc ? frame.retry_pc==frame.pc : update==frame.started+1);
            const bool child_wait=file.version==8 && active==2 && starts.size()==2 && !parameter_starts &&
                frames.size()==1 && frame.started==2 && (calls==0 || guard_deadline) &&
                (frame.retry_pc ? frame.retry_pc==frame.pc : (wait_updates.empty() && update<=3));
            const bool single=file.scripts.size()==1 && file.autorun.size()==1 && file.autorun[0]==id &&
                yields<=2 && starts.empty();
            const bool companion_pause=file.version==8 && !restored && frames.size()==1 &&
                callers.contains(active) && frame.started && !frame.outer_handler && !frame.iterations &&
                frame.pc>=2 && objects->relative_pause(file.code.at(frame.pc-2),frame.started,frame.script.parameters) &&
                (frame.retry_pc ? frame.retry_pc==frame.pc :
                 !frame.deadline && update==frame.started+(frame.script.parameters ? 2u : 3u));
            // Treat the observed consecutive sleeps as separate clocks.
            // A yield before polling does not change the successful test time.
            const auto dialogue_wait=[&]() -> Word {
                if (!port || file.version!=7 || restored || frames.size()!=1 ||
                    frame.outer_handler || frame.iterations) return 0;
                const auto starts=[&](Word turn,bool delayed=false) {
                    return frame.retry_pc ? frame.retry_pc==frame.pc :
                        update==turn || (delayed && update==turn+2);
                };
                if (frame.speaker_turn && starts(frame.speaker_turn,true) &&
                    objects->departure_wait(active,frame.speaker_turn)) return 7;
                const auto origin=frame.condition_turn;
                if (origin>7 && starts(origin,true) && objects->departure_wait(active,origin-7)) return 25;
                if (origin<=32 || !starts(origin)) return 0;
                if (objects->whale_wait(active,origin)) return 21;
                if (const auto delay=objects->sea_delay(active,origin)) return delay;
                if (const auto delay=objects->listener_wait(active,origin)) return delay;
                if (objects->departure_wait(active,origin-32)) return 5;
                if (origin>37 && (objects->third_line_wait(active,origin) ||
                    objects->departure_wait(active,origin-37))) return 4;
                return 0;
            }();
            const bool bw_interval=file.version==7 && !restored && frames.size()==1 &&
                !frame.outer_handler && !frame.iterations && callers.contains(active) &&
                frame.started && frame.condition_turn && frame.deadline &&
                (frame.retry_pc ? frame.retry_pc==frame.pc :
                 (frame.condition_turn>=frame.deadline && update-frame.condition_turn<35));
            const bool bw_wait=file.version==7 && !restored && frames.size()==1 &&
                !frame.outer_handler && !frame.iterations &&
                (frame.retry_pc ? frame.retry_pc==frame.pc :
                 (active==1 ? wait_updates.empty() && update>=2 && update<=6 && starts.empty() && !calls :
                              callers.contains(active) && frame.started<=update &&
                              update-frame.started<=2 && !frame.deadline));
            if (visiting || !frame.handler ||
                (!single && !child_wait && !nested && !bw_wait && !polling && !countdown &&
                 !companion_pause && !transfer_pause && !bw_interval && !dialogue_wait) ||
                !yields || (single && calls) ||
                stack.size()!=1 || frame.pc<2 || frame.pc+2>=frame.handler ||
                (wait_updates.size()>=wait_capacity && !(port && file.version==7 && frame.retry_pc==frame.pc)))
                return report("wait_context");
            const auto& literal=file.code.at(frame.pc-1);
            const auto& branch=file.code.at(frame.pc+1);
            const auto& guard=file.code.at(frame.handler);
            if (literal.op!=Push || literal.mode!=plain || literal.type!=2 || stack[0].type!=2 ||
                literal.arg!=stack[0].bits || op.mode!=plain || op.type!=2 || op.arg ||
                branch.op!=Jz || branch.mode!=plain || branch.type!=1 || branch.arg!=frame.pc-1 ||
                (!transfer_pause && (guard.op!=IterExcept || guard.mode!=plain || guard.type!=1 || guard.arg)))
                return report("wait_sequence");
            const float seconds=std::bit_cast<float>(literal.arg);
            if (dialogue_wait) {
                if (seconds!=float(dialogue_wait)/10.f) return report("wait_duration");
                if (!frame.retry_pc) {
                    const Word start=dialogue_wait==7 ? frame.speaker_turn : frame.condition_turn;
                    frame.deadline=start+dialogue_wait;
                    wait_updates.push_back(frame.deadline-update);
                }
                const bool awake=update>=frame.deadline;
                if (awake) {
                    frame.speaker_turn=0;
                    frame.condition_turn=update;
                }
                observer_sleep(frame,awake);
                continue;
            }
            if (bw_interval) {
                const bool voice=port && objects->second_line_wait(active,frame.condition_turn);
                if (seconds!=(voice ? 4.f : 3.5f)) return report("wait_duration");
                // A successful backward condition resets this task's clock.
                // Later yields before the next SLEEP consume the same interval.
                if (!frame.retry_pc) {
                    frame.deadline=frame.condition_turn+(voice ? 40 : 35);
                    wait_updates.push_back(frame.deadline-update);
                }
                const bool awake=update>=frame.deadline;
                if (awake) frame.condition_turn=update;
                observer_sleep(frame,awake);
                continue;
            }
            if (transfer_pause) {
                if (seconds!=2.f || (frame.retry_pc && frame.retry_pc!=frame.pc))
                    return report("transfer_wait_duration");
                if (!frame.retry_pc && !transfer_handler(file,frame)) return report("transfer_handler");
            }
            if (companion_pause && seconds!=1.f) return report("relative_wait_duration");
            if (companion_pause && frame.later_returns>max_relative_returns)
                return report("relative_pause_overlap");
            if (polling && (seconds!=10.f || frame.pc+3>=frame.handler ||
                file.code.at(frame.pc+2).op!=Jmp || file.code.at(frame.pc+2).arg!=frame.loop_start ||
                (frame.retry_pc && frame.retry_pc!=frame.pc))) return report("poll_wait");
            if (countdown) {
                const bool first_wait=!frame.deadline && update==frame.started+1;
                const bool second_wait=frame.can_chain_pause && seconds==.5f && update==frame.deadline;
                if (first_wait && seconds==2.f) frame.cycle_pause=frame.pc;
                // A new pass through the original long sleep must take
                // the worker's forward equality guard again. The queued
                // parent still waits for the same writer during the sleep.
                const bool cycle=frame.iterations && frame.cycle_pause==frame.pc && seconds==2.f &&
                    (frame.retry_pc ? frame.cycle_at!=0 :
                     marker_search && frame.search_at && frame.condition_turn==update);
                if (cycle && !frame.retry_pc) frame.cycle_at=update;
                // A successful forward condition resets the task clock. Only
                // reuse this interval at the same site after a call or
                // its guarded skip following an unsuccessful search.
                const bool repeated=frame.iterations && frame.chained_pause && seconds==.5f &&
                    frame.placed_pause==frame.pc && frame.condition_turn &&
                    (frame.placed_at==frame.condition_turn || frame.skipped_at==frame.condition_turn) &&
                    (frame.retry_pc || frame.condition_turn==update);
                if ((frame.iterations && !repeated && !cycle) || (seconds!=2.f && seconds!=.5f) ||
                    (frame.retry_pc ? frame.retry_pc!=frame.pc : !first_wait && !second_wait && !repeated && !cycle))
                    return report("worker_wait_duration");
                if (repeated && !frame.retry_pc)
                    frame.placed_dispatch=second_wait ? frame.cycle_at : frame.condition_turn;
                if (second_wait && frame.placed_at==update) frame.placed_pause=frame.pc;
            }
            if (polling || countdown || companion_pause || transfer_pause || (bw_wait && seconds==8.5f)) {
                // Root time includes its earlier yields. Each synchronous
                // callee measures from its own creation update.
                if (!frame.retry_pc) {
                    if (bw_wait && active!=1 && !wait_updates.empty()) {
                        // With one overlapping BW ten-second worker the
                        // first poll has one fewer handler retry. Adjust
                        // that worker only, leaving the world clock intact.
                        Frame* peer=nullptr;
                        for (auto* queue:{&ready,&next}) for (auto& task:*queue) {
                            if (task.frames.size()!=1) continue;
                            auto& other=task.frames.back();
                            if (!other.outer_handler || !other.retry_pc || other.iterations) continue;
                            if (peer) return report("wait_overlap");
                            peer=&other;
                        }
                        if (!peer || wait_updates.size()!=1 || wait_updates.front()!=100 ||
                            update<=peer->started || update-peer->started>3 || peer->deadline<=update)
                            return report("wait_overlap");
                        --peer->deadline;
                        --wait_updates.front();
                    }
                    frame.retry_pc=frame.pc;
                    if (transfer_pause) {
                        frame.deadline=update+20;
                    } else if (companion_pause) {
                        frame.relative_timer=true;
                        frame.wait_index=wait_updates.size();
                        frame.deadline=frame.started+10u-frame.later_returns;
                    } else if (countdown) {
                        frame.chained_pause=frame.can_chain_pause || frame.iterations;
                        frame.can_chain_pause=seconds==2.f;
                        frame.wait_index=wait_updates.size();
                        frame.deadline=update+static_cast<Word>(seconds*10.f);
                    } else {
                        frame.deadline=polling ? update+100u : (active==1 ? 1u : frame.started)+85u;
                    }
                    wait_updates.push_back(frame.deadline-update);
                }
                diag.maximum("steps",steps+handler_steps+2,step_budget(),"Entry instruction budget exceeded.");
                stack.pop_back();
                steps+=2;
                if (update<frame.deadline) {
                    frame.resume=frame.pc-1;
                    frame.pc=frame.handler;
                    schedule(true);
                } else {
                    if (companion_pause) objects->finish_relative_pause();
                    frame.retry_pc=0;
                    frame.pc+=2;
                }
                continue;
            }
            if (bw_wait && !single) return report("wait_duration");
            if (child_wait || nested) {
                // Retry the real loop once per turn, preserving sibling order.
                if (nested ? seconds!=5.f : seconds!=0.3f && !(seconds==9.0f && (frame.retry_pc || update==3)))
                    return report("wait_duration");
                if (!frame.retry_pc) {
                    frame.retry_pc=frame.pc;
                    // This is an observed pair, not a rounding rule. The
                    // 9-second control wakes on update 91, not update 92.
                    // A nested 5 s wait beginning one turn after task start
                    // finishes 49 updates after start in both measured runs.
                    if (frame.condition_turn && (nested || seconds!=0.3f || update!=frame.condition_turn))
                        return report("wait_condition_unverified");
                    frame.deadline=frame.condition_turn ? frame.condition_turn+3 :
                        frame.started+(nested ? 49u : seconds==0.3f ? 3u : 89u);
                    if (seconds==0.3f && guard_retries==2 && update==3)
                        guard_deadline=frame.deadline;
                    wait_updates.push_back(frame.deadline-update);
                }
                // In the short control the last runnable worker resumes one
                // turn earlier. A waiting parent or sibling prevents this.
                if (child_wait && seconds==0.3f && update+1==frame.deadline &&
                    ready.empty() && next.empty() && callers.empty() && !guard_deadline) {
                    --frame.deadline;
                    --wait_updates.back();
                }
                diag.maximum("steps",steps+handler_steps+2,step_budget(),"Entry instruction budget exceeded.");
                stack.pop_back();
                steps+=2;
                if (update<frame.deadline) {
                    frame.resume=frame.pc-1;
                    frame.pc=frame.handler;
                    schedule(true);
                } else {
                    frame.retry_pc=0;
                    frame.pc+=2;
                }
                continue;
            }
            const bool town_wait=objects->has_fields() && yields==2 && wait_updates.empty() && seconds==24;
            if (!town_wait && yields!=1) return report("wait_context");
            if (!std::isfinite(seconds) || seconds<0 || (seconds>2 && !town_wait)) return report("wait_duration");
            const Word updates=static_cast<Word>(seconds*10.0f);
            const Word extra=updates-(wait_updates.empty() && updates ? yields : 0u);
            if (extra) objects->next_update(extra);
            // Count the initial SLEEP and JZ, then three instructions and
            // one empty handler per retry. Never advance the world clock.
            wait_updates.push_back(extra);
            steps+=2+3*extra;
            handler_steps+=extra;
            stack.pop_back();
            frame.pc+=2;
            continue;
        }
        case Pop:
            if (stack.empty()) return report("missing_operand");
            if (frame.link_stride && objects && op.mode==plain && !op.arg && op.type==4 &&
                stack.size()==1 && stack[0].type==4 && frame.pc>frame.script.start) {
                const auto& prior=file.code[frame.pc-1];
                if (prior.op==Sys && ((prior.arg==34 && objects->link_result(active,stack[0].bits,true)) ||
                    (prior.arg==368 && objects->membership_result(active,stack[0].bits)))) {
                    stack.clear();
                    break;
                }
            }
            if (attaching && frame.pc==frame.abode_start+22 && stack.size()==1 &&
                stack[0].type==4 && stack[0].bits==frame.abode_town) {
                stack.clear();
                break;
            }
            if (either && op.mode==plain+1 &&
                ((op.arg!=frame.poll_flags[0] && op.arg!=frame.poll_flags[1]) ||
                 stack.back().type!=2 || stack.back().bits)) return report("dual_guard_clear");
            if (op.mode==plain+1 && op.type==2 && (stack.back().type==2 || (objects && stack.back().type==4))) {
                auto& dest=variable(op.arg);
                if (objects && ((stack.back().type==4 && objects->direct_handle(stack.back().bits)) ||
                    (dest.type==4 && objects->direct_handle(dest.bits)))) return report("local_alias");
                if (objects && !objects->assign_reference(dest,stack.back())) return report("trace_budget");
                dest=stack.back();
            }
            else if (op.mode!=plain || op.arg || (op.type!=1 && op.type!=2 &&
                     !(op.type==3 && stack.back().type==3) &&
                     !(op.type==6 && stack.back().type==6 && stack.back().animation_status)))
                return report("pop_encoding");
            stack.pop_back();
            break;
        case Cast:
            if (port && objects && file.version==7 && !restored && !visiting && !frame.outer_handler &&
                op.mode==1 && op.type==2 && op.arg>frame.script.globals &&
                op.arg<=frame.script.globals+frame.locals.size() && stack.empty() &&
                objects->clear_whale(active,op.arg,variable(op.arg))) break;
            if (objects && op.mode==plain && !op.arg && !stack.empty()) {
                if (op.type==4 && stack.back().type==4 && !stack.back().bits &&
                    (watching || (frame.link_stride==17 && frame.handler==frame.script.start+600 &&
                     frame.pc>=frame.script.start+185) || objects->null_reference() || stack.back().highlight_miss ||
                     (marker_search && frame.search_at==update && stack.back().placed_miss))) break;
                if (op.type==4 && stack.back().type==4 && (objects->marker(stack.back().bits) ||
                    objects->highlight(stack.back().bits) ||
                    ((frame.relative_argument || relative_read) && objects->relative_creature(stack.back().bits)) ||
                    (placing && objects->is_placed(stack.back().bits)) ||
                    (either && objects->placed_subtype5(stack.back().bits)) ||
                    objects->scene_timer(stack.back().bits) || objects->fallback(stack.back().bits))) break;
                if (op.type==4 && stack.back().type==2 && stack.back().bits==0) {
                    stack.back()={4,0};
                    break;
                }
                if (op.type==2 && stack.back().type==1 && stack.back().bits<=16777216) {
                    stack.back()={2,std::bit_cast<Word>(static_cast<float>(stack.back().bits))};
                    break;
                }
                if (frame.animation_load && frame.pc==frame.animation_load+3 && op.type==1 &&
                    stack.size()==4 && stack.back().type==2) {
                    const auto value=std::bit_cast<float>(stack.back().bits);
                    if (value==-1.f && file.code[frame.pc-1].op==Neg) {
                        stack.back()={1,~Word{}};
                        break;
                    }
                    if (!(value>=1 && value<=16777216 && value==std::trunc(value)))
                        return report("resident_animation_repeats");
                    stack.back()={1,static_cast<Word>(value)};
                    break;
                }
                const bool ci_label=file.version==8 && frame.script.kind==2 && frame.script.parameters==3 &&
                    (stack.size()==2 || (stack.size()==3 && stack[1].type==1));
                if ((file.version==7 || ci_label) && op.type==1 && stack.back().type==2 && stack.size()>=2 &&
                    stack.front().type==4 && objects->highlight(stack.front().bits)) {
                    const auto value=std::bit_cast<float>(stack.back().bits);
                    if (!(value>=0 && value<=16777216 && value==std::trunc(value)))
                        return report("highlight_integer");
                    stack.back()={1,static_cast<Word>(value)};
                    break;
                }
            }
            if (op.mode!=plain || op.type!=3 || op.arg || stack.empty() || stack.back().type!=2)
                return report("cast_encoding");
            stack.back().type=3;  // One coordinate, unchanged binary32 bits.
            break;
        case Neg:
            if (op.mode!=plain || op.type!=2 || op.arg || stack.empty()) return report("neg_encoding");
            if (stack.back().type!=2 || !std::isfinite(std::bit_cast<float>(stack.back().bits)))
                return report("numeric_operand");
            stack.back().bits ^= 0x80000000u;
            break;
        case Add: case Sub: case Mul: case Div: {
            if (!objects || restored) return report("unsupported_operation");
            if ((file.version==7 || coordinate_op) && (op.op==Add || op.op==Sub) && op.type==3 &&
                op.mode==plain && !op.arg) {
                if (stack.size()<6) return report("vector_arity");
                auto args=stack.data()+stack.size()-6;
                VectorBits value{};
                for (unsigned j=0;j<3;++j) {
                    if (args[j].type!=3 || args[j+3].type!=3) return report("vector_operand");
                    const float component=detail::binary(op.op,std::bit_cast<float>(args[j].bits),
                                                         std::bit_cast<float>(args[j+3].bits),diag);
                    if (!std::isfinite(component)) return report("vector_result");
                    value[j]=std::bit_cast<Word>(component);
                }
                for (unsigned j=0;j<3;++j) args[j].bits=value[j];
                stack.resize(stack.size()-3);
                break;
            }
            if (op.mode!=plain || op.type!=2 || op.arg || stack.size()<2)
                return report("arithmetic_encoding");
            auto& left=stack[stack.size()-2];
            const auto right=stack.back();
            const float a=std::bit_cast<float>(left.bits),b=std::bit_cast<float>(right.bits);
            if (left.type!=2 || right.type!=2 || !std::isfinite(a) || !std::isfinite(b))
                return report("numeric_operand");
            if (op.op==Div && b==0) return report("division_by_zero");
            const auto value=detail::binary(op.op,a,b,diag);
            if (!std::isfinite(value)) return report("numeric_result");
            left.bits=std::bit_cast<Word>(value);
            stack.pop_back();
            break;
        }
        case Eq: case Ne: case Ge: case Le: case Gt: case Lt: {
            if (op.mode!=plain || op.type!=2 || op.arg || stack.size()<2)
                return report("comparison_encoding");
            auto& left=stack[stack.size()-2];
            const auto right=stack.back();
            if ((polling || frame.placed_argument) && op.op==Eq && (left.type==4 || right.type==4)) {
                // This guard compares the script handles, including an
                // empty scalar slot. Do not reinterpret handles as floats
                // or extend the rule to aliases and arbitrary numbers.
                auto operand=[&](const Value& v) {
                    return (v.type==2 && !v.bits) ||
                           (v.type==4 && objects->placed_subtype5(v.bits));
                };
                if (!operand(left) || !operand(right)) return report("worker_identity_operand");
                left={6,Word(left.bits==right.bits)};
                stack.pop_back();
                break;
            }
            const float a=std::bit_cast<float>(left.bits),b=std::bit_cast<float>(right.bits);
            if (left.type!=2 || right.type!=2 || !std::isfinite(a) || !std::isfinite(b))
                return report("numeric_operand");
            left={6,static_cast<Word>(detail::binary(op.op,a,b,diag))};
            stack.pop_back();
            break;
        }
        case Not: case And: case Or: {
            const std::size_t arity=op.op==Not ? 1 : 2;
            if (op.mode!=plain || op.type!=1 || op.arg || stack.size()<arity)
                return report("boolean_encoding");
            auto args=stack.data()+stack.size()-arity;
            for (std::size_t i=0;i<arity;++i)
                if (args[i].type!=6 || args[i].bits>1) return report("boolean_operand");
            if (op.op==Not) args[0].bits=!args[0].bits;
            else {
                args[0].bits=op.op==And ? args[0].bits & args[1].bits : args[0].bits | args[1].bits;
                stack.pop_back();
            }
            break;
        }
        case Jz:
            if (visiting && (site_retry || frame.abode_start || frame.link_stride || frame.watch_signal)) {
                if (frame.pc!=frame.handler+3 || stack.size()!=1 ||
                    stack.back().type!=6 || stack.back().bits) return report("abode_signal");
                stack.clear();
                frame.pc=op.arg;
                ++handler_steps;
                continue;
            }
            if (visiting && (frame.transfer_block || frame.opening_guard)) {
                if (stack.size()!=1 || stack.back().type!=6 || stack.back().bits)
                    return report(frame.opening_guard?"opening_handler_signal":"transfer_handler_signal");
                stack.pop_back();
                frame.pc=op.arg;
                ++handler_steps;
                continue;
            }
            if (visiting || op.type!=1 || op.mode!=plain+(op.arg>frame.pc))
                return report("branch_context");
            if (stack.empty() || stack.back().type!=6 || stack.back().bits>1)
                return report("branch_boolean");
            if (!stack.back().bits && op.arg<=frame.pc) {
                if (frame.opening_guard && frame.timer_child && stack.size()==1 &&
                    frame.pc==frame.loop_start+17 && op.arg==frame.loop_start+14 &&
                    (frame.opening_retry_turn==update ||
                     (!frame.opening_retry_turn && !ready.empty() && ready.back().task==frame.timer_child))) {
                    // Resume only via the protected handler on the next update.
                    stack.pop_back();
                    frame.resume=op.arg;
                    frame.pc=frame.handler;
                    ++yields;
                    ++steps;
                    schedule(true);
                    continue;
                }
                if (port && objects && !restored && file.version==7 && frame.handler &&
                    !frame.outer_handler && stack.size()==1 && frame.pc-op.arg==1 &&
                    op.arg>=frame.script.start && objects->waiting_for_black(active,update)) {
                    const auto& query=file.code.at(op.arg);
                    if (query.op!=Sys || query.mode || query.type || query.arg!=243)
                        return report("fade_departure_guard");
                    stack.pop_back();
                    frame.resume=op.arg;
                    frame.pc=frame.handler;
                    ++yields;
                    ++steps;
                    schedule(true);
                    continue;
                }
                if (port && objects && !restored && file.version==7 && frame.handler &&
                    !frame.outer_handler && stack.size()==1 && frame.pc-op.arg==4 &&
                    op.arg>=frame.script.start) {
                    const auto& flag=file.code.at(op.arg);
                    const auto& line=file.code.at(op.arg+1);
                    const auto& query=file.code.at(op.arg+2);
                    const auto& invert=file.code.at(op.arg+3);
                    if (flag.op==Push && !flag.mode && flag.type==6 && !flag.arg &&
                        line.op==Push && !line.mode && line.type==1 &&
                        query.op==Sys && !query.mode && !query.type && query.arg==458 &&
                        invert.op==Not && !invert.mode && invert.type==1 && !invert.arg) {
                        stack.pop_back();
                        frame.resume=op.arg;
                        frame.pc=frame.handler;
                        ++yields;
                        ++steps;
                        schedule(true);
                        continue;
                    }
                }
                if (port && objects && !restored && file.version==7 && frame.handler &&
                    !frame.outer_handler && stack.size()==1 && stack.back().animation_status &&
                    frame.pc-op.arg==2 && op.arg>=frame.script.start) {
                    const auto& load=file.code.at(op.arg);
                    const auto& test=file.code.at(op.arg+1);
                    if (load.op!=Push || load.mode!=1 || load.type!=2 || test.op!=Sys ||
                        test.mode || test.type || test.arg!=64) return report("resident_played_guard");
                    stack.pop_back();
                    frame.resume=op.arg;
                    frame.pc=frame.handler;
                    ++yields;
                    ++steps;
                    schedule(true);
                    continue;
                }
                // Re-read both positions on the next dispatch. Nothing
                // here advances the path, marks arrival or snaps to a goal.
                if (port && objects && !restored && file.version==7 && frame.handler &&
                    !frame.outer_handler && stack.size()==1 && op.arg &&
                    (frame.pc-op.arg==7 || frame.pc-op.arg==11)) {
                    auto is=[&](Word at,Word kind,Word type,Word arg=0) {
                        const auto& i=file.code.at(at);
                        return i.op==kind && !i.mode && i.type==type && i.arg==arg;
                    };
                    auto handle=[&](Word at) -> Word {
                        const auto& load=file.code.at(at);
                        if (load.op!=Push || load.mode!=1 || load.type!=2 ||
                            !is(at+1,Sys,0,23)) return 0;
                        const auto& value=variable(load.arg);
                        return value.type==4 ? value.bits : 0;
                    };
                    if (is(frame.pc-3,Sys,0,25) && is(frame.handler,IterExcept,1)) {
                        const Word resident=handle(op.arg);
                        if (frame.pc-op.arg==7) {
                            if (!is(frame.pc-2,Push,2) || !is(frame.pc-1,Eq,2) ||
                                !objects->approaching_marker(resident,handle(op.arg+2)))
                                return report("resident_distance_route");
                        } else {
                            VectorBits target{};
                            for (Word i=0;i<3;++i) {
                                const auto pc=op.arg+2+2*i;
                                target[i]=file.code.at(pc).arg;
                                if (!is(pc,Push,2,target[i]) || !is(pc+1,Cast,3))
                                    return report("resident_distance_point");
                            }
                            if (!is(frame.pc-2,Push,2,std::bit_cast<Word>(1.f)) ||
                                !is(frame.pc-1,Lt,2) || !objects->approaching(resident,target))
                                return report("resident_distance_route");
                        }
                        stack.pop_back();
                        frame.resume=op.arg;
                        frame.pc=frame.handler;
                        ++yields;
                        ++steps;
                        schedule(true);
                        continue;
                    }
                }
                // Retry a failed CI presentation query through its empty handler
                // on the next update. Other ready scripts keep their turn.
                if (objects && !restored && file.version==8 && frame.handler && !frame.outer_handler &&
                    frame.pc-op.arg==1 && stack.size()==1) {
                    const auto& query=file.code.at(op.arg);
                    const auto& handler=file.code.at(frame.handler);
                    if (query.op==Sys && !query.type && query.mode==plain && query.arg==126 &&
                        handler.op==IterExcept && handler.mode==plain && handler.type==1 && !handler.arg) {
                        stack.pop_back();
                        frame.resume=op.arg;
                        frame.pc=frame.handler;
                        ++yields;
                        ++steps;
                        schedule(true);
                        continue;
                    }
                }
                if (frame.marker_workers==2 && frame.marker_siblings==3 && frame.handler &&
                    frame.pc-op.arg==7 && stack.size()==1 && (!ready.empty() || !next.empty())) {
                    // This parent polls two scalar globals. Yield to every
                    // ready sibling and retry only through the empty handler.
                    const auto& handler=file.code.at(frame.handler);
                    auto flag=[&](Word at) {
                        const auto& get=file.code.at(at);
                        const auto& one=file.code.at(at+1);
                        return get.op==Push && get.mode==1 && get.type==2 && get.arg && get.arg<=file.globals &&
                            one.op==Push && !one.mode && one.type==2 && one.arg==std::bit_cast<Word>(1.f) &&
                            file.code.at(at+2).op==Eq;
                    };
                    if (handler.op!=IterExcept || handler.mode || handler.type!=1 || handler.arg ||
                        file.code.at(frame.pc-1).op!=Or || !flag(op.arg) || !flag(op.arg+3))
                        return report("worker_guard");
                    if (frame.marker_retries>=5 && !pending_countdown(active)) {
                        frame.marker_writer=queued_marker_writer(file.code.at(op.arg).arg,file.code.at(op.arg+3).arg);
                        if (!frame.marker_writer) return report("worker_wait_budget");
                        frame.marker_dispatch=update;
                    }
                    stack.pop_back();
                    frame.resume=op.arg;
                    frame.pc=frame.handler;
                    ++frame.marker_retries;
                    ++marker_waits;
                    ++yields;
                    ++steps;
                    schedule(true);
                    continue;
                }
                // Only retry this immediate global flag test while the
                // three-reference worker from the same parent is runnable.
                if (objects && !restored && file.version==8 && frame.companion_child &&
                    frame.handler && !frame.outer_handler && frame.pc-op.arg==3 &&
                    stack.size()==1 && op.arg>frame.script.start) {
                    const auto& start=file.code.at(op.arg-1);
                    const auto& load=file.code.at(op.arg);
                    const auto& one=file.code.at(op.arg+1);
                    const auto& test=file.code.at(op.arg+2);
                    const auto& handler=file.code.at(frame.handler);
                    const auto slot=std::bit_cast<float>(load.arg);
                    auto child=[&](const Runnable& r){return r.task==frame.companion_child;};
                    if (start.op==Call && start.mode==2 && start.type==1 &&
                        load.op==Push && load.mode==2 && load.type==7 && slot>=1 &&
                        slot<=frame.script.globals && std::trunc(slot)==slot &&
                        !file.global_continuation.at(static_cast<Word>(slot)-1) &&
                        one.op==Push && one.mode==1 && one.type==2 && one.arg==std::bit_cast<Word>(1.f) &&
                        test.op==Eq && test.mode==1 && test.type==2 && !test.arg &&
                        handler.op==IterExcept && handler.mode==1 && handler.type==1 && !handler.arg &&
                        (std::any_of(ready.begin(),ready.end(),child) || std::any_of(next.begin(),next.end(),child))) {
                        stack.pop_back();
                        frame.resume=op.arg;
                        frame.pc=frame.handler;
                        ++yields;
                        ++steps;
                        schedule(true);
                        continue;
                    }
                }
                // A backwards null-marker guard yields to queued children.
                // Only retry the observed variable / CAST / VALID loop.
                const bool awaiting_child=guard_deadline && update<=guard_deadline && guard_pc==frame.pc;
                if (!objects || restored || active!=1 || !frame.handler || op.arg==0 ||
                    frame.pc-op.arg!=3 || stack.size()!=1 || (guard_retries>=2 && !awaiting_child) ||
                    (ready.empty() && next.empty())) return report("branch_wait");
                const auto& load=file.code.at(op.arg);
                const auto& cast=file.code.at(op.arg+1);
                const auto& valid=file.code.at(op.arg+2);
                const auto& handler=file.code.at(frame.handler);
                if (load.op!=Push || load.mode!=plain+1 || load.type!=(plain?7u:2u) ||
                    cast.op!=Cast || cast.mode!=plain || cast.type!=4 || cast.arg ||
                    valid.op!=Sys || valid.mode!=plain || valid.type || valid.arg!=(plain?249u:256u) ||
                    handler.op!=IterExcept || handler.mode!=plain || handler.type!=1 || handler.arg)
                    return report("branch_wait");
                stack.pop_back();
                if (!guard_retries) guard_pc=frame.pc;
                frame.resume=op.arg;
                frame.pc=frame.handler;
                ++guard_retries;
                ++yields;
                ++steps;
                schedule(true);
                continue;
            }
            if (port && objects && file.version==7 && !restored && frame.handler &&
                !frame.outer_handler && stack.size()==1 && stack.back().animation_status &&
                stack.back().bits && frame.pc-op.arg==2 && op.arg>=frame.script.start &&
                objects->after_speaker(active,update))
                frame.speaker_turn=update;
            if (file.version==7 && !restored && frames.size()==1 && !frame.outer_handler &&
                frame.started && frame.deadline && callers.contains(active) && stack.size()==1 &&
                stack.back().bits && op.arg<frame.pc) {
                const auto& test=file.code.at(frame.pc-1);
                const bool voice=port && objects && frame.pc-op.arg==4 && test.op==Not &&
                    file.code.at(frame.pc-2).op==Sys && file.code.at(frame.pc-2).arg==458 &&
                    objects->after_voice_query(active,update);
                frame.condition_turn=(voice || (test.op==Eq && !test.mode && test.type==2 && !test.arg)) ? update : 0;
            }
            if (port && objects && file.version==7 && !restored && frame.handler &&
                !frame.outer_handler && stack.size()==1 && stack.back().animation_status &&
                stack.back().bits && frame.pc-op.arg==2 && op.arg>=frame.script.start &&
                objects->listener_order(active,update))
                frame.condition_turn=update;
            // A successful forward validity condition starts a new timing
            // interval. Keep this local to its task across handler visits.
            if (countdown && op.arg>frame.pc && stack.back().bits) {
                const auto& test=file.code.at(frame.pc-1);
                // In the empty branch a true literal enters the assignment
                // of the missing reference. That branch resets the clock
                // even though the next validity test skips the handoff.
                if ((test.op==Sys && test.arg==256) ||
                    (marker_search && frame.pc+2==frame.cycle_pause && op.arg>frame.cycle_pause &&
                     test.op==Eq && !test.mode && test.type==2) ||
                    (marker_search && frame.search_at==update && !frame.search_target &&
                     test.op==Push && !test.mode && test.type==6 && test.arg==1))
                    frame.condition_turn=update;
            }
            if (file.version==8 && active==2 && op.arg>frame.pc && stack.back().bits &&
                frame.pc>=2 && file.code.at(frame.pc-1).op==Not &&
                file.code.at(frame.pc-2).op==Sys && file.code.at(frame.pc-2).arg==249)
                frame.condition_turn=update;
            frame.pc=stack.back().bits ? frame.pc+1 : op.arg;
            stack.pop_back();
            ++steps;
            continue;
        case Jmp:
            if (op.type!=1 || (op.mode!=plain && op.mode!=plain+1)) return report("jump_encoding");
            if (visiting) return report("handler_jump");
            if (late_watch && frame.worker_watch.role==CiWorkerWatch::Role::timer &&
                op.mode==plain+1 && stack.empty() &&
                ((frame.pc==frame.handler-22 && op.arg==frame.handler-4) ||
                 (frame.pc>=frame.handler-4 && frame.pc<frame.handler-1 && op.arg==frame.pc+1))) {
                frame.pc=op.arg;
                ++steps;
                continue;
            }
            if (watching && frame.pc==frame.loop_start+55 && stack.empty() &&
                op.mode==plain+1 && op.arg==frame.pc+1) break;
            if (attaching && frame.pc==frame.abode_start+23 && stack.empty() &&
                op.mode==plain+1 && op.arg==frame.pc+1) break;
            if ((placing || listening || frame.offset_placements) && op.mode==plain+1 && op.arg>frame.pc && op.arg<frame.handler-2 &&
                stack.empty()) {
                frame.pc=op.arg;
                ++steps;
                continue;
            }
            if (polling && op.mode==plain+1 && op.arg==frame.pc+1 && stack.empty() &&
                file.code.at(frame.pc-1).op==Sys && file.code.at(frame.pc-1).arg==325) break;
            if ((follower || (second_wake && frame.relative_guard)) && op.mode==plain+1 && op.arg==frame.pc+1 &&
                op.arg==frame.follower_limit && stack.empty()) break;
            if (frame.outer_handler) {
                // The waking writer is now executing, so neither queue contains
                // its countdown. Its parent must still be waiting for this same
                // task and dispatch. The loop condition runs on the next turn.
                const bool writer_woke=countdown && frame.chained_pause && !frame.retry_pc &&
                    frame.placed_dispatch && frame.deadline==update && frame.pc+3==frame.handler &&
                    marker_parent_parked(frame.marker_parent,active,frame.placed_dispatch);
                if (op.mode!=plain || op.arg!=frame.loop_start || !stack.empty() ||
                    (frame.iterations>=18 && !pending_countdown(frame.marker_parent) &&
                     !marker_parent_parked(frame.marker_parent) && !writer_woke))
                    return report("loop_jump");
                ++frame.iterations;
                ++loop_updates;
                frame.resume=op.arg;
                frame.pc=frame.handler;
                ++yields;
                ++steps;
                schedule(true);
                continue;
            }
            frame.pc=op.arg;
            ++steps;
            continue;
        case Sys:
            if (!objects) return report("unbound_sys");
            if (!objects->trace(update,active,frame.script.id,frame.pc,op.arg,stack)) return report("trace_budget");
            if (port && file.version==7 && !restored && !visiting && !frame.outer_handler &&
                !op.mode && !op.type && frames.size()==1 && op.arg==203) {
                if (const auto failure=objects->request_intro(active,stack)) return report(failure);
                if (!objects->finish_trace(stack)) return report("trace_budget");
                break;
            }
            if (port && file.version==7 && !restored && !visiting && !frame.outer_handler &&
                !op.mode && !op.type && frames.size()==1 && op.arg==48 && objects->after_intro(active)) {
                if (frame.pc<frame.script.start+2 || frame.pc+1>=frame.handler)
                    return report("intro_release_sequence");
                const auto& load=file.code.at(frame.pc-2);
                const auto& kind=file.code.at(frame.pc-1);
                const auto& clear=file.code.at(frame.pc+1);
                if (load.op!=Push || load.mode!=1 || load.type!=2 || load.arg<=frame.script.globals ||
                    load.arg>frame.script.globals+frame.locals.size() ||
                    kind.op!=Push || kind.mode || kind.type!=1 || kind.arg ||
                    clear.op!=Cast || clear.mode!=1 || clear.type!=2 || clear.arg!=load.arg)
                    return report("intro_release_sequence");
                if (const auto failure=objects->release_whale(active,load.arg,variable(load.arg),stack))
                    return report(failure);
                if (!objects->finish_trace(stack)) return report("trace_budget");
                break;
            }
            if (frame.selection_worker && !frame.link_stride && file.version==8 &&
                !restored && !visiting && op.arg==48 && frame.pc==frame.script.start+25) {
                if (frames.size()!=1 || callers.contains(active) ||
                    !(frame.link_stride=selection_stride(file,frame,globals,*objects,update,active)))
                    return report("near_abode_scope");
                if (port) port->before_extension(cursor(),"near_abode_scope");
            }
            if (port && file.version==7 && !restored && !visiting && !frame.outer_handler &&
                !op.mode && !op.type && frames.size()==1 && (op.arg==278 || op.arg==180)) {
                if (op.arg==278) {
                    if (stack.size()!=2 || stack[0].type!=4 || stack[1].type!=2 ||
                        stack[1].bits!=std::bit_cast<Word>(3.f) || frame.pc+5>=frame.handler ||
                        !objects->can_follow(frame.script.id,active,stack[0].bits))
                        return report("unbound_sys");
                    // Admit the observed immediate orbit only. A free
                    // follow with the default zoom has different timing.
                    auto match=[&](Word step,Word opcode,Word type,Word bits) {
                        const auto& item=file.code.at(frame.pc+step);
                        return item.op==opcode && !item.mode && item.type==type && item.arg==bits;
                    };
                    if (!(match(1,Push,2,std::bit_cast<Word>(3.f)) || match(1,Push,2,std::bit_cast<Word>(6.f))) ||
                        !match(2,Push,2,0) || !(match(3,Push,2,0) || match(3,Push,2,std::bit_cast<Word>(22.5f))) ||
                        !match(4,Push,6,1) || !match(5,Sys,0,180))
                        return report("unbound_sys");
                    port->before_extension(cursor(),"unbound_sys");
                    objects->begin_follow(stack[0].bits,active);
                    stack.clear();
                } else if (!objects->follow_orbit(active,stack)) return report("unbound_sys");
                if (!objects->finish_trace(stack)) return report("trace_budget");
                break;
            }
            if (file.version==8 && op.arg==152 && frame.home_child) {
                const auto& load=file.code.at(frame.pc-1);
                if (op.mode!=1 || op.type || visiting || restored || frame.outer_handler || frame.retry_pc ||
                    frames.size()!=1 || frame.pc!=frame.opening_first_pc+22 || frame.pc>=frame.handler ||
                    ready.empty() || ready.back().task!=frame.home_child ||
                    load.op!=Push || load.mode!=2 || load.type!=7 ||
                    load.arg!=file.code.at(frame.opening_first_pc-1).arg || stack.size()!=1 ||
                    stack[0].type!=4 || !objects->request_opening_release(active,stack[0].bits))
                    return report("home_release_context");
                stack.clear();
                if (!objects->finish_trace(stack)) return report("trace_budget");
                break;
            }
            if (file.version==8 && (op.arg==216 || op.arg==464) && frame.opening_starts==3) {
                const auto first=frame.opening_first_pc;
                const bool home=op.arg==216;
                if (op.mode!=1 || op.type || visiting || restored || frame.outer_handler || frame.retry_pc ||
                    frame.pc!=first+(home?15:18) || frame.pc>=frame.handler || frames.size()!=1)
                    return report("opening_home_context");
                const auto& receiver=file.code.at(first+(home?12:16));
                if (receiver.op!=Push || receiver.mode!=2 || receiver.type!=7 ||
                    receiver.arg!=file.code.at(first-1).arg) return report("opening_home_source");
                if (home) {
                    const auto& load=file.code.at(first+13);
                    const auto& read=file.code.at(first+14);
                    if (load.op!=Push || load.mode!=2 || load.type!=7 ||
                        read.op!=Sys || read.mode!=1 || read.type || read.arg!=20)
                        return report("opening_home_source");
                    const Word slot=reference_slot(file,frame,load.arg,0,LocalQuery::point);
                    if (slot<=frame.script.globals || variable(slot).type!=4) return report("opening_home_source");
                    const auto point=objects->home_point(active,variable(slot).bits,stack);
                    if (!point) return report("opening_home_arguments");
                    if (port) port->before_extension(cursor(),"unbound_sys");
                    objects->set_opening_home(*point);
                } else {
                    const auto& value=file.code.at(first+17);
                    if (value.op!=Push || value.mode!=1 || value.type!=2 || stack.size()!=2 ||
                        value.arg!=stack[1].bits || !objects->set_opening_distance(active,stack))
                        return report("opening_home_distance");
                }
                stack.clear();
                if (!objects->finish_trace(stack)) return report("trace_budget");
                break;
            }
            if (file.version==8 && op.arg==473 && frame.opening_starts==3) {
                const auto first=frame.opening_first_pc;
                if (op.mode!=1 || op.type || visiting || restored || frame.outer_handler || frame.retry_pc ||
                    frame.pc!=first+11 || frame.pc>=frame.handler || frames.size()!=1)
                    return report("opening_link_context");
                // The two local loads immediately follow the last START.
                // Match them against the checked slots of the first START.
                auto same=[&](Word pc,Word source) {
                    const auto& load=file.code.at(pc);
                    return load.op==Push && load.mode==2 && load.type==7 && load.arg==file.code.at(source).arg;
                };
                if (!same(first+9,first-1) || !(same(first+10,first-3) || same(first+10,first-2)))
                    return report("opening_link_source");
                if (port) port->before_extension(cursor(),"unbound_sys");
                if (auto stop=objects->link_opening(active,stack)) return report(stop);
                if (!objects->finish_trace(stack)) return report("trace_budget");
                break;
            }
            if (file.version==8 && op.arg==18 && !op.type && stack.size()==2 &&
                stack[0].type==1 && stack[0].bits==19 && stack[1].type==4 &&
                objects->alignment_target(stack[1].bits) && !shared_property(19))
                return report("alignment_source");
            if (frame.animation_load) {
                if (op.arg==20 && frame.pc==frame.animation_load+4) {
                    if (stack.size()!=4 || stack[1].type!=4 || stack[1].bits!=frame.animation_id ||
                        stack[2].type!=1 || !stack[2].bits || stack[3].type!=1)
                        return report("resident_animation_data");
                    // SYS20 consumes the upper three operands. Keep the
                    // first handle for SYS17 and commit only at state 200.
                    frame.animation_clip=stack[2].bits;
                    frame.animation_repeats=stack[3].bits;
                    stack.resize(1);
                } else {
                    if (op.arg!=17 || frame.pc!=frame.animation_load+6 || stack.size()!=2 ||
                        stack[0].type!=4 || stack[0].bits!=frame.animation_id ||
                        stack[1].type!=1 || stack[1].bits!=200)
                        return report("resident_animation_state");
                    if (const auto failure=objects->request_animation(active,frame.animation_id,
                                                                     frame.animation_clip,frame.animation_repeats))
                        return report(failure);
                    frame.animation_load=0;
                    stack.clear();
                }
                if (!objects->finish_trace(stack)) return report("trace_budget");
                break;
            }
            if (port && !restored && file.version==7 && op.arg==64 && !op.mode && !op.type) {
                if (stack.size()!=1) return report("resident_played_operands");
                if (const auto failure=objects->played(active,stack.back())) return report(failure);
                if (!objects->finish_trace(stack)) return report("trace_budget");
                break;
            }
            if (late_watch) {
                const bool home=frame.worker_watch.role==CiWorkerWatch::Role::home;
                if (op.arg==72 || op.arg==138) {
                    if (op.arg==72) {
                        if (!frame.worker_watch.accepts_submission(file,frame.script,frame.pc,frame.handler) ||
                            !objects->request_named_site(active,frame.locals,stack))
                            return report("named_site_action_required");
                    } else if (home || frame.pc!=frame.handler-23 ||
                               !objects->arm_named_timer(active,frame.locals,stack))
                        return report("named_timer_required");
                    if (!objects->finish_trace(stack)) return report("trace_budget");
                    break;
                }
                if (home || op.arg==18 || op.arg==163 || op.arg==61) {
                    if (home ? op.arg!=18 || !objects->home_watch_read(active,frame.locals[0].bits,stack)
                             : !objects->named_watch_read(op.arg,stack,active)) return report("worker_read");
                    if (!objects->finish_trace(stack)) return report("trace_budget");
                    break;
                }
                if (op.arg!=140 && op.arg!=20 && op.arg!=22) return report("worker_service");
            }
            if (watching && op.arg==72) {
                if (frame.opening_worker==3) {
                    if (!objects->request_scratch(active,stack)) return report("watch_scratch_required");
                } else {
                    if (!objects->can_request_wood(active,stack)) return report("watch_action_required");
                    if (port) port->before_extension(cursor(),"watch_action_required");
                    if (!objects->request_wood(active,stack)) return report("watch_action_required");
                }
                if (!objects->finish_trace(stack)) return report("trace_budget");
                break;
            }
            if (watching && op.arg==61) {
                if (!objects->poll_site_action(active,stack,frame.opening_worker==3)) return report("watch_agenda");
                if (!objects->finish_trace(stack)) return report("trace_budget");
                break;
            }
            if (watching && op.arg==20) {
                if (const auto error=objects->watch_position(active,stack,frame.pc==frame.loop_start+282))
                    return report(error);
                if (!objects->finish_trace(stack)) return report("trace_budget");
                break;
            }
            if (frame.watch_member && (op.arg==18 || op.arg==19)) {
                if (!objects->watch_property(op,stack,frame.watch_member)) return report("watch_property");
                if (!objects->finish_trace(stack)) return report("trace_budget");
                break;
            }
            if (frame.watch_signal && frame.opening_worker==1 && !frame.outer_handler &&
                frame.deadline && update==frame.deadline && op.arg==18 && op.mode==1 && !op.type) {
                const Word p=frame.pc-frame.loop_start;
                if ((p!=13 && p!=17 && p!=21) || stack.size()!=2 || stack[0].type!=1 || stack[0].bits!=1 ||
                    stack[1].type!=4 || stack[1].bits!=frame.locals[(p-13)/4].bits)
                    return report("watch_read");
                stack.assign(1,Value{2,objects->initial_stage_bits(1)});
                if (!objects->finish_trace(stack)) return report("trace_budget");
                break;
            }
            if (file.version==8 && !visiting && !restored && op.mode==1 && !op.type &&
                (op.arg==18 || op.arg==163 || op.arg==485)) {
                const bool direct=frame.opening_worker>=2 && !frame.outer_handler && op.arg==163 &&
                    frame.pc==frame.script.start+20 && !next.empty() && next.front().frames.size()==1 &&
                    next.front().frames.front().watch_signal &&
                    next.front().frames.front().handler==next.front().frames.front().loop_start+5 &&
                    objects->opening_observer(frame.opening_worker,frame.locals) &&
                    stack.size()==1 && stack.back().bits==frame.locals[0].bits;
                const bool pile=frame.link_stride==17 && frame.pc>=frame.script.start+185 &&
                    (frame.handler==frame.script.start+582 || frame.handler==frame.script.start+600) &&
                    (op.arg!=18 || (!stack.empty() && objects->watched_site(active,stack.back().bits,true)));
                if (watching || direct || pile) {
                    const Word member=pile ? 0 : frame.locals.front().bits;
                    if (!objects->watch_query(op.arg,stack,active,member,pile)) return report("watch_read");
                    if ((direct && frame.handler==frame.script.start+67) || (watching && frame.pc==frame.loop_start+57))
                        frame.watch_member=member;
                    if (!objects->finish_trace(stack)) return report("trace_budget");
                    break;
                }
            }
            if (relative_read && op.arg==163) {
                if (const auto failure=objects->follower_fire(stack,active,frame.script.id,parked->object,true))
                    return report(failure);
                if (!objects->finish_trace(stack)) return report("trace_budget");
                break;
            }
            if (follows_read && op.arg==163) {
                if (frame.pc<frame.loop_start+3 ||
                    (repeat ? frame.pc!=frame.primary_pc : frame.follower_limit!=0))
                    return report("follower_query_unverified");
                const auto& valid=file.code.at(frame.pc-3);
                const auto& branch=file.code.at(frame.pc-2);
                const auto& load=file.code.at(frame.pc-1);
                if (valid.op!=Sys || valid.arg!=249 || valid.mode!=plain || valid.type ||
                    branch.op!=Jz || branch.mode!=plain+1 || branch.type!=1 || branch.arg<=frame.pc ||
                    branch.arg>frame.handler-2 ||
                    load.op!=Push || load.mode!=plain+1 || load.type!=7)
                    return report("follower_query_unverified");
                if (const auto failure=objects->follower_fire(stack,active,frame.script.id,parked->object,false,repeat))
                    return report(failure);
                frame.primary_pc=frame.pc;
                frame.follower_limit=branch.arg;
                if (!objects->finish_trace(stack)) return report("trace_budget");
                break;
            }
            if (recipient && frame.pc!=frame.loop_start+2) {
                if (const auto failure=objects->recipient_property(op,stack,frame.recipient_reads))
                    return report(failure);
                if (!objects->finish_trace(stack)) return report("trace_budget");
                break;
            }
            if (frame.transfer_block && op.arg!=18 && op.arg!=19 && op.arg!=20 &&
                op.arg!=22 && op.arg!=30)
                return report("transfer_service");
            if (file.version==7 && (op.arg==16 || op.arg==156) && (!listening || visiting))
                return report("click_context");
            if (file.version==7 && (op.arg==43 || op.arg==53) &&
                (visiting || !(listening || frame.placed_argument))) {
                if (!port || visiting || op.arg!=43 || op.mode || op.type ||
                    !objects->intro_sound(active,stack)) return report("cue_context");
                port->before_extension(cursor(),"cue_context");
            }
            if (countdown && op.arg==256) {
                frame.placed_checked=stack.size()==1 && stack[0].type==4 ? stack[0].bits : 0;
                if (marker_search && frame.search_at==update && !frame.search_target &&
                    frame.condition_turn==update && frame.pc+3==frame.placed_call &&
                    frame.placed_call+3==frame.placed_pause && stack.size()==1 &&
                    stack[0].placed_miss && !frame.placed_checked) {
                    const auto& skip=file.code.at(frame.pc+1);
                    if (skip.op==Jz && skip.type==1 && skip.mode==1 && skip.arg+1==frame.placed_pause)
                        frame.skipped_at=update;
                }
            }
            if (marker_search && (op.arg==51 || op.arg==24)) {
                const bool search=op.arg==51;
                const Word back=search ? 4 : 2;
                if (frame.pc<frame.loop_start+back) return report("placed_near_context");
                const auto& load=file.code.at(frame.pc-back);
                const auto& read=file.code.at(frame.pc-back+1);
                if (load.op!=Push || load.mode!=1 || load.type!=2 || load.arg<=frame.script.globals ||
                    load.arg>frame.script.globals+6 || variable(load.arg).type!=4 ||
                    read.op!=Sys || read.mode || read.type || read.arg!=23)
                    return report("placed_near_marker");
                const Word center=variable(load.arg).bits;
                if (search ? frame.search_at==update :
                    (frame.search_at!=update || frame.search_marker!=center ||
                     frame.condition_turn!=update || frame.placed_checked!=frame.search_target))
                    return report("placed_near_scope");
                if (const auto failure=objects->placed_near(op,stack,center,frame.placed_checked))
                    return report(failure);
                if (search) {
                    frame.search_at=update;
                    frame.search_marker=center;
                    frame.search_target=stack[0].bits;
                } else frame.search_marker=0;
                if (!objects->finish_trace(stack)) return report("trace_budget");
                break;
            }
            if (file.version==7 && op.arg==34) {
                if (port && !restored && !visiting && !frame.outer_handler && !op.mode && !op.type &&
                    frame.pc>=frame.script.start+3 && stack.size()==4 &&
                    stack[0].type==4 && objects->bw_resident(stack[0].bits)) {
                    // The handoff to the camera uses only SYS5 rather
                    // than the resident reference and SYS23 pair.
                    const auto& read=file.code.at(frame.pc-1);
                    auto resident=[&](Word at) -> Word {
                        const auto& load=file.code.at(at);
                        if (load.op!=Push || load.mode!=1 || load.type!=2) return 0;
                        const auto& value=variable(load.arg);
                        return value.type==4 ? value.bits : 0;
                    };
                    if (read.op!=Sys || read.mode || read.type) return report("resident_focus_context");
                    if (read.arg==5) {
                        if (const auto failure=objects->face_intro_camera(active,resident(frame.pc-2),stack))
                            return report(failure);
                    } else {
                        if (read.arg!=23) return report("resident_focus_context");
                        if (const auto failure=objects->face_resident(active,resident(frame.pc-3),
                                                                     resident(frame.pc-2),stack))
                            return report(failure);
                    }
                    if (!objects->finish_trace(stack)) return report("trace_budget");
                    break;
                }
                if (!placing || visiting || frame.pc<frame.loop_start+2) return report("worker_focus_context");
                const auto& load=file.code.at(frame.pc-2);
                const auto& read=file.code.at(frame.pc-1);
                if (load.op!=Push || load.mode!=1 || load.type!=2 || load.arg<=frame.script.globals ||
                    load.arg>frame.script.globals+6 || variable(load.arg).type!=4 ||
                    !objects->marker(variable(load.arg).bits) || read.op!=Sys || read.arg!=23)
                    return report("worker_focus_marker");
            }
            if (!restored && !visiting && frame.pc+1<file.code.size() &&
                objects->discard_read(op,file.code[frame.pc+1],stack)) {
                if (!objects->finish_trace(stack,true)) return report("trace_budget");
                diag.maximum("steps",steps+handler_steps+2,step_budget(),"Entry instruction budget exceeded.");
                ++steps;
                ++frame.pc;
                break;
            }
            {
                const auto before=objects->x_count();
                const auto next_op=frame.pc+1<file.code.size() ? &file.code[frame.pc+1] : nullptr;
                if (port && file.version==7 && !op.mode && op.arg==24 && !op.type &&
                    stack.size()==4 && stack[0].type==4 && objects->shore_step(stack[0].bits))
                    port->before_extension(cursor(),"unbound_sys");
                if (port && file.version==7 && op.arg==349 && !op.type && stack.size()==3 &&
                    stack[1].type==1 && stack[1].bits==8 && stack[0].bits==0)
                    port->before_extension(cursor(),"detail_mode_unverified");
                if (port && file.version==7 && op.arg==22 && op.type==2 && stack.size()==3 &&
                    stack[0].type==1 && stack[0].bits==11 && stack[1].type==4 &&
                    stack[2].type==2 &&
                    ((stack[2].bits==std::bit_cast<Word>(.6f) && objects->can_redirect(stack[1].bits)) ||
                     (stack[2].bits==std::bit_cast<Word>(.4f) && objects->listener_rate(active,stack[1].bits,.4f))))
                    port->before_extension(cursor(),"resident_rate");
                if (port && file.version==7 && op.arg==22 && op.type==2 && stack.size()==3 &&
                    stack[0].type==1 && stack[0].bits==11 && stack[1].type==4 &&
                    stack[2].type==2 && stack[2].bits==std::bit_cast<Word>(.3f) &&
                    objects->can_change_stride(stack[1].bits))
                    port->before_extension(cursor(),"resident_rate_timing");
                if (port && file.version==8 && op.arg==68 && !op.type && stack.size()==5 &&
                    stack[0].type==4 && objects->first_named_action(stack[0].bits) &&
                    stack[1].type==1 && stack[1].bits==1 && stack[2].type==1 &&
                    stack[2].bits==1 && stack[3].type==1 && stack[3].bits==1 &&
                    stack[4].type==2 && stack[4].bits==std::bit_cast<Word>(1.f))
                    port->before_extension(cursor(),"placed_action_context");
                if (port && file.version==7 && !op.mode && !op.type && op.arg==326 && stack.size()==1 &&
                    stack[0].type==1 && stack[0].bits==0 && objects->effect_start(active))
                    port->before_extension(cursor(),"unverified_special");
                if (port && file.version==7 && !op.mode && op.type==2 && op.arg==63 && stack.size()==1 &&
                    stack[0].type==1 && stack[0].bits==1 && objects->interface_pending(active))
                    port->before_extension(cursor(),"intro_interface_unverified");
                if (port && file.version==7 && !op.mode && !op.type && op.arg==56 && objects->welcome_start(active))
                    port->before_extension(cursor(),"flock_setting");
                if (port && file.version==7 && !op.mode && !op.type && op.arg==24 && objects->hand_cut(active))
                    port->before_extension(cursor(),"intro_hand_reposition_required");
                // Only 580-582's immediate readback on the same task.
                // Keep the age guard for every other position query.
                bool home_read=late_watch && op.arg==20 && frame.pc==frame.handler-65;
                if (file.version==8 && op.arg==20 && !op.type && !restored && !visiting &&
                    !frame.outer_handler && frames.size()==1 && frame.opening_starts==3 &&
                    stack.size()==1 && stack[0].type==4) {
                    const auto first=frame.opening_first_pc;
                    const bool after_distance=frame.pc==first+20;
                    if ((after_distance || frame.pc==first+17) &&
                        objects->can_read_home_position(active,stack[0].bits,after_distance)) {
                        const auto& load=file.code.at(frame.pc-1);
                        home_read=load.op==Push && load.mode==2 && load.type==7 &&
                                  load.arg==file.code.at(first-1).arg;
                    }
                }
                if (position && stack.size()==5 && !repeat) frame.primary_marker=stack.back().bits;
                if (const auto failure=objects->invoke(file.version,op,stack,frame.script.id,next_op,
                                                       frame.local_query,active,frame.placing_markers,
                                                       frame.transfer_block && !visiting ? frame.transferred_companion : 0,
                                                       frame.transfer_block && !visiting ? frame.transferred_marker : 0,
                                                       position || distance || (watching && op.arg==22) ||
                                                       (repeat && follows_read && op.arg==249),
                                                       port && file.version==7 && !restored,home_read,
                                                       attaching ? frame.abode_town : 0,frame.offset_placements))
                    return report(failure);
                if (port && file.version==7 && op.arg==326 && objects->sea_delay(active,update)==45)
                    frame.condition_turn=update;
                if (!objects->finish_trace(stack)) return report("trace_budget");
                if (objects->measures_waits() && objects->x_count()!=before)
                    x_dispatch.push_back({update,active});
            }
            break;
        default: return report("unsupported_operation");
        }
        if (visiting) ++handler_steps;
        else ++steps;
        ++frame.pc;
    }
    return report(nullptr);
}
} // namespace chl::entry
