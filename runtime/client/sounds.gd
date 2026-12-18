extends Node3D
## Bind only caller-selected PCM files. An update can request several voices,
## including repeated instances of the same cue at different positions.
const PCM = preload("res://music.gd")
const CUES := [46, 49, 50, 51, 52, 53, 54, 55, 56]
const MAX_VOICES := 32
var voices: Array[AudioStreamPlayer3D] = []
var updates: Array[int] = []
var cursor := 0
var last_update := 0


func fail(reason: String) -> void:
    printerr("SOUND_ERROR ", reason)
    get_tree().quit(4)


func prepare(report: Variant, paths: Dictionary, bus: StringName) -> bool:
    if not voices.is_empty() or not report is Dictionary or report.get("profile") != "bw120":
        return false
    var rows: Variant = report.get("sound_commands")
    if not rows is Array or rows.is_empty() or rows.size() > MAX_VOICES:
        return false
    var streams := {}
    var bytes := 0
    var previous := 0
    var positions: Array[Vector3] = []
    var data := PackedByteArray()
    data.resize(12)
    for row in rows:
        if not row is Array or row.size() != 8:
            return false
        for word in row:
            if typeof(word) not in [TYPE_FLOAT, TYPE_INT] or not (word >= 0 and word <= 4294967295 and word == floor(word)):
                return false
        var cue := int(row[2])
        if row[0] < 1 or row[0] > 4096 or row[0] < previous or not row[1]:
            return false
        previous = int(row[0])
        if cue not in CUES or not paths.has(cue) or row[3] != 5 or row[7] != 1:
            return false
        for i in 3:
            data.encode_u32(i * 4, int(row[4 + i]))
        var point := Vector3(data.decode_float(0), data.decode_float(4), data.decode_float(8))
        if not point.is_finite() or point.abs()[point.abs().max_axis_index()] > 4096.0:
            return false
        positions.append(point)
        if not streams.has(cue):
            var audio := PCM.wave(paths[cue])
            if not audio:
                return false
            bytes += audio.data.size()
            if bytes > 32 * 1024 * 1024:
                return false
            streams[cue] = audio
    if streams.size() != paths.size():
        return false
    for i in rows.size():
        var voice := AudioStreamPlayer3D.new()
        voice.position = positions[i]
        voice.stream = streams[int(rows[i][2])]
        voice.bus = bus
        add_child(voice)
        voices.append(voice)
        updates.append(int(rows[i][0]))
    return true


func advance_to(update: int) -> bool:
    if update < last_update:
        return false
    last_update = update
    while cursor < updates.size() and updates[cursor] <= update:
        voices[cursor].play()
        cursor += 1
    return true


func start(args: PackedStringArray) -> void:
    var verify := args[-1] == "--verify"
    var end := args.size() - int(verify)
    if end < 4 or end % 2 != 0 or end > 2 + 2 * CUES.size():
        fail("expected a command report and cue/path pairs")
        return
    var paths := {}
    for i in range(2, end, 2):
        var cue := int(args[i])
        if str(cue) != args[i] or cue not in CUES or paths.has(cue):
            fail("invalid or duplicate cue")
            return
        paths[cue] = args[i + 1]
    var capture := AudioEffectCapture.new()
    var bus := 0
    if verify:
        if AudioServer.get_driver_name() != "Dummy":
            fail("verification requires the Dummy driver")
            return
        bus = AudioServer.bus_count
        AudioServer.add_bus()
        AudioServer.add_bus_effect(bus, capture)
    var data := PCM.read_data(args[1], 1048576)
    if data.is_empty() or data.has(0) or not prepare(JSON.parse_string(data.get_string_from_utf8()), paths, AudioServer.get_bus_name(bus)):
        fail("invalid commands, bindings or PCM")
        return
    get_viewport().audio_listener_enable_3d = true
    var listener := Camera3D.new()
    add_child(listener)
    listener.position = voices[0].position + Vector3.BACK
    listener.make_current()
    # Audition one unit behind the first source to keep its direction defined.
    # An interactive client supplies its own listener and simulation updates.
    var first := updates[0]
    while cursor < updates.size():
        var tick := updates[cursor]
        if not verify and cursor:
            await get_tree().create_timer((tick - last_update) * 0.1).timeout
        advance_to(tick)
        var used := cursor
        if not advance_to(tick) or used != cursor or advance_to(tick - 1):
            fail("update order")
            return
    if not verify:
        while voices.any(func(v): return v.playing):
            await get_tree().process_frame
        get_tree().quit(0)
        return
    var deadline := Time.get_ticks_msec() + 2000
    while Time.get_ticks_msec() < deadline:
        await get_tree().process_frame
        if capture.can_get_buffer(512):
            for sample in capture.get_buffer(512):
                if maxf(absf(sample.x), absf(sample.y)) > 0.001:
                    for voice in voices:
                        voice.stop()
                    await get_tree().create_timer(0.1).timeout
                    AudioServer.remove_bus(bus)
                    print("SOUND_PASS ", first, " ", last_update, " ", cursor, " ", paths.size())
                    get_tree().quit(0)
                    return
    fail("no measurable signal")
