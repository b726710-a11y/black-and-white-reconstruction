#include "chl.hpp"
#include "markers.hpp"
#include "interchange.hpp"
#include "entry.hpp"
#include "companion.hpp"
#include "script_state.hpp"
#include <charconv>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <memory>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <shellapi.h>
#ifdef _MSC_VER
#pragma comment(lib, "Shell32.lib")
#endif
#endif

namespace {
// Narrow argv has already lost characters outside the active Windows code page.
std::filesystem::path input_path(char** argv, int index=3, int expected=4) {
#ifdef _WIN32
    (void)argv;
    int count = 0;
    std::unique_ptr<LPWSTR, decltype(&LocalFree)> args(
        CommandLineToArgvW(GetCommandLineW(), &count), LocalFree);
    chl::require(args && count == expected && index<count, "Expected one input path.");
    return std::filesystem::path(args.get()[index]);
#else
    (void)expected;
    return std::filesystem::path(argv[index]);
#endif
}
}

int main(int argc, char** argv) {
    if (argc < 3 || argc > 14) {
        std::cerr << "chl-engine audit|decompile|run bw120|ci < script.chl\n"
                  << "chl-engine lift bw120|ci < script.chl\n"
                  << "chl-engine assemble bw120|ci < script.chlir\n"
                  << "chl-engine begin bw120|ci auto|ENTRY_ID < script.chl\n"
                  << "chl-engine classify|dependencies bw120|ci [entries.tsv] < script.chl\n"
                  << "chl-engine lookup bw120|ci NAME < script.chl\n"
                  << "chl-engine probe-entry bw120|ci auto|ID < script.chl\n"
                  << "chl-engine probe-task bw120|ci TASK_ID Script_N.sav < script.chl\n"
                  << "chl-engine probe-wake bw120|ci TASK_ID Script_N.sav < script.chl\n"
                  << "chl-engine probe-level bw120|ci auto|ID level.txt [--session=0000[,dialogue[,waits]]] < script.chl\n"
                  << "chl-engine probe-scene bw120|ci auto|ID level.txt camera.edt terrain.lnd [ci-types.tsv | --ci-foundation ci.foundation | --identify ci-world.sav | --import-flowers ci-world.sav | --import-highlights ci-world.sav | [--seed-ci initial.sav] [--draw-state clock.tsv | --ci-opening counts.tsv]] --session=0000,dialogue[,empty-player[,no-import[,waits]]][,trace[,markers]] < script.chl\n"
                  << "chl-engine resume-residents bw120 level.txt camera.edt terrain.lnd world.sav script.sav < worker.chl\n"
                  << "chl-engine inspect-residents bw120|ci level.txt world.sav\n"
                  << "chl-engine inspect-relocated ci level.txt world.sav\n"
                  << "chl-engine inspect-animations ci level.txt world.sav\n"
                  << "chl-engine probe-scene ci auto|ID level.txt camera.edt terrain.lnd --ci-transition clock.tsv --session=0000,dialogue,trace < script.chl\n"
                  << "chl-engine probe-scene ci ID level.txt camera.edt terrain.lnd --seed-ci initial.sav (--ci-opening counts.tsv | --draw-state state.tsv) --ci-transition clock.tsv --session=0000,dialogue,empty-player,no-import,waits,trace < script.chl\n"
                  << "chl-engine inspect-day bw120|ci level.txt world.sav\n"
                  << "chl-engine inspect-feature-cells ci level.txt world.sav [--layout=117]\n"
                  << "chl-engine inspect-steering ci level.txt world.sav\n"
                  << "chl-engine project-focus ci level.txt initial-control.sav x_bits z_bits\n"
                  << "chl-engine inspect-highlights bw120 level.txt world.sav\n"
                  << "chl-engine inspect-flowers ci level.txt terrain.lnd world.sav\n"
                  << "chl-engine inspect-assigned ci level.txt terrain.lnd world.sav\n"
                  << "chl-engine inspect-relative ci level.txt terrain.lnd world.sav [--relative-values|--relative-action [SavedCreature1]]\n"
                  << "chl-engine probe-scene bw120 auto|ID level.txt camera.edt terrain.lnd [world.sav | --camera-time samples.tsv pose.bin | --clicks input.tsv] --session=0000,dialogue[,waits][,trace] < script.chl\n"
                  << "chl-engine resume-draws ci level.txt world.sav script.sav gaps.tsv < script.chl\n"
                  << "chl-engine probe-zone bw120 auto|ID level.txt camera.edt terrain.lnd file.exc [up to 3 more .exc] [--clicks input.tsv] --session=0000,dialogue[,waits][,trace] < script.chl\n"
                  << "chl-engine inspect-scene bw120|ci level.txt world.sav\n"
                  << "chl-engine inspect-static ci level.txt world.sav\n"
                  << "chl-engine inspect-animated|inspect-abodes ci level.txt world.sav\n"
                  << "chl-engine inspect-features ci level.txt types.tsv|--identify world.sav\n"
                  << "chl-engine inspect-placements ci level.txt terrain.lnd world.sav [--layout=105|--layout=105-switch|--layout=105-settings|--layout=105-property8|--layout=105-motion|--layout=105-shared|--layout=254] < cells.tsv\n"
                  << "chl-engine inspect-companion ci [--learning|--placed|--placed-settings|--relative-values|--transfer-value] < SavedCreature0\n"
                  << "chl-engine probe-camera bw120|ci auto|ID pose.bin < script.chl\n"
                  << "chl-engine probe-world bw120|ci auto|ID level.txt world.sav [Script_N.sav] < script.chl\n"
                  << "chl-engine inspect-save bw120|ci Script_N.sav < script.chl\n"
                  << "chl-engine rebuild-save bw120|ci Script_N.sav < script.chl > new.sav\n"
                  << "chl-engine marker-x bw120|ci points.tsv < queries.chl\n"
                  << "chl-engine pause bw120|ci STEPS < script.chl > state.chs\n"
                  << "chl-engine resume bw120|ci state.chs < script.chl\n";
        return 2;
    }
    try {
        const std::string action = argv[1], profile = argv[2];
        chl::require(profile == "bw120" || profile == "ci", "Profil necunoscut.");
        chl::require(argc >= 5 ? (action=="probe-level" && argc<=6) ||
                     (action=="probe-world" && argc>=6 && argc<=7) ||
                     (action=="resume-draws" && argc==7 && profile=="ci") ||
                     (action=="resume-residents" && argc==8 && profile=="bw120") ||
                     (action=="inspect-residents" && argc==5) ||
                     (action=="inspect-relocated" && profile=="ci" && argc==5) ||
                     (action=="inspect-animations" && profile=="ci" && argc==5) ||
                     (action=="inspect-day" && argc==5) ||
                     (action=="inspect-feature-cells" && profile=="ci" &&
                       (argc==5 || (argc==6 && std::string_view(argv[5])=="--layout=117"))) ||
                     (action=="inspect-steering" && profile=="ci" && argc==5) ||
                     (action=="project-focus" && profile=="ci" && argc==7) ||
                     (action=="inspect-highlights" && argc==5 && profile=="bw120") ||
                     (action=="probe-scene" && (argc==8 || argc==9 ||
                       (argc==10 && profile=="bw120" && std::string_view(argv[7])=="--clicks") ||
                       (argc==11 && profile=="bw120" && std::string_view(argv[7])=="--camera-time") ||
                       ((argc==12 || (argc==14 && std::string_view(argv[11])=="--ci-transition")) &&
                        profile=="ci" && std::string_view(argv[7])=="--seed-ci" &&
                        (std::string_view(argv[9])=="--draw-state" || std::string_view(argv[9])=="--ci-opening")) ||
                       (argc==10 && profile=="ci" && (std::string_view(argv[7])=="--identify" ||
                                                     std::string_view(argv[7])=="--ci-transition" ||
                                                     std::string_view(argv[7])=="--draw-state" ||
                                                     std::string_view(argv[7])=="--ci-opening" ||
                                                     std::string_view(argv[7])=="--ci-foundation" ||
                                                     std::string_view(argv[7])=="--seed-ci" ||
                                                     std::string_view(argv[7])=="--import-highlights" ||
                                                     std::string_view(argv[7])=="--import-flowers")))) ||
                     ((action=="inspect-flowers" || action=="inspect-assigned") && argc==6) ||
                     (action=="inspect-relative" && profile=="ci" && (argc==6 ||
                       ((argc==7 || argc==8) && (std::string_view(argv[6])=="--relative-values" ||
                                                 std::string_view(argv[6])=="--relative-action")))) ||
                     (action=="inspect-features" && argc==6) ||
                     (action=="inspect-placements" && (argc==6 ||
                       (argc==7 && (std::string_view(argv[6])=="--layout=105" ||
                                   std::string_view(argv[6])=="--layout=254" ||
                                   std::string_view(argv[6])=="--layout=105-switch" ||
                                   std::string_view(argv[6])=="--layout=105-motion" ||
                                   std::string_view(argv[6])=="--layout=105-shared" ||
                                   std::string_view(argv[6])=="--layout=105-property8" ||
                                   std::string_view(argv[6])=="--layout=105-settings")))) ||
                     (action=="probe-zone" && argc>=9 && profile=="bw120") ||
                     ((action=="inspect-scene" || action=="inspect-static" ||
                       action=="inspect-animated" || action=="inspect-abodes") && argc==5) ||
                     (argc==5 && (action=="probe-task" || action=="probe-wake" || action=="probe-camera"))
                     : action == "classify" || action == "dependencies" ||
                     (argc==4 && action=="inspect-companion" &&
                       (std::string_view(argv[3])=="--learning" || std::string_view(argv[3])=="--placed" ||
                        std::string_view(argv[3])=="--placed-settings" ||
                        std::string_view(argv[3])=="--transfer-value" ||
                        std::string_view(argv[3])=="--relative-values")) ||
                     (argc == 3 ? (action == "inspect-companion" || action == "audit" || action == "decompile" || action == "run" ||
                                   action == "lift" || action == "assemble")
                                                        : (action == "pause" || action == "resume" || action == "lookup" || action == "inspect-save" || action == "rebuild-save" || action == "marker-x" || action == "begin" || action == "probe-entry")),
                     "Acțiune sau număr de argumente invalid.");
#ifdef _WIN32
        chl::require(_setmode(_fileno(stdin), _O_BINARY) != -1, "Eroare stdin.");
        chl::require(_setmode(_fileno(stdout), _O_BINARY) != -1, "Eroare stdout.");
#endif
        const chl::Word version = profile == "bw120" ? 7 : 8;
        if (action=="inspect-residents" || action=="inspect-relocated" || action=="inspect-day" ||
            action=="inspect-highlights" || action=="inspect-feature-cells" ||
            action=="inspect-steering" || action=="inspect-animations" || action=="project-focus") {
            std::ifstream input(input_path(argv,3,argc),std::ios::binary);
            std::ifstream world(input_path(argv,4,argc),std::ios::binary);
            const auto level=chl::entry::read_level(input,version,true);
            const auto image=chl::entry::checked_world(world,version,level);
            if (action=="inspect-day") {
                const auto day=chl::entry::read_day(image.body(),version);
                chl::require(day.internal && day.running,"Missing day settings for this profile.");
                std::cout << "{\"profile\":\"" << profile << "\",\"executed\":false,\"world_loaded\":false,"
                          << "\"day_internal\":" << std::bit_cast<chl::Word>(*day.internal)
                          << ",\"day_running\":" << *day.running << ",\"day_reading\":" << day.reading() << "}\n";
                return std::cout.flush()?0:2;
            }
            if (action=="inspect-feature-cells") {
                const bool spawned=argc==6;
                const auto cells=chl::entry::read_feature_cells(image,spawned);
                std::cout << "{\"profile\":\"ci\",\"executed\":false,\"world_loaded\":false,\"feature_cells\":[";
                bool comma=false;
                for (const auto& [id,cell]:cells) {
                    std::cout << (comma?",[":"[") << id << ',' << cell.x << ',' << cell.z << ']';
                    comma=true;
                }
                if (spawned) {
                    std::cout << "],\"reference_bits\":[";
                    comma=false;
                    for (const auto& [id,cell]:cells) {
                        std::cout << (comma?",[":"[") << id << ',' << cell.reference_bits << ']';
                        comma=true;
                    }
                }
                std::cout << (spawned?"],\"spawn_settings\":[":"],\"feature_angles\":[");
                comma=false;
                for (const auto& [id,cell]:cells) {
                    std::cout << (comma?",[":"[") << id << ',' << (spawned?cell.setting:cell.angle) << ']';
                    comma=true;
                }
                std::cout << "]}\n";
                return std::cout.flush()?0:2;
            }
            if (action=="inspect-highlights") {
                const auto rows=chl::entry::read_highlight_records(image.body(),version);
                std::cout << "{\"profile\":\"bw120\",\"executed\":false,\"world_loaded\":false,\"markers\":[";
                bool comma=false;
                for (const auto& r:rows) {
                    std::cout << (comma?",[":"[") << r.saved_id << ',' << r.info_id << ',' << r.x << ',' << r.z
                              << ',' << r.script_id << ',' << r.category << ',' << r.scripted << ','
                              << r.height_offset << ',' << r.script_reference << ']';
                    comma=true;
                }
                std::cout << "]}\n";
                return std::cout.flush()?0:2;
            }
            if (version==8) {
                const bool project=action=="project-focus";
                const bool steering=action=="inspect-steering" || project;
                const bool relocated=action=="inspect-relocated";
                using View=chl::entry::IslandView;
                const bool animations=action=="inspect-animations";
                const auto view=animations?View::animations:steering?View::steering:
                                relocated?View::relocation:View::movement;
                const auto rows=chl::entry::read_island_residents(image,view);
                if (animations) {
                    std::cout << "{\"profile\":\"ci\",\"executed\":false,\"world_loaded\":false,\"animation_residents\":[";
                    bool comma=false;
                    for (const auto& r:rows) {
                        std::cout << (comma?",[":"[") << r.id << ',' << r.subtype << ',' << r.clip << ','
                                  << r.loop << ',' << r.elapsed << ',' << r.previous_x << ',' << r.previous_z
                                  << ',' << r.x << ',' << r.z << ']';
                        comma=true;
                    }
                    std::cout << "]}\n";
                    return std::cout.flush()?0:2;
                }
                if (project) {
                    auto bits=[](std::string_view input) {
                        chl::Word word=0;
                        const auto end=input.data()+input.size();
                        const auto parsed=std::from_chars(input.data(),end,word);
                        chl::require(parsed.ec==std::errc{} && parsed.ptr==end,"Expected an unsigned coordinate word.");
                        return word;
                    };
                    const auto x=bits(argv[5]),z=bits(argv[6]);
                    std::map<chl::Word,chl::Word> projected;
                    for (const auto& r:rows) {
                        const auto yaw=r.projected_heading(x,z);
                        const auto base=chl::entry::initial_direction(std::int64_t(r.target_x)-r.origin_x,
                                                                     std::int64_t(r.target_z)-r.origin_z);
                        chl::require(base==r.heading,"Inconsistent initial heading in CI control.");
                        projected.emplace(r.id,yaw);
                    }
                    std::cout << "{\"profile\":\"ci\",\"executed\":false,\"world_loaded\":false,"
                                 "\"requires_control\":true,\"projected_headings\":[";
                    bool comma=false;
                    for (auto [id,yaw]:projected) {
                        std::cout << (comma?",[":"[") << id << ',' << yaw << ']';
                        comma=true;
                    }
                    std::cout << "]}\n";
                    return std::cout.flush()?0:2;
                }
                std::cout << "{\"profile\":\"ci\",\"executed\":false,\"world_loaded\":false,\"moving_residents\":[";
                bool comma=false;
                for (const auto& r:rows) {
                    std::cout << (comma?",[":"[") << r.id << ',' << r.subtype << ',' << r.origin_x << ','
                              << r.origin_z << ',' << r.previous_x << ',' << r.previous_z << ',' << r.x << ','
                              << r.z << ',' << r.dx << ',' << r.dz << ',' << r.elapsed << ']';
                    comma=true;
                }
                std::cout << "],\"resident_headings\":[";
                comma=false;
                for (const auto& r:rows) {
                    std::cout << (comma?",[":"[") << r.id << ',' << r.heading << ']';
                    comma=true;
                }
                if (relocated) {
                    std::cout << "],\"resident_offsets\":[";
                    comma=false;
                    for (const auto& r:rows) {
                        std::cout << (comma?",[":"[") << r.id << ',' << r.lift << ']';
                        comma=true;
                    }
                }
                if (steering || relocated) {
                    std::cout << "],\"resident_destinations\":[";
                    comma=false;
                    for (const auto& r:rows) {
                        std::cout << (comma?",[":"[") << r.id << ',' << r.target_x << ',' << r.target_z << ','
                                  << (r.elapsed ? (r.matches_step()?"true":"false") : "null") << ']';
                        comma=true;
                    }
                }
                std::cout << "]}\n";
                return std::cout.flush()?0:2;
            }
            const auto rows=chl::entry::read_residents(image);
            std::cout << "{\"profile\":\"bw120\",\"executed\":false,\"world_loaded\":false,\"resident_records\":[";
            bool comma=false;
            for (const auto& r:rows) {
                std::cout << (comma?",[":"[") << r.id << ',' << r.subtype << ',' << r.x << ',' << r.z
                          << ',' << r.scale << ',' << r.birth << ',' << r.elapsed << ']';
                comma=true;
            }
            std::cout << "],\"resident_actions\":[";
            comma=false;
            for (const auto& r:rows) {
                std::cout << (comma?",[":"[") << r.id << ',' << r.action << ']';
                comma=true;
            }
            std::cout << "]}\n";
            return std::cout.flush()?0:2;
        }
        if (action=="resume-residents") {
            std::ifstream level(input_path(argv,3,argc),std::ios::binary);
            std::ifstream editor(input_path(argv,4,argc),std::ios::binary);
            std::ifstream terrain(input_path(argv,5,argc),std::ios::binary);
            std::ifstream world(input_path(argv,6,argc),std::ios::binary);
            std::ifstream saved(input_path(argv,7,argc),std::ios::binary);
            chl::File program{};
            const auto state=chl::load_script_state(std::cin,saved,version,&program);
            chl::entry::ObjectTable objects;
            objects.bind_level(level,version,true);
            objects.bind_scene(editor,terrain,version);
            std::ostringstream setup;
            chl::require(chl::entry::begin(program,"auto",setup,std::cerr,&objects,nullptr,false,&state)==0,
                         "Cannot verify the original resident assignments.");
            objects.resume_residents(world,state.ticks);
            return chl::entry::begin(program,"1",std::cout,std::cerr,&objects,&state);
        }
        if (action=="resume-draws") {
            std::ifstream level(input_path(argv,3,argc),std::ios::binary);
            std::ifstream world(input_path(argv,4,argc),std::ios::binary);
            std::ifstream saved(input_path(argv,5,argc),std::ios::binary);
            std::ifstream gaps(input_path(argv,6,argc),std::ios::binary);
            chl::entry::ObjectTable objects;
            objects.bind_level(level,version,true);
            objects.resume_draws(world,gaps);
            chl::File program{};
            const auto state=chl::load_script_state(std::cin,saved,version,&program);
            return chl::entry::begin(program,"1",std::cout,std::cerr,&objects,&state);
        }
        if (action=="inspect-flowers" || action=="inspect-assigned" || action=="inspect-relative") {
            const bool assigned=action!="inspect-flowers";
            chl::detail::Diagnostic{version,"world"}.expect(assigned?"assigned_version":"flower_version",version,8,
                                                         "Expansion profile required.");
            std::ifstream input(input_path(argv,3,argc),std::ios::binary);
            std::ifstream terrain(input_path(argv,4,argc),std::ios::binary);
            std::ifstream world(input_path(argv,5,argc),std::ios::binary);
            const auto level=chl::entry::read_level(input,version,true);
            const chl::entry::Ground ground(terrain,version);
            if (assigned) {
                chl::entry::AssignedLocation second{};
                chl::entry::RelativeValues values;
                chl::entry::RelativeAction issued;
                const bool inspect_action=argc>=7 && std::string_view(argv[6])=="--relative-action";
                const auto row=chl::entry::read_assigned_location(world,version,level,
                                                                 action=="inspect-relative"?&second:nullptr,
                                                                 argc>=7?&values:nullptr,
                                                                 inspect_action?&issued:nullptr);
                if (argc==8) {
                    std::ifstream sidecar(input_path(argv,7,argc),std::ios::binary);
                    const auto other=chl::entry::read_companion(sidecar,version,true,true,true,true);
                    chl::detail::Diagnostic{version,"world"}.check(other.relative_values==values,
                        "relative_mismatch",second.saved_id,"same_fields","The three companion values differ.");
                }
                const auto pos=ground.ci_assigned_position(row.x,row.z);
                std::cout << "{\"profile\":\"ci\",\"executed\":false,\"world_loaded\":false,\"record_tag\":105"
                          << ",\"saved_id\":" << row.saved_id << ",\"assigned_cell\":[" << row.x << ',' << row.z
                          << "],\"assigned_position\":[" << pos[0] << ',' << pos[1] << ',' << pos[2] << ']';
                if (action=="inspect-relative") {
                    const auto other=ground.ci_assigned_position(second.x,second.z);
                    std::cout << ",\"relative_id\":" << second.saved_id << ",\"relative_slot\":1"
                              << ",\"relative_leash_enabled\":" << second.leash_enabled
                              << ",\"relative_cell\":[" << second.x << ',' << second.z
                              << "],\"relative_position\":[" << other[0] << ',' << other[1] << ',' << other[2] << ']';
                    if (argc>=7) {
                        std::cout << ",\"assigned_state_byte\":" << row.state_byte;
                        std::cout << ",\"relative_spell_immunity\":" << second.spell_immunity;
                        values.write(std::cout);
                        if (inspect_action) issued.write(std::cout);
                        if (argc==8) std::cout << ",\"companion_values_match\":true";
                    }
                }
                std::cout << "}\n";
                return 0;
            }
            chl::entry::Flowers flowers;
            flowers.import(world,level);
            std::cout << "{\"profile\":\"ci\",\"executed\":false,\"world_loaded\":false,\"record_tag\":266";
            flowers.describe(std::cout,ground);
            std::cout << "}\n";
            return 0;
        }
        if (action=="inspect-placements") {
            chl::detail::Diagnostic{version,"world"}.expect("placement_version",version,8,"Expansion profile required.");
            const bool scaled=argc==7 && std::string_view(argv[6])=="--layout=254";
            const bool motion=argc==7 && std::string_view(argv[6])=="--layout=105-motion";
            const bool placement105=argc==7 && !scaled;
            const auto keys=chl::entry::read_cell_keys(std::cin,motion ? 1 : scaled ? 14 : placement105 ? 5 : 11);
            std::ifstream input(input_path(argv,3,argc),std::ios::binary);
            std::ifstream terrain(input_path(argv,4,argc),std::ios::binary);
            std::ifstream world(input_path(argv,5,argc),std::ios::binary);
            const auto level=chl::entry::read_level(input,version,true);
            const chl::entry::Ground ground(terrain,version);
            if (motion) {
                const auto data=chl::entry::checked_world(world,version,level);
                const auto& initial=keys.at(0);
                const auto [id,x,z]=chl::entry::transfer_cells(data.body(),initial);
                std::cout << "{\"profile\":\"ci\",\"executed\":false,\"world_loaded\":false,"
                             "\"record_tag\":105,\"saved_id\":" << id << ",\"initial_cell\":["
                          << initial[0] << ',' << initial[1] << "],\"paired_cell\":["
                          << x << ',' << z << "]}\n";
                return std::cout.flush() ? 0 : 2;
            }
            if (scaled) {
                const auto data=chl::entry::checked_world(world,version,level);
                const auto rows=chl::entry::scaled_placements(data.body(),keys);
                std::cout << "{\"profile\":\"ci\",\"executed\":false,\"world_loaded\":false,"
                             "\"record_tag\":254,\"scaled_rows\":[";
                bool comma=false;
                for (auto [id,x,z,flags]:rows) {
                    if (comma) std::cout << ',';
                    std::cout << '[' << id << ',' << x << ',' << z << ',' << flags << ']';
                    comma=true;
                }
                std::cout << "]}\n";
                return std::cout.flush() ? 0 : 2;
            }
            chl::entry::Placement105 identities;
            identities.read_shared=placement105 && std::string_view(argv[6])=="--layout=105-shared";
            identities.read_property8=placement105 && std::string_view(argv[6])=="--layout=105-property8";
            identities.read_settings=identities.read_property8 ||
                                     (placement105 && std::string_view(argv[6])=="--layout=105-settings");
            identities.read_switches=identities.read_shared || identities.read_settings ||
                                     (placement105 && std::string_view(argv[6])=="--layout=105-switch");
            chl::entry::read_desires(world,version,level,nullptr,false,nullptr,chl::entry::SavedGroup::mobile,
                                     &keys,placement105?&identities:nullptr);
            auto horizontal=[](chl::Word v){return std::bit_cast<chl::Word>(static_cast<float>(v)*(10.f/65536.f));};
            std::cout << "{\"profile\":\"ci\",\"executed\":false,\"world_loaded\":false,";
            if (placement105) {
                std::cout << "\"record_tag\":105,\"saved_ids\":[";
                for (std::size_t i=0;i<identities.ids.size();++i)
                    std::cout << (i?",":"") << identities.ids[i];
                std::cout << "],\"record_indices\":[";
                for (std::size_t i=0;i<identities.indices.size();++i)
                    std::cout << (i?",":"") << identities.indices[i];
                std::cout << "],";
                if (identities.read_switches) {
                    if (identities.read_shared) {
                        std::cout << "\"record_variants\":[";
                        for (std::size_t i=0;i<identities.variants.size();++i)
                            std::cout << (i?",":"") << identities.variants[i];
                        std::cout << "],";
                    }
                    if (!identities.alignment.empty())
                        std::cout << "\"property19_bits\":[" << identities.alignment.at(0)
                                  << ',' << identities.alignment.at(1) << "],";
                    if (identities.read_property8 || !identities.alignment.empty()) {
                        std::cout << "\"property8_bits\":[";
                        for (std::size_t i=0;i<identities.property8.size();++i)
                            std::cout << (i?",":"") << identities.property8[i];
                        std::cout << "],";
                    }
                    if (identities.read_settings) {
                        std::cout << "\"leash_enabled\":[";
                        for (std::size_t i=0;i<identities.leash_enabled.size();++i)
                            std::cout << (i?",":"") << identities.leash_enabled[i];
                        std::cout << "],";
                    }
                    std::cout << "\"switches\":[";
                    for (std::size_t i=0;i<identities.switches.size();++i)
                        std::cout << (i?",":"") << identities.switches[i];
                    std::cout << "],\"subtypes\":[";
                    for (std::size_t i=0;i<identities.subtypes.size();++i)
                        std::cout << (i?",":"") << identities.subtypes[i];
                    std::cout << "],";
                }
            }
            std::cout << "\"placement_positions\":[";
            bool comma=false;
            for (const auto& [x,z]:keys) {
                const auto y=placement105 ? ground.height(x,z) : ground.ci_filtered_height(x,z);
                std::cout << (comma?",":"") << '[' << horizontal(x) << ','
                          << std::bit_cast<chl::Word>(y) << ',' << horizontal(z) << ']';
                comma=true;
            }
            std::cout << "]}\n";
            return std::cout.flush() ? 0 : 2;
        }
        if (action=="inspect-companion") {
            const bool relative=argc==4 && std::string_view(argv[3])=="--relative-values";
            const bool transfer=argc==4 && std::string_view(argv[3])=="--transfer-value";
            const bool settings=relative || transfer || (argc==4 && std::string_view(argv[3])=="--placed-settings");
            const bool placed=settings || (argc==4 && std::string_view(argv[3])=="--placed");
            const auto result=chl::entry::read_companion(std::cin,version,argc==4,placed,settings,relative,transfer);
            result.write(std::cout,argc==4);
            return std::cout.flush() ? 0 : 2;
        }
        if (action == "lift" || action == "assemble") {
            std::cin.tie(nullptr);
            if (action == "lift") chl::ir::lift(std::cin,std::cout,version);
            else std::cout << chl::ir::Assembler(std::cin,version).run();
            return std::cout.flush() ? 0 : 2;
        }
        if (action=="inspect-static" || action=="inspect-animated" || action=="inspect-abodes" ||
            action=="inspect-features") {
            chl::detail::Diagnostic{version,"world"}.expect("static_version",version,8,
                "Only the measured expansion records can be inspected.");
            std::ifstream input(input_path(argv,3,argc),std::ios::binary);
            std::ifstream world(input_path(argv,argc-1,argc),std::ios::binary);
            auto level=chl::entry::read_level(input,version,true);
            const bool discover=action=="inspect-features" && std::string_view(argv[4])=="--identify";
            if (action=="inspect-features" && !discover) {
                std::ifstream types(input_path(argv,4,argc),std::ios::binary);
                chl::entry::bind_feature_types(level,types);
            }
            std::vector<chl::entry::StaticState> rows;
            using Group=chl::entry::SavedGroup;
            const auto group=action=="inspect-animated"?Group::animated:
                             action=="inspect-abodes"?Group::abode:
                             discover?Group::identify:action=="inspect-features"?Group::feature:Group::mobile;
            chl::entry::read_desires(world,version,level,nullptr,false,&rows,group);
            std::cout << "{\"profile\":\"ci\",\"executed\":false,\"world_loaded\":false,"
                      << (group==Group::mobile?"\"static_records\":[":group==Group::animated?
                          "\"animated_records\":[":action=="inspect-features"?
                          "\"feature_records\":[":"\"abode_records\":[");
            bool comma=false;
            for (const auto& row:rows) {
                std::cout << (comma?",":"") << '[' << row.type << ',' << row.row << ',' << row.flags;
                if (action=="inspect-features" && row.type!=90) std::cout << ',' << row.secondary;
                std::cout << ']';
                comma=true;
            }
            std::cout << "]}\n";
            return std::cout.flush() ? 0 : 2;
        }
        if (action=="inspect-scene") {
            std::ifstream input(input_path(argv,3,argc),std::ios::binary);
            std::ifstream world(input_path(argv,4,argc),std::ios::binary);
            const auto level=chl::entry::read_level(input,version,true);
            chl::entry::SceneFields fields;
            chl::entry::read_desires(world,version,level,&fields,false);
            if (version==8) {
                std::cout << "{\"profile\":\"ci\",\"executed\":false,\"world_loaded\":false,"
                             "\"help_enabled\":";
                if (fields.help) std::cout << *fields.help;
                else std::cout << "null";
                std::cout << "}\n";
                return std::cout.flush() ? 0 : 2;
            }
            std::cout << "{\"profile\":\"bw120\",\"executed\":false,\"world_loaded\":false,"
                         "\"mobile_checked\":false,\"zone_words\":[";
            for (std::size_t i=0;i<fields.zone.size();++i)
                std::cout << (i?",":"") << fields.zone[i];
            std::cout << "],\"empty_flocks\":[";
            for (std::size_t i=0;i<fields.flocks.size();++i) {
                std::cout << (i?",[":"[");
                for (std::size_t j=0;j<fields.flocks[i].size();++j)
                    std::cout << (j?",":"") << fields.flocks[i][j];
                std::cout << ']';
            }
            std::cout << ']';
            if (fields.bookmarks) std::cout << ",\"bookmark_visible\":" << *fields.bookmarks;
            if (fields.day.internal)
                std::cout << ",\"day_internal\":" << std::bit_cast<chl::Word>(*fields.day.internal)
                          << ",\"day_running\":" << *fields.day.running
                          << ",\"day_reading\":" << fields.day.reading();
            std::cout << "}\n";
            return std::cout.flush() ? 0 : 2;
        }
        if (action == "inspect-save" || action == "rebuild-save") {
            std::ifstream saved(input_path(argv), std::ios::binary);
            chl::detail::Diagnostic{version, "read"}.check(saved.good(), "save_file",
                "unavailable", "readable", "Cannot read the requested script snapshot.");
            if (action=="inspect-save") std::cout << chl::inspect_save(std::cin,saved,version);
            else std::cout << chl::load_script_state(std::cin,saved,version).bytes();
            return std::cout.flush() ? 0 : 2;
        }
        if (action=="probe-world" || action=="probe-camera") {
            chl::entry::ObjectTable objects;
            std::ifstream input(input_path(argv,4,argc),std::ios::binary);
            if (action=="probe-camera") {
                objects.configure("0000,dialogue");
                objects.bind_camera(input);
            } else {
                objects.bind_level(input,version);
                std::ifstream world(input_path(argv,5,argc),std::ios::binary);
                objects.bind_world(world,version);
                if (argc==7) {
                    std::ifstream saved(input_path(argv,6,argc),std::ios::binary);
                    chl::require(saved.good(),"Missing script state.");
                    chl::File program{};
                    const auto state=chl::load_script_state(std::cin,saved,version,&program);
                    return chl::entry::begin(program,argv[3],std::cout,std::cerr,&objects,&state,true);
                }
            }
            return chl::entry::begin(chl::read(std::cin,version),argv[3],std::cout,std::cerr,&objects);
        }
        if (action=="probe-task" || action=="probe-wake") {
            std::ifstream saved(input_path(argv,4,argc),std::ios::binary);
            chl::detail::Diagnostic{version,"read"}.check(saved.good(),"save_file",
                "unavailable","readable","Cannot read the requested script snapshot.");
            chl::File program{};
            const auto state=chl::load_script_state(std::cin,saved,version,&program);
            return chl::entry::begin(program,argv[3],std::cout,std::cerr,nullptr,&state,action=="probe-wake");
        }
        const bool with_zones=action=="probe-zone";
        const bool scene=action=="probe-scene" || with_zones;
        chl::Layout layout;
        const auto file = with_zones ? chl::read_full(std::cin,version,layout) : chl::read(std::cin, version);
        if (action == "begin") return chl::entry::begin(file, argv[3], std::cout, std::cerr);
        if (action == "probe-entry" || action=="probe-level" || scene) {
            chl::entry::ObjectTable objects;
            if (action!="probe-entry") {
                std::ifstream level(input_path(argv,4,argc),std::ios::binary);
                objects.bind_level(level,version,scene);
                if (scene) {
                    std::ifstream editor(input_path(argv,5,argc),std::ios::binary);
                    std::ifstream terrain(input_path(argv,6,argc),std::ios::binary);
                    objects.bind_scene(editor,terrain,version);
                    const bool clicks=version==7 && (with_zones ? argc>=10 : argc==10) &&
                                      std::string_view(argv[argc-3])=="--clicks";
                    if (clicks) {
                        std::ifstream input(input_path(argv,argc-2,argc),std::ios::binary);
                        objects.bind_clicks(input);
                    }
                    if (with_zones) {
                        objects.bind_data(std::move(layout.data));
                        const int stop=argc-(clicks?3:1);
                        chl::require(stop>=8 && stop<=11,"Expected one to four zone files.");
                        for (int i=7;i<stop;++i) {
                            const auto path=input_path(argv,i,argc);
                            std::ifstream zone(path,std::ios::binary);
                            objects.bind_zone(path.filename().string(),zone);
                        }
                    } else if (argc==11) {
                        std::ifstream clock(input_path(argv,8,argc),std::ios::binary);
                        std::ifstream pose(input_path(argv,9,argc),std::ios::binary);
                        objects.bind_camera_time(clock);
                        objects.bind_camera(pose);
                    } else if (!clicks && (argc==10 || argc==12 || argc==14)) {
                        std::ifstream world(input_path(argv,8,argc),std::ios::binary);
                        const std::string_view mode=argv[7];
                        if (mode=="--import-flowers") objects.import_flowers(world);
                        else if (mode=="--ci-transition") objects.bind_transition_time(world);
                        else if (mode=="--draw-state") objects.bind_draws(world);
                        else if (mode=="--ci-opening") objects.bind_opening(world);
                        else if (mode=="--ci-foundation") objects.bind_ci_foundation(world);
                        else if (mode=="--import-highlights") objects.import_highlights(world);
                        else objects.identify_types(world,mode=="--seed-ci");
                        if (argc==12 || argc==14) {
                            std::ifstream draws(input_path(argv,10,argc),std::ios::binary);
                            if (std::string_view(argv[9])=="--ci-opening") objects.bind_opening(draws);
                            else objects.bind_draws(draws);
                        }
                        if (argc==14) {
                            std::ifstream clock(input_path(argv,12,argc),std::ios::binary);
                            objects.bind_transition_time(clock);
                        }
                    } else if (argc==9 && version==8) {
                        std::ifstream types(input_path(argv,7,argc),std::ios::binary);
                        objects.bind_types(types);
                    } else if (argc==9) {
                        std::ifstream world(input_path(argv,7,argc),std::ios::binary);
                        objects.bind_world(world,version);
                    }
                }
                if (argc>=6) {
                    std::string_view flag(argv[argc-1]);
                    chl::require(flag.starts_with("--session="),"Expected an explicit session policy.");
                    const bool markers=flag.ends_with(",trace,markers");
                    if (markers) {
                        chl::require(version==8 && action=="probe-scene" && argc>=8,
                                     "Marker offsets require a CI scene with terrain.");
                        flag.remove_suffix(8);
                    }
                    if (flag.ends_with(",trace")) {
                        objects.enable_trace(markers);
                        flag.remove_suffix(6);
                    }
                    constexpr std::string_view empty="--session=0000,dialogue,empty-player";
                    constexpr std::string_view absent="--session=0000,dialogue,empty-player,no-import";
                    constexpr std::string_view waits="--session=0000,dialogue,empty-player,no-import,waits";
                    if (action=="probe-scene" && version==8 && (flag==empty || flag==absent || flag==waits)) {
                        objects.set_empty_player(flag!=empty);
                        flag=flag==waits ? "--session=0000,dialogue,waits" : "--session=0000,dialogue";
                    }
                    objects.configure(flag.substr(10));
                }
            }
            return chl::entry::begin(file,argv[3],std::cout,std::cerr,&objects);
        }
        if (action == "audit") std::cout << chl::audit(file);
        else if (action == "marker-x") {
            std::ifstream markers(input_path(argv), std::ios::binary);
            chl::detail::Diagnostic{version, "read"}.check(markers.good(), "marker_file",
                "unavailable", "readable", "Cannot read the marker snapshot.");
            std::cout << chl::markers::query(file, markers);
        }
        else if (action == "lookup") {
            std::string_view candidate(argv[3]);
            chl::require(!candidate.empty() && candidate.size() <= 255, "Invalid lookup name");
            std::cout << "{\"profile\":\"" << profile << "\",\"executed\":false,\"matching_ids\":[";
            bool comma = false;
            for (const auto& script : file.scripts) {
                if (script.name != candidate) continue;
                if (comma) std::cout << ',';
                std::cout << script.id;
                comma = true;
            }
            std::cout << "]}\n";
        }
        else if (action == "classify" || action == "dependencies") {
            std::ifstream entries;
            if (argc == 4) {
                entries.open(input_path(argv), std::ios::binary);
                chl::detail::Diagnostic{file.version, "read"}.check(entries.good(), "entries_file",
                       "unavailable", "readable", "Fișier de intrări indisponibil.");
            }
            auto report = action == "dependencies" ? chl::dependencies : chl::classify;
            std::cout << report(file, argc == 4 ? &entries : nullptr);
        }
        else if (action == "decompile") std::cout << chl::decompile(file);
        else if (action == "pause") {
            chl::Word steps = 0;
            std::string_view number(argv[3]);
            const auto end = number.data() + number.size();
            const auto result = std::from_chars(number.data(), end, steps);
            const chl::detail::Diagnostic diag{file.version, "verify"};
            diag.check(result.ec == std::errc{} && result.ptr == end, "pause_steps", "invalid",
                       "uint32", "Pauza necesită un număr de instrucțiuni.");
            diag.check(steps > 0 && steps < chl::detail::max_steps, "pause_steps", steps,
                       chl::detail::Range{1, chl::detail::max_steps-1}, "Pauză în afara bugetului.");
            std::cout << chl::run(file, steps);
        } else if (action == "resume") {
            std::ifstream saved(input_path(argv), std::ios::binary);
            chl::detail::Diagnostic{file.version, "read"}.check(saved.good(), "state_file",
                       "unavailable", "readable", "Fișier de stare indisponibil.");
            std::cout << chl::run(file, 0, &saved);
        } else std::cout << chl::run(file);
        return std::cout.flush() ? 0 : 2;
    } catch (const std::exception& e) {
        std::cerr << e.what() << '\n';
        return 2;
    }
}
