extends RefCounted
## Opt-in automated input on an isolated slot directory only. Run again in a
## new process with --resume-test and compare saved_hash with initial_hash.

static func key(client, code: int) -> void:
    for down in [true, false]:
        var event := InputEventKey.new()
        event.keycode = code
        event.pressed = down
        client.get_viewport().push_input(event, true)


static func click(client, point: Vector2) -> void:
    for down in [true, false]:
        var event := InputEventMouseButton.new()
        event.button_index = MOUSE_BUTTON_LEFT
        event.position = point
        event.global_position = point
        event.pressed = down
        client.get_viewport().push_input(event, true)


static func center_pixels(client, node: Node3D) -> int:
    await RenderingServer.frame_post_draw
    var shown_frame: Image = client.get_viewport().get_texture().get_image()
    node.hide()
    await RenderingServer.frame_post_draw
    var hidden_frame: Image = client.get_viewport().get_texture().get_image()
    node.show()
    var mid := shown_frame.get_size()/2
    var pixels := 0
    for y in range(mid.y-60, mid.y+60):
        for x in range(mid.x-60, mid.x+60):
            if shown_frame.get_pixel(x,y) != hidden_frame.get_pixel(x,y):
                pixels += 1
    return pixels


# Only used by the opt-in display check. The hidden procedural head is
# taller than the imported boy. Project every skinned vertex instead.
static func top_margin(client, figure: Node3D, whole: bool) -> float:
    var camera: Camera3D = client.camera
    var size: Vector2 = client.get_viewport().get_visible_rect().size
    var actor: MeshInstance3D = figure.get("imported")
    if not actor or not actor.visible:
        var crown: Vector3 = figure.get("upper").to_global(Vector3(0,1.1,-0.05))
        return camera.unproject_position(crown).y / size.y
    var data := actor.mesh.surface_get_arrays(0)
    var xforms: Array = actor.get("deformed")
    var top := 1.0
    for i in data[Mesh.ARRAY_VERTEX].size():
        var joint: int = data[Mesh.ARRAY_BONES][i*4]
        var point: Vector3 = actor.to_global(xforms[joint]*data[Mesh.ARRAY_VERTEX][i])
        if camera.is_position_behind(point):
            return -1.0
        var uv := camera.unproject_position(point)/size
        if whole and (uv.x < 0 or uv.x > 1 or uv.y > 0.9):
            return -1.0
        top = minf(top,uv.y)
    return top


static func clip_at(client, actor: int, id: int, frame := -1) -> bool:
    if client.clip_checksum.is_empty():
        return true
    var rig: MeshInstance3D = client.locations["resident-%d" % actor].get("imported")
    return (rig != null and rig.visible and rig.get("clip_id") == id
            and (frame == -1 or rig.get("clip_frame") == frame)
            and rig.get("clip_phase") >= 0.0 and rig.get("clip_phase") < 1.0)


static func describe_samples(values: PackedInt64Array) -> Dictionary:
    if values.is_empty():
        return {"count":0}
    var ordered := values.duplicate()
    ordered.sort()
    return {"count":ordered.size(), "median_us":ordered[(ordered.size()-1)/2],
            "p95_us":ordered[ceili(ordered.size()*0.95)-1], "max_us":ordered[-1]}


static func check_overlap(client, report: Dictionary) -> bool:
    if (client.snapshot.turns != 308 or client.snapshot.ended or client.speech_started != 4
            or client.snapshot.speech[-1] != [308.0,18.0,4413.0,7.0,59.0]
            or client.snapshot.resident_animations[-1] != [308.0,18.0,53.0,207.0,1.0]
            or client.voice_position() == 0 or client.voice_position(1) == 0):
        return false
    # Capture the second player separately so the first cannot mask silence.
    var bus := AudioServer.bus_count
    var captured := AudioEffectCapture.new()
    AudioServer.add_bus()
    AudioServer.add_bus_effect(bus,captured)
    client.speakers[1].bus = AudioServer.get_bus_name(bus)
    var signal_seen := false
    var limit := Time.get_ticks_msec()+850
    while not signal_seen and Time.get_ticks_msec() < limit:
        await client.get_tree().process_frame
        while captured.can_get_buffer(512):
            for sample in captured.get_buffer(512):
                if maxf(absf(sample.x),absf(sample.y)) > 0.001:
                    signal_seen = true
    if is_instance_valid(client.speakers[1]):
        client.speakers[1].bus = client.speech_bus
    AudioServer.remove_bus(bus)
    key(client, KEY_PERIOD)
    if (not signal_seen or client.snapshot.extra_cursor <= 1 or client.snapshot.voice_cursor <= 1
            or client.snapshot.turns != 309 or client.snapshot.ended):
        return false
    # Use the same rehydration as F9 without overwriting the initial test slot.
    client.sync_voice(false)
    if not client.speakers[0].stream_paused or not client.speakers[1].stream_paused:
        return false
    client.apply_state(client.send("state"),true)
    if (client.voice_position() != client.snapshot.voice_cursor
            or client.voice_position(1) != client.snapshot.extra_cursor or not client.active_audio.is_empty()):
        return false
    client.sync_voice(true)
    if (client.speech_started != 4 or client.active_audio.size() != 2 or client.speakers[0] == client.speakers[1]
            or client.speakers[0].stream.data.size() == client.speakers[1].stream.data.size()):
        return false
    limit = Time.get_ticks_msec()+2600
    while (client.voice_position() or client.voice_position(1)) and Time.get_ticks_msec() < limit:
        await client.get_tree().process_frame
    if client.voice_position() or client.voice_position(1):
        return false
    for i in 17:
        key(client, KEY_PERIOD)
        if i == 2 and (not clip_at(client,53,207,3) or not clip_at(client,54,210,7)):
            return false
        if i == 7 and client.locations["resident-53"].get("gesture_weight") < 0.8:
            return false
    if (client.snapshot.turns != 326 or client.snapshot.resident_played.size() != 54
            or client.snapshot.resident_played[-2][4] != 0
            or client.snapshot.resident_played[-1] != [326.0,18.0,53.0,207.0,1.0]
            or client.snapshot.voice_cursor or client.snapshot.extra_cursor
            or client.locations["resident-53"].get("gesture_weight") != 0.0):
        return false
    report["speech"]["extra"] = {"turns":308,"sample":59,"mixed":true,"resumed":true}
    var left: Node3D = client.locations["resident-53"]
    var right: Node3D = client.locations["resident-54"]
    var first: Vector3 = left.position
    var second: Vector3 = right.position
    if (client.snapshot.ended or not left.get("walking") or right.get("walking") or not clip_at(client,53,384,1)
            or client.snapshot.resident_routes[0] != [326.0,53.0,384.0,0.0,0.0,1.0]):
        return false
    var tracked: bool = not client.resident_models.is_empty()
    var foot := Transform3D.IDENTITY
    if tracked:
        foot = left.get("imported").deformed[20]
    key(client, KEY_V)
    if client.follow != "resident-53":
        return false
    for i in 14:
        key(client,KEY_PERIOD)
    if (client.snapshot.turns != 340 or left.position.distance_to(first) < 5
            or right.position != second or right.get("walking") or client.pivot != left.position+Vector3.UP):
        return false
    if not clip_at(client,53,384,6) or not clip_at(client,54,210,5):
        return false
    if tracked and foot.is_equal_approx(left.get("imported").deformed[20]):
        return false
    key(client,KEY_PERIOD)
    if (client.snapshot.resident_routes[1] != [341.0,54.0,383.0,0.0,0.0,1.0]
            or not right.get("walking") or right.get("gesture_weight") > 0 or not clip_at(client,54,383,1)):
        return false
    for i in 10:
        key(client,KEY_PERIOD)
    if (client.snapshot.turns != 351 or right.position.distance_to(second) < 4.9
            or not client.snapshot.has("whales") or client.snapshot.whales.size() != 2):
        return false
    key(client,KEY_M)
    if client.highlight_key != "whale-21" or client.menu.is_item_disabled(8):
        return false
    var start: Vector3 = client.locations["whale-21"].position
    for i in 21:
        key(client,KEY_PERIOD)
    var moving: Node3D = client.locations["whale-21"]
    var child: Node3D = client.locations["resident-55"]
    if (client.snapshot.turns != 372 or client.snapshot.ended or client.snapshot.shore_camera != [372.0,1.0]
            or child.get("walking") or child.get("facing") != 79 or child.position.y != 0
            or client.snapshot.resident_animations[-1] != [372.0,18.0,55.0,390.0,4294967295.0]
            or (client.resident_models.get(52,{}).get("clips",{}).has(390) and not clip_at(client,55,390,0))
            or client.snapshot.tick != 373 or client.snapshot.whales[0].elapsed != 22 or client.pivot != moving.position+Vector3.UP
            or start.distance_to(moving.position) < 1.0 or moving.rotation.y == 0):
        return false
    var saved: String = client.state_hash
    var ids := []
    var counts := []
    for n in [21,20]:
        var target: Node3D = client.locations["whale-%d" % n]
        if client.highlight_key != "whale-%d" % n:
            return false
        if DisplayServer.get_name() != "headless":
            var changed := await center_pixels(client,target)
            if changed < 40:
                return false
            counts.append(changed)
        ids.append(target.get_meta("track"))
        if n == 21:
            key(client, KEY_M)
    client.menu_command(8)
    if client.highlight_key != "whale-21" or client.state_hash != saved:
        return false
    report["marine_pixels"] = counts
    report["resident"]["tracks"] = ids
    report["resident"]["departures"] = client.snapshot.resident_routes
    if client.resident_models.get(52,{}).get("clips",{}).has(390):
        key(client,KEY_V)
        key(client,KEY_V)
        key(client,KEY_V)
        if client.follow != "resident-55" or client.state_hash != saved:
            return false
        if DisplayServer.get_name() != "headless":
            report["swim_pixels"] = await center_pixels(client,child)
            if report.swim_pixels < 30:
                return false
    key(client,KEY_C)
    var pose: Array = client.snapshot.camera_pose
    for i in 29:
        key(client,KEY_PERIOD)
        if (client.snapshot.camera_pose == pose or not client.watching_flight
                or client.camera.position.distance_to(client.shot_point(0)) > 0.001
                or absf(client.camera.position.y-1.0) > 0.001):
            return false
        pose = client.snapshot.camera_pose
        if i == 9 and (client.snapshot.shore_camera != [372.0,2.0]
                or client.snapshot.camera_durations_ms != [3000.0,5000.0]):
            return false
    if (client.snapshot.turns != 401 or client.snapshot.shore_camera != [372.0,3.0]
            or client.snapshot.whales[1].elapsed != (50 if client.snapshot.ended else 51) or child.get("walking")):
        return false
    report["resident"]["shore"] = [372,382,401]
    key(client,KEY_M)
    if client.follow != "" or client.watching_flight:
        return false
    if FileAccess.file_exists(client.folder.path_join("audio/speech/7-63.wav")):
        return await check_landing(client,report)
    return (client.snapshot.pc == 45781 and client.snapshot.operand == 340
            and client.snapshot.stop == "speech_binding_required")


