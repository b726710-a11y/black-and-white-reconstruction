extends Node
## Consume one ordered BW presentation batch. Track selection and file access
## belong to the caller. A script cannot choose a path or load an extension.
var player: AudioStreamPlayer
var next_command := 0
var commands: Array = []
var start_update := 0
var stop_update := 0
var last_update := 0
var alignment_music := false
var widescreen := false


func fail(reason: String) -> void:
    printerr("MUSIC_ERROR ", reason)
    get_tree().quit(4)


static func read_data(path: String, limit: int) -> PackedByteArray:
    var file := FileAccess.open(path, FileAccess.READ)
    if not file or file.get_length() > limit:
        return PackedByteArray()
    var length := file.get_length()
    var data := file.get_buffer(length)
    return data if data.size() == length else PackedByteArray()


static func wave(path: String) -> AudioStreamWAV:
    # Canonical signed little-endian PCM. Reject metadata, extra chunks,
    # inconsistent block alignment and any request to decode a resource.
    return decode_pcm(read_data(path, 16 * 1024 * 1024))


static func decode_pcm(data: PackedByteArray) -> AudioStreamWAV:
    if data.size() < 46 or data.slice(0, 4) != "RIFF".to_ascii_buffer():
        return null
    if data.decode_u32(4) != data.size() - 8 or data.slice(8, 16) != "WAVEfmt ".to_ascii_buffer():
        return null
    if data.decode_u32(16) != 16 or data.decode_u16(20) != 1 or data.decode_u16(34) != 16:
        return null
    var channels := data.decode_u16(22)
    var rate := data.decode_u32(24)
    if channels not in [1, 2] or rate < 8000 or rate > 96000:
        return null
    if data.decode_u32(28) != rate * channels * 2 or data.decode_u16(32) != channels * 2:
        return null
    if data.slice(36, 40) != "data".to_ascii_buffer() or data.decode_u32(40) != data.size() - 44:
        return null
    if (data.size() - 44) % (channels * 2) != 0:
        return null
    var stream := AudioStreamWAV.new()
    stream.format = AudioStreamWAV.FORMAT_16_BITS
    stream.stereo = channels == 2
    stream.mix_rate = rate
    stream.data = data.slice(44)
    return stream


func bind_batch(report: Variant, track: int) -> bool:
    if not report is Dictionary or report.get("profile") != "bw120" or track not in [53, 54]:
        return false
    var rows: Variant = report.get("presentation_commands")
    if not rows is Array or rows.size() > 4096 or not commands.is_empty():
        return false
    var previous := 0
    var start_at := 0
    var stop_at := 0
    var wide := false
    for row in rows:
        if not row is Array or row.size() != 3:
            return false
        for value in row:
            if typeof(value) not in [TYPE_FLOAT, TYPE_INT] or not (value >= 0 and value <= 4294967295 and value == floor(value)):
                return false
        previous = int(row[0]) if row[0] >= previous else 0
        if previous == 0:
            return false
        match int(row[1]):
            32, 445:
                if row[2] > 1:
                    return false
                if row[1] == 32:
                    wide = row[2] == 1
            44:
                if start_at or row[2] != track or not wide:
                    return false
                start_at = previous
            45:
                if not start_at or stop_at or wide or row[2] != 0 or previous <= start_at:
                    return false
                stop_at = previous
            _:
                return false
    if not start_at or report.get("music_request") != (0 if stop_at else track):
        return false
    commands = rows.duplicate(true)
    start_update = start_at
    stop_update = stop_at
    return true


func advance_to(update: int) -> bool:
    if update < last_update:
        return false
    last_update = update
    while next_command < commands.size() and commands[next_command][0] <= update:
        var row: Array = commands[next_command]
        match int(row[1]):
            445: alignment_music = row[2] == 1
            32: widescreen = row[2] == 1
            44: player.play()
            45: player.stop()
        next_command += 1
    return true


func start(args: PackedStringArray) -> void:
    var verify := args.size() == 5 and args[4] == "--verify"
    if (args.size() != 4 and not verify) or args[2] not in ["53", "54"]:
        fail("expected report, track ID and PCM file")
        return
    var data := read_data(args[1], 1048576)
    if data.is_empty() or data.has(0) or not bind_batch(JSON.parse_string(data.get_string_from_utf8()), int(args[2])):
        fail("invalid command batch or track")
        return
    var stream := wave(args[3])
    if not stream:
        fail("expected canonical PCM16 WAV")
        return
    player = AudioStreamPlayer.new()
    add_child(player)
    player.stream = stream
    var capture := AudioEffectCapture.new()
    if verify:
        if not stop_update or AudioServer.get_driver_name() != "Dummy":
            fail("verification requires a stop event and the Dummy driver")
            return
        var bus := AudioServer.bus_count
        AudioServer.add_bus()
        AudioServer.add_bus_effect(bus, capture)
        player.bus = AudioServer.get_bus_name(bus)
    advance_to(start_update)
    var consumed := next_command
    advance_to(start_update)
    if not player.playing or next_command != consumed or advance_to(start_update - 1):
        fail("start order")
        return
    # An audition plays the chosen file once. Verification samples the mixer
    # before advancing to the next logical command. Neither sets game speed.
    if not verify:
        await player.finished
        if stop_update:
            advance_to(stop_update)
        get_tree().quit(0)
        return
    var deadline := Time.get_ticks_msec() + 2000
    var peak := 0.0
    while Time.get_ticks_msec() < deadline and peak < 0.001:
        await get_tree().process_frame
        if capture.can_get_buffer(512):
            for sample in capture.get_buffer(512):
                peak = maxf(peak, maxf(absf(sample.x), absf(sample.y)))
    if peak < 0.001 or not player.playing:
        fail("no sustained signal")
        return
    advance_to(stop_update)
    if player.playing or next_command != commands.size() or widescreen:
        fail("stop order")
        return
    await get_tree().create_timer(0.1).timeout
    capture.clear_buffer()
    while Time.get_ticks_msec() < deadline and not capture.can_get_buffer(1024):
        await get_tree().process_frame
    if not capture.can_get_buffer(1024):
        fail("no samples after stop")
        return
    for sample in capture.get_buffer(1024):
        if sample.length_squared() > 0.00000001:
            fail("signal after stop")
            return
    print("MUSIC_PASS ", args[2], " ", start_update, " ", stop_update, " ", next_command)
    get_tree().quit(0)
