#pragma once
#include "exclusion.hpp"
#include "action_lists.hpp"
#include "relative_values.hpp"
#include "placed_alignment.hpp"
#include <array>
#include <cmath>
#include <istream>
#include <optional>
#include <ostream>

namespace chl::entry {
// One observed v50 layout. Only numeric observations are exposed. A companion
// does not identify a script handle or authenticate the rest of a slot.
struct Companion {
    ActionLists actions;
    Word phase=0,elapsed=0,flags=0,nonzero=0,placed_name_units=0,placed_subtype=0;
    std::array<Word,3> tail{};
    std::array<Word,3> property_bits{};
    std::array<Word,2> learning{};
    std::optional<Word> tattoo_one,placed_property8,placed_alignment,transfer_child14;
    std::optional<RelativeValues> relative_values;
    void write(std::ostream& out,bool include_learning=false) const {
        out << "{\"profile\":\"ci\",\"executed\":false,\"world_loaded\":false,"
               "\"stage\":" << phase << ",\"elapsed\":" << elapsed
            << ",\"active_rows\":" << flags << ",\"nonzero_rows\":" << nonzero << ",\"tail_flags\":["
            << tail[0] << ',' << tail[1] << ',' << tail[2] << "],\"action_lists\":";
        actions.write(out);
        if (placed_name_units)
            out << ",\"placed_name_units\":" << placed_name_units
                << ",\"placed_subtype\":" << placed_subtype;
        if (include_learning)
            out << ",\"learning_enabled\":[" << learning[0] << ',' << learning[1] << ']';
        if (tattoo_one)
            out << ",\"tattoo_one_enabled\":" << *tattoo_one;
        if (placed_property8)
            out << ",\"property8_bits\":" << *placed_property8;
        if (placed_alignment)
            out << ",\"property19_bits\":" << *placed_alignment;
        if (transfer_child14)
            out << ",\"transfer_child14_bits\":" << *transfer_child14;
        if (relative_values) relative_values->write(out);
        out << ",\"property_bits\":{\"1\":" << property_bits[0] << ",\"32\":" << property_bits[1]
            << ",\"35\":" << property_bits[2] << "}}\n";
    }
};

inline Companion read_companion(std::istream& source, Word version,bool include_learning=false,
                                bool placed=false,bool settings=false,bool relative=false,
                                bool transfer=false) {
    const detail::Diagnostic diag{version,"companion"};
    diag.expect("companion_profile",version,8,"Only measured on the expansion.");
    constexpr std::size_t budget=5978+4*ActionLists::capacity;
    std::array<char,budget+1> buffer{};
    source.read(buffer.data(),buffer.size());
    const auto bytes=static_cast<std::size_t>(source.gcount());
    const std::size_t minimum=placed?5959:5966;
    diag.check(source.eof() && !source.bad() && bytes>=minimum && bytes<=budget &&
               (placed || (bytes-minimum)%4==0),
               "companion_size",bytes,detail::Range{minimum,budget},"Unsupported companion length.");
    const std::string_view raw(buffer.data(),bytes);
    auto at=[&](std::size_t pos){return read_word(raw,pos);};
    diag.expect("companion_version",at(0),50,"Unknown companion revision.");
    Companion result;
    std::size_t shift;
    if (placed) {
        // A single, counted private name. Never export its contents.
        result.placed_subtype=at(4);
        diag.check(at(4)==1 || at(4)==8 || at(4)==12 || at(4)==16,"companion_subtype",at(4),"1/8/12/16",
                   "Unmeasured placed companion subtype.");
        const Word units=at(28);
        const bool measured=result.placed_subtype==1 ? (units==4 || units==6 || units==7) :
                            result.placed_subtype==12 ? (units==6 || units==8 || units==9) :
                            result.placed_subtype==8 ? (units==7 || units==9) : (units==5 || units==6);
        diag.check(measured,"companion_name_units",units,"observed_for_subtype",
                   "Unmeasured placed companion name length.");
        for (Word i=0;i<units;++i)
            diag.check(raw[32+2*i]!=0 && raw[33+2*i]==0,"companion_name_encoding",i,"nonzero_latin1",
                       "Unexpected placed name unit.");
        for (Word i=0;i<28;i+=4)
            diag.expect("companion_name_padding",at(32+2*units+i),0,"Unexpected name trailer.");
        result.placed_name_units=units;
        shift=87-(60+2*units);
    } else {
        // Assigned profiles use a different prefix with two name fields.
        const bool shorter=at(35)==4;
        shift=shorter ? 12 : 0;
        diag.expect("companion_name_units",at(shorter?35:41),shorter?4:7,"Unsupported assigned profile layout.");
    }
    const auto base=5978-shift;
    diag.check(bytes>=base && bytes<=budget-shift && (bytes-base)%4==0,
               "companion_size",bytes,detail::Range{base,budget-shift},
               "Length disagrees with profile layout.");
    if (settings) {
        diag.check(placed,"companion_settings_layout",result.placed_subtype,
                   "1/8/12/16","Unmeasured settings layout.");
        const Word header=at(8),copy=at(bytes-17);
        diag.check((header & ~2u)==0xfd0f0700u,"companion_tattoo_mask",header,"observed",
                   "Unknown placed settings header.");
        diag.expect("companion_tattoo_copy",copy,header & 2u,"Inconsistent tattoo settings.");
        result.tattoo_one=copy>>1;
    }
    // Skip the private name and opaque prefix. Walk both variable-length tables.
    std::size_t pos=87-shift;
    std::array<bool,61> ids{};
    for (unsigned table=0;table<2;++table) {
        diag.expect("companion_rows",at(pos),40,"Unexpected table count.");
        pos+=4;
        const std::size_t end=(table==0 ? 1587 : 2871)-shift;
        for (Word i=0;i<40;++i) {
            diag.check(pos+20<=end,"companion_row",pos+20,end,"Incomplete row.");
            const Word enabled=at(pos), count=at(pos+16);
            diag.maximum("companion_flag",enabled,1,"Invalid row flag.");
            if (!table) {
                result.flags+=enabled;
                const float value=std::bit_cast<float>(at(pos+4));
                diag.check(std::isfinite(value),"companion_row_value",at(pos+4),"finite",
                           "Invalid primary row value.");
                if (value!=0.f) ++result.nonzero;
            } else {
                diag.expect("companion_index",at(pos+4),i,"Unexpected secondary row index.");
            }
            pos+=20;
            diag.check(count && count<=(end-pos)/12 && (!table || count==1),
                       "companion_children",count,table ? 1 : (end-pos)/12,"Invalid row size.");
            for (Word j=0;j<count;++j,pos+=12) {
                const auto id=at(pos+8);
                if (table) {
                    diag.expect("companion_child",id,0,"Unexpected secondary row key.");
                } else {
                    diag.maximum("companion_key",id,ids.size()-1,"Unsupported child key.");
                    diag.check(!ids[id],"companion_duplicate",id,"unique","Duplicate child key.");
                    ids[id]=true;
                    if (transfer && i==4 && !j && count==3 && id==14)
                        result.transfer_child14=at(pos);
                }
            }
        }
        diag.expect("companion_table_end",pos,end,"Unexpected table extent.");
    }
    diag.expect("companion_section",at(pos),337,"Unrecognized section.");
    if (include_learning) {
        diag.expect("companion_learning_count",at(4543-shift),6,"Unsupported learning table.");
        for (std::size_t i=0;i<result.learning.size();++i) {
            const auto v=at(4555-shift+12*i);
            diag.maximum("companion_learning",v,1,"Invalid learning flag.");
            result.learning[i]=v;
        }
    }
    diag.expect("companion_group_count",at(4619-shift),44,"Unsupported category table.");
    pos=5211-shift;
    for (Word group=0;group<2;++group) {
        const auto count=at(pos);
        pos+=4;
        const bool named=group==1 && count==ActionLists::named_order.size() && settings &&
                         result.placed_subtype==16 && result.tattoo_one==1 && !result.actions.size();
        if (!named) diag.maximum("companion_actions",count,group ? 3 : 4,"Unsupported action count.");
        for (Word j=0;j<count;++j,pos+=4) {
            const auto key=at(pos);
            const bool valid=named ? result.actions.append_named(group,key) : result.actions.append(group,key);
            diag.check(valid,"companion_action",key,"unique measured key",
                       "Unknown or duplicate action.");
        }
    }
    diag.expect("companion_extent",bytes,base+4*result.actions.size(),"List extent disagrees with suffix.");
    diag.expect("companion_anchor",at(pos),1,"Missing stage anchor.");
    for (auto offset : {pos+8,pos+20})
        diag.expect("companion_padding",at(offset),0,"Unknown stage layout.");
    result.phase=at(pos+12);
    diag.check(result.phase==0 || result.phase==12 || result.phase==13,
               "companion_stage",result.phase,"0,12,13","Unmeasured stage.");
    result.elapsed=at(pos+16);
    // At +4 these records hold property 19. Zero in the initial controls
    // was a value, so enforce the old zero check only on other layouts.
    const bool second=placed && result.placed_subtype==1 && !result.actions.size() && !result.phase;
    if (relative)
        diag.check(second,"relative_layout",result.placed_subtype,"1",
                   "Requires the initial placed subtype 1 layout.");
    if (second) {
        RelativeValues values{at(pos+24),at(pos+4),at(pos+74)};
        values.validate(diag);
        if (relative) result.relative_values=values;
    } else if (result.actions.groups[1].size()==ActionLists::named_order.size()) {
        // The script's unit scale does not replace the original saved
        // scalar. Check strength and alignment relative to the shifted anchor.
        diag.expect("named_stage",result.phase,0,"Different named companion stage.");
        diag.expect("named_scale",at(pos+74),std::bit_cast<Word>(.25f),"Different saved scale.");
        diag.expect("named_strength",at(pos+24),std::bit_cast<Word>(1.f),"Different saved strength.");
        diag.expect("named_alignment",at(pos+4),std::bit_cast<Word>(-.7f),"Different saved alignment.");
        result.placed_alignment=at(pos+4);
        // Only the occupied category indices were checked. The numeric
        // entries do not establish probabilities or gameplay effects.
        const auto& ids=result.actions.groups[1];
        for (Word key=0;key<44;++key) {
            const bool active=std::find(ids.begin(),ids.end(),key)!=ids.end();
            const auto start=4623-shift+8*key;
            diag.check((at(start)!=0)==active && !at(start+4),"named_category",key,"measured membership",
                       "Category and action list disagree.");
        }
    } else if (settings && result.placed_subtype==16 && result.tattoo_one==1 &&
               !result.actions.size() && !result.phase && at(pos+74)==std::bit_cast<Word>(.25f)) {
        const auto value=at(pos+4);
        diag.check(!value || PlacedAlignment::measured_write(value),"companion_alignment",value,
                   "observed","Unknown alignment on a placed subtype 16.");
        result.placed_alignment=value;
    } else diag.expect("companion_padding",at(pos+4),0,"Unknown stage layout.");
    if (settings && result.placed_subtype!=1) {
        const auto bits=at(pos+74);
        diag.check(std::isfinite(std::bit_cast<float>(bits)),"companion_property8",bits,"finite",
                   "Nonfinite placed control field.");
        result.placed_property8=bits;
    }
    result.property_bits={at(bytes-4),at(pos+36),at(pos+50)};
    if (transfer) {
        diag.check(placed && result.placed_subtype==8 && result.placed_name_units==7 &&
                   !result.phase && !result.actions.size() && result.transfer_child14.has_value(),
                   "transfer_layout",result.placed_subtype,"placed_8","Unmeasured transfer record.");
        const auto one=std::bit_cast<Word>(1.f);
        const Word bits=result.property_bits[1];
        diag.check(bits==0 || bits==one,"transfer_property32",bits,"binary_0_or_1",
                   "Unmeasured property 32.");
        diag.expect("transfer_child14",*result.transfer_child14,bits ? 0u : one,
                    "Inconsistent property 32 and child 14.");
    }
    for (auto bits : result.property_bits)
        diag.check(std::isfinite(std::bit_cast<float>(bits)),"companion_scalar",bits,"finite",
                   "Nonfinite control field.");
    for (std::size_t i=0;i<result.tail.size();++i) {
        result.tail[i]=at(pos+98+4*i);
        diag.maximum("companion_tail",result.tail[i],1,"Invalid trailing flag.");
        diag.expect("companion_suffix",at(pos+110+4*i),240,"Unexpected trailing section.");
    }
    return result;
}
} // namespace chl::entry