static func wait_dialogue(client, listen := false) -> bool:
    var capture: AudioEffectCapture = AudioServer.get_bus_effect(AudioServer.get_bus_index(client.speech_bus),0)
    if listen:
        capture.clear_buffer()
    var heard := not listen
    var until := Time.get_ticks_msec()+6250
    while (client.voice_position() or client.voice_position(1)) and Time.get_ticks_msec() < until:
        await client.get_tree().process_frame
        while capture.can_get_buffer(512):
            for frame in capture.get_buffer(512):
                if maxf(absf(frame.x),absf(frame.y)) > 0.001:
                    heard = true
    return heard and not client.voice_position() and not client.voice_position(1)


static func shore_view(client,report: Dictionary) -> bool:
    var eye: Vector3 = client.camera.position
    var floor_hit: Dictionary = client.hit_map.intersect_ray(eye+Vector3.UP*256,Vector3.DOWN)
    if not client.watching_flight or floor_hit.is_empty() or eye.y < floor_hit.position.y+0.98:
        return false
    if DisplayServer.get_name() == "headless":
        return true
    var counts := []
    await RenderingServer.frame_post_draw
    var shown: Image = client.get_viewport().get_texture().get_image()
    for role in [53,54]:
        var actor: Node3D = client.locations["resident-%d" % role]
        actor.hide()
        await RenderingServer.frame_post_draw
        var hidden: Image = client.get_viewport().get_texture().get_image()
        actor.show()
        var changed := 0
        for y in range(70,shown.get_height()-80,3):
            for x in range(0,shown.get_width(),3):
                if shown.get_pixel(x,y) != hidden.get_pixel(x,y):
                    changed += 1
        if changed < 80:
            return false
        counts.append(changed)
    report["shore_pixels"] = counts
    return true


static func check_movie(client,report: Dictionary) -> bool:
    if (client.snapshot.turns != 580 or client.snapshot.pc != 46057 or client.snapshot.ended
            or not client.snapshot.intro.pending or client.snapshot.film_frame != 0
            or client.snapshot.intro_music != [8.0,54.0] or not client.movie.is_visible_in_tree()
            or not client.step_button.disabled or client.running):
        return false
    key(client,KEY_PERIOD)
    key(client,KEY_SPACE)
    await client.get_tree().create_timer(0.45).timeout
    if client.snapshot.turns != 580 or client.movie.position_frame()<2:
        return false
    key(client,KEY_SPACE)
    var frozen: int = client.movie.position_frame()
    await client.get_tree().create_timer(0.13).timeout
    if client.running or client.movie.position_frame() != frozen or client.snapshot.turns != 580:
        return false
    if client.movie.score.stream and not client.movie.score.stream_paused:
        return false
    # Seek the disposable verification player only. Require Godot to
    # finish the clip and release the suspended dispatch via its signal.
    client.movie.player.stream_position = 1592.0/24.0
    key(client,KEY_SPACE)
    var deadline := Time.get_ticks_msec()+2500
    while client.movie.visible and Time.get_ticks_msec()<deadline:
        await client.get_tree().process_frame
    if client.snapshot.has("intro_effect"):
        if client.running:
            key(client,KEY_SPACE)
        if (client.movie.visible or client.snapshot.turns != 580 or client.snapshot.film_frame != 1601
                or client.snapshot.intro.pending or client.snapshot.has("whales")
                or client.locations.has("whale-21") or client.locations.has("whale-20")
                or client.fade_layer.visible or not client.trail.visible):
            return false
        report["resident"]["movie"] = [580,1601,46150]
        for i in 22:
            key(client,KEY_PERIOD)
        if (client.snapshot.turns != 602 or client.snapshot.intro_effect.driver != 1
                or not client.watching_flight or client.trail.parts.size() != 20):
            return false
        var saved_pose: String = client.state_hash
        if report.rendered:
            await RenderingServer.frame_post_draw
            var shown: Image = client.get_viewport().get_texture().get_image()
            client.trail.hide()
            await RenderingServer.frame_post_draw
            var hidden: Image = client.get_viewport().get_texture().get_image()
            client.trail.show()
            var pixels := 0
            for y in range(80,shown.get_height()-80,4):
                for x in range(0,shown.get_width(),4):
                    if shown.get_pixel(x,y) != hidden.get_pixel(x,y):
                        pixels += 1
            if pixels < 60:
                return false
            report["trail_pixels"] = pixels
        if saved_pose != client.state_hash:
            return false
        for i in 23:
            key(client,KEY_PERIOD)
        if client.snapshot.turns != 625 or client.snapshot.intro_effect.driver != 0:
            return false
        report["resident"]["trail"] = [580,602,625]
        if (client.snapshot.intro_interface.mode != 1 or client.snapshot.intro_interface.camera_mask != 72
                or client.snapshot.intro_interface.max_hand_distance != 75):
            return false
        for i in 15:
            key(client,KEY_PERIOD)
        if client.snapshot.turns != 640:
            return false
        if not client.movie.sounds[0].stream:
            return client.snapshot.pc == 46213 and client.snapshot.operand == 43
        if (client.movie.issued != [640,0] or client.movie.started[0] or client.movie.staged[0] != 0):
            return false
        client.sync_voice(true)
        await client.get_tree().create_timer(0.08).timeout
        if (not client.movie.sounds[0].playing or client.movie.sounds[0].get_playback_position() <= 0):
            return false
        client.sync_voice(false)
        if not client.movie.sounds[0].stream_paused:
            return false
        for i in 29:
            key(client,KEY_PERIOD)
        var cue_turn := 0 if client.intro_hand.digest.is_empty() else 669
        if (client.snapshot.turns != 669
                or client.snapshot.intro_effect.elapsed_ms != 8900 or client.movie.issued != [640,cue_turn]):
            return false
        report["resident"]["interface"] = [625,72,75]
        report["resident"]["trail_sound"] = [640,101,669]
        if client.intro_hand.digest.is_empty():
            return client.snapshot.stop == "intro_hand_model_required" and not client.intro_hand.visible
        if not client.intro_hand.visible or client.intro_hand.clip_id != 2 or client.intro_hand.clip_ms != 0:
            return false
        for i in 14:
            key(client,KEY_PERIOD)
        if not client.trail.visible or client.intro_hand.clip_ms != 0:
            return false
        key(client,KEY_PERIOD)
        if client.trail.visible or client.intro_hand.clip_ms != 33:
            return false
        for i in 8:
            key(client,KEY_PERIOD)
        if client.intro_hand.clip_ms != 765:
            return false
        if report.rendered:
            await RenderingServer.frame_post_draw
            var pickup: Image = client.get_viewport().get_texture().get_image()
            client.intro_hand.hide()
            await RenderingServer.frame_post_draw
            var empty: Image = client.get_viewport().get_texture().get_image()
            client.intro_hand.show()
            var changed := 0
            for y in range(80,pickup.get_height()-80,2):
                for x in range(0,pickup.get_width(),2):
                    if pickup.get_pixel(x,y) != empty.get_pixel(x,y):
                        changed += 1
            if changed < 30:
                return false
            report["hand_pixels"] = changed
        for i in 8:
            key(client,KEY_PERIOD)
        report["resident"]["hand"] = [669,684,692,700]
        if (client.snapshot.turns != 700 or not client.intro_hand.visible or client.intro_hand.clip_id != 1
                or client.intro_hand.clip_ms != 0 or client.snapshot.shore_camera[1] != 16):
            return false
        return await check_return(client,report)
    if (client.movie.visible or client.snapshot.turns != 580 or client.snapshot.film_frame != 1601
            or client.snapshot.intro.pending or client.snapshot.stop != "unverified_special"
            or client.snapshot.pc != 46150 or client.snapshot.operand != 326
            or client.snapshot.has("whales") or client.fade_layer.visible
            or client.locations.has("whale-21") or client.locations.has("whale-20")):
        return false
    report["resident"]["movie"] = [580,1601,46150]
    return true


