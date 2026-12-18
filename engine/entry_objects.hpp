#pragma once
#include "chl.hpp"
#include "action_lists.hpp"
#include "ground.hpp"
#include "ci_town_links.hpp"
#include "ci_foundation.hpp"
#include "ci_site_action.hpp"
#include "flowers.hpp"
#include "highlights.hpp"
#include "game_random.hpp"
#include "resident_records.hpp"
#include "resident_motion.hpp"
#include "screen_fade.hpp"
#include "camera_flight.hpp"
#include "camera_follow.hpp"
#include "intro_effect.hpp"
#include "whale_paths.hpp"
#include "ci_distance.hpp"
#include "widescreen.hpp"
#include "relative_values.hpp"
#include "placed_alignment.hpp"
#include "companion_strength.hpp"
#include "opening_companions.hpp"
#include <bit>
#include <cmath>
#include <limits>
#include <numbers>
#include <ostream>

namespace chl::entry {
enum class LocalQuery {
    none,animated,point,radius,indexed,placement,marker_array,relative_marker,marker_placement,companion,town_id,islander,
    ci_feature,highlight,companion_subtype,create_town,oriented_feature,pier,stadium,dojo
};

struct Value {
    Word type = 2, bits = 0;
    bool mobile_miss = false;
    bool highlight_miss = false;
    bool placed_miss = false;
    bool animation_status = false;
};

// One invocation, independent of host pointers or any Godot object.
// An optional index supplies initial declarations. Only the VM advances this
// table. A live client can read its components between updates.
class ObjectTable {
    enum class Kind {marker,timer,town,abode,feature,influence,resident,flock,mobile,opaque12,
                     near_abode,near_static,animated,point,placement,placement105,flower,highlight,placed,
                     attached_effect,islander,ci_feature,relative_creature,scaled,script_town,whale,pier,isle_building,script_abode,linked_abode,invitation};
    WhalePaths paths;
    struct Whale { Word handle,task,track,tick; bool moving=false; };
    std::vector<Whale> whales;
    struct Intro {
        enum Stage { first_whale, second_whale, boy_position, boy_loop, second_position,
                     second_focus, second_loop, boy_focus, first_position, first_focus,
                     first_loop, special };
        Word tick=0,task=0,clear_slot=0,clear_handle=0;
        bool bound=false,pending=false;
        Stage stage=first_whale;
    };
    Intro intro;
    IntroEffect effect;
    Word interface_tick=0;
    struct Influence { Word handle, target, radius; };
    std::vector<Influence> influences;
    std::vector<VectorBits> attached;
    std::vector<Word> detached;
    std::map<Word,Word> field_owners;
    std::map<Word,Word> field_references;
    std::vector<std::array<Word,6>> position_bindings;
    std::vector<std::array<Word,4>> field_origins;
    struct Record {
        Kind kind;
        Word x, requested_y, z;
        Word town_id=0, created_at=0, subtype=0, row=0, declaration=0;
        Word cell_x=0,cell_z=0,marker_offset=0;
        std::optional<bool> burning{};
    };
    std::vector<Record> records;
    std::vector<Word> x_words;
    std::vector<Word> positions;
    std::vector<std::array<Word,4>> island_origins;
    std::vector<std::array<Word,5>> island_moves;
    std::optional<Word> pending_lift;
    std::vector<VectorBits> feature_cells,feature_music;
    std::map<Word,Word> feature_angles;
    struct OrientedFeature {
        Word handle=0, owner=0, scale=0, height=0;
        bool measured=false, pending=false, indestructible=false, fireproof=false;
    } oriented;
    std::vector<std::array<Word,3>> spawn_cells;
    std::vector<std::array<Word,2>> spawn_settings;
    // SYS 214 returns a signed value stored in an unsigned CHL word.
    static constexpr Word spawn_subtype=std::bit_cast<Word>(std::int32_t{-1664});
    std::optional<Word> pending_rotation;
    std::map<Word,Word> island_heading;
    std::vector<std::array<Word,6>> island_focus;
    std::optional<Ground> ground;
    std::vector<VectorBits> focus;
    std::vector<Word> focus_words,focus_ids,subtypes,flocks;
    std::vector<std::array<Word,4>> flock_commands;
    std::map<Word,VectorBits> flock_settings;
    // A town reference can be reserved without inventing a villager's
    // current coordinates. Invitations are not selectable scene objects.
    struct Welcome {
        bool bound=false;
        Word tick=0,group=0,town=0,selected=0;
        VectorBits center{};
    };
    Welcome welcome;
    struct Property { Word bits,update; };
    std::map<std::pair<Word,Word>,Property> resident_values;
    std::vector<std::array<Word,8>> resident_bindings;
    std::vector<VectorBits> resident_writes,resident_reads;
    std::map<Word,ResidentMotion> motion;
    struct Redirect {
        Word id,task,tick;
        enum Stage { rate,position,action } stage=rate;
    };
    std::optional<Redirect> redirect;
    // The later shore relocation stops motion without erasing the saved
    // destination, action or rate. Do not invent an arrival at that goal.
    struct ShoreStop {
        Word id,task,tick,target=0;
        bool playing=false;
        float yaw=0;
    };
    std::optional<ShoreStop> shore;
    // The two walkers change positions in reverse order, then receive
    // destinations in the same order within the very same update.
    struct Landing {
        Word task,tick;
        std::array<Word,2> ids{};
        Word stage=0;
    };
    std::optional<Landing> landing;
    // Final pair of placements. The timer belongs to the task performing
    // both requests. Earlier walking actions remain in the exit records.
    struct Greeting {
        Word task,tick,stage=0;
    };
    std::optional<Greeting> greeting;
    struct ResidentFocus {
        Word tick,task,id,target;
        float yaw;
        Word game_angle;
        bool moving;
    };
    std::vector<ResidentFocus> resident_focus;
    std::vector<std::array<Word,5>> resident_animations;
    std::vector<std::array<Word,5>> resident_played;
    std::map<Word,std::size_t> stationary_animation;
    std::vector<std::array<Word,5>> motion_positions;
    std::vector<std::array<Word,4>> arrivals;
    std::vector<std::array<Word,4>> motion_rates;
    std::vector<std::array<Word,2>> dropped_reads;
    std::vector<Word> building_centers;
    std::vector<Word> mobile_handles;
    // Keep each created type-8 instance separate from the initial subtype
    // 52 declaration, whose multiple lookup handles alias a single object.
    struct Placed {
        Word id,subtype,x,z,offset,interaction;
    };
    std::vector<Placed> placed;
    std::vector<VectorBits> placed_commands;
    std::vector<std::array<Word,7>> placed_focus;
    std::map<Word,Word> placed_yaw;
    std::map<Word,Word> clicked_at;
    std::vector<std::array<Word,4>> click_queries;
    std::vector<std::array<Word,3>> click_clears;
    std::size_t last_cleared_query=0;
    // Several returned handles may refer to the same initial declaration.
    // Do not infer either setting before the first explicit command.
    std::array<std::optional<Word>,2> mobile_settings{};
    SceneFields restored;
    std::optional<Word> bookmark_visible;
    std::string scene_data;
    std::map<std::string,Zone> zones;
    Zone active_zone;
    Day day;
    std::vector<Word> day_reads,day_requests;
    std::vector<Word> zone_counts;
    std::vector<Word> bookmark_commands,bookmark_queries,bookmark_results;
    std::vector<VectorBits> mobile_commands;
    Word scene_update=0, scene_version=0;
    std::vector<Word> timer_reads;
    bool empty_player=false;
    bool no_import=false;
    std::optional<VectorBits> missing_import;
    Word requested_at=0, queried_at=0, fallback_handle=0, assigned_handle=0;
    std::optional<Word> assigned_read_at,assigned_refresh;
    // Successful SYS249 immediately preceding the CI follower query.
    // Keep this independent of optional host tracing.
    std::optional<std::array<Word,4>> observer_validation;
    std::optional<std::array<Word,2>> assigned_cell;
    bool assigned_moved=false;
    Word relative_handle=0,relative_name=0;
    std::optional<Word> relative_leash,relative_tattoo_one;
    RelativeValues relative_values;
    Word relative_reads=0,relative_writes=0,last_relative_read=0;
    std::optional<Word> relative_pair,relative_pending;
    std::optional<Word> source_age_at_wide;
    std::optional<Word> relative_immunity;
    RelativeAction relative_action;
    Word relative_action_at=0;
    std::optional<Word> relative_woke_at;
    Word immunity_changes=0;
    std::vector<Word> fallback_lookups;
    bool discarded_key20=false;
    std::optional<Word> written_key20;
    std::vector<Word> key20_reads;
    std::optional<Word> fallback_stage;
    ActionLists actions;
    std::array<Word,2> learning{1,1};
    std::vector<std::array<Word,2>> learning_changes,knowledge_reads;
    std::map<Word,Word> stage_settings;
    std::optional<Word> pending_stage_key;
    std::vector<std::array<Word,2>> stage_writes,stage_reads;
    bool plain_key_read=false,released=false;
    std::optional<Property> help;
    std::vector<Word> help_commands,help_reads;
    Word player_reads=0;
    std::vector<bool> player1;
    std::vector<std::optional<Word>> lookups;
    std::vector<Word> abode_towns;
    struct Binding { Word id=0, references=0; };
    std::map<Word,Binding> retained_abodes;
    std::map<Word,Word> town_references;
    // Keep script-created towns separate from declarations and their
    // unmeasured belief, desire and spatial lookup semantics.
    struct CreatedTown {Word handle,task,player,tribe;};
    std::vector<CreatedTown> created_towns;
    void describe_created_towns(std::ostream& out,bool history=false) const {
        if (created_towns.empty()) return;
        out << (history ? ",\"town_creations\":[" : ",\"created_towns\":[");
        bool comma=false;
        for (const auto& t:created_towns) {
            if (!history && !town_references.contains(t.handle)) continue;
            const auto& r=records.at(t.handle-1);
            if (comma) out << ',';
            out << "{\"id\":" << r.town_id << ",\"player\":" << t.player
                << ",\"tribe\":" << t.tribe << ",\"xz\":[" << std::bit_cast<float>(r.x)
                << ',' << std::bit_cast<float>(r.z) << "]}";
            comma=true;
        }
        out << ']';
    }
    // One new abode has a script handle distinct from the containing
    // town's handle, its numeric town ID and its saved world identity.
    struct ScriptAbode {
        Word id=0,task=0,town=0,health=0;
        bool read=false;
        Word wood_pile=0;
    } abode;
    CiFoundation foundation;
    CiSiteAction site_action,scratch_action{CiSiteAction::Kind::scratch};
    CiSiteAction named_action{CiSiteAction::Kind::named};
    std::optional<Word> abode_height;
    void describe_created_abode(std::ostream& out) const {
        if (!abode.town || !town_references.contains(abode.town)) return;
        const auto& r=records.at(abode.id-1);
        out << ",\"created_abodes\":[{\"id\":" << abode.id << ",\"type\":2,\"subtype\":" << r.subtype
            << ",\"town_id\":" << r.town_id << ",\"town_handle\":" << abode.town
            << ",\"health\":" << std::bit_cast<float>(abode.health)
            << ",\"xz\":[" << std::bit_cast<float>(r.x) << ',' << std::bit_cast<float>(r.z) << ']';
        if (abode_height) {
            const auto precision=out.precision(std::numeric_limits<float>::max_digits10);
            out << ",\"position\":[" << std::bit_cast<float>(r.x) << ',' << std::bit_cast<float>(*abode_height)
                << ',' << std::bit_cast<float>(r.z) << ']';
            out.precision(precision);
        }
        out << "}]";
        if (site_action.actor) {
            out << ",\"ci_site_actions\":[";
            site_action.describe(out);
            if (scratch_action.actor) {
                out << ',';
                scratch_action.describe(out);
            }
            if (named_action.actor) {
                out << ',';
                named_action.describe(out);
            }
            out << ']';
        }
    }
    Word disposable_abode=0;
    std::vector<std::array<Word,4>> reference_changes;
    std::vector<Value> ending;
    std::vector<Word> nearby_rows,static_rows,local_rows;
    std::map<Word,Word> animated_handles;
    std::set<Word> animated_writes,abode_writes;
    std::vector<std::array<Word,2>> local_changes,animated_settings,abode_settings;
    std::vector<std::array<Word,2>> point_changes,point_settings,radius_changes,radius_switches;
    CiBuildings ci_buildings;
    CiTownLinks links;
    std::set<Word> pier_rows;
    std::vector<std::array<Word,2>> pier_changes;
    std::vector<std::array<Word,4>> pier_protections;
    std::vector<std::array<Word,2>> array_changes,offset_reads,offset_writes;
    std::vector<std::array<Word,2>> placement_changes,placement_cells;
    std::vector<VectorBits> placement_positions;
    std::vector<std::array<Word,2>> placement105_cells;
    std::vector<std::array<Word,2>> placement105_names;
    std::vector<std::array<Word,2>> placement105_switches;
    std::vector<std::array<Word,2>> placement105_leash,placement105_tattoo_one;
    std::optional<std::array<Word,3>> deferred_leash;
    std::vector<std::array<Word,2>> placement105_property8;
    std::vector<std::array<Word,2>> placement105_property32,placement105_property35;
    std::vector<std::array<Word,6>> transfer_requests;
    std::map<Word,ActionLists> placement105_actions;
    std::optional<Word> pending_companion_write;
    PlacedAlignment alignment;
    CompanionStrength strength;
    OpeningCompanions opening_companions;
    std::array<Word,3> opening_markers{};
    Word opening_position=0, opening_starter=0, named_marker=0;
    Word opening_link=0;
    std::optional<std::array<Word,2>> opening_home;
    std::optional<Word> opening_distance;
    Word opening_release_request=0;
    std::optional<Word> transfer_pair,pending_transfer_write;
    std::vector<VectorBits> placement105_positions;
    std::vector<Word> placement105_classes;
    Flowers flowers;
    Highlights highlights;
    std::vector<Word> flower_queries;
    std::vector<Word> point_rows;
    std::set<Word> point_hits,point_writes;
    std::vector<StaticState> static_settings;
    std::vector<VectorBits> static_commands;
    Word static_handle=0, static_bits=0;
    Level level;
    Desires desires;
    struct Belief {
        std::array<float,2> value;
        Word owner;
        bool dirty=false;
    };
    std::map<Word,Belief> beliefs;
    std::vector<std::array<Word,5>> belief_events;
    std::vector<std::array<Word,3>> changes;
    std::vector<Word> desire_reads,camera_reads;
    std::vector<Word> valid_reads;
    std::array<std::optional<VectorBits>,2> camera_state{},pending{};
    std::vector<std::array<Word,4>> camera_commands;
    CameraFlight flight;
    std::optional<CameraFollow> follow;
    bool world_fields=false;
    bool slot_five_stale=false;
    std::string policy;
    bool dialogue_enabled=false;
    Word dialogue_owner=0;
    std::vector<bool> policy_reads;
    std::vector<std::string_view> dialogue_events;
    Word camera_owner=0;
    std::vector<std::string_view> camera_events;
    Word speed_owner=0;
    Word widescreen_task=0;
    WidescreenClock transition_time;
    std::vector<std::array<Word,2>> widescreen_queries;
    Word music_task=0;
    std::optional<Word> music_request;
    std::optional<Word> alignment_music,widescreen,influence_visible;
    std::vector<std::array<Word,3>> presentation;
    std::vector<std::array<Word,8>> sound_commands;
    std::vector<std::array<Word,5>> speech_commands;
    // Bank 7 indices 57 through 60. The third request skips index 59.
    // Bank 7 sample numbers 57..68. Script order differs from bank order.
    std::array<Word,12> speech_lengths{};
    // The text and extra speech objects can play independently.
    std::array<Word,2> speech_cursors{};
    std::array<size_t,2> speech_indices{}; // one-based
    std::vector<std::array<Word,4>> speech_checks;
    std::vector<std::array<Word,6>> effect_commands;
    std::vector<std::array<Word,4>> detail_commands;
    std::map<Word,Word> detailed;
    struct ResidentClip { Word issued,clip; std::int32_t loop=-1; };
    std::map<Word,ResidentClip> resident_clips;
    std::vector<std::array<Word,3>> clip_commands;
    std::set<Word> detail_mode7;
    // Measured presentation requests per current detail instance. These
    // flags do not imply any particular original mesh or visual effect.
    enum class DetailPhase { marked, disabled8, enabled9, enabled8 };
    std::map<Word,DetailPhase> detail_phase;
    std::vector<std::array<Word,4>> mode_requests;
    ScreenFade fade;
    bool tracing=false, trace_markers=false;
    std::vector<std::array<Word,4>> marker_offsets;
    std::vector<std::array<Word,4>> scaled_attempts;
    struct OffsetObject {
        Word handle,owner,created,x,z,settings=0;
    };
    std::vector<OffsetObject> offset_objects;
    void describe_offsets(std::ostream& out) const {
        bool first=true;
        const auto precision=out.precision(std::numeric_limits<float>::max_digits10);
        for (const auto& item:offset_objects) {
            // Publish only previously completed settings. The command
            // sequence establishes one combined byte, not three meanings.
            if (item.created>=scene_update || item.settings!=3) continue;
            const auto& row=records.at(item.handle-1);
            out << (first?",\"ci_offset_placements\":[":",");
            first=false;
            out << "{\"id\":" << item.handle << ",\"type\":8,\"subtype\":" << row.subtype
                << ",\"position\":[" << std::bit_cast<float>(row.x) << ','
                << std::bit_cast<float>(row.requested_y) << ',' << std::bit_cast<float>(row.z)
                << "],\"mask\":240}";
        }
        if (!first) out << ']';
        out.precision(precision);
    }
    DrawClock draw_clock;
    std::optional<SavedDrawState> saved_draw;
    std::vector<std::array<Word,4>> draws;
    std::vector<std::array<Word,5>> calls;
    struct Transition {
        std::vector<Value> before, after;
        const char* status="stopped";
    };
    std::vector<Transition> transitions;
    std::size_t recorded=0;
    std::vector<std::string_view> speed_events;
    bool waits_enabled=false;
    std::vector<Word> features;
    static constexpr std::size_t limit = 4096;
    static Word fixed(float value) {
        // The intermediate binary32 rounding is observable before truncation.
        static_assert(std::numeric_limits<float>::is_iec559 && sizeof(float)==4);
        const float cells = value * (65536.0f / 10.0f);
        return static_cast<Word>(cells);
    }
    static Word horizontal(float value) {
        return std::bit_cast<Word>(static_cast<float>(fixed(value)) * (10.0f / 65536.0f));
    }
    static Word declaration_center(float value) {
        return std::bit_cast<Word>(static_cast<Word>(value/10.f*65536.f)*(10.f/65536.f));
    }

public:
    // Component IDs outlive transient VM references. Use the same coordinates
    // as the position query and leave the identity of imported subtypes unknown.
    struct Instance {
        Word id, type, subtype, interaction;
        VectorBits position;
        bool selectable;
    };
    std::vector<Instance> instances() const {
        std::vector<Instance> result;
        for (const auto& plant:flowers.all())
            result.push_back({plant.id,Flowers::script_type,plant.subtype.value_or(~Word{}),
                              0,plant.position(*ground),false});
        for (const auto& item:placed) {
            const auto& ref=records.at(item.id-1);
            require(ref.kind==Kind::placed && placed.at(ref.row).id==item.id,"Missing placed object.");
            result.push_back({ref.row+1,8,item.subtype,item.interaction,
                              {ref.x,ref.requested_y,ref.z},placed_subtype5(item.id)});
        }
        return result;
    }
    Word world_tick() const { return scene_update+1; }
    const Whale* whale(Word id) const {
        for (const auto& w:whales) if (w.handle==id) return &w;
        return nullptr;
    }
    bool whale_wait(Word task,Word start) const {
        return whales.size()==2 && whales.back().moving && whales.back().tick==start &&
            whales.back().task==task;
    }
    enum class HandStage {
        inactive, placed, thrown, morning, boy_faced, second_faced, ready,
        landed, closeup, thanked, gathering, boy_ready, boy_hug, pair_hug, all_hug,
        second_looking, first_looking, boy_looking, second_loop, first_loop, facing_boy, complete
    };
    Word hug_tick=0;
    HandStage hand_stage=HandStage::inactive;

    Word sea_delay(Word task,Word start) const {
        if (hug_tick && start==hug_tick && hand_stage==HandStage::pair_hug &&
            task==intro.task && follow && follow->task==task && follow->sea_moves==18) return 3;
        if (effect.hand_cut && intro.task==task && follow && follow->task==task &&
            !speech_commands.empty() && speech_commands.back()==std::array<Word,5>{effect.hand_cut,task,4420,7,66}) {
            if (start==effect.hand_cut && follow->sea_moves==16 && hand_stage==HandStage::ready) return 18;
            if (start==effect.hand_cut+18 && follow->sea_moves==18 && hand_stage==HandStage::thanked) return 20;
        }
        if (effect.phase==IntroEffect::tracking && task==intro.task && start==effect.tick) return 45;
        if (interface_tick && intro.task==task && follow && follow->task==task) {
            if (start==interface_tick && follow->sea_moves==12) return 5;
            if (start==interface_tick+5 && follow->sea_moves==13) return 10;
            if (effect.sound_tick) {
                if (start==effect.sound_tick && follow->sea_moves==13) return 20;
                if (start==effect.sound_tick+20 && follow->sea_moves==15) return 9;
                if (effect.second_tick && start==effect.second_tick && follow->sea_moves==15) return 31;
            }
        }
        if (!shore || !shore->playing || shore->task!=task || !follow || follow->task!=task) return 0;
        if (follow->sea_moves==1 && start==shore->tick) return 10;
        if (follow->sea_moves==2 && start==shore->tick+10) return 19;
        if (follow->sea_moves==3 && start==shore->tick+29 && !speech_commands.empty()) {
            const auto& line=speech_commands.back();
            if (line[0]==start && line[1]==task && line[2]==4417) return 25;
        }
        if (follow->sea_moves==5 && landing && landing->stage==4 && start==landing->tick &&
            task==landing->task) return 18;
        if (greeting && greeting->stage==6 && greeting->task==task && !speech_commands.empty()) {
            const auto& line=speech_commands.back();
            if (follow->sea_moves==9 && line==std::array<Word,5>{start,task,4415,7,61}) return 15;
            if (follow->sea_moves==9 && line==std::array<Word,5>{start,task,4416,7,62}) return 20;
            if (follow->sea_moves==11) {
                if (start>=20 && line==std::array<Word,5>{start-20,task,4416,7,62}) return 20;
                if (line==std::array<Word,5>{start,task,4418,7,64}) return 10;
            }
        }
        if (follow->sea_moves==6 && greeting && greeting->task==task) {
            if (start==greeting->tick && greeting->stage==5) return 2;
            if (start==greeting->tick+2 && greeting->stage==6) return 28;
        }
        return 0;
    }
    // Only the presentation host can provide this resource or confirm
    // completion. The script clock remains at the issuing update meanwhile.
    void bind_intro() {
        require(!intro.bound && !intro.tick,"Duplicate BW intro binding.");
        intro.bound=true;
    }
    bool awaiting_intro() const { return intro.pending; }
    void complete_intro() {
        require(awaiting_intro() && intro.tick==world_tick(),"No pending BW intro.");
        intro.pending=false;
        fade.alpha=fade.decrement=0.f;
        fade.darkening=false;
    }
    const char* request_intro(Word task,std::vector<Value>& stack) {
        if (!intro.bound) return "unbound_sys";
        if (!task || !ground || !dialogue_enabled || !waits_enabled || intro.tick ||
            !greeting || greeting->task!=task || greeting->stage!=6 || !follow ||
            follow->task!=task || follow->sea_moves!=11 || !fade.darkening ||
            !fade.finished() || fade.alpha!=255.f || fade.queries.empty() ||
            fade.queries.back()!=std::array<Word,3>{world_tick(),1,std::bit_cast<Word>(255.f)} ||
            speech_commands.empty() || world_tick()<41 ||
            speech_commands.back()!=std::array<Word,5>{world_tick()-41,task,4419,7,65})
            return "intro_context";
        if (stack.size()!=2 || stack[0].type!=6 || stack[0].bits!=1 ||
            stack[1].type!=1 || stack[1].bits!=1) return "intro_request";
        intro.tick=world_tick();
        intro.task=task;
        intro.pending=true;
        stack.clear();
        return nullptr;
    }
    void bind_intro_effect() {
        require(intro.bound && !effect.bound && !intro.tick,"Unexpected BW intro effect binding.");
        effect.bound=true;
    }
    void bind_intro_sounds() {
        require(effect.bound && !effect.sounds && !intro.tick,"Unexpected BW intro sound binding.");
        effect.sounds=true;
    }
    void bind_intro_hand() {
        require(effect.sounds && !effect.hand_bound && !intro.tick,"Unexpected BW intro hand binding.");
        effect.hand_bound=true;
    }
    void bind_welcome() {
        require(scene_version==7 && effect.hand_bound && !intro.tick && !welcome.bound,
                "Unexpected welcome binding.");
        welcome.bound=true;
    }
    bool welcome_start(Word task) const {
        return welcome.bound && !welcome.tick && task==intro.task && hand_stage==HandStage::complete &&
               hug_tick && world_tick()==hug_tick+36 && follow && follow->sea_moves==18 && follow->task==task;
    }
    bool welcome_invitation(Word task,Word id,Word group) const {
        return task==intro.task && welcome.tick && welcome.tick==world_tick() &&
               id && id==welcome.selected && group==welcome.group;
    }
    bool needs_intro_hand() const { return !effect.hand_visible && effect.needs_hand(); }
    bool show_intro_hand() {
        if (!effect.hand_bound || !needs_intro_hand()) return false;
        effect.hand_visible=true;
        return true;
    }
    bool hand_started() const {
        return effect.hand_bound && effect.hand_visible && effect.hand_cut && hand_stage!=HandStage::inactive;
    }
    bool hand_cut(Word task) const {
        return effect.hand_visible && task==intro.task && effect.second_tick &&
               world_tick()==effect.second_tick+31;
    }
    bool hand_age(Word task,Word age) const {
        return effect.hand_cut && task==intro.task && world_tick()==effect.hand_cut+age;
    }
    bool closeup(Word task) const {
        return hand_age(task,18) && hand_stage==HandStage::closeup;
    }
    const char* intro_hand_key(Word task,Word key,std::vector<Value>& stack) {
        if (key==5 && hand_age(task,18) && hand_stage==HandStage::landed &&
            stack.size()==1 && follow && follow->task==task && follow->sea_moves==16 &&
            !pending[0] && !pending[1] && effect.clip_start && !effect.clip_resume) {
            effect.clip_resume=effect.micros;
            hand_stage=HandStage::closeup;
            stack.clear();
            return nullptr;
        }
        if (!hand_cut(task) || stack.size()!=1 || !follow || follow->task!=task ||
            follow->sea_moves!=16 || !pending[0] || !pending[1]) return "intro_hand_order";
        if (key==4 && !effect.hand_cut)
            effect.hand_cut=world_tick();
        else if (key==5 && effect.hand_cut==world_tick() && !effect.clip_start)
            effect.clip_start=effect.micros;
        else return "intro_hand_order";
        stack.clear();
        return nullptr;
    }
    bool intro_sound(Word task,const std::vector<Value>& stack) const {
        if (!effect.sounds || !interface_tick || !task || intro.task!=task ||
            !follow || follow->task!=task || stack.size()!=6 || stack[0].type!=1 ||
            stack[1].type!=1 || stack[1].bits!=5 || stack[5].type!=6 || stack[5].bits) return false;
        for (auto k:{2,3,4}) if (stack[k].type!=3 || stack[k].bits) return false;
        if (stack[0].bits==101)
            return !effect.sound_tick && follow->sea_moves==13 && world_tick()==interface_tick+15;
        return stack[0].bits==152 && effect.sound_tick && !effect.second_tick &&
               follow->sea_moves==15 && world_tick()==effect.sound_tick+29;
    }
    bool sound_cut(Word task) const {
        return effect.sound_tick && task==intro.task && world_tick()==effect.sound_tick+20;
    }
    bool interface_pending(Word task) const {
        return !interface_tick && task && intro.task==task && effect.phase==IntroEffect::released &&
               world_tick()==effect.tick+45 && follow && follow->task==task &&
               follow->sea_moves==12 && pending[0] && pending[1];
    }
    bool effect_start(Word task) const {
        return effect.bound && after_intro(task) && intro.stage==Intro::special &&
               effect.phase==IntroEffect::idle;
    }
    const char* intro_special(Word task,Word key,std::vector<Value>& stack) {
        if (!effect.bound) return "unverified_special";
        if (stack.size()!=1 || task!=intro.task || intro.stage!=Intro::special)
            return "intro_special_order";
        if (key==0 && effect_start(task)) {
            effect.tick=world_tick();
            effect.phase=IntroEffect::created;
        } else if (key==1 && after_intro(task) && effect.phase==IntroEffect::created) {
            effect.phase=IntroEffect::tracking;
            effect.driver=true;
        } else if (key==2 && effect.phase==IntroEffect::tracking && world_tick()==effect.tick+45) {
            effect.phase=IntroEffect::released;
            effect.driver=false;
        } else return "intro_special_order";
        stack.clear();
        return nullptr;
    }
    bool after_intro(Word task) const {
        return intro.tick && !intro.pending && intro.task==task && intro.tick==world_tick();
    }
    const char* release_whale(Word task,Word slot,const Value& local,std::vector<Value>& stack) {
        const auto first=intro.stage==Intro::first_whale;
        if (!after_intro(task) || intro.clear_slot || (!first && intro.stage!=Intro::second_whale) ||
            whales.size()!=(first ? 2u : 1u)) return "intro_release_order";
        const auto& item=whales.front();
        if (item.task!=task || !item.moving || item.track!=(first ? 21u : 20u) ||
            item.tick>=world_tick() || world_tick()-item.tick<=paths.last_motion(item.track) ||
            local.type!=4 || local.bits!=item.handle || stack.size()!=2 ||
            stack[0].type!=4 || stack[0].bits!=item.handle || stack[1].type!=1 || stack[1].bits)
            return "intro_release_subject";
        // Keep the remaining object IDs stable. The removed track ceases
        // to resolve through whale(), and the following ZERO clears its slot.
        intro.clear_slot=slot;
        intro.clear_handle=item.handle;
        whales.erase(whales.begin());
        stack.clear();
        return nullptr;
    }
    bool clear_whale(Word task,Word slot,Value& local) {
        if (!after_intro(task) || !slot || intro.clear_slot!=slot || !intro.clear_handle ||
            local.type!=4 || local.bits!=intro.clear_handle) return false;
        local={2,0};
        intro.clear_slot=intro.clear_handle=0;
        intro.stage=intro.stage==Intro::first_whale ? Intro::second_whale : Intro::boy_position;
        return true;
    }
    const char* intro_position(Word task,std::vector<Value>& stack) {
        const bool returning=hand_cut(task) && effect.clip_start && hand_stage==HandStage::inactive;
        if ((!after_intro(task) && !returning) || !ground || !shore || !landing || !whales.empty() ||
            stack.size()!=4 || stack[0].type!=4 || stack[1].type!=3 ||
            stack[2].type!=3 || stack[3].type!=3) return "intro_position";
        const bool boy=returning || intro.stage==Intro::boy_position;
        const bool second=intro.stage==Intro::second_position;
        const auto id=stack[0].bits;
        if ((!boy && !second && intro.stage!=Intro::first_position) ||
            id!=(boy ? shore->id : landing->ids[second ? 0 : 1]) || resident_moving(id))
            return "intro_subject";
        const float x=std::bit_cast<float>(stack[1].bits),z=std::bit_cast<float>(stack[3].bits);
        if (!(x>=0 && x<=4096 && z>=0 && z<=4096) ||
            stack[2].bits!=std::bit_cast<Word>((boy && !returning) || second ? 0.f : .251f))
            return "intro_point";
        const auto a=fixed(x),b=fixed(z);
        auto& resident=records.at(id-1);
        if (ground->resident_shore_height(a,b)!=0.f ||
            (!boy && (a!=resident.cell_x || b!=resident.cell_z))) return "intro_surface";
        resident.cell_x=a;
        resident.cell_z=b;
        resident.x=ResidentMotion::horizontal(a);
        resident.z=ResidentMotion::horizontal(b);
        resident.requested_y=0;
        // The effect targets the raw point before terrain cell quantization.
        if (returning) hand_stage=HandStage::placed;
        else {
            if (boy) effect.focus={x,0.f,z};
            intro.stage=boy ? Intro::boy_loop : second ? Intro::second_focus : Intro::first_focus;
        }
        stack.clear();
        return nullptr;
    }
    bool closing_clip(Word task,Word id,Word clip) const {
        if (!hug_tick || task!=intro.task || !shore || !landing || world_tick()!=hug_tick+36) return false;
        if (hand_stage==HandStage::boy_looking) return id==landing->ids[0] && clip==397;
        if (hand_stage==HandStage::second_loop) return id==landing->ids[1] && clip==398;
        return hand_stage==HandStage::facing_boy && id==shore->id && clip==418;
    }
    bool intro_clip(Word task,Word id,Word clip) const {
        if (closing_clip(task,id,clip)) return true;
        if (hand_cut(task) && hand_stage==HandStage::placed && shore)
            return id==shore->id && clip==399;
        if (!after_intro(task) || !shore || !landing) return false;
        if (intro.stage==Intro::boy_loop) return id==shore->id && clip==390;
        if (intro.stage==Intro::second_loop) return id==landing->ids[0] && clip==334;
        return intro.stage==Intro::first_loop && id==landing->ids[1] && clip==335;
    }
    bool waiting_for_black(Word task,Word tick) const {
        return fade.darkening && greeting && greeting->task==task && !fade.queries.empty() &&
               fade.queries.back()[0]==tick && !fade.queries.back()[1];
    }
    bool path_finished() const {
        return !whales.empty() && world_tick()-whales.front().tick>WhalePaths::limit;
    }
    void describe_whales(std::ostream& out) const {
        if (whales.empty()) return;
        out << ",\"whales\":[";
        bool separate=false;
        for (const auto& w:whales) {
            const auto elapsed=world_tick()-w.tick;
            out << (separate?",":"") << "{\"id\":" << w.handle << ",\"track\":" << w.track
                << ",\"elapsed\":" << elapsed << ",\"moving\":" << (w.moving?"true":"false");
            if (elapsed<=WhalePaths::limit) {
                const auto point=paths.position(w.track,w.moving ? elapsed : 0);
                // Keep the last tangent for presentation after the position
                // has stopped changing at the end of the guide.
                const auto sample=std::min(elapsed,paths.last_motion(w.track));
                const auto a=paths.position(w.track,sample>1 ? sample-1 : 1);
                const auto b=paths.position(w.track,sample>1 ? sample : 2);
                const auto delta=[&](unsigned axis) {
                    return std::bit_cast<float>(b[axis])-std::bit_cast<float>(a[axis]);
                };
                out << ",\"direction\":[" << delta(0) << ',' << delta(2) << ']';
                out << ",\"position\":[" << std::bit_cast<float>(point[0]) << ",0,"
                    << std::bit_cast<float>(point[2]) << ']';
            }
            out << '}';
            separate=true;
        }
        out << ']';
    }
    float beacon_height(Word x,Word z) const {
        require(scene_version==7 && ground.has_value(),"Beacon requires BW terrain.");
        return ground->beacon_height(x,z);
    }
    bool can_select() const {
        for (const auto& item:placed)
            if (placed_subtype5(item.id)) return true;
        return false;
    }
    void bind_speech(Word first,Word second,Word third,Word extra,
                     std::array<Word,8> later={}) {
        speech_lengths={first,second,extra,third};
        std::copy(later.begin(),later.end(),speech_lengths.begin()+4);
    }
    Word voice_cursor(bool extra=false) const { return speech_cursors[extra]; }
    bool valid_voice_cursor(Word next,bool extra=false) const {
        if (!next) return true;
        if (!speech_indices[extra] || !voice_cursor(extra)) return false;
        const auto sample=speech_commands[speech_indices[extra]-1][4];
        return sample>=57 && sample-57<speech_lengths.size() && next>=voice_cursor(extra)
               && next<=speech_lengths[sample-57];
    }
    void sample_voice(Word next,Word extra) { speech_cursors={next,extra}; }
    bool after_voice_query(Word task,Word tick) const {
        if (speech_checks.empty()) return false;
        const auto& row=speech_checks.back();
        return row[0]==tick && row[1]==task && !row[3] && (row[2]==4411 || row[2]==4412 ||
               (row[2]==4421 && hand_stage==HandStage::gathering && intro.task==task) ||
               (greeting && greeting->task==task && follow && ((row[2]==4417 && follow->sea_moves==7) ||
                ((row[2]==4415 || row[2]==4418) && follow->sea_moves==11))));
    }
    bool second_line_wait(Word task,Word tick) const {
        return after_voice_query(task,tick) && !speech_commands.empty() &&
               speech_commands.back()==std::array<Word,5>{tick,task,4412,7,58};
    }
    bool third_line_wait(Word task,Word tick) const {
        return after_voice_query(task,tick) && speech_checks.back()[2]==4412 && !speech_commands.empty() &&
               speech_commands.back()==std::array<Word,5>{tick,task,4414,7,60};
    }
    bool after_speaker(Word task,Word tick) const {
        if (resident_played.empty()) return false;
        const auto& read=resident_played.back();
        return read[0]==tick && read[1]==task && read[3]==407 && read[4]==1;
    }
    bool departure_wait(Word task,Word tick) const {
        auto n=resident_animations.size();
        // The second listener can replace its loop with a double gesture
        // before the final delay. Keep its duration unknown.
        if (n>=5 && resident_animations.back()==std::array<Word,5>{
                tick+37,task,resident_animations[n-2][2],210,2}) --n;
        if (n<4 || !after_speaker(task,tick) || mode_requests.empty()) return false;
        if (mode_requests.back()!=std::array<Word,4>{tick,resident_played.back()[2],8,1}) return false;
        const auto& left=resident_animations[n-4];
        const auto& right=resident_animations[n-3];
        using Row=std::array<Word,5>;
        return left==Row{tick,task,left[2],224,1} && right==Row{tick,task,right[2],223,1} &&
               resident_animations[n-2]==Row{tick,task,left[2],393,~Word{}} &&
               resident_animations[n-1]==Row{tick,task,right[2],392,~Word{}};
    }
    struct ResidentInstance {
        Word id,subtype;
        VectorBits position;
        bool moving;
        std::int32_t dx=0,dz=0;
        Word travelled=0,restarted_at=0;
        float scale=1;
        bool intro=false;
    };
    bool bw_resident(Word id) const {
        return scene_version==7 && id && id<=records.size() && records[id-1].kind==Kind::resident;
    }
    bool resident_moving(Word id) const {
        const auto it=motion.find(id);
        // An issued walk starts moving on the first update after the cut.
        if (landing && world_tick()==landing->tick &&
            (id==landing->ids[0] || id==landing->ids[1])) return false;
        return it!=motion.end() && !it->second.arrived() && (!shore || shore->id!=id) && !greeted(id);
    }
    bool can_change_stride(Word id) const {
        const auto it=motion.find(id);
        if (it==motion.end() || !bw_resident(id) || records[id-1].subtype!=52) return false;
        const auto& route=it->second;
        return route.arrived() && route.rate_set && route.stride==1310 && !route.pending_stride;
    }
    // The first listener reports completion. The second listener's
    // double gesture is interrupted by the walk, never timed by us.
    bool listener_order(Word task,Word tick) const {
        const auto n=resident_animations.size();
        if (!task || tick<22 || n<2 || resident_played.empty()) return false;
        const auto left=resident_animations[n-1][2],right=resident_animations[n-2][2];
        using Row=std::array<Word,5>;
        return bw_resident(left) && records[left-1].subtype==49 &&
            bw_resident(right) && records[right-1].subtype==53 &&
            resident_animations[n-1]==Row{tick-18,task,left,207,1} &&
            resident_animations[n-2]==Row{tick-22,task,right,210,2} &&
            resident_played.back()==Row{tick,task,left,207,1};
    }
    Word listener_wait(Word task,Word tick) const {
        if (resident_played.empty()) return 0;
        const auto start=resident_played.back()[0];
        if (!listener_order(task,start)) return 0;
        const auto n=resident_animations.size();
        const auto restarted=[&](Word id,Word at,Word stride) {
            const auto it=motion.find(id);
            return it!=motion.end() && it->second.restarted_at==at &&
                it->second.stride==stride && !it->second.pending_stride;
        };
        if (!restarted(resident_animations[n-1][2],start,2621)) return 0;
        if (tick==start) return 15;
        return tick==start+15 && restarted(resident_animations[n-2][2],tick,3276) ? 10 : 0;
    }
    bool listener_rate(Word task,Word id,float rate) const {
        if (!ground || !waits_enabled || motion_rates.empty() || !motion.contains(id) ||
            (rate!=.4f && rate!=.5f)) return false;
        const auto& walk=motion.at(id);
        const auto tick=world_tick();
        if (!walk.arrived() || !walk.rate_set || walk.restarted_at || walk.pending_stride ||
            walk.stride!=1310 || motion_rates.back()!=std::array<Word,4>{tick,id,21,1310}) return false;
        if (rate==.4f) return listener_order(task,tick) && id==resident_animations.back()[2];
        return tick>=15 && listener_wait(task,tick-15)==15 &&
            id==resident_animations[resident_animations.size()-2][2];
    }
    bool can_redirect(Word id) const {
        if (redirect || !ground || !bw_resident(id) || records[id-1].subtype!=52 ||
            !resident_moving(id) || motion_rates.empty()) return false;
        const auto& walk=motion.at(id);
        return walk.alternate_walk && walk.restarted_at && walk.restarted_at+32==world_tick() &&
            walk.next==32 && walk.stride==1966 && !walk.pending_stride &&
            motion_rates.back()==std::array<Word,4>{world_tick(),id,21,walk.stride};
    }
    bool shore_step(Word id) const {
        if (shore || redirect || !ground || !waits_enabled || !paths.available() ||
            !bw_resident(id) || records[id-1].subtype!=52 || !motion.contains(id)) return false;
        const auto& route=motion.at(id);
        return route.fast_redirect() && route.restarted_at && route.restarted_at+73==world_tick() &&
               route.next==73 && !route.pending_stride;
    }
    bool shore_loop(Word task,Word id,Word clip) const {
        return shore && shore->id==id && shore->task==task && shore->tick==world_tick() &&
               shore->target && !shore->playing && clip==390;
    }
    bool greeted(Word id) const {
        return greeting && (id==landing->ids[1] || (greeting->stage>=2 && id==landing->ids[0]));
    }
    bool greeting_cut(Word task) const {
        return greeting && task==greeting->task && greeting->stage==4 && greeting->tick==world_tick();
    }
    bool greeting_clip(Word task,Word id,Word clip,Word repeats) const {
        if (!greeting || greeting->task!=task || !follow || follow->sea_moves!=6 || repeats!=4)
            return false;
        const bool second=greeting->stage==5;
        return (second || greeting->stage==4) && id==landing->ids[second] &&
               world_tick()==greeting->tick+(second ? 2 : 0) && clip==(second ? 335u : 334u);
    }
    const char* place_listener(Word task,std::vector<Value>& stack) {
        const auto stage=greeting ? greeting->stage : 0;
        if (stage>=2 || stack.size()!=4 || stack[0].type!=4 || stack[1].type!=3 ||
            stack[2].type!=3 || stack[3].type!=3 || !landing || !ground) return "listener_position";
        const auto id=stack[0].bits;
        if (id!=landing->ids[1-stage] || !resident_moving(id) ||
            motion.at(id).restarted_at!=landing->tick || motion.at(id).next!=18)
            return "listener_order";
        const auto x=std::bit_cast<float>(stack[1].bits),z=std::bit_cast<float>(stack[3].bits);
        if (!(x>=0 && x<=4096 && z>=0 && z<=4096) ||
            stack[2].bits!=(stage ? 0u : std::bit_cast<Word>(.251f))) return "listener_point";
        const auto a=fixed(x),b=fixed(z);
        const auto h=ground->resident_shore_height(a,b);
        if (h!=0.f) return "listener_surface";
        auto& r=records.at(id-1);
        r.cell_x=a;
        r.cell_z=b;
        r.x=ResidentMotion::horizontal(a);
        r.z=ResidentMotion::horizontal(b);
        r.requested_y=std::bit_cast<Word>(h);
        if (!greeting) greeting=Greeting{task,world_tick()};
        ++greeting->stage;
        stack.clear();
        return nullptr;
    }
    bool at_landing(Word task) const {
        return world_tick()>=25 && sea_delay(task,world_tick()-25)==25;
    }
    bool landing_cut(Word task) const {
        return landing && landing->task==task && landing->tick==world_tick() && landing->stage==4;
    }
    bool landing_allows(Word task,const Instruction& op) const {
        if (!landing || landing->stage>=4) return true;
        if (landing->task!=task || landing->tick!=world_tick()) return false;
        if (op.op==Push || op.op==Pop || op.op==Cast) return true;
        return op.op==Sys && !op.mode && !op.type && op.arg==(landing->stage<2 ? 24u : 33u);
    }
    const char* land(Word task,Word service,std::vector<Value>& stack) {
        const auto stage=landing ? landing->stage : 0;
        const bool placing=stage<2;
        if (stage>=4 || service!=(placing ? 24u : 33u) || stack.size()!=(placing ? 4u : 5u) ||
            stack[0].type!=4 || stack[1].type!=3 || stack[2].type!=3 || stack[3].type!=3 ||
            (!placing && (stack[4].type!=2 || stack[4].bits))) return "landing_arguments";
        const auto id=stack[0].bits;
        const bool second=stage%2;
        if (!ground || !bw_resident(id) || records[id-1].subtype!=(second ? 49u : 53u) ||
            !motion.contains(id) || motion.at(id).arrived() ||
            (!placing && landing->ids[second]!=id)) return "landing_subject";
        const auto x=std::bit_cast<float>(stack[1].bits),z=std::bit_cast<float>(stack[3].bits);
        if (!(x>=0 && x<=4096 && z>=0 && z<=4096)) return "landing_position";
        const auto a=fixed(x),b=fixed(z);
        const float h=ground->resident_shore_height(a,b);
        const float y=std::bit_cast<float>(stack[2].bits);
        // Here the script supplies three decimal places. SYS23 reports
        // the height on the triangle at the fixed-point coordinates.
        if (!(y>=0 && y<=17.5f && std::abs(y-h)<=.000501f)) return "landing_height";
        auto& move=motion.at(id);
        const Word elapsed=second ? 100u : 85u;
        if (move.next!=elapsed || move.restarted_at+elapsed!=world_tick() ||
            move.stride!=(second ? 2621u : 3276u) || move.pending_stride) return "landing_walk";
        auto& r=records.at(id-1);
        if (placing) {
            if (!landing) landing=Landing{task,world_tick()};
            landing->ids[second]=id;
            r.cell_x=a;
            r.cell_z=b;
            r.x=ResidentMotion::horizontal(a);
            r.z=ResidentMotion::horizontal(b);
            r.requested_y=std::bit_cast<Word>(h);
        } else {
            ResidentMotion next;
            if (!next.plan(move.stride,r.cell_x,r.cell_z,{a,b,stack[2].bits},*ground,true))
                return "landing_route";
            next.restarted_at=world_tick();
            next.rate_set=true;
            move=std::move(next);
        }
        ++landing->stage;
        stack.clear();
        return nullptr;
    }
    bool shore_allows(Word task,const Instruction& op) const {
        if (!landing_allows(task,op)) return false;
        if (!shore || shore->playing) return true;
        if (shore->tick!=world_tick() || shore->task!=task) return false;
        if (op.op==Push || op.op==Pop || op.op==Cast || op.op==Neg) return true;
        if (op.op!=Sys || op.mode) return false;
        if (op.arg==23 || op.arg==21) return true;
        return !op.type && (shore->target ? op.arg==20 || op.arg==17 : op.arg==34);
    }
    bool redirect_allows(Word task,const Instruction& op) const {
        if (!redirect) return true;
        if (redirect->tick!=world_tick() || redirect->task!=task) return false;
        if (op.op==Push || op.op==Pop || op.op==Cast) return true;
        if (op.op!=Sys || op.mode) return false;
        if (op.arg==23 || op.arg==21) return true;
        if (op.type) return false;
        switch (redirect->stage) {
            case Redirect::rate: return op.arg==24;
            case Redirect::position: return op.arg==68;
            case Redirect::action: return op.arg==33;
        }
        return false;
    }
    // These are resident handles in this VM, separate from selectable
    // item IDs. Expose the same current position as a live SYS23 read.
    std::vector<ResidentInstance> resident_instances() const {
        std::vector<ResidentInstance> result;
        if (scene_version!=7) return result;
        for (Word id=1;id<=records.size();++id) {
            if (!bw_resident(id)) continue;
            const auto& row=records[id-1];
            result.push_back({id,row.subtype,{row.x,row.requested_y,row.z},resident_moving(id)});
            auto& actor=result.back();
            if (const auto it=resident_values.find({id,8}); it!=resident_values.end())
                actor.scale=std::bit_cast<float>(it->second.bits);
            actor.intro=detailed.contains(id) && detailed.at(id) &&
                (row.subtype!=52 || detail_mode7.contains(id));
            // Derive the visual stride from the replayed path, even if the
            // client started on a saved turn and has no previous frame.
            if (auto it=motion.find(id);it!=motion.end()) {
                const auto& route=it->second;
                auto& view=result.back();
                view.travelled=Word(route.next)*route.stride;
                view.restarted_at=route.restarted_at;
                if (greeted(id) && greeting->stage>=4) {
                    const auto& mark=records.at(shore->id-1);
                    view.dx=int(mark.cell_x)-int(row.cell_x);
                    view.dz=int(mark.cell_z)-int(row.cell_z);
                } else if (shore && shore->id==id && shore->target) {
                    const auto& mark=records.at(shore->target-1);
                    view.dx=int(fixed(std::bit_cast<float>(mark.x)))-int(row.cell_x);
                    view.dz=int(fixed(std::bit_cast<float>(mark.z)))-int(row.cell_z);
                } else if (route.next>=2) {
                    const auto& a=route.path[route.next-2];
                    view.dx=int(row.cell_x)-int(a.x);
                    view.dz=int(row.cell_z)-int(a.z);
                } else if (!route.arrived()) {
                    const auto& b=route.path[route.next];
                    view.dx=int(b.x)-int(row.cell_x);
                    view.dz=int(b.z)-int(row.cell_z);
                }
            }
        }
        return result;
    }
    // The effect attaches to a placed instance, not to the temporary VM
    // handle returned by SYS53. Resolve the same ID used by sample_input().
    void presentation_state(std::ostream& out,bool old_redirect=false) const {
        describe_created_towns(out);
        describe_created_abode(out);
        describe_offsets(out);
        describe_whales(out);
        effect.describe(out);
        if (welcome.tick) {
            out << ",\"welcome\":{\"tick\":" << welcome.tick << ",\"group\":" << welcome.group
                << ",\"town\":" << welcome.town << ",\"selected\":" << welcome.selected
                << ",\"members\":0,\"center\":[";
            for (unsigned j=0;j<3;++j) out << (j?",":"") << std::bit_cast<float>(welcome.center[j]);
            out << "],\"radii\":[5,10,0]}";
        }
        if (day.sunrise)
            out << ",\"day_transition\":[" << day.sunrise << ',' << std::bit_cast<float>(day.reading()) << ']';
        if (interface_tick) {
            // The camera is still owned by the script. Store the requested
            // interface separately from the trajectory rendered now.
            out << ",\"intro_interface\":{\"tick\":" << interface_tick
                << ",\"mode\":1,\"camera_mask\":72,\"auto_pitch\":[" << std::numbers::pi_v<float>/7.f
                << ",15],\"max_hand_distance\":75}";
        }
        // Keep the effect named 54 separate from SYS44's music bank key.
        // Old worlds must still hash exactly the same presentation bytes.
        if (intro.bound && music_request && *music_request==54) {
            for (const auto& event:presentation) {
                if (event[1]!=44 || event[2]!=54) continue;
                out << ",\"intro_music\":[" << event[0] << ",54]";
                break;
            }
        }
        if (intro.tick)
            out << ",\"intro\":{\"tick\":" << intro.tick << ",\"id\":1,\"pending\":"
                << (awaiting_intro() ? "true" : "false") << '}';
        if (!pier_protections.empty()) {
            out << ",\"ci_piers\":[";
            for (const auto& item:pier_protections) {
                if (&item!=&pier_protections.front()) out << ',';
                const auto& f=records.at(item[1]-1);
                const auto& declaration=level.features.at(item[0]-1);
                out << "{\"id\":" << item[1] << ",\"subtype\":" << f.subtype
                    << ",\"position\":[" << std::bit_cast<float>(f.x) << ",0," << std::bit_cast<float>(f.z)
                    << "],\"angle\":" << declaration.rotation << ",\"scale\":" << declaration.scale
                    << ",\"indestructible\":" << (item[2]?"true":"false")
                    << ",\"fireproof\":" << (item[3]?"true":"false") << '}';
            }
            out << ']';
        }
        if (oriented.handle) {
            const auto& f=records.at(oriented.handle-1);
            out << ",\"feature\":{\"id\":" << oriented.handle << ",\"subtype\":" << f.subtype
                << ",\"position\":[" << std::bit_cast<float>(f.x) << ',' << std::bit_cast<float>(f.requested_y)
                << ',' << std::bit_cast<float>(f.z) << "],\"angle\":" << std::bit_cast<float>(feature_angles.at(oriented.handle))
                << ",\"offset\":" << std::bit_cast<float>(oriented.height)
                << ",\"scale\":" << std::bit_cast<float>(oriented.scale)
                << ",\"indestructible\":" << (oriented.indestructible?"true":"false")
                << ",\"fireproof\":" << (oriented.fireproof?"true":"false") << '}';
        }
        out << ",\"effects\":[";
        bool comma=false;
        for (const auto& event:effect_commands) {
            const auto& target=records.at(event[3]-1);
            require(target.kind==Kind::placed && placed.at(target.row).id==event[3],"Detached effect.");
            if (comma) out << ',';
            out << '[' << event[0] << ',' << event[2] << ',' << target.row+1
                << ',' << std::bit_cast<float>(event[4]) << ']';
            comma=true;
        }
        auto events=[&](const auto& commands) {
            bool separate=false;
            for (const auto& event:commands) {
                if (separate) out << ',';
                out << '[';
                for (std::size_t i=0;i<event.size();++i) out << (i?",":"") << event[i];
                out << ']';
                separate=true;
            }
        };
        out << "],\"sounds\":[";
        events(sound_commands);
        // Earlier journal entries hash the exact state bytes. Omit the
        // new channel until the first non-positional speech command.
        if (!speech_commands.empty()) {
            out << "],\"speech\":[";
            events(speech_commands);
        }
        if (!speech_checks.empty()) {
            out << "],\"speech_checks\":[";
            events(speech_checks);
        }
        if (!resident_focus.empty()) {
            out << "],\"resident_focus\":[";
            bool separate=false;
            for (const auto& event:resident_focus) {
                if (separate) out << ',';
                out << '[' << event.tick << ',' << event.task << ',' << event.id << ',' << event.target
                    << ',' << event.yaw << ',' << event.game_angle << ',' << Word(event.moving) << ']';
                separate=true;
            }
        }
        if (!resident_animations.empty()) {
            out << "],\"resident_animations\":[";
            events(resident_animations);
        }
        if (!resident_played.empty()) {
            out << "],\"resident_played\":[";
            events(resident_played);
        }
        if (has_departures()) {
            out << "],\"resident_routes\":[";
            describe_departures(out,old_redirect);
        }
        if (std::any_of(mode_requests.begin(),mode_requests.end(),
                        [](const auto& event) { return event[2]!=7; })) {
            out << "],\"detail_modes\":[";
            events(mode_requests);
        }
        out << ']';
        ci_buildings.describe(out);
        if (town_references.contains(links.town)) links.describe(out);
        out << ",\"companions\":[";
        // The measured CI path has one player slot and one separate relative.
        // Keep their identities separate from flower IDs and their coordinates
        // identical to the position services. Never guess a missing transform.
        auto companion=[&](const char* role, VectorBits position) {
            out << "{\"role\":\"" << role << "\",\"position\":[";
            for (unsigned i=0;i<3;++i) out << (i?",":"") << std::bit_cast<float>(position[i]);
            out << "]}";
        };
        if (assigned_handle && assigned_cell)
            companion("player",ground->ci_assigned_position((*assigned_cell)[0],(*assigned_cell)[1]));
        if (relative_handle) {
            const auto& item=records.at(relative_handle-1);
            if (assigned_handle && assigned_cell) out << ',';
            companion("relative",{item.x,item.requested_y,item.z});
        }
        if (alignment.written) {
            const auto& placed=records.at(alignment.handle-1);
            if ((assigned_handle && assigned_cell) || relative_handle) out << ',';
            out << "{\"role\":\"named\",\"id\":" << alignment.handle << ",\"subtype\":" << placed.subtype
                << ",\"alignment\":" << std::bit_cast<float>(alignment.value);
            if (const auto current=strength.current(alignment.handle))
                out << ",\"strength\":" << std::bit_cast<float>(*current);
            for (const auto& pair:placement105_property8)
                if (pair[0]==alignment.handle) {
                    out << ",\"script_scale\":" << std::bit_cast<float>(pair[1]);
                    const auto list=placement105_actions.find(alignment.handle);
                    const auto unit=std::bit_cast<Word>(1.f);
                    if (pair[1]==unit && strength.current(alignment.handle)==unit &&
                        list!=placement105_actions.end() && list->second.named_indicator()) {
                        out << ",\"action_ids\":[";
                        const auto& ids=list->second.groups[1];
                        for (std::size_t i=0;i<ids.size();++i) out << (i?",":"") << ids[i];
                        out << ']';
                    }
                    break;
                }
            out << ",\"position\":[" << std::bit_cast<float>(placed.x)
                << ',' << std::bit_cast<float>(placed.requested_y)
                << ',' << std::bit_cast<float>(placed.z) << "]}";
        }
        bool previous=alignment.written || (assigned_handle && assigned_cell) || relative_handle;
        for (std::size_t row=0;row<opening_companions.members.size();++row) {
            const auto& m=opening_companions.members[row];
            if (!m.handle) continue;
            const auto& placed=records.at(m.handle-1);
            if (previous) out << ',';
            previous=true;
            out << "{\"role\":\"placed\",\"name_id\":" << OpeningCompanions::names[row]
                << ",\"id\":" << m.handle << ",\"subtype\":" << placed.subtype
                << ",\"script_scale\":" << std::bit_cast<float>(m.scale)
                << ",\"alignment\":" << std::bit_cast<float>(m.alignment)
                << ",\"strength\":" << std::bit_cast<float>(m.strength);
            if (row==2) {
                out << ",\"property20\":" << std::bit_cast<float>(opening_companions.peer20);
                if (opening_link) out << ",\"linked_to\":" << opening_link;
                if (opening_release_request==m.handle) out << ",\"script_release_requested\":true";
                if (opening_home)
                    out << ",\"home_position\":[" << (*opening_home)[0]*(10.f/65536.f) << ",0,"
                        << (*opening_home)[1]*(10.f/65536.f) << ']';
                if (opening_distance)
                    out << ",\"distance_from_home\":" << std::bit_cast<float>(*opening_distance);
                if (opening_companions.peer_weight)
                    out << ",\"action_weight\":" << std::bit_cast<float>(opening_companions.peer_weight);
            }
            out << ",\"action_lists\":";
            if (const auto it=placement105_actions.find(m.handle);it!=placement105_actions.end())
                it->second.write(out);
            else out << "[[],[]]";
            out << ",\"position\":[" << std::bit_cast<float>(placed.x)
                << ',' << std::bit_cast<float>(placed.requested_y)
                << ',' << std::bit_cast<float>(placed.z) << "]}";
        }
        out << ']';
    }
    std::size_t selections_read() const { return click_queries.size(); }
    std::size_t selections_cleared() const { return click_clears.size(); }
    void sample_input(Word selected) {
        require(scene_version==7 && selected<=placed.size() &&
                (!selected || placed_subtype5(placed.at(selected-1).id)),"Invalid selection.");
        require(clicked_at.size()<4096 &&
                clicked_at.emplace(world_tick(),selected ? placed.at(selected-1).id : 0).second,
                "Duplicate input or input budget exceeded.");
    }
    void enable_trace(bool markers=false) { tracing=true; trace_markers=markers; }
    // Explicit per-update snapshots from the input host. A missing row
    // cannot stand for a frame with no selection.
    void bind_clicks(std::istream& source) {
        constexpr std::size_t budget=8192;
        std::string text(budget+1,'\0');
        source.read(text.data(),text.size());
        require(source.eof() && source.gcount()>0 && source.gcount()<=std::streamsize(budget),
                "Missing or oversized click table.");
        const char* p=text.data();
        const auto end=p+source.gcount();
        auto number=[&](char separator) {
            Word result=0;
            const auto part=std::from_chars(p,end,result);
            require(part.ec==std::errc{} && part.ptr!=end && *part.ptr==separator,
                    "Expected update and clicked handle in TSV.");
            p=part.ptr+1;
            return result;
        };
        while (p<end) {
            const Word tick=number('\t'),id=number('\n');
            require(tick && tick<=4096 && id<=limit && clicked_at.size()<512 &&
                    (clicked_at.empty() || clicked_at.rbegin()->first<tick),"Invalid click order or range.");
            clicked_at.emplace(tick,id);
        }
    }
    void bind_draws(std::istream& source) { draw_clock.read(source); }
    void bind_opening(std::istream& source) { draw_clock.read_opening(source); }
    void bind_ci_foundation(std::istream& source) {
        require(scene_version==8 && !abode.id,"CI geometry required before creation.");
        foundation.bind(source);
    }
    void bind_companion_strength(std::istream& source) {
        require(scene_version==8 && draw_clock.measures_opening() && !draw_clock.used,
                "CI strength requires an unused opening clock.");
        strength.bind(source);
    }
    std::optional<Word> opening_activity() const {
        // Only the two measured schedules of type-105 creation are known.
        // Preserve placement order. An incomplete group cannot silently
        // fall back to the no-action control.
        Word group=0;
        if (requested_at || fallback_handle || assigned_handle) {
            if (!assigned_handle || requested_at+1!=3 || records.at(assigned_handle-1).created_at+1!=6)
                return std::nullopt;
            group|=1;
        }
        if (!placement105_classes.empty()) {
            if (placement105_classes!=std::vector<Word>{47,47,12}) return std::nullopt;
            for (const auto& r:records)
                if (r.kind==Kind::placement105 && (r.created_at+1!=7 || r.subtype!=12))
                    return std::nullopt;
            group|=2;
        }
        return group;
    }
    void bind_camera_time(std::istream& source) { flight.read(source); }
    void sample_camera_us(Word delta,Word phase) {
        require(scene_version==7,"Camera timing requires BW.");
        flight.sample_us(scene_update,delta);
        effect.sample(delta);
        if (follow && !follow->stationary) {
            if (follow->sea_moves || (follow->departure[0].active() && follow->departure[1].active())) {
                // Both flights finish during the video. The same dispatch
                // still reads the old pose. Only the next sample sees the end.
                const bool completed=intro.tick && !intro.pending && world_tick()==intro.tick+1 &&
                                     follow->sea_moves==11;
                const auto duration=std::max(follow->departure[0].duration,follow->departure[1].duration);
                follow->advance(scene_update,completed ? duration*1000u : delta,*ground);
            } else if (follow->reset) {
                follow->pose={camera_state[0].value(),camera_state[1].value()};
                CameraFollow::clearance(follow->pose,*ground);
                follow->stationary=true;
            } else follow->sample(motion.at(follow->id),phase/1000,*ground);
        }
    }
    bool can_follow(Word script,Word task,Word id) const {
        if (!ground || !task || !script || follow || !flight.live_step || !flight.finished(scene_update) ||
            camera_owner!=script || dialogue_owner!=script || speed_owner!=script || !camera_pose() ||
            !bw_resident(id) || records[id-1].subtype!=52 || !motion.contains(id)) return false;
        const auto scale=resident_values.find({id,8});
        const auto& walk=motion.at(id);
        return scale!=resident_values.end() && scale->second.bits==std::bit_cast<Word>(.7f) &&
            walk.restarted_at && walk.restarted_at+7==world_tick() && departure_wait(task,walk.restarted_at) &&
            walk.next==7 && walk.path.size()>32 && walk.stride==1966 && walk.alternate_walk;
    }
    void begin_follow(Word id,Word task) {
        follow=CameraFollow{id,task,world_tick(),camera_pose().value()};
        CameraFollow::clearance(follow->pose,*ground);
    }
    bool follow_orbit(Word task,std::vector<Value>& stack) {
        if (!follow || follow->active || follow->task!=task || world_tick()!=follow->issued ||
            stack.size()!=4 || stack[0].type!=2 || stack[1].type!=2 || stack[2].type!=2 ||
            stack[3].type!=6 || stack[3].bits!=1 || stack[1].bits) return false;
        const float radius=std::bit_cast<float>(stack[0].bits),degrees=std::bit_cast<float>(stack[2].bits);
        if ((radius!=3 && radius!=6) || (degrees!=0 && degrees!=22.5f)) return false;
        follow->orbit(motion.at(follow->id).heading,radius,degrees);
        stack.clear();
        return true;
    }
    void describe_follow(std::ostream& out) const {
        if (follow && follow->active)
            out << ",\"camera_follow\":[" << follow->id << ',' << follow->issued << ','
                << (follow->reset ? follow->issued+25 : 0) << ']';
        if (follow && follow->sea_moves)
            out << ",\"shore_camera\":[" << shore->tick << ',' << follow->sea_moves << ']';
        if (follow && follow->departure[0].active() && (follow->sea_moves || follow->departure[1].active()))
            out << ",\"camera_durations_ms\":[" << follow->departure[0].duration
                << ',' << follow->departure[1].duration << ']';
    }
    bool pending_camera_focus() const { return flight.next_position.has_value(); }
    std::optional<std::array<VectorBits,2>> camera_pose() const {
        if (effect.sampled) return effect.pose();
        if (follow) return follow->pose;
        if (!camera_owner || !flight.live_step || !flight.paths[0] || !flight.paths[1])
            return std::nullopt;
        // The VM parks ahead of the next input. Use the last sampled tick,
        // including the start position on the command's own tick.
        std::array<VectorBits,2> pose;
        for (unsigned i=0;i<2;++i) {
            if (*flight.live_step==flight.issued) pose[i]=flight.paths[i]->start;
            else {
                const auto p=flight.sample(*flight.live_step,i);
                if (!p) return std::nullopt;
                pose[i]=*p;
            }
        }
        return pose;
    }
    void bind_transition_time(std::istream& source) { transition_time.read(source); }
    void begin_display(Word duration) { transition_time.begin_display(duration); }
    void sample_display(Word phase) { transition_time.sample(world_tick(),phase); }
    void describe_display(std::ostream& out) const { transition_time.describe(out); }
    float fade_opacity() const { return std::clamp(fade.alpha/255.f,0.f,1.f); }
    void resume_draws(std::istream& world,std::istream& gaps) {
        const auto image=checked_world(world,8,level);
        const auto saved=read_draw_state(image.body());
        draw_clock.read(gaps,saved.state);
        saved_draw=saved;
    }
    const auto& draw_snapshot() const { return saved_draw; }
    bool has_residents() const { return !resident_bindings.empty(); }
    bool restored_resident(Word handle) const {
        return handle && handle<=resident_bindings.size() && resident_bindings[handle-1][0]==handle;
    }
    void resume_residents(std::istream& source,Word ticks) {
        const detail::Diagnostic diag{7,"world"};
        const auto image=checked_world(source,7,level);
        const auto rows=read_residents(image);
        for (const auto& row:rows)
            diag.check(row.stationary(),"resident_action",row.action,"stationary",
                       "This resume path requires stationary residents.");
        diag.check(records.size()==3 && resident_writes.size()==4 && resident_values.size()==4 &&
                   resident_reads==resident_writes && dropped_reads.size()==4 && !has_residents(),
                   "resident_prefix",records.size(),"three","Unmeasured pre-save assignments.");
        diag.expect("resident_rows",rows.size(),records.size(),"Different number of saved residents.");
        diag.expect("resident_clock",scene_update+1,ticks,"Replay did not reach the saved turn.");
        // The setup stopped on the yield, before the next update's handler.
        next_update();
        std::set<Word> ids;
        const auto values=std::move(resident_values);
        resident_values.clear();
        for (Word i=0;i<records.size();++i) {
            const auto& record=records[i];
            const auto handle=i+1;
            const ResidentRecord* match=nullptr;
            auto units=[](Word n){return std::bit_cast<Word>(static_cast<float>(n)*(10.f/65536.f));};
            for (const auto& candidate:rows) {
                if (candidate.subtype!=record.subtype || units(candidate.x)!=record.x ||
                    units(candidate.z)!=record.z) continue;
                diag.check(!match,"resident_match",handle,"unique","Ambiguous saved binding.");
                match=&candidate;
            }
            diag.check(record.kind==Kind::resident && match && ids.insert(match->id).second,
                       "resident_match",handle,"unique","Mismatched resident type or location.");
            const auto& item=*match;
            const auto created=record.created_at+1;
            diag.check(created>=2 && created<=3 && ticks>created && item.elapsed==ticks-created,
                       "resident_elapsed",item.elapsed,"since_creation","Save and resident clocks differ.");
            const auto scale=values.find({handle,8}),age=values.find({handle,16});
            diag.check(scale!=values.end() && scale->second.bits==item.scale && scale->second.update+1==created &&
                       (age!=values.end())==(item.subtype==52),
                       "resident_values",handle,"matching_properties","Resident property mismatch.");
            const auto years=age==values.end()?18u:static_cast<Word>(std::bit_cast<float>(age->second.bits));
            diag.check(item.birth==created-1500u*years && item.age_at(ticks)==years,
                       "resident_birth",handle,"matching_age","Unexpected resident age origin.");
            resident_values[{handle,8}]={item.scale,scene_update};
            if (age!=values.end())
                resident_values[{handle,16}]={std::bit_cast<Word>(float(item.age_at(ticks))),scene_update};
            resident_bindings.push_back({handle,item.id,item.subtype,item.x,item.z,item.scale,item.birth,item.elapsed});
        }
        resident_reads.clear();
        resident_writes.clear();
        dropped_reads.clear();
    }
    // Script slots keep a reference to a declaration. A short-lived stack
    // result alone must never reserve its slot for a later search.
    bool assign_reference(const Value& before,const Value& after) {
        const Word old=before.type==4 ? before.bits : 0;
        const Word value=after.type==4 ? after.bits : 0;
        if (!old && !value) return true;
        if (tracing) {
            if (reference_changes.size()+ending.size()>=4*limit) return false;
            reference_changes.push_back({static_cast<Word>(calls.size()),scene_update+1,old,value});
        }
        if (old==value) {
            if (assigned(value) && assigned_read_at==scene_update && fallback_age()==2)
                assigned_refresh=scene_update;
            return true;
        }
        if (scene_version==7) {
            if (field(old)) {
                auto held=field_references.find(old);
                require(held!=field_references.end() && held->second,"Inconsistent field reference.");
                if (!--held->second) field_references.erase(held);
            }
            if (field(value)) ++field_references[value];
            return true;
        }
        if (scene_version!=8) return true;
        if (town(old) || created_town(old)) {
            auto held=town_references.find(old);
            require(held!=town_references.end() && held->second,"Inconsistent town reference.");
            if (!--held->second) town_references.erase(held);
        }
        if (town(value) || created_town(value)) ++town_references[value];
        auto key=[&](Word id) {
            return id && id<=records.size() ? records[id-1].declaration : 0u;
        };
        if (auto row=key(old)) {
            const auto held=retained_abodes.find(row);
            require(held!=retained_abodes.end() && held->second.id==old && held->second.references,
                    "Inconsistent release of a building reference.");
            if (!--held->second.references) retained_abodes.erase(held);
        }
        if (auto row=key(value)) {
            auto& held=retained_abodes[row];
            require(!held.id || held.id==value,"Conflicting building reference.");
            held.id=value;
            ++held.references;
        }
        return true;
    }
    bool end_local(const Value& value) {
        if (value.type!=4 || !value.bits) return true;
        if (ending.size()+reference_changes.size()>=4*limit) return false;
        ending.push_back(value);
        return true;
    }
    template<class Retained>
    void end_batch(Retained retained) {
        // The last script in this update can still access an object held
        // by a task which just finished. Release locals in completion order.
        if (ending.empty()) return;
        auto expired=std::move(ending);
        ending.clear();
        for (const auto& value:expired)
            require(assign_reference(value,{}),"Exhausted reserved reference trace.");
        // A released field can outlive its script handle. Only recycle the
        // last slot, after all siblings have finished this update. Keep
        // the attachment and release history even when the number is reused.
        const auto last=static_cast<Word>(records.size());
        if (std::none_of(expired.begin(),expired.end(),[&](const auto& v){return v.bits==last;}))
            return;
        if (scene_version==7 && field(last) && !field_owners.contains(last) && !field_references.contains(last))
            records.pop_back();
        else if (scene_version==8 && highlight(last)) {
            // SYS 152 preserves the marker in the world. The numeric
            // script slot can be reused after the last local expires.
            auto& row=highlights.rows.at(records.back().row);
            if (row.scripted && !row.temporary && !row.owner && !retained(last)) {
                row.handle=0;
                records.pop_back();
            }
        }
    }
    bool trace(Word tick,Word task,Word script,Word pc,Word service,const std::vector<Value>& stack) {
        if (!tracing) return true;
        if (calls.size()>=4*limit || recorded+stack.size()>16*limit) return false;
        recorded+=stack.size();
        transitions.push_back({stack,{}});
        calls.push_back({tick,task,script,pc,service});
        return true;
    }
    bool finish_trace(const std::vector<Value>& stack,bool discarded=false) {
        if (!tracing) return true;
        if (recorded+stack.size()>16*limit) return false;
        auto& row=transitions.back();
        recorded+=stack.size();
        row.after=stack;
        row.status=discarded ? "discarded" : "returned";
        return true;
    }
    void bind_level(std::istream& source, Word version, bool scene=false) {
        level=read_level(source,version,scene);
        for (const auto& t:level.towns) {
            if (!t.initial_owner) continue;
            const auto entry=level.initial_belief.find({t.id,*t.initial_owner});
            if (entry==level.initial_belief.end() ||
                level.initial_belief.contains({t.id,1u-*t.initial_owner})) continue;
            Belief initial{{0.5f,0.f},*t.initial_owner};
            initial.value[initial.owner]=entry->second;
            beliefs.emplace(t.id,initial);
        }
    }
    void bind_types(std::istream& source) { bind_feature_types(level,source); }
    void import_flowers(std::istream& source) { flowers.import(source,level); }
    void import_highlights(std::istream& source) {
        std::vector<HighlightRecord> saved;
        read_desires(source,8,level,nullptr,false,nullptr,SavedGroup::mobile,nullptr,nullptr,nullptr,&saved);
        highlights.import(saved,false);
    }
    void identify_types(std::istream& source,bool initial=false) {
        std::vector<StaticState> rows;
        std::vector<HighlightRecord> saved;
        read_desires(source,8,level,nullptr,false,&rows,SavedGroup::identify,nullptr,nullptr,nullptr,
                     initial ? &saved : nullptr,&pier_rows,&ci_buildings);
        if (initial) highlights.import(saved,true);
        // The existing --identify option still binds feature types only.
        for (const auto& row:rows) level.features.at(row.row-1).subtype=row.type;
    }
    bool has_feature_type(Word code) const {
        return std::any_of(level.features.begin(),level.features.end(),
                           [code](const auto& item){return item.subtype==code;});
    }
    void bind_scene(std::istream& editor, std::istream& landscape, Word version) {
        focus=read_focus(editor,version);
        if (version==7) {
            editor.clear();
            editor.seekg(0);
            if (editor) paths=WhalePaths::read(editor);
        }
        ground.emplace(landscape,version);
        scene_version=version;
        day.version=version;
    }
    void set_empty_player(bool absent) { empty_player=true; no_import=absent; }
    void bind_zone(std::string_view name, std::istream& source) {
        const auto key=zone_key(name);
        detail::Diagnostic{7,"zone"}.check(!key.empty(),"zone_name",name.size(),67,
                                            "Expected a simple .exc filename.");
        detail::Diagnostic{7,"zone"}.check(!zones.contains(key),"zone_duplicate",2,1,
                                            "Repeated zone filename.");
        zones.emplace(key,read_zone(source));
    }
    void bind_data(std::string data) { scene_data=std::move(data); }
    bool null_reference() const { return empty_player && player_reads; }
    bool fallback(Word id) const { return id && id==fallback_handle; }
    bool assigned(Word id) const { return id && id==assigned_handle; }
    bool relative_creature(Word id) const { return id && id==relative_handle; }
    bool relative_property(Word key,Word id) const {
        return relative_creature(id) && relative_name && RelativeValues::supports(key);
    }
    void begin_relative_pair(Word key) { relative_pair=key; }
    bool islander(Word id) const { return id && id<=records.size() && records[id-1].kind==Kind::islander; }
    bool relocated(Word id) const { return islander(id) && records[id-1].row!=0; }
    bool ci_feature(Word id) const { return id && id<=records.size() && records[id-1].kind==Kind::ci_feature; }
    bool spawned(Word id) const { return ci_feature(id) && records[id-1].subtype==spawn_subtype; }
    bool stale_feature(Word id) const {
        return ci_feature(id) && scene_update-records[id-1].created_at>(spawned(id)?4u:1u);
    }
    bool rotatable(Word id) const { return ci_feature(id) && records[id-1].subtype==70; }
    bool oriented_feature(Word id) const { return id && id==oriented.handle; }
    bool can_lower_feature(Word id,Word task) const {
        return oriented_feature(id) && task==oriented.owner && !oriented.measured &&
               records[id-1].created_at==scene_update;
    }
    bool animated(Word id) const {
        return id && id<=records.size() && records[id-1].kind==Kind::animated;
    }
    bool point(Word id) const {
        return id && id<=records.size() && records[id-1].kind==Kind::point;
    }
    bool placement(Word id) const {
        return id && id<=records.size() && records[id-1].kind==Kind::placement;
    }
    bool placement105(Word id) const {
        return id && id<=records.size() && records[id-1].kind==Kind::placement105;
    }
    bool transferable_companion(Word id) const {
        if (!placement105(id) || !named_companion(id)) return false;
        const auto& item=records[id-1];
        const auto age=scene_update-item.created_at;
        return placement105_classes.at(item.row)==47 &&
               ((item.subtype==12 && age==1) || (item.subtype==8 && age==2));
    }
    // The name was checked when the caller handed this object to the child.
    // Its later property reads do not extend the general name query window.
    bool can_read_transfer(Word id) const {
        if (!placement105(id)) return false;
        const auto& item=records[id-1];
        const auto age=scene_update-item.created_at;
        return placement105_classes.at(item.row)==47 && item.subtype==8 &&
               (age==3 || age==4);
    }
    void begin_transfer_pair(Word id) { transfer_pair=id; }
    const char* transfer_position(Word id,Word target,const Instruction& op,std::vector<Value>& stack) {
        if (op.type || !can_read_transfer(id) || !marker(target) ||
            std::find(placement105_property32.begin(),placement105_property32.end(),
                      std::array<Word,2>{id,std::bit_cast<Word>(1.f)})==placement105_property32.end())
            return "transfer_position_context";
        const auto& object=records[id-1];
        const auto& point=records[target-1];
        auto vector_at=[&](std::size_t first,const Record& r) {
            return stack[first].type==3 && stack[first+1].type==3 && stack[first+2].type==3 &&
                   stack[first].bits==r.x && stack[first+1].bits==r.requested_y && stack[first+2].bits==r.z;
        };
        if (op.arg==30) {
            if (stack.size()!=5 || stack[0].type!=4 || stack[0].bits!=id || !vector_at(1,point) ||
                stack[4].type!=2 || stack[4].bits) return "transfer_request_arguments";
            if (std::any_of(transfer_requests.begin(),transfer_requests.end(),
                            [id](auto request){return request[0]==id;})) return "transfer_request_repeat";
            // Only dispatch is observed here. The position for this same
            // update still belongs to the source, even at a distant target.
            transfer_requests.push_back({id,target,point.x,point.requested_y,point.z,0});
            stack.clear();
            return nullptr;
        }
        if (op.arg==22)
            return stack.size()==6 && vector_at(0,object) && vector_at(3,point) ?
                   nullptr : "transfer_distance_points";
        if (stack.empty() || stack.back().type!=4) return "transfer_marker";
        if (stack.size()==1 && stack[0].bits==id) return nullptr;
        if (stack.back().bits!=target) return "transfer_marker";
        if (stack.size()==2 && stack[0].type==4 && stack[0].bits==id) return nullptr;
        if (stack.size()==4 && vector_at(0,object)) return nullptr;
        return "transfer_marker";
    }
    const char* transfer_property(Word id,const Instruction& op,std::vector<Value>& stack) {
        if (!can_read_transfer(id) || stack.size()<2 || stack[0].type!=1 ||
            stack[0].bits!=32 || stack[1].type!=4 || stack[1].bits!=id)
            return "transfer_property_target";
        const auto found=std::find_if(placement105_property32.begin(),placement105_property32.end(),
                                     [id](auto pair){return pair[0]==id;});
        const auto one=std::bit_cast<Word>(1.f);
        if (op.arg==19) {
            if (pending_transfer_write!=id || stack.size()!=3 || op.type!=2 || stack[2].type!=2)
                return "transfer_property_pair";
            if (stack[2].bits!=one && stack[2].bits!=0) return "transfer_property_value";
            placement105_property32.push_back({id,stack[2].bits});
            pending_transfer_write.reset();
            stack.clear();
            return nullptr;
        }
        if (pending_transfer_write) return "transfer_property_pair";
        if (transfer_pair==id && op.type==2 && stack.size()==4 && stack[2].type==1 && stack[2].bits==32 &&
            stack[3].type==4 && stack[3].bits==id) {
            if (found!=placement105_property32.end()) return "transfer_property_repeat";
            transfer_pair.reset();
            pending_transfer_write=id;
        } else if (op.type || stack.size()!=2 || transfer_pair) return "transfer_property_pair";
        stack.pop_back();
        stack.back()={2,found==placement105_property32.end() ? one : (*found)[1]};
        return nullptr;
    }
    std::optional<Word> opening_member(Word id) const {
        if (scene_version!=8 || !no_import || scene_update+1!=16 || !placement105(id) ||
            opening_companions.settings!=6 || placement105_names.size()<3 ||
            !draw_clock.companion_origin() || draws.size()!=2 ||
            draws[0]!=std::array<Word,4>{8,35,60,50} || draws[1]!=std::array<Word,4>{8,180,200,190})
            return std::nullopt;
        const auto row=records[id-1].row;
        if (row>=3 || placement105_names[row][0]!=id) return std::nullopt;
        for (std::size_t i=0;i<3;++i) {
            const auto [handle,name]=placement105_names[i];
            const auto& item=records.at(handle-1);
            if (name!=OpeningCompanions::names[i] || item.subtype!=12 || item.row!=i ||
                item.created_at+1!=7 || placement105_classes.at(i)!=(i==2 ? 12u : 47u))
                return std::nullopt;
        }
        return row;
    }
    // Retain the source of each placement. A different marker at the
    // same coordinates cannot substitute for the original reference.
    std::optional<std::array<Word,5>> opening_start_handles(Word owner) const {
        if (!owner || owner!=opening_starter || opening_companions.peer_weight!=std::bit_cast<Word>(10.f)) return std::nullopt;
        std::array<Word,5> result{};
        for (Word i=0;i<3;++i) {
            const auto& member=opening_companions.members[i];
            const Word source=opening_markers[i];
            if (member.actions!=3 || opening_member(member.handle)!=i || !marker(source) ||
                records.at(source-1).created_at+1!=7) return std::nullopt;
            result[i]=member.handle;
            if (i<2) result[3+i]=source;
        }
        if (result[3]==result[4] || opening_markers[2]==result[3] || opening_markers[2]==result[4])
            return std::nullopt;
        return result;
    }
    // 569-571 show the same t16 reads after the call. The link survives
    // in the third member's record and the world, in separate ID spaces.
    // Later growth and changes in strength have not been calibrated.
    const char* link_opening(Word owner,std::vector<Value>& stack) {
        const auto handles=opening_start_handles(owner);
        if (!handles || opening_link) return "opening_link_context";
        if (stack.size()!=2 || stack[0].type!=4 || stack[1].type!=4 ||
            stack[0].bits!=(*handles)[2] ||
            (stack[1].bits!=(*handles)[0] && stack[1].bits!=(*handles)[1]))
            return "opening_link_arguments";
        opening_link=stack[1].bits;
        stack.clear();
        return nullptr;
    }
    // SYS216 in the linked opening receives the preceding marker query
    // intact. The saved home is a fixed X/Z pair at zero altitude. It
    // does not change the position returned by SYS20 on the companion.
    std::optional<std::array<Word,2>> home_point(Word owner,Word source,const std::vector<Value>& stack) const {
        const auto handles=opening_start_handles(owner);
        if (!handles || opening_link!=(*handles)[1] || opening_home || !marker(source) ||
            std::find(opening_markers.begin(),opening_markers.end(),source)!=opening_markers.end() ||
            stack.size()!=4 || stack[0].type!=4 || stack[0].bits!=(*handles)[2]) return std::nullopt;
        const auto& item=records.at(source-1);
        if (item.created_at+1!=7 || stack[1].type!=3 || stack[2].type!=3 || stack[3].type!=3 ||
            stack[1].bits!=item.x || stack[2].bits!=item.requested_y || stack[3].bits!=item.z)
            return std::nullopt;
        const auto x=std::bit_cast<float>(item.x), z=std::bit_cast<float>(item.z);
        if (!(x>=0 && x<=4096 && z>=0 && z<=4096)) return std::nullopt;
        return std::array<Word,2>{fixed(x),fixed(z)};
    }
    void set_opening_home(std::array<Word,2> point) { opening_home=point; }
    bool set_opening_distance(Word owner,const std::vector<Value>& stack) {
        const auto handles=opening_start_handles(owner);
        if (!handles || !opening_home || opening_distance || stack.size()!=2 ||
            stack[0].type!=4 || stack[0].bits!=(*handles)[2] || stack[1].type!=2 ||
            (stack[1].bits!=std::bit_cast<Word>(350.f) && stack[1].bits!=std::bit_cast<Word>(137.75f)))
            return false;
        opening_distance=std::bit_cast<Word>(std::trunc(std::bit_cast<float>(stack[1].bits)));
        return true;
    }
    bool can_read_home_position(Word owner,Word id,bool after_distance) const {
        return opening_home && opening_distance.has_value()==after_distance &&
               owner==opening_starter && opening_companions.members[2].handle==id && opening_member(id)==2;
    }
    bool can_start_home_worker(Word owner,Word id) const {
        return !opening_release_request && opening_distance==std::bit_cast<Word>(350.f) &&
               can_read_home_position(owner,id,true);
    }
    // SYS152 is an explicit release request. The script reference is
    // retained by the child. No post-release movement is inferred.
    bool request_opening_release(Word owner,Word id) {
        if (!can_start_home_worker(owner,id)) return false;
        opening_release_request=id;
        return true;
    }
    std::optional<Word> opening_write(Word key,Word id) const {
        const auto row=opening_member(id);
        return row ? opening_companions.expected(*row,key) : std::nullopt;
    }
    void begin_opening_write(Word id) { opening_companions.paired=id; }
    std::optional<Word> companion_scalar(Word id) const {
        if (!placement105(id)) return std::nullopt;
        const auto& record=records[id-1];
        const auto age=scene_update-record.created_at;
        const auto first=record.subtype==12 ? 3u : 2u;
        // A live read still returns the override three updates later. The
        // corresponding closed records retain the original value.
        if (age<first || age>first+3) return std::nullopt;
        for (const auto& pair:placement105_property8)
            if (pair[0]==id) {
                if (pair[1]==std::bit_cast<Word>(1.f) && age!=first) return std::nullopt;
                return pair[1];
            }
        if (age!=first || !named_companion(id)) return std::nullopt;
        switch (record.subtype) {
        case 8: return std::bit_cast<Word>(.28f);
        case 12: return std::bit_cast<Word>(.2f);
        case 16: return std::bit_cast<Word>(.25f);
        default: return std::nullopt;
        }
    }
    bool named_companion(Word id) const {
        if (relative_creature(id))
            return relative_name && scene_update-records.at(id-1).created_at<=1;
        return placement105(id) && scene_update-records[id-1].created_at<=(records[id-1].subtype==12?10u:2u) &&
            std::any_of(placement105_names.begin(),placement105_names.end(),
                        [id](auto entry){return entry[0]==id;});
    }
    bool flower(Word id) const {
        return id && id<=records.size() && records[id-1].kind==Kind::flower;
    }
    bool highlight(Word id) const {
        return id && id<=records.size() && records[id-1].kind==Kind::highlight &&
               !highlights.rows.at(records[id-1].row).removed;
    }
    void finish_task(Word id,const std::vector<Value>& globals) {
        if (scene_version==7 && !highlights.rows.empty()) {
            for (const auto& value:globals) if (value.type==4 && highlight(value.bits)) {
                auto& row=highlights.rows.at(records[value.bits-1].row);
                if (row.owner==id) row.temporary=false;
            }
        }
        highlights.finish(id);
    }
    bool prepare_links(const std::vector<Value>& args,Word task,bool attach,bool control) {
        if (scene_version!=8 || !ground || args.size()!=12 || created_towns.size()!=2 ||
            !abode.town || abode.task+1!=task || abode.town!=created_towns[1].handle ||
            args[10].type!=4 || args[10].bits!=created_towns[0].handle ||
            !town_references.contains(args[10].bits)) return false;
        const auto& target=records.at(args[10].bits-1);
        const auto& site=records.at(abode.id-1);
        if (scene_update-target.created_at!=1 || site.created_at!=scene_update) return false;
        std::array<VectorBits,10> points{};
        for (unsigned i=0;i<10;++i) {
            if (args[i].type!=4 || !marker(args[i].bits)) return false;
            const auto& m=records.at(args[i].bits-1);
            if (scene_update-m.created_at!=10 ||
                std::hypot(std::bit_cast<float>(site.x)-std::bit_cast<float>(m.x),
                           std::bit_cast<float>(site.z)-std::bit_cast<float>(m.z))<=10.01f)
                return false;
            points[i]={m.x,m.requested_y,m.z};
        }
        CiTownLinks plan;
        if (links.owner || !plan.prepare(level,ci_buildings,*ground,points,args[10].bits,target.town_id,
                                         task,scene_update,attach)) return false;
        for (const auto& r:plan.rows) if (retained_abodes.contains(r.declaration)) return false;
        plan.control=control;
        links=plan;
        return true;
    }
    bool link_result(Word task,Word id,bool attached) const {
        return links.owner==task && links.tick==scene_update && links.count &&
               links.rows[links.count-1].attached==attached &&
               (attached ? links.town : links.rows[links.count-1].handle)==id;
    }
    bool membership_result(Word task,Word id) const {
        return links.complete() && links.owner==task && id==(links.write ? links.rows.back().handle : 0);
    }
    Word retry_group() const {
        const auto& m=opening_companions.members;
        const Word turn=scene_update+1;
        if (scene_version!=8 || (turn!=18 && turn!=19) || !no_import || !ground ||
            !abode.id || !abode.town || !town_references.contains(abode.town) || !abode_height ||
            abode.wood_pile || abode.health!=std::bit_cast<Word>(.3f) ||
            links.owner!=abode.task+1 || !links.write || links.control || !links.complete() ||
            links.tick!=16 || !site_action.waiting(links.owner+2,m[0].handle,abode.id,17) ||
            !scratch_action.waiting(links.owner+3,m[1].handle,m[1].handle,17) ||
            !named_pending(links.owner+5,named_marker,named_action.timer,turn) ||
            !widescreen_task || source_age_at_wide!=2 || !dialogue_owner || dialogue_owner!=camera_owner ||
            camera_owner!=speed_owner || opening_release_request!=m[2].handle || opening_link!=m[1].handle)
            return 0;
        return abode.task;
    }
    bool offset_ready(Word task) const {
        const auto first=retry_group();
        return first && scene_update+1==18 && task==first+8 && named_action.repeated==1 && offset_objects.empty();
    }
    bool offset_result(Word task,Word id,Word index) const {
        if (!id || index>=4 || index+1!=offset_objects.size()) return false;
        const auto& item=offset_objects.back();
        return item.owner==task && item.created==scene_update && item.handle==id;
    }
    bool paired_abode_wait(Word task) const {
        return task==abode.task && links.control && links.complete() && links.owner==task+1 && scene_update-links.tick==10;
    }
    bool prepare_buildings(Word marker_id,const std::array<Word,3>& ids,
                           const std::array<Word,3>& first,Word task,bool write) {
        if (scene_version!=8 || !ground || !marker(marker_id)) return false;
        std::array<Word,3> declarations{};
        for (unsigned i=0;i<ids.size();++i) {
            if (!building(ids[i])) return false;
            const auto key=records[ids[i]-1].declaration;
            const auto held=retained_abodes.find(key);
            if (!key || held==retained_abodes.end() || held->second.id!=ids[i]) return false;
            declarations[i]=key;
        }
        const auto& m=records[marker_id-1];
        return ci_buildings.prepare(level,*ground,declarations,ids,first,
                                    {m.x,m.requested_y,m.z},task,scene_update,write);
    }
    bool isle_result(Word id,LocalQuery kind) const {
        return id && ci_buildings.rows[kind==LocalQuery::stadium?0:4].id==id;
    }
    bool pier(Word id) const {
        return id && id<=records.size() && records[id-1].kind==Kind::pier;
    }
    bool direct_handle(Word id) const { return animated(id) || point(id) || placement(id) || pier(id); }
    std::size_t pier_count() const { return pier_protections.size(); }
    Word pier_row(float x,float z) const {
        if (pier_rows.size()!=6 || !(x>0 && x<4096 && z>0 && z<4096)) return 0;
        Word row=0;
        for (std::size_t i=0;i<level.features.size();++i) {
            const auto& item=level.features[i];
            const auto d=std::hypot(double(x)-item.x,double(z)-item.z);
            if (d>30.01) continue;
            // Measured horizontal separations are 6.266 to 11.279.
            // No boundary cases, additional candidates or scaled piers.
            if (row || d<6.26 || d>11.28 || !pier_rows.contains(i+1)) return 0;
            row=static_cast<Word>(i+1);
        }
        return row;
    }
    bool indexed(Word id) const {
        return point(id) && (records[id-1].subtype==43 || records[id-1].subtype==44);
    }
    bool local_slot_available(Word before,LocalQuery query) const {
        if (query==LocalQuery::pier)
            return scene_version==8 && pier_count()<6 && pier_changes.size()==pier_count() &&
                   (!pier_count() ? !before : before && before==pier_changes.back()[1] &&
                    pier_protections.back()[2] && pier_protections.back()[3]);
        if (query==LocalQuery::create_town || query==LocalQuery::companion || query==LocalQuery::town_id || query==LocalQuery::islander ||
            query==LocalQuery::ci_feature || query==LocalQuery::highlight)
            return scene_version==8 && !before;
        if (query==LocalQuery::marker_placement) return scene_version==8 && !before;
        if (query==LocalQuery::placement)
            return scene_version==8 && placement_changes.size()<11 &&
                   (placement_changes.empty() ? !before : before && before==placement_changes.back()[1]);
        if (query==LocalQuery::indexed) return scene_version==8 && !before && array_changes.size()<10;
        if (query==LocalQuery::radius) return scene_version==8 && !before && radius_changes.empty();
        const bool direct=query==LocalQuery::point;
        const auto& changes=direct?point_changes:local_changes;
        return scene_version==8 && changes.size()<(direct?32u:7u) &&
               (changes.empty() ? !before : before && before==changes.back()[1]);
    }
    void change_local(Word before,Word after) {
        if (pier(after?after:before)) {
            pier_changes.push_back({before,after});
            return;
        }
        if (placement(after?after:before)) {
            placement_changes.push_back({before,after});
            return;
        }
        if (indexed(after?after:before)) {
            array_changes.push_back({before,after});
            return;
        }
        if (point(after?after:before)) {
            const auto code=records.at((after?after:before)-1).subtype;
            (code==89?radius_changes:point_changes).push_back({before,after});
            return;
        }
        local_changes.push_back({before,after});
        if (after) local_rows.push_back(records.at(after-1).row);
    }
    bool nearby(Word id) const {
        if (!id || id>records.size()) return false;
        const auto kind=records[id-1].kind;
        return kind==Kind::near_abode || kind==Kind::near_static || kind==Kind::animated ||
               kind==Kind::point || kind==Kind::placement;
    }
    bool stage_key(Word key) const {
        return actions.size()==ActionLists::capacity && (key==1 || key==4 || key==32 || key==35);
    }
    static Word initial_stage_bits(Word key) {
        return std::bit_cast<Word>((key==1 || key==32) ? 1.f : 0.f);
    }
    Word fallback_age() const { return scene_update-records.at(fallback_handle-1).created_at; }
    bool fallback_expired() const { return fallback_age()>(released ? 9u : 4u); }
    Word stage_read(Word key,Word value) const {
        // A measured delta in binary32 units near 1.0, restricted to this
        // initial setting and the first nine updates after release.
        if (released && key==20) return value+27*fallback_age();
        if (released && key==32) return value-1302*fallback_age();
        return value;
    }
    void bind_world(std::istream& source, Word version) {
        desires=read_desires(source,version,level,(ground || version==8)?&restored:nullptr,version==7);
        if (restored.help) help=Property{*restored.help,scene_update};
        bookmark_visible=restored.bookmarks;
        active_zone=restored.zone;
        day=restored.day;
        if (restored.mobile) {
            mobile_settings[0]=(*restored.mobile&32)==0;
            mobile_settings[1]=(*restored.mobile&16)==0;
        }
        world_fields=true;
        waits_enabled=true;
    }
    bool has_fields() const { return world_fields; }
    bool pending_static() const { return static_commands.size()%3!=0; }
    bool marker(Word id) const {
        return id && id<=records.size() && records[id-1].kind==Kind::marker;
    }
    bool scaled_object(Word id) const {
        return id && id<=records.size() && records[id-1].kind==Kind::scaled;
    }
    bool is_placed(Word id) const {
        return scene_version==7 && id && id<=records.size() && records[id-1].kind==Kind::placed;
    }
    bool placed_subtype5(Word id) const {
        return is_placed(id) && records[id-1].subtype==5;
    }
    // A failed zero-distance test can make progress only if the
    // resident has a planned step left on its route to this point.
    bool approaching(Word id,const VectorBits& point) const {
        const auto move=motion.find(id);
        if (scene_version!=7 || move==motion.end() || !resident_moving(id))
            return false;
        const auto& end=move->second.path.back();
        const auto x=std::bit_cast<float>(point[0]),z=std::bit_cast<float>(point[2]);
        return x>=0 && x<=4096 && z>=0 && z<=4096 && end.x==fixed(x) && end.z==fixed(z) &&
               end.height==point[1];
    }
    bool approaching_marker(Word id,Word goal) const {
        if (!marker(goal)) return false;
        const auto& mark=records[goal-1];
        return approaching(id,{mark.x,mark.requested_y,mark.z});
    }
    bool has_departures() const {
        return std::any_of(motion.begin(),motion.end(),[](const auto& pair) {
            return pair.second.restarted_at!=0;
        });
    }
    // Keep the walk code distinct from stationary SYS20 requests. SYS68
    // copies the destination for action 379, including after arrival.
    bool has_fast_redirect() const {
        return std::any_of(motion.begin(),motion.end(),[](const auto& pair) {
            return pair.second.fast_redirect();
        });
    }
    void describe_departures(std::ostream& out,bool old_redirect=false) const {
        bool comma=false;
        for (const auto& [id,walk]:motion) {
            if (!walk.restarted_at) continue;
            const auto& target=walk.path.back();
            const bool copied=walk.alternate_walk || walk.copied_target;
            out << (comma?",[":"[") << walk.restarted_at << ',' << id << ',' << walk.walk_action(old_redirect)
                << ',' << (copied ? target.x : 0) << ',' << (copied ? target.z : 0)
                << ',' << walk.next << ']';
            comma=true;
        }
    }
    bool listener_replacement(Word task,Word id,Word clip) const {
        const auto found=stationary_animation.find(id);
        if (found==stationary_animation.end() || resident_moving(id)) return false;
        const auto& prior=resident_animations[found->second];
        return prior[0]==world_tick() && prior[1]==task && prior[4]==1 &&
               ((prior[3]==224 && clip==393) || (prior[3]==223 && clip==392));
    }
    bool listener_reply(Word task,Word id,Word clip,Word repeats) const {
        const auto found=stationary_animation.find(id);
        if (found==stationary_animation.end() || resident_moving(id) ||
            records[id-1].subtype!=49 || clip!=207 || repeats!=1) return false;
        const auto& prior=resident_animations[found->second];
        const auto n=resident_animations.size();
        if (n<2 || resident_animations[n-1][2]==id || world_tick()!=prior[0]+41) return false;
        return prior[1]==task && prior[3]==393 && prior[4]==~Word{} &&
            departure_wait(task,prior[0]) && resident_animations.back()==std::array<Word,5>{
                prior[0]+37,task,resident_animations[n-2][2],210,2};
    }
    // BW state 200 starts a script animation request. A later request
    // replaces the earlier one even when its duration is not known.
    const char* request_animation(Word task,Word id,Word clip,Word repeats) {
        if (!task || !waits_enabled || !ground || has_residents() ||
            !bw_resident(id) || !clip || !repeats) return "resident_animation_context";
        if (resident_animations.size()>=limit) return "resident_animation_budget";
        if (effect.hand_cut && intro.task==task && shore && landing) {
            if (resident_moving(id)) return "intro_hand_motion";
            if (hand_cut(task) && repeats==~Word{} && intro_clip(task,id,clip))
                hand_stage=HandStage::thrown;
            else if (repeats==1 && hand_age(task,18) && hand_stage==HandStage::ready &&
                     id==shore->id && clip==307) hand_stage=HandStage::landed;
            else if (repeats==1 && closeup(task) && follow && follow->sea_moves==18 &&
                     id==landing->ids[1] && clip==397) hand_stage=HandStage::thanked;
            else if (repeats==1 && hand_age(task,38) && hand_stage==HandStage::thanked &&
                     id==landing->ids[0] && clip==340) hand_stage=HandStage::gathering;
            else if (repeats==1 && clip==279 && hug_tick) {
                if (world_tick()==hug_tick && id==shore->id && hand_stage==HandStage::boy_ready)
                    hand_stage=HandStage::boy_hug;
                else if (world_tick()==hug_tick && id==landing->ids[1] && hand_stage==HandStage::boy_hug)
                    hand_stage=HandStage::pair_hug;
                else if (world_tick()==hug_tick+3 && id==landing->ids[0] && hand_stage==HandStage::pair_hug)
                    hand_stage=HandStage::all_hug;
                else return "intro_hug_order";
            } else if (repeats==~Word{} && closing_clip(task,id,clip)) {
                hand_stage=clip==397 ? HandStage::second_loop :
                           clip==398 ? HandStage::first_loop : HandStage::complete;
            } else return "intro_hand_gesture";
            stationary_animation[id]=resident_animations.size();
            resident_animations.push_back({world_tick(),task,id,clip,repeats});
            return nullptr;
        }
        if (after_intro(task)) {
            if (repeats!=~Word{} || !intro_clip(task,id,clip)) return "intro_loop";
            stationary_animation[id]=resident_animations.size();
            resident_animations.push_back({world_tick(),task,id,clip,repeats});
            intro.stage=intro.stage==Intro::boy_loop ? Intro::second_position :
                        intro.stage==Intro::second_loop ? Intro::boy_focus : Intro::special;
            return nullptr;
        }
        const auto subtype=records[id-1].subtype;
        const auto mode=detail_phase.find(id);
        const bool speaker=subtype==52 && clip==407 && repeats==1 &&
            mode!=detail_phase.end() && mode->second==DetailPhase::enabled9;
        const bool replacement=(repeats==~Word{} || repeats==1) && listener_replacement(task,id,clip);
        const bool coast=shore_loop(task,id,clip) && repeats==~Word{};
        if (shore && shore->id==id && !coast) return "resident_animation_context";
        if (repeats==~Word{} && !replacement && !coast) return "resident_animation_context";
        if (coast) shore->playing=true;
        const bool greet=greeting_clip(task,id,clip,repeats);
        if (greeted(id) && !greet) return "listener_greeting_context";
        if (greet) ++greeting->stage;
        if (coast || greet || replacement || listener_reply(task,id,clip,repeats) || (!resident_moving(id) && repeats<=2 &&
            ((subtype==49 && clip==224) || (subtype==53 && clip==223) || speaker)))
            stationary_animation[id]=resident_animations.size();
        else
            stationary_animation.erase(id);
        resident_animations.push_back({world_tick(),task,id,clip,repeats});
        return nullptr;
    }
    const char* played(Word task,Value& subject) {
        const auto id=subject.bits;
        if (!task || subject.type!=4 || !bw_resident(id)) return "resident_played_target";
        const auto found=stationary_animation.find(id);
        if (found==stationary_animation.end() || resident_moving(id)) return "resident_played_context";
        const auto& order=resident_animations[found->second];
        if (order[1]!=task || order[0]>world_tick()) return "resident_played_context";
        if (resident_played.size()>=limit) return "resident_played_budget";
        if (effect.hand_cut && order[0]>=effect.hand_cut) {
            // Each threshold is the first positive SYS64 response to a
            // single request. A later clip cancels the previous one.
            const Word duration=order[3]==307 ? 50 : order[3]==397 ? 44 : order[3]==340 ? 35 :
                                order[3]==279 ? 36 : 0;
            if (task!=intro.task || order[4]!=1 || !duration) return "intro_hand_duration_required";
            const Word done=world_tick()-order[0]>=duration;
            resident_played.push_back({world_tick(),task,id,order[3],done});
            subject={6,done};
            subject.animation_status=true;
            return nullptr;
        }
        // The two four-repeat gestures were still active at the last
        // sampled query. Do not infer completion from an unrelated clip.
        if (order[3]==334 || order[3]==335) {
            if (!greeting || order[4]!=4 || world_tick()>greeting->tick+46)
                return "listener_gesture_age";
            resident_played.push_back({world_tick(),task,id,order[3],0});
            subject={6,0};
            subject.animation_status=true;
            return nullptr;
        }
        // One measured speaker gesture and two stationary listener cycles.
        const Word duration=order[3]==407 ? 15 : order[3]==393 ? 45 : order[3]==392 ? 40 :
                            order[3]==207 ? 18 : 53;
        const Word age=world_tick()-order[0];
        if ((order[3]==393 || order[3]==392 || order[3]==390) && age>=96) return "resident_loop_unverified";
        const Word done=order[4]!=~Word{} && age>=duration*order[4];
        resident_played.push_back({world_tick(),task,id,order[3],done});
        subject={6,done};
        subject.animation_status=true;
        return nullptr;
    }
    // After both first hugs complete, SYS5 supplies the eye that was
    // sampled before this dispatch. Zero is reserved for that camera
    // target and cannot be resolved as a resident.
    const char* face_intro_camera(Word task,Word id,std::vector<Value>& stack) {
        if (task!=intro.task || !hug_tick || world_tick()!=hug_tick+36 || !shore || !landing ||
            !follow || follow->task!=task || follow->sea_moves!=18 || !bw_resident(id) ||
            resident_moving(id) || resident_played.size()<2) return "resident_focus_context";
        const bool second=hand_stage==HandStage::all_hug;
        const bool first=hand_stage==HandStage::second_looking;
        const auto n=resident_played.size();
        if ((!first && !second && hand_stage!=HandStage::first_looking) ||
            id!=(second ? landing->ids[0] : first ? landing->ids[1] : shore->id) ||
            resident_played[n-2]!=std::array<Word,5>{world_tick(),task,shore->id,279,1} ||
            resident_played[n-1]!=std::array<Word,5>{world_tick(),task,landing->ids[1],279,1})
            return "intro_camera_order";
        if (const auto failure=orient_resident(task,id,0,follow->pose[0],stack)) return failure;
        hand_stage=second ? HandStage::second_looking : first ? HandStage::first_looking : HandStage::boy_looking;
        return nullptr;
    }
    const char* orient_resident(Word task,Word id,Word target,const VectorBits& point,std::vector<Value>& stack) {
        const auto& origin=records[id-1];
        if (stack.size()!=4 || stack[0].type!=4 || stack[0].bits!=id ||
            stack[1].type!=3 || stack[2].type!=3 || stack[3].type!=3 ||
            stack[1].bits!=point[0] || stack[2].bits!=point[1] || stack[3].bits!=point[2])
            return "resident_focus_point";
        const float dx=std::bit_cast<float>(point[0])-std::bit_cast<float>(origin.x);
        const float dz=std::bit_cast<float>(point[2])-std::bit_cast<float>(origin.z);
        const auto angle=focus_direction(dx,dz);
        if (!angle) return "resident_focus_coincident";
        if (resident_focus.size()>=limit) return "resident_focus_budget";
        const float yaw=std::bit_cast<float>(*angle);
        const Word heading=Word(yaw*(1024.f/std::numbers::pi_v<float>)) & 2047u;
        resident_focus.push_back({world_tick(),task,id,target,yaw,heading,resident_moving(id)});
        if (shore && shore->id==id) {
            shore->target=target;
            shore->yaw=yaw;
        }
        stack.clear();
        return nullptr;
    }
    // Keep the command at its actual issue time. Setting a resident's
    // bearing does not complete, restart or retarget its walking order.
    const char* face_resident(Word task,Word id,Word target,std::vector<Value>& stack) {
        if (!task || !waits_enabled || !ground || has_residents() ||
            !bw_resident(id)) return "resident_focus_target";
        const bool coast=shore && shore->id==id;
        const bool arranged=after_intro(task);
        const bool returning=hand_cut(task);
        const bool hugging=task==intro.task && hand_stage==HandStage::gathering &&
            !speech_commands.empty() && speech_commands.back()==std::array<Word,5>{world_tick(),task,4422,7,68};
        const bool closing=task==intro.task && hug_tick && world_tick()==hug_tick+36 &&
                           hand_stage==HandStage::first_loop;
        if (closing) {
            if (!landing || !shore || id!=landing->ids[0] || target!=shore->id) return "intro_closing_focus";
        } else if (hugging) {
            if (!landing || !shore || hug_tick || id!=shore->id || target!=landing->ids[1])
                return "intro_hug_focus";
        } else if (returning) {
            if (!landing || !shore || !bw_resident(target)) return "intro_hand_focus";
            const bool boy=hand_stage==HandStage::morning;
            const bool second=hand_stage==HandStage::boy_faced;
            if ((!boy && !second && hand_stage!=HandStage::second_faced) ||
                id!=(boy ? shore->id : landing->ids[second ? 0 : 1]) ||
                target!=(boy ? landing->ids[1] : shore->id)) return "intro_hand_focus";
        } else if (arranged) {
            if (!landing || !shore || !bw_resident(target)) return "intro_focus";
            const bool opposite=intro.stage==Intro::boy_focus;
            const bool second=intro.stage==Intro::second_focus;
            if ((!opposite && !second && intro.stage!=Intro::first_focus) ||
                id!=(opposite ? shore->id : landing->ids[second ? 0 : 1]) ||
                target!=(opposite ? landing->ids[0] : shore->id)) return "intro_focus";
        } else if (greeted(id) && (greeting->stage<2 || greeting->stage>=4 ||
            task!=greeting->task || greeting->tick!=world_tick() ||
            id!=landing->ids[greeting->stage-2] || target!=shore->id)) return "listener_focus";
        if (coast && !arranged && !returning && !hugging) {
            if (shore->task!=task || shore->tick!=world_tick() || shore->target || !marker(target))
                return "resident_shore_focus";
            const auto& mark=records[target-1];
            if (!paths.accepts(21,{mark.x,mark.requested_y,mark.z})) return "resident_shore_marker";
        } else if (!bw_resident(target)) return "resident_focus_target";
        const auto& point=records[target-1];
        if (const auto failure=orient_resident(task,id,target,{point.x,point.requested_y,point.z},stack))
            return failure;
        if (closing) hand_stage=HandStage::facing_boy;
        else if (hugging) {
            hug_tick=world_tick();
            hand_stage=HandStage::boy_ready;
        } else if (returning)
            hand_stage=coast ? HandStage::boy_faced :
                       hand_stage==HandStage::boy_faced ? HandStage::second_faced : HandStage::ready;
        else if (arranged)
            intro.stage=coast ? Intro::first_position :
                        intro.stage==Intro::second_focus ? Intro::second_loop : Intro::first_loop;
        else if (greeted(id)) ++greeting->stage;
        return nullptr;
    }
    // BW marker worker only. The caller verifies the live countdown and
    // which of its six marker arguments supplied the position. No lookup
    // is complete if the level also declared unindexed type 8/5 objects.
    const char* placed_near(const Instruction& op,std::vector<Value>& stack,Word center,Word checked) {
        const bool search=op.arg==51;
        if (scene_version!=7 || !ground || !waits_enabled || world_fields || !marker(center) ||
            op.mode || op.type || (!search && op.arg!=24) || stack.size()!=(search ? 7u : 4u))
            return "placed_near_context";
        const auto& source=records[center-1];
        const auto* point=stack.data()+(search ? 2 : 1);
        if (point[0].type!=3 || point[1].type!=3 || point[2].type!=3 ||
            point[0].bits!=source.x || point[1].bits!=source.requested_y || point[2].bits!=source.z)
            return "placed_near_marker";
        const float x=std::bit_cast<float>(source.x),z=std::bit_cast<float>(source.z);
        const Word a=fixed(x),b=fixed(z);
        if (search) {
            if (stack[0].type!=1 || stack[0].bits!=8 || stack[1].type!=1 || stack[1].bits!=5 ||
                stack[5].type!=2 || stack[5].bits!=std::bit_cast<Word>(2.5f) ||
                stack[6].type!=6 || stack[6].bits) return "placed_near_arguments";
            if (level.initial_mobile5) return "placed_near_initial";
            // The integer distance uses the same quantized reciprocal as
            // the planar helper. Work in whole map units, where every
            // nonzero component exceeds its sub-unit cutoff. Scaling both
            // axes by a power of two preserves the significand.
            const Word radius=fixed(std::bit_cast<float>(stack[5].bits));
            Word best=radius,id=0;
            bool tied=false;
            for (const auto& item:placed) {
                if (item.subtype!=5) continue;
                const auto dx=std::int32_t(item.x)-std::int32_t(a);
                const auto dz=std::int32_t(item.z)-std::int32_t(b);
                const Word distance=static_cast<Word>(ci_planar_distance(float(dx),float(dz)));
                if (distance>best) continue;
                if (distance==best && id) {
                    tied=true;
                    continue;
                }
                best=distance;
                id=item.id;
                tied=false;
            }
            if (tied) return "placed_near_tie";
            stack.assign(1,Value{4,id,false,false,!id});
            return nullptr;
        }
        if (stack[0].type!=4 || stack[0].bits!=checked || !placed_subtype5(checked))
            return "placed_move_target";
        // SET_POSITION keeps the handle and clears the altitude above
        // terrain for a non-marker. All aliases, including input and
        // attached effects, must continue to refer to this same instance.
        auto& dst=records[checked-1];
        auto& item=placed.at(dst.row);
        dst.x=horizontal(x);
        dst.z=horizontal(z);
        dst.requested_y=std::bit_cast<Word>(ground->height(a,b));
        item.x=a;
        item.z=b;
        item.offset=0;
        stack.clear();
        return nullptr;
    }
    bool field(Word id) const {
        return id && id<=records.size() && records[id-1].kind==Kind::influence &&
               records[id-1].subtype==14;
    }
    bool stale_ci_field(Word id) const {
        return scene_version==8 && field(id) && scene_update-records[id-1].created_at>1;
    }
    bool created_town(Word id) const {
        return id && id<=records.size() && records[id-1].kind==Kind::script_town;
    }
    bool town_arguments(Word task,const std::vector<Value>& v,Word first_marker) const {
        if (created_towns.size()!=2 || v.size()!=(first_marker ? 11u : 2u)) return false;
        const auto& t=created_towns[first_marker ? 0 : 1];
        const auto& r=records.at(t.handle-1);
        if (task!=t.task || r.created_at!=scene_update || v.back().type!=4 || v.back().bits!=t.handle ||
            !town_references.contains(t.handle)) return false;
        for (std::size_t i=0;i+1<v.size();++i) {
            if (v[i].type!=4 || !marker(v[i].bits) || v[i].bits==first_marker) return false;
            const auto& m=records.at(v[i].bits-1);
            if (scene_update-m.created_at!=9 || (!i &&
                (horizontal(std::bit_cast<float>(m.x))!=r.x || horizontal(std::bit_cast<float>(m.z))!=r.z)))
                return false;
            for (std::size_t j=0;j<i;++j) if (v[j].bits==v[i].bits) return false;
        }
        return true;
    }
    bool abode_source(Word marker_id,Word local_town,Word destination,bool alternate) const {
        if (scene_version!=8 || !ground || !marker(marker_id) || abode.id || created_towns.size()!=2 ||
            local_town!=created_towns[1].handle || destination!=created_towns[unsigned(!alternate)].handle ||
            !town_references.contains(local_town) || !town_references.contains(destination)) return false;
        const auto& m=records.at(marker_id-1);
        const auto& t=records.at(local_town-1);
        return scene_update-t.created_at==1 && scene_update-m.created_at==10 &&
            horizontal(std::bit_cast<float>(m.x))==t.x && horizontal(std::bit_cast<float>(m.z))==t.z;
    }
    bool new_abode(Word task,Word id) const {
        return id && id==abode.id && task==abode.task && !abode.town &&
               records.at(id-1).created_at==scene_update;
    }
    // The t16 arguments were checked before the fork. Match each child to
    // its actual retained objects after the yield, including the independent
    // marker and the discriminator on the two calls of the shared script.
    bool opening_observer(Word role,const std::vector<Value>& v) const {
        if (scene_version!=8 || scene_update+1!=17 || !no_import || !opening_starter ||
            !opening_home || opening_distance!=std::bit_cast<Word>(350.f) ||
            !opening_release_request || role<1 || role>3 || v.size()!=(role==1?3u:10u)) return false;
        const auto& m=opening_companions.members;
        if (opening_link!=m[1].handle || opening_release_request!=m[2].handle) return false;
        for (Word i=0;i<3;++i)
            if (m[i].actions!=3 || !placement105(m[i].handle) || !marker(opening_markers[i]) ||
                records.at(m[i].handle-1).created_at+1!=7) return false;
        if (role==1)
            return v[0].type==4 && v[0].bits==m[0].handle && v[1].type==4 && v[1].bits==m[1].handle &&
                   v[2].type==4 && v[2].bits==m[2].handle;
        return v[0].type==4 && v[0].bits==m[role-2].handle && v[1].type==4 &&
               v[1].bits==opening_markers[role-2] && v[2].type==2 &&
               v[2].bits==std::bit_cast<Word>(float(role-1)) &&
               std::all_of(v.begin()+3,v.end(),[](auto x){return x.type==2 && !x.bits;});
    }
    bool watched_site(Word task,Word id,bool control) const {
        return scene_version==8 && id && id==abode.id && abode.town && links.owner==abode.task+1 &&
            town_references.contains(abode.town) && links.write && links.complete() && links.control==control &&
            records.at(id-1).created_at==links.tick && abode.health==std::bit_cast<Word>(.3f) &&
            (control ? task==links.owner && scene_update-links.tick<=1 :
                       scene_update==links.tick && scene_update+1==17 &&
                       (task==links.owner+2 || wood_pending(task-1)));
    }
    // SYS485 returns a wood-pile reference, separate from the building
    // itself. These new sites received no wood before either observation.
    bool watch_query(Word service,std::vector<Value>& stack,Word task,Word member,bool control) const {
        const auto n=stack.size();
        if (!n || stack.back().type!=4) return false;
        const auto id=stack.back().bits;
        if (service==163 && n==1) {
            if (id && id!=member && !watched_site(task,id,control)) return false;
            if (!id && (!watched_site(task,abode.id,control) || abode.wood_pile)) return false;
            const auto fire=id ? records.at(id-1).burning : std::optional<bool>(false);
            if (!fire || *fire) return false;
            stack.back()={6,Word(*fire)};
            return true;
        }
        if (!watched_site(task,id,control)) return false;
        const Word base=control?0:2;
        if (base && (n<3 || stack[0].type!=2 || stack[0].bits || stack[1].type!=7)) return false;
        if (service==485 && n==base+1 && !abode.wood_pile) {
            stack.back()={4,abode.wood_pile};
            return true;
        }
        if (service!=18 || n!=base+2 || stack[base].type!=1 || stack[base].bits!=1) return false;
        stack.pop_back();
        stack.back()={2,abode.health};
        return true;
    }
    bool can_request_wood(Word task,const std::vector<Value>& v) const {
        const Word first=opening_companions.members[0].handle;
        auto assigned=[&](const auto& rows,Word value) {
            return std::find(rows.begin(),rows.end(),std::array<Word,2>{first,value})!=rows.end();
        };
        return watched_site(task,abode.id,false) && task==links.owner+2 &&
            !abode.wood_pile && !records[abode.id-1].burning.value_or(true) &&
            assigned(placement105_property32,initial_stage_bits(32)) &&
            assigned(placement105_property35,initial_stage_bits(35)) &&
            site_action.accepts(v,first,abode.id,task,scene_update+1);
    }
    bool request_wood(Word task,std::vector<Value>& v) {
        return can_request_wood(task,v) &&
               site_action.begin(v,opening_companions.members[0].handle,abode.id,task,scene_update+1);
    }
    bool request_scratch(Word task,std::vector<Value>& v) {
        return wood_pending(task-1) && watched_site(task,abode.id,false) && abode_height &&
               scratch_action.begin(v,opening_companions.members[1].handle,abode.id,task,scene_update+1);
    }
    bool poll_site_action(Word task,std::vector<Value>& v,bool second) {
        return (second?scratch_action:site_action).poll(v,task,scene_update+1);
    }
    bool park_site_action(Word task,const std::vector<Value>& v,bool second) {
        return (second?scratch_action:site_action).park(v,task,scene_update+1);
    }
    bool wood_pending(Word task) const {
        return task==links.owner+2 &&
            site_action.waiting(task,opening_companions.members[0].handle,abode.id,scene_update+1);
    }
    // Preserve the boolean prefix used by the distance expression. The
    // building's vertical component comes from its measured foundation.
    const char* watch_position(Word task,std::vector<Value>& v,bool site) {
        const Word member=opening_companions.members[1].handle;
        if (!wood_pending(task-1) || !watched_site(task,abode.id,false) || !placement105(member) ||
            v.size()!=(site?5u:2u) || v.front().type!=6 || v.front().bits!=1 ||
            v.back().type!=4 || v.back().bits!=(site?abode.id:member)) return "watch_position";
        const auto& actor=records[member-1];
        const std::array<Word,3> source{actor.x,actor.requested_y,actor.z};
        if (site) {
            for (Word i=0;i<3;++i)
                if (v[i+1].type!=3 || v[i+1].bits!=source[i]) return "watch_position";
            if (!abode_height) return "watch_foundation_required";
        }
        if (positions.size()>=3*limit) return "query_budget";
        const auto& r=records[abode.id-1];
        const auto point=site ? std::array<Word,3>{r.x,*abode_height,r.z} : source;
        v.pop_back();
        for (auto bits:point) v.push_back({3,bits});
        positions.insert(positions.end(),point.begin(),point.end());
        return nullptr;
    }
    // The t17 measurements compare the same worker with and without
    // release, then with and without widescreen. The stored property
    // remains unchanged on the first update only in this held context.
    bool home_watch_ready(Word task,Word id) const {
        const auto& m=opening_companions.members;
        return task==links.owner+4 && wood_pending(task-2) && scratch_action.waiting(task-1,
            m[1].handle,m[1].handle,scene_update+1) && id && id==m[2].handle && id==opening_release_request &&
            m[2].actions==3 && m[2].writes==2 && !m[2].alignment &&
            opening_companions.peer20==std::bit_cast<Word>(.3f) && opening_link==m[1].handle &&
            scene_version==8 && scene_update+1==17 && no_import &&
            widescreen_task && source_age_at_wide==2 && dialogue_owner && dialogue_owner==camera_owner &&
            camera_owner==speed_owner;
    }
    bool home_watch_read(Word task,Word id,std::vector<Value>& v) const {
        const bool retry=retry_group() && task==links.owner+4 && id==opening_release_request &&
            site_action.waiting_again(scene_update+1) && scratch_action.waiting_again(scene_update+1);
        if ((!retry && !home_watch_ready(task,id)) || v.size()!=2 ||
            v[0].type!=1 || v[1].type!=4 || v[1].bits!=id ||
            (v[0].bits!=20 && v[0].bits!=19)) return false;
        v.assign(1,Value{2,v[0].bits==20 ? opening_companions.peer20 : opening_companions.members[2].alignment});
        return true;
    }
    bool named_watch_ready(Word task,Word id,Word site,const std::vector<Value>& locals) const {
        if (!home_watch_ready(task-1,opening_release_request) || !placement105(id) || id!=alignment.handle ||
            !alignment.written || alignment.value!=std::bit_cast<Word>(-.7f) || site!=abode.id ||
            !watched_site(task-3,site,false) || !marker(named_marker) || locals.size()!=4 ||
            locals[0].type!=4 || locals[0].bits!=named_marker || locals[1].type!=2 || locals[1].bits ||
            locals[2].type!=4 || locals[3].type!=4 || locals[3].bits!=locals[2].bits+1) return false;
        for (Word i=2;i<4;++i)
            if (!scene_timer(locals[i].bits) || records[locals[i].bits-1].created_at+1!=scene_update) return false;
        const auto& r=records[id-1];
        const auto& marker=records[named_marker-1];
        const Word unit=std::bit_cast<Word>(1.f);
        const auto& scales=placement105_property8;
        const auto lists=placement105_actions.find(id);
        return r.subtype==16 && r.created_at+3==scene_update && r.burning.has_value() && !*r.burning &&
            r.x==marker.x && r.z==marker.z && strength.current(id)==unit &&
            std::find(scales.begin(),scales.end(),std::array<Word,2>{id,unit})!=scales.end() &&
            lists!=placement105_actions.end() && lists->second.named_indicator() &&
            id!=site_action.actor && id!=scratch_action.actor;
    }
    bool request_named_site(Word task,const std::vector<Value>& locals,std::vector<Value>& v) {
        return named_watch_ready(task,alignment.handle,abode.id,locals) &&
               named_action.begin(v,alignment.handle,abode.id,task,scene_update+1);
    }
    bool arm_named_timer(Word task,const std::vector<Value>& locals,std::vector<Value>& v) {
        return locals.size()==4 && locals[1].type==2 && locals[1].bits==std::bit_cast<Word>(1.f) &&
               locals[2].type==4 && scene_timer(locals[2].bits) && locals[3].type==4 &&
               locals[3].bits==locals[2].bits+1 && scene_timer(locals[3].bits) &&
               named_action.arm(v,locals[2].bits,task,scene_update+1);
    }
    bool named_pending(Word task,Word id,Word timer,Word turn) const {
        return scene_version==8 && scene_update+1==turn && id==named_marker &&
               named_action.actor==alignment.handle && named_action.target==abode.id &&
               (named_action.started+1==turn ||
                (named_action.started+2==turn && named_action.repeated && site_action.reparked &&
                 scratch_action.reparked && offset_objects.size()==1 && offset_objects.front().settings==3 &&
                 offset_objects.front().created+1==scene_update)) &&
               named_action.remaining(timer,task,turn).has_value();
    }
    bool named_watch_read(Word service,std::vector<Value>& v,Word task) {
        if (named_action.actor) {
            if (!retry_group() || task!=named_action.owner || !site_action.waiting_again(scene_update+1) ||
                !scratch_action.waiting_again(scene_update+1)) return false;
            if (service==61) return named_action.poll(v,task,scene_update+1);
        }
        if (service==18) {
            if (v.size()!=2 || v[0].type!=1 || v[0].bits!=1 || v[1].type!=4 || v[1].bits!=abode.id)
                return false;
            v.assign(1,Value{2,abode.health});
            return true;
        }
        const Word id=alignment.handle;
        if (v.size()!=1 || v[0].type!=4 || v[0].bits!=id || (service!=61 && service!=163))
            return false;
        // The first two actors are already busy. The named companion
        // has its own action list, but no action request on this update.
        if (service==163) v[0]={6,Word(records.at(id-1).burning.value())};
        else v[0]={6,Word(id!=site_action.actor && id!=scratch_action.actor)};
        return true;
    }
    bool watch_property(const Instruction& op,std::vector<Value>& v,Word member) {
        if (scene_version!=8 || scene_update+1!=17 || !member || v.size()<2 || v[0].type!=1 ||
            v[1].type!=4 || v[1].bits!=member || (v[0].bits!=32 && v[0].bits!=35) ||
            (member!=opening_companions.members[0].handle && member!=opening_companions.members[1].handle))
            return false;
        const Word key=v[0].bits,initial=initial_stage_bits(key);
        auto& settings=key==32?placement105_property32:placement105_property35;
        const auto found=std::find_if(settings.begin(),settings.end(),[&](auto item){return item[0]==member;});
        if (op.arg==19) {
            if (op.type!=2 || v.size()!=3 || v[2].type!=2 || v[2].bits!=initial || found!=settings.end())
                return false;
            settings.push_back({member,v[2].bits});
            v.clear();
            return true;
        }
        if (op.arg!=18) return false;
        if (op.type==2) {
            if (v.size()!=4 || v[2].type!=1 || v[2].bits!=key || v[3].type!=4 ||
                v[3].bits!=member || found!=settings.end()) return false;
            v.pop_back();
            v.back()={2,initial};
        } else {
            if (op.type || v.size()!=2 || found==settings.end()) return false;
            v.assign(1,Value{2,(*found)[1]});
        }
        return true;
    }
    bool town_companion(Word id) const {
        if (!placement105(id) || !named_companion(id)) return false;
        const auto& r=records.at(id-1);
        return r.subtype==16 && scene_update-r.created_at==2;
    }
    bool alignment_target(Word id) const {
        auto has=[id](const auto& items,Word value) {
            return std::find(items.begin(),items.end(),std::array<Word,2>{id,value})!=items.end();
        };
        return town_companion(id) && placement105_classes.at(records[id-1].row)==47 &&
               has(placement105_names,7022) && has(placement105_leash,0) && has(placement105_tattoo_one,1) &&
               (!alignment.handle || alignment.handle==id);
    }
    bool negative_alignment(Word id) const {
        return alignment.written && alignment.reads==1 && alignment.handle==id &&
               alignment.value==std::bit_cast<Word>(-.7f) && alignment_target(id);
    }
    void begin_unit_scale() { alignment.scale_pair=true; }
    bool scaled_alignment(Word id) const {
        return negative_alignment(id) &&
               std::find(placement105_property8.begin(),placement105_property8.end(),
                         std::array<Word,2>{id,std::bit_cast<Word>(1.f)})!=placement105_property8.end();
    }
    bool first_named_action(Word id) const {
        return no_import && placement105(id) && scaled_alignment(id) &&
               strength.current(id)==std::bit_cast<Word>(1.f) && !placement105_actions.contains(id);
    }
    void begin_strength_pair(Word id) { strength.begin_pair(id); }
    // Check state at the constructor, before any name or setting can
    // identify the new object. Later tasks must still use that handle.
    bool strength_activity() const {
        constexpr std::array<Word,13> people{78,78,78,85,36,36,36,83,78,36,36,36,36};
        if (scene_update+1!=14 || !no_import || !assigned_moved || !relative_handle ||
            records.at(relative_handle-1).created_at+1!=9 || relative_name!=6996 ||
            relative_writes!=7 || relative_leash!=0 || relative_tattoo_one!=1 ||
            draw_clock.workload!=3 || draw_clock.used!=1 || draws.size()!=2 ||
            draws[0][0]!=8 || draws[0][1]!=35 || draws[0][2]!=60 ||
            draws[1][0]!=8 || draws[1][1]!=180 || draws[1][2]!=200 ||
            placement105_classes!=std::vector<Word>{47,47,12,47,47} ||
            placement105_names.size()!=4 || placement105_names[3][1]!=7008 ||
            placement105_property8.size()!=1 || placement105_property32.size()!=1 ||
            island_origins.size()!=people.size() || island_focus.size()!=7 || island_moves.size()!=3 ||
            clip_commands.size()!=3 || feature_cells.size()!=2 || scaled_attempts.size()!=3)
            return false;
        const Word other=placement105_names[3][0];
        const auto& r=records.at(other-1);
        if (r.kind!=Kind::placement105 || r.subtype!=8 || r.created_at+1!=8 ||
            placement105_property8[0]!=std::array<Word,2>{other,std::bit_cast<Word>(.8f)} ||
            placement105_property32[0]!=std::array<Word,2>{other,std::bit_cast<Word>(1.f)})
            return false;
        for (std::size_t i=0;i<people.size();++i)
            if (island_origins[i][1]!=people[i] || records.at(island_origins[i][0]-1).created_at+1!=8)
                return false;
        return true;
    }
    void begin_alignment_pair(Word id) {
        alignment.handle=id;
        alignment.paired=true;
    }
    bool town(Word id) const {
        return id && id<=records.size() && records[id-1].kind==Kind::town;
    }
    bool building(Word id) const {
        return scene_version==8 && id && id<=records.size() && records[id-1].kind==Kind::near_abode;
    }
    bool scene_timer(Word id) const {
        return (scene_version==7 || scene_version==8) && id && id<=records.size() &&
               records[id-1].kind==Kind::timer;
    }
    void bind_camera(std::istream& source) {
        std::string raw(25,'\0');
        source.read(raw.data(),25);
        require(source.eof() && source.gcount()==24,"Expected two camera vectors.");
        for (unsigned i=0;i<2;++i) {
            VectorBits point{};
            for (unsigned j=0;j<3;++j) {
                point[j]=read_word(raw,i*12+j*4);
                require(camera_component(point[j]),"Invalid initial camera vector.");
            }
            camera_state[i]=point;
        }
    }
    void next_update(Word count=1) {
        for (Word i=0;i<count && !belief_events.empty();++i) {
            bool gained=false;
            for (const auto& town:level.towns) {
                auto it=beliefs.find(town.id);
                if (it==beliefs.end() || !it->second.dirty) continue;
                auto& b=it->second;
                const auto floor=level.initial_belief.find({town.id,0u});
                if (floor!=level.initial_belief.end()) b.value[0]=std::max(floor->second,b.value[0]);
                if (!b.owner && b.value[1]>b.value[0]) {
                    if (gained) continue;
                    b.owner=1;
                    b.value[1]*=1.5f;
                    gained=true;
                } else if (b.owner && !b.value[1]) {
                    b.owner=0;
                    b.value[0]*=1.5f;
                }
                b.dirty=false;
            }
            if (!gained) break;
        }
        for (Word i=0;i<count && !motion.empty();++i) {
            bool active=false;
            for (auto& [handle,move]:motion) {
                if (move.arrived() || (shore && shore->id==handle) || greeted(handle)) continue;
                auto& r=records.at(handle-1);
                const auto point=move.path[move.next++];
                r.cell_x=point.x;
                r.cell_z=point.z;
                r.x=ResidentMotion::horizontal(r.cell_x);
                r.z=ResidentMotion::horizontal(r.cell_z);
                r.requested_y=point.height;
                const auto tick=scene_update+i+2;
                motion_positions.push_back({tick,handle,r.cell_x,r.cell_z,point.height});
                if (move.arrived()) arrivals.push_back({tick,handle,r.cell_x,r.cell_z});
                else active=true;
            }
            if (!active) break;
        }
        scene_update+=count;
        if (count) {
            for (auto& [id,active]:resident_clips)
                if (active.issued<scene_update && active.loop==-1) active.loop=-2;
        }
        fade.advance(count);
        if (count) highlights.update();
        if (count && disposable_abode) {
            if (disposable_abode==records.size() && records.back().declaration &&
                !retained_abodes.contains(records.back().declaration)) records.pop_back();
            disposable_abode=0;
        }
        if (!records.empty() && records.back().kind==Kind::point && !indexed(records.size()) &&
            (point_changes.empty() || point_changes.back()[1]!=records.size()) &&
            (radius_changes.empty() || radius_changes.back()[1]!=records.size()))
            records.pop_back();
        // Only the held local survives in this scope. The next lookup
        // can reuse a released tail number even for a different row. Never
        // compact the table or reuse a number belonging to another kind.
        const auto held=local_changes.empty()?0u:local_changes.back()[1];
        if (held) {
            if (records.size()!=held && records.back().kind==Kind::animated &&
                animated_handles.at(records.back().row)==records.size())
                records.pop_back();
            for (auto& [row,id]:animated_handles)
                if (id!=held) id=0;
        }
        day.advance(count);
        // Slot 5 changed between two updates even without a new write.
        // Refuse to extrapolate a fresh base from stale data.
        slot_five_stale=true;
        for (unsigned i=0;i<2;++i) if (pending[i]) {
            camera_state[i]=pending[i];
            pending[i].reset();
        }
    }
    void configure(std::string_view flags) {
        const auto bits=flags.substr(0,4);
        const auto suffix=flags.substr(bits.size());
        require(bits.size()==4 && bits.find_first_not_of("01")==std::string_view::npos
                && (suffix.empty() || suffix==",dialogue" || suffix==",dialogue,waits"),"Unsupported session flags.");
        policy=bits;
        dialogue_enabled=flags.size()>4;
        waits_enabled=suffix==",dialogue,waits";
    }
    bool measures_waits() const { return waits_enabled; }
    bool companion_setup(Word task) const {
        return scene_version==8 && task && widescreen_task==task && assigned_handle && !relative_handle &&
            !records.empty() && records.back().kind==Kind::marker && records.back().created_at==scene_update;
    }
    bool relative_pause(const Instruction& trigger,Word started,Word parameters) const {
        // The script scheduler numbers the first scene update as one.
        if (!relative_handle || relative_immunity!=1 || !widescreen_task || trigger.op!=Sys ||
            parameters>1 || relative_woke_at) return false;
        const auto created=records.at(relative_handle-1).created_at;
        if (created+1!=started+(parameters ? 0u : 1u)) return false;
        return relative_action.code ? trigger.arg==72 && relative_action_at==created+2 : trigger.arg==524;
    }
    void finish_relative_pause() { relative_woke_at=scene_update; }
    bool after_relative_pause() const {
        return relative_woke_at && scene_update-*relative_woke_at<=1;
    }
    bool initial_recipient(Word id) const {
        return scene_version==8 && relative_creature(id) && relative_name && relative_woke_at &&
               scene_update==*relative_woke_at+2 && relative_action.code && relative_immunity==1 &&
               relative_leash==0 && relative_tattoo_one==1 && !relative_pair && !relative_pending;
    }
    // The closed second records independently expose these three initial
    // fields. Do not mix them with the writable relative values (18..20)
    // or the primary companion's evolving state.
    const char* recipient_property(const Instruction& op,std::vector<Value>& stack,Word& reads) const {
        if (op.mode!=1 || op.type || op.arg!=18) return "recipient_service";
        if (stack.size()!=2 || stack[0].type!=1 || stack[1].type!=4 ||
            !initial_recipient(stack[1].bits)) return "recipient_arguments";
        const Word key=stack[0].bits;
        const Word bit=key==1 ? 1u : key==32 ? 2u : key==35 ? 4u : 0u;
        if (!bit) return "recipient_key";
        if (reads&bit) return "recipient_repeat";
        reads|=bit;
        stack.pop_back();
        stack.back()={2,initial_stage_bits(key)};
        return nullptr;
    }
    // The second observer still holds the locally created relative at
    // this age. No fire state was measured for imports or later cycles.
    bool watched_relative(Word id) const {
        return scene_version==8 && relative_creature(id) && assigned_handle!=id &&
               empty_player && no_import && missing_import && released && fallback_stage==13 &&
               assigned_refresh && assigned_moved && fallback(assigned_handle) && fallback_age()==10 &&
               relative_woke_at && scene_update==*relative_woke_at+4 &&
               scene_update==records.at(id-1).created_at+7 && relative_name &&
               relative_action.code==189 && relative_immunity==1 && relative_leash==0 &&
               relative_tattoo_one==1 && !relative_pair && !relative_pending;
    }
    // Only the assigned companion is read again after the three short
    // waits and the backward jump. Its relative is still held by the
    // original sleeping task. Do not extend property or import lifetimes.
    bool repeat_companion(Word secondary) const {
        return scene_version==8 && relative_creature(secondary) && assigned_handle!=secondary &&
               empty_player && no_import && missing_import && released && fallback_stage==13 &&
               assigned_refresh && assigned_moved && assigned_cell && fallback(assigned_handle) &&
               fallback_age()==12 && relative_woke_at && scene_update==*relative_woke_at+6 &&
               scene_update==records.at(secondary-1).created_at+9 && relative_name &&
               relative_action.code==189 && relative_immunity==1 && relative_leash==0 &&
               relative_tattoo_one==1 && !relative_pair && !relative_pending;
    }
    // The presence of an active fire effect and permission to ignite
    // (SYS418) are distinct. Do not infer the former for imported objects.
    const char* follower_fire(std::vector<Value>& stack, Word task, Word script, Word secondary,
                              bool relative=false,bool repeat=false) {
        const auto id=relative ? secondary : assigned_handle;
        if (stack.size()!=1 || stack.back().type!=4 || stack.back().bits!=id ||
            observer_validation!=std::array{scene_update,task,script,id})
            return "follower_query_unverified";
        if (repeat) {
            if (relative || !repeat_companion(secondary)) return "follower_query_unverified";
        } else if (relative) {
            if (!watched_relative(id)) return "follower_query_unverified";
        } else if (scene_version!=8 || !initial_recipient(secondary) || !empty_player || !no_import ||
                   !missing_import || !released || fallback_stage!=13 || !assigned_refresh || !assigned_moved ||
                   !assigned(id) || !fallback(id) || secondary==id || fallback_age()!=8)
            return "follower_query_unverified";
        const auto fire=records.at(id-1).burning;
        if (!fire) return "follower_fire_unknown";
        if ((relative || repeat) && *fire) return "follower_fire_active";
        observer_validation.reset();
        stack.back()={6,Word(*fire)};
        return nullptr;
    }
    std::size_t x_count() const { return x_words.size(); }

    // The BW pair is safe only when the next instruction drops its result.
    bool discard_read(const Instruction& op, const Instruction& next, std::vector<Value>& stack) {
        if (scene_version!=7 || op.mode || op.arg!=21 || op.type!=2 ||
            next.op!=Pop || next.type!=1 || next.mode || next.arg || stack.size()<2 ||
            stack.back().type!=4 || stack[stack.size()-2].type!=1 || dropped_reads.size()>=limit)
            return false;
        const auto id=stack.back().bits,key=stack[stack.size()-2].bits;
        if (!id || id>records.size() || records[id-1].kind!=Kind::resident ||
            !(key==8 || (key==16 && records[id-1].subtype==52)) ||
            resident_values.contains({id,key})) return false;
        dropped_reads.push_back({id,key});
        stack.resize(stack.size()-2);
        return true;
    }

    const char* invoke(Word version, const Instruction& op, std::vector<Value>& stack, Word script,
                       const Instruction* next_op,LocalQuery local_query=LocalQuery::none,Word task=0,
                       bool placing_markers=false,Word transferred_id=0,Word transferred_marker=0,
                       bool follower_expression=false,bool live_bw=false,bool home_read=false,
                       Word abode_town=0,bool offset_placements=false) {
        const auto size = stack.size();
        if (op.mode!=version-7) return "sys_mode";
        const Word position_source=opening_position;
        opening_position=0;
        observer_validation.reset();
        if (scene_version==7 && !whales.empty()) {
            if (op.arg==177 && !op.type) {
                if (size!=5 || stack[0].type!=4 || stack[1].type!=6 || stack[1].bits!=1 ||
                    stack[2].type!=1 || stack[3].type!=2 || stack[3].bits || stack[4].type!=2 ||
                    stack[4].bits!=std::bit_cast<Word>(1.f)) return "whale_path_arguments";
                if (whales.size()!=2 || whales.back().moving) return "whale_path_order";
                auto& w=whales[whales.front().moving ? 1 : 0];
                if (w.task!=task || w.tick!=world_tick() || w.handle!=stack[0].bits ||
                    w.track!=stack[2].bits) return "whale_path_owner";
                w.moving=true;
                stack.clear();
                return nullptr;
            }
            const auto w=size && stack.back().type==4 ? whale(stack.back().bits) : nullptr;
            if (w && w->task==task && !path_finished()) {
                const auto age=world_tick()-w->tick;
                if (!op.type && size==1) {
                    if (op.arg==23) {
                        if (positions.size()>=3*limit) return "query_budget";
                        auto point=paths.position(w->track,w->moving ? age : 0);
                        stack.pop_back();
                        for (const auto bits:point) stack.push_back({3,bits});
                        positions.insert(positions.end(),point.begin(),point.end());
                        return nullptr;
                    }
                    if (op.arg==179) {
                        stack.back()={2,std::bit_cast<Word>(1.f)};
                        return nullptr;
                    }
                    if (op.arg==220 || op.arg==221 || op.arg==256) {
                        if (age!=0 && age!=1 && age!=21 && age!=25 && age!=96 &&
                            (op.arg!=256 || age<93)) return "whale_query_age";
                        stack.back()=op.arg==256 ? Value{6,1} : Value{1,op.arg==220 ? 20u : 24u};
                        return nullptr;
                    }
                }
                if (op.arg==21 && op.type==2 && size==2 && stack.front().type==1) {
                    const auto key=stack.front().bits;
                    if ((age!=0 && age!=1 && age!=21 && age!=25 && age!=96) || (key!=7 && key!=8))
                        return "whale_property_unverified";
                    stack.pop_back();
                    stack.back()=key==7 ? Value{6,Word(age>=21)} : Value{2,std::bit_cast<Word>(2.f)};
                    return nullptr;
                }
            }
        }
        if (scene_version==8 && links.owner==task && task && op.arg==34 && links.write) {
            if (op.type || size!=3 || stack[0].type!=4 || !link_result(task,stack[0].bits,false) ||
                stack[1].type!=4 || stack[1].bits!=links.town || !town_references.contains(links.town) ||
                stack[2].type!=6 || stack[2].bits) return "town_attachment";
            auto& row=links.rows[links.count-1];
            auto held=retained_abodes.find(row.declaration);
            if (held==retained_abodes.end() || held->second.id!=row.handle)
                return "town_attachment_reference";
            records[row.handle-1].town_id=links.town_id;
            row.attached=true;
            stack.assign(1,Value{4,links.town});
            return nullptr;
        }
        if (scene_version==8 && links.control && links.complete() && links.owner==task && task && !op.type &&
            (scene_update-links.tick<=1 || scene_update-links.tick==19 || scene_update-links.tick==20)) {
            if (op.arg==368) {
                if (size!=4 || stack[0].type!=1 || stack[0].bits!=10 || stack[1].type!=4 ||
                    stack[1].bits!=links.town || !town_references.contains(links.town) ||
                    stack[2].type!=2 || stack[2].bits || stack[3].type!=6 || stack[3].bits)
                    return "town_membership";
                stack.assign(1,Value{4,links.write?links.rows.back().handle:0});
                return nullptr;
            }
            if (size && stack.back().type==4) {
                for (const auto& r:links.rows) if (r.handle==stack.back().bits) {
                    const auto held=retained_abodes.find(r.declaration);
                    if (held==retained_abodes.end() || held->second.id!=r.handle)
                        return "town_selection_reference";
                    if (size==2 && op.arg==18 && stack[0].type==1 && stack[0].bits==1) {
                        stack.assign(1,Value{2,std::bit_cast<Word>(1.f)});
                        return nullptr;
                    }
                    if (size!=1) return "town_selection_read";
                    if (op.arg==249) {
                        if (valid_reads.size()>=limit) return "query_budget";
                        valid_reads.push_back(true);
                        stack.back()={6,1};
                    } else if (op.arg==213 || op.arg==214) {
                        stack.back()={1,op.arg==213 ? 2u : r.subtype};
                    } else if (op.arg==20) {
                        if (positions.size()>=3*limit) return "query_budget";
                        stack.clear();
                        for (const auto bits:r.position) stack.push_back({3,bits});
                        positions.insert(positions.end(),r.position.begin(),r.position.end());
                    } else return "town_selection_read";
                    return nullptr;
                }
            }
        }
        if (scene_version==8 && task && task==abode.task && links.control && links.complete() && links.owner==task+1 &&
            scene_update-links.tick==10 && op.arg==18 && !op.type && size==2 &&
            stack[0].type==1 && stack[0].bits==1 && stack[1].type==4 && stack[1].bits==abode.id) {
            stack.assign(1,Value{2,abode.health});
            return nullptr;
        }
        if (scene_version==8 && abode_town && (op.arg==18 || op.arg==19 || op.arg==34)) {
            if (op.arg==34) {
                if (op.type || size!=3 || stack[0].type!=4 || !new_abode(task,stack[0].bits) ||
                    stack[1].type!=4 || stack[1].bits!=abode_town || stack[2].type!=6 || stack[2].bits ||
                    !created_town(abode_town) || !town_references.contains(abode_town) ||
                    abode.health!=std::bit_cast<Word>(.3f)) return "abode_attachment";
                records[abode.id-1].town_id=records[abode_town-1].town_id;
                abode.town=abode_town;
                stack.assign(1,Value{4,abode_town});
                return nullptr;
            }
            const bool write=op.arg==19;
            if (op.type!=2 || size!=(write?3u:4u) || stack[0].type!=1 || stack[0].bits!=1 ||
                stack[1].type!=4 || !new_abode(task,stack[1].bits) || write!=abode.read ||
                abode.health!=std::bit_cast<Word>(1.f)) return "abode_health";
            if (write) {
                if (stack[2].type!=2 || stack[2].bits!=std::bit_cast<Word>(.3f)) return "abode_health";
                abode.health=stack[2].bits;
                stack.clear();
            } else {
                if (stack[2].type!=1 || stack[2].bits!=1 || stack[3].type!=4 ||
                    stack[3].bits!=abode.id) return "abode_health";
                stack.pop_back();
                stack.back()={2,abode.health};
                abode.read=true;
            }
            return nullptr;
        }
        if (scene_version==8 && transferred_id && (op.arg==18 || op.arg==19))
            return transfer_property(transferred_id,op,stack);
        if (scene_version==8 && transferred_id && (op.arg==20 || op.arg==22 || op.arg==30)) {
            auto failure=transfer_position(transferred_id,transferred_marker,op,stack);
            if (failure || op.arg==30) return failure;
        }
        if ((scene_version==8 && op.arg==22) || (live_bw && scene_version==7 && op.arg==25)) {
            const std::size_t base=follower_expression ? 1 : 0;
            if (op.type || size!=base+6 || (base && (stack[0].type!=6 || stack[0].bits>1)))
                return "distance_arguments";
            std::array<float,6> p{};
            for (std::size_t i=0;i<p.size();++i) {
                const auto& component=stack[base+i];
                p[i]=std::bit_cast<float>(component.bits);
                if (component.type!=3 || !(p[i]>=0 && p[i]<=4096)) return "distance_coordinate";
            }
            const auto distance=ci_planar_distance(p[3]-p[0],p[5]-p[2]);
            stack.resize(base);
            stack.push_back({2,std::bit_cast<Word>(distance)});
            return nullptr;
        }
        if (scene_version==8 && op.arg==72) {
            if (size!=4 || op.type || stack[0].type!=4 || stack[1].type!=1 ||
                stack[2].type!=4 || stack[3].type!=4) return "relative_action_arguments";
            if (stack[1].bits!=189 || stack[3].bits) return "relative_action_variant";
            if (!relative_creature(stack[0].bits) || !marker(stack[2].bits))
                return "relative_action_target";
            if (relative_action.code) return "relative_action_pending";
            const auto& target=records.at(stack[2].bits-1);
            if (!task || !ground || !widescreen_task || relative_immunity!=1 ||
                scene_update-records.at(relative_handle-1).created_at!=2 ||
                scene_update-target.created_at!=3) return "relative_action_context";
            // This records the request, independent of the lifetime of the
            // caller. A recorded target does not establish completion.
            relative_action={189,target.cell_x,target.cell_z,target.marker_offset};
            relative_action_at=scene_update;
            stack.clear();
            return nullptr;
        }
        if (scene_version==8 && op.arg==524) {
            if (size!=2 || op.type || stack[0].type!=6 || stack[0].bits>1 || stack[1].type!=4)
                return "relative_immunity_arguments";
            if (!relative_creature(stack[1].bits) || !relative_name || relative_leash!=0 ||
                relative_tattoo_one!=1 || scene_update-records.at(relative_handle-1).created_at!=2 ||
                relative_writes!=7 || relative_values!=RelativeValues{std::bit_cast<Word>(1.f),
                    std::bit_cast<Word>(.51f),std::bit_cast<Word>(.5f)})
                return "relative_immunity_context";
            if (immunity_changes>=2 || relative_immunity==stack[0].bits)
                return "relative_immunity_repeat";
            relative_immunity=stack[0].bits;
            ++immunity_changes;
            stack.clear();
            return nullptr;
        }
        // A feature created from the copied marker can be read once
        // before the signed offset, and again through the next update.
        if (scene_version==8 && op.arg==18 && size>=2 && stack.back().type==4 &&
            oriented_feature(stack.back().bits)) {
            const auto id=stack.back().bits;
            if (task!=oriented.owner || stale_feature(id) || stack[size-2].type!=1 ||
                stack[size-2].bits!=26 || !next_op || next_op->op!=Pop || next_op->mode!=1 ||
                next_op->type!=1 || next_op->arg) return "feature_offset_context";
            if (!oriented.measured) {
                if (!can_lower_feature(id,task) || op.type!=2 ||
                    !(size==2 || (size==4 && stack[0].type==1 && stack[0].bits==26 &&
                       stack[1].type==4 && stack[1].bits==id))) return "feature_offset_pair";
                oriented.measured=true;
                oriented.pending=size==4;
            } else if (size!=2 || op.type || oriented.pending) return "feature_offset_read";
            stack.pop_back();
            stack.back()={2,oriented.height};
            return nullptr;
        }
        if (scene_version==8 && oriented.handle && size>=2 && stack[1].type==4 &&
            oriented_feature(stack[1].bits) && (op.arg==19 || op.arg==291 || op.arg==418)) {
            auto& record=records[oriented.handle-1];
            if (task!=oriented.owner || record.created_at!=scene_update) return "feature_owner";
            if (op.arg==19) {
                if (!oriented.pending || size!=3 || op.type!=2 || stack[0].type!=1 || stack[0].bits!=26 ||
                    stack[2].type!=2 || stack[2].bits!=std::bit_cast<Word>(-3.f)) return "feature_offset_write";
                oriented.height=stack[2].bits;
                record.requested_y=std::bit_cast<Word>(std::bit_cast<float>(record.requested_y)+
                                                       std::bit_cast<float>(oriented.height));
                oriented.pending=false;
            } else {
                const bool first=op.arg==291;
                if (!oriented.height || size!=2 || op.type || stack[0].type!=6 ||
                    stack[0].bits!=Word(first) || first==oriented.indestructible || oriented.fireproof)
                    return "feature_setting";
                if (first) oriented.indestructible=true;
                else oriented.fireproof=true;
            }
            stack.clear();
            return nullptr;
        }
        if (scene_version==8 && !op.type && size && stack.back().type==4 && ci_buildings.owner==task) {
            const auto* row=ci_buildings.find(stack.back().bits);
            if (row && (op.arg==291 || op.arg==314 || op.arg==418)) {
                if (size!=2 || stack[0].type!=6 ||
                    !ci_buildings.set(op.arg,row->id,stack[0].bits,task,scene_update)) return "building_switch";
                stack.clear();
                return nullptr;
            }
            if (row && size==1 && ci_buildings.finished() && scene_update-ci_buildings.tick<=1) {
                if (op.arg==213 || op.arg==214) {
                    stack.back()={1,op.arg==213 ? row->type : row->subtype};
                    return nullptr;
                }
                if (op.arg==249) {
                    if (valid_reads.size()>=limit) return "query_budget";
                    valid_reads.push_back(true);
                    stack.back()={6,1};
                    return nullptr;
                }
                if (op.arg==20) {
                    if (positions.size()>=3*limit) return "query_budget";
                    stack.clear();
                    for (auto v:row->position) {
                        stack.push_back({3,v});
                        positions.push_back(v);
                    }
                    return nullptr;
                }
            }
        }
        if (scene_version==8 && !op.type && (op.arg==291 || op.arg==418) &&
            size==2 && stack[1].type==4 && pier(stack[1].bits)) {
            auto& current=pier_protections.back();
            const bool first=op.arg==291;
            if (stack[0].type!=6 || stack[0].bits!=Word(first) || stack[1].bits!=current[1] ||
                pier_changes.empty() || pier_changes.back()[1]!=current[1] ||
                current[2]!=Word(!first) || current[3]) return "pier_switch";
            current[first?2:3]=1;
            stack.clear();
            return nullptr;
        }
        const bool setting_static=scene_version==8 && op.type==0 &&
            (op.arg==291 || op.arg==161 || op.arg==162) && size==2 &&
            stack[0].type==6 && stack[1].type==4;
        if (offset_placements && setting_static) {
            if (offset_objects.empty()) return "offset_setting_target";
            auto& current=offset_objects.back();
            constexpr Word sequence[]={291,161,162};
            if (current.owner!=task || current.created!=scene_update || stack[1].bits!=current.handle ||
                current.settings>=3 || sequence[current.settings]!=op.arg ||
                stack[0].bits!=Word(!current.settings)) return "offset_setting_sequence";
            ++current.settings;
            stack.clear();
            return nullptr;
        }
        if (placing_markers && setting_static) {
            if (scaled_attempts.empty() || stack[1].bits!=scaled_attempts.back()[0])
                return "placement_setting_target";
            // Only the two entire switch sequences have closed records.
            // The final call establishes the combined byte for this loop.
            if (op.arg==161 && stack[1].bits) scaled_attempts.back()[3]=stack[0].bits ? 128u : 240u;
            stack.clear();
            return nullptr;
        }
        if (pending_static() && !setting_static) return "static_sequence";
        if (scene_version==8 && version==8 && !op.type && (op.arg==498 || op.arg==496)) {
            const bool tattoo=op.arg==496;
            if (size!=(tattoo ? 3u : 2u) || stack[0].type!=6 || stack[0].bits>1 || stack[1].type!=4)
                return "companion_setting_arguments";
            if (tattoo && (stack[2].type!=1 || stack[2].bits!=1)) return "companion_tattoo_index";
            const Word id=stack[1].bits;
            if (!named_companion(id)) return "companion_setting_target";
            const auto& item=records.at(id-1);
            const auto age=scene_update-item.created_at;
            if (item.subtype==12 ? (age<2 || age>7) : age!=1)
                return "companion_setting_age";
            if (age>4) {
                // Later subtype 12 controls only establish release followed
                // by tattoo 1 on this same caller, object and update.
                const std::array<Word,3> key{id,scene_update,task};
                if (stack[0].bits!=Word(tattoo) || (tattoo && deferred_leash!=key))
                    return "companion_setting_sequence";
                if (tattoo) deferred_leash.reset();
                else deferred_leash=key;
            }
            if (relative_creature(id)) {
                (tattoo ? relative_tattoo_one : relative_leash)=stack[0].bits;
                stack.clear();
                return nullptr;
            }
            if (item.subtype==12 && item.created_at+1==7)
                opening_companions.setting(item.row,age,tattoo,stack[0].bits);
            auto& settings=tattoo ? placement105_tattoo_one : placement105_leash;
            auto slot=std::find_if(settings.begin(),settings.end(),[id](auto entry){return entry[0]==id;});
            if (slot==settings.end()) settings.push_back({id,stack[0].bits});
            else (*slot)[1]=stack[0].bits;
            stack.clear();
            return nullptr;
        }
        if (scene_version==8 && version==8 && op.arg==336 && !op.type) {
            if (size!=2 || stack[0].type!=4 || stack[1].type!=1) return "companion_name_arguments";
            const Word id=stack[0].bits, text=stack[1].bits;
            if (relative_creature(id)) {
                if (relative_name || records.at(id-1).created_at!=scene_update ||
                    (text!=6996 && text!=7008)) return "relative_creature_name_unverified";
                relative_name=text;
                stack.clear();
                return nullptr;
            }
            if (!placement105(id)) return "companion_name_target";
            const auto& item=records[id-1];
            if (scene_update!=item.created_at+(item.subtype==12?1:0)) return "companion_name_age";
            const bool known=item.subtype==12 ? (text==5033 || text==5035 || text==5036) :
                             (item.subtype==8 && text==7008) || (item.subtype==16 && text==7022);
            if (!known) return "companion_name_unverified";
            // Text IDs belong to the script. Localized strings stay in the
            // installation. One current value per live placement handle.
            const auto row=std::find_if(placement105_names.begin(),placement105_names.end(),
                                        [id](auto entry){return entry[0]==id;});
            if (row==placement105_names.end()) placement105_names.push_back({id,text});
            else (*row)[1]=text;
            stack.clear();
            return nullptr;
        }
        if (scene_version==8 && version==8 && op.arg==130 && !op.type) {
            // Preserve the indirect destination and both CREATE tags.
            if (size!=12 || stack[0].type!=2 || stack[1].type!=7 ||
                stack[2].type!=1 || stack[2].bits!=1 || stack[3].type!=1 || stack[3].bits ||
                !next_op || next_op->op!=Sys || next_op->arg!=24) return "relative_context";
            for (std::size_t i=4;i<10;++i)
                if (stack[i].type!=3 || !camera_component(stack[i].bits)) return "relative_vector";
            auto number=[&](unsigned i){ return std::bit_cast<float>(stack[i].bits); };
            const auto distance=number(10), angle=number(11);
            // Do not reduce the angle modulo a turn. In binary32 the
            // original bearing and its signed equivalent can round differently.
            const bool bearing=(angle>=0 && angle<=180) || angle==-95 || angle==-90 ||
                               angle==225 || angle==270 || angle==315 || angle==360;
            if (stack[10].type!=2 || !(distance>=0 && distance<=4096) ||
                stack[11].type!=2 || !bearing) return "relative_parameters";
            const float dx=number(7)-number(4), dy=number(8)-number(5), dz=number(9)-number(6);
            const float length=std::sqrt(dx*dx+dy*dy+dz*dz);
            if (!(length>0)) return "relative_direction";
            const float radians=angle*(std::numbers::pi_v<float>/180.f);
            const float c=std::cos(radians), s=std::sin(radians);
            const float x=dx/length, y=dy/length, z=dz/length;
            const std::array<float,3> point{number(7)+(c*x-s*z)*distance,
                                            number(8)+y*distance,
                                            number(9)+(s*x+c*z)*distance};
            stack.resize(4);
            for (const float v:point) stack.push_back({3,std::bit_cast<Word>(v)});
            return nullptr;
        }
        if ((scene_version==8 || saved_draw) && op.arg==25 && op.type==0) {
            if (size<2 || stack[size-2].type!=2 || stack.back().type!=2) return "random_operands";
            const float lo=std::bit_cast<float>(stack[size-2].bits);
            const float hi=std::bit_cast<float>(stack.back().bits);
            if (!(0<=lo && lo<=hi && hi<=65534 && lo==std::trunc(lo) && hi==std::trunc(hi)))
                return "random_interval";
            if (draws.size()>=limit) return "random_budget";
            const Word turn=scene_update+1;
            const auto group=draw_clock.measures_opening() ? opening_activity() : std::nullopt;
            if (auto stop=draw_clock.enter(turn,group)) return stop;
            const Word low=static_cast<Word>(lo), high=static_cast<Word>(hi);
            const Word result=draw_clock.generator.inclusive(low,high);
            draws.push_back({turn,low,high,result});
            stack.pop_back();
            stack.back()={2,std::bit_cast<Word>(static_cast<float>(result))};
            return nullptr;
        }
        if (scene_version==8 && op.arg==18 && size>=2 && stack[size-2].type==1 &&
            stack[size-2].bits==2 && stack.back().type==4 && rotatable(stack.back().bits)) {
            const auto id=stack.back().bits;
            const Word age=scene_update-records[id-1].created_at;
            if (age>1 || pending_rotation) return "feature_rotation_age";
            if (size==4 && op.type==2 && !age && !feature_angles.contains(id) && stack[0].type==1 &&
                stack[0].bits==2 && stack[1].type==4 && stack[1].bits==id && next_op &&
                next_op->op==Pop && next_op->mode==1 && next_op->type==1 && !next_op->arg) {
                pending_rotation=id;
            } else if (size!=2 || op.type) return "feature_rotation_read";
            const auto angle=feature_angles.contains(id) ? std::bit_cast<float>(feature_angles.at(id)) : 0.f;
            const float degrees=angle*(180.f/std::numbers::pi_v<float>);
            stack.pop_back();
            stack.back()={2,std::bit_cast<Word>(degrees)};
            return nullptr;
        }
        if (scene_version==8 && op.arg==19 && op.type==2 && pending_rotation) {
            if (size!=3 || stack[0].type!=1 || stack[0].bits!=2 || stack[1].type!=4 ||
                stack[1].bits!=*pending_rotation || stack[2].type!=2) return "feature_rotation_pair";
            const float degrees=std::bit_cast<float>(stack[2].bits);
            if (records[*pending_rotation-1].created_at!=scene_update || !(degrees>=38.5f && degrees<=125.f))
                return "feature_rotation_value";
            const float angle=degrees*(std::numbers::pi_v<float>/180.f);
            feature_angles.emplace(*pending_rotation,std::bit_cast<Word>(angle));
            pending_rotation.reset();
            stack.clear();
            return nullptr;
        }
        if (scene_version==8 && op.arg==18 && size>=2 && stack[size-2].type==1 &&
            stack[size-2].bits==26 && stack.back().type==4 && relocated(stack.back().bits)) {
            const auto id=stack.back().bits;
            const auto& r=records[id-1];
            const Word lift=island_moves.at(r.row-1)[4];
            if (r.created_at!=scene_update || pending_lift) return "island_lift_context";
            if (size==4 && op.type==2 && !lift && stack[0].type==1 && stack[0].bits==26 &&
                stack[1].type==4 && stack[1].bits==id && next_op && next_op->op==Pop &&
                next_op->mode==1 && next_op->type==1 && !next_op->arg) {
                pending_lift=id;
            } else if (size!=2 || op.type || !lift) return "island_lift_read";
            stack.pop_back();
            stack.back()={2,lift};
            return nullptr;
        }
        if (scene_version==8 && op.arg==19 && op.type==2 && pending_lift) {
            if (size!=3 || stack[0].type!=1 || stack[0].bits!=26 || stack[1].type!=4 ||
                stack[1].bits!=*pending_lift || stack[2].type!=2) return "island_lift_pair";
            const float lift=std::bit_cast<float>(stack[2].bits);
            auto& r=records[*pending_lift-1];
            if (r.created_at!=scene_update || !(lift>=8.f && lift<=13.f)) return "island_lift_value";
            island_moves.at(r.row-1)[4]=stack[2].bits;
            r.requested_y=std::bit_cast<Word>(std::bit_cast<float>(r.requested_y)+lift);
            pending_lift.reset();
            stack.clear();
            return nullptr;
        }
        // Key 26 is a relative vertical offset in this group. Keep binary32
        // words, including the zero read before the paired update.
        if (scene_version==8 && op.arg==18 && size>=2 && stack[size-2].type==1 &&
            stack[size-2].bits==26 && stack.back().type==4 && indexed(stack.back().bits)) {
            const auto id=stack.back().bits;
            if (!((size==2 && !op.type) || (size==4 && op.type==2 && stack[0].type==1 &&
                stack[0].bits==26 && stack[1].type==4 && stack[1].bits==id)) || offset_reads.size()>=20)
                return "array_read";
            const auto& item=records.at(id-1);
            offset_reads.push_back({item.row,item.requested_y});
            stack.pop_back();
            stack.back()={2,item.requested_y};
            return nullptr;
        }
        if (scene_version==8 && op.arg==19 && op.type==2 && size==3 && stack[0].type==1 &&
            stack[0].bits==26 && stack[1].type==4 && indexed(stack[1].bits)) {
            auto& item=records.at(stack[1].bits-1);
            const auto value=stack[2].bits;
            if (stack[2].type!=2 || (value!=std::bit_cast<Word>(-2.f) && value!=std::bit_cast<Word>(-8.f)) ||
                item.requested_y || offset_reads.empty() || offset_reads.back()[0]!=item.row ||
                offset_writes.size()>=10) return "array_write";
            item.requested_y=value;
            offset_writes.push_back({item.row,value});
            stack.clear();
            return nullptr;
        }
        if (scene_version==8 && op.arg==418 && !op.type) {
            if (size==2 && stack[1].type==4 && placement105(stack[1].bits)) {
                const Word id=stack[1].bits;
                const auto& item=records[id-1];
                if (stack[0].type!=6 || stack[0].bits>1 || item.subtype==12 ||
                    !named_companion(id) || scene_update!=item.created_at) return "companion_switch";
                if (std::any_of(placement105_switches.begin(),placement105_switches.end(),
                                [id](auto entry){return entry[0]==id;})) return "companion_switch_repeat";
                placement105_switches.push_back({id,stack[0].bits});
                stack.clear();
                return nullptr;
            }
            if (size!=2 || stack[0].type!=6 || stack[0].bits>1 || stack[1].type!=4 ||
                !point(stack[1].bits) || radius_changes.empty() ||
                radius_changes.back()[1]!=stack[1].bits || !radius_switches.empty())
                return "radius_switch";
            const auto& item=records.at(stack[1].bits-1);
            if (item.subtype!=89 || !point_writes.contains(item.row)) return "radius_sequence";
            radius_switches.push_back({item.row,(1-stack[0].bits)<<3});
            stack.clear();
            return nullptr;
        }
        if (version==8 && op.type==0 && (scene_version==8 || (world_fields && op.arg==193)) &&
            (op.arg==246 || op.arg==193)) {
            if (op.arg==246) {
                if (size!=1 || stack.back().type!=6 || stack.back().bits>1) return "help_boolean";
                if (help_commands.size()>=limit) return "query_budget";
                help=Property{stack.back().bits,scene_update};
                help_commands.push_back(help->bits);
                stack.clear();
            } else {
                if (!help) return "help_initial_required";
                if (scene_update-help->update>1) return "help_age_unverified";
                if (size>=128) return "result_stack_full";
                if (help_reads.size()>=limit) return "query_budget";
                help_reads.push_back(help->bits);
                stack.push_back({6,help->bits});
            }
            return nullptr;
        }
        const Word set_time=scene_version==8 ? 106u : 112u;
        if (scene_version==7 && !op.type && !op.mode && op.arg==289 && hand_cut(task)) {
            if (hand_stage!=HandStage::thrown || size!=2 || stack[0].type!=2 || stack[1].type!=2 ||
                stack[0].bits!=std::bit_cast<Word>(12.f) || stack[1].bits!=std::bit_cast<Word>(460.f) ||
                !day.begin_sunrise(world_tick())) return "intro_hand_time";
            hand_stage=HandStage::morning;
            stack.clear();
            return nullptr;
        }
        const Word switch_time=scene_version==8 ? 281u : 288u;
        if ((scene_version==7 || scene_version==8) && op.type==0 &&
            (op.arg==set_time || op.arg==set_time+1 || op.arg==switch_time)) {
            if (day_reads.size()+day_requests.size()>=limit) return "query_budget";
            if (op.arg==set_time+1) {
                if (!day.internal) return "day_initial_required";
                if (size>=128) return "result_stack_full";
                day_reads.push_back(day.reading());
                stack.push_back({2,day_reads.back()});
                return nullptr;
            }
            if (day.sunrise) return "intro_time_override";
            if (op.arg==set_time) {
                if (!size || stack.back().type!=2) return "day_hour";
                const auto hour=std::bit_cast<float>(stack.back().bits);
                if (!(hour>=0 && hour<24)) return "day_hour";
                day_requests.push_back(stack.back().bits);
                day.set(hour);
            } else {
                if (!size || stack.back().type!=6 || stack.back().bits>1) return "day_switch";
                day.running=stack.back().bits;
            }
            stack.pop_back();
            return nullptr;
        }
        if (scene_version==7 && op.arg==142 && op.type==0) {
            if (!size || stack.back().type!=1) return "zone_operand";
            if (zones.empty()) return "zone_input_required";
            const auto offset=stack.back().bits;
            if (offset>=scene_data.size() || (offset && scene_data[offset-1])) return "zone_name";
            const auto name=std::string_view(scene_data).substr(offset,68);
            const auto end=name.find('\0');
            if (end==name.npos) return "zone_name";
            const auto key=zone_key(name.substr(0,end));
            if (key.empty()) return "zone_name";
            const auto zone=zones.find(key);
            if (zone==zones.end()) return "zone_input_required";
            if (zone_counts.size()>=limit) return "query_budget";
            active_zone=zone->second;
            zone_counts.push_back(active_zone[6]);
            stack.pop_back();
            return nullptr;
        }
        if (scene_version==7 && op.arg==63 && effect.phase==IntroEffect::released) {
            // Modes 0 and 1 differ on release. Accept only the observed
            // request made under script ownership. No hand position can
            // be inferred from this switch or from a script camera alone.
            if (!interface_pending(task) || camera_owner!=script || dialogue_owner!=script || speed_owner!=script ||
                op.type!=2 || op.mode || size!=1 || stack.back().type!=1 || stack.back().bits!=1)
                return "intro_interface_unverified";
            interface_tick=world_tick();
            stack.clear();
            return nullptr;
        }
        if (scene_version==7 && interface_tick && (op.arg==31 || op.arg==42 || op.arg==413))
            return "intro_hand_control_required";
        if (scene_version==7 && (op.arg==326 || op.arg==327) && op.type==0) {
            if (!size || stack.back().type!=1) return "bookmark_operand";
            const auto key=stack.back().bits;
            if (op.arg==326 && !op.mode && key<=2) return intro_special(task,key,stack);
            if (op.arg==326 && !op.mode && effect.hand_visible && (key==4 || key==5))
                return intro_hand_key(task,key,stack);
            if (key!=14 && key!=15) return "unverified_special";
            if (bookmark_commands.size()+bookmark_queries.size()>=limit) return "query_budget";
            if (op.arg==326) {
                bookmark_commands.push_back(key);
                bookmark_visible=key==14;
                stack.pop_back();
            } else {
                // Both probes report true even after hiding the bookmarks.
                // Never use this response to reconstruct the saved flag.
                bookmark_queries.push_back(key);
                stack.back()={6,1};
                bookmark_results.push_back(stack.back().bits);
            }
            return nullptr;
        }
        if (scene_version==8 && no_import && op.arg==243 && op.type==0) {
            if (!player_reads || valid_reads.empty() || valid_reads.back() || missing_import)
                return "import_context";
            if (size<3) return "import_coordinates";
            VectorBits point{};
            for (unsigned i=0;i<3;++i) {
                auto component=stack[size-3+i];
                if (component.type!=3 || !camera_component(component.bits) ||
                    (i!=1 && std::bit_cast<float>(component.bits)<0)) return "import_coordinates";
                point[i]=component.bits;
            }
            missing_import=point;
            requested_at=scene_update;
            stack.resize(size-3);
            return nullptr;
        }
        if (version==8 && empty_player && op.arg==190 && op.type==0) {
            if (!size || stack.back().type!=2 || stack.back().bits!=std::bit_cast<Word>(1.f))
                return "unverified_player";
            if (fallback_handle) {
                if (fallback_expired()) return "fallback_age_unverified";
                if (fallback_lookups.size()>=limit) return "query_budget";
                fallback_lookups.push_back(assigned_handle);
                if (assigned_handle) assigned_read_at=scene_update;
                stack.back()={4,assigned_handle};
                return nullptr;
            }
            if (player_reads>=limit) return "query_budget";
            ++player_reads;
            queried_at=scene_update;
            stack.back()={4,0};
            return nullptr;
        }
        if (fallback_handle && op.arg==80 && op.type==0) {
            if (assigned_handle || fallback_age() || !fallback_lookups.empty() || size!=2 ||
                stack[0].type!=2 || stack[0].bits!=std::bit_cast<Word>(1.f) ||
                stack[1].type!=4 || !fallback(stack[1].bits)) return "fallback_assignment";
            assigned_handle=fallback_handle;
            stack.clear();
            return nullptr;
        }
        if (scene_version==8 && no_import && op.arg==201 && op.type==0) {
            if (!assigned_handle || !written_key20 || fallback_stage || fallback_age() ||
                !fallback_lookups.empty() || !key20_reads.empty()) return "stage_context";
            if (size!=2 || stack[0].type!=4 || !assigned(stack[0].bits) || stack[1].type!=1)
                return "stage_operands";
            if (stack[1].bits!=12 && stack[1].bits!=13) return "stage_unverified";
            // This scalar describes the first exit only. The next process may
            // observe zero even with all three trailing flags still set.
            fallback_stage=stack[1].bits;
            stack.clear();
            return nullptr;
        }
        if (scene_version==8 && !op.type && (op.arg==510 || op.arg==484)) {
            // Only action-list reads were measured through age 44. Changes
            // to learning flags and unrelated handle queries retain their
            // own, shorter observation windows.
            if (!no_import || !released || fallback_stage!=13 || actions.size()!=ActionLists::capacity ||
                fallback_age()<1 || fallback_age()>(op.arg==510 ? 3u : 44u))
                return "learning_context";
            if (op.arg==510) {
                if (size!=3 || stack[0].type!=6 || stack[0].bits>1 || stack[1].type!=4 ||
                    !assigned(stack[1].bits) || stack[2].type!=1) return "learning_operands";
                if (stack[2].bits>=learning.size()) return "learning_group";
                if (learning_changes.size()>=limit) return "query_budget";
                learning[stack[2].bits]=stack[0].bits;
                learning_changes.push_back({stack[2].bits,stack[0].bits});
                stack.clear();
                return nullptr;
            }
            const bool missing=size==2 && stack[0].type==2 && !stack[0].bits;
            if (size!=2 || (!missing && (stack[0].type!=4 || !assigned(stack[0].bits))) || stack[1].type!=1)
                return "knowledge_operands";
            if (stack[1].bits>5 || (missing && stack[1].bits)) return "knowledge_action";
            if (knowledge_reads.size()>=limit) return "query_budget";
            const auto& group=actions.groups[0];
            const Word action=stack[1].bits;
            const Word known=!missing && std::find(group.begin(),group.end(),action)!=group.end();
            knowledge_reads.push_back({action,known});
            stack.resize(1);
            stack[0]={6,known};
            return nullptr;
        }
        if (scene_version==8 && (op.arg==18 || op.arg==19) && size>=2 &&
            stack[0].type==1 && stack[1].type==4) {
            const Word id=stack[1].bits,key=stack[0].bits;
            if (const auto row=opening_member(id)) {
                if (auto stop=opening_companions.property(*row,id,key,op,stack,*draw_clock.companion_origin()))
                    return stop;
                if (op.arg==19 && key==8)
                    placement105_property8.push_back({id,opening_companions.members[*row].scale});
                return nullptr;
            }
        }
        if (scene_version==8 && (op.arg==18 || op.arg==19) && size>=2 && stack[0].type==1 &&
            stack[0].bits==18 && stack[1].type==4 && negative_alignment(stack[1].bits)) {
            const Word id=stack[1].bits;
            if (!scaled_alignment(id)) return "companion_strength_draw_unverified";
            return strength.property(id,op,stack);
        }
        if (scene_version==8 && (op.arg==18 || op.arg==19) && size>=2 && stack[0].type==1 &&
            stack[0].bits==19 && stack[1].type==4 && placement105(stack[1].bits)) {
            const Word id=stack[1].bits;
            if (!alignment_target(id)) return "alignment_target";
            if (op.arg==19) {
                if (size!=3 || op.type!=2 || stack[2].type!=2 || !alignment.pending ||
                    alignment.handle!=id || !PlacedAlignment::measured_write(stack[2].bits))
                    return "alignment_write";
                alignment.value=stack[2].bits;
                alignment.written=true;
                alignment.pending=false;
                stack.clear();
                return nullptr;
            }
            if (alignment.pending || alignment.reads>=2) return "alignment_read";
            if (size==4 && op.type==2 && alignment.paired && !alignment.reads &&
                stack[2].type==1 && stack[2].bits==19 && stack[3].type==4 && stack[3].bits==id) {
                alignment.paired=false;
                alignment.pending=true;
            } else if (size!=2 || op.type || alignment.paired) return "alignment_pair";
            alignment.handle=id;
            ++alignment.reads;
            stack.pop_back();
            stack.back()={2,alignment.value};
            return nullptr;
        }
        if (scene_version==8 && relative_handle && (op.arg==18 || op.arg==19) &&
            size>=2 && stack[1].type==4 && relative_creature(stack[1].bits)) {
            const auto key=stack[0].bits;
            if (stack[0].type!=1 || !relative_property(key,stack[1].bits))
                return "relative_property_key";
            const auto age=scene_update-records.at(relative_handle-1).created_at;
            const Word first=relative_leash && relative_tattoo_one ? 2u : 1u;
            if (age<first || age>first+4) return "relative_property_age";
            const Word mask=1u<<(key-18);
            if (op.arg==19) {
                if (size!=3 || op.type!=2 || stack[2].type!=2 || relative_pending!=key)
                    return "relative_property_pair";
                if (!RelativeValues::measured(key,stack[2].bits)) return "relative_property_value";
                relative_values.field(key)=stack[2].bits;
                relative_writes|=mask;
                relative_pending.reset();
                stack.clear();
                return nullptr;
            }
            if (relative_pending) return "relative_property_pair";
            if (relative_reads>=limit) return "relative_property_budget";
            if (size==4 && op.type==2 && relative_pair==key && stack[2].type==1 &&
                stack[2].bits==key && stack[3].type==4 && stack[3].bits==relative_handle) {
                if ((relative_writes&mask) || age!=first) return "relative_property_repeat";
                relative_pair.reset();
                relative_pending=key;
            } else if (size!=2 || op.type || relative_pair) return "relative_property_pair";
            ++relative_reads;
            last_relative_read=scene_update;
            stack.pop_back();
            stack.back()={2,relative_values.field(key)};
            return nullptr;
        }
        if (scene_version==8 && op.arg==18 && size>=2 && stack[size-2].type==1 &&
            stack[size-2].bits==8 && stack.back().type==4 && placement105(stack.back().bits)) {
            const auto id=stack.back().bits;
            const auto bits=companion_scalar(id);
            if (!bits || pending_companion_write) return "companion_property_context";
            if (size==4 && op.type==2 && stack[0].type==1 && stack[0].bits==8 &&
                stack[1].type==4 && stack[1].bits==id && next_op &&
                next_op->op==Pop && next_op->mode==1 && next_op->type==1 && !next_op->arg) {
                for (const auto& pair:placement105_property8)
                    if (pair[0]==id) return "companion_property_repeat";
                pending_companion_write=id;
            } else if (size!=2 || op.type) return "companion_property_read";
            stack.pop_back();
            stack.back()={2,*bits};
            return nullptr;
        }
        if (scene_version==8 && op.arg==19 && pending_companion_write) {
            if (size!=3 || op.type!=2 || stack[0].type!=1 || stack[0].bits!=8 ||
                stack[1].type!=4 || stack[1].bits!=*pending_companion_write || stack[2].type!=2)
                return "companion_property_pair";
            const auto bits=stack[2].bits;
            const bool unit=alignment.scale_pair && bits==std::bit_cast<Word>(1.f) &&
                            negative_alignment(*pending_companion_write);
            if (!unit && bits!=std::bit_cast<Word>(.6f) && bits!=std::bit_cast<Word>(.8f))
                return "companion_property_value";
            alignment.scale_pair=false;
            placement105_property8.push_back({*pending_companion_write,bits});
            pending_companion_write.reset();
            stack.clear();
            return nullptr;
        }
        if (scene_version==8 && no_import && op.arg==68 && op.type==0) {
            if (size==5 && stack[0].type==4 && placement105(stack[0].bits)) {
                const auto id=stack[0].bits;
                const auto& record=records[id-1];
                const auto unit=std::bit_cast<Word>(1.f);
                if (const auto row=opening_member(id)) {
                    auto failure=opening_companions.action(*row,id,stack,placement105_actions);
                    if (!failure && *row==2 && opening_companions.members[2].actions==3)
                        opening_starter=task;
                    return failure;
                }
                if (scaled_alignment(id) && strength.current(id)==unit) {
                    if (stack[1].type!=1 || stack[2].type!=1 || stack[3].type!=1 ||
                        stack[4].type!=2 || stack[3].bits!=1 || stack[4].bits!=unit)
                        return "placed_action_value";
                    auto [it,created]=placement105_actions.try_emplace(id);
                    if (!it->second.append_named(stack[1].bits,stack[2].bits)) {
                        if (created) placement105_actions.erase(it);
                        return "named_action_order";
                    }
                    stack.clear();
                    return nullptr;
                }
                if (scene_update-record.created_at!=(record.subtype==12 ? 3u : 2u) ||
                    !std::any_of(placement105_property8.begin(),
                    placement105_property8.end(),[id](auto v){
                        return v[0]==id && v[1]!=std::bit_cast<Word>(1.f);
                    }))
                    return "placed_action_context";
                if (stack[1].type!=1 || stack[2].type!=1 || stack[3].type!=1 || stack[4].type!=2 ||
                    stack[1].bits!=1 || stack[2].bits!=21 || stack[3].bits!=1 ||
                    stack[4].bits!=std::bit_cast<Word>(1.f)) return "placed_action_value";
                if (!placement105_actions[id].append(stack[1].bits,stack[2].bits))
                    return "placed_action_repeat";
                stack.clear();
                return nullptr;
            }
            if (fallback_stage!=13 || fallback_age() || !fallback_lookups.empty() ||
                !key20_reads.empty()) return "action_context";
            if (size!=5 || stack[0].type!=4 || !assigned(stack[0].bits) || stack[1].type!=1 ||
                stack[2].type!=1 || stack[3].type!=1 || stack[4].type!=2) return "action_operands";
            if (stack[3].bits!=1 || stack[4].bits!=std::bit_cast<Word>(1.f)) return "action_value";
            if (!actions.append(stack[1].bits,stack[2].bits)) return "action_unverified";
            stack.clear();
            return nullptr;
        }
        // Initial properties measured on a newly assigned CI creature. The
        // copy used for the pending write stays below the returned float.
        if (scene_version==8 && op.arg==18 && op.type==2 && next_op &&
            next_op->op==Pop && next_op->mode==1 && next_op->type==1 && !next_op->arg &&
            size==4 && stack[0].type==1 && stack[1].type==4 && assigned(stack[1].bits) &&
            !fallback_age() && stack[2].type==1 && stack[2].bits==stack[0].bits &&
            stack[3].type==4 && assigned(stack[3].bits)) {
            const Word key=stack[0].bits;
            if (key==20 && !written_key20 && !discarded_key20) {
                discarded_key20=true;
                stack.resize(2);
                stack.push_back({2,std::bit_cast<Word>(.22f)});
                return nullptr;
            }
            if (stage_key(key) && !stage_settings.contains(key) && !pending_stage_key &&
                fallback_lookups.empty() && key20_reads.empty()) {
                pending_stage_key=key;
                stack.resize(2);
                stack.push_back({2,initial_stage_bits(key)});
                return nullptr;
            }
        }
        if (assigned_handle && op.type==2 && (op.arg==18 || op.arg==19) && size>=1 &&
            stack[0].type==1 && stage_key(stack[0].bits)) {
            const auto key=stack[0].bits;
            const bool write=op.arg==19;
            if (size!=(write?3u:2u) || stack[1].type!=4 || !assigned(stack[1].bits))
                return "stage_property";
            if (write) {
                if (pending_stage_key!=key || fallback_age() || stack[2].type!=2 ||
                    (stack[2].bits!=0 && stack[2].bits!=std::bit_cast<Word>(1.f)) ||
                    (key==4 && stack[2].bits)) return "stage_value";
                stage_settings[key]=stack[2].bits;
                stage_writes.push_back({key,stack[2].bits});
                pending_stage_key.reset();
                stack.clear();
            } else {
                if (!stage_settings.contains(key)) return "stage_initial_required";
                if (fallback_expired()) return "fallback_age_unverified";
                if (stage_reads.size()>=limit) return "query_budget";
                const auto bits=stage_read(key,stage_settings.at(key));
                stage_reads.push_back({key,bits});
                stack.assign(1,Value{2,bits});
            }
            return nullptr;
        }
        const auto set_highlight=version==7 ? 334u : 327u;
        const auto release_highlight=version==7 ? 159u : 152u;
        if (scene_version==7 && !op.type && op.arg==159 && size && stack.back().type==4 &&
            field(stack.back().bits)) {
            const auto id=stack.back().bits;
            if (!task || !field_owners.contains(id) || field_owners.at(id)!=task) return "field_owner";
            field_owners.erase(id);
            detached.push_back(id);
            stack.pop_back();
            return nullptr;
        }
        if (scene_version==version && !op.type && (op.arg==set_highlight || op.arg==release_highlight)) {
            const auto count=op.arg==set_highlight ? 3u : 1u;
            if (size>=count && stack[size-count].type==4 && highlight(stack[size-count].bits)) {
                const auto arg=stack.data()+size-count;
                auto& row=highlights.rows.at(records[arg[0].bits-1].row);
                if (!task || task!=row.owner) return "highlight_owner";
                if (op.arg==set_highlight) {
                    if (arg[1].type!=1 || arg[2].type!=1 || arg[2].bits>4 ||
                        (version==7 && arg[2].bits>3))
                        return "highlight_properties";
                    row.script_id=arg[1].bits;
                    row.category=arg[2].bits;
                } else {
                    // This keeps the object on task exit. A held script
                    // reference is still visible to the exclusion filter.
                    row.temporary=false;
                }
                stack.resize(size-count);
                return nullptr;
            }
        }
        if (assigned_handle && op.arg==152 && op.type==0) {
            if (size!=1 || stack[0].type!=4 || !assigned(stack[0].bits)) return "release_operand";
            if (released || !plain_key_read || fallback_age() || !fallback_lookups.empty() ||
                !key20_reads.empty() || !stage_reads.empty()) return "release_context";
            if (stage_settings.at(1)!=std::bit_cast<Word>(1.f) || stage_settings.at(4)!=0 ||
                stage_settings.at(32)!=std::bit_cast<Word>(1.f) || stage_settings.at(35)!=0)
                return "release_settings";
            released=true;
            stack.clear();
            return nullptr;
        }
        const bool reading_nearby=op.arg==18 && size>=2 && stack[size-2].type==1 &&
            stack[size-2].bits==25 && stack.back().type==4 && nearby(stack.back().bits);
        if (!reading_nearby && assigned_handle && op.type==0 && op.arg==18 && stage_settings.size()==4) {
            if (plain_key_read || !written_key20 || fallback_age() || size!=2 ||
                stack[0].type!=1 || stack[0].bits!=20 || stack[1].type!=4 ||
                !assigned(stack[1].bits)) return "stage_plain_key";
            stack.assign(1,Value{2,*written_key20});
            plain_key_read=true;
            return nullptr;
        }
        if (!reading_nearby && assigned_handle && op.type==2 && (op.arg==18 || op.arg==19)) {
            const bool write=op.arg==19;
            if (!write && !written_key20 && size==4 && stack[2].type==1 && stack[2].bits==20 &&
                stack[3].type==4 && assigned(stack[3].bits)) return "fallback_initial_required";
            if (size!=(write ? 3u : 2u) || stack[0].type!=1 || stack[0].bits!=20 ||
                stack[1].type!=4 || !assigned(stack[1].bits)) return "fallback_property";
            if (write) {
                if (!discarded_key20 || written_key20 || fallback_age() || stack[2].type!=2 ||
                    stack[2].bits!=std::bit_cast<Word>(1.f)) return "fallback_value";
                written_key20=stack[2].bits;
                stack.clear();
            } else {
                if (!written_key20) return "fallback_initial_required";
                if (fallback_expired()) return "fallback_age_unverified";
                if (key20_reads.size()>=limit) return "query_budget";
                key20_reads.push_back(stage_read(20,*written_key20));
                stack.assign(1,Value{2,key20_reads.back()});
            }
            return nullptr;
        }
        if (ground && op.arg==(version==7?82u:79u) && op.type==0) {
            if (!size || stack.back().type!=1 || stack.back().bits>=focus.size())
                return "focus_index";
            if (size>126) return "result_stack_full";
            if (focus_ids.size()>=limit) return "query_budget";
            const Word id=stack.back().bits;
            stack.pop_back();
            focus_ids.push_back(id);
            for (Word bits:focus[id]) {
                stack.push_back({3,bits});
                focus_words.push_back(bits);
            }
            return nullptr;
        }
        const auto type_query=version==7 ? 220u : 213u;
        if (scene_version==version && (op.arg==type_query || op.arg==type_query+1) && op.type==0) {
            if (version==8 && size && stack.back().type==4 && relative_creature(stack.back().bits)) {
                const auto& item=records.at(relative_handle-1);
                const Word measured_age=relative_leash && relative_tattoo_one ? 2u : relative_name ? 1u : 0u;
                // The caller observes the object one turn after the child returns.
                if (scene_update-item.created_at>measured_age && !after_relative_pause() &&
                    (!relative_reads || scene_update-last_relative_read>1)) return "relative_creature_age";
                stack.back()={1,op.arg==type_query ? 47u : item.subtype};
                return nullptr;
            }
            if (version==8 && size && stack.back().type==4 && ci_feature(stack.back().bits)) {
                const auto& item=records[stack.back().bits-1];
                if (stale_feature(stack.back().bits)) return "feature_query_age";
                stack.back()={1,op.arg==type_query ? 3u : item.subtype};
                return nullptr;
            }
            if (version==8 && size && stack.back().type==4 && placement105(stack.back().bits)) {
                const auto& item=records[stack.back().bits-1];
                if (!named_companion(stack.back().bits) && (item.subtype==12 || scene_update-item.created_at>1))
                    return "companion_type_unverified";
                stack.back()={1,op.arg==type_query ? placement105_classes.at(item.row) : item.subtype};
                return nullptr;
            }
            if (version==8 && size && stack.back().type==4 && placement(stack.back().bits)) {
                stack.back()={1,op.arg==type_query ? 8u : 7u};
                return nullptr;
            }
            if (size && stack.back().type==4 && field(stack.back().bits)) {
                if (stale_ci_field(stack.back().bits)) return "zone_age";
                stack.back()={1,op.arg==type_query ? 14u : 9999u};
                return nullptr;
            }
            if (size && stack.back().type==4 && is_placed(stack.back().bits)) {
                const bool on_ground=records[stack.back().bits-1].subtype==5;
                stack.back()={1,op.arg==type_query ? (on_ground?8u:0u) : (on_ground?5u:9999u)};
                return nullptr;
            }
            if (size && stack.back().type==4 && highlight(stack.back().bits)) {
                if (highlights.queries.size()>=limit) return "query_budget";
                const auto result=op.arg==type_query ? Highlights::type : (version==7 ? 1u : 0u);
                stack.back()={1,result};
                highlights.queries.push_back(result);
                return nullptr;
            }
            if (version==7) return "highlight_type_required";
            if (!size || stack.back().type!=4 || !flower(stack.back().bits)) return "flower_type_required";
            if (flower_queries.size()>=limit) return "query_budget";
            const auto& item=flowers.at(records[stack.back().bits-1].row);
            if (op.arg==214 && !item.subtype) return "flower_unknown_subtype";
            const auto result=op.arg==213 ? Flowers::script_type : *item.subtype;
            stack.back()={1,result};
            flower_queries.push_back(result);
            return nullptr;
        }
        if (version==7 && scene_version==7 && op.arg==16 && !op.type) {
            if (!task || !waits_enabled || size!=1 || stack[0].type!=4 || !placed_subtype5(stack[0].bits))
                return "click_target";
            const auto sample=clicked_at.find(scene_update+1);
            if (sample==clicked_at.end()) return "click_input_required";
            const auto selected=!click_clears.empty() && click_clears.back()[0]==scene_update+1
                                ? 0u : sample->second;
            if (selected && !placed_subtype5(selected)) return "click_unknown_selection";
            if (click_queries.size()>=limit) return "click_query_budget";
            click_queries.push_back({scene_update+1,task,stack[0].bits,selected});
            stack[0]={6,Word(selected==stack[0].bits)};
            return nullptr;
        }
        if (version==7 && scene_version==7 && op.arg==156 && !op.type) {
            if (size) return "click_clear_stack";
            if (last_cleared_query==click_queries.size() || click_queries.back()[0]!=scene_update+1 ||
                click_queries.back()[1]!=task) return "click_query_required";
            if (click_clears.size()>=limit) return "click_clear_budget";
            // The input snapshot is immutable. Clearing affects only
            // subsequent queries in the same update, across all tasks.
            click_clears.push_back({scene_update+1,task,click_queries.back()[3]});
            last_cleared_query=click_queries.size();
            return nullptr;
        }
        if (version==7 && scene_version==7 && op.arg==34 && !op.type) {
            if (!task || !waits_enabled || size!=4 || stack[0].type!=4 ||
                !placed_subtype5(stack[0].bits))
                return "worker_focus_target";
            for (unsigned i=1;i<=3;++i)
                if (stack[i].type!=3 || !camera_component(stack[i].bits))
                    return "worker_focus_point";
            if (placed_focus.size()>=limit) return "worker_focus_budget";
            // Subtype 5 stores the heading of the horizontal displacement.
            // Use the two reported world points, not a difference of cell IDs.
            const Word id=stack[0].bits;
            const auto& origin=records[id-1];
            const float dx=std::bit_cast<float>(stack[1].bits)-std::bit_cast<float>(origin.x);
            const float dz=std::bit_cast<float>(stack[3].bits)-std::bit_cast<float>(origin.z);
            if (dx==0 && dz==0) return "worker_focus_coincident";
            float heading=static_cast<float>(std::atan2(double(dz),double(dx)));
            if (heading<0) heading+=2.f*std::numbers::pi_v<float>;
            const Word yaw=std::bit_cast<Word>(heading);
            placed_yaw[id]=yaw;
            placed_focus.push_back({scene_update+1,task,id,
                                    stack[1].bits,stack[2].bits,stack[3].bits,yaw});
            stack.clear();
            return nullptr;
        }
        if (op.arg==(version==7?256u:249u) && op.type==0) {
            if (!size || stack.back().type!=4) return "valid_object_required";
            const Word id=stack.back().bits;
            const bool observed_again=follower_expression && scene_version==8 && size==1 &&
                assigned(id) && fallback(id) && fallback_age()==12;
            if (fallback(id) && fallback_expired() && !observed_again) return "fallback_age_unverified";
            if (stale_ci_field(id)) return "zone_age";
            if (stale_feature(id)) return "feature_query_age";
            if (placement105(id) && scene_update-records[id-1].created_at>1 && !named_companion(id))
                return "placement105_age";
            if (id && !marker(id) && !scene_timer(id) && !fallback(id) && !nearby(id) && !is_placed(id) && !field(id) &&
                !placement105(id) && !flower(id) && !highlight(id) && !ci_feature(id) && !relative_creature(id))
                return "valid_unknown_object";
            if (valid_reads.size()>=limit) return "query_budget";
            valid_reads.push_back(id!=0);
            if (scene_version==8 && (assigned(id) || watched_relative(id)) && task && size==1)
                observer_validation=std::array{scene_update,task,script,id};
            stack.back()={6,static_cast<Word>(id!=0)};
            return nullptr;
        }
        if (scene_version==7 && !op.type && (op.arg==247 || op.arg==325)) {
            const bool write=op.arg==325;
            const unsigned arity=write ? 3u : 2u;
            if (!ground || !task || world_fields) return "belief_scene_required";
            if (size<arity) return "belief_arity";
            const auto arg=stack.data()+size-arity;
            if (arg[0].type!=4 || !town(arg[0].bits)) return "belief_town";
            const Word id=records[arg[0].bits-1].town_id;
            if (!beliefs.contains(id)) return "belief_initial_required";
            if (arg[1].type!=2 || (arg[1].bits && arg[1].bits!=std::bit_cast<Word>(1.f)))
                return "belief_player";
            if (belief_events.size()>=limit) return "belief_budget";
            const Word player=arg[1].bits!=0;
            auto& b=beliefs.at(id);
            if (write) {
                const auto factor=std::bit_cast<float>(arg[2].bits);
                if (arg[2].type!=2 || !(factor>=0 && factor<=2)) return "belief_factor";
                b.value[player]=std::min(10.f,factor*b.value[b.owner]);
                b.dirty=true;
            }
            const Word bits=std::bit_cast<Word>(b.value[player]);
            belief_events.push_back({scene_update+1,id,player,op.arg,bits});
            stack.resize(size-arity);
            if (!write) stack.push_back({2,bits});
            return nullptr;
        }
        const Word set=version==7 ? 341u : 334u, get=version==7 ? 234u : 227u;
        if (op.type==0 && (op.arg==set || op.arg==get)) {
            const auto count=op.arg==set?3u:2u;
            if (size<count) return "desire_arity";
            const auto arg=stack.data()+size-count;
            const auto handle=arg[0].bits;
            if (arg[0].type!=4 || !handle || handle>records.size() ||
                records[handle-1].kind!=Kind::town) return "desire_town_required";
            const Word slot=arg[1].bits;
            if (arg[1].type!=1 || (slot!=5 && slot!=6 && slot!=8)) return "desire_slot";
            const Word id=records[handle-1].town_id;
            const auto key=std::pair{id,slot};
            if (op.arg==set) {
                if (arg[2].type!=2 || !(std::abs(std::bit_cast<float>(arg[2].bits))<=1.f))
                    return "desire_boost";
                if (changes.size()>=limit) return "desire_budget";
                desires[key].boost=arg[2].bits;
                changes.push_back({id,slot,arg[2].bits});
                stack.resize(size-count);
            } else {
                if (!desires.contains(key) || !desires.at(key).base) return "desire_base_required";
                if (slot==5 && slot_five_stale) return "desire_update_required";
                if (desire_reads.size()>=limit) return "desire_budget";
                const auto& d=desires.at(key);
                const auto bits=std::bit_cast<Word>(std::bit_cast<float>(*d.base)+std::bit_cast<float>(d.boost));
                desire_reads.push_back(bits);
                stack.resize(size-1);
                stack.back()={2,bits};
            }
            return nullptr;
        }
        if (scene_version==7 && !op.type && (op.arg==3 || op.arg==4)) {
            if (dialogue_owner!=script || camera_owner!=script || speed_owner!=script)
                return "camera_control_required";
            if (size!=4 || stack[3].type!=2) return "camera_move_arity";
            const auto axis=op.arg-3;
            if (follow) {
                if (shore && shore->playing && task==shore->task && follow->task==task && !op.mode) {
                    if (!follow->sea_moves && world_tick()!=shore->tick) return "camera_move_order";
                    VectorBits end{};
                    for (unsigned i=0;i<3;++i) {
                        const float z=std::bit_cast<float>(stack[i].bits);
                        const bool far=axis && i==2 && sound_cut(task) && follow->sea_moves==14 &&
                                       z>4096.f && z<=8192.f;
                        if (stack[i].type!=3 || (!camera_component(stack[i].bits) && !far)) return "camera_vector";
                        end[i]=stack[i].bits;
                    }
                    if (sound_cut(task) || closeup(task)) {
                        // Both cuts replace the starts on one tick, from
                        // rest and before the terrain correction.
                        const bool near=closeup(task);
                        const Word seconds=near ? (axis ? 30u : 20u) : (axis ? 4u : 10u);
                        if (follow->sea_moves!=(near ? 16 : 13)+axis || !pending[0] ||
                            bool(pending[1])!=bool(axis) || stack[3].bits!=std::bit_cast<Word>(float(seconds)))
                            return near ? "intro_hand_motion" : "intro_sound_motion";
                        if (!axis) follow->departure={};
                        auto& path=follow->departure[axis];
                        path.paths[axis]=CameraFlight::Path{*pending[axis],end};
                        path.live_step=path.issued=scene_update;
                        path.duration=seconds*1000;
                        follow->stationary=false;
                        ++follow->sea_moves;
                        stack.clear();
                        return nullptr;
                    }
                    if (follow->sea_moves==11 && effect.phase==IntroEffect::released &&
                        task==intro.task && world_tick()==effect.tick+45) {
                        if (axis || !pending[0] || pending[1] || stack[3].bits!=std::bit_cast<Word>(20.f))
                            return "intro_eye_motion";
                        follow->departure={};
                        auto& eye=follow->departure[0];
                        eye.paths[0]=CameraFlight::Path{*pending[0],end};
                        eye.live_step=eye.issued=scene_update;
                        eye.duration=20000;
                        follow->stationary=false;
                        ++follow->sea_moves;
                        stack.clear();
                        return nullptr;
                    }
                    if (follow->sea_moves==12 && interface_tick && intro.task==task) {
                        if (axis!=1 || world_tick()!=interface_tick+5 || pending[0] || pending[1] ||
                            follow->departure[1].active() || stack[3].bits!=std::bit_cast<Word>(4.5f))
                            return "intro_focus_motion";
                        auto& target=follow->departure[1];
                        target.paths[1]=CameraFlight::Path{follow->fixed_focus,end};
                        target.live_step=target.issued=scene_update;
                        target.duration=4500;
                        ++follow->sea_moves;
                        stack.clear();
                        return nullptr;
                    }
                    if (follow->sea_moves>=3 && !landing_cut(task) && !greeting_cut(task)) {
                        if (!greeting || task!=greeting->task || greeting->stage!=6 ||
                            follow->sea_moves<7 || speech_commands.empty()) return "camera_landing_order";
                        const auto& line=speech_commands.back();
                        if (follow->sea_moves<=8) {
                            if (line!=std::array<Word,5>{world_tick(),task,4415,7,61})
                                return "camera_landing_order";
                        } else {
                            if (world_tick()<20 || line!=std::array<Word,5>{world_tick()-20,task,4416,7,62})
                                return "camera_departure_order";
                            const auto& listener=records.at(landing->ids[0]-1);
                            if (axis && end!=VectorBits{listener.x,listener.requested_y,listener.z})
                                return "camera_departure_focus";
                        }
                    }
                    if (!follow->sea_path(axis,scene_update,end,std::bit_cast<float>(stack[3].bits),pending))
                        return "camera_shore_path";
                    stack.clear();
                    return nullptr;
                }
                if (follow->task!=task || !follow->reset || world_tick()!=follow->issued+25 ||
                    !pending[axis] || op.mode) return "camera_move_order";
                VectorBits end{};
                for (unsigned i=0;i<3;++i) {
                    if (stack[i].type!=3 || !camera_component(stack[i].bits)) return "camera_vector";
                    end[i]=stack[i].bits;
                }
                if (!follow->set_path(axis,scene_update,*pending[axis],end,std::bit_cast<float>(stack[3].bits)))
                    return "camera_move_duration";
                stack.clear();
                return nullptr;
            }
            const bool redirect=flight.can_retarget(scene_update);
            if (!redirect && (!pending[axis] || flight.paths[axis] || (axis && !flight.paths[0]) ||
                (flight.active() && flight.issued!=scene_update))) return "camera_move_order";
            const float seconds=std::bit_cast<float>(stack[3].bits);
            if (redirect ? seconds!=10 : (seconds!=2 && seconds!=24)) return "camera_move_duration";
            const auto duration=Word(seconds)*1000;
            if (!redirect && ((flight.active() && flight.duration!=duration) ||
                (!flight.following.empty() && seconds!=24) ||
                (!flight.samples.empty() && flight.seconds(flight.samples.rbegin()->second)>seconds)))
                return "camera_move_clock";
            VectorBits point{};
            for (unsigned i=0;i<3;++i) {
                if (stack[i].type!=3 || !camera_component(stack[i].bits)) return "camera_vector";
                point[i]=stack[i].bits;
            }
            if (redirect) {
                if (auto stop=flight.retarget(scene_update,axis,point)) return stop;
                if (axis) for (unsigned i=0;i<2;++i) camera_state[i]=flight.paths[i]->start;
                stack.clear();
                return nullptr;
            }
            flight.paths[axis]=CameraFlight::Path{*pending[axis],point};
            flight.duration=duration;
            flight.issued=scene_update;
            stack.clear();
            return nullptr;
        }
        if (op.type==0 && (op.arg==1 || op.arg==2 || op.arg==5 || op.arg==6)) {
            if (dialogue_owner!=script || camera_owner!=script || speed_owner!=script)
                return "camera_control_required";
            if (op.arg<=2) {
                const bool post_intro=effect.phase==IntroEffect::released && intro.task==task &&
                    follow && ((world_tick()==effect.tick+45 && follow->sea_moves==10+op.arg) ||
                               (sound_cut(task) && follow->sea_moves==12+op.arg) ||
                               (closeup(task) && follow->sea_moves==15+op.arg));
                const bool cut=shore && shore->playing && shore->task==task && follow &&
                    follow->task==task && follow->active && follow->reset && follow->replacements==2 &&
                    !op.mode && size==3 && !pending[1] && pending[0].has_value()==(op.arg==2) &&
                    (post_intro || (hand_cut(task) && follow->sea_moves==15) ||
                     (!follow->sea_moves && shore->tick==world_tick() && shore->tick>=21 &&
                      whale_wait(task,shore->tick-21)) || (follow->sea_moves==3 && landing_cut(task)) ||
                     (follow->sea_moves==5 && greeting_cut(task)) ||
                     (follow->sea_moves==6 && greeting && greeting->stage==6 &&
                      greeting->task==task && world_tick()==greeting->tick+30));
                const bool repeat=follow && follow->reset && follow->replacements==op.arg-1 &&
                    pending[0] && pending[1] && motion.at(follow->id).restarted_at==world_tick() &&
                    motion.at(follow->id).copied_target;
                if (flight.active() && !cut && (!follow || follow->task!=task || !follow->active ||
                    world_tick()!=follow->issued+25 || size!=3 || op.mode ||
                    (!repeat && (follow->reset || pending[0].has_value()!=(op.arg==2)))))
                    return "camera_move_retarget";
                if (size<3) return "camera_arity";
                if (camera_commands.size()>=limit) return "camera_budget";
                VectorBits point{};
                for (unsigned i=0;i<3;++i) {
                    const auto v=stack[size-3+i];
                    // Only this look-at point is outside the playable map.
                    const float z=std::bit_cast<float>(v.bits);
                    const bool distant=cut && post_intro && op.arg==2 && i==2 && z>4096.f && z<=8192.f;
                    if (v.type!=3 || (!camera_component(v.bits) && !distant)) return "camera_vector";
                    point[i]=v.bits;
                }
                if (pending[op.arg-1] && !repeat) return "camera_pending";
                if (repeat) ++follow->replacements;
                pending[op.arg-1]=point;
                if (follow && op.arg==2) {
                    follow->reset=true;
                    if (cut && (follow->sea_moves==6 || follow->sea_moves==15))
                        follow->hold(*pending[0],*pending[1]);
                    if (cut && post_intro) follow->fixed_focus=point;
                }
                camera_commands.push_back({op.arg,point[0],point[1],point[2]});
                stack.resize(size-3);
            } else {
                const auto axis=op.arg-5;
                auto value=camera_state[axis];
                if (effect.sampled) value=effect.pose()[axis];
                else if (follow) value=follow->pose[axis];
                else if (flight.paths[axis] && scene_update>flight.issued) {
                    value=flight.sample(scene_update,axis);
                    if (!value) return "camera_clock_required";
                }
                if (!value) return "camera_initial_required";
                if (size>125) return "result_stack_full";
                if (camera_reads.size()>=limit*3) return "camera_budget";
                for (auto bits:*value) {
                    camera_reads.push_back(bits);
                    stack.push_back({3,bits});
                }
            }
            return nullptr;
        }
        auto allocate = [&](Record record, std::size_t count) -> const char* {
            if (records.size()>=limit) return "object_budget";
            records.push_back(record);
            stack.resize(size-count);
            stack.push_back({4,static_cast<Word>(records.size())});
            return nullptr;
        };
        if (scene_version==8 && local_query==LocalQuery::oriented_feature && !op.type && op.arg==245) {
            if (!ground || !task || oriented.handle || size!=9 || stack[0].type!=2 || stack[0].bits ||
                stack[1].type!=7 || stack[2].type!=2 || stack[2].bits!=std::bit_cast<Word>(-90.f) ||
                stack[3].type!=2 || stack[3].bits!=std::bit_cast<Word>(.8f) ||
                stack[4].type!=1 || stack[4].bits!=3 || stack[5].type!=1 || stack[5].bits!=95 ||
                !next_op || next_op->op!=OffsetPop) return "feature_arguments";
            for (unsigned i=6;i<9;++i) {
                const auto v=std::bit_cast<float>(stack[i].bits);
                if (stack[i].type!=3 || !(v>=0 && v<=(i==7 ? 53.f : 4096.f)))
                    return "feature_coordinates";
            }
            const auto x=fixed(std::bit_cast<float>(stack[6].bits));
            const auto z=fixed(std::bit_cast<float>(stack[8].bits));
            const auto p=ground->ci_assigned_position(x,z);
            const auto radians=std::bit_cast<float>(stack[2].bits)*(std::numbers::pi_v<float>/180.f);
            const auto scale=stack[3].bits;
            if (auto failure=allocate({Kind::ci_feature,p[0],p[1],p[2],0,scene_update,95,0,0,x,z},7))
                return failure;
            oriented={stack.back().bits,task,scale};
            feature_cells.push_back({oriented.handle,x,z});
            feature_angles.emplace(oriented.handle,std::bit_cast<Word>(radians));
            return nullptr;
        }
        if (offset_placements && scene_version==8 && !op.type && op.arg==245) {
            if (!ground || !task || size!=9 || stack[0].type!=2 || stack[1].type!=7 ||
                stack[0].bits!=std::bit_cast<Word>(float(offset_objects.size())) ||
                stack[2].type!=2 || stack[2].bits || stack[3].type!=2 ||
                stack[3].bits!=std::bit_cast<Word>(1.f) || stack[4].type!=1 || stack[4].bits!=8 ||
                stack[5].type!=1 || stack[5].bits!=7 || !next_op || next_op->op!=OffsetPop ||
                offset_objects.size()>=4) return "offset_placement_arguments";
            if (!offset_objects.empty()) {
                const auto& last=offset_objects.back();
                if (last.owner!=task || last.created+1!=scene_update || last.settings!=3)
                    return "offset_placement_order";
            } else if (!offset_ready(task)) return "offset_placement_order";
            for (Word i=6;i<9;++i) {
                const auto v=std::bit_cast<float>(stack[i].bits);
                if (stack[i].type!=3 || !std::isfinite(v) || v<0 || v>(i==7?170:4096))
                    return "offset_placement_position";
            }
            const auto x=fixed(std::bit_cast<float>(stack[6].bits));
            const auto z=fixed(std::bit_cast<float>(stack[8].bits));
            for (const auto& past:offset_objects)
                if (past.x==x && past.z==z) return "offset_duplicate";
            for (const auto& past:scaled_attempts)
                if (past[1]==x && past[2]==z) return "offset_duplicate";
            const auto position=ground->ci_assigned_position(x,z);
            if (auto stop=allocate({Kind::scaled,position[0],position[1],position[2],0,scene_update,7,0,0,x,z},7))
                return stop;
            offset_objects.push_back({stack.back().bits,task,scene_update,x,z});
            return nullptr;
        }
        if (placing_markers && scene_version==8 && !op.type && op.arg==245) {
            if (!ground || size!=9 || stack[0].type!=2 || stack[1].type!=7 ||
                stack[2].type!=2 || stack[2].bits || stack[3].type!=2 ||
                stack[3].bits!=std::bit_cast<Word>(1.f) || stack[4].type!=1 || stack[4].bits!=8 ||
                stack[5].type!=1 || stack[5].bits!=59 || !next_op || next_op->op!=OffsetPop ||
                scaled_attempts.size()>=14) return "placement_arguments";
            for (Word i=6;i<9;++i) {
                const auto v=std::bit_cast<float>(stack[i].bits);
                if (stack[i].type!=3 || !std::isfinite(v) || (i!=7 && (v<0 || v>4096)))
                    return "placement_position";
            }
            const Word x=fixed(std::bit_cast<float>(stack[6].bits));
            const Word z=fixed(std::bit_cast<float>(stack[8].bits));
            // Coincident cells yielded a null handle with and without
            // settings. Do not consume a new identity on that path.
            for (const auto& past:scaled_attempts) {
                if (past[1]!=x || past[2]!=z) continue;
                stack.resize(2);
                stack.push_back({4,0});
                scaled_attempts.push_back({0,x,z,0});
                return nullptr;
            }
            if (auto stop=allocate({Kind::scaled,0,0,0,0,scene_update,59,0,0,x,z},7)) return stop;
            scaled_attempts.push_back({stack.back().bits,x,z,128});
            return nullptr;
        }
        if (scene_version==8 && !op.type && op.arg==66) {
            if (!task || !ground || !released || fallback_stage!=13 || !assigned_handle)
                return "relative_creature_model";
            if (relative_handle) return "relative_creature_already_created";
            if (size!=9 || stack[0].type!=2 || stack[0].bits || stack[1].type!=7 ||
                !next_op || next_op->op!=OffsetPop || next_op->mode!=2 || next_op->type!=2 || next_op->arg)
                return "relative_creature_destination";
            if (stack[2].type!=4 || !assigned(stack[2].bits) || fallback_age()<2 || fallback_age()>4 ||
                !written_key20)
                return "relative_creature_source";
            // With the widescreen command at age two, this copy observes
            // the same source fields one and two updates later. Do not
            // change the simulation clock or assume a general pause.
            if (widescreen_task && (source_age_at_wide!=2 || fallback_age()<3))
                return "relative_creature_wide_age";
            if (stack[3].type!=2 || stack[3].bits!=std::bit_cast<Word>(1.f) ||
                stack[7].type!=1 || stack[7].bits!=1 || stack[8].type!=6 || stack[8].bits!=1)
                return "relative_creature_settings";
            for (unsigned i=4;i<=6;++i) {
                const float v=std::bit_cast<float>(stack[i].bits);
                if (stack[i].type!=3 || !(v>=0 && v<=(i==5?128.f:4096.f)))
                    return "relative_creature_position";
            }
            const auto x=fixed(std::bit_cast<float>(stack[4].bits)),z=fixed(std::bit_cast<float>(stack[6].bits));
            const auto pos=ground->ci_assigned_position(x,z);
            if (auto failure=allocate({Kind::relative_creature,pos[0],pos[1],pos[2],0,scene_update,1,0,0,x,z},7))
                return failure;
            relative_handle=stack.back().bits;
            // This constructor creates a separate creature. Physical
            // values can derive from the source, its active effects do not.
            if (empty_player && no_import && missing_import && fallback(assigned_handle))
                records.at(relative_handle-1).burning=false;
            // Snapshot at creation. Independent controls cover two, three
            // and four updates after release. Both deltas are binary32 ULPs
            // within a single exponent band, not general growth rates.
            const auto age=source_age_at_wide.value_or(fallback_age());
            relative_values={1049925375u-88u*(age-2),0,*written_key20+27u*age};
            return nullptr;
        }
        if (scene_version==7 && (op.arg==21 || op.arg==22) && op.type==2) {
            const auto arity=op.arg==21?2u:3u;
            if (size>=arity && stack[size-arity].type==1 && stack[size-arity].bits==24 &&
                stack[size-arity+1].type==4 && highlight(stack[size-arity+1].bits)) {
                auto& row=highlights.rows.at(records[stack[size-arity+1].bits-1].row);
                if (!task || task!=row.owner) return "highlight_owner";
                if (op.arg==21) {
                    stack.pop_back();
                    stack.back()={2,row.live_offset};
                } else {
                    if (stack.back().type!=2 || stack.back().bits) return "highlight_offset";
                    row.live_offset=0;
                    stack.resize(size-arity);
                }
                return nullptr;
            }
            if (op.arg==21 && task && size==2 && stack[0].type==1 &&
                (stack[0].bits==2 || stack[0].bits==7) && stack[1].type==4) {
                const auto id=stack[1].bits;
                const bool on_coast=shore && shore->id==id && shore->task==task && world_tick()-shore->tick<96;
                if (on_coast || shore_step(id)) {
                    const bool moving=stack[0].bits==7;
                    stack.pop_back();
                    if (moving) {
                        stack.back()={6,Word(resident_moving(id))};
                    } else {
                        const auto heading=motion.at(id).heading;
                        const float degrees=on_coast && shore->target ?
                            shore->yaw/(2.f*std::numbers::pi_v<float>)*360.f :
                            float(heading)*(360.f/2048.f);
                        stack.back()={2,std::bit_cast<Word>(degrees)};
                    }
                    return nullptr;
                }
            }
            if (size>=arity && stack[size-arity].type==1 && stack[size-arity].bits==11) {
                const auto ref=stack[size-arity+1];
                if (ref.type!=4 || !motion.contains(ref.bits)) return "resident_move_required";
                if (motion_rates.size()>=limit) return "query_budget";
                auto& move=motion.at(ref.bits);
                if (op.arg==21) {
                    stack.pop_back();
                    stack.back()={2,ResidentMotion::horizontal(move.current_stride())};
                } else {
                    const float rate=std::bit_cast<float>(stack.back().bits);
                    if (stack.back().type!=2) return "resident_rate";
                    if (task && can_redirect(ref.bits) && (rate==.6f || rate==.3f)) {
                        move.pending_stride=fixed(rate);
                        redirect=Redirect{ref.bits,task,world_tick()};
                    } else if (listener_rate(task,ref.bits,rate)) {
                        move.pending_stride=fixed(rate);
                    } else if (!(rate>=.15f && rate<=.3125f)) return "resident_rate";
                    else if (can_change_stride(ref.bits) && rate==.3f) {
                        move.pending_stride=fixed(rate);
                    } else {
                        if (move.next || move.rate_set) return "resident_rate_timing";
                        const auto& r=records.at(ref.bits-1);
                        ResidentMotion revised;
                        if (!revised.plan(fixed(rate),r.cell_x,r.cell_z,move.path.back(),*ground))
                            return "resident_path_unverified";
                        revised.rate_set=true;
                        move=std::move(revised);
                    }
                    stack.resize(size-arity);
                }
                motion_rates.push_back({scene_update+1,ref.bits,op.arg,move.current_stride()});
                return nullptr;
            }
            if (size>=arity && stack[size-arity].type==1 &&
                (stack[size-arity].bits==8 || stack[size-arity].bits==16)) {
                const auto arg=stack.data()+size-arity;
                const auto key=arg[0].bits,id=arg[1].bits;
                if (arg[1].type!=4 || !id || id>records.size() || records[id-1].kind!=Kind::resident ||
                    (key==16 && records[id-1].subtype!=52)) return "resident_required";
                if (resident_writes.size()+resident_reads.size()>=limit) return "query_budget";
                if (op.arg==21) {
                    auto it=resident_values.find({id,key});
                    if (it==resident_values.end()) return "resident_initial_required";
                    // Closed control 543 also read the stationary speaker's
                    // scale after the two changes at +3 and the reset at +5.
                    const auto elapsed=scene_update-it->second.update;
                    const auto mode=detail_phase.find(id);
                    const bool speaker_scale=key==8 && records[id-1].subtype==52 &&
                        it->second.bits==std::bit_cast<Word>(.7f) && !resident_moving(id) &&
                        mode!=detail_phase.end() &&
                        ((elapsed==3 && (mode->second==DetailPhase::disabled8 ||
                                         mode->second==DetailPhase::enabled9)) ||
                         (elapsed==5 && mode->second==DetailPhase::enabled8));
                    if (has_residents() ? scene_update-records[id-1].created_at!=62 :
                                          elapsed>1 && !speaker_scale)
                        return "resident_update_required";
                    resident_reads.push_back({id,key,it->second.bits});
                    stack.pop_back();
                    stack.back()={2,it->second.bits};
                } else {
                    const auto value=std::bit_cast<float>(arg[2].bits);
                    if (arg[2].type!=2 || (key==16 ? !(value==6 || value==8) :
                        !(value>=.7f && value<=1.f))) return "resident_property_range";
                    if (key==16) resident_values.erase({id,8});
                    resident_values[{id,key}]={arg[2].bits,scene_update};
                    resident_writes.push_back({id,key,arg[2].bits});
                    stack.resize(size-arity);
                }
                return nullptr;
            }
        }
        if (scene_version==7 && !op.mode && !op.type && welcome.tick && task==intro.task) {
            if (op.arg==55) {
                if (welcome.selected || world_tick()!=welcome.tick || size!=4 ||
                    stack[0].type!=1 || stack[0].bits!=4 || stack[1].type!=1 || stack[1].bits!=5000 ||
                    stack[2].type!=4 || !town(stack[2].bits) || stack[3].type!=6 || stack[3].bits!=1)
                    return "welcome_selection";
                const auto town_id=records[stack[2].bits-1].town_id;
                if (town_id || level.towns.empty() || level.towns.front().id!=town_id)
                    return "welcome_town";
                // The caller holds one reservation until the first pair
                // of offsets. No t2 position is asserted here.
                if (auto stop=allocate({Kind::invitation,0,0,0,town_id,scene_update},4)) return stop;
                welcome.town=town_id;
                welcome.selected=stack.back().bits;
                return nullptr;
            }
            if (op.arg==28) {
                if (size!=6 || stack[0].type!=4 || !welcome_invitation(task,stack[0].bits,welcome.group) ||
                    stack[4].type!=2 || stack[4].bits!=std::bit_cast<Word>(-8.f) ||
                    stack[5].type!=2 || stack[5].bits!=std::bit_cast<Word>(8.f)) return "welcome_interval";
                for (Word j=0;j<3;++j)
                    if (stack[j+1].type!=3 || stack[j+1].bits!=welcome.center[j]) return "welcome_origin";
                // The short probes start on update two. Their generator
                // state is not a measurement of the actual Land1 clock.
                return "random_state_required";
            }
        }
        if (scene_version==7 && op.arg==56 && op.type==0) {
            if (size<4) return "flock_properties";
            const auto arg=stack.data()+size-4;
            const auto id=arg[0].bits;
            if (arg[0].type!=4 || !id || id>records.size() || records[id-1].kind!=Kind::flock ||
                arg[1].type!=2 || arg[2].type!=2 || arg[3].type!=2) return "flock_properties";
            const float inner=std::bit_cast<float>(arg[1].bits),outer=std::bit_cast<float>(arg[2].bits);
            const bool arrival=welcome_start(task) && !op.mode && size==4 && inner==5 && outer==10 &&
                !flocks.empty() && id==flocks.back() && !flock_settings.contains(id);
            if (arg[3].bits || !(arrival || (inner==1 && outer==3) || (inner==2 && outer==4)))
                return "flock_setting";
            if (flock_commands.size()>=limit) return "query_budget";
            if (arrival) {
                const auto& group=records.at(id-1);
                welcome.tick=world_tick();
                welcome.group=id;
                welcome.center={group.x,group.requested_y,group.z};
            }
            flock_commands.push_back({id,static_cast<Word>(inner),static_cast<Word>(outer),0});
            flock_settings[id]={static_cast<Word>(inner),static_cast<Word>(outer),0};
            stack.resize(size-4);
            return nullptr;
        }
        if (ground && version==7 && op.arg==36 && op.type==0) {
            if (size<3) return "flock_arity";
            const auto arg=stack.data()+size-3;
            for (unsigned i=0;i<3;i++)
                if (arg[i].type!=3 || !camera_component(arg[i].bits)) return "flock_position";
            if (auto failure=allocate({Kind::flock,arg[0].bits,arg[1].bits,arg[2].bits},3))
                return failure;
            flocks.push_back(stack.back().bits);
            return nullptr;
        }
        if (op.arg==(version==7 ? 27u : 24u) && op.type==0) {
            if (size<5) return "create_arity";
            const auto arg = stack.data()+size-5;
            const Word subtype=arg[1].bits;
            const bool from_marker=local_query==LocalQuery::marker_placement;
            const bool indirect=(local_query==LocalQuery::placement || from_marker) && size==7 &&
                                arg[0].bits==8 && subtype==7;
            const Word object_class=arg[0].bits;
            if (scene_version==7 && object_class==26 && subtype==5000) {
                if (!task || !ground || !paths.available() || size!=5 ||
                    arg[0].type!=1 || arg[1].type!=1 || arg[2].type!=3 ||
                    arg[3].type!=3 || arg[4].type!=3) return "whale_arguments";
                if (whales.size()>=2 || (!whales.empty() &&
                    (whales.front().task!=task || whales.front().tick!=world_tick())))
                    return "whale_pair";
                const Word track=whales.empty() ? 21 : 20;
                if (!paths.accepts(track,{arg[2].bits,arg[3].bits,arg[4].bits})) return "whale_marker";
                const auto p=paths.position(track,0);
                if (auto stop=allocate({Kind::whale,p[0],0,p[2],0,scene_update,subtype},5)) return stop;
                whales.push_back({stack.back().bits,task,track,world_tick()});
                return nullptr;
            }
            if (scene_version==8 && abode_town) {
                if (!ground || !task || abode.id || !created_town(abode_town) ||
                    !town_references.contains(abode_town) || size!=7 ||
                    stack[0].type!=2 || stack[0].bits || stack[1].type!=7 ||
                    arg[0].type!=1 || object_class!=2 || arg[1].type!=1 || subtype!=42 ||
                    arg[2].type!=3 || arg[3].type!=3 || arg[4].type!=3 || !next_op ||
                    next_op->op!=OffsetPop) return "abode_creation";
                const float x=std::bit_cast<float>(arg[2].bits),z=std::bit_cast<float>(arg[4].bits);
                if (!(x>0 && x<4096 && z>0 && z<4096 && std::isfinite(std::bit_cast<float>(arg[3].bits))))
                    return "abode_marker";
                if (auto stop=allocate({Kind::script_abode,horizontal(x),0,horizontal(z),0,scene_update,
                                        subtype,0,0,fixed(x),fixed(z)},5)) return stop;
                abode={stack.back().bits,task,0,std::bit_cast<Word>(1.f)};
                records.back().burning=false;
                abode_height=foundation.height(*ground,records.back().cell_x,records.back().cell_z);
                return nullptr;
            }
            if (scene_version==8 && local_query==LocalQuery::ci_feature) {
                if (object_class==41 && subtype==16) {
                    if (!ground || size!=7 || arg[0].type!=1 || arg[1].type!=1)
                        return "spawn_creation";
                    for (unsigned i=2;i<5;++i)
                        if (arg[i].type!=3 || !camera_component(arg[i].bits) ||
                            std::bit_cast<float>(arg[i].bits)<0) return "spawn_position";
                    if (std::bit_cast<float>(arg[3].bits)>127.f) return "spawn_height";
                    const Word x=fixed(std::bit_cast<float>(arg[2].bits)),z=fixed(std::bit_cast<float>(arg[4].bits));
                    for (const auto& cell:spawn_cells)
                        if (cell[1]==x && cell[2]==z) return "spawn_duplicate";
                    const auto p=ground->ci_assigned_position(x,z);
                    if (auto failure=allocate({Kind::ci_feature,p[0],p[1],p[2],0,scene_update,spawn_subtype,
                                               0,0,x,z},5)) return failure;
                    spawn_cells.push_back({stack.back().bits,x,z});
                    return nullptr;
                }
                if (!ground || size!=7 || arg[0].type!=1 || object_class!=3 ||
                    arg[1].type!=1 || (subtype!=68 && subtype!=70)) return "feature_creation";
                for (unsigned i=2;i<5;++i)
                    if (arg[i].type!=3 || !camera_component(arg[i].bits) ||
                        ((i!=2 || subtype==70) && std::bit_cast<float>(arg[i].bits)<0)) return "feature_coordinates";
                if (std::bit_cast<float>(arg[3].bits)>53.f) return "feature_height";
                // Negative westings truncate towards zero. Keep the signed cell
                // until after conversion, including on the way back to CHL.
                const auto west=static_cast<std::int32_t>(std::bit_cast<float>(arg[2].bits)*(65536.f/10.f));
                const Word x=std::bit_cast<Word>(west),z=fixed(std::bit_cast<float>(arg[4].bits));
                const Word px=std::bit_cast<Word>(float(west)*(10.f/65536.f));
                const Word py=std::bit_cast<Word>(west<0 ? 0.f : ground->ci_filtered_height(x,z));
                const Word pz=std::bit_cast<Word>(float(z)*(10.f/65536.f));
                if (auto failure=allocate({Kind::ci_feature,px,py,pz,0,scene_update,subtype,0,0,x,z},5))
                    return failure;
                feature_cells.push_back({stack.back().bits,x,z});
                return nullptr;
            }
            if (scene_version==8 && local_query==LocalQuery::islander) {
                if (!ground || size!=7 || arg[0].type!=1 || object_class!=4 || arg[1].type!=1 ||
                    (subtype!=36 && subtype!=78 && subtype!=83 && subtype!=85)) return "island_creation";
                for (unsigned i=2;i<5;++i)
                    if (arg[i].type!=3 || !camera_component(arg[i].bits) ||
                        std::bit_cast<float>(arg[i].bits)<0) return "island_coordinates";
                if (std::bit_cast<float>(arg[3].bits)>127.f) return "island_height";
                const Word x=fixed(std::bit_cast<float>(arg[2].bits)),z=fixed(std::bit_cast<float>(arg[4].bits));
                const auto p=ground->ci_assigned_position(x,z);
                if (auto failure=allocate({Kind::islander,p[0],p[1],p[2],0,scene_update,subtype,0,0,x,z},5))
                    return failure;
                island_origins.push_back({stack.back().bits,subtype,x,z});
                return nullptr;
            }
            if (scene_version==8 && ground && object_class==Flowers::script_type) {
                if (arg[0].type!=1 || arg[1].type!=1) return "flower_type";
                if (subtype>Flowers::last_subtype) return "flower_subtype";
                for (unsigned i=2;i<5;++i)
                    if (arg[i].type!=3 || !std::isfinite(std::bit_cast<float>(arg[i].bits)))
                        return "flower_position";
                const auto x=std::bit_cast<float>(arg[2].bits), z=std::bit_cast<float>(arg[4].bits);
                if (x<0 || z<0 || x>4096 || z>4096) return "flower_bounds";
                if (records.size()>=limit || flowers.full()) return "object_budget";
                // The input height is not an offset. Read the surface after
                // converting X/Z to the same fixed coordinates used on disk.
                const auto row=flowers.add(subtype,fixed(x),fixed(z));
                return allocate({Kind::flower,0,0,0,0,scene_update,subtype,row},5);
            }
            const bool direct=local_query==LocalQuery::none && size==5 &&
                              (object_class==47 || object_class==12) && subtype==12;
            const bool companion=local_query==LocalQuery::companion && size==7 && object_class==47 &&
                                 (subtype==8 || subtype==16);
            const bool tag105=direct || companion;
            if (scene_version==8 && ground && arg[0].type==1 && arg[1].type==1 && (indirect || tag105)) {
                if (direct && (!next_op || next_op->op!=Pop || next_op->type!=2 ||
                    !((next_op->mode==1 && !next_op->arg) || (next_op->mode==2 && next_op->arg))))
                    return "placement105_result";
                if (tag105 && placement105_cells.size()>=5) return "placement105_count";
                for (unsigned i=2;i<5;++i)
                    if (arg[i].type!=3 || !std::isfinite(std::bit_cast<float>(arg[i].bits)))
                        return "placement_position";
                const auto x=std::bit_cast<float>(arg[2].bits), z=std::bit_cast<float>(arg[4].bits);
                const auto supplied=std::bit_cast<float>(arg[3].bits);
                if (x<0 || z<0 || x>4096 || z>4096 || supplied<0 || supplied>(tag105?128:170))
                    return "placement_bounds";
                const std::array<Word,2> key{fixed(x),fixed(z)};
                auto& cells=tag105?placement105_cells:placement_cells;
                auto& points=tag105?placement105_positions:placement_positions;
                if (std::find(cells.begin(),cells.end(),key)!=cells.end())
                    return "placement_duplicate";
                const auto height=std::bit_cast<Word>(tag105 ? ground->height(key[0],key[1]) :
                                                             ground->ci_filtered_height(key[0],key[1]));
                if (auto failure=allocate({tag105?Kind::placement105:Kind::placement,
                                          horizontal(x),height,horizontal(z),0,scene_update,subtype,
                                          static_cast<Word>(cells.size())},5))
                    return failure;
                cells.push_back(key);
                points.push_back({horizontal(x),height,horizontal(z)});
                if (tag105) placement105_classes.push_back(object_class);
                if (tag105 && subtype==12 && cells.size()<=2 && scene_update+1==7 && no_import)
                    records.back().burning=false;
                if (direct && cells.size()<=3 && marker(position_source)) {
                    const auto& source=records.at(position_source-1);
                    if (source.x==std::bit_cast<Word>(x) && source.requested_y==std::bit_cast<Word>(supplied) &&
                        source.z==std::bit_cast<Word>(z)) opening_markers[cells.size()-1]=position_source;
                }
                if (companion && subtype==16 && strength.ready() && strength_activity()) {
                    strength.capture(stack.back().bits,draw_clock.generator.state);
                    if (marker(position_source)) {
                        named_marker=position_source;
                        records.back().burning=false;
                    }
                }
                return nullptr;
            }
            if (scene_version==8 && waits_enabled && missing_import && arg[0].type==1 &&
                arg[0].bits==12 && arg[1].type==1 && subtype==0) {
                const Word delay=scene_update-requested_at;
                if (fallback_handle || (delay!=2 && delay!=3) || player_reads!=2 || queried_at!=scene_update ||
                    valid_reads.empty() || valid_reads.back()) return "fallback_context";
                for (Word i=0;i<3;++i)
                    if (arg[2+i].type!=3 || arg[2+i].bits!=(*missing_import)[i])
                        return "fallback_coordinates";
                // Position is observable only in the measured post-assignment window.
                if (auto failure=allocate({Kind::opaque12,0,0,0,0,scene_update},5)) return failure;
                fallback_handle=stack.back().bits;
                // Freshly constructed, no fire effect attached. Imported
                // objects must supply their own state before any such read.
                records.at(fallback_handle-1).burning=false;
                return nullptr;
            }
            const bool place=ground && scene_version==7 && !world_fields && object_class==8 &&
                             (subtype==5 || subtype==6);
            const bool resident=ground && version==7 && arg[0].bits==4 &&
                                (subtype==49 || subtype==52 || subtype==53);
            if (arg[0].type!=1 || arg[1].type!=1 || (!place && !resident && (arg[0].bits!=1 || subtype)))
                return "unsupported_object";
            for (unsigned i=2;i<5;++i)
                if (arg[i].type!=3 || !std::isfinite(std::bit_cast<float>(arg[i].bits)))
                    return "marker_position";
            const auto x=std::bit_cast<float>(arg[2].bits), z=std::bit_cast<float>(arg[4].bits);
            if (offset_placements && z<0) {
                // A zero-height displacement marker can lie south of the
                // terrain. Keep the signed fixed coordinate through SYS20.
                if (!ground || scene_version!=8 || object_class!=1 || subtype || size!=7 ||
                    arg[3].bits || x<=0 || x>=64 || z<=-64 ||
                    (offset_objects.size()!=1 && offset_objects.size()!=3))
                    return "offset_marker_bounds";
                const auto south=static_cast<std::int32_t>(z*(65536.f/10.f));
                const Word pz=std::bit_cast<Word>(float(south)*(10.f/65536.f));
                const Word a=fixed(x),b=std::bit_cast<Word>(south);
                if (auto stop=allocate({Kind::marker,horizontal(x),0,pz,0,scene_update,0,0,0,a,b},5))
                    return stop;
                if (trace_markers) marker_offsets.push_back({stack.back().bits,a,b,0});
                return nullptr;
            }
            if (x<0 || z<0 || x>4096 || z>4096) return "marker_bounds";
            if (place) {
                const Word a=fixed(x),b=fixed(z);
                const auto y=std::bit_cast<float>(arg[3].bits);
                if (y<0 || y>128) return "placed_height";
                const float surface=ground->height(a,b);
                const auto offset=y-surface;
                const Word row=static_cast<Word>(placed.size());
                if (auto failure=allocate({Kind::placed,horizontal(x),std::bit_cast<Word>(subtype==5 ? surface : surface+offset),
                                           horizontal(z),0,scene_update,subtype,row},5)) return failure;
                // Only 0x30 is controlled here. In particular bit zero
                // varies even for unmodified instances of subtype 5.
                placed.push_back({stack.back().bits,subtype,a,b,std::bit_cast<Word>(offset),0u});
                return nullptr;
            }
            if (resident) {
                const Word a=horizontal(x), b=horizontal(z);
                const float y=ground->height(fixed(x),fixed(z));
                if (auto failure=allocate({Kind::resident,a,std::bit_cast<Word>(y),b},5))
                    return failure;
                records.back().subtype=subtype;
                records.back().created_at=scene_update;
                records.back().cell_x=fixed(x);
                records.back().cell_z=fixed(z);
                subtypes.push_back(subtype);
                return nullptr;
            }
            if (scene_version==8 && ground) {
                const Word a=fixed(x), b=fixed(z);
                const float surface=ground->ci_filtered_height(a,b);
                const float offset=std::bit_cast<float>(arg[3].bits)-surface;
                const float height=surface+offset;
                if (!std::isfinite(offset) || !std::isfinite(height)) return "marker_height";
                if (auto failure=allocate({Kind::marker,horizontal(x),std::bit_cast<Word>(height),
                                           horizontal(z),0,scene_update,0,0,0,a,b,
                                           std::bit_cast<Word>(offset)},5)) return failure;
                if (trace_markers)
                    marker_offsets.push_back({stack.back().bits,a,b,std::bit_cast<Word>(offset)});
                return nullptr;
            }
            return allocate({Kind::marker,horizontal(x),arg[3].bits,horizontal(z)},5);
        }
        if (((version==8 && op.arg==139) || (version==7 && ground && op.arg==146)) && op.type==0) {
            if (!size || stack.back().type!=2 || stack.back().bits!=0) return "unsupported_duration";
            return allocate({Kind::timer,0,0,0,0,scene_update},1);
        }
        const Word remaining=version==7 ? 147u : 140u;
        if (ground && (op.arg==remaining || op.arg==remaining+1) && op.type==0) {
            if (!size || stack.back().type!=4 || !scene_timer(stack.back().bits))
                return "timer_required";
            if (named_action.timer && stack.back().bits==named_action.timer) {
                const auto value=named_action.remaining(stack.back().bits,task,scene_update+1);
                if (version!=8 || op.arg!=remaining || !value) return "timer_elapsed_unverified";
                if (timer_reads.size()>=limit) return "query_budget";
                timer_reads.push_back(*value);
                stack.back()={2,*value};
                return nullptr;
            }
            const Word age=scene_update-records[stack.back().bits-1].created_at;
            const bool second=retry_group() && age==scene_update+2-named_action.started &&
                task==named_action.owner &&
                stack.back().bits==named_action.timer+1 && op.arg==remaining;
            if (age>1 && !second) return "timer_elapsed_unverified";
            if (timer_reads.size()>=limit) return "query_budget";
            const Word value=(op.arg==remaining+1 && age) ? std::bit_cast<Word>(.1f) : 0;
            timer_reads.push_back(value);
            stack.back()={2,value};
            return nullptr;
        }
        if (op.arg==(version==7 ? 60u : 57u) && op.type==0) {
            if (size<4) return "influence_arity";
            const auto arg=stack.data()+size-4;
            const Word target=arg[0].bits;
            if (arg[0].type==4 && is_placed(target) && records[target-1].subtype==5) {
                if (attached.size()>=limit) return "attachment_budget";
                if (!task || arg[1].type!=2 || arg[1].bits!=std::bit_cast<Word>(1.f))
                    return "attached_radius";
                if (arg[2].type!=1 || arg[2].bits || arg[3].type!=1 || arg[3].bits)
                    return "influence_options";
                const auto& origin=records[target-1];
                Record item{Kind::influence,origin.x,origin.requested_y,origin.z};
                item.subtype=14;
                if (auto stop=allocate(item,4)) return stop;
                const Word handle=stack.back().bits;
                attached.push_back({handle,target,std::bit_cast<Word>(1.f)});
                field_owners.emplace(handle,task);
                return nullptr;
            }
            if (arg[0].type!=4 || !target || target>records.size() ||
                records[target-1].kind!=Kind::marker) return "influence_marker_required";
            const Word radius=arg[1].bits;
            if (arg[1].type!=2 || radius!=std::bit_cast<Word>(30.0f)) return "influence_radius";
            if (arg[2].type!=1 || arg[2].bits || arg[3].type!=1 || arg[3].bits)
                return "influence_options";
            // A typed object and its binding only. The field is a property of
            // a particular world and cannot be inferred from this invocation.
            if (auto stop=allocate({Kind::influence,0,0,0},4)) return stop;
            influences.push_back({stack.back().bits,target,radius});
            return nullptr;
        }
        if (op.arg==(version==7 ? 61u : 58u) && op.type==0) {
            if (size<6) return "zone_arity";
            const auto arg=stack.data()+size-6;
            for (unsigned i=0;i<3;++i)
                if (arg[i].type!=3 || !camera_component(arg[i].bits) ||
                    (i!=1 && std::bit_cast<float>(arg[i].bits)<0)) return "zone_position";
            const bool fixed_field=scene_version==7 && ground && !world_fields &&
                                   arg[3].bits==std::bit_cast<Word>(50.f);
            const bool ci_field=scene_version==8 && ground && size==8 && stack[0].type==2 && !stack[0].bits &&
                                stack[1].type==7 && next_op && next_op->op==OffsetPop && next_op->mode==2 &&
                                next_op->type==2 && !next_op->arg;
            if (arg[3].type!=2 || (!fixed_field && arg[3].bits!=std::bit_cast<Word>(20.f) &&
                !(ci_field && arg[3].bits==std::bit_cast<Word>(70.f)))) return "zone_radius";
            if (arg[4].type!=1 || arg[4].bits || arg[5].type!=1 || arg[5].bits!=Word(!fixed_field))
                return "zone_options";
            std::array<Word,6> binding{0,arg[0].bits,arg[1].bits,arg[2].bits,arg[3].bits,arg[5].bits};
            Record item{Kind::influence,0,0,0};
            if (fixed_field || ci_field) {
                item.created_at=scene_update;
                if (std::bit_cast<float>(arg[0].bits)>4096 || std::bit_cast<float>(arg[2].bits)>4096)
                    return "zone_position";
                item.x=horizontal(std::bit_cast<float>(arg[0].bits));
                item.requested_y=arg[1].bits;
                item.z=horizontal(std::bit_cast<float>(arg[2].bits));
                item.subtype=14;
            }
            if (auto stop=allocate(item,6)) return stop;
            binding[0]=stack.back().bits;
            if (fixed_field || ci_field) {
                const Word a=fixed(std::bit_cast<float>(binding[1]));
                const Word b=fixed(std::bit_cast<float>(binding[3]));
                const float offset=std::bit_cast<float>(binding[2])-ground->height(a,b);
                field_origins.push_back({binding[0],a,b,std::bit_cast<Word>(offset)});
            }
            position_bindings.push_back(binding);
            return nullptr;
        }
        if (op.arg==(version==7 ? 62u : 59u) && op.type==0) return "influence_world_required";
        if (op.arg==(version==7 ? 254u : 247u) && op.type==0) {
            if (size<2) return "player_setting_arity";
            if (stack[size-2].type!=6 || stack[size-2].bits>1 || stack.back().type!=2
                || stack.back().bits!=std::bit_cast<Word>(1.0f)) return "unsupported_player_setting";
            if (player1.size()>=limit) return "setting_budget";
            player1.push_back(stack[size-2].bits!=0);
            stack.resize(size-2);
            return nullptr;
        }
        const Word base=version==7 ? 460u : 452u;
        if (op.arg>=base && op.arg<base+4 && op.type==0) {
            if (policy.empty()) return "session_policy_required";
            if (size>=128) return "result_stack_full";
            if (policy_reads.size()>=limit) return "query_budget";
            const Word value=policy[op.arg-base]=='1';
            stack.push_back({6,value});
            policy_reads.push_back(value);
            return nullptr;
        }
        if (scene_version==7 && !op.type && op.arg==24 && (hand_cut(task) || after_intro(task)))
            return intro_position(task,stack);
        if (scene_version==7 && !op.type && op.arg==24 && world_tick()>=18 &&
            sea_delay(task,world_tick()-18)==18) return place_listener(task,stack);
        if (scene_version==7 && !op.type && (op.arg==24 || op.arg==33) && at_landing(task))
            return land(task,op.arg,stack);
        if (scene_version==7 && !op.type && op.arg==24 &&
            (redirect || (task && size && stack[0].type==4 && shore_step(stack[0].bits)))) {
            if (size!=4 || stack[0].type!=4 || (redirect && stack[0].bits!=redirect->id) ||
                stack[1].type!=3 || stack[2].type!=3 || stack[3].type!=3)
                return "resident_reposition_arguments";
            const float x=std::bit_cast<float>(stack[1].bits),y=std::bit_cast<float>(stack[2].bits);
            const float z=std::bit_cast<float>(stack[3].bits);
            if (!(x>=0 && x<=4096 && z>=0 && z<=4096 && y>=0 && y<=17.5f))
                return "resident_reposition_point";
            const auto a=fixed(x),b=fixed(z);
            const float surface=ground->resident_shore_height(a,b);
            if (std::abs(y-surface)>.00001f) return "resident_reposition_height";
            if (!redirect && (surface!=0 || stack[2].bits)) return "resident_shore_height";
            auto& record=records.at(stack[0].bits-1);
            record.cell_x=a;
            record.cell_z=b;
            record.x=ResidentMotion::horizontal(a);
            record.z=ResidentMotion::horizontal(b);
            record.requested_y=std::bit_cast<Word>(surface);
            if (redirect) redirect->stage=Redirect::position;
            else shore=ShoreStop{stack[0].bits,task,world_tick()};
            stack.clear();
            return nullptr;
        }
        if (scene_version==7 && !op.type && op.arg==33) {
            if (!ground || !task || has_residents()) return "resident_scene_required";
            if (size!=5 || stack[0].type!=4 || stack[1].type!=3 || stack[2].type!=3 ||
                stack[3].type!=3 || stack[4].type!=2) return "resident_move_arguments";
            const auto id=stack[0].bits;
            if (!id || id>records.size() || records[id-1].kind!=Kind::resident)
                return "resident_required";
            if (stack[4].bits) return "resident_speed";
            const auto prior=motion.find(id);
            const bool second=prior!=motion.end();
            if (redirect && (redirect->id!=id || !second ||
                !approaching(id,{stack[1].bits,stack[2].bits,stack[3].bits})))
                return "resident_redirect_target";
            if (second && ((!prior->second.arrived() && !redirect) || !prior->second.pending_stride))
                return "resident_repeat";
            if (!second && motion.size()>=3) return "resident_move_budget";
            const float x=std::bit_cast<float>(stack[1].bits),y=std::bit_cast<float>(stack[2].bits);
            const float z=std::bit_cast<float>(stack[3].bits);
            if (!(x>=0 && x<=4096 && z>=0 && z<=4096 && y>=0 && y<=17.5f))
                return "resident_destination";
            const auto& r=records[id-1];
            ResidentMotion move;
            const auto stride=second ? prior->second.pending_stride : ResidentMotion::initial_stride(r.subtype);
            if (!move.plan(stride,r.cell_x,r.cell_z,{fixed(x),fixed(z),stack[2].bits},*ground,second))
                return "resident_path_unverified";
            move.rate_set=second;
            if (second) {
                move.restarted_at=scene_update+1;
                records[id-1].requested_y=std::bit_cast<Word>(ground->resident_shore_height(r.cell_x,r.cell_z));
            }
            if (redirect) {
                // SYS68(351) copies the destination. The next SYS33
                // selects the normal walking action on the saved actor.
                move.copied_target=true;
                redirect.reset();
            }
            stationary_animation.erase(id);
            motion.insert_or_assign(id,std::move(move));
            stack.clear();
            return nullptr;
        }
        if (scene_version==7 && !op.mode && !op.type && op.arg==68) {
            if (redirect) {
                if (size!=2 || stack[0].type!=4 || stack[0].bits!=redirect->id ||
                    stack[1].type!=1 || stack[1].bits!=351) return "resident_redirect_action";
                redirect->stage=Redirect::action;
                stack.clear();
                return nullptr;
            }
            if (!ground || !task || has_residents() || size!=2 || stack[0].type!=4 ||
                stack[1].type!=1 || stack[1].bits!=379) return "walk_action_arguments";
            auto it=motion.find(stack[0].bits);
            if (it==motion.end() || it->second.restarted_at!=world_tick() ||
                it->second.next || it->second.alternate_walk) return "walk_action_context";
            it->second.alternate_walk=true;
            stack.clear();
            return nullptr;
        }
        if (scene_version==7 && !op.type && op.arg>=241 && op.arg<=243) {
            if (!dialogue_enabled || !task || !ground) return "presentation_host_required";
            const bool departure=live_bw && greeting && greeting->task==task && follow &&
                follow->task==task && follow->sea_moves==11 && !speech_commands.empty() &&
                speech_commands.back()==std::array<Word,5>{world_tick(),task,4419,7,65};
            if (fade.darkening && (!greeting || greeting->task!=task || !follow ||
                follow->sea_moves!=11 || op.arg!=243)) return "fade_departure_context";
            return fade.request(scene_update+1,op.arg,stack,limit,departure);
        }
        if (scene_version==7 && !op.type && op.arg==349) {
            if (!dialogue_enabled || !task || !ground) return "presentation_host_required";
            if (size!=3 || stack[0].type!=6 || stack[0].bits>1 || stack[1].type!=1 ||
                stack[1].bits<7 || stack[1].bits>9 || stack[2].type!=4) return "detail_mode_unverified";
            const auto id=stack[2].bits,mode=stack[1].bits,enabled=stack[0].bits;
            if (!id || id>records.size() || records[id-1].kind!=Kind::resident ||
                records[id-1].subtype!=52 || !detailed.contains(id) || !detailed.at(id))
                return "detail_mode_target";
            if (mode_requests.size()>=limit) return "presentation_budget";
            if (mode==7) {
                detail_mode7.insert(id);
                if (enabled) detail_phase[id]=DetailPhase::marked;
                else detail_phase.erase(id);
            } else {
                const auto it=detail_phase.find(id);
                if (it==detail_phase.end()) return "detail_mode_context";
                auto& phase=it->second;
                if (mode==8 && !enabled && phase==DetailPhase::marked) phase=DetailPhase::disabled8;
                else if (mode==9 && enabled && phase==DetailPhase::disabled8) phase=DetailPhase::enabled9;
                else if (mode==8 && enabled && phase==DetailPhase::enabled9) phase=DetailPhase::enabled8;
                else return "detail_mode_unverified";
            }
            mode_requests.push_back({scene_update+1,id,mode,enabled});
            stack.clear();
            return nullptr;
        }
        if (scene_version==8 && !op.type && op.arg==126) {
            if (!dialogue_enabled || !task || camera_owner!=script || dialogue_owner!=script ||
                speed_owner!=script || !transition_time.owns(task)) return "widescreen_query_scope";
            if (size) return "widescreen_query_operands";
            if (widescreen_queries.size()>=limit) return "presentation_budget";
            const auto done=transition_time.finished(scene_update+1);
            if (!done) return "widescreen_clock_required";
            widescreen_queries.push_back({scene_update+1,*done});
            stack.push_back({6,*done});
            return nullptr;
        }
        if (scene_version==8 && !op.type && op.arg==456) {
            if (!dialogue_enabled || !task || !ground) return "presentation_host_required";
            if (size!=3 || stack[0].type!=4 || stack[1].type!=1 || stack[2].type!=2)
                return "animation_operands";
            const auto id=stack[0].bits,clip=stack[1].bits;
            if (!islander(id)) return "animation_resident_required";
            if (camera_owner!=script || dialogue_owner!=script || speed_owner!=script || widescreen_task!=task)
                return "animation_control_required";
            if (records[id-1].created_at!=scene_update || !detailed.contains(id) || !detailed.at(id))
                return "animation_detail_required";
            if (!measured_clip(records[id-1].subtype,clip)) return "unsupported_resident_clip";
            if (stack[2].bits!=std::bit_cast<Word>(-1.f)) return "unsupported_animation_loop";
            if (resident_clips.contains(id)) return "animation_already_requested";
            if (clip_commands.size()>=limit) return "presentation_budget";
            resident_clips.emplace(id,ResidentClip{scene_update,clip});
            clip_commands.push_back({scene_update+1,id,clip});
            stack.clear();
            return nullptr;
        }
        if (scene_version==8 && !op.type && op.arg==319) {
            if (!dialogue_enabled || !task || !ground) return "presentation_host_required";
            if (size!=1 || stack[0].type!=1) return "influence_operand";
            const Word key=stack[0].bits;
            if (key!=31 && key!=32) return "unsupported_presentation_switch";
            if (camera_owner!=script || dialogue_owner!=script || speed_owner!=script || widescreen_task!=task)
                return "influence_control_required";
            if (presentation.size()>=limit) return "presentation_budget";
            // The drawing switch is independent of the simulation's influence values.
            influence_visible=key==31;
            presentation.push_back({scene_update+1,op.arg,key});
            stack.clear();
            return nullptr;
        }
        if (!op.type && ((scene_version==7 && op.arg==290) || (scene_version==8 && op.arg==283))) {
            if (!dialogue_enabled || !task || !ground) return "presentation_host_required";
            if (size!=2 || stack[0].type!=6 || stack[0].bits>1 || stack[1].type!=4)
                return "detail_operands";
            const auto id=stack[1].bits;
            if (scene_version==8) {
                if (camera_owner!=script || dialogue_owner!=script || speed_owner!=script || widescreen_task!=task)
                    return "detail_control_required";
                if (!islander(id)) return "detail_islander_required";
                const auto& item=records[id-1];
                if (item.created_at!=scene_update || (item.subtype!=36 && item.subtype!=78 && item.subtype!=83))
                    return "unsupported_islander_detail";
            } else if (!id || id>records.size() || records[id-1].kind!=Kind::resident)
                return "detail_resident_required";
            if (detail_commands.size()>=limit) return "presentation_budget";
            const auto enabled=stack[0].bits;
            detailed[id]=enabled;
            if (!enabled) {
                detail_mode7.erase(id);
                detail_phase.erase(id);
                stationary_animation.erase(id);
            }
            detail_commands.push_back({scene_update+1,id,records[id-1].subtype,enabled});
            stack.clear();
            return nullptr;
        }
        if (!op.type && ((scene_version==7 && (op.arg==445 || op.arg==32)) ||
                         (scene_version==8 && op.arg==29))) {
            if (!dialogue_enabled || !task) return "presentation_host_required";
            if (size!=1 || stack[0].type!=6 || stack[0].bits>1) return "presentation_boolean";
            if (presentation.size()>=limit) return "presentation_budget";
            const Word enabled=stack[0].bits;
            if (op.arg==445) {
                alignment_music=enabled;
            } else {
                if (camera_owner!=script || dialogue_owner!=script || speed_owner!=script)
                    return "widescreen_control_required";
                if ((widescreen_task && widescreen_task!=task) || (widescreen_task && enabled))
                    return "widescreen_owner";
                if (scene_version==8 && !enabled && !widescreen_task) return "widescreen_not_active";
                if (scene_version==8 && !transition_time.change(scene_update+1,task,enabled))
                    return "widescreen_clock_required";
                widescreen_task=enabled ? task : 0;
                widescreen=enabled;
                if (scene_version==8) {
                    source_age_at_wide.reset();
                    if (enabled && assigned_handle && released) source_age_at_wide=fallback_age();
                }
            }
            presentation.push_back({scene_update+1,op.arg,enabled});
            stack.clear();
            return nullptr;
        }
        if (scene_version==7 && !op.type && (op.arg==44 || op.arg==45)) {
            if (!task || !dialogue_enabled || camera_owner!=script || dialogue_owner!=script ||
                speed_owner!=script) return "music_control_required";
            if (presentation.size()>=limit) return "presentation_budget";
            if (op.arg==44) {
                if (size!=1 || stack[0].type!=1 || (stack[0].bits!=53 && stack[0].bits!=54))
                    return "music_track_unverified";
                if (music_task || widescreen_task!=task) return "music_start_scope";
                music_task=task;
                music_request=stack[0].bits;
                stack.clear();
            } else {
                if (size || music_task!=task || widescreen_task) return "music_stop_scope";
                music_task=0;
                music_request=0;
            }
            presentation.push_back({scene_update+1,op.arg,*music_request});
            return nullptr;
        }
        if (live_bw && scene_version==7 && op.arg==458 && !op.type && speech_lengths[0]) {
            if (!task || !ground || !dialogue_enabled || !waits_enabled || speech_commands.empty() ||
                size!=2 || stack[0].type!=6 || stack[0].bits>1 || stack[1].type!=1)
                return "speech_query_context";
            const bool extra=stack[0].bits!=0;
            if (!speech_indices[extra]) return "speech_query_context";
            const auto& line=speech_commands[speech_indices[extra]-1];
            if (task!=line[1] || stack[1].bits!=line[2] || world_tick()<line[0])
                return "speech_query_binding";
            if (speech_checks.size()>=limit) return "speech_query_budget";
            // A request from this very dispatch has not reached the mixer yet.
            const Word playing=world_tick()>line[0] && voice_cursor(extra)!=0;
            speech_checks.push_back({world_tick(),task,line[2],playing});
            stack.resize(1);
            stack[0]={6,playing};
            return nullptr;
        }
        if (live_bw && scene_version==7 && op.arg==340 && !op.type) {
            if (!task || !ground || !dialogue_enabled || !waits_enabled) return "speech_scene_required";
            if (size!=6 || stack[0].type!=6 || stack[1].type!=1 || stack[5].type!=6 ||
                stack[2].type!=3 || stack[3].type!=3 || stack[4].type!=3)
                return "speech_arguments";
            const bool extra=stack[0].bits==1;
            if (stack[0].bits>1 || stack[5].bits || stack[2].bits || stack[3].bits || stack[4].bits ||
                (extra && !((speech_lengths[2] && stack[1].bits==4413) ||
                            (speech_lengths[5] && stack[1].bits==4416))))
                return "speech_variant";
            // BW 1.20 help-text binding. Keep speech separate from the
            // spatial script-effects bank and never assume it was heard.
            const auto text=stack[1].bits;
            Word cue=0;
            if (text==4411) cue=57;
            if (text==4412 && speech_lengths[1]) cue=58;
            if (text==4414 && speech_lengths[3] && !speech_checks.empty() &&
                speech_checks.back()==std::array<Word,4>{world_tick(),task,4412,0}) cue=60;
            if (text==4413 && extra && world_tick()>=4 && third_line_wait(task,world_tick()-4)) cue=59;
            // The first voice after the cut and each following request
            // must belong to the same conversation and use the right bus.
            if (text>=4415 && text<=4422 && extra==(text==4416) && !speech_commands.empty()) {
                constexpr std::array<Word,8> previous{4417,4415,4413,4416,4418,4419,4420,4421};
                const auto& prior=speech_commands.back();
                const Word sample=text-4411+57;
                if (prior[1]==task && prior[2]==previous[text-4415] &&
                    prior[0]<world_tick() && speech_lengths[sample-57])
                    cue=sample;
            }
            // Standalone dialogue scripts can use the same voice bank without
            // requesting a film. Choreography starts with the actual SYS203.
            if (intro.tick && text==4420 && (!hand_cut(task) || hand_stage!=HandStage::ready))
                return "intro_hand_voice";
            if (intro.tick && (text==4421 || text==4422) && (task!=intro.task || hand_stage!=HandStage::gathering ||
                speech_checks.empty() || speech_checks.back()!=std::array<Word,4>{world_tick(),task,text-1,0}))
                return "intro_voice_guard";
            if (intro.tick && text==4422 && (!shore || resident_played.empty() ||
                resident_played.back()[0]>world_tick() ||
                resident_played.back()!=std::array<Word,5>{resident_played.back()[0],task,shore->id,307,1}))
                return "intro_hug_guard";
            if (!cue) return "speech_binding_required";
            if (voice_cursor(extra)) return "speech_overlap";
            if (speech_commands.size()>=limit) return "speech_budget";
            speech_commands.push_back({scene_update+1,task,text,7,cue});
            speech_indices[extra]=speech_commands.size();
            if (speech_lengths[0]) speech_cursors[extra]=1;
            stack.clear();
            return nullptr;
        }
        if (version==7 && scene_version==7 && op.arg==43 && !op.type) {
            if (!task || !ground || !waits_enabled) return "sound_scene_required";
            if (size!=6) return "sound_arity";
            const auto cue=stack[0].bits;
            if (intro_sound(task,stack) && !op.mode) {
                if (sound_commands.size()>=limit) return "sound_budget";
                (cue==101 ? effect.sound_tick : effect.second_tick)=world_tick();
                sound_commands.push_back({world_tick(),task,cue,5,0,0,0,0});
                stack.clear();
                return nullptr;
            }
            if (stack[0].type!=1 || (cue!=46 && (cue<49 || cue>56)) ||
                stack[1].type!=1 || stack[1].bits!=5) return "sound_cue";
            for (auto k:{2,3,4})
                if (stack[k].type!=3 || !camera_component(stack[k].bits)) return "sound_position";
            if (stack[5].type!=6 || stack[5].bits!=1) return "sound_flag";
            if (sound_commands.size()>=limit) return "sound_budget";
            sound_commands.push_back({scene_update+1,task,cue,stack[1].bits,
                                      stack[2].bits,stack[3].bits,stack[4].bits,stack[5].bits});
            stack.clear();
            return nullptr;
        }
        if (version==7 && scene_version==7 && op.arg==53 && !op.type) {
            if (!task || !ground || !waits_enabled) return "effect_scene_required";
            if (size!=3) return "effect_arity";
            const auto kind=stack[0].bits, target=stack[1].bits, parameter=stack[2].bits;
            if (stack[0].type!=1 || kind!=10) return "effect_kind";
            if (stack[1].type!=4 || !placed_subtype5(target)) return "effect_target";
            if (stack[2].type!=2 || (parameter!=std::bit_cast<Word>(.1f) &&
                                     parameter!=std::bit_cast<Word>(.5f))) return "effect_parameter";
            if (effect_commands.size()>=limit) return "effect_budget";
            // The object has its own identity. Do not expose the target's
            // position or lifetime as properties of the returned reference.
            if (auto failure=allocate({Kind::attached_effect,0,0,0,0,scene_update,kind,
                                       static_cast<Word>(effect_commands.size())},3)) return failure;
            effect_commands.push_back({scene_update+1,task,kind,target,parameter,stack.back().bits});
            return nullptr;
        }
        const Word start_dialogue=version==7 ? 120u : 114u;
        if ((op.arg==start_dialogue || op.arg==start_dialogue+1) && op.type==0) {
            if (!dialogue_enabled) return "dialogue_host_required";
            if (dialogue_events.size()>=limit) return "dialogue_budget";
            if (dialogue_owner && dialogue_owner!=script) return "other_dialogue_owner";
            if (op.arg==start_dialogue) {
                if (size>=128) return "result_stack_full";
                dialogue_events.push_back(dialogue_owner?"repeat":"begin");
                dialogue_owner=script;
                stack.push_back({6,static_cast<Word>(dialogue_owner==script)});
            } else {
                if (!dialogue_owner) return "dialogue_not_open";
                if (camera_owner) return "camera_still_owned";
                dialogue_events.push_back("end");
                dialogue_owner=0;
            }
            return nullptr;
        }
        const Word camera=version==7 ? 30u : 27u;
        if ((op.arg==camera || op.arg==camera+1) && op.type==0) {
            const bool before_dialogue=scene_version==7 && op.arg==camera && !dialogue_owner &&
                                       (alignment_music.has_value() || (task && ground));
            if (!dialogue_enabled || (dialogue_owner!=script && !before_dialogue)) return "camera_dialogue_required";
            if (camera_events.size()>=limit) return "camera_budget";
            if (op.arg==camera) {
                if (size>=128) return "result_stack_full";
                const bool available=!camera_owner;
                camera_events.push_back(available?"acquire":"busy");
                if (available) camera_owner=script;
                stack.push_back({6,static_cast<Word>(available)});
            } else {
                if (camera_owner!=script) return "camera_not_owned";
                if (speed_owner) return "speed_still_owned";
                if (flight.active() && !flight.finished(scene_update)) return "camera_clock_required";
                camera_events.push_back("release");
                camera_owner=0;
            }
            return nullptr;
        }
        const Word speed=version==7 ? 128u : 122u;
        if ((op.arg==speed || op.arg==speed+1) && op.type==0) {
            if (!dialogue_enabled || camera_owner!=script) return "speed_camera_required";
            if (speed_events.size()>=limit) return "speed_budget";
            if (op.arg==speed) {
                if (speed_owner) return "speed_already_owned";
                speed_owner=script;
                speed_events.push_back("begin");
            } else {
                if (speed_owner!=script) return "speed_not_owned";
                if (scene_version==8 && widescreen_task) return "widescreen_still_active";
                speed_owner=0;
                speed_events.push_back("end");
            }
            return nullptr;
        }
        if (scene_version==7 && !op.type && op.arg==272) {
            if (!ground || !task || size!=5) return "highlight_arity";
            if (stack[0].type!=1 || stack[0].bits!=1 || stack[4].type!=1 || stack[4].bits)
                return "highlight_create_type";
            for (unsigned i=1;i<=3;++i)
                if (stack[i].type!=3 || !std::isfinite(std::bit_cast<float>(stack[i].bits)))
                    return "highlight_position";
            const float x=std::bit_cast<float>(stack[1].bits),z=std::bit_cast<float>(stack[3].bits);
            if (x<0 || z<0 || x>4096 || z>4096) return "highlight_bounds";
            if (highlights.rows.size()>=limit || records.size()>=limit) return "object_budget";
            const auto a=fixed(x),b=fixed(z);
            const auto y=stack[2].bits;
            const auto offset=std::bit_cast<float>(y)-ground->height(a,b);
            if (!std::isfinite(offset)) return "highlight_position";
            const auto index=static_cast<Word>(highlights.rows.size());
            if (auto failure=allocate({Kind::highlight,0,0,0,0,scene_update,1,index},5)) return failure;
            const Word height=std::bit_cast<Word>(offset),handle=stack.back().bits;
            highlights.rows.push_back({a,b,0,0,height,0,handle,task,y,true,false,true,height});
            highlights.answers.push_back(handle);
            return nullptr;
        }
        if (scene_version==8 && !op.type && (op.arg==265 ||
            (op.arg==23 && size>=6 && stack[size-6].type==1 && stack[size-6].bits==Highlights::type))) {
            const bool create=op.arg==265;
            const auto count=create ? 5u : 6u;
            if (size<count) return "highlight_arity";
            if (!highlights.ready) return "highlight_inventory_required";
            if (!task) return "highlight_task";
            if (highlights.answers.size()>=limit) return "query_budget";
            const auto arg=stack.data()+size-count;
            if (arg[0].type!=1 || arg[1].type!=1) return "highlight_type";
            if (create && (arg[0].bits || arg[1].bits)) return "highlight_create_type";
            if (!create && arg[1].bits!=0 && arg[1].bits!=1 && arg[1].bits!=5000)
                return "highlight_search_subtype";
            if (!create && (arg[5].type!=6 || arg[5].bits>1)) return "highlight_exclusion";
            for (unsigned i=2;i<=4;++i)
                if (arg[i].type!=3 || !std::isfinite(std::bit_cast<float>(arg[i].bits)))
                    return "highlight_position";
            const float x=std::bit_cast<float>(arg[2].bits),z=std::bit_cast<float>(arg[4].bits);
            if (x<0 || z<0 || x>4096 || z>4096) return "highlight_bounds";
            const auto fx=fixed(x),fz=fixed(z);
            std::optional<Word> index;
            if (create) {
                if (highlights.rows.size()>=limit || records.size()>=limit) return "object_budget";
                const float offset=std::bit_cast<float>(arg[3].bits)-ground->height(fx,fz);
                if (!std::isfinite(offset)) return "highlight_position";
                index=static_cast<Word>(highlights.rows.size());
                highlights.rows.push_back({fx,fz,0,0,std::bit_cast<Word>(offset),0,0,task,
                                           arg[3].bits,true,false,true});
            } else if (auto failure=highlights.find(fx,fz,arg[5].bits,arg[1].bits,index)) return failure;
            Word handle=0;
            if (index) {
                auto& r=highlights.rows[*index];
                if (r.owner && r.owner!=task) return "highlight_shared_reference";
                if (!r.handle) {
                    if (records.size()>=limit) return "object_budget";
                    records.push_back({Kind::highlight,0,0,0,0,scene_update,0,*index});
                    r.handle=static_cast<Word>(records.size());
                }
                handle=r.handle;
                r.owner=task;
            }
            highlights.answers.push_back(handle);
            stack.resize(size-count);
            stack.push_back({4,handle,false,!handle});
            return nullptr;
        }
        if (op.arg==(version==7 ? 26u : 23u) && op.type==0) {
            if (size<6) return "abode_arity";
            const auto arg=stack.data()+size-6;
            const bool array_query=local_query==LocalQuery::indexed &&
                (arg[1].bits==43 || arg[1].bits==44);
            const bool typed=scene_version==8 && arg[0].bits==3 && (arg[1].bits==90 || array_query);
            if (arg[0].type!=1 || (arg[0].bits!=2 && arg[0].bits!=3) || arg[1].type!=1 ||
                (!typed && arg[1].bits!=5000))
                return "unsupported_search_type";
            if (arg[5].type!=6 || arg[5].bits) return "unsupported_exclusion";
            for (unsigned i=2;i<=4;++i)
                if (arg[i].type!=3 || !std::isfinite(std::bit_cast<float>(arg[i].bits)))
                    return "abode_parameter";
            const double x=std::bit_cast<float>(arg[2].bits), z=std::bit_cast<float>(arg[4].bits);
            if (x<0 || x>=5120 || z<0 || z>=5120) return "search_bounds";
            if (typed) {
                const bool storing=(local_query==LocalQuery::point || array_query) && size==8;
                const bool checking=size==6 && next_op && next_op->op==Sys && next_op->mode==1 &&
                    !next_op->type && next_op->arg==249;
                if ((!storing && !checking) || arg[3].bits) return "point_context";
                if (point_rows.size()>=34+array_changes.size()) return "point_budget";
                Word row=0;
                bool declared=false,remote=true;
                for (std::size_t i=0;i<level.features.size();++i) {
                    const auto& item=level.features[i];
                    if (item.subtype!=arg[1].bits) continue;
                    declared=true;
                    if (item.x==x && item.z==z) {
                        if (row) return "ambiguous_feature";
                        row=static_cast<Word>(i+1);
                    } else {
                        const auto distance=std::hypot(item.x-x,item.z-z);
                        if (distance<=10) return "unverified_feature_extent";
                        // Only the two distant negative controls established a
                        // null result. This is not a measured collision radius.
                        if (distance<1400) remote=false;
                    }
                }
                if (!declared) return "feature_types_required";
                if (!row) {
                    if (!checking) return "point_missing";
                    if (!remote) return "unverified_feature_extent";
                    stack.resize(size-6);
                    stack.push_back({4,0});
                } else {
                    if (point_hits.contains(row)) return "point_repeated";
                    if (auto failure=allocate({Kind::point,declaration_center(static_cast<float>(x)),0,0},6))
                        return failure;
                    records.back().row=row;
                    records.back().subtype=arg[1].bits;
                    point_hits.insert(row);
                }
                point_rows.push_back(row);
                return nullptr;
            }
            if (arg[0].bits==3) {
                if (level.features.empty()) return "feature_index_required";
                Word id=0;
                for (std::size_t i=0;i<level.features.size();++i) {
                    auto item=level.features[i];
                    if (x!=item.x || z!=item.z) continue;
                    if (id) return "ambiguous_feature";
                    id=static_cast<Word>(i+1);
                }
                if (!id) return "unverified_feature_extent";
                if (auto failure=allocate({Kind::feature,horizontal(x),0,horizontal(z)},6)) return failure;
                features.push_back(id);
                return nullptr;
            }
            if (level.abodes.empty() && level.centers.empty()) return "abode_index_required";
            // This is a conservative acceptance region inside the observed
            // hits, never an assumed footprint or a fallback null response.
            const Level::Abode* match=nullptr;
            Word ordinal=0,declaration=0;
            // Reserve 0.001 for binary32 input rounding on the 5120-unit grid.
            const auto tolerance=scene_version==8 ? 1.751 : ground && version==7 ? 1.5 : 1.;
            const bool x_only=scene_version==8 && size==7 && stack[0].type==1 &&
                stack[0].bits==25 && next_op && next_op->op==Sys && next_op->mode==1 &&
                next_op->type==0 && next_op->arg==18;
            for (const auto* group:{&level.abodes,&level.centers}) {
                for (const auto& building:*group) {
                    ++ordinal;
                    const double dx=x-building.x, dz=z-building.z;
                    if (dx*dx+dz*dz>tolerance*tolerance) continue;
                    // Coincident declarations can answer an immediate X
                    // projection only. Never select one for a stored handle.
                    if (match && x_only && match->town==building.town &&
                        match->x==building.x && match->z==building.z) continue;
                    if (match) return "ambiguous_abode";
                    match=&building;
                    declaration=ordinal;
                }
            }
            if (!match) return "unverified_abode_extent";
            Word a=horizontal(match->x), b=horizontal(match->z);
            if (scene_version==8) {
                const auto y=std::bit_cast<float>(arg[3].bits);
                if (y<0 || y>160) return "unverified_abode_height";
                a=declaration_center(match->x);
                b=declaration_center(match->z);
            }
            if (ground && version==7) {
                if (std::abs(std::bit_cast<float>(arg[3].bits))>32) return "unverified_abode_height";
                for (const auto& other:level.abodes) {
                    if (&other==match) continue;
                    const double dx=match->x-other.x,dz=match->z-other.z;
                    if (dx*dx+dz*dz<=400.) return "unverified_abode_cluster";
                }
                // Initial level text uses a division before conversion to
                // 16.16. Marker creation uses a different binary32 operation.
                a=declaration_center(match->x);
                b=declaration_center(match->z);
            }
            if (abode_towns.size()>=limit) return "query_budget";
            if (scene_version==8 && !x_only) {
                if (auto held=retained_abodes.find(declaration);held!=retained_abodes.end()) {
                    stack.resize(size-6);
                    stack.push_back({4,held->second.id});
                } else {
                    if (auto failure=allocate({Kind::near_abode,a,0,b},6)) return failure;
                    records.back().declaration=declaration;
                    if (next_op && next_op->op==Sys && next_op->mode==1 &&
                        !next_op->type && next_op->arg==249) disposable_abode=stack.back().bits;
                }
            } else if (auto failure=allocate({scene_version==8?Kind::near_abode:Kind::abode,a,0,b},6))
                return failure;
            if (ground && version==7) {
                building_centers.push_back(a);
                building_centers.push_back(b);
            }
            abode_towns.push_back(match->town);
            return nullptr;
        }
        if (setting_static) {
            const Word current=stack[1].bits;
            if (spawned(current)) {
                if (op.arg!=291 || stack[0].bits>1 || records[current-1].created_at!=scene_update ||
                    std::any_of(spawn_settings.begin(),spawn_settings.end(),
                                [current](const auto& pair){return pair[0]==current;}))
                    return "spawn_setting";
                spawn_settings.push_back({current,stack[0].bits});
                stack.clear();
                return nullptr;
            }
            if (point(current)) {
                const auto& item=records.at(current-1);
                const auto row=item.row;
                const auto& changes=item.subtype==89?radius_changes:point_changes;
                if (op.arg!=291 || stack[0].bits>1 || changes.empty() ||
                    changes.back()[1]!=current || !point_writes.insert(row).second)
                    return "point_setting";
                point_settings.push_back({row,stack[0].bits<<6});
                stack.clear();
                return nullptr;
            }
            const bool feature=animated(current);
            if (feature || (building(current) && records.at(current-1).row)) {
                const Word row=records.at(current-1).row;
                auto& writes=feature?animated_writes:abode_writes;
                if (op.arg!=291 || stack[0].bits>1 || writes.size()>=(feature?5u:25u) ||
                    (feature && (local_changes.empty() || local_changes.back()[1]!=current)) ||
                    !writes.insert(row).second)
                    return feature?"animated_setting":"abode_setting";
                (feature?animated_settings:abode_settings).push_back({row,stack[0].bits<<6});
                stack.clear();
                return nullptr;
            }
            // Only the observed complete sequence has a known saved mask.
            // Preserve a partial command log without inventing initial bits.
            const Word id=stack[1].bits, enabled=stack[0].bits;
            if (enabled>1 || !id || id>records.size() || records[id-1].kind!=Kind::near_static)
                return "static_argument";
            const auto& item=records[id-1];
            constexpr Word sequence[]={291,161,162};
            const Word phase=static_cast<Word>(static_commands.size()%3);
            if (op.arg!=sequence[phase] || (phase && id!=static_handle)) return "static_sequence";
            if (!phase) {
                if (static_settings.size()>=12) return "static_budget";
                for (const auto& past:static_settings)
                    if (past.type==item.subtype && past.row==item.row) return "static_repeat";
                static_handle=id;
                static_bits=enabled<<6;
            } else {
                static_bits|=(1-enabled)<<(phase+3);
                if (phase==2) static_settings.push_back({item.subtype,item.row,static_bits});
            }
            static_commands.push_back({op.arg,id,enabled});
            stack.clear();
            return nullptr;
        }
        if (scene_version==7 && (op.arg==169 || op.arg==168) && op.type==0) {
            if (size<2 || stack[size-2].type!=6 || stack[size-2].bits>1 || stack.back().type!=4)
                return "mobile_setting";
            const Word id=stack.back().bits, enabled=stack[size-2].bits;
            if (is_placed(id)) {
                if (placed_commands.size()>=limit) return "query_budget";
                auto& item=placed.at(records[id-1].row);
                if (item.subtype!=5) return "placed_setting";
                const auto bit=op.arg==169 ? 32u : 16u;
                item.interaction=enabled ? item.interaction & ~bit : item.interaction | bit;
                placed_commands.push_back({op.arg,id,enabled});
                stack.resize(size-2);
                return nullptr;
            }
            if (!id || id>records.size() || records[id-1].kind!=Kind::mobile)
                return "mobile_required";
            if (mobile_commands.size()>=limit) return "query_budget";
            mobile_commands.push_back({op.arg,id,enabled});
            mobile_settings[169-op.arg]=enabled;
            stack.resize(size-2);
            return nullptr;
        }
        if (scene_version==8 && op.arg==478 && !op.type) {
            if (local_query!=LocalQuery::create_town || !ground || level.towns.empty() ||
                size!=7 || stack[0].type!=2 || stack[0].bits || stack[1].type!=7 ||
                stack[2].type!=2 || stack[2].bits || stack[3].type!=3 ||
                stack[4].type!=3 || stack[5].type!=3 || stack[6].type!=1 || stack[6].bits!=3 ||
                !next_op || next_op->op!=OffsetPop || next_op->mode!=2 || next_op->type!=2 || next_op->arg)
                return "create_town_context";
            if (created_towns.size()>=2) return "create_town_budget";
            const float x=std::bit_cast<float>(stack[3].bits),z=std::bit_cast<float>(stack[5].bits);
            if (!(x>0 && x<4096 && z>0 && z<4096 && std::isfinite(std::bit_cast<float>(stack[4].bits))))
                return "create_town_coordinates";
            const Word a=horizontal(x),b=horizontal(z);
            Word next=0;
            for (const auto& t:level.towns) {
                if (t.id>=65535) return "create_town_id";
                next=std::max(next,t.id+1);
                if (horizontal(t.x)==a && horizontal(t.z)==b) return "create_town_duplicate";
            }
            for (const auto& t:created_towns) {
                const auto& r=records.at(t.handle-1);
                if (t.task!=task || r.created_at!=scene_update || !town_references.contains(t.handle))
                    return "create_town_sequence";
                if (r.x==a && r.z==b) return "create_town_duplicate";
                if (r.town_id>=65535) return "create_town_id";
                next=std::max(next,r.town_id+1);
            }
            const auto player=stack[2].bits,tribe=stack[6].bits;
            if (auto failure=allocate({Kind::script_town,a,0,b,next,scene_update},5)) return failure;
            created_towns.push_back({stack.back().bits,task,player,tribe});
            return nullptr;
        }
        if (scene_version==8 && op.arg==361 && op.type==0) {
            const bool local=local_query==LocalQuery::town_id;
            if (size!=(local?3u:1u) || stack.back().type!=2 || level.towns.empty())
                return "town_id_context";
            const float key=std::bit_cast<float>(stack.back().bits);
            if (!(key>=0 && key<=65535 && std::trunc(key)==key) || std::signbit(key))
                return "town_id_operand";
            if (lookups.size()>=limit) return "query_budget";
            const auto id=static_cast<Word>(key);
            for (const auto& t:created_towns) {
                const auto& r=records.at(t.handle-1);
                if (r.town_id!=id) continue;
                if (local || created_towns.size()!=2 || task!=t.task || scene_update-r.created_at>1 ||
                    !town_references.contains(t.handle)) return "created_town_lookup";
                stack.back()={4,t.handle};
                lookups.emplace_back(id);
                return nullptr;
            }
            auto found=std::find_if(level.towns.begin(),level.towns.end(),
                                    [id](const auto& t){return t.id==id;});
            if (found==level.towns.end()) {
                if (local) return "town_id_missing_assignment";
                stack.back()={4,0};
                lookups.emplace_back(std::nullopt);
                return nullptr;
            }
            // A live script reference can originate from a spatial lookup.
            // An unreferenced record alone cannot prove handle reuse.
            Word existing=0;
            for (auto [handle,count]:town_references) {
                if (count && records.at(handle-1).town_id==id) {
                    if (existing) return "town_id_ambiguous";
                    existing=handle;
                }
            }
            if (existing) stack.back()={4,existing};
            else if (auto failure=allocate({Kind::town,horizontal(found->x),0,horizontal(found->z),id},1))
                return failure;
            lookups.emplace_back(id);
            return nullptr;
        }
        if (op.arg==(version==7 ? 51u : 48u) && op.type==0) {
            if (size<7) return "search_arity";
            const auto arg=stack.data()+size-7;
            const bool mobile=scene_version==7 && arg[0].bits==8 && arg[1].bits==52;
            if (scene_version==8 && links.owner==task && task && !links.complete()) {
                const auto i=links.count;
                if (scene_update!=links.tick || i>=links.rows.size() || size!=9 ||
                    (i && links.write && !links.rows[i-1].attached) ||
                    stack[0].type!=2 || stack[0].bits || stack[1].type!=7 ||
                    arg[0].type!=1 || arg[0].bits!=2 || arg[1].type!=1 ||
                    arg[1].bits!=((i==3 || i==8)?58u:5000u) ||
                    arg[5].type!=2 || arg[5].bits!=std::bit_cast<Word>(10.f) ||
                    arg[6].type!=6 || arg[6].bits || !next_op || next_op->op!=OffsetPop)
                    return "town_selection";
                auto& row=links.rows[i];
                for (unsigned k=0;k<3;++k)
                    if (arg[k+2].type!=3 || arg[k+2].bits!=row.marker[k]) return "town_marker";
                const auto& p=row.position;
                if (auto stop=allocate({Kind::linked_abode,p[0],p[1],p[2],row.original,scene_update,
                                        row.subtype,0,row.declaration},7)) return stop;
                row.handle=stack.back().bits;
                ++links.count;
                return nullptr;
            }
            const bool building=scene_version==8 && arg[0].bits==2 && arg[1].bits==5000;
            const bool scenery=scene_version==8 && arg[0].bits==33 &&
                (arg[1].bits==30 || arg[1].bits==34);
            const bool animated_search=scene_version==8 && local_query==LocalQuery::animated && size==9 &&
                arg[0].bits==3 && arg[1].bits==5000;
            if (scene_version==8 && (local_query==LocalQuery::stadium || local_query==LocalQuery::dojo)) {
                const bool first=local_query==LocalQuery::stadium;
                auto& row=ci_buildings.rows[first?0:4];
                if (ci_buildings.owner!=task || ci_buildings.tick!=scene_update || row.id || size!=9 ||
                    ci_buildings.settings!=(!first && ci_buildings.protect ? 8u : 0u) ||
                    (!first && !ci_buildings.rows[0].id) || arg[0].type!=1 || arg[0].bits!=44 ||
                    arg[1].type!=1 || arg[1].bits!=Word(first) || arg[2].type!=3 || arg[3].type!=3 ||
                    arg[4].type!=3 || arg[5].type!=2 || arg[5].bits!=std::bit_cast<Word>(50.f) ||
                    arg[6].type!=6 || arg[6].bits) return "isle_search";
                const auto& p=row.position;
                if (auto stop=allocate({Kind::isle_building,p[0],p[1],p[2],0,scene_update,row.subtype},7))
                    return stop;
                row.id=stack.back().bits;
                return nullptr;
            }
            const bool pier_search=scene_version==8 && local_query==LocalQuery::pier && size==9 &&
                arg[0].bits==3 && arg[1].bits==73;
            const bool typed_radius=scene_version==8 && local_query==LocalQuery::radius && size==9 &&
                arg[0].bits==3 && arg[1].bits==89;
            if (arg[0].type!=1 || arg[1].type!=1 ||
                (!pier_search && !typed_radius && !animated_search && !mobile && !building && !scenery &&
                 (arg[0].bits!=9 || arg[1].bits!=5000)))
                return "unsupported_search_type";
            if (arg[6].type!=6 || arg[6].bits>(mobile?1u:0u)) return "unsupported_exclusion";
            for (unsigned i=2;i<=5;++i)
                if (arg[i].type!=(i==5?2u:3u) || !std::isfinite(std::bit_cast<float>(arg[i].bits)))
                    return "search_parameter";
            const double x=std::bit_cast<float>(arg[2].bits), z=std::bit_cast<float>(arg[4].bits);
            const double radius=std::bit_cast<float>(arg[5].bits);
            if (x<0 || x>4096 || z<0 || z>4096 || radius<=0 || radius>4096) return "search_bounds";
            if (pier_search) {
                const auto row=pier_row(x,z);
                if (!row || radius!=30 || arg[3].bits || pier_count()>=6 ||
                    std::any_of(pier_protections.begin(),pier_protections.end(),
                                [row](auto item){return item[0]==row;})) return "pier_candidate";
                const auto& item=level.features[row-1];
                if (auto failure=allocate({Kind::pier,declaration_center(item.x),0,
                                           declaration_center(item.z)},7)) return failure;
                records.back().row=row;
                records.back().subtype=73;
                // Logical boolean state only. No write to imported save data.
                pier_protections.push_back({row,static_cast<Word>(records.size()),0,0});
                return nullptr;
            }
            if (typed_radius) {
                const auto y=std::bit_cast<float>(arg[3].bits);
                if (radius!=15 || y<0 || y>3) return "radius_scope";
                const auto it=std::find_if(level.features.begin(),level.features.end(),
                    [](const auto& item){return item.subtype==89;});
                if (it==level.features.end()) return "feature_types_required";
                if (std::hypot(x-it->x,z-it->z)>5.001) return "radius_unverified";
                const Word row=static_cast<Word>(it-level.features.begin()+1);
                if (auto failure=allocate({Kind::point,declaration_center(it->x),0,0},7)) return failure;
                records.back().row=row;
                records.back().subtype=89;
                point_rows.push_back(row);
                return nullptr;
            }
            if (animated_search) {
                const auto y=std::bit_cast<float>(arg[3].bits);
                if (radius!=10 || y<0 || y>6) return "animated_scope";
                Word row=0;
                for (std::size_t i=0;i<level.features.size();++i) {
                    const auto& item=level.features[i];
                    const auto d=std::hypot(x-item.x,z-item.z);
                    if (d>radius+.01) continue;
                    // There is no selection rule for multiple candidates.
                    // Allow 0.001 for binary32 rounding on the scene grid.
                    if (row || !item.animated || !item.unit_scale || d>1.501)
                        return "animated_candidate";
                    row=static_cast<Word>(i+1);
                }
                if (!row) return "animated_missing";
                if (auto it=animated_handles.find(row);it!=animated_handles.end() && it->second) {
                    stack.resize(size-7);
                    stack.push_back({4,it->second});
                    return nullptr;
                }
                if (animated_handles.size()>=5 && !animated_handles.contains(row)) return "animated_budget";
                const auto& item=level.features[row-1];
                if (auto failure=allocate({Kind::animated,declaration_center(item.x),0,0},7))
                    return failure;
                records.back().row=row;
                animated_handles[row]=static_cast<Word>(records.size());
                return nullptr;
            }
            if (building || scenery) {
                const auto y=std::bit_cast<float>(arg[3].bits);
                auto search=[&](const auto& rows,Kind result,std::vector<Word>& history)->const char* {
                    if (history.size()>=limit) return "query_budget";
                    Word row=0;
                    for (std::size_t i=0;i<rows.size();++i) {
                        const auto& a=rows[i];
                        const auto d=std::hypot(x-a.x,z-a.z);
                        if (std::abs(d-radius)<=0.01) return "search_boundary";
                        if (d>=radius) continue;
                        if (row) return "ambiguous_nearby";
                        row=static_cast<Word>(i+1);
                    }
                    if (row) {
                        const auto& a=rows[row-1];
                        if constexpr (requires { a.supported; })
                            if (!a.supported) return "mobile_transform";
                        for (const auto& b:rows)
                            if (&a!=&b && std::hypot(a.x-b.x,a.z-b.z)<=20) return "nearby_cluster";
                        const auto xword=declaration_center(a.x);
                        const auto subtype=arg[1].bits;
                        if (auto failure=allocate({result,xword,0,0},7)) return failure;
                        if (result==Kind::near_static) records.back().subtype=subtype;
                        records.back().row=row;
                    } else {
                        stack.resize(size-7);
                        stack.push_back({4,0});
                    }
                    history.push_back(row);
                    return nullptr;
                };
                if (building) {
                    if (radius!=2 || y<0 || y>2 || level.abodes.empty()) return "near_abode_scope";
                    return search(level.abodes,Kind::near_abode,nearby_rows);
                }
                const auto group=level.expansion_static.find(arg[1].bits);
                if (radius!=10 || y<0 || y>96 || group==level.expansion_static.end())
                    return "near_static_scope";
                return search(group->second,Kind::near_static,static_rows);
            }
            if (mobile) {
                // One initial, unscripted candidate. No tie-breaking rule,
                // scripted exclusion policy or changing transform is inferred.
                if (level.mobile52.size()!=1) return "mobile_unique_required";
                if (arg[6].bits && !mobile_commands.empty()) return "mobile_exclusion_unverified";
                const auto& item=level.mobile52.front();
                if (!item.supported) return "mobile_transform";
                const double y=std::bit_cast<float>(arg[3].bits);
                if (y<0 || y>100 || (radius!=30. && radius!=1. && radius!=.125))
                    return "mobile_scope";
                const double distance=std::hypot(x-item.x,z-item.z);
                if (std::abs(distance-radius)<.01) return "mobile_edge";
                if (mobile_handles.size()>=limit) return "query_budget";
                if (distance>radius) {
                    stack.resize(size-7);
                    stack.push_back({4,0,true});
                } else {
                    const Word u=static_cast<Word>(item.x/10.f*65536.f);
                    const Word v=static_cast<Word>(item.z/10.f*65536.f);
                    if (auto failure=allocate({Kind::mobile,std::bit_cast<Word>(u*(10.f/65536.f)),
                         std::bit_cast<Word>(ground->height(u,v)),std::bit_cast<Word>(v*(10.f/65536.f))},7))
                        return failure;
                }
                mobile_handles.push_back(stack.back().bits);
                return nullptr;
            }
            if (level.towns.empty()) return "town_index_required";
            if (lookups.size()>=limit) return "query_budget";
            const Town* match=nullptr;
            for (const auto& candidate:level.towns) {
                const double dx=x-candidate.x, dz=z-candidate.z;
                const double distance=std::sqrt(dx*dx+dz*dz);
                // Neither the edge rule nor ordering of overlapping matches
                // has been measured. Refuse both cases before touching state.
                if (std::abs(distance-radius)<=0.01) return "search_boundary";
                if (distance<radius) {
                    if (match) return "ambiguous_town";
                    match=&candidate;
                }
            }
            if (match) {
                if (auto failure=allocate({Kind::town,horizontal(match->x),0,horizontal(match->z),match->id},7))
                    return failure;
                lookups.emplace_back(match->id);
            } else {
                stack.resize(size-6);
                stack.back()={4,0};
                lookups.emplace_back(std::nullopt);
            }
            return nullptr;
        }
        if (scene_version==8 && op.arg==21 && op.type==0 && size==4 &&
            stack[0].type==4 && islander(stack[0].bits)) {
            const auto id=stack[0].bits;
            auto& r=records[id-1];
            if (!ground || (r.subtype!=83 && r.subtype!=78) || r.created_at!=scene_update ||
                r.row || pending_lift || island_heading.contains(id)) return "island_move_context";
            for (unsigned i=1;i<=3;++i)
                if (stack[i].type!=3 || !camera_component(stack[i].bits) ||
                    std::bit_cast<float>(stack[i].bits)<0) return "island_move_coordinates";
            if (stack[2].bits) return "island_move_height";
            r.cell_x=fixed(std::bit_cast<float>(stack[1].bits));
            r.cell_z=fixed(std::bit_cast<float>(stack[3].bits));
            const auto p=ground->ci_assigned_position(r.cell_x,r.cell_z);
            r.x=p[0]; r.requested_y=p[1]; r.z=p[2];
            island_moves.push_back({scene_update+1,id,r.cell_x,r.cell_z,0});
            r.row=static_cast<Word>(island_moves.size());
            stack.clear();
            return nullptr;
        }
        if (scene_version==8 && op.arg==31 && op.type==0) {
            if (size!=4 || stack[0].type!=4 || !islander(stack[0].bits)) return "island_focus_target";
            const auto id=stack[0].bits;
            const auto& r=records[id-1];
            const bool raised=relocated(id) && island_moves.at(r.row-1)[4];
            if ((r.subtype!=36 && !raised) || scene_update!=r.created_at || island_heading.contains(id))
                return "island_focus_context";
            for (unsigned i=1;i<=3;++i)
                if (stack[i].type!=3 || !camera_component(stack[i].bits) ||
                    std::bit_cast<float>(stack[i].bits)<0) return "island_focus_point";
            const float dx=std::bit_cast<float>(stack[1].bits)-std::bit_cast<float>(r.x);
            const float dz=std::bit_cast<float>(stack[3].bits)-std::bit_cast<float>(r.z);
            const auto yaw=focus_direction(dx,dz);
            if (!yaw) return "island_focus_coincident";
            island_heading.emplace(id,*yaw);
            island_focus.push_back({scene_update+1,id,stack[1].bits,stack[2].bits,stack[3].bits,*yaw});
            stack.clear();
            return nullptr;
        }
        if (scene_version==8 && op.arg==43 && op.type==0) {
            if (size!=2 || stack[0].type!=1 || stack[0].bits!=85 ||
                stack[1].type!=4 || !ci_feature(stack[1].bits) || rotatable(stack[1].bits) || spawned(stack[1].bits) ||
                oriented_feature(stack[1].bits))
                return "feature_music_target";
            const Word id=stack[1].bits;
            if (records[id-1].created_at!=scene_update || !feature_music.empty()) return "feature_music_context";
            feature_music.push_back({scene_update+1,stack[0].bits,id});
            stack.clear();
            return nullptr;
        }
        if (scene_version==8 && op.arg==21 && op.type==0 && assigned_handle) {
            if (size!=4 || stack[0].type!=4 || !assigned(stack[0].bits))
                return "assigned_move_handle";
            if (!ground || !released || fallback_stage!=13 || assigned_refresh!=scene_update ||
                fallback_age()!=2 || assigned_moved) return "assigned_move_context";
            for (unsigned i=1;i<=3;++i)
                if (stack[i].type!=3 || !camera_component(stack[i].bits) ||
                    std::bit_cast<float>(stack[i].bits)<0) return "assigned_move_coordinates";
            if (std::bit_cast<float>(stack[2].bits)>53) return "assigned_move_height";
            assigned_cell=std::array<Word,2>{fixed(std::bit_cast<float>(stack[1].bits)),
                                             fixed(std::bit_cast<float>(stack[3].bits))};
            assigned_moved=true;
            stack.clear();
            return nullptr;
        }
        if (op.arg==(version==7 ? 23u : 20u) && op.type==0) {
            if (!size || stack.back().type!=4) return "position_object";
            const auto id=stack.back().bits;
            if (local_query==LocalQuery::create_town &&
                (!marker(id) || scene_update-records.at(id-1).created_at!=9))
                return "create_town_marker";
            if ((local_query==LocalQuery::marker_placement || local_query==LocalQuery::companion) && !marker(id))
                return "placement_source_marker";
            if (scene_version==8 && assigned(id)) {
                const bool watched=follower_expression && assigned_moved && assigned_cell &&
                    fallback(id) && (fallback_age()==8 || fallback_age()==12);
                if (!ground || !missing_import || !released || fallback_stage!=13 || !assigned_refresh ||
                    fallback_age()<2 || (fallback_age()>4 && !watched)) return "assigned_position_context";
                if (size>126) return "result_stack_full";
                if (positions.size()>=3*limit) return "query_budget";
                if (!assigned_cell)
                    assigned_cell=std::array<Word,2>{fixed(std::bit_cast<float>((*missing_import)[0])),
                                                     fixed(std::bit_cast<float>((*missing_import)[2]))};
                const auto point=ground->ci_assigned_position((*assigned_cell)[0],(*assigned_cell)[1]);
                stack.pop_back();
                for (Word bits:point) stack.push_back({3,bits});
                positions.insert(positions.end(),point.begin(),point.end());
                return nullptr;
            }
            if (!id && ((null_reference() && version==8) || (version==7 && stack.back().mobile_miss))) {
                if (size>126) return "result_stack_full";
                if (positions.size()>=3*limit) return "query_budget";
                stack.pop_back();
                stack.insert(stack.end(),3,Value{3,0});
                positions.insert(positions.end(),3,0);
                return nullptr;
            }
            if (placement105(id) && id!=transferred_id && !home_read &&
                scene_update-records[id-1].created_at>1) return "placement105_age";
            if (relative_creature(id) && relative_action.code) {
                const auto age=scene_update-relative_action_at;
                if (age>5 && !after_relative_pause())
                    return "relative_action_position_unverified";
            }
            if (islander(id) && scene_update-records[id-1].created_at>1) return "island_position_age";
            if (stale_ci_field(id)) return "zone_age";
            if (stale_feature(id)) return "feature_query_age";
            if (!id || id>records.size() || (records[id-1].kind!=Kind::marker && !placement105(id) && !flower(id) && !highlight(id) &&
                                             records[id-1].kind!=Kind::resident && !is_placed(id) && !field(id) &&
                                             records[id-1].kind!=Kind::mobile && !placement(id) && !islander(id) &&
                                             !ci_feature(id) && !relative_creature(id)))
                return "position_marker_required";
            if (size>126) return "result_stack_full";
            if (positions.size()>=3*limit) return "query_budget";
            if (scene_version==8 && scene_update+1==7 && size==3 && marker(id) &&
                stack[0].type==1 && (stack[0].bits==47 || stack[0].bits==12) &&
                stack[1].type==1 && stack[1].bits==12 && next_op && next_op->op==Sys &&
                next_op->mode==1 && !next_op->type && next_op->arg==24)
                opening_position=id;
            if (scene_version==8 && scene_update+1==14 && size==5 && marker(id) &&
                local_query==LocalQuery::companion && stack[2].type==1 && stack[2].bits==47 &&
                stack[3].type==1 && stack[3].bits==16 && next_op && next_op->op==Sys &&
                next_op->mode==1 && !next_op->type && next_op->arg==24)
                opening_position=id;
            const auto& marker=records[id-1];
            stack.pop_back();
            const auto point=highlight(id) ? highlights.rows.at(marker.row).position(*ground) :
                             flower(id) ? flowers.at(marker.row).position(*ground) :
                                         VectorBits{marker.x,marker.requested_y,marker.z};
            for (auto bits:point) {
                stack.push_back({3,bits});
                positions.push_back(bits);
            }
            return nullptr;
        }
        if (op.arg==(version==7 ? 21u : 18u) && (op.type==0 || op.type==2)) {
            if (size<2 || stack[size-2].type!=1 || stack[size-2].bits!=(version==7 ? 23u : 25u)
                || stack.back().type!=4) return "unsupported_property";
            const Word id=stack.back().bits;
            if (id>records.size() || (id && !nearby(id) && records[id-1].kind!=Kind::marker))
                return "unknown_marker";
            if (x_words.size()>=limit) return "query_budget";
            const Word x = id ? records[id-1].x : 0;
            x_words.push_back(x);
            stack.pop_back();
            stack.back()={2,x};
            return nullptr;
        }
        return "unbound_sys";
    }

    void describe(std::ostream& out, const std::vector<Value>& globals) const {
        describe_created_towns(out);
        describe_created_abode(out);
        describe_offsets(out);
        if (!created_towns.empty() && tracing) {
            describe_created_towns(out,true);
            out << ",\"town_releases\":[";
            bool sep=false;
            for (const auto& t:created_towns) {
                if (town_references.contains(t.handle)) continue;
                if (sep) out << ',';
                out << t.handle;
                sep=true;
            }
            out << ']';
        }
        auto numbers=[&](const auto& words) {
            out << '[';
            for (std::size_t i=0;i<words.size();++i) out << (i?",":"") << words[i];
            out << ']';
        };
        if (!nearby_rows.empty()) {
            out << ",\"nearby_abode_rows\":";
            numbers(nearby_rows);
        }
        auto pairs=[&](const auto& items) {
            out << '[';
            for (std::size_t i=0;i<items.size();++i) {
                if (i) out << ',';
                numbers(items[i]);
            }
            out << ']';
        };
        if (!flowers.empty()) flowers.describe(out,*ground);
        if (!spawn_cells.empty()) {
            out << ",\"spawn_cells\":";
            pairs(spawn_cells);
            out << ",\"spawn_settings\":";
            pairs(spawn_settings);
        }
        if (relative_handle) {
            const auto& r=records.at(relative_handle-1);
            out << ",\"relative_model\":" << assigned_handle << ",\"relative_handle\":" << relative_handle
                << ",\"relative_cell\":[" << r.cell_x << ',' << r.cell_z
                << "],\"relative_position\":[" << r.x << ',' << r.requested_y << ',' << r.z << ']';
            if (relative_name) out << ",\"relative_name\":" << relative_name;
            if (relative_leash) out << ",\"relative_leash_enabled\":" << *relative_leash;
            if (relative_tattoo_one) out << ",\"relative_tattoo_one\":" << *relative_tattoo_one;
            if (relative_reads) relative_values.write(out);
            if (relative_immunity) out << ",\"relative_spell_immunity\":" << *relative_immunity;
            if (relative_action.code) relative_action.write(out);
        }
        if (draw_clock.configured()) {
            if (draw_clock.workload)
                out << ",\"opening_activity\":" << *draw_clock.workload
                    << ",\"opening_advances\":" << draw_clock.advances();
            if (saved_draw)
                out << ",\"draw_restore_ticks\":" << saved_draw->ticks
                    << ",\"draw_session_ticks\":" << saved_draw->session_ticks;
            out << ",\"random_state\":" << draw_clock.generator.state
                << ",\"draw_rows_used\":" << draw_clock.used << ",\"random_draws\":";
            pairs(draws);
        }
        if (tracing) {
            out << ",\"sys_attempts\":";
            pairs(calls);
            out << ",\"sys_references\":";
            pairs(reference_changes);
            auto emit_stack=[&](const auto& items) {
                out << '[';
                bool comma=false;
                for (const auto& item:items) {
                    if (comma) out << ',';
                    out << '[' << item.type << ',' << item.bits << ']';
                    comma=true;
                }
                out << ']';
            };
            out << ",\"sys_stacks\":[";
            bool comma=false;
            for (const auto& row:transitions) {
                if (comma) out << ',';
                out << "[\"" << row.status << "\",";
                emit_stack(row.before);
                out << ',';
                emit_stack(row.after);
                out << ']';
                comma=true;
            }
            out << ']';
        }
        if (!fade.commands.empty()) {
            out << ",\"fade_commands\":";
            pairs(fade.commands);
            out << ",\"fade_queries\":";
            pairs(fade.queries);
            out << ",\"fade_alpha_word\":" << std::bit_cast<Word>(fade.alpha)
                << ",\"fade_finished\":" << fade.finished();
        }
        if (!motion.empty()) {
            out << ",\"resident_motion\":";
            pairs(motion_positions);
            out << ",\"resident_arrivals\":";
            pairs(arrivals);
            out << ",\"resident_rates\":";
            pairs(motion_rates);
            if (has_departures()) {
                out << ",\"resident_routes\":[";
                describe_departures(out);
                out << ']';
            }
        }
        if (!mode_requests.empty()) {
            out << ",\"detail_modes\":";
            pairs(mode_requests);
            out << ",\"detail_mode7_handles\":";
            numbers(std::vector<Word>(detail_mode7.begin(),detail_mode7.end()));
        }
        if (!clip_commands.empty()) {
            out << ",\"clip_commands\":";
            pairs(clip_commands);
            out << ",\"resident_clips\":[";
            bool comma=false;
            for (const auto& [id,active]:resident_clips) {
                out << (comma?",[":"[") << id << ',' << active.clip << ',' << active.loop << ']';
                comma=true;
            }
            out << ']';
        }
        if (!detail_commands.empty()) {
            out << ",\"detail_commands\":";
            pairs(detail_commands);
            out << ",\"resident_detail\":[";
            bool comma=false;
            for (const auto& [id,flag]:detailed) {
                out << (comma?",[":"[") << id << ',' << flag << ']';
                comma=true;
            }
            out << ']';
        }
        if (!sound_commands.empty()) {
            out << ",\"sound_commands\":";
            pairs(sound_commands);
        }
        if (!effect_commands.empty()) {
            out << ",\"effect_commands\":";
            pairs(effect_commands);
        }
        if (!widescreen_queries.empty()) {
            out << ",\"widescreen_queries\":";
            pairs(widescreen_queries);
        }
        if (!presentation.empty()) {
            out << ",\"presentation_commands\":";
            pairs(presentation);
            if (alignment_music) out << ",\"alignment_music_enabled\":" << *alignment_music;
            if (widescreen) out << ",\"widescreen\":" << *widescreen;
            if (influence_visible) out << ",\"influence_visible\":" << *influence_visible;
            if (music_request) out << ",\"music_request\":" << *music_request;
        }
        if (highlights.ready || !highlights.rows.empty()) {
            highlights.describe(out,*ground);
            out << ",\"highlight_answers\":";
            numbers(highlights.answers);
            out << ",\"highlight_queries\":";
            numbers(highlights.queries);
        }
        if (!flower_queries.empty()) {
            out << ",\"flower_queries\":";
            numbers(flower_queries);
        }
        if (!scaled_attempts.empty()) {
            out << ",\"scaled_attempts\":";
            pairs(scaled_attempts);
        }
        if (!placement105_cells.empty()) {
            out << ",\"placement105_classes\":";
            numbers(placement105_classes);
            out << ",\"placement105_cells\":";
            pairs(placement105_cells);
            out << ",\"placement105_positions\":";
            pairs(placement105_positions);
            if (!placement105_names.empty()) {
                out << ",\"placement105_names\":";
                pairs(placement105_names);
            }
            if (!placement105_switches.empty()) {
                out << ",\"placement105_switches\":";
                pairs(placement105_switches);
            }
            if (!placement105_leash.empty()) {
                out << ",\"placement105_leash\":";
                pairs(placement105_leash);
            }
            if (!placement105_tattoo_one.empty()) {
                out << ",\"placement105_tattoo_one\":";
                pairs(placement105_tattoo_one);
            }
            std::vector<std::array<Word,2>> powers,alignments;
            if (const auto current=strength.current(alignment.handle)) powers.push_back({alignment.handle,*current});
            if (alignment.written) alignments.push_back({alignment.handle,alignment.value});
            for (const auto& m:opening_companions.members) {
                if (m.writes>=2) alignments.push_back({m.handle,m.alignment});
                if (m.writes==3) powers.push_back({m.handle,m.strength});
            }
            if (const auto peer=opening_companions.members[2].handle) {
                out << ",\"placement105_property20\":[[" << peer << ',' << opening_companions.peer20 << "]]";
                if (opening_link) out << ",\"placement105_links\":[[" << peer << ',' << opening_link << "]]";
                if (opening_release_request) out << ",\"placement105_release_request\":" << opening_release_request;
                if (opening_home)
                    out << ",\"placement105_home\":[[" << peer << ',' << (*opening_home)[0] << ','
                        << (*opening_home)[1] << ",0]]";
                if (opening_distance)
                    out << ",\"placement105_distance\":[[" << peer << ',' << *opening_distance << "]]";
                if (opening_companions.peer_weight)
                    out << ",\"placement105_action_weight\":[[" << peer << ','
                        << opening_companions.peer_weight << "]]";
            }
            if (!powers.empty()) { out << ",\"placement105_property18\":"; pairs(powers); }
            if (!alignments.empty()) { out << ",\"placement105_property19\":"; pairs(alignments); }
            if (!placement105_property8.empty()) {
                out << ",\"placement105_property8\":";
                pairs(placement105_property8);
            }
            if (!placement105_property32.empty()) {
                out << ",\"placement105_property32\":";
                pairs(placement105_property32);
            }
            if (!placement105_property35.empty()) {
                out << ",\"placement105_property35\":";
                pairs(placement105_property35);
            }
            if (!transfer_requests.empty()) {
                out << ",\"transfer_motion_simulated\":false,\"transfer_requests\":";
                pairs(transfer_requests);
            }
            if (!placement105_actions.empty()) {
                out << ",\"placement105_actions\":[";
                bool comma=false;
                for (const auto& [id,lists]:placement105_actions) {
                    out << (comma?",[":"[") << id << ',';
                    lists.write(out);
                    out << ']';
                    comma=true;
                }
                out << ']';
            }
        }
        if (!placement_cells.empty()) {
            out << ",\"placement_cells\":";
            pairs(placement_cells);
            out << ",\"placement_positions\":";
            pairs(placement_positions);
            out << ",\"placement_changes\":";
            pairs(placement_changes);
        }
        ci_buildings.describe(out);
        if (town_references.contains(links.town)) links.describe(out);
        if (!pier_changes.empty()) {
            out << ",\"pier_changes\":";
            pairs(pier_changes);
            out << ",\"pier_protections\":";
            pairs(pier_protections);
        }
        if (!point_rows.empty()) {
            out << ",\"point_rows\":";
            numbers(point_rows);
            out << ",\"point_changes\":";
            pairs(point_changes);
            if (!array_changes.empty()) {
                out << ",\"array_changes\":";
                pairs(array_changes);
                out << ",\"offset_reads\":";
                pairs(offset_reads);
                out << ",\"offset_writes\":";
                pairs(offset_writes);
            }
            out << ",\"point_settings\":";
            pairs(point_settings);
            if (!radius_changes.empty()) {
                out << ",\"radius_changes\":";
                pairs(radius_changes);
                out << ",\"radius_switches\":";
                pairs(radius_switches);
            }
        }
        if (!local_changes.empty()) {
            out << ",\"local_rows\":";
            numbers(local_rows);
            out << ",\"local_changes\":[";
            for (std::size_t i=0;i<local_changes.size();++i) {
                if (i) out << ',';
                numbers(local_changes[i]);
            }
            out << "],\"animated_settings\":[";
            for (std::size_t i=0;i<animated_settings.size();++i) {
                if (i) out << ',';
                numbers(animated_settings[i]);
            }
            out << ']';
        }
        if (!abode_settings.empty()) {
            out << ",\"abode_settings\":[";
            for (std::size_t i=0;i<abode_settings.size();++i) {
                if (i) out << ',';
                numbers(abode_settings[i]);
            }
            out << ']';
        }
        if (!static_rows.empty()) {
            out << ",\"nearby_mobile_rows\":";
            numbers(static_rows);
        }
        if (!static_commands.empty()) {
            out << ",\"static_commands\":[";
            for (std::size_t i=0;i<static_commands.size();++i) {
                if (i) out << ',';
                numbers(static_commands[i]);
            }
            out << "],\"static_settings\":[";
            for (std::size_t i=0;i<static_settings.size();++i) {
                const auto& s=static_settings[i];
                out << (i?",[":"[") << s.type << ',' << s.row << ',' << s.flags << ']';
            }
            out << ']';
        }
        if (restored.help) out << ",\"restored_help\":" << *restored.help;
        if (help && (!help_commands.empty() || !help_reads.empty())) {
            out << ",\"help_commands\":";
            numbers(help_commands);
            out << ",\"help_reads\":";
            numbers(help_reads);
        }
        if (ground) {
            out << ",\"focus_count\":" << focus.size() << ",\"focus_ids\":";
            numbers(focus_ids);
            out << ",\"focus_words\":";
            numbers(focus_words);
            out << ",\"grounded_subtypes\":";
            numbers(subtypes);
            if (!feature_cells.empty()) {
                out << ",\"feature_cells\":[";
                for (const auto& cell:feature_cells) {
                    if (&cell!=&feature_cells.front()) out << ',';
                    numbers(cell);
                }
                out << ']';
                if (oriented.handle) {
                    const auto& r=records[oriented.handle-1];
                    out << ",\"oriented_feature\":["
                        << oriented.handle << ',' << oriented.scale << ',' << oriented.height << ','
                        << r.requested_y << ',' << unsigned(oriented.indestructible) << ','
                        << unsigned(oriented.fireproof) << ']';
                }
                if (!feature_music.empty()) {
                    out << ",\"feature_music\":";
                    numbers(feature_music.front());
                }
                if (!feature_angles.empty()) {
                    out << ",\"feature_angles\":[";
                    bool comma=false;
                    for (const auto& [id,angle]:feature_angles) {
                        out << (comma?",[":"[") << id << ',' << angle << ']';
                        comma=true;
                    }
                    out << ']';
                }
            }
            if (!island_origins.empty()) {
                out << ",\"island_origins\":[";
                bool comma=false;
                for (const auto& row:island_origins) {
                    if (comma) out << ',';
                    numbers(row);
                    comma=true;
                }
                out << ']';
            }
            if (!island_moves.empty()) {
                out << ",\"island_moves\":";
                pairs(island_moves);
            }
            if (!island_focus.empty()) {
                out << ",\"island_focus\":[";
                bool comma=false;
                for (const auto& row:island_focus) {
                    if (comma) out << ',';
                    numbers(row);
                    comma=true;
                }
                out << ']';
            }
            if (day.internal) out << ",\"day_internal\":" << std::bit_cast<Word>(*day.internal);
            if (day.running) out << ",\"day_running\":" << *day.running;
            if (!day_requests.empty() || !day_reads.empty()) {
                out << ",\"day_requests\":";
                numbers(day_requests);
                out << ",\"day_reads\":";
                numbers(day_reads);
            }
            if (has_residents()) {
                out << ",\"resident_bindings\":";
                pairs(resident_bindings);
            }
            if (has_residents() || !resident_writes.empty() || !dropped_reads.empty()) {
                auto rows=[&](const auto& items) {
                    out << '[';
                    for (std::size_t i=0;i<items.size();++i) {
                        if (i) out << ',';
                        numbers(items[i]);
                    }
                    out << ']';
                };
                out << ",\"resident_writes\":";
                rows(resident_writes);
                out << ",\"resident_reads\":";
                rows(resident_reads);
                out << ",\"discarded_initial_reads\":";
                rows(dropped_reads);
            }
            out << ",\"flock_handles\":";
            numbers(flocks);
            if (!flock_commands.empty()) {
                out << ",\"flock_commands\":[";
                for (std::size_t i=0;i<flock_commands.size();++i) {
                    if (i) out << ',';
                    numbers(flock_commands[i]);
                }
                out << "],\"flock_settings\":[";
                bool comma=false;
                for (auto [handle,settings]:flock_settings) {
                    if (comma) out << ',';
                    numbers(std::array{handle,settings[0],settings[1],settings[2]});
                    comma=true;
                }
                out << ']';
            }
            out << ",\"building_xz_words\":";
            numbers(building_centers);
            if (!active_zone.empty()) {
                out << ",\"zone_words\":";
                numbers(active_zone);
                out << ",\"zone_counts\":";
                numbers(zone_counts);
                out << ",\"zone_restored\":" << (restored.zone.empty()?"false":"true");
            }
            if (restored.bookmarks)
                out << ",\"restored_bookmark_visible\":" << *restored.bookmarks;
            if (bookmark_visible) out << ",\"bookmark_visible\":" << *bookmark_visible;
            if (bookmark_visible || !bookmark_queries.empty()) {
                out << ",\"bookmark_commands\":";
                numbers(bookmark_commands);
                out << ",\"bookmark_queries\":";
                numbers(bookmark_queries);
                out << ",\"bookmark_results\":";
                numbers(bookmark_results);
            }
            if (!mobile_handles.empty()) {
                out << ",\"mobile_handles\":";
                numbers(mobile_handles);
            }
            if (restored.mobile) out << ",\"restored_mobile_byte\":" << *restored.mobile;
            if (restored.mobile || !mobile_commands.empty()) {
                out << ",\"mobile_commands\":[";
                for (std::size_t i=0;i<mobile_commands.size();++i) {
                    if (i) out << ',';
                    numbers(mobile_commands[i]);
                }
                out << "],\"mobile_settings\":[";
                for (std::size_t i=0;i<mobile_settings.size();++i) {
                    if (i) out << ',';
                    if (mobile_settings[i]) out << *mobile_settings[i];
                    else out << "null";
                }
                out << ']';
            }
            out << ",\"timer_reads\":";
            numbers(timer_reads);
            if (empty_player) out << ",\"empty_player_reads\":" << player_reads;
            if (missing_import) {
                out << ",\"missing_import_at\":";
                numbers(*missing_import);
            }
            if (fallback_handle) {
                out << ",\"fallback_handle\":" << fallback_handle
                    << ",\"assigned_handle\":" << assigned_handle << ",\"fallback_lookups\":";
                numbers(fallback_lookups);
                if (assigned_cell) {
                    out << ",\"assigned_moved\":" << (assigned_moved?"true":"false") << ",\"assigned_cell\":";
                    numbers(*assigned_cell);
                    out << ",\"assigned_position\":";
                    numbers(ground->ci_assigned_position((*assigned_cell)[0],(*assigned_cell)[1]));
                }
                if (discarded_key20) out << ",\"discarded_key20\":true";
                if (fallback_stage) {
                    out << ",\"fallback_stage\":" << *fallback_stage
                        << ",\"stage_tail_flags\":[1,1,1],\"action_lists\":";
                    actions.write(out);
                    if (!stage_writes.empty()) {
                        auto pairs=[&](const auto& rows) {
                            out << '[';
                            for (std::size_t i=0;i<rows.size();++i) {
                                if (i) out << ',';
                                numbers(rows[i]);
                            }
                            out << ']';
                        };
                        out << ",\"stage_writes\":";
                        pairs(stage_writes);
                        out << ",\"stage_reads\":";
                        pairs(stage_reads);
                        if (!learning_changes.empty() || !knowledge_reads.empty()) {
                            out << ",\"learning_enabled\":";
                            numbers(learning);
                            out << ",\"learning_changes\":";
                            pairs(learning_changes);
                            out << ",\"knowledge_reads\":";
                            pairs(knowledge_reads);
                        }
                        if (plain_key_read) out << ",\"plain_key20\":" << *written_key20;
                        if (released) out << ",\"released_handle\":" << assigned_handle
                                          << ",\"external_dispatch_replayed\":false";
                    }
                }
                if (written_key20) {
                    out << ",\"written_key20\":" << *written_key20 << ",\"key20_reads\":";
                    numbers(key20_reads);
                }
            }
        }
        if (!valid_reads.empty()) {
            out << ",\"valid_reads\":";
            numbers(valid_reads);
        }
        if (!position_bindings.empty()) {
            out << ",\"position_bindings\":[";
            for (std::size_t i=0;i<position_bindings.size();++i) {
                if (i) out << ',';
                numbers(position_bindings[i]);
            }
            out << ']';
        }
        if (!field_origins.empty()) {
            out << ",\"field_origins\":";
            pairs(field_origins);
        }
        if (!attached.empty()) {
            out << ",\"attached_fields\":";
            pairs(attached);
            out << ",\"field_releases\":";
            numbers(detached);
        }
        if (!clicked_at.empty()) {
            out << ",\"click_samples\":" << clicked_at.size() << ",\"click_queries\":";
            pairs(click_queries);
            if (!click_clears.empty()) {
                out << ",\"click_clears\":";
                pairs(click_clears);
            }
        }
        if (!placed.empty()) {
            out << ",\"placed_objects\":[";
            for (std::size_t i=0;i<placed.size();++i) {
                const auto& item=placed[i];
                if (i) out << ',';
                numbers(std::array<Word,6>{item.id,item.subtype,item.x,item.z,item.offset,item.interaction});
            }
            out << "],\"placed_commands\":";
            pairs(placed_commands);
            if (!placed_focus.empty()) {
                out << ",\"placed_focus\":";
                pairs(placed_focus);
                out << ",\"placed_yaw\":[";
                bool comma=false;
                for (const auto& [id,angle]:placed_yaw) {
                    if (comma) out << ',';
                    numbers(std::array<Word,2>{id,angle});
                    comma=true;
                }
                out << ']';
            }
        }
        if (!belief_events.empty()) {
            out << ",\"town_beliefs\":";
            pairs(belief_events);
        }
        if (!desires.empty()) {
            out << ",\"town_desires\":[";
            bool comma=false;
            for (const auto& [key,d]:desires) {
                out << (comma?",":"") << '[' << key.first << ',' << key.second << ',';
                if (d.base) out << *d.base;
                else out << "null";
                out << ',' << d.boost << ']';
                comma=true;
            }
            out << "],\"boost_changes\":[";
            for (std::size_t i=0;i<changes.size();++i) {
                if (i) out << ',';
                numbers(changes[i]);
            }
            out << "],\"desire_reads\":";
            numbers(desire_reads);
        }
        if (flight.active()) {
            std::vector<std::array<Word,9>> moves;
            auto append=[&](Word step,Word axis,Word duration,const CameraFlight::Path& path) {
                const auto& a=path.start;
                const auto& b=path.end;
                moves.push_back({step+1,3+axis,duration,a[0],a[1],a[2],b[0],b[1],b[2]});
            };
            std::size_t count=flight.samples.size();
            if (flight.first) {
                count+=flight.first->sample_count;
                for (Word i=0;i<2;++i) append(flight.first->issued,i,24000,flight.first->paths[i]);
            }
            for (Word i=0;i<2;++i) if (flight.paths[i]) {
                append(flight.issued,i,flight.duration,*flight.paths[i]);
            }
            out << ",\"camera_moves\":";
            pairs(moves);
            out << ",\"camera_clock_samples\":" << count
                << ",\"camera_motion_finished\":" << flight.finished(scene_update);
        }
        if (!camera_commands.empty() || !camera_reads.empty()) {
            out << ",\"camera_commands\":[";
            for (std::size_t i=0;i<camera_commands.size();++i) {
                if (i) out << ',';
                numbers(camera_commands[i]);
            }
            out << "],\"camera_reads\":";
            numbers(camera_reads);
            out << ",\"camera_pending\":[" << pending[0].has_value() << ',' << pending[1].has_value() << ']';
        }
        std::size_t markers=0,timers=0;
        for (const auto& item : records) {
            if (item.kind==Kind::marker) ++markers;
            if (item.kind==Kind::timer) ++timers;
        }
        if (trace_markers) {
            out << ",\"marker_offsets\":";
            pairs(marker_offsets);
        }
        if (!influences.empty()) {
            out << ",\"influence_bindings\":[";
            for (std::size_t i=0;i<influences.size();++i) {
                const auto& item=influences[i];
                out << (i?",":"") << "{\"handle\":" << item.handle << ",\"marker\":" << item.target
                    << ",\"radius_bits\":" << item.radius << '}';
            }
            out << ']';
        }
        if (!speed_events.empty()) {
            out << ",\"speed_owner\":" << speed_owner << ",\"speed_events\":[";
            for (std::size_t i=0;i<speed_events.size();++i) out << (i?",":"") << '"' << speed_events[i] << '"';
            out << ']';
        }
        out << ",\"player1_virtual_requests\":[";
        for (std::size_t i=0;i<player1.size();++i) out << (i?",":"") << (player1[i]?"true":"false");
        out << "],\"features_indexed\":" << level.features.size() << ",\"feature_rows\":[";
        for (std::size_t i=0;i<features.size();++i) out << (i?",":"") << features[i];
        out << "],\"camera_owner\":" << camera_owner << ",\"camera_events\":[";
        for (std::size_t i=0;i<camera_events.size();++i) out << (i?",":"") << '"' << camera_events[i] << '"';
        out << "],\"session_queries\":[";
        for (std::size_t i=0;i<policy_reads.size();++i) out << (i?",":"") << (policy_reads[i]?"true":"false");
        out << "],\"dialogue_events\":[";
        for (std::size_t i=0;i<dialogue_events.size();++i) out << (i?",":"") << '"' << dialogue_events[i] << '"';
        out << "],\"dialogue_owner\":" << dialogue_owner << ",\"abodes_indexed\":" << level.abodes.size()
            << ",\"abode_towns\":[";
        for (std::size_t i=0;i<abode_towns.size();++i) out << (i?",":"") << abode_towns[i];
        out << "],\"towns_indexed\":" << level.towns.size() << ",\"town_ids\":[";
        for (std::size_t i=0;i<lookups.size();++i) {
            if (i) out << ',';
            if (lookups[i]) out << *lookups[i];
            else out << "null";
        }
        out << "],\"markers_created\":" << markers << ",\"zero_requests\":" << timers
            << ",\"clock_advanced\":false,\"world_loaded\":false,\"x_words\":[";
        for (std::size_t i=0;i<x_words.size();++i) out << (i?",":"") << x_words[i];
        out << "],\"position_words\":[";
        for (std::size_t i=0;i<positions.size();++i) out << (i?",":"") << positions[i];
        out << "],\"object_globals\":[";
        bool comma=false;
        for (std::size_t i=0;i<globals.size();++i) {
            if (globals[i].type!=4) continue;
            out << (comma?",":"") << '[' << i+1 << ',' << globals[i].bits << ']';
            comma=true;
        }
        out << ']';
    }
};
} // namespace chl::entry
