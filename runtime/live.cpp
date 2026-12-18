#include "live.hpp"
#include "../engine/entry.hpp"
#include "digest.hpp"
#include "slot.hpp"
#include <algorithm>
#include <condition_variable>
#include <fstream>
#include <iomanip>
#include <thread>

namespace live {
using chl::Word;
using chl::require;
namespace fs=std::filesystem;
using Path=fs::path;

namespace {
Word number(std::string_view input) {
    Word result=0;
    const auto end=input.data()+input.size();
    auto parsed=std::from_chars(input.data(),end,result);
    require(parsed.ec==std::errc{} && parsed.ptr==end && input==std::to_string(result),"Invalid number.");
    return result;
}

std::string quote(std::string_view value) {
    std::string result="\"";
    for (unsigned char c:value) {
        if (c=='"' || c=='\\') result+='\\';
        result+=c<32 ? ' ' : char(c);
    }
    return result+'"';
}

struct Options {
    std::string profile,entry;
    Path source,slot;
};

Path utf8_path(const std::string& path) {
    return Path(std::u8string(path.begin(),path.end()));
}

struct Cancelled {};
constexpr Word max_events=chl::entry::max_live_updates;
}

// Only the worker executes instructions. While parked at a dispatch boundary it
// cannot touch the scene. The caller serializes access, including unload/load.
// No frame, reference, or thread identity is persisted.
class Session final : private chl::entry::UpdatePort {
    using Cursor=chl::entry::Cursor;
    std::mutex gate;
    std::condition_variable changed;
    std::thread worker;
    bool parked=false, closing=false, ended=false;
    std::exception_ptr failure;
    Cursor cursor{};
    std::string reason;
    chl::File program{};
    chl::entry::ObjectTable objects;
    std::string fingerprint,mesh_digest,near_digest,clip_digest;
    std::map<Word,std::string> rigs;
    bool calibrated=false, display=false, flight=false, voiced=false;
    bool extra_voice=false;
    std::string film_digest,music_digest,effect_digest,hand_digest;
    std::array<std::string,2> trail_audio{};
    static constexpr Word intro_length=1601;
    Word film_frame=0;
    Word camera_phase=0;
    std::optional<std::string> expected,recovery;
    std::string events;
    Word count=0,last_pick=0;
    Word target=0;
    std::vector<Word> collected;
    // Author objects live outside the VM handle range. Their input can
    // advance the same clock but must never become a game script ID.
    static constexpr Word beacon_id=1u<<30;
    struct Beacon { Word x,z; float y; bool lit=false; };
    std::optional<Beacon> beacon;
    bool dirty=false;
    bool matched_terminal=false,upgraded=false;
    bool old_redirect=false;
    std::string prior_digest;

    void before_extension(Cursor at,std::string_view old_reason) override {
        // Hash the old terminal view before this instruction consumes any
        // operand. Only a journal ending on that exact dispatch can use it.
        // Different versions may have stopped on different instructions
        // during the same dispatch. Compare against the final record only.
        if (!prior_digest.empty() && !matched_terminal) {
            // A film completion re-enters the dispatch whose input was
            // already counted. Every normal advance is still one ahead.
            const bool resumed=old_reason=="unverified_special" && film_frame==intro_length;
            matched_terminal=prior_digest==digest(serialize(at,resumed ? count : count+1,true,old_reason,old_redirect));
        }
    }