static func check_landing(client, report: Dictionary) -> bool:
    if (client.snapshot.ended or client.speech_started != 5 or client.voice_position(1)
            or client.snapshot.speech[-1] != [401.0,18.0,4417.0,7.0,63.0]):
        return false
    var capture: AudioEffectCapture = AudioServer.get_bus_effect(AudioServer.get_bus_index(client.speech_bus),0)
    capture.clear_buffer()
    var heard := false
    var until := Time.get_ticks_msec()+1500
    while not heard and Time.get_ticks_msec() < until:
        await client.get_tree().process_frame
        while capture.can_get_buffer(512):
            for frame in capture.get_buffer(512):
                if maxf(absf(frame.x),absf(frame.y)) > 0.001:
                    heard = true
    key(client,KEY_PERIOD)
    if not heard or client.snapshot.voice_cursor <= 1 or client.snapshot.extra_cursor:
        return false
    var saved_cursor: int = client.snapshot.voice_cursor
    client.sync_voice(false)
    client.apply_state(client.send("state"),true)
    if client.voice_position() != saved_cursor or client.voice_position(1) or not client.active_audio.is_empty():
        return false
    client.sync_voice(true)
    if (client.speech_started != 5 or client.active_audio.size() != 1
            or client.speakers[0].stream.data.size() != 86962*2):
        return false
    until = Time.get_ticks_msec()+4800
    while client.voice_position() and Time.get_ticks_msec() < until:
        await client.get_tree().process_frame
    if client.voice_position():
        return false
    report["speech"]["fifth"] = {"turns":401,"sample":63,"mixed":true,"resumed":true}
    key(client,KEY_C)
    for i in 24:
        key(client,KEY_PERIOD)
    if (client.snapshot.turns != 426 or client.snapshot.camera_durations_ms != [1800.0,1800.0]
            or client.snapshot.resident_routes[0] != [426.0,53.0,384.0,0.0,0.0,1.0]
            or client.snapshot.resident_routes[1] != [426.0,54.0,383.0,0.0,0.0,1.0]):
        return false
    var prev: Vector3 = client.camera.position
    for i in 18:
        key(client,KEY_PERIOD)
        if not client.watching_flight or client.camera.position.distance_to(client.shot_point(0)) > 0.001:
            return false
        if i == 0 and (not client.previous_pose.is_empty() or prev.distance_to(client.camera.position) < 30):
            return false
        if i > 0 and client.camera.position.y > prev.y+0.001:
            return false
        prev = client.camera.position
    if client.snapshot.turns != 444 or absf(client.camera.position.y-5.29) > 0.001:
        return false
    report["resident"]["landing"] = [426,444]
    var panicking: bool = client.resident_models.get(53,{}).get("clips",{}).has(334)
    if (client.snapshot.ended or client.snapshot.shore_camera[1] != 6
            or client.snapshot.resident_animations[-1] != [444.0,18.0,54.0,334.0,4.0]):
        return false
    if panicking and not clip_at(client,54,334,0):
        return false
    for i in 30:
        key(client,KEY_PERIOD)
        if i == 1 and client.snapshot.resident_animations[-1] != [446.0,18.0,53.0,335.0,4.0]:
            return false
    if panicking and (not clip_at(client,54,334,27) or not clip_at(client,53,335,25)):
        return false
    if panicking:
        report["resident"]["shore_gestures"] = [334,335]
    if client.snapshot.turns != 474 or client.snapshot.speech_checks[-1] != [474.0,18.0,4417.0,0.0]:
        return false
    if not FileAccess.file_exists(client.folder.path_join("audio/speech/7-61.wav")):
        return (client.snapshot.stop == "speech_binding_required" and client.snapshot.pc == 45970
                and client.snapshot.shore_camera[1] == 7)
    if (client.snapshot.ended or client.speech_started != 6 or not client.voice_position()
            or client.snapshot.speech[-1] != [474.0,18.0,4415.0,7.0,61.0]
            or client.snapshot.camera_durations_ms != [8000.0,8000.0]):
        return false
    capture.clear_buffer()
    heard = false
    until = Time.get_ticks_msec()+1500
    while not heard and Time.get_ticks_msec() < until:
        await client.get_tree().process_frame
        while capture.can_get_buffer(512):
            for frame in capture.get_buffer(512):
                if maxf(absf(frame.x),absf(frame.y)) > 0.001:
                    heard = true
    if not heard:
        return false
    report["speech"]["sixth"] = {"turns":474,"sample":61,"mixed":true}
    var extra := FileAccess.file_exists(client.folder.path_join("audio/speech/7-62.wav"))
    if not extra and not await wait_dialogue(client):
        return false
    for i in 15:
        key(client,KEY_PERIOD)
        if panicking and ((i == 0 and not clip_at(client,54,334,0)) or (i == 2 and not clip_at(client,53,335,0))):
            return false
    if client.snapshot.turns != 489:
        return false
    if not extra:
        return (client.snapshot.stop == "speech_variant" and client.snapshot.pc == 45996)
    if (client.speech_started != 7 or not client.voice_position() or not client.voice_position(1)
            or client.snapshot.speech[-1] != [489.0,18.0,4416.0,7.0,62.0]):
        return false
    if (client.speakers[0].stream.data.size() != 100479*2 or client.speakers[1].stream.data.size() != 71423*2
            or not is_equal_approx(client.speakers[0].volume_linear,0.5)
            or not is_equal_approx(client.speakers[1].volume_linear,0.5)):
        return false
    var isolated := AudioServer.bus_count
    var channel := AudioEffectCapture.new()
    AudioServer.add_bus()
    AudioServer.add_bus_effect(isolated,channel)
    client.speakers[1].bus = AudioServer.get_bus_name(isolated)
    heard = false
    until = Time.get_ticks_msec()+950
    while not heard and Time.get_ticks_msec() < until:
        await client.get_tree().process_frame
        while channel.can_get_buffer(512):
            for frame in channel.get_buffer(512):
                if maxf(absf(frame.x),absf(frame.y)) > 0.001:
                    heard = true
    if is_instance_valid(client.speakers[1]):
        client.speakers[1].bus = client.speech_bus
    AudioServer.remove_bus(isolated)
    if not heard:
        return false
    key(client,KEY_PERIOD)
    var cursors := [int(client.snapshot.voice_cursor),int(client.snapshot.extra_cursor)]
    if cursors.min() <= 1:
        return false
    client.sync_voice(false)
    client.apply_state(client.send("state"),true)
    if not client.active_audio.is_empty() or [client.voice_position(),client.voice_position(1)] != cursors:
        return false
    client.sync_voice(true)
    if (client.active_audio.size() != 2 or client.speech_started != 7
            or client.speakers[0].stream.data.size() != 100479*2 or client.speakers[1].stream.data.size() != 71423*2
            or not is_equal_approx(client.speakers[0].volume_linear,0.5)
            or not is_equal_approx(client.speakers[1].volume_linear,0.5)):
        return false
    if not await wait_dialogue(client,true):
        return false
    report["speech"]["seventh"] = {"turns":489,"sample":62,"mixed":true,"resumed":true}
    key(client,KEY_C)
    for i in 39:
        key(client,KEY_PERIOD)
        if i == 1 and not await shore_view(client,report):
            return false
    if client.snapshot.turns != 529 or client.snapshot.speech_checks[-1] != [529.0,18.0,4415.0,0.0]:
        return false
    if not FileAccess.file_exists(client.folder.path_join("audio/speech/7-64.wav")):
        return client.snapshot.stop == "speech_binding_required" and client.snapshot.pc == 46026
    if (client.snapshot.ended or client.speech_started != 8 or not client.voice_position()
            or client.snapshot.speech[-1] != [529.0,18.0,4418.0,7.0,64.0]
            or client.snapshot.camera_durations_ms != [15000.0,12000.0]
            or client.speakers[0].stream.data.size() != 78898*2):
        return false
    if not await wait_dialogue(client,true):
        return false
    report["speech"]["eighth"] = {"turns":529,"sample":64,"mixed":true}
    for i in 10:
        key(client,KEY_PERIOD)
    if client.snapshot.turns != 539 or not client.snapshot.speech_checks.has([539.0,18.0,4418.0,0.0]):
        return false
    if not FileAccess.file_exists(client.folder.path_join("audio/speech/7-65.wav")):
        return client.snapshot.stop == "speech_binding_required" and client.snapshot.pc == 46041
    if (client.snapshot.ended or client.speech_started != 9 or not client.voice_position()
            or client.snapshot.speech[-1] != [539.0,18.0,4419.0,7.0,65.0]
            or client.speakers[0].stream.data.size() != 73458*2):
        return false
    if not await wait_dialogue(client,true):
        return false
    report["speech"]["ninth"] = {"turns":539,"sample":65,"mixed":true}
    for i in 41:
        if (not client.fade_layer.is_visible_in_tree()
                or not is_equal_approx(client.fade_layer.color.a,minf(1.0,(i+1)/40.0))):
            return false
        key(client,KEY_PERIOD)
    if client.snapshot.has("intro"):
        report["resident"]["fade"] = [539,580]
        return await check_movie(client,report)
    if (client.snapshot.turns != 580 or client.snapshot.pc != 46056 or client.snapshot.operand != 203
            or client.snapshot.stop != "unbound_sys" or client.fade_layer.color.a != 1.0):
        return false
    key(client,KEY_C)
    if client.fade_layer.is_visible_in_tree() or client.watching_flight:
        return false
    report["resident"]["fade"] = [539,580]
    return true


