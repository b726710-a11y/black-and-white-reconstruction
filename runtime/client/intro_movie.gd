extends ColorRect
## The BW intro uses a silent video. Its music starts earlier, at SYS44.
signal completed

const FRAMES := 1601
const FPS := 24.0
const MUSIC_BYTES := 17072684
const Music := preload("res://music.gd")
var player := VideoStreamPlayer.new()
var score := AudioStreamPlayer.new()
const CUES := [101,152]
var sounds: Array[AudioStreamPlayer] = []
var staged := [-1.0,-1.0]
var started := [false,false]
var issued := [0,0]
var configured := false
var playing_music := false
var pending_music := -1.0
var start_frame := 0


func _ready() -> void:
    color = Color.BLACK
    mouse_filter = Control.MOUSE_FILTER_IGNORE
    visible = false
    player.mouse_filter = Control.MOUSE_FILTER_IGNORE
    player.expand = true
    player.loop = false
    player.finished.connect(_done)
    add_child(player)
    add_child(score)
    for i in CUES.size():
        var channel := AudioStreamPlayer.new()
        sounds.append(channel)
        add_child(channel)


func layout(view: Vector2) -> void:
    size = view
    if not visible:
        return
    var movie := Vector2(640.0,360.0)
    var scale_factor := minf(view.x/movie.x,view.y/movie.y)
    player.size = (movie * scale_factor).floor()
    player.position = ((view-player.size) * 0.5).floor()


func clear() -> void:
    visible = false
    player.stop()
    player.stream = null
    score.stream_paused = false
    score.stop()
    score.stream = null
    for channel in sounds:
        channel.stream_paused = false
        channel.stop()
        channel.stream = null
    staged.fill(-1.0)
    started.fill(false)
    issued.fill(0)
    configured = false
    playing_music = false
    pending_music = -1.0
    start_frame = 0


func position_frame() -> int:
    return clampi(floori(player.stream_position * FPS),start_frame,FRAMES-1)


func pause_media(paused: bool) -> void:
    if visible:
        player.paused = paused
    if not paused and pending_music >= 0.0:
        score.play(pending_music)
        pending_music = -1.0
    if playing_music:
        if score.playing:
            score.stream_paused = paused
    for i in CUES.size():
        var channel := sounds[i]
        if not paused and staged[i] >= 0.0:
            channel.play(staged[i])
            started[i] = true
            staged[i] = -1.0
        if started[i]:
            channel.stream_paused = paused


func read_cues(folder: String, hashes: Array) -> bool:
    if hashes.size() != CUES.size():
        return false
    for i in CUES.size():
        var path := folder.path_join("audio/%d.wav" % CUES[i])
        var size := 180266 if i == 0 else 83882
        var pcm := Music.read_data(path,size)
        var hashing := HashingContext.new()
        hashing.start(HashingContext.HASH_SHA256)
        hashing.update(pcm)
        if pcm.size() != size or hashing.finish().hex_encode() != hashes[i]:
            return false
        sounds[i].stream = Music.decode_pcm(pcm)
        if not sounds[i].stream:
            return false
    return true


func sync_cues(state: Dictionary) -> void:
    # Bank 5, mode 0 uses non-spatial playback. A reopened paused save
    # stages the nominal script offset and never replays an expired cue.
    for row in state.sounds:
        var i := CUES.find(int(row[2]))
        if i < 0 or started[i] or not sounds[i].stream:
            continue
        if row[3] != 5 or row[4] or row[5] or row[6] or row[7]:
            continue
        issued[i] = int(row[0])
        var elapsed := (float(state.turns) - float(row[0])) * 0.1
        staged[i] = elapsed if elapsed >= 0.0 and elapsed < sounds[i].stream.get_length() else -1.0


func _done() -> void:
    if visible:
        visible = false
        completed.emit()


func sync(folder: String, reply: Dictionary, running: bool) -> bool:
    var state: Dictionary = reply.state
    if not reply.has("film"):
        return true
    if not configured:
        var path := folder.path_join("intro.ogv")
        if FileAccess.get_sha256(path) != reply.film:
            return false
        var clip := VideoStreamTheora.new()
        clip.file = path
        player.stream = clip
        if absf(player.get_stream_length() - FRAMES/FPS) > 0.00005:
            return false
        if reply.has("music"):
            var pcm := Music.read_data(folder.path_join("audio/music/54.wav"),MUSIC_BYTES)
            if pcm.size() != MUSIC_BYTES:
                return false
            var hashing := HashingContext.new()
            hashing.start(HashingContext.HASH_SHA256)
            hashing.update(pcm)
            if hashing.finish().hex_encode() != reply.music:
                return false
            score.stream = Music.decode_pcm(pcm)
            if not score.stream:
                return false
        if reply.has("trail_audio") and not read_cues(folder, reply.trail_audio):
            return false
        configured = true
    if reply.has("trail_audio") and state.has("intro_effect"):
        sync_cues(state)
    if state.has("intro_music") and score.stream:
        if not playing_music:
            # Time in the player menu is excluded from both clocks.
            var elapsed := (float(state.turns) - float(state.intro_music[0])) * 0.1
            elapsed += float(state.film_frame) / FPS
            playing_music = true
            if elapsed >= 0.0 and elapsed < score.stream.get_length():
                pending_music = elapsed
    elif playing_music:
        score.stream_paused = false
        score.stop()
        pending_music = -1.0
        playing_music = false
    if state.get("intro",{}).get("pending",false) and not visible:
        visible = true
        layout(get_viewport_rect().size)
        start_frame = int(state.film_frame)
        player.paused = false
        player.play()
        if start_frame:
            player.stream_position = start_frame / FPS
        if not player.is_playing():
            return false
    pause_media(not running or state.ended)
    return true