    void before_update(Cursor c) override {
        std::unique_lock lock(gate);
        cursor=c;
        parked=true;
        changed.notify_one();
        changed.wait(lock,[&]{return !parked || closing;});
        if (closing) throw Cancelled{};
    }
    void finished(Cursor c,const char* stop) override {
        cursor=c;
        if (stop) reason=stop;
    }
    void run() noexcept {
        std::exception_ptr error;
        try {
            std::ostringstream ignored;
            chl::entry::begin(program,options.entry,ignored,ignored,&objects,nullptr,false,nullptr,this);
        } catch (Cancelled&) {
        } catch (...) { error=std::current_exception(); }
        std::lock_guard lock(gate);
        failure=error;
        ended=true;
        changed.notify_one();
    }
    void wait(std::unique_lock<std::mutex>& lock) {
        changed.wait(lock,[&]{return parked || ended;});
        if (failure) std::rethrow_exception(failure);
    }
    void prepare() {
        const auto& [profile,entry,source,slot]=options;
        require(profile=="bw120" || profile=="ci","Unknown edition.");
        require(entry=="auto" || number(entry),"Invalid entry.");
        require(source.is_absolute() && slot.is_absolute() && fs::is_directory(source),
                "Use an absolute input directory and an absolute save path.");
        const bool folder=fs::is_directory(slot);
        const auto relative=fs::weakly_canonical(folder ? slot : slot.parent_path())
                                .lexically_relative(fs::canonical(source));
        require((folder || slot.extension()==".bwslot") &&
                (relative.empty() || *relative.begin()==".."),"Separate the session input and output directories.");
        const bool bw=profile=="bw120";
        const Word version=bw ? 7 : 8;
        std::string manifest=profile+" "+entry+"\n";
        // Hash exactly the bytes passed to each parser. Do not reopen an input
        // after checking it, and never write to the reference directory.
        auto read=[&](const std::string& name,bool simulation=true,std::size_t limit=32*1024*1024) {
            const Path path=source/name;
            require(fs::is_regular_file(fs::symlink_status(path)),"Missing or linked session input.");
            auto size=fs::file_size(path);
            require(size<=limit,"Session file too large.");
            std::string bytes(size,'\0');
            std::ifstream input(path,std::ios::binary);
            require(input.read(bytes.data(),size) && input.peek()==EOF && !input.bad(),"Changed session input.");
            if (simulation) manifest+=name+" "+digest(bytes)+"\n";
            return std::istringstream(std::move(bytes));
        };
        auto script=read(profile+".chl");
        auto level=read(profile+".txt");
        auto editor=read(profile+".edt");
        auto terrain=read(profile+".lnd");
        const auto mesh=read(profile+".bwmesh");
        const auto data=mesh.view();
        require(data.size()>=64 && data.starts_with("BWVIEW01") &&
                static_cast<unsigned char>(data[8])==version,"Mesh version mismatch.");
        mesh_digest=digest(data.substr(0,data.size()-32));
        for (size_t i=0;i<32;++i) {
            unsigned char byte=data[data.size()-32+i];
            require(mesh_digest[2*i]=="0123456789abcdef"[byte>>4] &&
                    mesh_digest[2*i+1]=="0123456789abcdef"[byte&15],"Mesh checksum mismatch.");
        }
        // Optional close-up material doesn't alter the VM or invalidate a
        // replay. Refuse mismatched layers before the client decodes a PNG.
        if (fs::exists(source/(profile+".near.png")) || fs::exists(source/(profile+".near.sha256"))) {
            auto image=read(profile+".near.png",false,48*1024*1024);
            auto signature=read(profile+".near.sha256",false,65);
            std::string bytes;
            bytes.reserve(terrain.view().size()+data.size()+image.view().size());
            bytes.append(terrain.view()).append(data).append(image.view());
            require(signature.view()==digest(bytes)+"\n","Close-up material checksum mismatch.");
            near_digest=digest(image.view());
        }
        chl::Layout layout;
        program=bw ? chl::read_full(script,version,layout) : chl::read(script,version);
        objects.bind_level(level,version,true);
        objects.bind_scene(editor,terrain,version);
        if (bw) {
            objects.bind_data(std::move(layout.data));
            if (fs::exists(fs::symlink_status(source/"residents"))) {
                require(fs::is_directory(fs::symlink_status(source/"residents")),
                        "Missing or linked residents directory.");
                // Optional display inputs, independent of the event journal.
                for (Word role:{49u,52u,53u}) {
                    auto file=read("residents/"+std::to_string(role)+".bwrig",false,384*1024);
                    auto blob=file.view();
                    require(blob.size()>=263320 && blob.starts_with("BWRIG1\r\n") &&
                            blob[8]==char(role) && !blob[9] && !blob[10] && !blob[11],
                            "Mismatched BW resident model.");
                    rigs.emplace(role,digest(blob));
                }
                if (fs::exists(fs::symlink_status(source/"residents/intro.bwanm"))) {
                    // Fixed display pack for these 22-bone rigs. The client
                    // rechecks the digest and individual poses before use.
                    constexpr std::size_t extent=1150620;
                    auto file=read("residents/intro.bwanm",false,extent);
                    auto blob=file.view();
                    constexpr std::string_view earlier("BWANM1\r\n\x0c\0\0\0\x16\0\0\0",16);
                    constexpr std::string_view swim("BWANM1\r\n\x0f\0\0\0\x16\0\0\0",16);
                    constexpr std::string_view panic("BWANM1\r\n\x11\0\0\0\x16\0\0\0",16);
                    constexpr std::string_view header("BWANM1\r\n\x1f\0\0\0\x16\0\0\0",16);
                    require((blob.size()==extent && blob.starts_with(header)) ||
                            (blob.size()==518852 && blob.starts_with(panic)) ||
                            (blob.size()==459676 && blob.starts_with(swim)) ||
                            (blob.size()==345568 && blob.starts_with(earlier)),
                            "Mismatched BW resident animation pack.");
                    clip_digest=digest(blob);
                }
            }
            if (fs::exists(fs::symlink_status(source/"bw120.beacon"))) {
                constexpr std::string_view prefix="BW-BEACON-1\t";
                const auto file=read("bw120.beacon",true,prefix.size()+10);
                const auto row=file.view();
                const auto tab=row.find('\t',prefix.size());
                require(row.starts_with(prefix) && tab!=row.npos && row.back()=='\n',
                        "Invalid BW beacon.");
                const Word x=number(row.substr(prefix.size(),tab-prefix.size()));
                const Word z=number(row.substr(tab+1,row.size()-tab-2));
                beacon=Beacon{x,z,objects.beacon_height(x,z)};
            }
            if (fs::exists(fs::symlink_status(source/"bw120.objective"))) {
                constexpr std::string_view prefix="BW-GOAL-1\tcollect\t";
                const auto rule=read("bw120.objective",true,prefix.size()+2);
                const auto row=rule.view();
                require(row.size()==prefix.size()+2 && row.starts_with(prefix) && row.back()=='\n' &&
                        row[prefix.size()]>='1' && row[prefix.size()]<='3',"Invalid BW objective.");
                target=Word(row[prefix.size()]-'0');
            }
            const bool third_line=fs::exists(source/"audio/speech/7-60.wav");
            extra_voice=fs::exists(source/"audio/speech/7-59.wav");
            require(!extra_voice || third_line,"Extra BW voice requires the third line.");
            constexpr std::array<unsigned,8> following{63,61,62,64,65,66,67,68};
            std::vector<std::pair<unsigned,std::string>> lines;
            bool preceding=extra_voice;
            for (const auto sample:following) {
                const auto path="audio/speech/7-"+std::to_string(sample)+".wav";
                const bool present=fs::exists(fs::symlink_status(source/path));
                require(!present || preceding,"Incomplete BW dialogue sequence.");
                if (present) lines.emplace_back(sample,path);
                preceding=present;
            }
            if (third_line)
                require(fs::exists(source/"bw120.camera") && fs::exists(source/"audio/speech/7-58.wav"),
                        "Third BW line requires the camera and both preceding lines.");
            if (fs::exists(source/"bw120.camera")) {
                require(read("bw120.camera",true,16).view()=="frame-us-v1\n","Invalid BW camera clock.");
                flight=true;
                if (fs::exists(source/"audio/speech/7-58.wav")) {
                    for (auto directory:{"audio","audio/speech"})
                        require(fs::is_directory(fs::symlink_status(source/directory)),"Invalid voice directory.");
                    auto frames=[&](const std::string& path) {
                        auto file=read(path,true,16*1024*1024);
                        const auto pcm=file.view();
                        auto little=[&](size_t at) {
                            Word value=0;
                            for (size_t i=0;i<4;i++) value|=Word(static_cast<unsigned char>(pcm[at+i]))<<(i*8);
                            return value;
                        };
                        require(pcm.size()>=46 && !(pcm.size()%2) && pcm.starts_with("RIFF") &&
                                little(4)==pcm.size()-8 && pcm.substr(8,8)=="WAVEfmt " &&
                                little(16)==16 && little(20)==0x00010001 && little(24)==22050 &&
                                little(28)==44100 && little(32)==0x00100002 &&
                                pcm.substr(36,4)=="data" && little(40)==pcm.size()-44,"Invalid BW dialogue PCM.");
                        return little(40)/2;
                    };
                    const auto first=frames("audio/speech/7-57.wav");
                    const auto second=frames("audio/speech/7-58.wav");
                    const auto third=third_line ? frames("audio/speech/7-60.wav") : 0u;
                    const auto extra=extra_voice ? frames("audio/speech/7-59.wav") : 0u;
                    std::array<Word,8> later{};
                    for (const auto& [sample,path]:lines) later[sample-61]=frames(path);
                    objects.bind_speech(first,second,third,extra,later);
                    voiced=true;
                }
            }
            if (fs::exists(fs::symlink_status(source/"intro.ogv"))) {
                require(extra_voice && lines.size()>=5,"Intro requires the first nine speech bindings.");
                // Every input digest is derived before starting the worker.
                // A script can request an ID but cannot supply a decoder path.
                auto movie=read("intro.ogv",false,21417455);
                film_digest=digest(movie.view());
                require(movie.view().size()==21417455 &&
                    film_digest=="4984a5db2a39902de6c8a0d214692a2e1e5695f678b2102b27442a5f766dd7ea",
                    "Unverified BW intro video.");
                manifest+="intro.ogv "+film_digest+"\n";
                if (fs::exists(fs::symlink_status(source/"audio/music"))) {
                    require(fs::is_directory(fs::symlink_status(source/"audio/music")),
                            "Invalid music directory.");
                    auto music=read("audio/music/54.wav",false,17072684);
                    music_digest=digest(music.view());
                    require(music.view().size()==17072684 &&
                        music_digest=="7abb2d7e285dfd17acaa3df78478016455a6655c07ac83f6a434387ea471122e",
                        "Unverified BW intro music.");
                    manifest+="audio/music/54.wav "+music_digest+"\n";
                }
                objects.bind_intro();
            }
            if (fs::exists(fs::symlink_status(source/"intro.bwfx"))) {
                require(!film_digest.empty(),"BW intro effect requires the movie.");
                auto cells=read("intro.bwfx",false,12296);
                effect_digest=digest(cells.view());
                require(cells.view().size()==12296 &&
                        effect_digest=="3d46e8c2056aabb944790c9b6df958986072afa022c885d4f9be12cd57a9ba45",
                        "Unverified BW intro effect.");
                // Like rigs, the atlas is a fixed optional display resource.
                // Pre-effect saves keep their existing world identity.
                objects.bind_intro_effect();
            }
            if (fs::exists(fs::symlink_status(source/"audio/101.wav")) ||
                fs::exists(fs::symlink_status(source/"audio/152.wav"))) {
                require(!effect_digest.empty(),"BW intro sounds require the effect.");
                auto first=read("audio/101.wav",false,180266);
                auto second=read("audio/152.wav",false,83882);
                trail_audio={digest(first.view()),digest(second.view())};
                require(trail_audio[0]=="727bc2f34829797f6f9343892ae34cd3378b1e53fab118aee6040025ca11c9ee" &&
                        trail_audio[1]=="49c320b0d38245fdef7222c1ffb710adf8db0976592d6f4dfaabe872fed2a6d2",
                        "Unverified BW intro sounds.");
                objects.bind_intro_sounds();
            }
            if (fs::exists(fs::symlink_status(source/"intro.bwhand"))) {
                require(!trail_audio[0].empty(),"BW intro hand requires the two post-movie cues.");
                auto hand=read("intro.bwhand",false,309384);
                hand_digest=digest(hand.view());
                require(hand.view().size()==309384 &&
                        hand_digest=="057e0185ecaa81a8b952a4684e4ce04c6d045ec95632d1212105d62a321ce392",
                        "Unverified BW intro hand.");
                objects.bind_intro_hand();
                // Only the observed initial town and its original entry.
                // The map and script already contribute to the journal.
                if (digest(script.view())=="0cc4cf1c0a84a3aefef3f091cb5bddbe4b036d4b451579a9e9099531ed7ff9b9" &&
                    digest(level.view())=="e665683ae4b0d361f5a7eff1fe489d75a291cbdcaf7fb1742f6041e65e5c7955")
                    objects.bind_welcome();
            }
            if (fs::exists(source/"land1begin.exc")) {
                auto zone=read("land1begin.exc");
                objects.bind_zone("land1begin.exc",zone);
            }
        } else {
            if (fs::exists(fs::symlink_status(source/"ci.foundation"))) {
                auto geometry=read("ci.foundation",true,32);
                objects.bind_ci_foundation(geometry);
            }
            if (fs::exists(source/"20.sav")) {
                auto world=read("20.sav");
                objects.identify_types(world,true);
            }
            if (fs::exists(source/"ci.display.ms")) {
                require(!fs::exists(source/"ci.transition.tsv"),"Choose one CI display clock.");
                auto input=read("ci.display.ms",true,11);
                std::string duration;
                require(std::getline(input,duration) && !input.eof() && input.peek()==EOF,
                        "Expected one display duration.");
                objects.begin_display(number(duration));
                display=true;
                if (fs::exists(source/"ci.opening.tsv")) {
                    auto opening=read("ci.opening.tsv");
                    objects.bind_opening(opening);
                    calibrated=true;
                }
                if (fs::exists(source/"ci.strength.tsv")) {
                    require(calibrated,"CI strength requires opening draws.");
                    auto calibration=read("ci.strength.tsv",true,36);
                    objects.bind_companion_strength(calibration);
                }
            } else if (fs::exists(source/"ci.opening.tsv") || fs::exists(source/"ci.transition.tsv")) {
                auto opening=read("ci.opening.tsv"), transition=read("ci.transition.tsv");
                objects.bind_opening(opening);
                objects.bind_transition_time(transition);
                calibrated=true;
            }
            objects.set_empty_player(true);
        }
        objects.configure("0000,dialogue,waits");
        fingerprint=digest(manifest);
        if (folder) options.slot/=profile+"-"+fingerprint+".bwslot";
    }
    std::string state() const {
        return serialize(cursor,count,ended,reason);
    }
    std::string serialize(const Cursor& cursor,Word count,bool ended,std::string_view reason,
                          bool legacy_walk=false) const {
        if (failure) std::rethrow_exception(failure);
        std::ostringstream out;
        out.imbue(std::locale::classic());
        out << std::setprecision(std::numeric_limits<float>::max_digits10);
        out << "{\"profile\":" << quote(options.profile) << ",\"entry\":" << quote(options.entry)
            << ",\"inputs\":" << quote(fingerprint) << ",\"mesh\":" << quote(mesh_digest)
            << ",\"calibrated\":" << (calibrated?"true":"false") << ",\"dispatch\":" << cursor.dispatch
            << ",\"tick\":" << objects.world_tick() << ",\"turns\":" << count
            << ",\"task\":" << cursor.task << ",\"script\":" << cursor.script
            << ",\"pc\":" << cursor.pc << ",\"operand\":" << cursor.operand
            << ",\"instructions\":" << cursor.instructions
            << ",\"ended\":" << (ended?"true":"false") << ",\"stop\":" << quote(reason)
            << ",\"reads\":" << objects.selections_read() << ",\"clears\":" << objects.selections_cleared()
            << ",\"last_pick\":" << last_pick << ",\"objects\":[";
        bool comma=false;
        for (const auto& item:objects.instances()) {
            if (comma) out << ',';
            out << "{\"id\":" << item.id << ",\"type\":" << item.type << ",\"subtype\":";
            if (item.subtype==~Word{}) out << "null"; else out << item.subtype;
            out << ",\"selectable\":" << (item.selectable?"true":"false")
                << ",\"interaction\":" << item.interaction << ",\"position\":[";
            for (int i=0;i<3;i++) {
                const auto f=std::bit_cast<float>(item.position[i]);
                require(std::isfinite(f),"Nonfinite world coordinate.");
                out << (i?",":"") << f;
            }
            out << "]}";
            comma=true;
        }
        out << ']';
        objects.presentation_state(out,legacy_walk);
        if (!film_digest.empty()) out << ",\"film_frame\":" << film_frame;
        if (beacon)
            out << ",\"beacon\":{\"id\":" << beacon_id << ",\"position\":["
                << beacon->x << ',' << beacon->y << ',' << beacon->z << "],\"ready\":"
                << (objects.can_select() ? "true" : "false") << ",\"lit\":"
                << (beacon->lit ? "true" : "false") << '}';
        if (target) {
            out << ",\"goal\":{\"target\":" << target << ",\"picks\":[";
            for (size_t i=0;i<collected.size();++i) out << (i?",":"") << collected[i];
            out << "],\"complete\":" << (collected.size()==target ? "true" : "false") << '}';
        }
        if (display) objects.describe_display(out);
        if (voiced) out << ",\"voice_cursor\":" << objects.voice_cursor();
        if (extra_voice) out << ",\"extra_cursor\":" << objects.voice_cursor(true);
        if (flight) {
            out << ",\"camera_phase\":" << camera_phase;
            objects.describe_follow(out);
            if (auto pose=objects.camera_pose()) {
                out << ",\"camera_pose\":[";
                for (int i=0;i<2;++i) {
                    out << (i?",[":"[");
                    for (int j=0;j<3;++j) {
                        const float value=std::bit_cast<float>((*pose)[i][j]);
                        require(std::isfinite(value),"Nonfinite camera coordinate.");
                        out << (j?",":"") << value;
                    }
                    out << ']';
                }
                out << ']';
            }
        }
        out << '}';
        return out.str();
    }
    void advance(Word input,Word phase=0,Word audio=0,Word extra=0) {
        require(!ended && count<max_events,"Session stopped or journal full.");
        require(!objects.awaiting_intro(),"BW intro is playing.");
        require(phase<100000 && (flight || !phase),"Expected camera phase 0-99999.");
        {
            std::unique_lock lock(gate);
            require(objects.valid_voice_cursor(audio),"Invalid playback cursor.");
            require(objects.valid_voice_cursor(extra,true),"Invalid extra playback cursor.");
            if (display) objects.sample_display(input);
            else if (program.version==7) {
                if (input==beacon_id) {
                    require(beacon && objects.can_select(),"Invalid selection.");
                    objects.sample_input(0);
                    beacon->lit=true;
                } else objects.sample_input(input);
            }
            else require(!input,"Selection unavailable for this profile.");
            if (flight) {
                // One 100 ms dispatch boundary plus the measured sub-frame
                // difference. Validate the pick before touching the clock.
                objects.sample_camera_us(100000+phase-camera_phase,phase);
                camera_phase=phase;
            }
            if (voiced) objects.sample_voice(audio,extra);
            if (!display && input) {
                last_pick=input;
                // Only count selections accepted by the world. The rule
                // observes the click without consuming the script's event.
                if (collected.size()<target &&
                    std::find(collected.begin(),collected.end(),input)==collected.end())
                    collected.push_back(input);
            }
            parked=false;
            changed.notify_one();
            wait(lock);
        }
        ++count;
        events+=std::to_string(input);
        if (flight) events+=","+std::to_string(phase);
        if (voiced) events+=","+std::to_string(audio);
        if (extra_voice) events+=","+std::to_string(extra);
        if (!film_digest.empty()) events+=",0";
        events+=" "+digest(state())+"\n";
        dirty=true;
    }
    // The movie suspends this dispatch. Seeking or finishing it consumes
    // neither a world tick nor a new selection, audio or camera sample.
    void intro(Word frame) {
        require(!ended && parked && objects.awaiting_intro() && count && !film_digest.empty(),
                "No pending BW intro.");
        require(frame>=film_frame && frame<=intro_length,"Invalid BW intro position.");
        if (frame==film_frame) return;
        const auto mark=events.rfind(',');
        require(mark!=std::string::npos,"Missing BW intro record.");
        film_frame=frame;
        if (frame==intro_length) {
            std::unique_lock lock(gate);
            objects.complete_intro();
            parked=false;
            changed.notify_one();
            wait(lock);
        }
        events.resize(mark+1);
        events+=std::to_string(frame)+" "+digest(state())+"\n";
        dirty=true;
    }
    std::string header() const {
        return (!film_digest.empty() ? "BW-PLAY-6 " : extra_voice ? "BW-PLAY-5 " : voiced ? "BW-PLAY-4 " : flight ? "BW-PLAY-3 " :
                display ? "BW-PLAY-2 " : "BW-PLAY-1 ")+
               options.profile+" "+options.entry+" "+fingerprint+"\n";
    }
    std::string checkpoint() const {
        const auto body=header()+events;
        return body+"END "+digest(body)+"\n";
    }
    void replay(const std::string& data) {
        const auto start=header();
        require(data.starts_with(start),"Save schema, edition, entry or input digest mismatch.");
        require(data.size()>=start.size()+69,"Short save.");
        const auto body=data.substr(0,data.size()-69);
        require(data.substr(body.size())=="END "+digest(body)+"\n","Save checksum mismatch.");
        std::istringstream records(body.substr(start.size()));
        std::string row;
        bool redirect_seen=false;
        while (std::getline(records,row)) {
            const auto space=row.find(' ');
            require(space<=(!film_digest.empty()?37u:extra_voice?32u:voiced?24u:flight?16u:10u) && row.size()==space+65,"Invalid event length.");
            if ((voiced || (display && calibrated)) && records.peek()==EOF)
                prior_digest=row.substr(space+1);
            auto previous=events.size();
            if (flight) {
                const auto comma=row.find(',');
                require(comma<space,"Missing camera phase.");
                const auto second=voiced ? row.find(',',comma+1) : space;
                require(!voiced || second<space,"Missing playback cursor.");
                const auto third=extra_voice ? row.find(',',second+1) : space;
                require(!extra_voice || third<space,"Missing extra playback cursor.");
                const auto fourth=!film_digest.empty() ? row.find(',',third+1) : space;
                require(film_digest.empty() || fourth<space,"Missing BW intro position.");
                const auto frame=film_digest.empty() ? 0u : number(row.substr(fourth+1,space-fourth-1));
                advance(number(row.substr(0,comma)),number(row.substr(comma+1,second-comma-1)),
                        voiced ? number(row.substr(second+1,third-second-1)) : 0,
                        extra_voice ? number(row.substr(third+1,fourth-third-1)) : 0);
                if (frame) intro(frame);
            } else advance(number(row.substr(0,space)));
            // Every previous row has already been checked. Always compare
            // this row's exact input spelling, even when its digest changed.
            require(events.size()-previous==row.size()+1 &&
                    events.compare(previous,space+1,row,0,space+1)==0,"Replay diverged.");
            // A missing optional resource can leave the very same terminal
            // instruction in place. A byte-identical row needs no migration.
            const bool exact=events.compare(previous,std::string::npos,row+"\n")==0;
            if (matched_terminal && !exact) {
                require(records.peek()==EOF && row.substr(space+1)==prior_digest,"Replay diverged.");
                prior_digest.clear();
                upgraded=true;
                return;
            }
            prior_digest.clear();
            if (voiced && flight && objects.has_fast_redirect()) {
                // Learn the old variant once at its first differing frame.
                // Reject a splice of the two serializations even with a
                // correctly recomputed footer and identical input events.
                if (!redirect_seen) {
                    redirect_seen=true;
                    old_redirect=!exact;
                }
                if (old_redirect) {
                    require(row.substr(space+1)==digest(serialize(cursor,count,ended,reason,true)),
                            "Replay diverged.");
                    upgraded=true;
                    continue;
                }
            }
            require(exact,"Replay diverged.");
        }
        require(events.size()+start.size()==body.size() && (upgraded || checkpoint()==data),
                "Incomplete event journal.");
        old_redirect=false;
        dirty=false;
    }
public:
    Options options;
    explicit Session(Options config):options(std::move(config)) {}
    ~Session() override {
        if (!worker.joinable()) return;
        {
            std::lock_guard lock(gate);
            closing=true;
            changed.notify_one();
        }
        worker.join();
    }
    void start(bool previous,bool must_exist,const Session* restart=nullptr) {
        prepare();
        expected=read_slot(options.slot,previous);
        if (restart)
            require(fingerprint==restart->fingerprint && expected==restart->expected && !restart->recovery,
                    "Save or input changed. Reload before restarting.");
        auto backup=options.slot;
        backup+=".previous";
        const auto data=previous ? read_slot(backup) : expected;
        require(!must_exist || data.has_value(),"Save not found.");
        {
            std::unique_lock lock(gate);
            worker=std::thread(&Session::run,this);
            wait(lock);
        }
        if (data && !restart) replay(*data);
        if (previous) recovery=data;
        dirty=previous || restart || upgraded;
    }
    std::string result() const {
        auto body=state();
        // A read-only view of the parked VM. Rendering an existing resident
        // must not change checksums of journals created before this view.
        std::ostringstream view;
        view.imbue(std::locale::classic());
        view << std::setprecision(std::numeric_limits<float>::max_digits10);
        view << "{\"ok\":true,\"dirty\":" << (dirty?"true":"false")
             << ",\"near\":" << quote(near_digest) << ",\"hash\":" << quote(digest(body))
             << ",\"residents\":[";
        bool comma=false;
        for (const auto& item:objects.resident_instances()) {
            if (comma) view << ',';
            view << "{\"id\":" << item.id << ",\"subtype\":" << item.subtype;
            if (!rigs.empty() && item.intro && rigs.contains(item.subtype))
                view << ",\"rig\":" << quote(rigs.at(item.subtype)) << ",\"scale\":" << item.scale;
            if (item.restarted_at) view << ",\"restarted_at\":" << item.restarted_at;
            view << ",\"walk\":[" << item.dx << ',' << item.dz << ',' << item.travelled << ']'
                 << ",\"moving\":" << (item.moving?"true":"false") << ",\"position\":[";
            for (int i=0;i<3;i++) {
                const auto f=std::bit_cast<float>(item.position[i]);
                require(std::isfinite(f),"Nonfinite resident coordinate.");
                view << (i?",":"") << f;
            }
            view << "]}";
            comma=true;
        }
        view << ']';
        // Pure presentation, derived from VM time. Old journal digests
        // must continue to refer to the unmodified simulation snapshot.
        if (flight && objects.fade_opacity()>0.f)
            view << ",\"fade_opacity\":" << objects.fade_opacity();
        if (!film_digest.empty()) view << ",\"film\":" << quote(film_digest);
        if (!music_digest.empty()) view << ",\"music\":" << quote(music_digest);
        if (!effect_digest.empty()) view << ",\"trail\":" << quote(effect_digest);
        if (!hand_digest.empty()) view << ",\"hand\":" << quote(hand_digest);
        if (!trail_audio[0].empty())
            view << ",\"trail_audio\":[" << quote(trail_audio[0]) << ',' << quote(trail_audio[1]) << ']';
        if (!rigs.empty()) {
            view << ",\"rigs\":{";
            bool separate=false;
            for (const auto& [role,hash]:rigs) {
                view << (separate?",":"") << quote(std::to_string(role)) << ':' << quote(hash);
                separate=true;
            }
            view << '}';
            if (!clip_digest.empty()) view << ",\"clips\":" << quote(clip_digest);
        }
        view << ",\"state\":" << body;
        if (upgraded) view << ",\"upgraded\":true";
        view << '}';
        return view.str();
    }
    void command(const std::vector<std::string>& parts) {
        if (parts.size()==1 && parts[0]=="state") return;
        if (parts.size()==1 && parts[0]=="save") {
            if (failure) std::rethrow_exception(failure);
            auto data=checkpoint();
            commit_slot(options.slot,expected,data,recovery);
            recovery.reset();
            upgraded=false;
            expected=std::move(data);
            dirty=false;
            return;
        }
        if (!film_digest.empty() && parts.size()==3 && parts[0]=="intro") {
            require(number(parts[1])==count,"Stale turn.");
            intro(number(parts[2]));
            return;
        }
        if (voiced && parts.size()==(extra_voice?6u:5u) && parts[0]=="mix") {
            require(number(parts[1])==count,"Stale turn.");
            advance(number(parts[2]),number(parts[3]),number(parts[4]),extra_voice ? number(parts[5]) : 0);
            return;
        }
        if (flight && parts.size()==4 && parts[0]=="shot") {
            require(number(parts[1])==count,"Stale turn.");
            advance(number(parts[2]),number(parts[3]));
            return;
        }
        require(parts.size()==3 && (display ? parts[0]=="frame" :
                (parts[0]=="step" || parts[0]=="pick")),"Unknown command.");
        require(number(parts[1])==count,"Stale turn.");
        const Word value=number(parts[2]);
        if (display) {
            require(value<100,"Expected frame phase 0-99.");
            advance(value);
        } else if (parts[0]=="pick") {
            require(value,"Select an existing ID.");
            advance(value);
        } else {
            require(value && value<=64 && value<=max_events-count,"Bad batch size.");
            require(!objects.awaiting_intro(),"BW intro is playing.");
            for (Word i=0;i<value && !ended && !objects.awaiting_intro();++i) advance(0);
        }
    }
};

Host::Host()=default;
Host::~Host()=default;
std::string Host::exchange(const std::string& request) {
    std::lock_guard guard(lock);
    try {
        require(request.size()<=16384 && request.find_first_of("\0\r\n",0,3)==std::string::npos,
                "Invalid session request.");
        std::istringstream input(request);
        std::vector<std::string> fields;
        std::string field;
        while (std::getline(input,field,'\t')) fields.push_back(field);
        require(!fields.empty() && request.back()!='\t',"Empty command.");
        if (request=="close") {
            session.reset();
            return "{\"ok\":true,\"closed\":true}";
        }
        const bool opening=fields.size()==5 && (fields[0]=="open" || fields[0]=="restore");
        if (opening || request=="load" || request=="previous" || request=="restart") {
            require(opening || session!=nullptr,"No session.");
            auto config=opening ? Options{fields[1],fields[2],utf8_path(fields[3]),utf8_path(fields[4])}
                                : session->options;
            auto next=std::make_unique<Session>(std::move(config));
            next->start(request=="previous" || fields[0]=="restore",
                        request=="load" || request=="previous" || fields[0]=="restore",
                        request=="restart" ? session.get() : nullptr);
            auto response=next->result();
            session.swap(next);
            return response;
        }
        require(session!=nullptr,"No session.");
        session->command(fields);
        return session->result();
    } catch (const std::exception& e) {
        return "{\"ok\":false,\"error\":"+quote(e.what())+"}";
    }
}
} // namespace live