static func check_return(client,report: Dictionary) -> bool:
    # Wait for the real PCM mixer at each manual pause. A later timed
    # run may reach the same script request at a different turn.
    for row in [["tenth",700,4420,66,93234],["eleventh",738,4421,67,78066],["twelfth",768,4422,68,110130]]:
        for step in range(int(client.snapshot.turns),row[1]):
            key(client,KEY_PERIOD)
            if client.snapshot.turns != step+1:
                return false
            if client.snapshot.turns == 718:
                if client.intro_hand.clip_ms != 2379 or client.snapshot.shore_camera[1] != 18:
                    return false
            if client.snapshot.turns == 724 and client.intro_hand.clip_ms != 2979:
                return false
            if client.snapshot.turns == 725 and client.intro_hand.visible:
                return false
        if (client.snapshot.turns != row[1] or client.snapshot.ended or not client.voice_position()
                or client.snapshot.speech[-1] != [float(row[1]),18.0,float(row[2]),7.0,float(row[3])]
                or client.speakers[0].stream.data.size() != row[4]*2):
            return false
        if not await wait_dialogue(client,true):
            return false
        report["speech"][row[0]] = {"turns":row[1],"sample":row[3],"mixed":true}
    for i in 36:
        key(client,KEY_PERIOD)
    if (client.snapshot.turns != 804 or client.speech_started != 12 or client.intro_hand.visible
            or client.snapshot.day_transition[0] != 700 or not client.watching_flight):
        return false
    var welcome: Dictionary = client.snapshot.get("welcome",{})
    # This journey consumes a pick on turn nine, including after a restart.
    # The unpicked control in bw_flock_probe.py runs nine fewer instructions.
    if (client.snapshot.stop != "random_state_required" or client.snapshot.pc != 46556
            or client.snapshot.clears != 1 or client.snapshot.last_pick != report["picked"]
            or client.snapshot.instructions != 108313 or welcome.get("tick") != 804
            or welcome.get("town") != 0 or welcome.get("members") != 0
            or welcome.get("selected") != welcome.get("group",0)+1
            or welcome.get("radii") != [5.0,10.0,0.0]):
        printerr("Welcome group after pick: ",client.snapshot.instructions," ",welcome)
        return false
    report["welcome"] = welcome
    if report["resident"].get("clips",0) == 31:
        for pair in [[53,398],[54,397],[55,418]]:
            if client.locations["resident-%d" % pair[0]].gesture_id != pair[1]:
                return false
    report["resident"]["return"] = [700,718,725,738,768,804]
    return true


