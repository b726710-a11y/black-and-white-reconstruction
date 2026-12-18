#pragma once
#include "chl.hpp"
#include <charconv>
#include <cmath>
#include <istream>
#include <optional>
#include <set>

namespace chl::entry {
struct Town {
    Word id;
    float x,z;
    std::optional<Word> initial_owner;
};

struct Level {
    std::vector<Town> towns;
    std::map<std::pair<Word,Word>,float> initial_belief;
    struct Abode {Word town; float x,z,rotation=0,scale=0; std::string label{};};
    struct IsleBuilding {float x,z,rotation,scale;};
    std::vector<IsleBuilding> isle_buildings;
    std::vector<Abode> abodes;
    std::vector<Abode> centers;
    struct Feature {
        float x,z;
        bool animated,unit_scale;
        std::string name;
        Word subtype=0;
        bool zero_offset=false;
        float rotation=0,scale=0;
    };
    std::vector<Feature> features;
    struct Mobile {float x,z; bool supported;};
    std::vector<Mobile> mobile52;
    bool initial_mobile5=false;
    std::map<Word,std::vector<Mobile>> expansion_static;
};

// Optional, author-supplied type declarations. No inferred labels, resources
// or paths. Assign only feature kinds with a measured expansion query.
inline void bind_feature_types(Level& level,std::istream& source) {
    const detail::Diagnostic diag{8,"level"};
    constexpr std::size_t budget=2048;
    diag.check(source.good(),"type_file",0,1,"Cannot read the type table.");
    std::string raw(budget+1,'\0');
    source.read(raw.data(),static_cast<std::streamsize>(raw.size()));
    raw.resize(static_cast<std::size_t>(source.gcount()));
    diag.maximum("type_bytes",raw.size(),budget,"Feature table too large.");
    diag.check(source.eof() && !raw.empty() && raw.find('\0')==raw.npos,
               "type_stream",0,1,"Empty, incomplete or binary table.");
    for (auto& ch:raw) if (ch>='a' && ch<='z') ch=static_cast<char>(ch-'a'+'A');
    std::set<Word> ids;
    std::set<std::string_view> names;
    std::string_view rest(raw);
    Word line=0;
    while (!rest.empty()) {
        auto row=rest.substr(0,rest.find('\n'));
        rest.remove_prefix(row.size()+(row.size()<rest.size()));
        if (row.ends_with('\r')) row.remove_suffix(1);
        ++line;
        const auto sep=row.find('\t');
        diag.check(sep==2 && row.size()>=4 && row.size()<=131,
                   "type_line",line,"ID_TAB_LABEL","Expected two digits, tab, label.");
        const auto text=row.substr(0,sep),name=row.substr(sep+1);
        diag.check(text=="90" || text=="89" || text=="44" || text=="43",
                   "type_code",line,"supported_code","Unknown feature type.");
        const Word code=10u*(text[0]-'0')+(text[1]-'0');
        diag.check(name.front()!=' ' && name.back()!=' ' &&
                   name.find_first_not_of("ABCDEFGHIJKLMNOPQRSTUVWXYZ_0123456789 ()-")==name.npos,
                   "type_label",line,"identifier","Invalid label.");
        diag.check(ids.insert(code).second && names.insert(name).second,
                   "type_duplicate",line,"unique","Duplicate type or label.");
        Word count=0;
        for (auto& item:level.features) {
            if (item.animated || item.name!=name) continue;
            diag.check(code>44 || item.zero_offset,"type_offset",line,0,"Unknown initial vertical offset.");
            item.subtype=code;
            ++count;
        }
        diag.check(count>0,"type_missing",line,"feature","No matching declaration.");
        diag.maximum("type_count",count,code==90?32:code==44?9:1,"Unmeasured number of declarations.");
    }
}

// Extract initial declarations only. Ignore unrelated records and never
// interpret a level string as a local path, code, or a request to read a file.
inline Level read_level(std::istream& source, Word version, bool scene=false) {
    const detail::Diagnostic diag{version,"level"};
    constexpr std::size_t budget=2u<<20;
    diag.check(source.good(),"level_file",0,1,"Cannot read level.");
    std::string bytes(budget+1,'\0');
    source.read(bytes.data(),static_cast<std::streamsize>(bytes.size()));
    bytes.resize(static_cast<std::size_t>(source.gcount()));
    diag.maximum("level_bytes",bytes.size(),budget,"Level read budget exceeded.");
    diag.check(source.eof() && bytes.find('\0')==std::string::npos,"level_stream",0,1,"Incomplete or binary input.");
    const auto expected=version==7 ? R"level(LOAD_LANDSCAPE(".\DATA\LANDSCAPE\LAND1.LND"))level"
                                  : R"level(LOAD_LANDSCAPE(".\DATA\LANDSCAPE\CREATUREISLES\ISLE01.LND"))level";
    std::set<Word> ids;
    Level level;
    unsigned line=0, declarations=0;
    for (auto& ch:bytes) if (ch>='a' && ch<='z') ch=static_cast<char>(ch-'a'+'A');
    std::string_view remaining(bytes);
    while (!remaining.empty()) {
        ++line;
        auto raw=remaining.substr(0,remaining.find('\n'));
        remaining.remove_prefix(raw.size()+(raw.size()<remaining.size()));
        const auto first=raw.find_first_not_of(" \t\r");
        if (first==std::string_view::npos) continue;
        auto row=raw.substr(first,raw.find_last_not_of(" \t\r")-first+1);
        if (row.starts_with("LOAD_LANDSCAPE")) {
            diag.check(row==expected && !declarations,"terrain_line",line,"profile","Missing or mismatched terrain.");
            ++declarations;
            continue;
        }
        const bool abode=row.starts_with("CREATE_ABODE");
        const bool belief=scene && version==7 && row.starts_with("SET_TOWN_BELIEF");
        const bool center=scene && version==8 && row.starts_with("CREATE_TOWN_CENTRE(");
        const bool mobile=scene && row.starts_with("CREATE_MOBILE_STATIC(");
        const bool animated=row.starts_with("CREATE_ANIMATED_STATIC");
        const bool isle=scene && version==8 && row.starts_with("CREATE_CREATURE_ISLES_BUILDING(");
        const bool feature=isle || animated || row.starts_with("CREATE_NEW_FEATURE");
        if (!center && !mobile && !abode && !feature && !belief &&
            (!row.starts_with("CREATE_TOWN") || row.starts_with("CREATE_TOWN_"))) continue;
        auto check=[&](bool ok) {
            diag.check(ok,"level_line",line,belief?"SET_TOWN_BELIEF":mobile?"CREATE_MOBILE_STATIC":feature?"feature":abode?"CREATE_ABODE":"CREATE_TOWN",
                       "Malformed initial declaration.");
        };
        auto take=[&](std::string_view prefix) {
            check(row.starts_with(prefix));
            row.remove_prefix(prefix.size());
        };
        auto number=[&](auto& value) {
            const auto begin=row.data();
            const auto parsed=std::from_chars(begin,begin+row.size(),value);
            check(parsed.ec==std::errc{} && parsed.ptr-begin<=12);
            const auto n=static_cast<std::size_t>(parsed.ptr-begin);
            check(row.substr(0,n).find_first_not_of("0123456789.")==std::string_view::npos);
            row.remove_prefix(n);
        };
        auto label=[&] {
            auto n=row.find_first_not_of("ABCDEFGHIJKLMNOPQRSTUVWXYZ_0123456789");
            check(n!=std::string_view::npos && n>0 && n<=64);
            row.remove_prefix(n);
        };
        Town t{};
        Word unused=0;
        if (belief) {
            take("SET_TOWN_BELIEF(");
            number(t.id);
            take(", \"");
            Word player=0;
            if (row.starts_with("PLAYER_ONE")) {
                take("PLAYER_ONE");
                player=1;
            } else take("NEUTRAL");
            take("\", ");
            float value=0;
            number(value);
            take(")");
            check(row.empty() && value>=0 && value<=10);
            diag.maximum("town_beliefs",level.initial_belief.size()+1,512,"Belief index budget exceeded.");
            diag.check(level.initial_belief.emplace(std::pair{t.id,player},value).second,
                       "town_belief",line,"unique","Duplicate starting belief.");
            continue;
        }
        if (mobile) {
            take("CREATE_MOBILE_STATIC(\"");
            number(t.x); take(","); number(t.z); take("\", "); number(t.id);
            if (version==7 && t.id==5) level.initial_mobile5=true;
            if (version==7 ? t.id!=52 : (t.id!=30 && t.id!=34)) continue;
            float transform[5]{};
            for (float& field:transform) {
                take(", ");
                const bool negative=row.starts_with('-');
                if (negative) row.remove_prefix(1);
                number(field);
                check(std::isfinite(field));
                if (negative) field=-field;
            }
            take(")");
            check(row.empty() && t.x>=0 && t.x<5120 && t.z>=0 && t.z<5120);
            if (version==8) {
                auto& rows=level.expansion_static[t.id];
                diag.maximum("expansion_static",rows.size()+1,2048,"Mobile record budget exceeded.");
                rows.push_back({t.x,t.z,transform[4]>0});
                continue;
            }
            diag.maximum("mobile_52",level.mobile52.size()+1,2048,"Mobile record budget exceeded.");
            level.mobile52.push_back({t.x,t.z,transform[0]==0 && transform[1]==0 &&
                                      transform[3]==0 && transform[4]==1});
            continue;
        }
        if (feature) {
            take(isle?"CREATE_CREATURE_ISLES_BUILDING(\"":
                 animated?"CREATE_ANIMATED_STATIC(\"":"CREATE_NEW_FEATURE(\"");
        } else {
            take(center?"CREATE_TOWN_CENTRE(":abode?"CREATE_ABODE(":"CREATE_TOWN("); number(t.id); take(", \"");
        }
        number(t.x); take(","); number(t.z); take("\", \"");
        std::string_view feature_name;
        float rotation=0,scale=0;
        if (feature) {
            auto n=row.find_first_not_of("ABCDEFGHIJKLMNOPQRSTUVWXYZ_0123456789 ()-");
            check(n!=std::string_view::npos && n>0 && n<=128);
            feature_name=row.substr(0,n);
            row.remove_prefix(n);
        } else {
            if (row.starts_with("NEUTRAL\"")) t.initial_owner=0;
            if (row.starts_with("PLAYER_ONE\"")) t.initial_owner=1;
            const auto before=row;
            label();
            if (abode) feature_name=before.substr(0,before.size()-row.size());
        }
        if (abode || center || feature) {
            take("\"");
            const int count=abode?4:(animated || isle)?2:3;
            for (int i=0;i<count;++i) {
                take(", ");
                const bool negative=row.starts_with('-');
                if (negative) row.remove_prefix(1);
                number(unused);
                if (!animated && i<2)
                    (i ? scale : rotation)=(negative ? -float(unused) : float(unused))*.001f;
                if (negative && animated && i==count-1) unused=0;
            }
            take(")");
        } else {
            take("\", "); number(unused); take(", \""); label(); take("\")");
        }
        // Same initial terrain grid as sdk/terrain.py. This read boundary is
        // independent of the smaller execution range for marker requests.
        constexpr unsigned extent=32*16*10;
        check(row.empty() && t.x>=0 && t.x<extent && t.z>=0 && t.z<extent);
        if (isle) {
            diag.maximum("isle_buildings",level.isle_buildings.size()+1,256,"Island building budget exceeded.");
            level.isle_buildings.push_back({t.x,t.z,rotation,scale});
            continue;
        }
        if (feature) {
            diag.maximum("features",level.features.size()+1,2048,"Initial feature budget exceeded.");
            level.features.push_back({t.x,t.z,animated,animated && unused==1000,std::string(feature_name),0,
                                      unused==0,rotation,scale});
            continue;
        }
        if (center) {
            diag.maximum("town_centers",level.centers.size()+1,256,"Town center budget exceeded.");
            level.centers.push_back({t.id,t.x,t.z,rotation,scale});
            continue;
        }
        if (abode) {
            diag.maximum("abodes",level.abodes.size()+1,2048,"Abode index budget exceeded.");
            level.abodes.push_back({t.id,t.x,t.z,rotation,scale,std::string(feature_name)});
            continue;
        }
        diag.check(ids.insert(t.id).second,"town_id",t.id,"unique","Duplicate town identifier.");
        diag.maximum("towns",level.towns.size()+1,256,"Initial index budget exceeded.");
        level.towns.push_back(t);
    }
    diag.expect("terrain_records",declarations,1,"One profile-specific terrain declaration required.");
    diag.check(!level.towns.empty(),"towns",level.towns.size(),"positive","No supported initial towns.");
    for (const auto& entry:level.initial_belief)
        diag.check(ids.contains(entry.first.first),"belief_town",entry.first.first,"known","Unknown town.");
    for (const auto& building:level.abodes)
        diag.check(ids.contains(building.town),"abode_town",building.town,"declared","Unknown town.");
    for (const auto& center:level.centers)
        diag.check(ids.contains(center.town),"center_town",center.town,"declared","Unknown town.");
    return level;
}
} // namespace chl::entry