static func verify(client, resume: bool) -> void:
    var graphical := DisplayServer.get_name() != "headless"
    var initial: String = client.state_hash
    var index: int = client.active
    var first := 8 if index == 0 else 7
    var after := first + int(index == 0)
    if resume:
        if client.snapshot.turns != after or client.dirty or client.effects_shown or client.audio_started:
            client.stop("reload did not restore the expected silent state")
            return
    else:
        if client.snapshot.turns or client.dirty:
            client.stop("expected a fresh session")
            return
        key(client, KEY_SPACE)
        var deadline := Time.get_ticks_msec()+5000
        while client.running and Time.get_ticks_msec() < deadline:
            await client.get_tree().process_frame
        if client.snapshot.turns != first or client.running:
            client.stop("no automatic pause at the first CHL objects")
            return
    var sample_hash: String = client.state_hash
    await client.get_tree().process_frame
    if client.state_hash != sample_hash or client.targets.is_empty() or client.expected_mesh != client.last_report.digest:
        client.stop("unstable pause or absent world geometry")
        return
    var key_name: String = client.targets[0]
    var target: Node3D = client.locations[key_name]
    var location: Vector3 = target.position
    if not client.help.text.contains("X %d   Z %d" % [floori(location.x / 10.0)*10, floori(location.z / 10.0)*10]):
        client.stop("editor coordinates and current selection differ")
        return
    var aim: Vector2 = client.camera.unproject_position(location + Vector3.UP*2)
    var samples := 0
    var frame_size := Vector2i.ZERO
    if graphical:
        await RenderingServer.frame_post_draw
        var image: Image = client.get_viewport().get_texture().get_image()
        frame_size = image.get_size()
        var background := image.get_pixel(4, image.get_height()/2)
        for x in range(0, image.get_width(), 12):
            for y in range(80, image.get_height()-80, 12):
                if image.get_pixel(x,y) != background:
                    samples += 1
        if samples < 25 or not Rect2(Vector2.ZERO, frame_size).has_point(aim):
            client.stop("world did not render inside the viewport")
            return
        # Compare actual pixels against the same view without the target.
        target.hide()
        await RenderingServer.frame_post_draw
        var absent: Image = client.get_viewport().get_texture().get_image()
        target.show()
        var different := 0
        for y in range(maxi(0, int(aim.y)-60), mini(image.get_height(), int(aim.y)+60)):
            for x in range(maxi(0, int(aim.x)-60), mini(image.get_width(), int(aim.x)+60)):
                if image.get_pixel(x,y) != absent.get_pixel(x,y):
                    different += 1
        if different < 6:
            client.stop("missing rendered CHL object")
            return
        samples = different
    if not resume:
        click(client, aim)
        if client.highlight_key != key_name:
            client.stop("different 3D selection")
            return
        if index == 0:
            var id: int = target.get_meta("pick")
            if client.snapshot.clears != 1 or client.snapshot.last_pick != id or client.effects_shown != 1 or client.snapshot.effects[-1][2] != id or client.snapshot.sounds.size() != 1:
                client.stop("expected one consumed selection, one attached effect and one sound")
                return
        else:
            if client.snapshot.objects.size() != 3 or client.snapshot.objects.any(func(obj): return obj.type != 48 or obj.subtype != 2):
                client.stop("missing CI flowers")
                return
            key(client, KEY_TAB)
            if client.highlight_key == key_name or client.snapshot.turns != first:
                client.stop("CI focus changed world time or did not move")
                return
        key(client, KEY_F5)
        if client.dirty or client.snapshot.turns != after:
            client.stop("could not save the selected scene")
            return
    var saved: String = client.state_hash
    var shown: int = client.effects_shown
    var heard: int = client.audio_started
    var active_world: String = client.snapshot.inputs
    var picked: int = client.snapshot.last_pick
    var timings := [client.open_usec, client.first_time]
    if not resume:
        # Switch through the same controls the player uses, without writing
        # the other edition. Re-opening the original must not replay effects.
        key(client, KEY_2 if index == 0 else KEY_1)
        if client.active == index or client.snapshot.inputs == active_world:
            client.stop("profile switch failed")
            return
        if client.goal_label.visible:
            client.stop("objective leaked into another edition")
            return
        key(client, KEY_1 if index == 0 else KEY_2)
        if client.active != index or client.state_hash != saved or client.effects_shown != shown or client.audio_started != heard:
            client.stop("return to saved profile diverged")
            return
    key(client, KEY_PERIOD)
    if client.snapshot.turns != after + 1 or not client.dirty:
        client.stop("first update after reopening failed")
        return
    var report := {"profile":client.snapshot.profile, "rendered":graphical, "size":[frame_size.x,frame_size.y],
                   "changed_pixels":samples, "load_us":timings[0], "first_us":timings[1],
                   "resumed":resume, "inputs":active_world, "initial_hash":initial, "saved_hash":saved,
                   "next_hash":client.state_hash, "point":[location.x,location.y,location.z],
                   "effects":shown,"pcm_started":heard,"picked":picked,
                   "next_turn":client.snapshot.turns, "stop":client.snapshot.stop}
    if index == 0 and client.snapshot.has("camera_pose"):
        if client.fade_layer.visible:
            client.stop("the scripted fade blocked the free camera")
            return
        key(client,KEY_C)
        var opacity: float = client.fade_layer.color.a
        if (not client.fade_layer.visible or not client.cinema.visible or opacity <= 0.9 or opacity >= 1.0
                or client.fade_layer.size != client.get_viewport().get_visible_rect().size
                or client.state_hash != report.next_hash):
            client.stop("camera transition changed the simulation or missed its clock")
            return
        key(client,KEY_C)
        if client.fade_layer.visible or client.cinema.visible or client.state_hash != report.next_hash:
            client.stop("free camera still obscured")
            return
        report["opening_opacity"] = opacity
    if client.goal_label.visible != client.snapshot.has("goal"):
        client.stop("objective display and world disagree")
        return
    if client.snapshot.has("beacon"):
        if index != 0 or client.menu.is_item_disabled(7) or client.snapshot.beacon.lit:
            client.stop("author marker appeared in the wrong state")
            return
        key(client, KEY_B)
        if client.highlight_key != "beacon" or client.state_hash != report.next_hash:
            client.stop("beacon shortcut changed the world or missed its target")
            return
        var authored: Node3D = client.locations["beacon"]
        var halo: Node3D = authored.get_meta("halo")
        var xyz: Array = client.snapshot.beacon.position
        if halo.visible or authored.position != Vector3(xyz[0],xyz[1],xyz[2]):
            client.stop("beacon at wrong location")
            return
        var before: int = client.snapshot.clears
        click(client, client.camera.unproject_position(authored.position + Vector3.UP*2))
        if (not client.snapshot.beacon.lit or not halo.visible or client.snapshot.clears != before
                or client.snapshot.last_pick != client.snapshot.beacon.id):
            client.stop("beacon input missing or consumed by the base script")
            return
        if client.snapshot.has("goal") and client.snapshot.goal.target > 1:
            if client.snapshot.goal.picks != [float(picked),client.snapshot.beacon.id] or not authored.has_meta("collected"):
                client.stop("authored object did not count toward the objective")
                return
        if graphical:
            report["beacon_pixels"] = await center_pixels(client,halo)
            if report.beacon_pixels < 10:
                client.stop("lit beacon was not visible")
                return
        report["beacon"] = client.snapshot.beacon
        client.reload_game("load",true)
        if client.state_hash != saved or client.snapshot.beacon.lit:
            client.stop("reload did not restore unlit beacon")
            return
        client.menu.id_pressed.emit(7)
        if client.highlight_key != "beacon" or client.state_hash != saved:
            client.stop("beacon menu changed the world or missed its target")
            return
        client.cycle_back_to(key_name)
        key(client, KEY_PERIOD)
        if client.state_hash != report.next_hash:
            client.stop("beacon replay diverged")
            return
    if client.snapshot.has("goal"):
        var goal: Dictionary = client.snapshot.goal
        var marker: Node3D = client.locations[key_name]
        if (index != 0 or goal.picks != [float(picked)] or not marker.has_meta("collected")
                or not client.goal_label.text.contains("1 / %d" % goal.target)):
            client.stop("missing restored first objective mark")
            return
        var marked_pixels := 0
        if graphical:
            marked_pixels = await center_pixels(client, marker.get_meta("collected"))
            if marked_pixels < 10:
                client.stop("restored objective ring was invisible")
                return
        click(client, client.camera.unproject_position(marker.position + Vector3.UP*2))
        if client.snapshot.turns != after + 2 or client.snapshot.goal.picks != goal.picks:
            client.stop("duplicate selection changed the goal")
            return
        for n in range(1, int(goal.target)):
            key(client, KEY_TAB)
            var next: Node3D = client.locations[client.highlight_key]
            click(client, client.camera.unproject_position(next.position + Vector3.UP*2))
            if (client.snapshot.goal.picks.size() != n+1 or not next.has_meta("collected")
                    or client.snapshot.goal.picks[-1] != next.get_meta("pick")):
                client.stop("the next selection did not register")
                return
        if not client.snapshot.goal.complete or not client.goal_label.text.contains("îndeplinit"):
            client.stop("objective did not complete")
            return
        report["goal"] = client.snapshot.goal
        report["goal_pixels"] = marked_pixels
        client.reload_game("load", true)
        if client.state_hash != saved or client.snapshot.goal.picks != goal.picks:
            client.stop("reload did not restore the objective")
            return
        key(client, KEY_PERIOD)
        if client.state_hash != report.next_hash:
            client.stop("objective replay diverged")
            return
    # Continue on both sides of the restart. Keep the saved generation intact.
    # Use the same input route as the on-screen step button for the next cues.
    var before_followup: int = client.effects_shown
    var followup := 58 if index == 0 else (14 if client.snapshot.calibrated else 8)
    if index == 1 and client.snapshot.has("display") and client.snapshot.calibrated:
        followup = 15
    while client.snapshot.turns < followup:
        var previous: int = client.snapshot.turns
        key(client, KEY_PERIOD)
        if client.snapshot.turns != previous + 1:
            client.stop("step did not reach the following task")
            return
    var emitted: int = client.effects_shown - before_followup
    if index == 0:
        var cues: Array = client.snapshot.sounds
        # JSON numbers arrive as floats. Compare exact numeric values without
        # converting to int (which would also accept fractional cue IDs).
        if emitted != 3 or cues.size() < 3 or cues[-3][2] != 49.0 or cues[-2][2] != 50.0 or cues[-1][2] != 54.0:
            client.stop("marker cycle did not reach the third effect")
            return
    elif client.snapshot.calibrated:
        if client.snapshot.ended or client.snapshot.objects.size() < 3:
            client.stop("CI stopped before the two companion waits")
            return
        if client.snapshot.has("display"):
            var sample: Dictionary = client.snapshot.display
            # Single steps are submitted at a simulation boundary. The
            # automated steps from 8 through 15 span seven such intervals.
            if sample.ms != 1400 or sample.progress != 700 or not client.cinema.visible:
                client.stop("wrong display progress on a manual step")
                return
            report["display"] = sample
    elif client.snapshot.stop != "random_state_required":
        client.stop("CI random input boundary changed")
        return
    report["followup"] = {"turns":client.snapshot.turns, "hash":client.state_hash,
                          "emitted":emitted, "instructions":client.snapshot.instructions}
    if report.has("display"):
        key(client, KEY_PERIOD)
        var towns: Array = client.snapshot.get("created_towns", [])
        if client.snapshot.turns != 16 or towns.size() != 2 or not client.villagers.is_empty():
            client.stop("town requests did not follow the companion waits")
            return
        var town_hash: String = client.state_hash
        var flags := []
        for town in towns:
            var name := "town-%d" % town.id
            for i in client.targets.size():
                key(client, KEY_TAB)
                if client.highlight_key == name:
                    break
            if client.highlight_key != name or client.state_hash != town_hash:
                client.stop("missing town target or unexpected simulation step")
                return
            var flag: Node3D = client.locations[name]
            var point := Vector2(town.xz[0], town.xz[1])
            if flag.get_meta("pick") != 0 or Vector2(flag.position.x,flag.position.z).distance_to(point) > 0.0005:
                client.stop("town identity or position changed in the view")
                return
            if graphical:
                var count := await center_pixels(client, flag)
                if count < 12:
                    client.stop("town marker was not visible")
                    return
                flags.append(count)
        report["town_pixels"] = flags
        report["towns"] = {"ids":[towns[0].id,towns[1].id], "hash":town_hash, "turns":client.snapshot.turns}
        for i in client.targets.size():
            key(client, KEY_TAB)
            if client.highlight_key == "named":
                break
        var conditioned := FileAccess.file_exists(client.folder.path_join("ci.strength.tsv"))
        var expected_size := 6 if conditioned else 3
        if client.highlight_key != "named" or client.snapshot.companions.size() != expected_size or client.state_hash != town_hash:
            client.stop("the named creature lost its distinct identity")
            return
        var marker: Node3D = client.locations.named
        var pointer: Node3D = marker.get_meta("pin")
        if (not is_equal_approx(marker.get_meta("alignment"), -0.7) or marker.get_meta("script_scale",0) != 1.0
                or not is_equal_approx(pointer.position.x, -2.24) or marker.get_meta("pick") != 0):
            client.stop("the alignment indicator diverged from the script")
            return
        if graphical:
            var changed := await center_pixels(client, marker)
            if changed < 12:
                client.stop("the named creature marker was not visible")
                return
            report["alignment_pixels"] = changed
        report["towns"]["alignment"] = marker.get_meta("alignment")
        report["towns"]["script_scale"] = marker.get_meta("script_scale")
        if conditioned:
            if (not marker.has_meta("strength") or marker.get_meta("strength") != 1.0
                    or marker.get_meta("action_ids",[]) != [1.0,2.0,4.0,5.0,22.0]
                    or client.snapshot.ended or client.snapshot.instructions != 5844
                    or not client.snapshot.companions[-1].script_release_requested):
                client.stop("named creature strength or subsequent action diverged")
                return
            report["towns"]["strength"] = marker.get_meta("strength")
            report["towns"]["action_ids"] = marker.get_meta("action_ids")
            var placed := []
            var visible := []
            for n in 3:
                var placed_key := "placed-%d" % (108+2*n)
                key(client, KEY_TAB)
                if client.highlight_key != placed_key or client.state_hash != town_hash:
                    client.stop("the three placed creatures did not keep separate targets")
                    return
                var pet: Node3D = client.locations[placed_key]
                var scale_value: float = [0.9,1.0,0.2][n]
                var bar: Node3D = pet.get_meta("pin")
                if (pet.get_meta("name_id") != [5033,5035,5036][n] or pet.get_meta("pick") != 0
                        or not is_equal_approx(pet.get_meta("script_scale"), scale_value)
                        or not is_equal_approx(bar.position.x, [0.96,-0.96,0.0][n])
                        or pet.get_meta("action_lists") != [[0.0],[21.0,22.0]]
                        or not client.notice.text.contains("3 acțiuni")):
                    client.stop("wrong name, alignment, scale or actions on a placed creature")
                    return
                if pet.has_meta("property20") != (n == 2) or pet.has_meta("action_weight") != (n == 2):
                    client.stop("peer properties escaped their owner")
                    return
                if n == 2 and (not is_equal_approx(pet.get_meta("property20"),0.3)
                        or pet.get_meta("action_weight") != 10.0 or not client.notice.text.contains("× 10")
                        or pet.get_meta("linked_to") != 110 or not client.notice.text.contains("Legată de 110")
                        or not is_equal_approx(pet.get_meta("strength"),0.228255898)):
                    client.stop("wrong scale, property or weight on the third creature")
                    return
                if graphical:
                    var changed := await center_pixels(client, pet)
                    if changed < 12:
                        client.stop("a placed creature was hidden")
                        return
                    visible.append(changed)
                placed.append([pet.get_meta("resident_id"),pet.get_meta("name_id"),pet.get_meta("strength")])
            report["towns"]["placed"] = placed
            report["towns"]["link"] = client.locations["placed-112"].get_meta("linked_to")
            report["placed_pixels"] = visible
            for name in ["town-10","town-11","home-112"]:
                key(client, KEY_TAB)
                if client.highlight_key != name or client.state_hash != town_hash:
                    client.stop("the creature home changed town navigation or state")
                    return
            var house: Node3D = client.locations["home-112"]
            var at_home: Array = client.snapshot.companions[-1].home_position
            var home_xz := Vector2(house.position.x,house.position.z)
            if (at_home[1] != 0.0 or home_xz.distance_to(Vector2(at_home[0],at_home[2])) > 0.0005
                    or house.position.distance_to(client.locations["placed-112"].position) < 1.0
                    or house.get_meta("pick") != 0 or house.get_meta("distance_from_home") != 350):
                client.stop("home replaced the creature or lost the requested distance")
                return
            click(client, client.camera.unproject_position(house.position + Vector3.UP*2))
            if (client.highlight_key != "home-112" or client.state_hash != town_hash
                    or not client.notice.text.contains("Casa creaturii 112") or not client.notice.text.contains("350")):
                client.stop("house click lost ownership")
                return
            if graphical:
                report["home_pixels"] = await center_pixels(client,house)
                if report.home_pixels < 12:
                    client.stop("creature home was hidden")
                    return
            report["towns"]["home"] = [house.get_meta("owner_id"),house.get_meta("distance_from_home")]
            key(client, KEY_TAB)
            var feature: Dictionary = client.snapshot.get("feature",{})
            if (client.highlight_key != "feature-220" or client.state_hash != town_hash
                    or feature.get("subtype") != 95 or not feature.fireproof or not feature.indestructible
                    or feature.offset != -3 or absf(feature.scale-0.8)>0.00001
                    or absf(feature.angle+PI/2.0)>0.00001 or absf(feature.position[1]-45.91)>0.001):
                client.stop("the rotated feature or its terrain offset was lost")
                return
            var compass: Node3D = client.locations["feature-220"]
            if (absf(compass.position.y-48.91)>0.001 or absf(compass.rotation.y+PI/2.0)>0.00001
                    or compass.get_meta("pick") != 0 or absf(compass.scale.x-0.8)>0.00001):
                client.stop("the feature marker ignored its position or heading")
                return
            click(client,client.camera.unproject_position(compass.position+Vector3.UP*2))
            if client.highlight_key != "feature-220" or not client.notice.text.contains("45.91") or client.state_hash != town_hash:
                client.stop("the feature marker click advanced the script")
                return
            if graphical:
                report["feature_pixels"] = await center_pixels(client,compass)
                if report.feature_pixels < 12:
                    client.stop("the feature was hidden")
                    return
            report["towns"]["feature"] = feature
            key(client,KEY_PERIOD)
            var foundation := FileAccess.file_exists(client.folder.path_join("ci.foundation"))
            var agents: Array = client.snapshot.get("ci_site_actions",[])
            var orders := [[108,248,232]]
            if foundation:
                orders.append([110,75,110])
                orders.append([212,163,232])
            if agents.size() != orders.size():
                client.stop("site action count differs")
                return
            for i in agents.size():
                var order: Dictionary = agents[i]
                if ([int(order.actor),int(order.action),int(order.target)] != orders[i]
                        or order.started != 17 or order.get("completed",false)
                        or order.has("completed") != (i < 2)):
                    client.stop("site assignment was lost or completed prematurely")
                    return
            report["towns"]["workers"] = orders
            if (client.snapshot.turns != 17 or client.snapshot.feature != feature
                    or (not foundation and (client.snapshot.stop != "watch_foundation_required" or client.snapshot.pc != 105318))
                    or (foundation and (client.snapshot.ended or client.snapshot.pc != 22184 or client.snapshot.instructions != 6708))
                    or client.snapshot.get("ci_piers",[]).size() != 6
                    or client.snapshot.get("ci_buildings",[]).size() != 5):
                client.stop("the feature did not persist across the next dispatch")
                return
            var later: String = client.state_hash
            var structures := []
            var seen_pixels := []
            for item in client.snapshot.ci_piers + client.snapshot.ci_buildings:
                var name := ("building-" if item.has("type") else "pier-") + str(int(item.id))
                key(client, KEY_TAB)
                if client.highlight_key != name or client.state_hash != later:
                    client.stop("a structure was skipped or changed the script")
                    return
                var structure: Node3D = client.locations[name]
                var loc: Array = item.position
                var warehouse: bool = item.id == 4
                var anchor := Vector3(loc[0],loc[1],loc[2])
                var hit: Dictionary = client.hit_map.intersect_ray(anchor+Vector3.UP*256,Vector3.DOWN)
                if (structure.get_meta("pick") != 0 or structure.get_meta("logical_position") != anchor
                        or hit.is_empty() or structure.position.distance_to(Vector3(loc[0],maxf(loc[1],hit.position.y),loc[2])) > 0.0005
                        or not item.indestructible or item.fireproof == warehouse
                        or item.get("no_burn_damage",false) != warehouse
                        or (item.has("angle") and absf(angle_difference(item.angle,structure.rotation.y)) > 0.00001)):
                    client.stop("a structure lost its position, orientation or protection")
                    return
                click(client, client.camera.unproject_position(structure.position + Vector3.UP*2))
                if (client.highlight_key != name or client.state_hash != later
                        or not client.notice.text.contains("Fără daune de foc" if warehouse else "Nu se aprinde")):
                    client.stop("a structure click changed the selected object or advanced the script")
                    return
                if graphical:
                    var changed := await center_pixels(client,structure)
                    if changed < 12:
                        client.stop("structure hidden " + name)
                        return
                    seen_pixels.append(changed)
                structures.append(int(item.id))
            if structures != [223,224,225,226,227,228,229,18,4,19,230]:
                client.stop("changed structure order")
                return
            report["towns"]["structures"] = structures
            report["towns"]["structure_hash"] = later
            report["structure_pixels"] = seen_pixels
            if client.snapshot.get("created_abodes",[]).size() != 1:
                client.stop("the new building was not attached")
                return
            var abode: Dictionary = client.snapshot.created_abodes[0]
            key(client,KEY_TAB)
            if (client.highlight_key != "building-232" or client.state_hash != later
                    or abode.id != 232 or abode.town_handle != 217 or abode.town_id != 11
                    or abode.subtype != 42 or absf(abode.health-0.3) > 0.00001):
                client.stop("wrong building or town")
                return
            var symbol: Node3D = client.locations[client.highlight_key]
            var ground: Dictionary = client.hit_map.intersect_ray(Vector3(abode.xz[0],512,abode.xz[1]),Vector3.DOWN)
            if FileAccess.file_exists(client.folder.path_join("ci.foundation")):
                if (not abode.has("position") or not symbol.has_meta("logical_position")
                        or symbol.get_meta("logical_position").distance_to(
                            Vector3(abode.position[0], abode.position[1], abode.position[2])) > 0.0001):
                    client.stop("building marker lost the calculated foundation")
                    return
            if ground.is_empty() or symbol.position.distance_to(ground.position) > 0.001:
                client.stop("building marker is off terrain")
                return
            var banner: Node3D = client.locations["town-11"]
            click(client,client.camera.unproject_position(banner.position+Vector3.UP*2))
            if client.highlight_key != "town-11" or client.state_hash != later:
                client.stop("town flag became inaccessible above the house")
                return
            click(client,client.camera.unproject_position(symbol.position+Vector3.UP*2))
            if (client.highlight_key != "building-232" or not client.notice.text.contains("Localitate 11")
                    or not client.notice.text.contains("108")
                    or (foundation and not client.notice.text.contains("212"))
                    or not client.notice.text.contains("30%") or client.state_hash != later):
                client.stop("inspecting a new building lost its town")
                return
            if graphical:
                report["abode_pixels"] = await center_pixels(client,symbol)
                if report.abode_pixels < 12:
                    client.stop("new building hidden")
                    return
            report["towns"]["abode"] = abode
            var linked: Array = client.snapshot.get("linked_abodes",[])
            if linked.size() != 10:
                client.stop("incomplete town links")
                return
            var assigned := []
            var transferred_pixels := []
            for i in linked.size():
                var link: Dictionary = linked[i]
                var name := "building-%d" % int(link.id)
                key(client,KEY_TAB)
                if (client.highlight_key != name or link.id != 233+i or link.town_id != 10
                        or link.town_handle != 216 or link.health != 1
                        or link.original_town_id != (8 if i in [3,8] else 9)):
                    client.stop("a transferred building lost its identity")
                    return
                var building: Node3D = client.locations[name]
                var expected := Vector3(link.position[0],link.position[1],link.position[2])
                if building.get_meta("logical_position") != expected:
                    client.stop("terrain projection changed the saved foundation")
                    return
                if i == 0:
                    var flag10: Node3D = client.locations["town-10"]
                    click(client,client.camera.unproject_position(flag10.position+Vector3.UP*2))
                    if client.highlight_key != "town-10":
                        client.stop("town flag was covered by its first building")
                        return
                click(client,client.camera.unproject_position(building.position+Vector3.UP*2))
                if (client.highlight_key != name or not client.notice.text.contains("Localitate 10")
                        or not client.notice.text.contains("Inițial %d" % link.original_town_id)
                        or client.state_hash != later):
                    client.stop("transferred building could not be inspected " + name)
                    return
                if graphical:
                    var visible_pixels := await center_pixels(client,building)
                    if visible_pixels < 12:
                        client.stop("transferred building hidden " + name)
                        return
                    transferred_pixels.append(visible_pixels)
                assigned.append(int(link.id))
            report["towns"]["linked"] = assigned
            report["linked_pixels"] = transferred_pixels
            key(client,KEY_TAB)
            if client.highlight_key != client.targets[0] or client.state_hash != later:
                client.stop("town navigation did not wrap to the first target")
                return
            if foundation:
                key(client,KEY_PERIOD)
                var polled := agents.duplicate(true)
                polled[2]["completed"] = false
                if (client.snapshot.turns != 18 or client.snapshot.ended
                        or client.snapshot.pc != 22184 or client.snapshot.instructions != 7071
                        or client.snapshot.ci_site_actions != polled
                        or client.snapshot.get("ci_offset_placements",[]).size() != 1):
                    client.stop("the site orders did not persist across the next turn")
                    return
                var lamp: Node3D = client.locations.get("lantern-246")
                if (not lamp or lamp.position.distance_to(Vector3(706.81897,48.91,1300.47217)) > 0.0002
                        or lamp.get_meta("lantern").mask != 240 or client.targets[-1] != "lantern-246"):
                    client.stop("lost the first street lantern")
                    return
                var lamp_hash: String = client.state_hash
                for i in range(client.targets.size()-1):
                    key(client,KEY_TAB)
                if client.highlight_key != "lantern-246" or client.state_hash != lamp_hash:
                    client.stop("lantern is unreachable from the keyboard")
                    return
                click(client,client.camera.unproject_position(lamp.position+Vector3.UP*2))
                if (client.highlight_key != "lantern-246" or client.state_hash != lamp_hash
                        or not client.notice.text.contains("Felinar 246")):
                    client.stop("inspecting a lantern changed the state")
                    return
                if graphical:
                    report["lantern_pixels"] = await center_pixels(client,lamp)
                    if report["lantern_pixels"] < 20:
                        client.stop("lantern is not visible")
                        return
                key(client,KEY_TAB)
                if client.highlight_key != client.targets[0] or client.state_hash != lamp_hash:
                    client.stop("keyboard navigation after a lamp changed")
                    return
                report["towns"]["next_turn"] = [18,22184,7071]
                report["towns"]["lantern"] = [246,240]
                key(client,KEY_PERIOD)
                var other: Node3D = client.locations.get("lantern-249")
                if (client.snapshot.turns != 19 or client.snapshot.ended
                        or client.snapshot.pc != 22184 or client.snapshot.instructions != 7426
                        or client.snapshot.ci_site_actions != polled or client.locations.get("lantern-246") != lamp
                        or not other or other == lamp or other.get_meta("lantern").mask != 240
                        or other.position.distance_to(Vector3(706.81897,48.91,1283.47229)) > 0.0002
                        or client.snapshot.ci_offset_placements.size() != 2 or client.targets[-1] != "lantern-249"):
                    client.stop("one of the two lanterns or a worker check changed")
                    return
                var pair_hash: String = client.state_hash
                for i in range(client.targets.size()-1):
                    key(client,KEY_TAB)
                if client.highlight_key != "lantern-249" or client.state_hash != pair_hash:
                    client.stop("second lantern is unreachable from the keyboard")
                    return
                click(client,client.camera.unproject_position(other.position+Vector3.UP*2))
                if (client.highlight_key != "lantern-249" or client.state_hash != pair_hash
                        or not client.notice.text.contains("Felinar 249")):
                    client.stop("second lantern inspection or selection failed")
                    return
                if graphical:
                    report["second_lantern_pixels"] = await center_pixels(client,other)
                    if report["second_lantern_pixels"] < 20:
                        client.stop("second lantern is not visible")
                        return
                report["towns"]["second_lantern"] = [249,240]
                key(client,KEY_PERIOD)
                if (client.snapshot.turns != 20 or client.snapshot.stop != "handler_context"
                        or client.snapshot.pc != 109413 or client.snapshot.instructions != 7471
                        or client.snapshot.ci_site_actions != polled or client.locations.get("lantern-246") != lamp
                        or client.locations.get("lantern-249") != other):
                    client.stop("lantern or worker state changed in the next handler")
                    return
                report["towns"]["next_handler"] = [20,109413,7471]
    if index == 0 and FileAccess.file_exists(client.folder.path_join("audio/speech/7-57.wav")):
        if AudioServer.get_driver_name() != "Dummy" or client.speech_started:
            client.stop("speech check needs an isolated audio mixer")
            return
        var capture := AudioEffectCapture.new()
        var bus := AudioServer.bus_count
        AudioServer.add_bus()
        AudioServer.add_bus_effect(bus, capture)
        client.speech_bus = AudioServer.get_bus_name(bus)
        while client.snapshot.turns < 155:
            var prev: int = client.snapshot.turns
            key(client, KEY_PERIOD)
            if client.snapshot.turns != prev + 1:
                client.stop("speech request not reached")
                return
        var signal_seen := false
        var until := Time.get_ticks_msec() + 2300
        while not signal_seen and Time.get_ticks_msec() < until:
            await client.get_tree().process_frame
            while capture.can_get_buffer(512):
                for sample in capture.get_buffer(512):
                    if maxf(absf(sample.x), absf(sample.y)) > 0.001:
                        signal_seen = true
        if client.speech_started != 1 or not signal_seen or client.snapshot.get("speech", []).size() != 1:
            client.stop("missing, duplicated or silent voice request")
            return
        report["speech"] = {"started":client.speech_started, "turns":client.snapshot.turns,
                            "mixed":signal_seen, "hash":client.state_hash}
        var voiced: bool = client.snapshot.has("voice_cursor")
        if voiced:
            var until_silence := Time.get_ticks_msec()+6100
            while client.voice_position() != 0 and Time.get_ticks_msec() < until_silence:
                await client.get_tree().process_frame
            if client.voice_position() != 0:
                client.stop("first dialogue line did not finish in the mixer")
                return
            capture.clear_buffer()
        var flying: bool = client.snapshot.has("camera_phase")
        if flying:
            key(client, KEY_C)
            if not client.watching_flight or client.state_hash != report.speech.hash:
                client.stop("entering the script camera changed the scene")
                return
            for axis in 2:
                var coord: Array = client.snapshot.camera_pose[axis]
                var displayed: Vector3 = client.camera.position if axis == 0 else client.pivot
                if displayed != Vector3(coord[0],coord[1],coord[2]):
                    client.stop("script camera axis did not match the sampled position")
                    return
            if graphical:
                await RenderingServer.frame_post_draw
            var eye: Vector3 = client.camera.position
            key(client, KEY_PERIOD)
            if client.camera.position == eye or client.snapshot.turns != 156:
                client.stop("flight did not advance with the clock")
                return
            key(client, KEY_C)
            if client.watching_flight or client.camera.fov != client.FREE_FOV:
                client.stop("manual control did not return")
                return
        for i in 3:
            key(client, KEY_V)
        if client.follow != "resident-55" or client.snapshot.turns != 155 + int(flying) or client.villagers.size() != 3:
            client.stop("could not select the third moving resident")
            return
        var walker: Node3D = client.locations[client.follow]
        var start: Vector3 = walker.position
        for i in (3 - int(flying)):
            key(client, KEY_PERIOD)
        var recipient := 53 if flying else 54
        var other: Node3D = client.locations["resident-%d" % recipient]
        # The command samples both residents before the movement update of turn 159.
        var direction := other.position - walker.position
        direction.y = 0
        key(client, KEY_PERIOD)
        if (client.snapshot.turns != 159 or client.pivot != walker.position + Vector3.UP
                or walker.position == start or not walker.get("walking") or walker.get("facing") != recipient
                or walker.basis.z.dot(direction.normalized()) < 0.99999 or client.snapshot.clears != 1
                or client.speech_started != 1 or walker.get_meta("pick") != 0):
            client.stop("resident movement, facing or camera diverged")
            return
        var pixels := 0
        if graphical:
            pixels = await center_pixels(client, walker)
            if pixels < 30:
                client.stop("resident was not visible at the camera target")
                return
        report["resident_pixels"] = pixels
        var focus: Array = client.snapshot.resident_focus[-1 if flying else 0]
        report["resident"] = {"id":55, "target":recipient, "turns":client.snapshot.turns,
                              "hash":client.state_hash, "bearing":focus[5], "flight":flying}
        if not client.resident_models.is_empty():
            var models := []
            for binding in [[53,49,0.9],[54,53,1.0],[55,52,0.7]]:
                var figure: Node3D = client.locations["resident-%d" % binding[0]]
                var imported: MeshInstance3D = figure.get("imported")
                if (not imported or not imported.visible or imported.mesh != client.resident_models[binding[1]].mesh
                        or imported.get("anchors").size() != 22 or absf(imported.scale.y-binding[2]) > 0.00001
                        or figure.get("upper").visible):
                    client.stop("the local intro model, skeleton or scale changed")
                    return
                models.append(binding[1])
            report["resident"]["models"] = models
        key(client, KEY_R)
        if not client.follow.is_empty() or client.pivot != client.center:
            client.stop("resident camera did not return to map")
            return
        if flying:
            var pose: Array = client.snapshot.camera_pose
            key(client, KEY_C)
            for i in 15:
                key(client, KEY_PERIOD)
            if (client.snapshot.turns != 174 or client.snapshot.ended or not client.watching_flight or client.snapshot.camera_pose == pose
                    or client.snapshot.reads <= 550 or client.snapshot.clears != 1
                    or client.speech_started != 1):
                client.stop("BW listener or camera stalled while the resident task was asleep")
                return
            var listener: Node3D = client.locations["resident-53"]
            var extended: bool = client.resident_models.get(52,{}).get("clips",{}).has(390)
            if (listener.get("gesture_weight") < 0.8 or not clip_at(client,53,224,14) or not clip_at(client,54,223,14)
                    or (extended and not clip_at(client,55,418))):
                client.stop("the timed listener did not move")
                return
            for i in 20:
                key(client, KEY_PERIOD)
            if (client.snapshot.turns != 194 or client.snapshot.effects[-1][0] != 188
                    or (extended and not clip_at(client,55,229,0))
                    or client.snapshot.resident_animations.size() != 4
                    or client.snapshot.resident_animations[-1] != [194.0,18.0,55.0,229.0,1.0]
                    or client.snapshot.clears != 1 or client.speech_started != 1):
                client.stop("BW listener or resident did not wake in sequence")
                return
            for i in 18:
                key(client, KEY_PERIOD)
            if (client.snapshot.turns != 212 or listener.get("gesture_weight") != 0.0
                    or not clip_at(client,53,224,0) or not clip_at(client,54,223,0)
                    or client.snapshot.resident_animations[-2] != [212.0,18.0,53.0,224.0,1.0]
                    or client.snapshot.resident_animations[-1] != [212.0,18.0,54.0,223.0,1.0]
                    or client.snapshot.resident_played.size() != 19
                    or client.snapshot.resident_played[-2][4] != 0 or client.snapshot.resident_played[-1][4] != 1
                    or client.snapshot.clears != 1 or client.speech_started != 1+int(voiced)):
                client.stop("the BW listener did not finish its gesture on schedule")
                return
            if voiced:
                var second_signal := false
                var until_second := Time.get_ticks_msec()+4900
                while client.voice_position() and Time.get_ticks_msec() < until_second:
                    await client.get_tree().process_frame
                    while capture.can_get_buffer(512):
                        for sample in capture.get_buffer(512):
                            if maxf(absf(sample.x), absf(sample.y)) > 0.001:
                                second_signal = true
                if (not second_signal or client.voice_position() != 0
                        or client.snapshot.speech[-1][4] != 58 or client.snapshot.speech_checks[-1][3] != 0):
                    client.stop("second dialogue line or mixer status missing")
                    return
                report["speech"]["second"] = {"turns":212,"sample":58,"mixed":second_signal}
                for i in 40:
                    key(client, KEY_PERIOD)
                    if extended and ((i == 24 and not clip_at(client,55,229)) or (i == 25 and not clip_at(client,55,385))):
                        client.stop("the boy did not return to idle at 238")
                        return
                if (client.snapshot.turns != 252 or client.snapshot.speech.size() != 2
                        or client.snapshot.resident_animations.size() != 7 or client.snapshot.voice_cursor != 0
                        or client.snapshot.detail_modes[-2] != [252.0,55.0,8.0,0.0]
                        or client.snapshot.detail_modes[-1] != [252.0,55.0,9.0,1.0]
                        or client.speech_started != 2 or client.snapshot.ended):
                    client.stop("the second speech request did not survive the four-second wait")
                    return
                for i in 7:
                    key(client, KEY_PERIOD)
                if not walker.get("speaker_gesture") or walker.get("gesture_weight") < 0.8 or not clip_at(client,55,407,6):
                    client.stop("speaker did not start a stationary gesture")
                    return
                var previous_point: Vector3 = walker.position
                for i in 8:
                    key(client, KEY_PERIOD)
                if (client.snapshot.turns != 267 or client.snapshot.resident_played.size() != 35
                        or client.snapshot.resident_played[-1] != [267.0,18.0,55.0,407.0,1.0]
                        or walker.get("gesture_weight") != 0.0 or not walker.get("walking")
                        or walker.get("facing") or client.snapshot.ended
                        or client.snapshot.tick != 268
                        or client.snapshot.resident_routes[0][2] != 379 or client.snapshot.resident_routes[0][-1] != 1
                        or client.snapshot.resident_animations.size() != 11 or not listener.get("replacing")):
                    client.stop("speaker gesture did not finish on the measured dispatch")
                    return
                var room := 1.0
                for id in client.villagers:
                    var villager: Node3D = client.locations[id]
                    room = minf(room, top_margin(client,villager,false))
                if room < 0.085 or client.camera.fov != client.SCENE_FOV:
                    client.stop("a resident was cropped by the scene toolbar")
                    return
                report["scene_headroom"] = room
                report["resident"]["departure"] = walker.position.y
                for i in 7:
                    key(client, KEY_PERIOD)
                var walk: Vector3 = walker.position - previous_point
                walk.y = 0.0
                if (client.snapshot.turns != 274 or client.snapshot.ended
                        or client.snapshot.camera_follow != [55.0,274.0,0.0]
                        or client.snapshot.resident_routes[0][-1] != 8 or listener.get("gesture_weight") <= 0.0
                        or walk.length() < 2.0 or walker.basis.z.dot(walk.normalized()) < 0.99999):
                    client.stop("the speaker did not walk away in the measured interval")
                    return
                report["resident"]["walked"] = walk.length()
                var lowest := 1.0
                for i in 25:
                    key(client, KEY_PERIOD)
                    var follow_target: Vector3 = client.shot_point(1)
                    var follow_eye: Vector3 = client.shot_point(0)
                    var chest: Vector3 = walker.position + Vector3.UP * 0.6
                    if i < 24:
                        lowest = minf(lowest,top_margin(client,walker,true))
                    if i == 15 and (not clip_at(client,53,393,21) or not clip_at(client,54,392,21)):
                        client.stop("the speakers lost their dialogue clips")
                        return
                    # The relocation takes effect in the script one frame
                    # before the new camera can see the third walk.
                    if (not client.watching_flight or (i < 24 and (not client.camera.is_position_in_frustum(chest)
                            or lowest < 0.085 or not clip_at(client,55,379)))
                            or client.camera.position.distance_to(follow_eye) > 0.001
                            or absf(follow_eye.distance_to(follow_target)-3.0) > 0.001):
                        client.stop("the camera lost the speaker on the second walk")
                        return
                if (client.snapshot.turns != 299 or client.snapshot.ended or not clip_at(client,55,383)
                        or client.snapshot.camera_durations_ms != [40000.0,20000.0]
                        or client.snapshot.camera_follow != [55.0,274.0,299.0]
                        or client.snapshot.resident_routes[0][-1] != 1
                        or client.snapshot.resident_routes[0][2] != 383):
                    client.stop("the camera changed before the reset dispatch")
                    return
                report["resident"]["follow"] = client.snapshot.camera_follow
                if not client.clip_checksum.is_empty():
                    report["resident"]["clips"] = client.resident_models[52].clips.size()
                    report["animated_margin"] = lowest
                var new_origin: Vector3 = walker.position
                var third := FileAccess.file_exists(client.folder.path_join("audio/speech/7-60.wav"))
                capture.clear_buffer()
                for i in 5:
                    key(client, KEY_PERIOD)
                if (client.snapshot.turns != 304
                        or (not third and (client.snapshot.stop != "speech_binding_required"
                            or client.snapshot.pc != 45605 or client.snapshot.operand != 340))
                        or (third and (client.snapshot.ended or client.speech_started != 3
                            or client.snapshot.speech[-1] != [304.0,18.0,4414.0,7.0,60.0]))
                        or client.snapshot.speech_checks[-1] != [304.0,18.0,4412.0,0.0]
                        or client.snapshot.resident_routes[0][-1] != 5+int(third)
                        or client.snapshot.resident_animations[-1] != [304.0,18.0,54.0,210.0,2.0]
                        or new_origin.distance_to(walker.position) < 2.3
                        or client.camera.fov != client.SCENE_FOV
                        or not client.camera.is_position_in_frustum(walker.position+Vector3.UP)):
                    client.stop("the third walk or the camera cut diverged")
                    return
                report["resident"]["new_walk"] = client.snapshot.resident_routes[0][2]
                if third:
                    var dual: bool = client.snapshot.has("extra_cursor")
                    var third_signal := false
                    var until_third := Time.get_ticks_msec()+(400 if dual else 2800)
                    while client.voice_position() and Time.get_ticks_msec() < until_third:
                        await client.get_tree().process_frame
                        while capture.can_get_buffer(512):
                            for sample in capture.get_buffer(512):
                                if maxf(absf(sample.x), absf(sample.y)) > 0.001:
                                    third_signal = true
                    for i in 4:
                        key(client, KEY_PERIOD)
                    if dual:
                        if not third_signal or not await check_overlap(client,report):
                            client.stop("the extra dialogue source or the listener gesture diverged")
                            return
                    elif (not third_signal or client.voice_position() != 0
                            or client.snapshot.turns != 308 or client.snapshot.stop != "speech_variant"
                            or client.snapshot.pc != 45623 or client.snapshot.operand != 340
                            or client.snapshot.resident_animations[-1] != [308.0,18.0,53.0,207.0,1.0]):
                        client.stop("the third line or its timed continuation diverged")
                        return
                    report["speech"]["third"] = {"turns":304,"sample":60,"mixed":third_signal}
            report["resident"]["status_reads"] = client.snapshot.resident_played.size()
            report["resident"]["later_turn"] = client.snapshot.turns
            report["resident"]["later_hash"] = client.state_hash
            if graphical:
                await RenderingServer.frame_post_draw
        var expected_lines := 1+int(voiced)
        for line in ["third","extra","fifth","sixth","seventh","eighth","ninth","tenth","eleventh","twelfth"]:
            expected_lines += int(report["speech"].has(line))
        client.reload_game("load", true)
        await client.get_tree().create_timer(0.12).timeout
        if (not client.active_audio.is_empty() or client.state_hash != saved
                or client.speech_started != expected_lines):
            client.stop("speech remained active after a reload")
            return
        AudioServer.remove_bus(bus)
    var intervals := PackedInt64Array()
    if graphical:
        for i in range(1, client.frame_stamps.size()):
            intervals.append(client.frame_stamps[i] - client.frame_stamps[i-1])
    report["timing"] = {"opening_frames":describe_samples(intervals), "dispatch":describe_samples(client.dispatch_usec),
                        "save_us":client.save_usec, "static_peak_bytes":OS.get_static_memory_peak_usage()}
    print("PLAY_OK ", JSON.stringify(report))
    client.finish()
